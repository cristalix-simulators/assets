from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "tools/extracted_newworld_incubator_candidates/assets/newworld"
OUT = ROOT / "resourcepack/assets/minecraft/bedrock/incubator/incubator.model"


def main() -> None:
    geo_path = SRC / "geo/block/machine/fossil_grinder.geo.json"
    texture_path = SRC / "textures/block/artificial/machine/grinder.png"
    animation_path = SRC / "animations/block/machines/fossil_grinder.animation.json"
    if not geo_path.exists():
        raise FileNotFoundError(geo_path)
    if not texture_path.exists():
        raise FileNotFoundError(texture_path)

    model = json.loads(geo_path.read_text(encoding="utf-8"))
    for geometry in model.get("minecraft:geometry", []):
        desc = geometry.setdefault("description", {})
        desc["identifier"] = "geometry.incubator"
        desc["visible_bounds_width"] = 4
        desc["visible_bounds_height"] = 3
        desc["visible_bounds_offset"] = [0, 1.2, 0]

    payloads = {
        "model.json": json.dumps(model, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
        "model.png": texture_path.read_bytes(),
    }
    if animation_path.exists():
        payloads["model.animation"] = animation_path.read_bytes()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for name, payload in payloads.items():
            zf.writestr(name, payload)
    OUT.write_bytes(buffer.getvalue())
    print(f"wrote {OUT.relative_to(ROOT).as_posix()} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
