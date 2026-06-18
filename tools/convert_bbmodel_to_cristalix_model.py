import argparse
import base64
import json
import zipfile
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from PIL import Image


FACE_DIRECTIONS = ("north", "east", "south", "west", "up", "down")


def clean_number(value: Any) -> Any:
    number = float(value)
    if number.is_integer():
        return int(number)
    return number


def vec3(values: Iterable[Any]) -> List[Any]:
    return [clean_number(value) for value in values]


def animation_vec(data_point: Dict[str, Any], channel: str) -> List[Any]:
    values = vec3(data_point.get(axis, 0) for axis in ("x", "y", "z"))
    if channel == "position":
        # Blockbench's Bedrock exporter mirrors the X axis for positions.
        values[0] = -values[0]
    if channel == "rotation":
        # Blockbench stores animation rotations in its editor coordinates.
        # Bedrock export flips X/Y for animation channels.
        values[0] = -values[0]
        values[1] = -values[1]
    return values


def compact_scale(values: List[Any]) -> Any:
    if len(values) == 3 and values[0] == values[1] == values[2]:
        return values[0]
    return values


def make_uv(
    face: Dict[str, Any],
    direction: str,
    texture_offsets: Dict[int, Tuple[int, int]],
) -> Dict[str, List[Any]]:
    u1, v1, u2, v2 = (clean_number(value) for value in face["uv"])
    texture_index = face.get("texture")
    offset_x, offset_y = texture_offsets.get(texture_index, (0, 0))
    u1 += offset_x
    u2 += offset_x
    v1 += offset_y
    v2 += offset_y

    if direction in {"up", "down"}:
        return {"uv": [u2, v1], "uv_size": [u1 - u2, v2 - v1]}
    return {"uv": [u1, v1], "uv_size": [u2 - u1, v2 - v1]}


def make_cube(
    element: Dict[str, Any],
    texture_offsets: Dict[int, Tuple[int, int]],
) -> Dict[str, Any]:
    start = vec3(element["from"])
    end = vec3(element["to"])
    cube: Dict[str, Any] = {
        "origin": start,
        "size": [end[index] - start[index] for index in range(3)],
    }

    if "inflate" in element:
        cube["inflate"] = clean_number(element["inflate"])
    if "rotation" in element:
        cube["pivot"] = vec3(element.get("origin", [0, 0, 0]))
        cube["rotation"] = vec3(element["rotation"])

    uv: Dict[str, Any] = {}
    for direction in FACE_DIRECTIONS:
        face = element.get("faces", {}).get(direction)
        if face and face.get("texture") is not None and "uv" in face:
            uv[direction] = make_uv(face, direction, texture_offsets)
    if uv:
        cube["uv"] = uv

    return cube


def build_bones(
    data: Dict[str, Any],
    texture_offsets: Dict[int, Tuple[int, int]],
) -> List[Dict[str, Any]]:
    elements = {element["uuid"]: element for element in data.get("elements", [])}
    groups = {group["uuid"]: group for group in data.get("groups", [])}
    bones: List[Dict[str, Any]] = []

    def walk(node: Any, parent_name: Optional[str] = None) -> None:
        if isinstance(node, str):
            return

        group = groups[node["uuid"]]
        bone: Dict[str, Any] = {
            "name": group["name"],
            "pivot": vec3(group.get("origin", [0, 0, 0])),
        }
        if parent_name:
            bone["parent"] = parent_name
        rotation = vec3(group.get("rotation", [0, 0, 0]))
        if rotation != [0, 0, 0]:
            bone["rotation"] = rotation

        cubes = []
        for child in node.get("children", []):
            if isinstance(child, str) and child in elements:
                cubes.append(make_cube(elements[child], texture_offsets))
        if cubes:
            bone["cubes"] = cubes
        bones.append(bone)

        for child in node.get("children", []):
            if isinstance(child, dict):
                walk(child, group["name"])

    for root in data.get("outliner", []):
        walk(root)

    return bones


def keyframe_value(keyframe: Dict[str, Any], allow_scalar_scale: bool = False) -> Any:
    channel = keyframe["channel"]
    values = animation_vec(keyframe["data_points"][0], channel)
    if allow_scalar_scale and channel == "scale":
        return compact_scale(values)
    return values


def build_channel(keyframes: List[Dict[str, Any]]) -> Any:
    sorted_frames = sorted(keyframes, key=lambda item: float(item["time"]))
    if len(sorted_frames) == 1 and float(sorted_frames[0]["time"]) == 0:
        return keyframe_value(sorted_frames[0], allow_scalar_scale=True)

    result: Dict[str, Any] = {}
    previous_value: Any = None
    for index, keyframe in enumerate(sorted_frames):
        time_key = str(float(keyframe["time"]))
        value = keyframe_value(keyframe)
        interpolation = keyframe.get("interpolation", "linear")

        if interpolation == "catmullrom":
            frame_value: Dict[str, Any] = {"post": value, "lerp_mode": "catmullrom"}
            if index == 0:
                frame_value["pre"] = value
            result[time_key] = frame_value
        elif interpolation == "step" and previous_value is not None:
            result[time_key] = {"pre": previous_value, "post": value}
        else:
            result[time_key] = value

        previous_value = value

    return result


