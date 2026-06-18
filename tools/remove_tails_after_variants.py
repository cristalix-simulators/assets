from __future__ import annotations

import io
import json
import re
import shutil
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ALIEN_DIR = ROOT / "resourcepack/assets/minecraft/bedrock/alien"
BACKUP_DIR = ROOT / "tools/backups/with_tails_before_strip"
KEEP_TAILS_THROUGH = 6


def model_number(path: Path) -> int:
    match = re.search(r"\d+", path.stem)
    return int(match.group(0)) if match else 0


def removed_tail_bones(bones: list[dict]) -> set[str]:
    by_name = {bone.get("name"): bone for bone in bones if bone.get("name")}
    remove = {
        name
        for name in by_name
        if re.search(r"tail", name, re.IGNORECASE)
    }

    changed = True
    while changed:
        changed = False
        for name, bone in by_name.items():
            if name in remove:
                continue
            if bone.get("parent") in remove:
                remove.add(name)
                changed = True

    return remove


def strip_model(path: Path) -> tuple[int, list[str]]:
    with zipfile.ZipFile(path, "r") as zin:
        entries = [(info.filename, zin.read(info.filename)) for info in zin.infolist()]
        comment = zin.comment

    removed: set[str] = set()
    rewritten = []
    for name, payload in entries:
        if name == "model.json":
            model = json.loads(payload)
            for geometry in model.get("minecraft:geometry", []):
                bones = geometry.get("bones", [])
                remove = removed_tail_bones(bones)
                if remove:
                    removed.update(remove)
                    geometry["bones"] = [bone for bone in bones if bone.get("name") not in remove]
            payload = json.dumps(model, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        elif name == "model.animation":
            animation = json.loads(payload)
            for anim in (animation.get("animations") or {}).values():
                channels = anim.get("bones")
                if isinstance(channels, dict):
                    for bone_name in list(channels):
                        if bone_name in removed:
                            del channels[bone_name]
            payload = json.dumps(animation, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        rewritten.append((name, payload))

    if not removed:
        return 0, []

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zout:
        for name, payload in rewritten:
            zout.writestr(name, payload)
        zout.comment = comment
    path.write_bytes(buffer.getvalue())
    return len(removed), sorted(removed)


def main() -> None:
    if not ALIEN_DIR.exists():
        raise FileNotFoundError(ALIEN_DIR)
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    rows = []
    for path in sorted(ALIEN_DIR.glob("alien*.model"), key=model_number):
        number = model_number(path)
        if number <= KEEP_TAILS_THROUGH:
            continue

        backup = BACKUP_DIR / path.name
        if not backup.exists():
            shutil.copy2(path, backup)
        count, names = strip_model(path)
        rows.append((path.name, count, names[:8]))

    removed_total = sum(row[1] for row in rows)
    print(f"processed {len(rows)} models after alien{KEEP_TAILS_THROUGH}")
    print(f"removed {removed_total} tail bones total")
    for name, count, sample in rows[:12]:
        print(name, count, sample)
    print(f"backup: {BACKUP_DIR}")


if __name__ == "__main__":
    main()
