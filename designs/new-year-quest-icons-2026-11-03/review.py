from pathlib import Path
from collections import Counter
import hashlib
import json
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ASSETS = ROOT / 'storage/new-year/quest/v1'
ICON_NAMES = ['snowflakes', 'money', 'pet-chest', 'aura-chest', 'awakening', 'mastery', 'triple-open', 'patron-slot', 'pet-slot']
STATE_NAMES = ['locked', 'excluded', 'available', 'affordable', 'unlocked']
files = sorted(ASSETS.rglob('*.png'))
assert len(files) == 14
report = {'icons': 9, 'frames': 5, 'client_checked': False, 'files': []}
for path in files:
    with Image.open(path) as png:
        png.load()
        size = 128 if path.parent.name == 'frames' else 64
        assert png.size == (size, size) and png.mode == 'RGBA', path
        alpha = png.getchannel('A')
        alpha_min, alpha_max = alpha.getextrema()
        assert alpha_min == 0 and alpha_max >= 250, path
        assert all(alpha.getpixel(p) == 0 for p in [(0, 0), (size-1, 0), (0, size-1), (size-1, size-1)]), path
        visible = {(x, y) for y in range(size) for x in range(size) if alpha.getpixel((x, y)) >= 128}
        assert visible
        bbox = alpha.point(lambda a: 255 if a >= 128 else 0).getbbox()
        if size == 64:
            assert max(bbox[2] - bbox[0], bbox[3] - bbox[1]) == 52, (path, bbox)
            assert abs((bbox[0] + bbox[2]) / 2 - 32) <= 1
            assert abs((bbox[1] + bbox[3]) / 2 - 32) <= 1
        else:
            assert not visible.intersection({(x, y) for x in range(43, 85) for y in range(43, 85)}), 'Frame center is obstructed'
        report['files'].append({'path': str(path.relative_to(ROOT)).replace('\\', '/'), 'size': list(png.size), 'bbox': bbox, 'alpha_range': [alpha_min, alpha_max],
                                'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'bytes': path.stat().st_size})

def frame_mask(state):
    alpha = Image.open(ASSETS / 'frames' / ('snowflake-' + state + '.png')).getchannel('A')
    return {(x, y) for y in range(128) for x in range(128) if alpha.getpixel((x, y)) >= 128}

base = frame_mask('available')
report['frame_silhouette_similarity'] = {}
for state in STATE_NAMES:
    mask = frame_mask(state)
    similarity = len(base & mask) / len(base | mask)
    report['frame_silhouette_similarity'][state] = similarity
    assert similarity >= .96, (state, similarity)

# A technical contact sheet: actual PNGs shown at native size and integer zoom.
canvas = Image.new('RGBA', (1120, 1000), '#101e2d')
draw = ImageDraw.Draw(canvas)
font = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 17)
large = ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', 27)
draw.text((28, 20), 'NEW YEAR / QUEST ICONS', font=large, fill='#e9faff')
draw.text((28, 58), '9 icons: 64x64, native size + 2x nearest-neighbor', font=font, fill='#a6bbc9')
for index, name in enumerate(ICON_NAMES):
    x = 28 + index % 3 * 364
    y = 110 + index // 3 * 207
    draw.rectangle((x, y, x+336, y+184), fill='#172d40')
    icon = Image.open(ASSETS / 'icons' / (name + '.png')).convert('RGBA')
    canvas.alpha_composite(icon, (x+28, y+32))
    canvas.alpha_composite(icon.resize((128, 128), Image.Resampling.NEAREST), (x+170, y+12))
    draw.text((x+16, y+155), name, font=font, fill='#e9faff')
draw.text((28, 748), 'Snowflake frames / 128x128 / all five states', font=large, fill='#e9faff')
for index, state in enumerate(STATE_NAMES):
    x = 44 + index * 218
    frame = Image.open(ASSETS / 'frames' / ('snowflake-' + state + '.png')).convert('RGBA')
    canvas.alpha_composite(frame, (x, 808))
    draw.text((x, 954), state, font=font, fill='#a6bbc9')
canvas.convert('RGB').save(HERE / 'preview.png')
(HERE / 'validation.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print(json.dumps({'icons': 9, 'frames': 5, 'total_bytes': sum(f['bytes'] for f in report['files']),
                  'frame_silhouette_similarity': report['frame_silhouette_similarity'], 'client_checked': False}, indent=2))
