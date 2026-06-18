from __future__ import annotations

import argparse
import io
import json
import math
import struct
import zipfile
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

from PIL import Image


COMPONENT_FORMATS = {
    5120: ("b", 1),
    5121: ("B", 1),
    5122: ("h", 2),
    5123: ("H", 2),
    5125: ("I", 4),
    5126: ("f", 4),
}

TYPE_SIZES = {
    "SCALAR": 1,
    "VEC2": 2,
    "VEC3": 3,
    "VEC4": 4,
    "MAT4": 16,
}

IDENTITY_4 = [
    [1.0, 0.0, 0.0, 0.0],
    [0.0, 1.0, 0.0, 0.0],
    [0.0, 0.0, 1.0, 0.0],
    [0.0, 0.0, 0.0, 1.0],
]


def clean_number(value: float) -> float | int:
    value = round(float(value), 6)
    if value == -0.0:
        value = 0.0
    if value.is_integer():
        return int(value)
    return value


def clean_vec(values: Iterable[float]) -> List[float | int]:
    return [clean_number(value) for value in values]


def read_glb(path: Path) -> Tuple[Dict[str, Any], bytes]:
    data = path.read_bytes()
    magic, version, length = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF" or version != 2 or length != len(data):
        raise ValueError(f"{path} is not a valid GLB 2.0 file")

    json_chunk = None
    bin_chunk = None
    offset = 12
    while offset < len(data):
        chunk_length, chunk_type = struct.unpack_from("<I4s", data, offset)
        offset += 8
        chunk = data[offset : offset + chunk_length]
        offset += chunk_length
        if chunk_type == b"JSON":
            json_chunk = chunk
        elif chunk_type == b"BIN\x00":
            bin_chunk = chunk

    if json_chunk is None or bin_chunk is None:
        raise ValueError(f"{path} must contain JSON and BIN chunks")
    return json.loads(json_chunk.decode("utf-8")), bin_chunk


def matrix_from_gltf(values: List[float] | None) -> List[List[float]]:
    if not values:
        return [row[:] for row in IDENTITY_4]
    # glTF stores matrices column-major. Convert to row-major for local math.
    return [[float(values[column * 4 + row]) for column in range(4)] for row in range(4)]


def mat4_mul(a: List[List[float]], b: List[List[float]]) -> List[List[float]]:
    return [
        [sum(a[row][k] * b[k][column] for k in range(4)) for column in range(4)]
        for row in range(4)
    ]


def mat4_translate(values: List[float]) -> List[List[float]]:
    out = [row[:] for row in IDENTITY_4]
    out[0][3], out[1][3], out[2][3] = values
    return out


