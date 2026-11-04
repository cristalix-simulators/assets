"""Bake the existing NYE flower models into transparent, static UI sprites.

Run with py -3. Requires numpy, Pillow, and the installed Cristalix modeler
mesh reader. The source .model files are read only. This is an offline bake,
not a test of the Cristalix client.
"""
from pathlib import Path
import hashlib
import json
import shutil
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(Path.home() / '.codex/skills/cristalix-minecraft-modeler/scripts'))
from preview import load_faces, rotation

FLOWERS = [
    ('snow-primrose', 'common', 'Снежный первоцвет', -40, 24),
    ('frost-fireflower', 'rare', 'Морозный огнецвет', -25, 24),
    ('ice-orchid', 'epic', 'Ледяная орхидея', -20, 24),
    ('aurora-bloom', 'legendary', 'Северное сияние', -35, 24),
    ('winter-solstice-star', 'mythic', 'Звезда солнцестояния', -25, 32),
]
PACK = ROOT / 'resourcepacks/new-year/assets/simulator/textures/recycler'
STORAGE = ROOT / 'storage/new-year/recycler'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bake(path, size, yaw, pitch):
    faces, warnings = load_faces(path)
    if warnings:
        raise ValueError(warnings)
    view = rotation([pitch, yaw, 0])
    faces = [(p @ view.T, uv, texture) for p, uv, texture in faces]
    points = np.concatenate([p for p, _, _ in faces])
    low, high = points.min(axis=0), points.max(axis=0)
    center = (low + high) / 2
    margin = max(2, round(size / 16))
    scale = (size - margin * 2) / max(high[0] - low[0], high[1] - low[1])
    canvas = np.zeros((size, size, 4), dtype=np.uint8)
    depth = np.full((size, size), np.inf)
    light = np.array([-.3, .8, -.6])
    light /= np.linalg.norm(light)
    for points, uv, texture in faces:
        normal = np.cross(points[1] - points[0], points[2] - points[0])
        normal /= np.linalg.norm(normal)
        shade = .88 + .12 * abs(float(normal @ light))
        projected = np.c_[
            (points[:, 0] - center[0]) * scale + size / 2,
            size / 2 - (points[:, 1] - center[1]) * scale,
            points[:, 2],
        ]
        for ids in ([0, 1, 2], [0, 2, 3]):
            triangle, coords = projected[ids], uv[ids]
            x0 = max(0, int(np.floor(triangle[:, 0].min())))
            x1 = min(size - 1, int(np.ceil(triangle[:, 0].max())))
            y0 = max(0, int(np.floor(triangle[:, 1].min())))
            y1 = min(size - 1, int(np.ceil(triangle[:, 1].max())))
            if x1 < x0 or y1 < y0:
                continue
            xx, yy = np.meshgrid(np.arange(x0, x1 + 1) + .5, np.arange(y0, y1 + 1) + .5)
            a, b, c = triangle
            den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(den) < 1e-9:
                continue
            wa = ((b[1] - c[1]) * (xx - c[0]) + (c[0] - b[0]) * (yy - c[1])) / den
            wb = ((c[1] - a[1]) * (xx - c[0]) + (a[0] - c[0]) * (yy - c[1])) / den
            wc = 1 - wa - wb
            z = wa * a[2] + wb * b[2] + wc * c[2]
            u = wa * coords[0, 0] + wb * coords[1, 0] + wc * coords[2, 0]
            v = wa * coords[0, 1] + wb * coords[1, 1] + wc * coords[2, 1]
            pixels = texture[
                np.clip(np.floor(v).astype(int), 0, texture.shape[0] - 1),
                np.clip(np.floor(u).astype(int), 0, texture.shape[1] - 1),
            ]
            region = depth[y0:y1 + 1, x0:x1 + 1]
            mask = (wa >= -1e-6) & (wb >= -1e-6) & (wc >= -1e-6) & (z < region) & (pixels[:, :, 3] >= 128)
            region[mask] = z[mask]
            dst = canvas[y0:y1 + 1, x0:x1 + 1]
            dst[:, :, :3][mask] = np.rint(pixels[:, :, :3][mask] * shade).astype(np.uint8)
            dst[:, :, 3][mask] = 255
    return Image.fromarray(canvas)


