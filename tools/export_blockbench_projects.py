from __future__ import annotations

import base64
import json
import re
import shutil
import uuid
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BEDROCK = ROOT / "resourcepack/assets/minecraft/bedrock"
OUT = ROOT / "viewer/blockbench"
PROJECTS = OUT / "projects"
RAW = OUT / "raw"

FACES = ("north", "east", "south", "west", "up", "down")


def model_sort_key(path: Path):
    alien_match = re.fullmatch(r"alien_(common|rare|epic|legendary|mythic)_(\d+)", path.stem)
    if alien_match:
        type_order = {"common": 0, "rare": 1, "epic": 2, "legendary": 3, "mythic": 4}
        return (path.parent.as_posix(), int(alien_match.group(2)), type_order[alien_match.group(1)], path.stem)
    alien_base_match = re.fullmatch(r"alien_(common|rare|epic|legendary|mythic)", path.stem)
    if alien_base_match:
        type_order = {"common": 0, "rare": 1, "epic": 2, "legendary": 3, "mythic": 4}
        return (path.parent.as_posix(), 0, type_order[alien_base_match.group(1)], path.stem)
    match = re.search(r"\d+", path.stem)
    number = int(match.group(0)) if match else 0
    return (path.parent.as_posix(), number, 0, path.stem)


def guid() -> str:
    return str(uuid.uuid4())


def vec3(value, fallback=(0, 0, 0)):
    if not isinstance(value, list):
        value = list(fallback)
    value = list(value) + [0, 0, 0]
    return [float(value[0]), float(value[1]), float(value[2])]


def face_uv(face):
    if not face:
        return {"uv": [0, 0, 0, 0], "texture": None}
    uv = face.get("uv", [0, 0])
    size = face.get("uv_size", [0, 0])
    out = {
        "uv": [uv[0], uv[1], uv[0] + size[0], uv[1] + size[1]],
        "texture": 0,
    }
    if face.get("uv_rotation") is not None:
        out["rotation"] = face["uv_rotation"]
    if face.get("material_instance") is not None:
        out["material_name"] = face["material_instance"]
    return out


def expand_box_uv(cube):
    uv = cube.get("uv")
    if isinstance(uv, dict):
        return None
    if not isinstance(uv, list):
        return None
    size = [abs(v) for v in vec3(cube.get("size"), (1, 1, 1))]
    x, y, z = size
    u, v = float(uv[0]), float(uv[1])
    return {
        "east": {"uv": [u, v + z], "uv_size": [z, y]},
        "west": {"uv": [u + z + x, v + z], "uv_size": [z, y]},
        "up": {"uv": [u + z, v], "uv_size": [x, z]},
        "down": {"uv": [u + z + x, v], "uv_size": [x, z]},
        "north": {"uv": [u + z, v + z], "uv_size": [x, y]},
        "south": {"uv": [u + z + x + z, v + z], "uv_size": [x, y]},
    }


def blockbench_cube(cube, group, color, bone):
    # Matches Blockbench's Bedrock parseCube: mirror X and invert X/Y rotations.
    size = vec3(cube.get("size"), (1, 1, 1))
    origin = vec3(cube.get("origin"), (0, 0, 0))
    from_xyz = [-(origin[0] + size[0]), origin[1], origin[2]]
    to_xyz = [from_xyz[0] + size[0], from_xyz[1] + size[1], from_xyz[2] + size[2]]
    pivot = vec3(cube.get("pivot"), cube.get("origin", bone.get("pivot", (0, 0, 0))))
    pivot[0] *= -1
    rotation = vec3(cube.get("rotation"), (0, 0, 0))
    rotation[0] *= -1
    rotation[1] *= -1

    item = {
        "name": cube.get("name") or group["name"],
        "type": "cube",
        "uuid": guid(),
        "from": from_xyz,
        "to": to_xyz,
        "origin": pivot,
        "color": color,
        "autouv": 0,
        "faces": {},
    }
    if any(abs(v) > 1e-8 for v in rotation):
        item["rotation"] = rotation
    inflate = cube.get("inflate", bone.get("inflate"))
    if isinstance(inflate, (int, float)) and inflate:
        item["inflate"] = inflate
    if cube.get("mirror", bone.get("mirror", False)):
        item["mirror_uv"] = True

    uv = cube.get("uv")
    if isinstance(uv, list):
        item["box_uv"] = True
        item["uv_offset"] = [uv[0], uv[1]]
        uv_faces = expand_box_uv(cube) or {}
    else:
        item["box_uv"] = False
        uv_faces = uv or {}

    for face in FACES:
        item["faces"][face] = face_uv(uv_faces.get(face))
    return item


