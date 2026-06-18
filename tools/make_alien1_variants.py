from __future__ import annotations

import io
import re
import shutil
import zipfile
from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
BEDROCK = ROOT / "resourcepack/assets/minecraft/bedrock"
BASE = BEDROCK / "alien1.model"
VARIANT_COUNT = 5

VARIANTS = [
    ("acid", (12, 26, 18), (77, 204, 91), (198, 255, 142)),
    ("bone", (30, 30, 26), (170, 159, 128), (255, 238, 188)),
    ("blood", (35, 8, 10), (169, 32, 34), (255, 111, 75)),
    ("steel", (10, 22, 35), (58, 132, 190), (174, 229, 255)),
    ("royal", (26, 14, 43), (119, 61, 181), (226, 166, 255)),
]


def model_number(path: Path) -> int | None:
    match = re.fullmatch(r"alien(\d+)\.model", path.name)
    return int(match.group(1)) if match else None


def lerp(a: int, b: int, t: float) -> int:
    return max(0, min(255, round(a + (b - a) * t)))


def recolor_png(png: bytes, shadow, mid, high) -> bytes:
    image = Image.open(io.BytesIO(png)).convert("RGBA")
    out = Image.new("RGBA", image.size)
    src = image.load()
    dst = out.load()

    for y in range(image.height):
        for x in range(image.width):
            r, g, b, a = src[x, y]
            if a == 0:
                dst[x, y] = (0, 0, 0, 0)
                continue

            luma = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0
            chroma = max(r, g, b) - min(r, g, b)

            # Keep claws/teeth readable instead of tinting every bright pixel hard.
            if luma > 0.72 and chroma < 42:
                tint = 0.22
                nr = lerp(r, high[0], tint)
                ng = lerp(g, high[1], tint)
                nb = lerp(b, high[2], tint)
            elif luma < 0.48:
                t = luma / 0.48
                nr = lerp(shadow[0], mid[0], t)
                ng = lerp(shadow[1], mid[1], t)
                nb = lerp(shadow[2], mid[2], t)
            else:
                t = (luma - 0.48) / 0.52
                nr = lerp(mid[0], high[0], t)
                ng = lerp(mid[1], high[1], t)
                nb = lerp(mid[2], high[2], t)

            dst[x, y] = (nr, ng, nb, a)

    buffer = io.BytesIO()
    out.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def shift_existing_models():
    models = sorted(
        ((model_number(path), path) for path in BEDROCK.glob("alien*.model") if model_number(path) is not None),
        reverse=True,
    )
    for number, path in models:
        if number is None or number <= 1:
            continue
        target = BEDROCK / f"alien{number + VARIANT_COUNT}.model"
        if target.exists():
            raise FileExistsError(f"Refusing to overwrite existing {target}")
        path.rename(target)


def write_variant(index: int, name: str, shadow, mid, high):
    target = BEDROCK / f"alien{index}.model"
    if target.exists():
        raise FileExistsError(f"Refusing to overwrite existing {target}")

    with zipfile.ZipFile(BASE, "r") as source:
        entries = {info.filename: source.read(info.filename) for info in source.infolist()}

    entries["model.png"] = recolor_png(entries["model.png"], shadow, mid, high)

    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as out:
        for filename, payload in entries.items():
            out.writestr(filename, payload)
        out.comment = f"alien1 {name} recolor".encode("utf-8")


def main():
    if not BASE.exists():
        raise FileNotFoundError(BASE)

    backup_dir = ROOT / "tools/backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup = backup_dir / "alien1.original.model.bak"
    if not backup.exists():
        shutil.copy2(BASE, backup)

    shift_existing_models()
    for offset, variant in enumerate(VARIANTS, start=2):
        write_variant(offset, *variant)

    total = len(list(BEDROCK.glob("alien*.model")))
    print(f"created {len(VARIANTS)} alien1 recolors as alien2-alien6")
    print(f"total alien*.model files: {total}")


if __name__ == "__main__":
    main()