def quat_to_mat4(values: List[float]) -> List[List[float]]:
    x, y, z, w = values
    xx, yy, zz = x * x, y * y, z * z
    xy, xz, yz = x * y, x * z, y * z
    wx, wy, wz = w * x, w * y, w * z
    return [
        [1 - 2 * (yy + zz), 2 * (xy - wz), 2 * (xz + wy), 0.0],
        [2 * (xy + wz), 1 - 2 * (xx + zz), 2 * (yz - wx), 0.0],
        [2 * (xz - wy), 2 * (yz + wx), 1 - 2 * (xx + yy), 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def mat4_scale(values: List[float]) -> List[List[float]]:
    out = [row[:] for row in IDENTITY_4]
    out[0][0], out[1][1], out[2][2] = values
    return out


def node_matrix(node: Dict[str, Any]) -> List[List[float]]:
    if "matrix" in node:
        return matrix_from_gltf(node["matrix"])
    translation = mat4_translate([float(v) for v in node.get("translation", [0, 0, 0])])
    rotation = quat_to_mat4([float(v) for v in node.get("rotation", [0, 0, 0, 1])])
    scale = mat4_scale([float(v) for v in node.get("scale", [1, 1, 1])])
    return mat4_mul(mat4_mul(translation, rotation), scale)


def transform_point(matrix: List[List[float]], point: List[float]) -> List[float]:
    return [
        matrix[0][0] * point[0] + matrix[0][1] * point[1] + matrix[0][2] * point[2] + matrix[0][3],
        matrix[1][0] * point[0] + matrix[1][1] * point[1] + matrix[1][2] * point[2] + matrix[1][3],
        matrix[2][0] * point[0] + matrix[2][1] * point[1] + matrix[2][2] * point[2] + matrix[2][3],
    ]


def transform_normal(matrix: List[List[float]], normal: List[float]) -> List[float]:
    transformed = [
        matrix[0][0] * normal[0] + matrix[0][1] * normal[1] + matrix[0][2] * normal[2],
        matrix[1][0] * normal[0] + matrix[1][1] * normal[1] + matrix[1][2] * normal[2],
        matrix[2][0] * normal[0] + matrix[2][1] * normal[1] + matrix[2][2] * normal[2],
    ]
    length = math.sqrt(sum(value * value for value in transformed)) or 1.0
    return [value / length for value in transformed]


def det3(matrix: List[List[float]]) -> float:
    a = matrix
    return (
        a[0][0] * (a[1][1] * a[2][2] - a[1][2] * a[2][1])
        - a[0][1] * (a[1][0] * a[2][2] - a[1][2] * a[2][0])
        + a[0][2] * (a[1][0] * a[2][1] - a[1][1] * a[2][0])
    )


def accessor_values(gltf: Dict[str, Any], bin_chunk: bytes, accessor_index: int) -> List[List[float]]:
    accessor = gltf["accessors"][accessor_index]
    view = gltf["bufferViews"][accessor["bufferView"]]
    fmt, component_size = COMPONENT_FORMATS[accessor["componentType"]]
    component_count = TYPE_SIZES[accessor["type"]]
    count = accessor["count"]
    byte_offset = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    stride = view.get("byteStride", component_size * component_count)
    struct_fmt = "<" + fmt * component_count

    values: List[List[float]] = []
    for index in range(count):
        offset = byte_offset + index * stride
        values.append(list(struct.unpack_from(struct_fmt, bin_chunk, offset)))
    return values


def accessor_scalars(gltf: Dict[str, Any], bin_chunk: bytes, accessor_index: int) -> List[int]:
    return [int(value[0]) for value in accessor_values(gltf, bin_chunk, accessor_index)]


def image_bytes(gltf: Dict[str, Any], bin_chunk: bytes, image_index: int) -> bytes:
    image = gltf["images"][image_index]
    if "bufferView" not in image:
        raise ValueError("Only embedded GLB images are supported")
    view = gltf["bufferViews"][image["bufferView"]]
    start = view.get("byteOffset", 0)
    end = start + view["byteLength"]
    return bin_chunk[start:end]


def base_color_image(gltf: Dict[str, Any], bin_chunk: bytes) -> bytes:
    material = gltf.get("materials", [{}])[0]
    pbr = material.get("pbrMetallicRoughness", {})
    texture_ref = pbr.get("baseColorTexture") or material.get("emissiveTexture")
    if not texture_ref:
        raise ValueError("GLB has no baseColorTexture or emissiveTexture to use as model.png")
    texture = gltf["textures"][texture_ref["index"]]
    return image_bytes(gltf, bin_chunk, texture["source"])


def world_matrices(gltf: Dict[str, Any]) -> Dict[int, List[List[float]]]:
    scene = gltf["scenes"][gltf.get("scene", 0)]
    nodes = gltf.get("nodes", [])
    world: Dict[int, List[List[float]]] = {}

    def walk(index: int, parent: List[List[float]]) -> None:
        matrix = mat4_mul(parent, node_matrix(nodes[index]))
        world[index] = matrix
        for child in nodes[index].get("children", []):
            walk(child, matrix)

    for root in scene.get("nodes", []):
        walk(root, [row[:] for row in IDENTITY_4])
    return world


def normalize_positions(positions: List[List[float]], target_size: float) -> List[List[float]]:
    mins = [min(point[axis] for point in positions) for axis in range(3)]
    maxs = [max(point[axis] for point in positions) for axis in range(3)]
    source_size = max(maxs[axis] - mins[axis] for axis in range(3)) or 1.0
    scale = target_size / source_size
    center_x = (mins[0] + maxs[0]) * 0.5
    center_z = (mins[2] + maxs[2]) * 0.5
    floor_y = mins[1]
    return [
        [(point[0] - center_x) * scale, (point[1] - floor_y) * scale, (point[2] - center_z) * scale]
        for point in positions
    ]


def build_mesh(
    gltf: Dict[str, Any],
    bin_chunk: bytes,
    target_size: float,
) -> Tuple[List[List[float]], List[List[float]], List[List[float]], List[List[List[int]]]]:
    matrices = world_matrices(gltf)
    positions: List[List[float]] = []
    normals: List[List[float]] = []
    uvs: List[List[float]] = []
    polys: List[List[List[int]]] = []

    nodes = gltf.get("nodes", [])
    for node_index, node in enumerate(nodes):
        if "mesh" not in node:
            continue
        matrix = matrices[node_index]
        reverse_winding = det3(matrix) < 0
        mesh = gltf["meshes"][node["mesh"]]
        for primitive in mesh.get("primitives", []):
            if primitive.get("mode", 4) != 4:
                raise ValueError("Only triangle-list GLB primitives are supported")
            attrs = primitive["attributes"]
            source_positions = accessor_values(gltf, bin_chunk, attrs["POSITION"])
            source_normals = accessor_values(gltf, bin_chunk, attrs.get("NORMAL", attrs["POSITION"]))
            source_uvs = accessor_values(gltf, bin_chunk, attrs["TEXCOORD_0"])
            indices = accessor_scalars(gltf, bin_chunk, primitive["indices"])

            index_offset = len(positions)
            positions.extend(transform_point(matrix, point[:3]) for point in source_positions)
            normals.extend(transform_normal(matrix, normal[:3]) for normal in source_normals)
            uvs.extend([uv[0], uv[1]] for uv in source_uvs)

            for offset in range(0, len(indices), 3):
                tri = [indices[offset], indices[offset + 1], indices[offset + 2]]
                if reverse_winding:
                    tri = [tri[0], tri[2], tri[1]]
                polys.append(
                    [
                        [index_offset + vertex, index_offset + vertex, index_offset + vertex]
                        for vertex in tri
                    ]
                )

    if not positions:
        raise ValueError("GLB contains no mesh primitives")

    return normalize_positions(positions, target_size), normals, uvs, polys


def build_geometry(
    identifier: str,
    texture_width: int,
    texture_height: int,
    positions: List[List[float]],
    normals: List[List[float]],
    uvs: List[List[float]],
    polys: List[List[List[int]]],
) -> Dict[str, Any]:
    max_y = max(point[1] for point in positions)
    max_xz = max(
        max(abs(point[0]) for point in positions) * 2,
        max(abs(point[2]) for point in positions) * 2,
    )
    return {
        "format_version": "1.21.0",
        "minecraft:geometry": [
            {
                "description": {
                    "identifier": f"geometry.{identifier}",
                    "texture_width": texture_width,
                    "texture_height": texture_height,
                    "visible_bounds_width": clean_number(max(max_xz, 1)),
                    "visible_bounds_height": clean_number(max(max_y, 1)),
                    "visible_bounds_offset": [0, clean_number(max_y / 2), 0],
                },
                "bones": [
                    {
                        "name": identifier,
                        "pivot": [0, 0, 0],
                        "poly_mesh": {
                            "normalized_uvs": True,
                            "positions": [clean_vec(point) for point in positions],
                            "normals": [clean_vec(normal) for normal in normals],
                            "uvs": [clean_vec(uv) for uv in uvs],
                            "polys": polys,
                        },
                    }
                ],
            }
        ],
    }


def convert_file(input_path: Path, output_path: Path, identifier: str, target_size: float) -> None:
    gltf, bin_chunk = read_glb(input_path)
    texture = base_color_image(gltf, bin_chunk)
    with Image.open(io.BytesIO(texture)) as image:
        texture_width, texture_height = image.size

    positions, normals, uvs, polys = build_mesh(gltf, bin_chunk, target_size)
    geometry = build_geometry(identifier, texture_width, texture_height, positions, normals, uvs, polys)
    animation = {"format_version": "1.8.0", "animations": {}}

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as model_zip:
        model_zip.writestr("model.png", texture)
        model_zip.writestr("texture.png", texture)
        model_zip.writestr("model.json", json.dumps(geometry, ensure_ascii=False, separators=(",", ":")))
        model_zip.writestr("model.animation", json.dumps(animation, ensure_ascii=False, separators=(",", ":")))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Convert a GLB mesh into a Bedrock/Cristalix .model archive.")
    parser.add_argument("input", type=Path, help="Input .glb file")
    parser.add_argument("output", type=Path, help="Output .model file")
    parser.add_argument("--identifier", help="Geometry identifier suffix. Defaults to output file stem.")
    parser.add_argument(
        "--target-size",
        type=float,
        default=16.0,
        help="Largest model dimension after normalization, in Bedrock model units.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    identifier = args.identifier or args.output.stem
    convert_file(args.input, args.output, identifier, args.target_size)
    print(f"{args.input} -> {args.output}")


if __name__ == "__main__":
    main()
