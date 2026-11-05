"""Export the selected original assets through Blockbench's native Bedrock codec."""
from pathlib import Path
from urllib.request import urlopen
import base64
import json
import socket
import subprocess
import time
import zipfile
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
BUILD = REPO / 'build/nye-npcs-2026-11-05'
TARGET = REPO / 'resourcepacks/new-year/assets/minecraft/bedrock/npcs'
RUNTIME = Path('C:/Users/zbodn/AppData/Local/Temp/nye-elf-blockbench-preview/Blockbench.exe')
SCALES = {'npc_choco': 2.5, 'npc_darik': 0.8}


def json_bytes(data):
    return (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode('utf8')


def omit_null_fields(data):
    if isinstance(data, dict):
        return {key: omit_null_fields(value) for key, value in data.items() if value is not None}
    if isinstance(data, list):
        assert None not in data
        return [omit_null_fields(value) for value in data]
    return data


def scaled_number(value, factor):
    scaled = round(float(value) * factor, 9)
    return str(scaled) if isinstance(value, str) else scaled


def scale_position_channel(channel, factor):
    if isinstance(channel, list):
        return [scaled_number(value, factor) for value in channel]
    if isinstance(channel, dict):
        return {key: value if key == 'lerp_mode' or value is None else scale_position_channel(value, factor)
                for key, value in channel.items()}
    return scaled_number(channel, factor)


def scale_export(result, factor):
    """Bake uniform size into geometry and animation distances, preserving UV and timing."""
    model = result['geometry']['minecraft:geometry'][0]
    desc = model['description']
    for key in ['visible_bounds_width', 'visible_bounds_height']:
        if key in desc:
            desc[key] = scaled_number(desc[key], factor)
    if 'visible_bounds_offset' in desc:
        desc['visible_bounds_offset'] = scale_position_channel(desc['visible_bounds_offset'], factor)
    for bone in model['bones']:
        for key in ['pivot', 'binding_offset']:
            if key in bone:
                bone[key] = scale_position_channel(bone[key], factor)
        assert not bone.get('locators'), 'Scale locators explicitly if the source gains any'
        for cube in bone.get('cubes', []):
            assert isinstance(cube['uv'], dict), 'UV must be per-face before scaling'
            for key in ['origin', 'size', 'pivot']:
                if key in cube:
                    cube[key] = scale_position_channel(cube[key], factor)
            if cube.get('inflate') is not None:
                cube['inflate'] = scaled_number(cube['inflate'], factor)
    for clip in result['animation']['animations'].values():
        for channels in clip.get('bones', {}).values():
            if 'position' in channels:
                channels['position'] = scale_position_channel(channels['position'], factor)
    project = result['project']
    for element in project['elements']:
        for key in ['from', 'to', 'origin']:
            if key in element:
                element[key] = scale_position_channel(element[key], factor)
        if 'inflate' in element:
            element['inflate'] = scaled_number(element['inflate'], factor)
    for group in project['groups']:
        group['origin'] = scale_position_channel(group['origin'], factor)
    for animation in project['animations']:
        for animator in animation['animators'].values():
            for keyframe in animator.get('keyframes', []):
                if keyframe['channel'] != 'position':
                    continue
                for point in keyframe['data_points']:
                    for axis in ['x', 'y', 'z']:
                        point[axis] = scaled_number(point[axis], factor)
                for key in ['bezier_left_value', 'bezier_right_value']:
                    if key in keyframe:
                        keyframe[key] = scale_position_channel(keyframe[key], factor)


def source_jobs():
    with zipfile.ZipFile(ROOT / 'sources/chococat.model') as archive:
        assert archive.testzip() is None
        geometry = json.loads(archive.read('chococat.geo.json'))
        animation = json.loads(archive.read('chococat.animation.json'))
        texture = 'data:image/png;base64,' + base64.b64encode(archive.read('chococat.png')).decode()
    valid = {bone['name'] for bone in geometry['minecraft:geometry'][0]['bones']}
    aliases = {'right_whiskers': 'wiskers', 'left_whiskers': 'wiskers2'}
    clean = {}
    repairs = []
    for name, clip in animation['animations'].items():
        if not clip.get('bones'):
            repairs.append({'animation': name, 'removed': 'empty clip'})
            continue
        channels = {}
        for bone, channel in clip['bones'].items():
            target = aliases.get(bone, bone)
            if target not in valid:
                repairs.append({'animation': name, 'removed_missing_bone': bone})
                continue
            if target != bone:
                repairs.append({'animation': name, 'bone_alias': [bone, target]})
            assert target not in channels
            channels[target] = channel
        clip['bones'] = channels
        clean[name.rsplit('.', 1)[-1]] = clip
    animation['animations'] = clean
    (ROOT / 'cat-source-repairs.json').write_bytes(json_bytes(repairs))
    return [
        {'name': 'npc_choco', 'geometry': geometry, 'animation': animation, 'texture': texture},
        {'name': 'npc_darik', 'path': str(ROOT / 'sources/ginko_fantasy_guildfolk_wandering_merchant.bbmodel'),
         'project': json.loads((ROOT / 'sources/ginko_fantasy_guildfolk_wandering_merchant.bbmodel').read_text('utf8'))},
    ]


def launch():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    process = subprocess.Popen([str(RUNTIME), '--userData', str(BUILD / 'profile'),
                                f'--remote-debugging-port={port}', '--enable-unsafe-swiftshader'],
                               startupinfo=startup, creationflags=subprocess.CREATE_NO_WINDOW,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(180):
        try:
            urlopen(f'http://127.0.0.1:{port}/json/version', timeout=.3).close()
            return process, port
        except OSError:
            time.sleep(.15)
    process.terminate()
    raise RuntimeError('Blockbench did not start')


def run():
    jobs = source_jobs()
    process, port = launch()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.connect_over_cdp(f'http://127.0.0.1:{port}')
            page = browser.contexts[0].pages[0]
            page.wait_for_function("typeof Codecs !== 'undefined' && window.Blockbench?.setup_successful")
            script = (ROOT / 'export_models.js').read_text('utf8')
            for job in jobs:
                job['scale'] = SCALES[job['name']]
                result = page.evaluate(script, job)
                scale_export(result, job['scale'])
                model = result['geometry']['minecraft:geometry'][0]
                bones = {bone['name']: bone for bone in model['bones']}
                assert 'Body' in bones and 'parent' not in bones['Body'] and 'Head' in bones
                assert result['animation']['animations']['idle']['loop'] is True
                for name, clip in result['animation']['animations'].items():
                    assert '_' not in name
                    assert not (set(clip.get('bones', {})) - bones.keys())
                payload = {'model.json': json_bytes(omit_null_fields(result['geometry'])),
                           'model.animation': json_bytes(omit_null_fields(result['animation'])),
                           'texture.png': base64.b64decode(result['texture'].split(',', 1)[1])}
                with zipfile.ZipFile(TARGET / (job['name'] + '.model'), 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
                    for name, data in payload.items():
                        info = zipfile.ZipInfo(name, (2026, 11, 5, 0, 0, 0))
                        info.compress_type = zipfile.ZIP_DEFLATED
                        archive.writestr(info, data)
                (ROOT / (job['name'] + '.bbmodel')).write_bytes(json_bytes(result['project']))
                print(json.dumps({'name': job['name'], 'cubes': result['cubes'], 'bones': result['bones'],
                                  'animations': list(result['animation']['animations'])}), flush=True)
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()


if __name__ == '__main__':
    run()
