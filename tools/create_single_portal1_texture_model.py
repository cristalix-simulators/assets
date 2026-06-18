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
    backup = BACKUP_ROOT / f"before_single_portal1_texture_model_{stamp}"
    backup.mkdir(parents=True, exist_ok=False)
    for path in sorted(PORTAL_DIR.glob("portal*.model")):
        shutil.copy2(path, backup / path.name)
    if MANIFEST.exists():
        shutil.copy2(MANIFEST, backup / MANIFEST.name)
    return backup


def texture_source(number: int) -> tuple[Path, str]:
    if number == 1:
        return PORTAL_DIR / "portal1.model", "texture_1.png"
    if 2 <= number <= 5:
        return PORTAL_DIR / "portal2.model", f"texture_{number}.png"
    if 6 <= number <= 9:
        return PORTAL_DIR / "portal6.model", f"texture_{number}.png"
    if number == 10:
        return PORTAL_DIR / "portal10.model", "texture_10.png"
    raise ValueError(number)


def main() -> None:
    required = [PORTAL_DIR / name for name in ("portal1.model", "portal2.model", "portal6.model", "portal10.model")]
    missing = [str(path) for path in required if not path.exists()]
    if missing:
        raise FileNotFoundError("Missing consolidated portal source models:\n" + "\n".join(missing))

    backup = backup_existing()
    portal1_entries = read_zip(PORTAL_DIR / "portal1.model")
    entries = {
        name: data
        for name, data in portal1_entries.items()
        if not (name in {"model.png", "texture.png"} or (name.startswith("texture_") and name.endswith(".png")))
    }

    texture_1 = portal1_entries.get("texture_1.png", portal1_entries["model.png"])
    entries["model.png"] = portal1_entries["model.png"]
    entries["texture.png"] = texture_1
    entries["texture_1.png"] = texture_1

    rows = []
    for number in range(1, 11):
        source_path, texture_name = texture_source(number)
        source_entries = read_zip(source_path)
        texture_bytes = source_entries[texture_name]
        entries[f"texture_{number}.png"] = texture_bytes
        rows.append(
            {
                "portal": f"portal{number}.model",
                "model": "assets/minecraft/bedrock/portal/portal1.model",
                "bedrock_texture": "texture" if number == 1 else f"texture_{number}",
            }
        )

    write_zip(PORTAL_DIR / "portal1.model", entries)
    for number in (2, 6, 10):
        path = PORTAL_DIR / f"portal{number}.model"
        if path.exists():
            path.unlink()

    MANIFEST.write_text(json.dumps({"portals": rows}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("single_source=portal1.model")
    print("textures=10")
    print(f"backup={backup}")


if __name__ == "__main__":
    main()
