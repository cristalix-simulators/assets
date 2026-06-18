from __future__ import annotations

import io
import json
import random
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "resourcepack/assets/minecraft/bedrock/egg"


RARITIES = [
    {
        "name": "egg_common",
        "display": "common",
        "base": (219, 207, 168),
        "shade": (180, 158, 116),
        "accent": (122, 92, 54),
        "glow": (245, 236, 192),
    },
    {
        "name": "egg_rare",
        "display": "rare",
        "base": (50, 125, 185),
        "shade": (20, 74, 125),
        "accent": (92, 225, 255),
        "glow": (175, 245, 255),
    },
    {
        "name": "egg_epic",
        "display": "epic",
        "base": (116, 50, 172),
        "shade": (55, 24, 96),
        "accent": (238, 78, 255),
        "glow": (255, 190, 255),
    },
    {
        "name": "egg_legendary",
        "display": "legendary",
        "base": (226, 158, 40),
        "shade": (125, 68, 16),
        "accent": (255, 231, 99),
        "glow": (255, 247, 175),
    },
    {
        "name": "egg_mythic",
        "display": "mythic",
        "base": (18, 42, 35),
        "shade": (7, 16, 18),
        "accent": (44, 255, 148),
        "glow": (145, 255, 196),
    },
]


EGG_LAYERS = [
    (0, 2, 4, 4),
    (2, 2, 7, 6),
    (4, 3, 10, 8),
    (7, 3, 12, 10),
    (10, 3, 11, 9),
    (13, 3, 9, 7),
    (16, 2, 6, 5),
    (18, 2, 3, 3),
]


def cube(name: str, origin, size, uv=(0, 0), pivot=None, rotation=None, inflate=0):
    out = {
        "name": name,
        "origin": [round(float(v), 4) for v in origin],
        "size": [round(float(v), 4) for v in size],
        "uv": list(uv),
    }
    if pivot is not None:
        out["pivot"] = [round(float(v), 4) for v in pivot]
    if rotation is not None:
        out["rotation"] = [round(float(v), 4) for v in rotation]
    if inflate:
        out["inflate"] = round(float(inflate), 4)
    return out


def make_texture(rarity: dict, seed: int) -> bytes:
    random.seed(seed)
    img = Image.new("RGBA", (64, 64), rarity["base"] + (255,))
    draw = ImageDraw.Draw(img)

    for y in range(64):
        for x in range(64):
            noise = random.randint(-9, 9)
            vignette = int(((x - 32) ** 2 + (y - 32) ** 2) ** 0.5 / 7)
            r = max(0, min(255, rarity["base"][0] + noise - vignette))
            g = max(0, min(255, rarity["base"][1] + noise - vignette))
            b = max(0, min(255, rarity["base"][2] + noise - vignette))
            img.putpixel((x, y), (r, g, b, 255))

    draw.rectangle((0, 0, 63, 7), fill=rarity["glow"] + (255,))
    draw.rectangle((0, 8, 63, 15), fill=rarity["base"] + (255,))
    draw.rectangle((0, 16, 63, 23), fill=rarity["shade"] + (255,))
    draw.rectangle((0, 24, 63, 31), fill=rarity["accent"] + (255,))

    for _ in range(12):
        x = random.randint(2, 56)
        y = random.randint(34, 58)
        rx = random.randint(1, 4)
        ry = random.randint(1, 3)
        draw.ellipse((x, y, x + rx, y + ry), fill=rarity["shade"] + (230,))

    return image_bytes(img)


def image_bytes(img: Image.Image) -> bytes:
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()


def shell_cubes() -> list[dict]:
    cubes = []
    for index, (y, h, width, depth) in enumerate(EGG_LAYERS):
        cubes.append(
            cube(
                f"shell_{index + 1}",
                [-width / 2, y, -depth / 2],
                [width, h, depth],
                uv=(0, 8),
                inflate=0.03,
            )
        )
    return cubes


def common_details() -> list[dict]:
    return [
        cube("spot_front_big", [-1.5, 8, -5.08], [3, 2.25, 0.25], uv=(0, 24)),
        cube("spot_front_small", [2.3, 12.2, -4.62], [1.4, 1.2, 0.25], uv=(0, 24)),
        cube("spot_left", [-5.95, 7.3, -1.1], [0.25, 1.8, 2.2], uv=(0, 24)),
        cube("spot_right", [5.7, 10.8, 0.8], [0.25, 2.1, 1.6], uv=(0, 24)),
    ]


