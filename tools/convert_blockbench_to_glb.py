from __future__ import annotations

import base64
import json
import math
import re
from pathlib import Path

from convert_models_to_glb import write_glb


ROOT = Path(__file__).resolve().parents[1]
PROJECTS = ROOT / "viewer/blockbench/projects"
OUT = ROOT / "viewer/models"

FACES = [
    ("east", (1, 0, 0), [(1, 1, 1), (1, 1, -1), (1, -1, -1), (1, -1, 1)]),
    ("west", (-1, 0, 0), [(-1, 1, -1), (-1, 1, 1), (-1, -1, 1), (-1, -1, -1)]),
    ("up", (0, 1, 0), [(-1, 1, -1), (1, 1, -1), (1, 1, 1), (-1, 1, 1)]),
    ("down", (0, -1, 0), [(-1, -1, 1), (1, -1, 1), (1, -1, -1), (-1, -1, -1)]),
    ("south", (0, 0, 1), [(-1, 1, 1), (1, 1, 1), (1, -1, 1), (-1, -1, 1)]),
    ("north", (0, 0, -1), [(1, 1, -1), (-1, 1, -1), (-1, -1, -1), (1, -1, -1)]),
]


def model_sort_key(path: Path):
    alien_match = re.fullmatch(r"alien_(common|rare|epic|legendary|mythic)_(\d+)", path.stem)
    if alien_match:
        type_order = {"common": 0, "rare": 1, "epic": 2, "legendary": 3, "mythic": 4}
        return (0, int(alien_match.group(2)), type_order[alien_match.group(1)], path.stem)
    alien_base_match = re.fullmatch(r"alien_(common|rare|epic|legendary|mythic)", path.stem)
    if alien_base_match:
        type_order = {"common": 0, "rare": 1, "epic": 2, "legendary": 3, "mythic": 4}
        return (0, 0, type_order[alien_base_match.group(1)], path.stem)
    match = re.search(r"\d+", path.stem)
    number = int(match.group(0)) if match else 0
    return (1, number == 0, number, path.stem)


def vec3(value, fallback=(0, 0, 0)):
    if not isinstance(value, list):
        value = list(fallback)
    value = list(value) + [0, 0, 0]
    return [float(value[0]), float(value[1]), float(value[2])]


