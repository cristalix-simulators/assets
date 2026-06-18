from __future__ import annotations

import io
import json
import re
import shutil
import zipfile
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
ALIEN_DIR = ROOT / "resourcepack/assets/minecraft/bedrock/alien"
BACKUP_DIR = ROOT / "tools/backups/pre_normalize_aliens"
TARGET_MAX_DIMENSION = 64.0


def model_number(path: Path) -> int:
    match = re.search(r"\d+", path.stem)
    return int(match.group(0)) if match else 0


def scale_number(value: Any, scale: float, offset: float = 0.0) -> Any:
    if isinstance(value, (int, float)):
        return round((float(value) + offset) * scale, 5)
    return value


def scale_vec(value: Any, scale: float, offset=(0.0, 0.0, 0.0)) -> Any:
    if not isinstance(value, list):
        return value
    out = []
    for i, item in enumerate(value):
        if i < 3 and isinstance(item, (int, float)):
            out.append(round((float(item) + offset[i]) * scale, 5))
        else:
            out.append(item)
    return out


def scale_size(value: Any, scale: float) -> Any:
    if not isinstance(value, list):
        return value
    return [round(float(v) * scale, 5) if isinstance(v, (int, float)) else v for v in value]


def cube_bounds(model: dict) -> tuple[list[float], list[float]]:
    points = []
    for geo in model.get("minecraft:geometry", []):
        for bone in geo.get("bones", []):
            for cube in bone.get("cubes") or []:
                origin = cube.get("origin", [0, 0, 0])
                size = cube.get("size", [0, 0, 0])
                if not isinstance(origin, list) or not isinstance(size, list):
                    continue
                origin = (origin + [0, 0, 0])[:3]
                size = (size + [0, 0, 0])[:3]
                for dx in (0, size[0]):
                    for dy in (0, size[1]):
                        for dz in (0, size[2]):
                            points.append([origin[0] + dx, origin[1] + dy, origin[2] + dz])
    if not points:
        return [0, 0, 0], [1, 1, 1]
    mins = [min(p[i] for p in points) for i in range(3)]
    maxs = [max(p[i] for p in points) for i in range(3)]
    return mins, maxs


def scale_animation_value(value: Any, scale: float) -> Any:
    if isinstance(value, list):
        return scale_size(value, scale)
    if isinstance(value, dict):
        for key in ("vector", "post", "pre"):
            if key in value:
                value[key] = scale_animation_value(value[key], scale)
        if isinstance(value.get("data_points"), list):
            for point in value["data_points"]:
                for axis in ("x", "y", "z"):
                    if isinstance(point.get(axis), (int, float)):
                        point[axis] = round(float(point[axis]) * scale, 5)
        for key, nested in list(value.items()):
            if re.fullmatch(r"-?\d+(\.\d+)?", str(key)):
                value[key] = scale_animation_value(nested, scale)
    return value


def normalize_model(model: dict, scale: float, offset: tuple[float, float, float]) -> None:
    for geo in model.get("minecraft:geometry", []):
        desc = geo.setdefault("description", {})
        desc["visible_bounds_width"] = 8
        desc["visible_bounds_height"] = 8
        desc["visible_bounds_offset"] = [0, 3, 0]

        for bone in geo.get("bones", []):
            if "pivot" in bone:
                bone["pivot"] = scale_vec(bone["pivot"], scale, offset)
            if isinstance(bone.get("bind_pose_rotation"), list):
                bone["bind_pose_rotation"] = scale_size(bone["bind_pose_rotation"], 1.0)
            for locator in (bone.get("locators") or {}).values():
                if isinstance(locator, list):
                    locator[:] = scale_vec(locator, scale, offset)
                elif isinstance(locator, dict) and "offset" in locator:
                    locator["offset"] = scale_vec(locator["offset"], scale, offset)
            for mesh in bone.get("texture_meshes") or []:
                if "position" in mesh:
                    mesh["position"] = scale_vec(mesh["position"], scale, offset)
                if "local_pivot" in mesh:
                    mesh["local_pivot"] = scale_size(mesh["local_pivot"], scale)
                if "scale" in mesh:
                    mesh["scale"] = scale_size(mesh["scale"], scale)
            for cube in bone.get("cubes") or []:
                if "origin" in cube:
                    cube["origin"] = scale_vec(cube["origin"], scale, offset)
                if "size" in cube:
                    cube["size"] = scale_size(cube["size"], scale)
                if "pivot" in cube:
                    cube["pivot"] = scale_vec(cube["pivot"], scale, offset)
                if isinstance(cube.get("inflate"), (int, float)):
                    cube["inflate"] = round(float(cube["inflate"]) * scale, 5)


def normalize_animation(animation: dict | None, scale: float) -> None:
    if not animation:
        return
    for anim in (animation.get("animations") or {}).values():
        for channels in (anim.get("bones") or {}).values():
            if not isinstance(channels, dict):
                continue
            if "position" in channels:
                channels["position"] = scale_animation_value(channels["position"], scale)


def rewrite_archive(path: Path) -> tuple[float, tuple[float, float, float]]:
    with zipfile.ZipFile(path, "r") as zin:
        entries = {info.filename: zin.read(info.filename) for info in zin.infolist()}
        comment = zin.comment

    model = json.loads(entries["model.json"])
    mins, maxs = cube_bounds(model)
    dims = [maxs[i] - mins[i] for i in range(3)]
    max_dim = max(max(dims), 1.0)
    scale = TARGET_MAX_DIMENSION / max_dim
    center_x = (mins[0] + maxs[0]) * 0.5
    center_z = (mins[2] + maxs[2]) * 0.5
    offset = (-center_x, -mins[1], -center_z)

    normalize_model(model, scale, offset)
    entries["model.json"] = json.dumps(model, ensure_ascii=False, separators=(",", ":")).encode("utf-8")

    if "model.animation" in entries:
        animation = json.loads(entries["model.animation"])
        normalize_animation(animation, scale)
        entries["model.animation"] = json.dumps(animation, ensure_ascii=False, separators=(",", ":")).encode("utf-8")

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zout:
        for filename, payload in entries.items():
            zout.writestr(filename, payload)
        zout.comment = comment
    path.write_bytes(buffer.getvalue())
    return scale, offset


def main():
    raise SystemExit(
        "disabled: geometry normalization breaks Bedrock bone pivots; "
        "use restore_pre_normalized_aliens.py and viewer display normalization instead"
    )
    if not ALIEN_DIR.exists():
        raise FileNotFoundError(ALIEN_DIR)
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    rows = []
    for path in sorted(ALIEN_DIR.glob("alien*.model"), key=model_number):
        backup = BACKUP_DIR / path.name
        if not backup.exists():
            shutil.copy2(path, backup)
        scale, offset = rewrite_archive(path)
        rows.append((path.name, scale, offset))

    print(f"normalized {len(rows)} models to max dimension {TARGET_MAX_DIMENSION}")
    for row in rows[:8]:
        print(row)


if __name__ == "__main__":
    main()
