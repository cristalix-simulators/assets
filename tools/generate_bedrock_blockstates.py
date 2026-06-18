import argparse
import io
import json
import math
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RESOURCEPACK = ROOT / "resourcepack"
DEFAULT_START_ID = 7400
SKIP_MODEL_DIRS = {"portal"}
TEST_ID_OVERRIDES: Dict[str, int] = {}
JAVA_MIN = -16.0
JAVA_MAX = 32.0
JAVA_CENTER = 8.0
VALID_JAVA_ROTATIONS = {-45.0, -22.5, 0.0, 22.5, 45.0}
MIN_ELEMENT_SIZE = 0.05


@dataclass
class CubeData:
    origin: List[float]
    size: List[float]
    uv: Any
    pivot: Optional[List[float]]
    rotation: Optional[List[float]]
    corners: List[List[float]]


def natural_key(path: Path) -> List[Any]:
    parts: List[Any] = []
    for token in re.split(r"(\d+)", path.as_posix().lower()):
        parts.append(int(token) if token.isdigit() else token)
    return parts


def blockstate(model_name: str) -> Dict[str, Dict[str, Dict[str, object]]]:
    return {
        "variants": {
            "facing=east": {"y": 90, "model": model_name},
            "facing=west": {"y": 270, "model": model_name},
            "facing=south": {"y": 180, "model": model_name},
            "facing=north": {"y": 0, "model": model_name},
        }
    }


def load_model(model_path: Path) -> Tuple[Dict[str, Any], Image.Image]:
    with zipfile.ZipFile(model_path) as zf:
        model_json = json.loads(zf.read("model.json"))
        image = Image.open(io.BytesIO(zf.read("model.png"))).convert("RGBA")
    return model_json, image


def iter_geometry(model_json: Dict[str, Any]) -> Iterable[Dict[str, Any]]:
    geometries = model_json.get("minecraft:geometry", [])
    if not isinstance(geometries, list):
        return []
    return geometries


def bedrock_pos_to_java(pos: List[float]) -> List[float]:
    return [float(pos[0]) + 8.0, float(pos[1]), float(pos[2]) + 8.0]


def cube_corners(origin: List[float], size: List[float]) -> List[List[float]]:
    xs = [origin[0], origin[0] + size[0]]
    ys = [origin[1], origin[1] + size[1]]
    zs = [origin[2], origin[2] + size[2]]
    return [[x, y, z] for x in xs for y in ys for z in zs]


def rotate_point(point: List[float], pivot: List[float], rotation: Optional[List[float]]) -> List[float]:
    if not rotation:
        return point

    x = point[0] - pivot[0]
    y = point[1] - pivot[1]
    z = point[2] - pivot[2]

    rx, ry, rz = [math.radians(float(value)) for value in rotation]

    if abs(rx) > 0.000001:
        cos_v = math.cos(rx)
        sin_v = math.sin(rx)
        y, z = y * cos_v - z * sin_v, y * sin_v + z * cos_v

    if abs(ry) > 0.000001:
        cos_v = math.cos(ry)
        sin_v = math.sin(ry)
        x, z = x * cos_v + z * sin_v, -x * sin_v + z * cos_v

    if abs(rz) > 0.000001:
        cos_v = math.cos(rz)
        sin_v = math.sin(rz)
        x, y = x * cos_v - y * sin_v, x * sin_v + y * cos_v

    return [x + pivot[0], y + pivot[1], z + pivot[2]]


