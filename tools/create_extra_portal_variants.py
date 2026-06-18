import argparse
import colorsys
import json
import zipfile
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, Tuple

from PIL import Image


VARIANTS = [
    ("portal6.model", "portals_the_origin_gate_portal_gold", (255, 224, 58), 1.12, 1.05),
    ("portal7.model", "portals_the_origin_gate_portal_pink", (255, 73, 206), 1.08, 1.08),
    ("portal8.model", "portals_the_origin_gate_portal_ice", (210, 255, 255), 0.18, 1.18),
    ("portal9.model", "portals_the_origin_gate_portal_lime", (178, 255, 35), 1.15, 1.10),
    ("portal10.model", "portals_the_origin_gate_portal_silver", (210, 220, 230), 0.08, 1.05),
]


def recolor_pixel(
    pixel: Tuple[int, int, int, int],
    target_rgb: Tuple[int, int, int],
    saturation_scale: float,
    value_scale: float,
) -> Tuple[int, int, int, int]:
    r, g, b, a = pixel
    if a == 0:
        return pixel

    source_h, source_s, source_v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    target_h, target_s, _ = colorsys.rgb_to_hsv(
        target_rgb[0] / 255,
        target_rgb[1] / 255,
        target_rgb[2] / 255,
    )

    # Preserve texture shading, replace palette hue.
    saturation = max(0.0, min(1.0, source_s * target_s * saturation_scale))
    value = max(0.0, min(1.0, source_v * value_scale))
    nr, ng, nb = colorsys.hsv_to_rgb(target_h, saturation, value)
    return (round(nr * 255), round(ng * 255), round(nb * 255), a)


def recolor_png(
    png_bytes: bytes,
    target_rgb: Tuple[int, int, int],
    saturation_scale: float,
    value_scale: float,
) -> bytes:
    image = Image.open(BytesIO(png_bytes)).convert("RGBA")
    pixels = [
        recolor_pixel(pixel, target_rgb, saturation_scale, value_scale)
        for pixel in image.getdata()
    ]
    image.putdata(pixels)

    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def rename_geometry(model_json: bytes, model_name: str) -> bytes:
    data: Dict[str, Any] = json.loads(model_json.decode("utf-8"))
    geometry = data["minecraft:geometry"][0]
    geometry["description"]["identifier"] = f"geometry.{model_name}"
    if geometry.get("bones"):
        geometry["bones"][0]["name"] = model_name
    return json.dumps(data, ensure_ascii=False, indent=4).encode("utf-8")


def create_variant(
    source_model: Path,
    output_path: Path,
    model_name: str,
    target_rgb: Tuple[int, int, int],
    saturation_scale: float,
    value_scale: float,
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(source_model) as source_zip:
        model_png = recolor_png(
            source_zip.read("model.png"),
            target_rgb,
            saturation_scale,
            value_scale,
        )
        model_json = rename_geometry(source_zip.read("model.json"), model_name)
        model_animation = source_zip.read("model.animation")

    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_STORED) as output_zip:
        output_zip.writestr("model.png", model_png)
        output_zip.writestr("model.json", model_json)
        output_zip.writestr("model.animation", model_animation)

    print(f"{source_model} -> {output_path}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Create 5 extra recolored portal .model variants.")
    parser.add_argument(
        "--source",
        default="resourcepack/assets/minecraft/bedrock/portal/portal1.model",
        help="Source portal .model to recolor.",
    )
    parser.add_argument(
        "--output-dir",
        default="resourcepack/assets/minecraft/bedrock/portal",
        help="Directory where portal6.model ... portal10.model should be written.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    source_model = Path(args.source)
    output_dir = Path(args.output_dir)
    for file_name, model_name, target_rgb, saturation_scale, value_scale in VARIANTS:
        create_variant(
            source_model,
            output_dir / file_name,
            model_name,
            target_rgb,
            saturation_scale,
            value_scale,
        )


if __name__ == "__main__":
    main()
