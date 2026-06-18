from __future__ import annotations

import io
import json
import re
import shutil
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ALIEN_DIR = ROOT / "resourcepack/assets/minecraft/bedrock/alien"
BACKUP_DIR = ROOT / "tools/backups/pre_normalize_aliens"
RESTORE_BACKUP_DIR = ROOT / "tools/backups/broken_normalized_aliens"


def model_number(path: Path) -> int:
    match = re.search(r"\d+", path.stem)
    return int(match.group(0)) if match else 0


def rewrite_visible_bounds(path: Path) -> None:
    with zipfile.ZipFile(path, "r") as zin:
        entries = [(info, zin.read(info.filename)) for info in zin.infolist()]
        comment = zin.comment

    rewritten = []
    for info, payload in entries:
        if info.filename == "model.json":
            model = json.loads(payload)
            for geometry in model.get("minecraft:geometry", []):
                desc = geometry.setdefault("description", {})
                desc["visible_bounds_width"] = 8
                desc["visible_bounds_height"] = 8
                desc["visible_bounds_offset"] = [0, 3, 0]
            payload = json.dumps(model, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        rewritten.append((info.filename, payload))

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zout:
        for filename, payload in rewritten:
            zout.writestr(filename, payload)
        zout.comment = comment
    path.write_bytes(buffer.getvalue())


def main() -> None:
    if not BACKUP_DIR.exists():
        raise FileNotFoundError(BACKUP_DIR)
    ALIEN_DIR.mkdir(parents=True, exist_ok=True)
    RESTORE_BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    restored = 0
    for source in sorted(BACKUP_DIR.glob("alien*.model"), key=model_number):
        target = ALIEN_DIR / source.name
        if target.exists():
            broken_backup = RESTORE_BACKUP_DIR / target.name
            if not broken_backup.exists():
                shutil.copy2(target, broken_backup)
        shutil.copy2(source, target)
        rewrite_visible_bounds(target)
        restored += 1

    print(f"restored {restored} models from {BACKUP_DIR}")
    print(f"broken normalized copies are in {RESTORE_BACKUP_DIR}")


if __name__ == "__main__":
    main()
