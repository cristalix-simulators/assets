"""Adapt the user's local Ginko spellscribe for the New Year quest NPC."""
from pathlib import Path
import base64
import hashlib
import importlib.util
import json
import zipfile
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
TOOLS = ROOT.parent / 'nye-npcs-choco-darik-2026-11-05'
spec = importlib.util.spec_from_file_location('npc_export_helpers', TOOLS / 'build_models.py')
helpers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helpers)
helpers.BUILD = REPO / 'build/nye-npc-iskrik-2026-11-05'
NAME = 'npc_iskrik'
SOURCE_ARCHIVE = Path('E:/packs/Ginko-fantasy_guildfolk_NPCs.zip')
SOURCE_ENTRY = 'ModelEngine/blueprints/ginko_fantasy_guildfolk_verdant_spellscribe.bbmodel'


def move_to_floor(result, offset):
    def translate(vector):
        vector[1] = round(float(vector[1]) + offset, 9)
    for bone in result['geometry']['minecraft:geometry'][0]['bones']:
        if 'pivot' in bone:
            translate(bone['pivot'])
        for cube in bone.get('cubes', []):
            for key in ['origin', 'pivot']:
                if key in cube:
                    translate(cube[key])
    for element in result['project']['elements']:
        for key in ['from', 'to', 'origin']:
            if key in element:
                translate(element[key])
    for group in result['project']['groups']:
        translate(group['origin'])
    desc = result['geometry']['minecraft:geometry'][0]['description']
    if 'visible_bounds_offset' in desc:
        desc['visible_bounds_offset'][1] += offset / 16


def save_files(files):
    for name, data in files.items():
        target = ROOT / 'previews' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(base64.b64decode(data.split(',', 1)[1]))


def run():
    sources = ROOT / 'sources'
    sources.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(SOURCE_ARCHIVE) as archive:
        original = archive.read(SOURCE_ENTRY)
    source_path = sources / Path(SOURCE_ENTRY).name
    source_path.write_bytes(original)
    source = json.loads(original)
    (sources / 'texture.png').write_bytes(base64.b64decode(source['textures'][0]['source'].split(',', 1)[1]))
    process, port = helpers.launch()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.connect_over_cdp(f'http://127.0.0.1:{port}')
            page = browser.contexts[0].pages[0]
            page.wait_for_function("typeof Codecs !== 'undefined' && window.Blockbench?.setup_successful")
            result = page.evaluate((ROOT / 'export_model.js').read_text('utf8'),
                                   {'name': NAME, 'project': source, 'path': str(source_path)})
            review_script = (ROOT / 'review_model.js').read_text('utf8')
            unscaled = page.evaluate(review_script, {'name': NAME, 'project': result['project'],
                                                     'path': str(source_path), 'no_previews': True})
            bounds = unscaled['animated_idle_bounds']
            factor = 32 / (bounds['max'][1] - bounds['min'][1])
            helpers.scale_export(result, factor)
            offset = -bounds['min'][1] * factor
            move_to_floor(result, offset)
            geometry = helpers.omit_null_fields(result['geometry'])
            animation = helpers.omit_null_fields(result['animation'])
            desc = geometry['minecraft:geometry'][0]['description']
            desc['visible_bounds_width'] = 3
            desc['visible_bounds_height'] = 3
            desc['visible_bounds_offset'] = [0, 1, 0]
            project_path = ROOT / (NAME + '.bbmodel')
            project_path.write_bytes(helpers.json_bytes(result['project']))
            payload = {'model.json': helpers.json_bytes(geometry),
                       'model.animation': helpers.json_bytes(animation),
                       'texture.png': base64.b64decode(result['texture'].split(',', 1)[1])}
            model_path = ROOT / (NAME + '.model')
            with zipfile.ZipFile(model_path, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
                for filename, data in payload.items():
                    entry = zipfile.ZipInfo(filename, (2026, 11, 5, 0, 0, 0))
                    entry.compress_type = zipfile.ZIP_DEFLATED
                    archive.writestr(entry, data)
            with zipfile.ZipFile(model_path) as archive:
                assert archive.testzip() is None
                assert set(archive.namelist()) == set(payload)
                for filename in ['model.json', 'model.animation']:
                    assert not archive.read(filename).startswith(b'\xef\xbb\xbf')
                exported_job = {'name': NAME, 'path': str(model_path),
                                'geometry': json.loads(archive.read('model.json')),
                                'animation': json.loads(archive.read('model.animation')),
                                'texture': 'data:image/png;base64,' + base64.b64encode(archive.read('texture.png')).decode()}
            bones = exported_job['geometry']['minecraft:geometry'][0]['bones']
            bone_map = {b['name']: b for b in bones}
            assert len(bones) == len(bone_map) and 'parent' not in bone_map['Body']
            cursor = bone_map['Head']
            while cursor['name'] != 'Body':
                cursor = bone_map[cursor['parent']]
            for b in bones:
                assert 'poly_mesh' not in b
                assert all(min(c['size']) >= 0 for c in b.get('cubes', []))
            for name, clip in exported_job['animation']['animations'].items():
                assert '_' not in name
                assert set(clip.get('bones', {})) <= bone_map.keys()
            assert exported_job['animation']['animations']['idle']['loop'] is True
            report = page.evaluate(review_script, exported_job)
            save_files(report.pop('files'))
            reference = page.evaluate(review_script, {'name': NAME, 'path': str(project_path),
                                                       'project': json.loads(project_path.read_text('utf8')),
                                                       'no_previews': True})
            error = max(abs(a-b) for src, dst in zip(reference['poses'], report['poses'], strict=True)
                        for key in ['min', 'max'] for a, b in zip(src[key], dst[key], strict=True))
            assert error < .002, error
            assert report['meshes'] == 0 and report['cubes'] == 28
            assert abs(report['animated_idle_bounds']['min'][1]) < .002
            assert abs(report['animated_idle_bounds']['max'][1] - 32) < .002
            report.update({'source_archive': str(SOURCE_ARCHIVE), 'source_entry': SOURCE_ENTRY,
                           'source_sha256': hashlib.sha256(original).hexdigest(),
                           'model_sha256': hashlib.sha256(model_path.read_bytes()).hexdigest(),
                           'source_scale': factor, 'floor_translation': offset,
                           'project_roundtrip_max_bounds_error': error,
                           'removed_inverted_outline_cubes': 28, 'removed_service_hitbox': True})
            (ROOT / 'native-review.json').write_bytes(helpers.json_bytes(report))
            print(json.dumps({k:v for k,v in report.items() if k != 'poses'}, ensure_ascii=False), flush=True)
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except Exception:
            process.kill()
    make_preview()


def make_preview():
    sheet = Image.new('RGB', (1600, 620), '#202933')
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 30)
    draw.text((30, 20), 'Искрик — квесты', font=font, fill='white')
    for col, angle in enumerate(['front', 'oblique', 'reverse', 'side']):
        frame = Image.open(ROOT / 'previews' / NAME / (angle + '.png')).convert('RGBA')
        frame.thumbnail((400, 500))
        sheet.paste(frame, (col * 400, 70), frame)
    draw.text((30, 560), 'Рост с пером — 2 блока. Рендер итогового .model в Blockbench.', font=font, fill='#b9cad5')
    sheet.save(ROOT / 'preview.png')
    head = Image.open(ROOT / 'previews' / NAME / 'head.png').convert('RGBA')
    head.resize((64, 64), Image.Resampling.LANCZOS).save(ROOT / 'npc_iskrik.png')


if __name__ == '__main__':
    run()
