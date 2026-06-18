from __future__ import annotations

import json
import re
import shutil
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALIEN_DIR = ROOT / "resourcepack/assets/minecraft/bedrock/alien"
MANIFEST = ROOT / "resourcepack/aliensimulator_simpleblocks_manifest.json"
BACKUP_ROOT = ROOT / "tools/backups"
TYPES = ("common", "rare", "epic", "legendary", "mythic")


def read_entry(model_path: Path, name: str) -> bytes:
    with zipfile.ZipFile(model_path, "r") as zf:
        return zf.read(name)


def read_entries(model_path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(model_path, "r") as zf:
        return {name: zf.read(name) for name in zf.namelist()}


def write_model(path: Path, entries: dict[str, bytes]) -> None:
    temp = path.with_suffix(path.suffix + ".tmp")
    with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    temp.replace(path)


def make_backup(paths: list[Path]) -> Path:
    stamp = time.strftime("%Y%m%d_%H%M%S")
    backup = BACKUP_ROOT / f"before_dynamic_alien_texture_models_{stamp}"
    backup.mkdir(parents=True, exist_ok=False)
    for path in paths:
        if path.exists():
            shutil.copy2(path, backup / path.name)
    return backup


def create_dynamic_models() -> tuple[Path, int]:
    old_paths = [ALIEN_DIR / f"alien_{kind}_{loc}.model" for loc in range(1, 10) for kind in TYPES]
    missing = [str(path) for path in old_paths if not path.exists()]
    if missing:
        dynamic_paths = [ALIEN_DIR / f"alien_{kind}.model" for kind in TYPES]
        if all(path.exists() for path in dynamic_paths):
            return BACKUP_ROOT, 0
        raise FileNotFoundError("Missing source alien variants:\n" + "\n".join(missing))

    backup = make_backup(old_paths)
    created = 0
    for kind in TYPES:
        source = ALIEN_DIR / f"alien_{kind}_1.model"
        source_entries = read_entries(source)
        entries: dict[str, bytes] = {}
        entries["model.json"] = source_entries["model.json"]
        if "model.animation" in source_entries:
            entries["model.animation"] = source_entries["model.animation"]

        base_png = source_entries["model.png"]
        entries["model.png"] = base_png
        entries["texture.png"] = base_png
        entries["texture_1.png"] = base_png
        for loc in range(2, 10):
            variant = ALIEN_DIR / f"alien_{kind}_{loc}.model"
            entries[f"texture_{loc}.png"] = read_entry(variant, "model.png")

        write_model(ALIEN_DIR / f"alien_{kind}.model", entries)
        created += 1

    for path in old_paths:
        path.unlink()
    return backup, created


def update_manifest() -> int:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8-sig"))
    pattern = re.compile(r"^assets/minecraft/bedrock/alien/alien_(common|rare|epic|legendary|mythic)_(\d+)\.model$")
    changed = 0
    for block in manifest.get("blocks", []):
        model = block.get("model", "")
        match = pattern.fullmatch(model)
        if not match:
            continue
        kind, loc_text = match.groups()
        loc = int(loc_text)
        block["model"] = f"assets/minecraft/bedrock/alien/alien_{kind}.model"
        block["bedrock_texture"] = "texture" if loc == 1 else f"texture_{loc}"
        block["alien_location"] = loc
        changed += 1
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return changed


def main() -> None:
    backup, created = create_dynamic_models()
    changed = update_manifest()
    print(f"created_dynamic_models={created}")
    print(f"manifest_alien_rows_updated={changed}")
    print(f"backup={backup}")


if __name__ == "__main__":
    main()
