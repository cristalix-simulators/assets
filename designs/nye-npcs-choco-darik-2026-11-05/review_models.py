"""Independently reopen published archives and editable projects in Blockbench."""
from pathlib import Path
import base64
import io
import json
import zipfile
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright
from build_models import ROOT, TARGET, SCALES, launch, json_bytes


def read_archive(name):
    path = TARGET / (name + '.model')
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None
        assert set(archive.namelist()) == {'model.json', 'model.animation', 'texture.png'}
        for filename in ['model.json', 'model.animation']:
            assert not archive.read(filename).startswith(b'\xef\xbb\xbf')
        geometry = json.loads(archive.read('model.json'))
        animation = json.loads(archive.read('model.animation'))
        png = archive.read('texture.png')
    image = Image.open(io.BytesIO(png))
    desc = geometry['minecraft:geometry'][0]['description']
    assert image.size == (desc['texture_width'], desc['texture_height'])
    return {'name': name, 'path': str(path), 'geometry': geometry, 'animation': animation,
            'texture': 'data:image/png;base64,' + base64.b64encode(png).decode()}


def make_sheet():
    font = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 34)
    small = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 23)
    sheet = Image.new('RGB', (1600, 1020), '#202933')
    draw = ImageDraw.Draw(sheet)
    for row, (name, title) in enumerate([('npc_choco', 'Чоко — Котики'), ('npc_darik', 'Дарик — Колесо фортуны')]):
        draw.text((30, row * 510 + 20), title, font=font, fill='white')
        for col, angle in enumerate(['front', 'oblique', 'reverse', 'side']):
            frame = Image.open(ROOT / 'previews' / name / (angle + '.png')).convert('RGBA')
            frame.thumbnail((400, 400))
            sheet.paste(frame, (col * 400, row * 510 + 70), frame)
        draw.text((30, row * 510 + 472), 'Готовая модель из ресурс-пака, нативный рендер Blockbench', font=small, fill='#b9cad5')
    sheet.save(ROOT / 'preview.png')
    comparison = Image.new('RGB', (1200, 760), '#202933')
    draw = ImageDraw.Draw(comparison)
    for blocks in [0, 1, 2]:
        y = 685 - blocks * 200
        draw.line((0, y, 1200, y), fill='#536573', width=2)
        draw.text((15, y - 30), f'{blocks} блок.', font=small, fill='#b9cad5')
    for index, (name, title) in enumerate([('npc_choco', 'Чоко — ≈1,8 блока'), ('npc_darik', 'Дарик — ≈1,95 блока')]):
        draw.text((index * 600 + 140, 30), title, font=font, fill='white')
        frame = Image.open(ROOT / 'previews' / name / 'scale-front.png').convert('RGBA')
        comparison.paste(frame, (index * 600, 110), frame)
    draw.text((240, 720), 'Одинаковый масштаб: 200 пикселей = 1 блок', font=small, fill='#b9cad5')
    comparison.save(ROOT / 'scale-preview.png')


def run():
    process, port = launch()
    reports = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.connect_over_cdp(f'http://127.0.0.1:{port}')
            page = browser.contexts[0].pages[0]
            page.wait_for_function("typeof Codecs !== 'undefined' && window.Blockbench?.setup_successful")
            script = (ROOT / 'review_models.js').read_text('utf8')
            for name in ['npc_choco', 'npc_darik']:
                job = read_archive(name)
                report = page.evaluate(script, job)
                for filename, data in report.pop('files').items():
                    target = ROOT / 'previews' / filename
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(base64.b64decode(data.split(',', 1)[1]))
                project = json.loads((ROOT / (name + '.bbmodel')).read_text('utf8'))
                reference = page.evaluate(script, {'name': name, 'path': name+'.bbmodel', 'project': project, 'no_previews': True})
                reference.pop('files')
                assert (report['bones'], report['cubes'], report['meshes']) == (reference['bones'], reference['cubes'], 0)
                differences = []
                for source, exported in zip(reference['poses'], report['poses'], strict=True):
                    assert source['animation'] == exported['animation'] and source['time'] == exported['time']
                    differences.extend(abs(a - b) for key in ['min', 'max'] for a, b in zip(source[key], exported[key], strict=True))
                report['project_roundtrip_max_bounds_error'] = max(differences)
                report['source_scale'] = SCALES[name]
                if max(differences) >= 0.002:
                    (ROOT / (name + '-debug.json')).write_bytes(json_bytes({'archive': report, 'project': reference}))
                    ranked = []
                    for source, exported in zip(reference['poses'], report['poses'], strict=True):
                        error = max(abs(a-b) for key in ['min','max'] for a,b in zip(source[key],exported[key]))
                        ranked.append((error, exported['animation'], exported['time']))
                    print('LARGEST ERRORS', sorted(ranked, reverse=True)[:8], flush=True)
                assert max(differences) < 0.002, (name, max(differences))
                reports.append(report)
                print(json.dumps({k: v for k, v in report.items() if k != 'poses'}, ensure_ascii=False), flush=True)
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except Exception:
            process.kill()
    (ROOT / 'native-review.json').write_bytes(json_bytes(reports))
    make_sheet()


if __name__ == '__main__':
    run()