def review(entries):
    width, height = 1008, 512
    sheet = Image.new('RGB', (width, height), (27, 29, 32))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 16)
    title = ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', 23)
    draw.text((24, 16), 'Переработка — 2D PNG', fill='#f2f2f2', font=title)
    draw.text((24, 51), 'Исходные цветы режима и готовая иконка брёвен. Прозрачный фон.', fill='#a9adb4', font=font)
    for i, entry in enumerate(entries):
        x = i * 164 + 16
        for row in range(16):
            for col in range(16):
                shade = 37 if (row + col) % 2 else 41
                draw.rectangle((x + col * 9, 92 + row * 9, x + col * 9 + 8, 92 + row * 9 + 8), fill=(shade, shade + 2, shade + 5))
        icon = Image.open(OUT / '128' / f'{entry["id"]}.png').convert('RGBA')
        sheet.paste(icon, (x + 8, 100), icon)
        lines = ['']
        for word in entry['label'].split():
            candidate = (lines[-1] + ' ' + word).strip()
            if draw.textlength(candidate, font=font) > 150 and lines[-1]:
                lines.append(word)
            else:
                lines[-1] = candidate
        for line_index, line in enumerate(lines):
            draw.text((x + 2, 245 + line_index * 18), line, fill='#eeeeee', font=font)
        small = Image.open(OUT / '64' / f'{entry["id"]}.png').convert('RGBA')
        sheet.paste(small, (x + 40, 286), small)
        draw.text((x + 43, 360), '64 × 64', fill='#a9adb4', font=font)
        tiny = small.resize((32, 32), Image.Resampling.NEAREST)
        sheet.paste(tiny, (x + 56, 402), tiny)
        draw.text((x + 43, 448), '32 × 32', fill='#a9adb4', font=font)
    sheet.save(OUT / 'preview.png')


def main():
    for directory in [PACK, STORAGE, OUT / '64', OUT / '128', OUT / 'source']:
        directory.mkdir(parents=True, exist_ok=True)
    entries = []
    for name, rarity, label, yaw, pitch in FLOWERS:
        source = ROOT / f'resourcepacks/new-year/assets/minecraft/bedrock/flowers/flower_{rarity}.model'
        before = sha(source)
        for size in (64, 128, 256):
            dest = OUT / ('source' if size == 256 else str(size)) / f'{name}.png'
            bake(source, size, yaw, pitch).save(dest)
        assert sha(source) == before
        entries.append(dict(id=name, label=label, source=str(source.relative_to(ROOT)).replace('\\', '/'), source_sha256=before, yaw=yaw, pitch=pitch, pose='idle at 0 seconds'))
    wood = ROOT / 'resourcepacks/new-year/assets/minecraft/mcpatcher/cit/resources/wood.png'
    original = Image.open(wood).convert('RGBA')
    original.save(OUT / 'source/wood.png')
    for size in (64, 128):
        original.resize((size, size), Image.Resampling.NEAREST).save(OUT / str(size) / 'wood.png')
    entries.append(dict(id='wood', label='Брёвна', source=str(wood.relative_to(ROOT)).replace('\\', '/'), source_sha256=sha(wood), reused_existing_icon=True))
    for entry in entries:
        name = entry['id'] + '.png'
        shutil.copyfile(OUT / '128' / name, PACK / name)
        shutil.copyfile(OUT / '128' / name, STORAGE / name)
        entry['texture'] = 'simulator:textures/recycler/' + name
        entry['storage'] = 'new-year/recycler/' + name
        entry['sha256'] = sha(PACK / name)
        entry['size'] = [128, 128]
        with Image.open(PACK / name) as icon:
            icon.load()
            assert icon.mode == 'RGBA' and icon.size == (128, 128)
            alpha = np.asarray(icon)[:, :, 3]
            assert np.any(alpha > 0) and np.all(alpha[0] == 0) and np.all(alpha[-1] == 0)
            assert np.all(alpha[:, 0] == 0) and np.all(alpha[:, -1] == 0)
            entry['bounds'] = list(icon.getbbox())
        assert sha(PACK / name) == sha(STORAGE / name)
    (OUT / 'manifest.json').write_text(json.dumps(dict(method='offline native model render; existing wood sprite reused', entries=entries), ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    review(entries)
    print(json.dumps(dict(count=len(entries), preview=str(OUT / 'preview.png'), pack=str(PACK)), ensure_ascii=False))


if __name__ == '__main__':
    main()
