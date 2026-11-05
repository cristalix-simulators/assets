"""Open the finished archive in an isolated native Blockbench instance."""
from pathlib import Path
from urllib.request import urlopen
import base64
import json
import socket
import subprocess
import time
import zipfile

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = Path('C:/Users/zbodn/AppData/Local/Temp/nye-elf-blockbench-preview/Blockbench.exe')
PROFILE = ROOT.parents[1] / 'build' / 'beeswarm-tokens-2026-11-05' / 'blockbench-profile'
catalog = json.loads((ROOT / 'catalog.json').read_text('utf8'))
with zipfile.ZipFile(ROOT / 'token.model') as archive:
    assert archive.testzip() is None
    job = {
        'geometry': json.loads(archive.read('model.json')),
        'animation': json.loads(archive.read('model.animation')),
        'default_texture': catalog['default_texture_key'] + '.png',
        'textures': [{'name': e['archive_texture'], 'source': 'data:image/png;base64,' + base64.b64encode(archive.read(e['archive_texture'])).decode()} for e in catalog['variants'] + catalog['extras']],
    }
job['textures'].sort(key=lambda texture: texture['name'] != job['default_texture'])
with socket.socket() as listener:
    listener.bind(('127.0.0.1', 0))
    port = listener.getsockname()[1]
startup = subprocess.STARTUPINFO()
startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
startup.wShowWindow = subprocess.SW_HIDE
process = subprocess.Popen(
    [str(RUNTIME), '--userData', str(PROFILE), f'--remote-debugging-port={port}', '--enable-unsafe-swiftshader'],
    startupinfo=startup, creationflags=subprocess.CREATE_NO_WINDOW,
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
)
try:
    for _ in range(160):
        try:
            urlopen(f'http://127.0.0.1:{port}/json/version', timeout=.3).close()
            break
        except OSError:
            time.sleep(.15)
    with sync_playwright() as playwright:
        browser = playwright.chromium.connect_over_cdp(f'http://127.0.0.1:{port}')
        page = browser.contexts[0].pages[0]
        page.wait_for_function("typeof Codecs !== 'undefined' && window.Blockbench?.setup_successful", timeout=30000)
        result = page.evaluate((ROOT / 'tools' / 'review.js').read_text('utf8'), job)
        for name, data in result.pop('files').items():
            path = ROOT / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(data, str) and data.startswith('data:image'):
                path.write_bytes(base64.b64decode(data.split(',', 1)[1]))
            else:
                path.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf8')
        (ROOT / 'checks' / 'blockbench.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf8')
        print(json.dumps({k: v if k not in ('texture_switches', 'animation_samples') else len(v) for k, v in result.items()}, ensure_ascii=False, indent=2), flush=True)
finally:
    process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