def build_animations(data: Dict[str, Any]) -> Dict[str, Any]:
    animations: Dict[str, Any] = {}
    for animation in data.get("animations", []):
        output: Dict[str, Any] = {
            "loop": animation.get("loop") == "loop",
            "animation_length": clean_number(animation.get("length", 0)),
            "override_previous_animation": bool(animation.get("override", False)),
            "bones": {},
        }

        for animator in animation.get("animators", {}).values():
            if animator.get("type") != "bone" or not animator.get("keyframes"):
                continue

            channels: Dict[str, List[Dict[str, Any]]] = {}
            for keyframe in animator["keyframes"]:
                channels.setdefault(keyframe["channel"], []).append(keyframe)

            output["bones"][animator["name"]] = {
                channel: build_channel(channel_keyframes)
                for channel, channel_keyframes in channels.items()
            }

        animations[animation["name"]] = output

    return {"format_version": "1.8.0", "animations": animations}


def decode_texture(texture: Dict[str, Any]) -> Image.Image:
    source = texture.get("source", "")
    if not source.startswith("data:image/png;base64,"):
        raise ValueError(f"texture {texture.get('name')} is not an embedded PNG data URL")
    from io import BytesIO

    return Image.open(BytesIO(base64.b64decode(source.split(",", 1)[1]))).convert("RGBA")


def build_texture_atlas(data: Dict[str, Any]) -> Tuple[bytes, Dict[int, Tuple[int, int]], int, int]:
    textures = data.get("textures", [])
    if not textures:
        raise ValueError("bbmodel has no embedded textures")

    images = [decode_texture(texture) for texture in textures]
    raw_width = sum(image.width for image in images)
    raw_height = max(image.height for image in images)
    # Cristalix can reject odd texture dimensions even when Bedrock JSON itself is valid.
    # Use power-of-two atlas dimensions so the texture uploads on older/custom renderers.
    width = next_power_of_two(raw_width)
    height = next_power_of_two(raw_height)
    atlas = Image.new("RGBA", (width, height), (0, 0, 0, 0))

    offsets: Dict[int, Tuple[int, int]] = {}
    x = 0
    for index, image in enumerate(images):
        offsets[index] = (x, 0)
        atlas.alpha_composite(image, (x, 0))
        x += image.width

    from io import BytesIO

    output = BytesIO()
    atlas.save(output, format="PNG")
    return output.getvalue(), offsets, width, height


def next_power_of_two(value: int) -> int:
    return 1 << (value - 1).bit_length()


def build_geometry(
    data: Dict[str, Any],
    texture_offsets: Dict[int, Tuple[int, int]],
    texture_width: int,
    texture_height: int,
) -> Dict[str, Any]:
    visible_box = data.get("visible_box", [0, 0, 0])
    if len(visible_box) >= 3 and isinstance(visible_box[2], list):
        visible_bounds_width = clean_number(visible_box[0])
        visible_bounds_height = clean_number(visible_box[1])
        visible_bounds_offset = vec3(visible_box[2])
    else:
        # Older Blockbench projects can store a compact placeholder here.
        # These portal models need the same bounds Blockbench writes on Bedrock export.
        visible_bounds_width = 12
        visible_bounds_height = 11
        visible_bounds_offset = [0, 0.5, 0]

    return {
        "format_version": "1.21.0",
        "minecraft:geometry": [
            {
                "description": {
                    "identifier": f"geometry.{data['model_identifier']}",
                    "texture_width": texture_width,
                    "texture_height": texture_height,
                    "visible_bounds_width": visible_bounds_width,
                    "visible_bounds_height": visible_bounds_height,
                    "visible_bounds_offset": visible_bounds_offset,
                },
                "bones": build_bones(data, texture_offsets),
            }
        ],
    }


def convert_file(input_path: Path, output_path: Path) -> None:
    data = json.loads(input_path.read_text(encoding="utf-8"))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    texture_png, texture_offsets, texture_width, texture_height = build_texture_atlas(data)

    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_STORED) as model_zip:
        model_zip.writestr("model.png", texture_png)
        model_zip.writestr(
            "model.json",
            json.dumps(
                build_geometry(data, texture_offsets, texture_width, texture_height),
                ensure_ascii=False,
                indent=4,
            ),
        )
        model_zip.writestr(
            "model.animation",
            json.dumps(build_animations(data), ensure_ascii=False, indent=4),
        )


def discover_inputs(input_path: Path) -> List[Path]:
    if input_path.is_file():
        return [input_path]
    return sorted(input_path.glob("*.bbmodel"))


def output_name(index: int, input_path: Path, multiple: bool) -> str:
    if multiple and input_path.stem.startswith("portals_the_origin_gate_portal"):
        return f"portal{index}.model"
    return f"{input_path.stem}.model"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert Blockbench .bbmodel files into Cristalix .model zip files."
    )
    parser.add_argument(
        "input",
        nargs="?",
        default=str(Path.home() / "Desktop"),
        help="Input .bbmodel file or directory. Defaults to the current user's Desktop.",
    )
    parser.add_argument(
        "--output-dir",
        default="resourcepack/assets/minecraft/bedrock/portal",
        help="Directory where .model files should be written.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    inputs = discover_inputs(Path(args.input).expanduser())
    output_dir = Path(args.output_dir)
    if not inputs:
        raise FileNotFoundError(f"No .bbmodel files found in {args.input}")

    multiple = len(inputs) > 1
    for index, input_path in enumerate(inputs, start=1):
        output_path = output_dir / output_name(index, input_path, multiple)
        convert_file(input_path, output_path)
        print(f"{input_path} -> {output_path}")


if __name__ == "__main__":
    main()
