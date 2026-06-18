from __future__ import annotations

import json
import shutil
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PORTAL_DIR = ROOT / "resourcepack/assets/minecraft/bedrock/portal"
BACKUP_ROOT = ROOT / "tools/backups"
MANIFEST = PORTAL_DIR / "portal_texture_manifest.json"
GROUPS = {
    1: [1],
    2: [2, 3, 4, 5],
    6: [6, 7, 8, 9],
    10: [10],
}


def model_path(number: int) -> Path:
    return PORTAL_DIR / f"portal{number}.model"


def read_zip(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path, "r") as zf:
        return {name: zf.read(name) for name in zf.namelist()}


def write_zip(path: Path, entries: dict[str, bytes]) -> None:
    temp = path.with_suffix(path.suffix + ".tmp")
    with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    temp.replace(path)


def backup_existing() -> Path:
    stamp = time.strftime("%Y%m%d_%H%M%S")
    backup = BACKUP_ROOT / f"before_dynamic_portal_texture_models_{stamp}"
    backup.mkdir(parents=True, exist_ok=False)
    for number in range(1, 11):
        path = model_path(number)
        if path.exists():
            shutil.copy2(path, backup / path.name)
    return backup


def build_group(base_number: int, numbers: list[int]) -> list[dict[str, object]]:
    base_entries = read_zip(model_path(base_number))
    entries: dict[str, bytes] = {}

    for name, data in base_entries.items():
        if name in {"model.png", "texture.png"} or name.startswith("texture_") and name.endswith(".png"):
            continue
        entries[name] = data

    base_png = base_entries["model.png"]
    entries["model.png"] = base_png
    entries["texture.png"] = base_png
    rows = []
    for number in numbers:
        png = read_zip(model_path(number))["model.png"]
        entries[f"texture_{number}.png"] = png
        rows.append(
            {
                "portal": f"portal{number}.model",
                "model": f"assets/minecraft/bedrock/portal/portal{base_number}.model",
                "bedrock_texture": "texture" if number == base_number else f"texture_{number}",
            }
        )

    write_zip(model_path(base_number), entries)
    return rows


def main() -> None:
    if all(model_path(n).exists() for n in (1, 2, 6, 10)) and not any(model_path(n).exists() for n in (3, 4, 5, 7, 8, 9)):
        print("portal models are already consolidated")
        return

    missing = [str(model_path(n)) for n in range(1, 11) if not model_path(n).exists()]
    if missing:
        raise FileNotFoundError("Missing source portal variants:\n" + "\n".join(missing))

    backup = backup_existing()
    rows = []
    for base_number, numbers in GROUPS.items():
        rows.extend(build_group(base_number, numbers))

    for number in (3, 4, 5, 7, 8, 9):
        model_path(number).unlink()

    MANIFEST.write_text(json.dumps({"portals": rows}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"consolidated_groups={len(GROUPS)}")
    print(f"portal_rows={len(rows)}")
    print(f"backup={backup}")


if __name__ == "__main__":
    main()
