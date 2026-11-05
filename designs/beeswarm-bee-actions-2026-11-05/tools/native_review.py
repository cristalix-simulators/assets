"""Native Blockbench geometry, animation, dimensions, and texture checks."""
from pathlib import Path
from urllib.request import urlopen
import argparse
import base64
import json
import socket
import subprocess
import time
import zipfile

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('model')
parser.add_argument('--name', required=True)
parser.add_argument('--render', action='store_true')
parser.add_argument('--textures', action='store_true')
parser.add_argument('--source', action='store_true')
parser.add_argument('--block', action='store_true')
args = parser.parse_args()
path = Path(args.model)
with zipfile.ZipFile(path) as archive:
    assert archive.testzip() is None
    names = [name for name in archive.namelist() if name.endswith('.png') and name != 'model.png']
    names.sort(key=lambda name: (name != 'texture.png', name))
    if path.stem.startswith('hive'):
        names = [name for name in names if name != 'texture.png']
    if not args.textures and not args.source:
        names = names[:1]
    job = {'name': args.name, 'geometry': json.loads(archive.read('model.json')),
           'animation': json.loads(archive.read('model.animation')) if 'model.animation' in archive.namelist() else None,
           'textures': [{'name': name, 'source': 'data:image/png;base64,' + base64.b64encode(archive.read(name)).decode()} for name in names],
           'render_clips': ['convert', 'gather'] if args.render else [], 'check_textures': args.textures,
           'save_source': args.source, 'block_frame': args.block, 'measure_fps': 240}
with socket.socket() as listener:
    listener.bind(('127.0.0.1', 0))
    port = listener.getsockname()[1]
startup = subprocess.STARTUPINFO(); startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW; startup.wShowWindow = subprocess.SW_HIDE
runtime = 'C:/Users/zbodn/AppData/Local/Temp/nye-elf-blockbench-preview/Blockbench.exe'
profile = REPO / 'build/beeswarm-bee-actions-2026-11-05' / (args.name + '-profile')
process = subprocess.Popen([runtime, '--userData', str(profile), f'--remote-debugging-port={port}', '--enable-unsafe-swiftshader'],
                           startupinfo=startup, creationflags=subprocess.CREATE_NO_WINDOW, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    for _ in range(160):
        try:
            urlopen(f'http://127.0.0.1:{port}/json/version', timeout=.3).close(); break
        except OSError:
            time.sleep(.15)
    with sync_playwright() as pw:
        browser = pw.chromium.connect_over_cdp(f'http://127.0.0.1:{port}')
        page = browser.contexts[0].pages[0]
        page.wait_for_function("typeof Codecs !== 'undefined' && window.Blockbench?.setup_successful", timeout=30000)
        result = page.evaluate((ROOT / 'tools/native_review.js').read_text('utf8'), job)
        for name, data in result.pop('files').items():
            destination = ROOT / name; destination.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(data, str) and data.startswith('data:image'):
                destination.write_bytes(base64.b64decode(data.split(',', 1)[1]))
            else:
                destination.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf8')
        (ROOT / 'checks' / (args.name + '-native.json')).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf8')
        summary = {k: v for k, v in result.items() if k not in ['clips', 'texture_switches']}
        summary['clips'] = {name: {k: v for k, v in clip.items() if k != 'selected_samples'} for name, clip in result['clips'].items()}
        print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
finally:
    process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
