from __future__ import annotations

import io
import re
import shutil
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ALIEN_DIR = ROOT / "resourcepack/assets/minecraft/bedrock/alien"
BACKUP_DIR = ROOT / "tools/backups/with_animations_before_strip"
KEEP_ANIMATIONS_THROUGH = 6


def model_number(path: Path) -> int:
    match = re.search(r"\d+", path.stem)
    return int(match.group(0)) if match else 0


def strip_animation(path: Path) -> bool:
    with zipfile.ZipFile(path, "r") as zin:
        entries = [(info.filename, zin.read(info.filename)) for info in zin.infolist()]
        comment = zin.comment

    filtered = [(name, payload) for name, payload in entries if name != "model.animation"]
    if len(filtered) == len(entries):
        return False

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zout:
        for name, payload in filtered:
            zout.writestr(name, payload)
        zout.comment = comment
    path.write_bytes(buffer.getvalue())
    return True


def main() -> None:
    if not ALIEN_DIR.exists():
        raise FileNotFoundError(ALIEN_DIR)
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    stripped = []
    kept = []
    for path in sorted(ALIEN_DIR.glob("alien*.model"), key=model_number):
        number = model_number(path)
        if number <= KEEP_ANIMATIONS_THROUGH:
            kept.append(path.name)
            continue

        backup = BACKUP_DIR / path.name
        if not backup.exists():
            shutil.copy2(path, backup)
        if strip_animation(path):
            stripped.append(path.name)

    print(f"kept animations: {', '.join(kept)}")
    print(f"stripped animations from {len(stripped)} models")
    print(f"backup: {BACKUP_DIR}")


if __name__ == "__main__":
    main()