def crack_details(prefix: str, uv=(0, 24), z=-5.12) -> list[dict]:
    return [
        cube(f"{prefix}_crack_1", [-0.35, 15.8, z], [0.7, 3.1, 0.25], uv=uv, pivot=[0, 15.8, z], rotation=[0, 0, -17]),
        cube(f"{prefix}_crack_2", [0.15, 13.0, z], [0.55, 3.0, 0.25], uv=uv, pivot=[0, 13.0, z], rotation=[0, 0, 28]),
        cube(f"{prefix}_crack_3", [-1.6, 10.7, z], [0.45, 3.0, 0.25], uv=uv, pivot=[-1.4, 10.7, z], rotation=[0, 0, -38]),
        cube(f"{prefix}_crack_4", [1.5, 9.1, z], [0.45, 2.5, 0.25], uv=uv, pivot=[1.5, 9.1, z], rotation=[0, 0, 35]),
    ]


def crystal_details(rarity: str) -> list[dict]:
    return [
        cube(f"{rarity}_crystal_top", [-1.0, 19.8, -0.8], [2.0, 3.2, 1.6], uv=(0, 24), pivot=[0, 20, 0], rotation=[0, 0, 45]),
        cube(f"{rarity}_crystal_left", [-6.4, 9.5, -0.7], [1.0, 3.0, 1.4], uv=(0, 24), pivot=[-5.8, 10, 0], rotation=[0, 0, -28]),
        cube(f"{rarity}_crystal_right", [5.4, 11.2, -0.7], [1.0, 2.8, 1.4], uv=(0, 24), pivot=[5.8, 11.6, 0], rotation=[0, 0, 30]),
    ]


def legendary_details() -> list[dict]:
    details = [
        cube("gold_band_front", [-4.7, 8.7, -5.15], [9.4, 1.0, 0.3], uv=(0, 24)),
        cube("gold_band_back", [-4.7, 8.7, 4.85], [9.4, 1.0, 0.3], uv=(0, 24)),
        cube("gold_band_left", [-6.05, 8.7, -3.3], [0.3, 1.0, 6.6], uv=(0, 24)),
        cube("gold_band_right", [5.75, 8.7, -3.3], [0.3, 1.0, 6.6], uv=(0, 24)),
    ]
    details.extend(crystal_details("legendary"))
    return details


def mythic_details() -> list[dict]:
    details = crack_details("mythic", uv=(0, 24), z=-5.18)
    details.extend([
        cube("mythic_side_spike_l1", [-6.6, 8.4, -1.2], [1.4, 1.0, 2.4], uv=(0, 24), pivot=[-5.8, 9, 0], rotation=[0, 0, -30]),
        cube("mythic_side_spike_l2", [-6.2, 12.4, -0.9], [1.2, 0.9, 1.8], uv=(0, 24), pivot=[-5.6, 12.8, 0], rotation=[0, 0, -18]),
        cube("mythic_side_spike_r1", [5.2, 7.9, -1.2], [1.4, 1.0, 2.4], uv=(0, 24), pivot=[5.8, 8.5, 0], rotation=[0, 0, 30]),
        cube("mythic_top_glow", [-1.4, 18.9, -1.4], [2.8, 0.7, 2.8], uv=(0, 0)),
    ])
    return details


def detail_cubes(rarity: dict) -> list[dict]:
    name = rarity["display"]
    if name == "common":
        return common_details()
    if name == "rare":
        return crack_details("rare")
    if name == "epic":
        return crack_details("epic") + crystal_details("epic")
    if name == "legendary":
        return legendary_details()
    if name == "mythic":
        return mythic_details()
    return []


def make_model(rarity: dict) -> dict:
    cubes = shell_cubes() + detail_cubes(rarity)
    return {
        "format_version": "1.12.0",
        "minecraft:geometry": [
            {
                "description": {
                    "identifier": f"geometry.{rarity['name']}",
                    "texture_width": 64,
                    "texture_height": 64,
                    "visible_bounds_width": 4,
                    "visible_bounds_height": 4,
                    "visible_bounds_offset": [0, 1.8, 0],
                },
                "bones": [
                    {
                        "name": "root",
                        "pivot": [0, 0, 0],
                        "cubes": cubes,
                    }
                ],
            }
        ],
    }


def write_model(rarity: dict, seed: int) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    payloads = {
        "model.json": json.dumps(make_model(rarity), ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
        "model.png": make_texture(rarity, seed),
    }
    path = OUT_DIR / f"{rarity['name']}.model"
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for name, payload in payloads.items():
            zf.writestr(name, payload)
    print(path.relative_to(ROOT).as_posix())


def main() -> None:
    for index, rarity in enumerate(RARITIES):
        write_model(rarity, 9917 + index)


if __name__ == "__main__":
    main()
