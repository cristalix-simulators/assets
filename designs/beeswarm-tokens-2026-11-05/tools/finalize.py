"""Validate the combined asset, compose native renders, and prepare a handoff ZIP."""
from pathlib import Path
from collections import Counter
import base64
import hashlib
import io
import json
import math
import zipfile

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
BG = '#242b33'
TEXT = '#edf2f7'
font = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 17)
small = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 15)
title = ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', 27)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read_json(path):
    return json.loads(path.read_text('utf8'))


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf8')


def rgba(path):
    with Image.open(path) as image:
        return image.convert('RGBA')


def paste_render(board, path, xy, size):
    image = rgba(path)
    image = image.resize(size, Image.Resampling.LANCZOS)
    board.paste(image, xy, image)


def main():
    catalog = read_json(ROOT / 'catalog.json')
    extraction = read_json(ROOT / 'checks' / 'extraction.json')
    review = read_json(ROOT / 'checks' / 'blockbench.json')
    entries = catalog['variants'] + catalog['extras']
    assert len(catalog['variants']) == 54 and len(entries) == 56
    with zipfile.ZipFile(ROOT / 'token.model') as archive:
        assert archive.testzip() is None
        names = archive.namelist()
        assert len(names) == len(set(names)) == 59
        assert all('/' not in name for name in names)
        for name in ['model.json', 'model.animation']:
            data = archive.read(name)
            assert not data.startswith(b'\xef\xbb\xbf')
            assert isinstance(json.loads(data.decode('utf8')), dict)
        model = json.loads(archive.read('model.json'))
        source = read_json(ROOT / 'source' / 'model.json')
        source['minecraft:geometry'][0]['description']['identifier'] = 'geometry.beeswarm.token'
        assert model == source
        assert archive.read('model.animation') == (ROOT / 'source' / 'model.animation').read_bytes()
        assert archive.read('texture.png') == archive.read('red-boost.png')
        for entry in entries:
            data = archive.read(entry['archive_texture'])
            assert sha256(data) == entry['sha256']
            assert data == (ROOT / 'textures' / entry['archive_texture']).read_bytes()
            image = Image.open(io.BytesIO(data)).convert('RGBA')
            assert image.size == (32, 32)
            assert sha256(image.tobytes()) == entry['rgba_sha256']
    editable = read_json(ROOT / 'token.bbmodel')
    assert len(editable['textures']) == 56 and len(editable['elements']) == 17
    for texture in editable['textures']:
        data = base64.b64decode(texture['source'].split(',', 1)[1])
        assert data == (ROOT / 'textures' / texture['name']).read_bytes()
    assert review['archive']['cubes'] == review['reopened_project']['cubes'] == 17
    assert review['reopened_project']['textures'] == 56
    assert review['reopened_project']['default_texture'] == 'red-boost.png'
    assert len(review['texture_switches']) == 56
    assert all(t['requested'] == t['actual'] for t in review['texture_switches'])
    # Visibility must be checked from actual rendered pixels, not only selected names.
    image_hashes = []
    for entry in entries:
        image = rgba(ROOT / 'previews' / 'variants' / entry['archive_texture'])
        box = image.getchannel('A').getbbox()
        assert box is not None, 'Empty rendered variant: ' + entry['id']
        assert 0 < box[0] < box[2] < image.width and 0 < box[1] < box[3] < image.height, entry['id']
        image_hashes.append(sha256(image.tobytes()))
    assert len(set(image_hashes)) == 55, 'Expected 55 visually distinct textures plus one backup duplicate.'
    idle = [s for s in review['animation_samples'] if s['animation'] == 'idle']
    collect = [s for s in review['animation_samples'] if s['animation'] == 'collect']
    assert max(abs(a - b) for a, b in zip(idle[0]['matrix'], idle[-1]['matrix'])) < 1e-10
    assert len({str(s['matrix']) for s in idle}) > 50
    assert len({str(s['matrix']) for s in collect}) > 10
    for animation in ['idle', 'collect']:
        assert all(rgba(p).getchannel('A').getbbox() for p in (ROOT / 'previews' / 'frames' / animation).glob('*.png'))

    board = Image.new('RGB', (1200, 100 + 7 * 200), BG)
    draw = ImageDraw.Draw(board)
    draw.text((22, 16), 'BeeSwarm — одна модель, 54 текстуры токенов', font=title, fill=TEXT)
    draw.text((22, 57), 'Рендеры Blockbench. Последние два варианта: шаблон и резервный дубль из исходного РП.', font=font, fill='#bbc8d5')
    for i, entry in enumerate(entries):
        x, y = i % 8 * 150, 100 + i // 8 * 200
        paste_render(board, ROOT / 'previews' / 'variants' / entry['archive_texture'], (x, y - 10), (150, 150))
        label = entry['texture_key']
        if len(label) > 18:
            cut = label.rfind('-', 0, 18) + 1
            label = label[:cut] + '\n' + label[cut:]
        draw.multiline_text((x + 7, y + 145), label, font=small, fill=TEXT, spacing=3)
    board.save(ROOT / 'previews' / 'all-tokens.png')

    board = Image.new('RGB', (1200, 760), BG)
    draw = ImageDraw.Draw(board)
    draw.text((24, 18), 'Токен BeeSwarm со скриншота — red-boost', font=title, fill=TEXT)
    draw.text((24, 59), 'Одна геометрия • 54 варианта • idle / collect • исходные текстуры 32×32', font=font, fill='#bbc8d5')
    paste_render(board, ROOT / 'previews' / 'views' / 'oblique.png', (5, 95), (570, 570))
    selected = ['blue-boost', 'white-boost', 'rage', 'haste', 'token-link', 'pollen-mark']
    for i, key in enumerate(selected):
        x, y = 590 + i % 3 * 200, 120 + i // 3 * 250
        paste_render(board, ROOT / 'previews' / 'variants' / (key + '.png'), (x, y), (190, 190))
        draw.text((x + 18, y + 190), key, font=font, fill=TEXT)
    draw.text((28, 700), '17 кубов; 1 кость. Шаблон и резервная текстура также сохранены в архиве.', font=font, fill='#bbc8d5')
    board.save(ROOT / 'previews' / 'preview.png')

    board = Image.new('RGB', (1200, 440), BG)
    draw = ImageDraw.Draw(board)
    for i, (key, label) in enumerate([('front', 'Спереди'), ('oblique', 'Под углом'), ('side', 'Сбоку'), ('back', 'Сзади')]):
        paste_render(board, ROOT / 'previews' / 'views' / (key + '.png'), (i * 300, 40), (300, 300))
        draw.text((i * 300 + 20, 360), label, font=font, fill=TEXT)
    board.save(ROOT / 'previews' / 'views.png')
    for animation, seconds in [('idle', 5), ('collect', 1.5)]:
        frames = []
        for path in sorted((ROOT / 'previews' / 'frames' / animation).glob('*.png')):
            image = rgba(path)
            background = Image.new('RGBA', image.size, BG)
            background.alpha_composite(image)
            frames.append(background.convert('RGB'))
        n = len(frames)
        durations = [10 * (round((i + 1) * seconds * 100 / n) - round(i * seconds * 100 / n)) for i in range(n)]
        frames[0].save(ROOT / 'previews' / (animation + '.gif'), save_all=True, append_images=frames[1:],
                       duration=durations, loop=0, disposal=2, optimize=False)
    validation = {
        'valid': True, 'archive_crc': True, 'archive_entries': 59,
        'gameplay_variants': 54, 'extras': 2, 'default_alias': 'texture -> red-boost',
        'source_png_bytes_preserved': 56, 'source_geometry_preserved_except_identifier': True,
        'source_animation_bytes_preserved': True, 'bones': 1, 'cubes': 17,
        'texture_size': [32, 32], 'native_blockbench_version': review['version'],
        'reopened_bbmodel': True, 'verified_texture_switches': 56,
        'nonempty_variant_renders': 56, 'unique_variant_renders': 55,
        'animation_samples': len(review['animation_samples']), 'idle_loop_closes': True,
        'client_tested': False,
        'model_sha256': sha256((ROOT / 'token.model').read_bytes()),
    }
    write_json(ROOT / 'checks' / 'validation.json', validation)
    print(json.dumps(validation, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