def blockbench_group(bone, color):
    origin = vec3(bone.get("pivot"), (0, 0, 0))
    origin[0] *= -1
    rotation = vec3(bone.get("rotation"), (0, 0, 0))
    rotation[0] *= -1
    rotation[1] *= -1
    group = {
        "name": bone.get("name", "bone"),
        "uuid": guid(),
        "origin": origin,
        "rotation": rotation,
        "color": color,
        "children": [],
        "isOpen": False,
    }
    if bone.get("mirror") is True:
        group["mirror_uv"] = True
    if bone.get("reset") is True:
        group["reset"] = True
    if bone.get("binding") is not None:
        group["bedrock_binding"] = bone["binding"]
    return group


def build_outliner(groups_by_bone, bones):
    roots = []
    by_name = {bone.get("name"): bone for bone in bones if bone.get("name")}
    for bone in bones:
        name = bone.get("name")
        group = groups_by_bone[name]
        parent = bone.get("parent")
        node = {
            "uuid": group["uuid"],
            "isOpen": False,
            "children": group["children"],
        }
        if parent and parent in groups_by_bone:
            groups_by_bone[parent]["children"].append(node)
        elif parent and parent in by_name:
            roots.append(node)
        else:
            roots.append(node)
    return roots


def convert_model(path: Path):
    stem = path.stem
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        model = json.loads(z.read("model.json"))
        png = z.read("model.png")
        animation = z.read("model.animation") if "model.animation" in names else None
        texture_names = sorted(
            [name for name in names if re.fullmatch(r"texture(?:_[A-Za-z0-9]+)?\.png", name)],
            key=lambda name: (
                0 if name == "texture.png" else 1,
                int(re.search(r"\d+", name).group(0)) if re.search(r"\d+", name) else 10_000,
                name,
            ),
        )
        if not texture_names:
            texture_names = [f"{stem}.png"]
        texture_blobs = {
            name: (z.read(name) if name in names else png)
            for name in texture_names
        }

    geometry = model["minecraft:geometry"][0]
    desc = geometry.get("description", {})
    tex_w = int(desc.get("texture_width", 64))
    tex_h = int(desc.get("texture_height", 64))
    bones = geometry.get("bones", [])
    texture_uuid = guid()
    project_textures = []
    for index, (texture_name, texture_blob) in enumerate(texture_blobs.items()):
        current_uuid = texture_uuid if index == 0 else guid()
        project_textures.append(
            {
                "uuid": current_uuid,
                "name": texture_name,
                "id": str(index),
                "visible": index == 0,
                "saved": True,
                "internal": True,
                "mode": "bitmap",
                "width": tex_w,
                "height": tex_h,
                "uv_width": tex_w,
                "uv_height": tex_h,
                "source": "data:image/png;base64," + base64.b64encode(texture_blob).decode("ascii"),
            }
        )
    elements = []
    groups = []
    groups_by_bone = {}

    for index, bone in enumerate(bones):
        name = bone.get("name", f"bone_{index}")
        color = index % 8
        group = blockbench_group(bone, color)
        groups_by_bone[name] = group
        groups.append({k: v for k, v in group.items() if k != "children"})
        for cube in bone.get("cubes") or []:
            item = blockbench_cube(cube, group, color, bone)
            for face in item["faces"].values():
                if face.get("texture") is not None:
                    face["texture"] = texture_uuid
            elements.append(item)
            group["children"].append(item["uuid"])

    project = {
        "meta": {
            "format_version": "5.1",
            "model_format": "bedrock",
            "box_uv": False,
        },
        "name": stem,
        "geometry_name": desc.get("identifier", f"geometry.{stem}"),
        "texture_width": tex_w,
        "texture_height": tex_h,
        "visible_box": [4, 4, 0],
        "elements": elements,
        "groups": groups,
        "outliner": build_outliner(groups_by_bone, bones),
        "textures": project_textures,
    }

    project_path = PROJECTS / f"{stem}.bbmodel"
    project_path.write_text(json.dumps(project, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    raw_dir = RAW / stem
    raw_dir.mkdir(parents=True, exist_ok=True)
    (raw_dir / f"{stem}.geo.json").write_text(json.dumps(model, ensure_ascii=False, indent=2), encoding="utf-8")
    (raw_dir / f"{stem}.png").write_bytes(png)
    for texture_name, texture_blob in texture_blobs.items():
        (raw_dir / texture_name).write_bytes(texture_blob)
    if animation:
        (raw_dir / f"{stem}.animation.json").write_bytes(animation)
    return {
        "name": f"{stem}.model",
        "bbmodel": f"projects/{stem}.bbmodel",
        "geo": f"raw/{stem}/{stem}.geo.json",
        "texture": f"raw/{stem}/{next(iter(texture_blobs))}",
        "textures": [f"raw/{stem}/{name}" for name in texture_blobs],
        "bones": len(bones),
        "cubes": len(elements),
        "arm_bones": [
            b.get("name")
            for b in bones
            if re.search(r"(arm|hand|shoulder|bicep|forearm|fobackm|thumb|index|ring|pinky)", b.get("name", ""), re.I)
        ],
    }


def write_index(rows):
    cards = "\n".join(
        f'<article class="card"><h2>{r["name"]}</h2><p>{r["bones"]} bones / {r["cubes"]} cubes / {len(r["arm_bones"])} arm-hand bones</p>'
        f'<a href="{r["bbmodel"]}">Open .bbmodel</a><a href="{r["geo"]}">Raw geo.json</a></article>'
        for r in rows
    )
    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Blockbench Source Models</title>
  <style>
    body {{ margin: 0; font-family: Cambria, Georgia, serif; background: #101419; color: #edf7ff; }}
    header {{ position: sticky; top: 0; background: #101419ee; padding: 18px 24px; border-bottom: 1px solid #314150; }}
    h1 {{ margin: 0; font-size: 26px; }}
    p {{ color: #91a8bb; }}
    code {{ color: #f0f7ff; background: #0b1117; border: 1px solid #2f4455; border-radius: 8px; padding: 2px 6px; }}
    main {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 14px; padding: 20px; }}
    .card {{ border: 1px solid #2f4455; background: #17212b; border-radius: 14px; padding: 16px; }}
    .card h2 {{ margin: 0 0 8px; font-size: 18px; }}
    a {{ display: inline-block; margin: 8px 8px 0 0; color: #42f5d7; text-decoration: none; border: 1px solid #2f8076; border-radius: 999px; padding: 7px 10px; }}
  </style>
</head>
<body>
  <header>
    <h1>Blockbench Source Models</h1>
    <p>These are direct Blockbench projects generated from original model.json + embedded textures. Use them to verify geometry without GLB conversion.</p>
    <p>If the browser does not launch Blockbench from a link, run <code>viewer\\blockbench\\open_model.cmd 3</code> or replace <code>3</code> with any model number.</p>
  </header>
  <main>{cards}</main>
</body>
</html>
"""
    (OUT / "index.html").write_text(html, encoding="utf-8")
    (OUT / "manifest.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    if PROJECTS.exists():
        shutil.rmtree(PROJECTS)
    if RAW.exists():
        shutil.rmtree(RAW)
    PROJECTS.mkdir(parents=True, exist_ok=True)
    RAW.mkdir(parents=True, exist_ok=True)
    rows = []
    for path in sorted(BEDROCK.rglob("*.model"), key=model_sort_key):
        rows.append(convert_model(path))
    write_index(rows)
    print(f"exported {len(rows)} Blockbench projects to {PROJECTS}")
    for row in rows[:5]:
        print(row["name"], "arm-hand bones:", len(row["arm_bones"]))


if __name__ == "__main__":
    main()
