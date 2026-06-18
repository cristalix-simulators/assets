import argparse
import json
import math
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Tuple


CRYSTALS = [
    ("simple_block_6103", "green_crystal"),
    ("simple_block_6106", "purple_crystal"),
    ("simple_block_6108", "red_crystal"),
    ("simple_block_6111", "white_crystal"),
    ("simple_block_6112", "yellow_crystal"),
]

FACE_DIRECTIONS = ("north", "east", "south", "west", "up", "down")


def clean_number(value: Any) -> Any:
    number = float(value)
    if number.is_integer():
        return int(number)
    return round(number, 5)


def shifted_vec(values: List[Any]) -> List[Any]:
    return [clean_number(values[0] - 8), clean_number(values[1]), clean_number(values[2] - 8)]


def texture_path(texture_ref: str) -> str:
    if ":" in texture_ref:
        texture_ref = texture_ref.split(":", 1)[1]
        if texture_ref.startswith("crystal_cave_decoration_v1/"):
            texture_ref = texture_ref.split("/", 1)[1]
    return f"assets/minecraft/textures/{texture_ref}.png"


def resolve_primary_texture(model: Dict[str, Any]) -> Tuple[str, str]:
    for key, value in model.get("textures", {}).items():
        if key != "particle":
            return str(key), str(value)
    raise ValueError("model does not define a usable texture")


def face_uv(face: Dict[str, Any], uv_scale_x: float, uv_scale_y: float) -> Dict[str, List[Any]]:
    u1, v1, u2, v2 = (float(value) for value in face["uv"])
    u1 *= uv_scale_x
    u2 *= uv_scale_x
    v1 *= uv_scale_y
    v2 *= uv_scale_y
    return {
        "uv": [clean_number(u1), clean_number(v1)],
        "uv_size": [clean_number(u2 - u1), clean_number(v2 - v1)],
    }


def cube_rotation(rotation: Dict[str, Any]) -> List[Any]:
    angle = clean_number(rotation.get("angle", 0))
    axis = rotation.get("axis")
    if axis == "x":
        return [angle, 0, 0]
    if axis == "y":
        return [0, angle, 0]
    if axis == "z":
        return [0, 0, angle]
    return [0, 0, 0]


def convert_cube(element: Dict[str, Any], texture_key: str, uv_scale_x: float, uv_scale_y: float) -> Dict[str, Any]:
    start = shifted_vec(element["from"])
    end = shifted_vec(element["to"])
    cube: Dict[str, Any] = {
        "origin": start,
        "size": [clean_number(end[index] - start[index]) for index in range(3)],
    }

    if "rotation" in element:
        cube["pivot"] = shifted_vec(element["rotation"].get("origin", [8, 0, 8]))
        cube["rotation"] = cube_rotation(element["rotation"])

    uv: Dict[str, Any] = {}
    for direction in FACE_DIRECTIONS:
        face = element.get("faces", {}).get(direction)
        if not face or face.get("texture") != f"#{texture_key}":
            continue
        uv[direction] = face_uv(face, uv_scale_x, uv_scale_y)
    if uv:
        cube["uv"] = uv

    return cube


def visible_bounds(cubes: List[Dict[str, Any]]) -> Tuple[Any, Any, List[Any]]:
    xs: List[float] = []
    ys: List[float] = []
    zs: List[float] = []
    for cube in cubes:
        origin = cube["origin"]
        size = cube["size"]
        xs.extend([origin[0], origin[0] + size[0]])
        ys.extend([origin[1], origin[1] + size[1]])
        zs.extend([origin[2], origin[2] + size[2]])

    width = max(max(xs) - min(xs), max(zs) - min(zs), 1)
    height = max(ys) - min(ys) if ys else 1
    return (
        clean_number(math.ceil(width)),
        clean_number(math.ceil(max(height, 1))),
        [0, clean_number((max(ys) + min(ys)) / 2 if ys else 0), 0],
    )


def build_geometry(name: str, model: Dict[str, Any], texture_key: str, texture_width: int, texture_height: int) -> Dict[str, Any]:
    texture_size = model.get("texture_size", [16, 16])
    uv_scale_x = float(texture_size[0]) / 16.0
    uv_scale_y = float(texture_size[1]) / 16.0
    cubes = [
        convert_cube(element, texture_key, uv_scale_x, uv_scale_y)
        for element in model.get("elements", [])
    ]
    width, height, offset = visible_bounds(cubes)

    return {
        "format_version": "1.21.0",
        "minecraft:geometry": [
            {
                "description": {
                    "identifier": f"geometry.{name}",
                    "texture_width": texture_width,
                    "texture_height": texture_height,
                    "visible_bounds_width": width,
                    "visible_bounds_height": height,
                    "visible_bounds_offset": offset,
                },
                "bones": [
                    {
                        "name": name,
                        "pivot": [0, 0, 0],
                        "cubes": cubes,
                    }
                ],
            }
        ],
    }


def import_crystal(pack: zipfile.ZipFile, source_id: str, output_name: str, output_dir: Path) -> None:
    model_path = f"assets/minecraft/models/item/{source_id}.json"
    model = json.loads(pack.read(model_path).decode("utf-8"))
    texture_key, texture_ref = resolve_primary_texture(model)
    png_bytes = pack.read(texture_path(texture_ref))

    texture_size = model.get("texture_size", [16, 16])
    geometry = build_geometry(output_name, model, texture_key, int(texture_size[0]), int(texture_size[1]))

    output_path = output_dir / f"{output_name}.model"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_STORED) as model_zip:
        model_zip.writestr("model.png", png_bytes)
        model_zip.writestr("model.json", json.dumps(geometry, ensure_ascii=False, indent=4))
        model_zip.writestr(
            "model.animation",
            json.dumps({"format_version": "1.8.0", "animations": {}}, ensure_ascii=False, indent=4),
        )
    print(f"{model_path} -> {output_path}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Import 5 crystal Java block models as Cristalix .model files.")
    parser.add_argument(
        "pack",
        nargs="?",
        default=str(Path.home() / "Desktop" / "8e09787f0f6c3a0f2b618cc55a498ba1d7f76e51.zip"),
        help="Source resource pack zip.",
    )
    parser.add_argument(
        "--output-dir",
        default="resourcepack/assets/minecraft/bedrock/crystals",
        help="Output directory for generated .model files.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    output_dir = Path(args.output_dir)
    with zipfile.ZipFile(Path(args.pack).expanduser()) as pack:
        for source_id, output_name in CRYSTALS:
            import_crystal(pack, source_id, output_name, output_dir)


if __name__ == "__main__":
    main()