def mat4_identity():
    return [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def mat4_mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def translate(v):
    m = mat4_identity()
    m[0][3], m[1][3], m[2][3] = v
    return m


def rot_xyz(rotation):
    x, y, z = [v * math.pi / 180.0 for v in vec3(rotation)]
    cx, sx = math.cos(x), math.sin(x)
    cy, sy = math.cos(y), math.sin(y)
    cz, sz = math.cos(z), math.sin(z)
    return [
        [cy * cz, -cy * sz, sy, 0.0],
        [cx * sz + sx * sy * cz, cx * cz - sx * sy * sz, -sx * cy, 0.0],
        [sx * sz - cx * sy * cz, sx * cz + cx * sy * sz, cx * cy, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def pivot_matrix(origin, rotation):
    origin = vec3(origin)
    return mat4_mul(mat4_mul(translate(origin), rot_xyz(rotation)), translate([-origin[0], -origin[1], -origin[2]]))


def transform_point(m, p):
    return [
        m[0][0] * p[0] + m[0][1] * p[1] + m[0][2] * p[2] + m[0][3],
        m[1][0] * p[0] + m[1][1] * p[1] + m[1][2] * p[2] + m[1][3],
        m[2][0] * p[0] + m[2][1] * p[1] + m[2][2] * p[2] + m[2][3],
    ]


def transform_dir(m, p):
    return [
        m[0][0] * p[0] + m[0][1] * p[1] + m[0][2] * p[2],
        m[1][0] * p[0] + m[1][1] * p[1] + m[1][2] * p[2],
        m[2][0] * p[0] + m[2][1] * p[1] + m[2][2] * p[2],
    ]


def face_uv(face, tex_w, tex_h):
    if not face or face.get("texture") is None:
        return None
    uv = face.get("uv", [0, 0, 0, 0])
    left, right = sorted([float(uv[0]), float(uv[2])])
    top, bottom = sorted([float(uv[1]), float(uv[3])])
    coords = [(right, top), (left, top), (left, bottom), (right, bottom)]
    rot = int(face.get("rotation") or 0) % 360
    steps = (rot // 90) % 4
    if steps:
        coords = coords[-steps:] + coords[:-steps]
    return [(u / tex_w, v / tex_h) for u, v in coords]


def add_cube(cube, matrix, positions, normals, uvs, indices, tex_w, tex_h):
    start_from = vec3(cube.get("from"))
    end_to = vec3(cube.get("to"), (1, 1, 1))
    inflate = float(cube.get("inflate") or 0)
    lo = [min(start_from[i], end_to[i]) - inflate for i in range(3)]
    hi = [max(start_from[i], end_to[i]) + inflate for i in range(3)]
    center = [(lo[i] + hi[i]) * 0.5 for i in range(3)]
    dims = [max(hi[i] - lo[i], 0.001) for i in range(3)]
    cube_matrix = matrix
    if cube.get("rotation"):
        cube_matrix = mat4_mul(matrix, pivot_matrix(cube.get("origin", center), cube.get("rotation")))

    faces = cube.get("faces") or {}
    for face_name, normal, corners in FACES:
        fuv = face_uv(faces.get(face_name), tex_w, tex_h)
        if fuv is None:
            continue
        start = len(positions) // 3
        n = transform_dir(cube_matrix, normal)
        nl = math.sqrt(sum(c * c for c in n)) or 1.0
        n = [c / nl for c in n]
        for corner, tuv in zip(corners, fuv):
            p = [center[i] + corner[i] * dims[i] * 0.5 for i in range(3)]
            positions.extend(transform_point(cube_matrix, p))
            normals.extend(n)
            uvs.extend([tuv[0], tuv[1]])
        indices.extend([start, start + 1, start + 2, start, start + 2, start + 3])


def decode_texture(project, texture_index=0):
    tex = project["textures"][texture_index]
    source = tex.get("source", "")
    if "," not in source:
        raise ValueError("Texture is not embedded")
    return base64.b64decode(source.split(",", 1)[1])


def texture_variants(project, stem: str):
    alien_match = re.fullmatch(r"alien_(common|rare|epic|legendary|mythic)", stem)
    if alien_match:
        variants = {}
        has_default_texture = any(tex.get("name") == "texture.png" for tex in project.get("textures", []))
        for index, tex in enumerate(project.get("textures", [])):
            name = tex.get("name", "")
            if name == "texture_1.png" and has_default_texture:
                continue
            if name == "texture.png":
                location = 1
                texture_key = "texture"
            else:
                match = re.fullmatch(r"texture_(\d+)\.png", name)
                if not match:
                    continue
                location = int(match.group(1))
                texture_key = f"texture_{location}"
            if 1 <= location <= 9:
                variants[location] = (f"{stem}_{location}", texture_key, index, f"{stem}_{location}.model")
        return [variants[location] for location in sorted(variants)]

    portal_match = re.fullmatch(r"portal(\d*)", stem)
    if portal_match:
        variants = {}
        base_number = int(portal_match.group(1) or 1)
        default_index = 0
        for index, tex in enumerate(project.get("textures", [])):
            if tex.get("name") == "texture.png":
                default_index = index
                break
        for index, tex in enumerate(project.get("textures", [])):
            match = re.fullmatch(r"texture_(\d+)\.png", tex.get("name", ""))
            if not match:
                continue
            number = int(match.group(1))
            texture_key = "texture" if number == base_number else f"texture_{number}"
            variants[number] = (f"portal{number}", texture_key, index, f"portal{number}.model")
        if variants:
            return [variants[number] for number in sorted(variants)]
        return [(stem, "texture", default_index, f"{stem}.model")]

    if stem in {"egg1", "egg_common"}:
        rarity_order = ["common", "rare", "epic"]
        variants = {}
        for index, tex in enumerate(project.get("textures", [])):
            name = tex.get("name", "")
            if name == "texture.png" or name == "texture_common.png":
                rarity = "common"
                texture_key = "texture"
            else:
                match = re.fullmatch(r"texture_(rare|epic)\.png", name)
                if not match:
                    continue
                rarity = match.group(1)
                texture_key = f"texture_{rarity}"
            variants[rarity] = (f"egg_{rarity}", texture_key, index, f"egg_{rarity}.model")
        return [variants[rarity] for rarity in rarity_order if rarity in variants]

    if stem in {"egg2", "egg_legendary"}:
        rarity_order = ["legendary", "mythic"]
        variants = {}
        for index, tex in enumerate(project.get("textures", [])):
            name = tex.get("name", "")
            if name == "texture.png" or name == "texture_legendary.png":
                rarity = "legendary"
                texture_key = "texture"
            else:
                match = re.fullmatch(r"texture_(mythic)\.png", name)
                if not match:
                    continue
                rarity = match.group(1)
                texture_key = f"texture_{rarity}"
            variants[rarity] = (f"egg_{rarity}", texture_key, index, f"egg_{rarity}.model")
        return [variants[rarity] for rarity in rarity_order if rarity in variants]

    return [(stem, "texture", 0, f"{stem}.model")]


def row_sort_key(row):
    alien_match = re.fullmatch(r"alien_(common|rare|epic|legendary|mythic)_(\d+)\.model", row["name"])
    if alien_match:
        type_order = {"common": 0, "rare": 1, "epic": 2, "legendary": 3, "mythic": 4}
        return (0, int(alien_match.group(2)), type_order[alien_match.group(1)], row["name"])
    portal_match = re.fullmatch(r"portal(\d+)\.model", row["name"])
    if portal_match:
        return (1, int(portal_match.group(1)), 0, row["name"])
    egg_match = re.fullmatch(r"egg_(common|rare|epic|legendary|mythic)\.model", row["name"])
    if egg_match:
        rarity_order = {"common": 0, "rare": 1, "epic": 2, "legendary": 3, "mythic": 4}
        return (2, rarity_order[egg_match.group(1)], 0, row["name"])
    match = re.search(r"\d+", row["name"])
    number = int(match.group(0)) if match else 0
    return (3, number == 0, number, row["name"])


def build_mesh(project):
    tex_w = int(project.get("texture_width") or project["textures"][0].get("uv_width") or 64)
    tex_h = int(project.get("texture_height") or project["textures"][0].get("uv_height") or 64)
    groups = {g["uuid"]: g for g in project.get("groups", [])}
    elements = {e["uuid"]: e for e in project.get("elements", [])}
    positions, normals, uvs, indices = [], [], [], []

    def walk(items, parent_matrix):
        for item in items:
            if isinstance(item, str):
                cube = elements.get(item)
                if cube:
                    add_cube(cube, parent_matrix, positions, normals, uvs, indices, tex_w, tex_h)
                continue
            group = groups.get(item.get("uuid"))
            if not group:
                continue
            matrix = mat4_mul(parent_matrix, pivot_matrix(group.get("origin"), group.get("rotation")))
            walk(item.get("children") or [], matrix)

    walk(project.get("outliner") or [], mat4_identity())
    return positions, normals, uvs, indices


def convert_one(path: Path):
    project = json.loads(path.read_text(encoding="utf-8"))
    positions, normals, uvs, indices = build_mesh(project)
    if not positions or not indices:
        return []
    rows = []
    for out_stem, texture_key, texture_index, display_name in texture_variants(project, path.stem):
        out = OUT / f"{out_stem}.glb"
        write_glb(out, positions, normals, uvs, indices, decode_texture(project, texture_index))
        row = {
            "name": display_name,
            "file": f"models/{out.name}",
            "vertices": len(positions) // 3,
            "triangles": len(indices) // 3,
            "pose": "blockbench-bind",
        }
        if (
            re.fullmatch(r"alien_(common|rare|epic|legendary|mythic)_\d+", out_stem)
            or re.fullmatch(r"portal\d+", out_stem)
            or re.fullmatch(r"egg_(common|rare|epic|legendary|mythic)", out_stem)
        ):
            row["source_model"] = f"{path.stem}.model"
            row["bedrock_texture"] = texture_key
        rows.append(row)
    return rows


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for stale in OUT.glob("*.glb"):
        stale.unlink()
    rows = []
    for path in sorted(PROJECTS.glob("*.bbmodel"), key=model_sort_key):
        rows.extend(convert_one(path))
    rows.sort(key=row_sort_key)
    (OUT / "manifest.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    for row in rows:
        glb = (ROOT / "viewer" / row["file"]).read_bytes()
        row["data"] = "data:model/gltf-binary;base64," + base64.b64encode(glb).decode("ascii")
    (OUT / "manifest.js").write_text("window.MODEL_MANIFEST = " + json.dumps(rows, separators=(",", ":")) + ";\n", encoding="utf-8")
    print("converted", len(rows), "model previews to GLB")
    for row in rows[:5]:
        print({key: value for key, value in row.items() if key != "data"})


if __name__ == "__main__":
    main()