def bone_chain(bone: Dict[str, Any], bones_by_name: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    chain = []
    current: Optional[Dict[str, Any]] = bone
    seen = set()
    while current:
        name = current.get("name")
        if name in seen:
            break
        seen.add(name)
        chain.append(current)
        parent = current.get("parent")
        current = bones_by_name.get(parent) if parent else None
    return chain


def transformed_corners(
    origin: List[float],
    size: List[float],
    cube_rotation: Optional[List[float]],
    cube_pivot: Optional[List[float]],
    chain: List[Dict[str, Any]],
) -> List[List[float]]:
    corners = cube_corners(origin, size)
    if cube_rotation and cube_pivot:
        corners = [rotate_point(corner, cube_pivot, cube_rotation) for corner in corners]

    for bone in chain:
        rotation = bone.get("rotation")
        if not rotation:
            continue
        pivot = [float(value) for value in bone.get("pivot", [0, 0, 0])]
        corners = [rotate_point(corner, pivot, rotation) for corner in corners]

    return corners


def is_renderable_bone(bone: Dict[str, Any]) -> bool:
    name = str(bone.get("name", "")).lower()
    return "hitbox" not in name and not bone.get("neverRender", False)


def collect_cubes(model_json: Dict[str, Any]) -> Tuple[List[CubeData], Dict[str, Any]]:
    geometries = list(iter_geometry(model_json))
    if not geometries:
        raise ValueError("minecraft:geometry is empty")

    first_description = geometries[0].get("description", {})
    cubes: List[CubeData] = []
    for geometry in geometries:
        bones = geometry.get("bones", [])
        bones_by_name = {
            str(bone.get("name")): bone
            for bone in bones
            if bone.get("name") is not None
        }
        for bone in bones:
            if not is_renderable_bone(bone):
                continue
            for cube in bone.get("cubes", []):
                raw_origin = [float(v) for v in cube.get("origin", [0, 0, 0])]
                raw_size = [float(v) for v in cube.get("size", [0, 0, 0])]
                inflate = float(cube.get("inflate", 0) or 0)
                origin = [raw_origin[index] - inflate for index in range(3)]
                size = [raw_size[index] + inflate * 2 for index in range(3)]
                pivot = (
                    [float(v) for v in cube["pivot"]]
                    if "pivot" in cube
                    else None
                )
                rotation = (
                    [float(v) for v in cube["rotation"]]
                    if "rotation" in cube
                    else None
                )
                cubes.append(
                    CubeData(
                        origin=origin,
                        size=size,
                        uv=cube.get("uv", {}),
                        pivot=pivot,
                        rotation=rotation,
                        # Do not bake arbitrary Bedrock bone rotations into
                        # AABBs: it bloats organic models into ugly boxes.
                        # Java block models can only keep a narrow subset of
                        # rotations, handled later by java_rotation().
                        corners=cube_corners(origin, size),
                    )
                )
    return cubes, first_description


def raw_bounds(cubes: List[CubeData]) -> Tuple[List[float], List[float]]:
    mins = [float("inf"), float("inf"), float("inf")]
    maxs = [float("-inf"), float("-inf"), float("-inf")]
    for cube in cubes:
        for corner in cube.corners:
            java_corner = bedrock_pos_to_java(corner)
            for index in range(3):
                mins[index] = min(mins[index], java_corner[index])
                maxs[index] = max(maxs[index], java_corner[index])
    return mins, maxs


def make_transform(cubes: List[CubeData]) -> Tuple[float, List[float]]:
    mins, maxs = raw_bounds(cubes)
    spans = [maxs[index] - mins[index] for index in range(3)]
    needs_fit = any(
        mins[index] < JAVA_MIN or maxs[index] > JAVA_MAX for index in range(3)
    )
    if not needs_fit:
        return 1.0, [0.0, 0.0, 0.0]

    scale_limits = [
        (JAVA_MAX - JAVA_MIN) / span
        for span in spans
        if span > 0
    ]
    if spans[1] > 0:
        scale_limits.append(32.0 / spans[1])
    scale = min([1.0, *scale_limits])

    centers = [(mins[index] + maxs[index]) / 2.0 for index in range(3)]
    offsets = [
        JAVA_CENTER - centers[0] * scale,
        -mins[1] * scale,
        JAVA_CENTER - centers[2] * scale,
    ]
    return scale, offsets


def transform_point(point: List[float], scale: float, offsets: List[float]) -> List[float]:
    java_point = bedrock_pos_to_java(point)
    return [
        round(java_point[index] * scale + offsets[index], 5)
        for index in range(3)
    ]


def thicken_flat_element(
    start: List[float],
    end: List[float],
) -> Tuple[List[float], List[float]]:
    result_start = [min(start[index], end[index]) for index in range(3)]
    result_end = [max(start[index], end[index]) for index in range(3)]

    for index in range(3):
        if result_end[index] - result_start[index] >= MIN_ELEMENT_SIZE:
            continue

        center = (result_start[index] + result_end[index]) / 2.0
        result_start[index] = round(center - MIN_ELEMENT_SIZE / 2.0, 5)
        result_end[index] = round(center + MIN_ELEMENT_SIZE / 2.0, 5)

        if result_start[index] < JAVA_MIN:
            delta = JAVA_MIN - result_start[index]
            result_start[index] += delta
            result_end[index] += delta
        if result_end[index] > JAVA_MAX:
            delta = result_end[index] - JAVA_MAX
            result_start[index] -= delta
            result_end[index] -= delta

    return result_start, result_end


def face_uv(
    face: Dict[str, Any],
    texture_width: int,
    texture_height: int,
) -> List[float]:
    uv = face.get("uv", [0, 0])
    uv_size = face.get("uv_size", [0, 0])
    x1 = (float(uv[0]) / texture_width) * 16.0
    y1 = (float(uv[1]) / texture_height) * 16.0
    x2 = ((float(uv[0]) + float(uv_size[0])) / texture_width) * 16.0
    y2 = ((float(uv[1]) + float(uv_size[1])) / texture_height) * 16.0
    return [round(clamp(v, 0.0, 16.0), 5) for v in (x1, y1, x2, y2)]


def box_uv_faces(uv: List[float], size: List[float]) -> Dict[str, Dict[str, Any]]:
    u = float(uv[0])
    v = float(uv[1])
    sx = abs(float(size[0]))
    sy = abs(float(size[1]))
    sz = abs(float(size[2]))
    return {
        "west": {"uv": [u, v + sz], "uv_size": [sz, sy]},
        "north": {"uv": [u + sz, v + sz], "uv_size": [sx, sy]},
        "east": {"uv": [u + sz + sx, v + sz], "uv_size": [sz, sy]},
        "south": {"uv": [u + sz + sx + sz, v + sz], "uv_size": [sx, sy]},
        "up": {"uv": [u + sz, v], "uv_size": [sx, sz]},
        "down": {"uv": [u + sz + sx, v], "uv_size": [sx, sz]},
    }


def cube_faces(cube: CubeData) -> Dict[str, Dict[str, Any]]:
    if isinstance(cube.uv, dict):
        return cube.uv
    if isinstance(cube.uv, list) and len(cube.uv) >= 2:
        return box_uv_faces(cube.uv, cube.size)
    return {}


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def java_rotation(
    rotation: Optional[List[float]],
    pivot: Optional[List[float]],
    scale: float,
    offsets: List[float],
) -> Optional[Dict[str, Any]]:
    if not rotation or not pivot:
        return None

    active = [
        (axis, float(angle))
        for axis, angle in zip(("x", "y", "z"), rotation)
        if abs(float(angle)) > 0.0001
    ]
    if len(active) != 1:
        return None

    axis, angle = active[0]
    if angle not in VALID_JAVA_ROTATIONS:
        return None

    return {
        "origin": transform_point(pivot, scale, offsets),
        "axis": axis,
        "angle": angle,
    }


def cube_to_element(
    cube: CubeData,
    texture_width: int,
    texture_height: int,
    scale: float,
    offsets: List[float],
) -> Dict[str, Any]:
    transformed = [transform_point(corner, scale, offsets) for corner in cube.corners]
    start = [min(corner[index] for corner in transformed) for index in range(3)]
    end = [max(corner[index] for corner in transformed) for index in range(3)]
    element_from, element_to = thicken_flat_element(start, end)
    element: Dict[str, Any] = {
        "from": element_from,
        "to": element_to,
        "faces": {},
    }

    for direction, face in cube_faces(cube).items():
        if direction not in {"north", "east", "south", "west", "up", "down"}:
            continue
        element["faces"][direction] = {
            "uv": face_uv(face, texture_width, texture_height),
            "texture": "#0",
        }

    rotation = java_rotation(cube.rotation, cube.pivot, scale, offsets)
    if rotation:
        element["rotation"] = rotation

    return element


def java_block_model(
    model_path: Path,
    simple_name: str,
    model_json: Dict[str, Any],
    image: Image.Image,
) -> Dict[str, Any]:
    cubes, description = collect_cubes(model_json)
    if not cubes:
        raise ValueError(f"No cubes in {model_path}")

    texture_width = int(description.get("texture_width") or image.width)
    texture_height = int(description.get("texture_height") or image.height)
    scale, offsets = make_transform(cubes)
    elements = [
        cube_to_element(cube, texture_width, texture_height, scale, offsets)
        for cube in cubes
    ]

    return {
        "credit": f"Generated from {model_path.as_posix()}",
        "texture_size": [texture_width, texture_height],
        "textures": {"0": f"blocks/{simple_name}"},
        "elements": [element for element in elements if element["faces"]],
    }


def write_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def alias_name(model_path: Path, bedrock_root: Path) -> str:
    stem = model_path.stem
    duplicates = [
        path
        for path in bedrock_root.rglob(f"{stem}.model")
        if path.is_file()
    ]
    if len(duplicates) == 1:
        return stem
    return "_".join(model_path.relative_to(bedrock_root).with_suffix("").parts)


def clean_generated(minecraft_root: Path) -> None:
    for path in (minecraft_root / "blockstates").glob("*.json"):
        path.unlink()

    for subdir in ("block", "item"):
        models_dir = minecraft_root / "models" / subdir
        if models_dir.exists():
            for path in models_dir.glob("simple_block_*.json"):
                path.unlink()

    textures_dir = minecraft_root / "textures" / "blocks"
    if textures_dir.exists():
        for path in textures_dir.glob("simple_block_*.png"):
            path.unlink()


def generate(resourcepack: Path, start_id: int) -> int:
    minecraft_root = resourcepack / "assets" / "minecraft"
    bedrock_root = minecraft_root / "bedrock"
    blockstates_root = minecraft_root / "blockstates"
    models_block_root = minecraft_root / "models" / "block"
    models_item_root = minecraft_root / "models" / "item"
    textures_root = minecraft_root / "textures" / "blocks"

    if not bedrock_root.exists():
        raise FileNotFoundError(f"Bedrock model directory was not found: {bedrock_root}")

    clean_generated(minecraft_root)

    manifest: List[Dict[str, Any]] = []
    model_paths = sorted(
        (
            path
            for path in bedrock_root.rglob("*.model")
            if path.relative_to(bedrock_root).parts[0] not in SKIP_MODEL_DIRS
        ),
        key=natural_key,
    )

    for index, model_path in enumerate(model_paths):
        simple_id = start_id + index
        simple_name = f"simple_block_{simple_id}"
        rel_model = model_path.relative_to(resourcepack).as_posix()
        model_json, image = load_model(model_path)
        block_model = java_block_model(model_path.relative_to(resourcepack), simple_name, model_json, image)

        write_json(blockstates_root / f"{simple_name}.json", blockstate(simple_name))
        write_json(blockstates_root / f"{alias_name(model_path, bedrock_root)}.json", blockstate(simple_name))
        write_json(models_block_root / f"{simple_name}.json", block_model)
        write_json(models_item_root / f"{simple_name}.json", {"parent": f"block/{simple_name}"})

        textures_root.mkdir(parents=True, exist_ok=True)
        texture_path = textures_root / f"{simple_name}.png"
        image.save(texture_path)

        manifest.append(
            {
                "id": simple_id,
                "blockstate": f"assets/minecraft/blockstates/{simple_name}.json",
                "model": rel_model,
                "java_model": f"assets/minecraft/models/block/{simple_name}.json",
                "texture": f"assets/minecraft/textures/blocks/{simple_name}.png",
            }
        )
        print(f"{rel_model} -> {simple_name}")

    for rel_override, simple_id in TEST_ID_OVERRIDES.items():
        model_path = bedrock_root / rel_override
        if not model_path.exists():
            raise FileNotFoundError(f"Override source model was not found: {model_path}")

        simple_name = f"simple_block_{simple_id}"
        rel_model = model_path.relative_to(resourcepack).as_posix()
        model_json, image = load_model(model_path)
        block_model = java_block_model(
            model_path.relative_to(resourcepack),
            simple_name,
            model_json,
            image,
        )

        write_json(blockstates_root / f"{simple_name}.json", blockstate(simple_name))
        write_json(blockstates_root / f"{alias_name(model_path, bedrock_root)}.json", blockstate(simple_name))
        write_json(models_block_root / f"{simple_name}.json", block_model)
        write_json(models_item_root / f"{simple_name}.json", {"parent": f"block/{simple_name}"})

        textures_root.mkdir(parents=True, exist_ok=True)
        texture_path = textures_root / f"{simple_name}.png"
        image.save(texture_path)

        manifest.append(
            {
                "id": simple_id,
                "blockstate": f"assets/minecraft/blockstates/{simple_name}.json",
                "model": rel_model,
                "java_model": f"assets/minecraft/models/block/{simple_name}.json",
                "texture": f"assets/minecraft/textures/blocks/{simple_name}.png",
                "override": True,
            }
        )
        print(f"{rel_model} -> {simple_name} (override)")

    write_json(
        resourcepack / "aliensimulator_simpleblocks_manifest.json",
        {
            "start_id": start_id,
            "count": len(manifest),
            "blocks": manifest,
        },
    )
    return len(manifest)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate PC-Empire-style simple block assets for every bedrock .model file."
    )
    parser.add_argument(
        "--resourcepack",
        default=str(DEFAULT_RESOURCEPACK),
        help="Resource pack root directory.",
    )
    parser.add_argument(
        "--start-id",
        type=int,
        default=DEFAULT_START_ID,
        help="First simple_block numeric ID.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    count = generate(Path(args.resourcepack), args.start_id)
    print(f"Generated {count} simple block assets.")


if __name__ == "__main__":
    main()
