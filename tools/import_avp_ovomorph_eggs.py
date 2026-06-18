from __future__ import annotations

import io
import json
import shutil
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "tools/extracted_avp_ovomorph/assets/avp_alien"
OUT_DIR = ROOT / "resourcepack/assets/minecraft/bedrock/egg"
BACKUP_DIR = ROOT / "tools/backups/procedural_eggs_before_avp"


EGGS = [
    ("egg_common", "geo/entity/ovomorph.geo.json", "textures/entity/ovomorph.png"),
    ("egg_rare", "geo/entity/ovomorph.geo.json", "textures/entity/nether_ovomorph.png"),
    ("egg_epic", "geo/entity/ovomorph.geo.json", "textures/entity/aberrant_ovomorph.png"),
    ("egg_legendary", "geo/entity/royal_ovomorph.geo.json", "textures/entity/royal_ovomorph.png"),
    ("egg_mythic", "geo/entity/royal_ovomorph.geo.json", "textures/entity/royal_nether_ovomorph.png"),
]


def load_model(path: Path, identifier: str) -> bytes:
    model = json.loads(path.read_text(encoding="utf-8"))
    for geometry in model.get("minecraft:geometry", []):
        desc = geometry.setdefault("description", {})
        desc["identifier"] = f"geometry.{identifier}"
        desc["visible_bounds_width"] = 3
        desc["visible_bounds_height"] = 3
        desc["visible_bounds_offset"] = [0, 1.2, 0]
    return json.dumps(model, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def write_model(name: str, geo_rel: str, texture_rel: str) -> None:
    geo = SRC / geo_rel
    texture = SRC / texture_rel
    animation = SRC / "animations/entity/ovomorph.animation.json"
    if not geo.exists():
        raise FileNotFoundError(geo)
    if not texture.exists():
        raise FileNotFoundError(texture)

    target = OUT_DIR / f"{name}.model"
    target.parent.mkdir(parents=True, exist_ok=True)
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    if target.exists():
        backup = BACKUP_DIR / target.name
        if not backup.exists():
            shutil.copy2(target, backup)

    payloads = {
        "model.json": load_model(geo, name),
        "model.png": texture.read_bytes(),
    }
    if animation.exists():
        payloads["model.animation"] = animation.read_bytes()

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for filename, payload in payloads.items():
            zf.writestr(filename, payload)
    target.write_bytes(buffer.getvalue())
    print(f"wrote {target.relative_to(ROOT).as_posix()} from {geo_rel} + {texture_rel}")


def main() -> None:
    for row in EGGS:
        write_model(*row)
    print(f"backup: {BACKUP_DIR}")


if __name__ == "__main__":
    main()
