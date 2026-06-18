from __future__ import annotations

import re
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BEDROCK = ROOT / "resourcepack/assets/minecraft/bedrock"
TARGET = BEDROCK / "alien"
BACKUP = ROOT / "tools/backups/pruned_aliens"

REMOVE_NUMBERS = {
    7, 9, 12, 13, 17, 25, 28, 39, 42, 43, 47, 53, 54, 58,
    62, 63, 64, 66, 67, 69, 70, 71, 72,
}


def model_number(path: Path) -> int | None:
    match = re.fullmatch(r"alien(\d+)\.model", path.name)
    return int(match.group(1)) if match else None


def main():
    source_files = sorted(
        (path for path in BEDROCK.rglob("alien*.model") if model_number(path) is not None),
        key=lambda path: model_number(path),
    )
    if not source_files:
        raise FileNotFoundError(f"No alien*.model files found under {BEDROCK}")

    work = BEDROCK / "_alien_reindex_tmp"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    BACKUP.mkdir(parents=True, exist_ok=True)

    kept: list[Path] = []
    removed: list[Path] = []
    for path in source_files:
        number = model_number(path)
        if number in REMOVE_NUMBERS:
            backup_path = BACKUP / path.name
            shutil.copy2(path, backup_path)
            removed.append(path)
        else:
            kept.append(path)

    for new_number, old_path in enumerate(kept, start=1):
        shutil.copy2(old_path, work / f"alien{new_number}.model")

    for path in source_files:
        path.unlink()

    if TARGET.exists():
        shutil.rmtree(TARGET)
    TARGET.mkdir(parents=True)
    for path in sorted(work.glob("alien*.model"), key=lambda p: model_number(p) or 0):
        shutil.move(str(path), TARGET / path.name)
    shutil.rmtree(work)

    # Remove now-empty directories left by previous layouts, but keep the target.
    for directory in sorted(BEDROCK.rglob("*"), key=lambda p: len(p.parts), reverse=True):
        if directory == TARGET or not directory.is_dir():
            continue
        try:
            directory.rmdir()
        except OSError:
            pass

    print(f"removed {len(removed)} models: {sorted(REMOVE_NUMBERS)}")
    print(f"kept and reindexed {len(kept)} models into {TARGET}")


if __name__ == "__main__":
    main()
