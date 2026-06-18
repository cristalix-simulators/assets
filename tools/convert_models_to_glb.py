from __future__ import annotations

import base64
import json
import math
import re
import struct
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BEDROCK = ROOT / 'resourcepack/assets/minecraft/bedrock'
OUT = ROOT / 'viewer/models'


def num(v):
    try:
        if isinstance(v, str) and v.startswith('query.'):
            return 0.0
        return float(v)
    except Exception:
        return 0.0


def vec3(v, fallback=(0, 0, 0)):
    if not isinstance(v, (list, tuple)):
        v = fallback
    vv = list(v) + [0, 0, 0]
    return [num(vv[0]), num(vv[1]), num(vv[2])]


def is_arm_bone(name: str | None) -> bool:
    return bool(re.search(r'(arm|hand|shoulder|bicep|forearm)', name or '', re.I))


def deg(v):
    return num(v) * math.pi / 180.0


def mat4_identity():
    return [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def mat4_mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def mat3_mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def translate(v):
    m = mat4_identity()
    m[0][3], m[1][3], m[2][3] = v[0], v[1], v[2]
    return m


def rot_xyz(rx, ry, rz):
    x, y, z = deg(rx), deg(ry), deg(rz)
    cx, sx = math.cos(x), math.sin(x)
    cy, sy = math.cos(y), math.sin(y)
    cz, sz = math.cos(z), math.sin(z)
    return [
        [cy * cz, -cy * sz, sy, 0.0],
        [cx * sz + sx * sy * cz, cx * cz - sx * sy * sz, -sx * cy, 0.0],
        [sx * sz - cx * sy * cz, sx * cz + cx * sy * sz, cx * cy, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def rotation_part(m):
    return [[m[i][j] for j in range(3)] for i in range(3)]


def transform_point(m, p):
    return [
        m[0][0] * p[0] + m[0][1] * p[1] + m[0][2] * p[2] + m[0][3],
        m[1][0] * p[0] + m[1][1] * p[1] + m[1][2] * p[2] + m[1][3],
        m[2][0] * p[0] + m[2][1] * p[1] + m[2][2] * p[2] + m[2][3],
    ]


def transform_dir(r, p):
    return [
        r[0][0] * p[0] + r[0][1] * p[1] + r[0][2] * p[2],
        r[1][0] * p[0] + r[1][1] * p[1] + r[1][2] * p[2],
        r[2][0] * p[0] + r[2][1] * p[1] + r[2][2] * p[2],
    ]


def anim_vector(channel, time):
    if not channel:
        return None
    if isinstance(channel, list):
        return vec3(channel)
    if isinstance(channel, dict):
        if isinstance(channel.get('vector'), list):
            return vec3(channel['vector'])
        if isinstance(channel.get('post'), list):
            return vec3(channel['post'])
        if channel.get('data_points') and isinstance(channel['data_points'], list):
            p = channel['data_points'][0]
            return [num(p.get('x')), num(p.get('y')), num(p.get('z'))]
        keys = sorted((float(k), k) for k in channel.keys() if re.fullmatch(r'-?\d+(\.\d+)?', str(k)))
        if keys:
            _, key = min(keys, key=lambda kv: abs(kv[0] - time))
            return anim_vector(channel[key], time)
    return None


def anim_group_name(name):
    n = str(name).lower()
    if n.startswith('animation.'):
        n = n[len('animation.'):]
    return n.split('.')[0]


def pose_groups(animation):
    groups = {}
    for name, anim in (animation or {}).get('animations', {}).items():
        groups.setdefault(anim_group_name(name), []).append(anim)
    return groups


def auto_pose_name(animation):
    groups = pose_groups(animation)
    for name in ['idle', 'walk', 'run', 'running', 'sprint', 'sprinting', 'swim', 'crawl']:
        if name in groups:
            return name
    return next(iter(groups), 'bind')


def signed_rotation(rot, bone_name):
    return [rot[0] if is_arm_bone(bone_name) else -rot[0], rot[1], rot[2]]


def pose_offsets(animation, pose):
    groups = pose_groups(animation)
    if pose == 'auto':
        pose = auto_pose_name(animation)
    if pose == 'bind' or pose not in groups:
        return {}
    out = {}
    for anim in groups[pose]:
        time = (num(anim.get('animation_length')) or num(anim.get('length'))) * 0.5
        for bone_name, channels in (anim.get('bones') or {}).items():
            rec = out.setdefault(bone_name, {'rotation': [0.0, 0.0, 0.0], 'position': [0.0, 0.0, 0.0]})
            rot = anim_vector(channels.get('rotation') if isinstance(channels, dict) else None, time)
            if rot:
                rot = signed_rotation(rot, bone_name)
                rec['rotation'] = [rec['rotation'][i] + rot[i] for i in range(3)]
            pos = anim_vector(channels.get('position') if isinstance(channels, dict) else None, time)
            if pos:
                rec['position'] = [rec['position'][i] + pos[i] for i in range(3)]
    return out


def expanded_uv(cube):
    uv = cube.get('uv')
    if uv is None:
        return {}
    if isinstance(uv, dict):
        return uv
    size = [abs(x) for x in vec3(cube.get('size'), (1, 1, 1))]
    x, y, z = size
    u, v = num(uv[0]), num(uv[1])
    return {
        'east': {'uv': [u, v + z], 'uv_size': [z, y]},
        'west': {'uv': [u + z + x, v + z], 'uv_size': [z, y]},
        'up': {'uv': [u + z, v], 'uv_size': [x, z]},
        'down': {'uv': [u + z + x, v], 'uv_size': [x, z]},
        'north': {'uv': [u + z, v + z], 'uv_size': [x, y]},
        'south': {'uv': [u + z + x + z, v + z], 'uv_size': [x, y]},
    }


def uv4(face, tex_w, tex_h):
    if not face:
        return [(0, 0), (1, 0), (1, 1), (0, 1)]
    u = face.get('uv', [0, 0])
    s = face.get('uv_size', [1, 1])
    u1, v1 = num(u[0]), num(u[1])
    u2, v2 = u1 + num(s[0]), v1 + num(s[1])
    left, right = min(u1, u2) / tex_w, max(u1, u2) / tex_w
    top, bottom = min(v1, v2) / tex_h, max(v1, v2) / tex_h
    return [(right, top), (left, top), (left, bottom), (right, bottom)]


# face: name, normal, corners in local cube coords [-x,+x], etc. Winding is adjusted for glTF front faces.
FACES = [
    ('east',  (1, 0, 0),  [(1, 1, 1), (1, 1, -1), (1, -1, -1), (1, -1, 1)]),
    ('west',  (-1, 0, 0), [(-1, 1, -1), (-1, 1, 1), (-1, -1, 1), (-1, -1, -1)]),
    ('up',    (0, 1, 0),  [(-1, 1, -1), (1, 1, -1), (1, 1, 1), (-1, 1, 1)]),
    ('down',  (0, -1, 0), [(-1, -1, 1), (1, -1, 1), (1, -1, -1), (-1, -1, -1)]),
    ('south', (0, 0, 1),  [(-1, 1, 1), (1, 1, 1), (1, -1, 1), (-1, -1, 1)]),
    ('north', (0, 0, -1), [(1, 1, -1), (-1, 1, -1), (-1, -1, -1), (1, -1, -1)]),
]


def add_cube(cube, bone_name, bone_matrix, bone_pivot, positions, normals, uvs, indices, tex_w, tex_h):
    size = vec3(cube.get('size'), (1, 1, 1))
    inflate = num(cube.get('inflate'))
    dims = [max(abs(size[i]) + inflate * 2, 0.001) for i in range(3)]
    origin = vec3(cube.get('origin'), (0, 0, 0))
    center = [origin[i] + size[i] / 2 for i in range(3)]
    if cube.get('rotation') is not None:
        pivot = vec3(cube.get('pivot'), bone_pivot)
        rot = signed_rotation(vec3(cube.get('rotation')), bone_name)
        matrix = mat4_mul(mat4_mul(bone_matrix, translate([pivot[i] - bone_pivot[i] for i in range(3)])), rot_xyz(*rot))
        matrix = mat4_mul(matrix, translate([center[i] - pivot[i] for i in range(3)]))
    else:
        matrix = mat4_mul(bone_matrix, translate([center[i] - bone_pivot[i] for i in range(3)]))
    rot = rotation_part(matrix)
    uv = expanded_uv(cube)
    for face_name, normal, corners in FACES:
        start = len(positions) // 3
        fuv = uv4(uv.get(face_name), tex_w, tex_h)
        n = transform_dir(rot, normal)
        nl = math.sqrt(sum(c * c for c in n)) or 1.0
        n = [c / nl for c in n]
        for corner, tuv in zip(corners, fuv):
            p = [corner[i] * dims[i] * 0.5 for i in range(3)]
            wp = transform_point(matrix, p)
            # glTF uses the same Y-up axes here; viewer camera handles presentation.
            positions.extend(wp)
            normals.extend(n)
            uvs.extend([tuv[0], tuv[1]])
        indices.extend([start, start + 1, start + 2, start, start + 2, start + 3])


def build_mesh(model, animation, pose='auto'):
    geom = model['minecraft:geometry'][0]
    desc = geom.get('description', {})
    tex_w, tex_h = desc.get('texture_width', 64), desc.get('texture_height', 64)
    bones = geom.get('bones', [])
    by_name = {b.get('name'): b for b in bones if b.get('name')}
    pivots = {name: vec3(b.get('pivot'), (0, 0, 0)) for name, b in by_name.items()}
    offsets = pose_offsets(animation, pose)
    world = {}

    def bone_world(name, stack=None):
        if name in world:
            return world[name]
        if stack is None:
            stack = set()
        if name in stack:
            return mat4_identity()
        stack.add(name)
        bone = by_name.get(name)
        if not bone:
            return mat4_identity()
        pivot = pivots[name]
        base_rot = signed_rotation(vec3(bone.get('rotation'), (0, 0, 0)), name)
        add_rot = (offsets.get(name) or {}).get('rotation', [0, 0, 0])
        rot = [base_rot[i] + add_rot[i] for i in range(3)]
        add_pos = (offsets.get(name) or {}).get('position', [0, 0, 0])
        parent = bone.get('parent')
        if parent in by_name:
            pp = pivots[parent]
            local_pos = [pivot[i] - pp[i] + add_pos[i] for i in range(3)]
            m = mat4_mul(bone_world(parent, stack), mat4_mul(translate(local_pos), rot_xyz(*rot)))
        else:
            m = mat4_mul(translate([pivot[i] + add_pos[i] for i in range(3)]), rot_xyz(*rot))
        world[name] = m
        stack.remove(name)
        return m

    positions, normals, uvs, indices = [], [], [], []
    for bone in bones:
        name = bone.get('name')
        bm = bone_world(name) if name in by_name else mat4_identity()
        bp = pivots.get(name, [0, 0, 0])
        for cube in bone.get('cubes', []) or []:
            add_cube(cube, name or '', bm, bp, positions, normals, uvs, indices, tex_w, tex_h)
    return positions, normals, uvs, indices


def align_floor_and_center(positions, target_size=12.0):
    xs = positions[0::3]; ys = positions[1::3]; zs = positions[2::3]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    min_z, max_z = min(zs), max(zs)
    size = max(max_x - min_x, max_y - min_y, max_z - min_z, 1.0)
    scale = target_size / size
    cx = (min_x + max_x) * 0.5
    cz = (min_z + max_z) * 0.5
    out = []
    for i in range(0, len(positions), 3):
        out.extend([(positions[i] - cx) * scale, (positions[i + 1] - min_y) * scale, (positions[i + 2] - cz) * scale])
    return out


def pad4(data: bytes, pad=b'\x00'):
    return data + pad * ((4 - len(data) % 4) % 4)


def write_glb(path, positions, normals, uvs, indices, png_bytes):
    positions = align_floor_and_center(positions)
    bin_blob = b''
    views = []

    def add_blob(blob, target=None):
        nonlocal bin_blob
        offset = len(bin_blob)
        bin_blob += pad4(blob)
        view = {'buffer': 0, 'byteOffset': offset, 'byteLength': len(blob)}
        if target:
            view['target'] = target
        views.append(view)
        return len(views) - 1

    pos_blob = struct.pack('<' + 'f' * len(positions), *positions)
    nrm_blob = struct.pack('<' + 'f' * len(normals), *normals)
    uv_blob = struct.pack('<' + 'f' * len(uvs), *uvs)
    idx_blob = struct.pack('<' + 'I' * len(indices), *indices)
    img_blob = png_bytes
    pos_view = add_blob(pos_blob, 34962)
    nrm_view = add_blob(nrm_blob, 34962)
    uv_view = add_blob(uv_blob, 34962)
    idx_view = add_blob(idx_blob, 34963)
    img_view = add_blob(img_blob)
    xs, ys, zs = positions[0::3], positions[1::3], positions[2::3]
    gltf = {
        'asset': {'version': '2.0', 'generator': 'AlienSimulator Bedrock GLB converter'},
        'scene': 0,
        'scenes': [{'nodes': [0]}],
        'nodes': [{'mesh': 0}],
        'meshes': [{'primitives': [{'attributes': {'POSITION': 0, 'NORMAL': 1, 'TEXCOORD_0': 2}, 'indices': 3, 'material': 0}]}],
        'buffers': [{'byteLength': len(bin_blob)}],
        'bufferViews': views,
        'accessors': [
            {'bufferView': pos_view, 'componentType': 5126, 'count': len(positions) // 3, 'type': 'VEC3', 'min': [min(xs), min(ys), min(zs)], 'max': [max(xs), max(ys), max(zs)]},
            {'bufferView': nrm_view, 'componentType': 5126, 'count': len(normals) // 3, 'type': 'VEC3'},
            {'bufferView': uv_view, 'componentType': 5126, 'count': len(uvs) // 2, 'type': 'VEC2'},
            {'bufferView': idx_view, 'componentType': 5125, 'count': len(indices), 'type': 'SCALAR'},
        ],
        'images': [{'bufferView': img_view, 'mimeType': 'image/png'}],
        'samplers': [{'magFilter': 9728, 'minFilter': 9728, 'wrapS': 33071, 'wrapT': 33071}],
        'textures': [{'sampler': 0, 'source': 0}],
        'materials': [{'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'roughnessFactor': 0.9, 'metallicFactor': 0}, 'alphaMode': 'MASK', 'alphaCutoff': 0.02, 'doubleSided': True}],
    }
    json_blob = pad4(json.dumps(gltf, separators=(',', ':')).encode('utf-8'), b' ')
    bin_blob = pad4(bin_blob)
    total = 12 + 8 + len(json_blob) + 8 + len(bin_blob)
    out = struct.pack('<4sII', b'glTF', 2, total)
    out += struct.pack('<I4s', len(json_blob), b'JSON') + json_blob
    out += struct.pack('<I4s', len(bin_blob), b'BIN\x00') + bin_blob
    path.write_bytes(out)


def convert_one(model_path: Path, pose='bind'):
    with zipfile.ZipFile(model_path) as z:
        model = json.loads(z.read('model.json'))
        png = z.read('model.png')
        animation = json.loads(z.read('model.animation')) if 'model.animation' in z.namelist() else None
    pos, nrm, uv, idx = build_mesh(model, animation, pose)
    out = OUT / (model_path.stem + '.glb')
    write_glb(out, pos, nrm, uv, idx, png)
    return out, len(pos) // 3, len(idx) // 3, pose


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for p in sorted(BEDROCK.glob('alien*.model'), key=lambda x: int(re.search(r'\d+', x.stem).group(0))):
        rows.append((p.name, *convert_one(p)))
    manifest = [{'name': name, 'file': f'models/{out.name}', 'vertices': verts, 'triangles': tris, 'pose': pose} for name, out, verts, tris, pose in rows]
    (OUT / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    print('converted', len(rows), 'models')
    for row in manifest[:5]:
        print(row)
    print('...')
    for row in manifest[-5:]:
        print(row)

if __name__ == '__main__':
    main()
