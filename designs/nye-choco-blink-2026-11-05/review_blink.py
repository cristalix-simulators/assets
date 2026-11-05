"""Inspect the final Choco archive, its blink, and the complete loop in Blockbench."""
from pathlib import Path
import base64
import hashlib
import importlib.util
import io
import json
import zipfile
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
TOOLS = ROOT.parent / 'nye-npcs-choco-darik-2026-11-05'
spec = importlib.util.spec_from_file_location('choco_helpers', TOOLS / 'build_models.py')
helpers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helpers)
helpers.BUILD = REPO / 'build/nye-choco-blink-2026-11-05'


def decode(data):
    return Image.open(io.BytesIO(base64.b64decode(data.split(',', 1)[1]))).convert('RGB')


def run():
    model_path = REPO / 'resourcepacks/new-year/assets/minecraft/bedrock/npcs/npc_choco.model'
    with zipfile.ZipFile(model_path) as archive:
        assert archive.testzip() is None
        job = {'name': 'npc_choco', 'path': str(model_path),
               'geometry': json.loads(archive.read('model.json')),
               'animation': json.loads(archive.read('model.animation')),
               'texture': 'data:image/png;base64,' + base64.b64encode(archive.read('texture.png')).decode(),
               'no_previews': True}
    process, port = helpers.launch()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.connect_over_cdp(f'http://127.0.0.1:{port}')
            page = browser.contexts[0].pages[0]
            page.wait_for_function("typeof Codecs !== 'undefined' && window.Blockbench?.setup_successful")
            native = page.evaluate((TOOLS / 'review_models.js').read_text('utf8'), job)
            native.pop('files')
            result = page.evaluate((ROOT / 'review_blink.js').read_text('utf8'))
            project = json.loads((TOOLS / 'npc_choco.bbmodel').read_text('utf8'))
            editable = page.evaluate((TOOLS / 'review_models.js').read_text('utf8'),
                                     {'name': 'npc_choco', 'path': 'npc_choco.bbmodel',
                                      'project': project, 'no_previews': True})
            idle_poses = [p for p in native['poses'] if p['animation'] == 'idle']
            editable_poses = [p for p in editable['poses'] if p['animation'] == 'idle']
            roundtrip_error = max(abs(a-b) for old,new in zip(idle_poses,editable_poses,strict=True)
                                  for key in ['min','max'] for a,b in zip(old[key],new[key]))
            assert roundtrip_error < .002, roundtrip_error
            result['editable_idle_roundtrip_max_bounds_error'] = roundtrip_error
            frames = [decode(frame) for frame in result.pop('frames')]
            frames[0].save(ROOT / 'blink-preview.gif', save_all=True, append_images=frames[1:], duration=50, loop=0)
            phases = result.pop('phases')
            sheet = Image.new('RGB', (1600, 470), '#28323e')
            draw = ImageDraw.Draw(sheet)
            font = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 27)
            for col, (key, label) in enumerate([('open', 'Открыты'), ('closing', 'Закрывает'), ('closed', 'Закрыты'), ('reopened', 'Снова открыты')]):
                frame = decode(phases[key])
                frame.save(ROOT / (key+'.png'))
                sheet.paste(frame, (col*400, 40))
                draw.text((col*400+35, 15), label, fill='white', font=font)
            sheet.save(ROOT / 'blink-phases.png')
            assert result['loop'] == 'loop' and result['duration'] == 4
            assert result['seam_max_vertex_error'] < 1e-6
            centers = [sample['pupil_center_in_head'] for sample in result['samples']]
            center_error = max(abs(a-b) for p in centers for a,b in zip(p,centers[0]))
            assert center_error < 1e-5, center_error
            assert min(s['eye_scale'][1] for s in result['samples']) <= .02501
            result.update({'pupil_center_max_error': center_error,
                           'model_sha256': hashlib.sha256(model_path.read_bytes()).hexdigest(),
                           'client_tested': False})
            (ROOT / 'blink-validation.json').write_bytes(helpers.json_bytes(result))
            (ROOT / 'native-review.json').write_bytes(helpers.json_bytes(native))
            print(json.dumps(result, ensure_ascii=False), flush=True)
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except Exception:
            process.kill()


if __name__ == '__main__':
    run()
