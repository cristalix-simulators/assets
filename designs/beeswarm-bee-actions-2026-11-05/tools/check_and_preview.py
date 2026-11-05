"""Check the finished archives and compose previews from native Blockbench frames."""
from pathlib import Path
import hashlib
import io
import json
import math
import zipfile
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
BG = (25, 32, 44)
FONT = 'C:/Windows/Fonts/segoeui.ttf'


def load(path):
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None
        assert len(archive.namelist()) == len(set(archive.namelist()))
        return {name: archive.read(name) for name in archive.namelist()}


def validate(name):
    before = load(ROOT / 'source' / (name + '-before.model'))
    after = load(ROOT / (name + '.model'))
    assert set(before) == set(after)
    for key in after:
        if key not in ['model.json', 'model.animation']:
            assert after[key] == before[key], key
        if key in ['model.json', 'model.animation']:
            assert not after[key].startswith(b'\xef\xbb\xbf')
            json.loads(after[key].decode('utf8'))
    geometry = json.loads(after['model.json'])['minecraft:geometry'][0]
    original = json.loads(before['model.json'])['minecraft:geometry'][0]
    bones = geometry['bones']
    all_names = {b['name'] for b in bones}
    cubes = [cube for bone in bones for cube in bone.get('cubes', [])]
    desc = geometry['description']
    for bone in bones:
        assert 'parent' not in bone or bone['parent'] in all_names
    dimensions = [desc['texture_width'], desc['texture_height']]
    for cube in cubes:
        assert 'poly_mesh' not in cube
        assert isinstance(cube['uv'], dict)
        for face in cube['uv'].values():
            for axis in range(2):
                start, end = face['uv'][axis], face['uv'][axis] + face['uv_size'][axis]
                assert -1e-5 <= min(start, end) <= max(start, end) <= dimensions[axis] + 1e-5
    for key, value in after.items():
        if key.endswith('.png'):
            image = Image.open(io.BytesIO(value)); image.load()
            assert list(image.size) == dimensions
    issues = []
    empty = [bone['name'] for bone in bones if not bone.get('cubes')]
    planes = [cube for cube in cubes if min(cube['size']) == 0]
    if name == 'bee':
        assert geometry == original
        old = json.loads(before['model.animation'])['animations']
        clips = json.loads(after['model.animation'])['animations']
        assert set(clips) == set(old) == {'fly', 'idle', 'gather', 'convert', 'attack'}
        for clip in ['fly', 'idle', 'attack']:
            assert clips[clip] == old[clip]
        for clip in clips.values():
            assert set(clip['bones']) <= all_names
        assert clips['convert']['loop'] is False
        assert clips['convert']['animation_length'] == .8
        keys = clips['convert']['bones']['Body']['rotation']
        assert [v[1] for _, v in sorted(keys.items(), key=lambda item: float(item[0]))] == list(range(0, 721, 90))
        assert clips['convert']['bones']['Body']['position'] == [0, 0, 0]
        native = json.loads((ROOT / 'checks/bee-final-native.json').read_text('utf8'))
        samples = native['clips']['convert']['selected_samples']
        angles = [math.atan2(s['forward'][0], s['forward'][2]) for s in samples]
        total = sum((b - a + math.pi) % (2 * math.pi) - math.pi for a, b in zip(angles, angles[1:]))
        assert abs(abs(math.degrees(total)) - 720) < .01
        gather = native['clips']['gather']['selected_samples']
        held = [s for s in gather if .3 <= s['time'] <= 1.7]
        assert all(abs(math.degrees(math.asin(-s['forward'][1])) - 45) < .01 for s in held)
        assert min(s['forward'][0] for s in held) < -.09
        assert max(s['forward'][0] for s in held) > .09
        for action in ['gather', 'convert']:
            assert all(clips[action]['bones'][name]['scale'] == [0, 0, 0]
                       for name in ['Honey', 'PollenLeft', 'PollenRight'])
            # Blockbench clamps an animated zero scale to 1e-5 internally.
            assert all(max(abs(v) for scale in s['effects'].values() for v in scale) < 1.01e-5
                       for s in native['clips'][action]['selected_samples'])
        issues.append({'severity': 'info', 'category': 'bone', 'message':
                       'Body and Head are intentional empty hierarchy bones. The face and torso share one cube, so the gathering tilt moves the entire bee.'})
        issues.append({'severity': 'info', 'category': 'scale', 'message':
                       'The one-block adjustment targets the hive slot shown in the reference. Bee geometry is unchanged.'})
    else:
        native = json.loads((ROOT / 'checks/hive-final-native.json').read_text('utf8'))
        bounds = native['total_bounds']
        assert all(v >= low for v, low in zip(bounds['min'], [-8, 0, -8]))
        assert all(v <= high for v, high in zip(bounds['max'], [8, 16, 8]))
        assert geometry.get('item_display_transforms') == original.get('item_display_transforms')
        for old_bone, new_bone in zip(original['bones'], bones):
            for a, b in zip(old_bone.get('cubes', []), new_bone.get('cubes', [])):
                assert a['uv'] == b['uv']
                assert a.get('rotation') == b.get('rotation')
        issues.append({'severity': 'info', 'category': 'cube', 'message':
                       'Three original texture planes are deliberately zero thickness; preserved and visually checked.'})
    assert all(s['name'] == s['selected'] for s in native['texture_switches'])
    assert native['textures'] == 43
    preview_name = 'bee-final' if name == 'bee' else 'hive-final'
    pixels = [Image.open(path).convert('RGBA').tobytes()
              for path in (ROOT / 'previews' / preview_name / 'textures').glob('*.png')]
    assert len(pixels) == len(set(pixels)) == 43
    return {'file': name + '.model', 'valid': True, 'issues': issues,
            'sha256': hashlib.sha256((ROOT / (name + '.model')).read_bytes()).hexdigest(),
            'stats': {'bones': len(bones), 'cubes': len(cubes), 'empty_bones': empty,
                      'zero_thickness_planes': len(planes), 'texture_size': dimensions,
                      'switched_textures': native['textures'], 'bounds': native['total_bounds']},
            'native_viewer': native['version'], 'client_tested': False}


def labeled(path, title, size=440):
    image = Image.new('RGB', (size, size + 48), BG)
    source = Image.open(path).convert('RGBA').resize((size, size), Image.Resampling.LANCZOS)
    image.paste(source, (0, 48), source)
    ImageDraw.Draw(image).text((14, 10), title, fill=(235, 241, 248), font=ImageFont.truetype(FONT, 20))
    return image


def main():
    report = {'models': [validate('bee'), validate('hive_slot')]}
    (ROOT / 'checks/visual-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    for name, label in [('convert', 'convert — 2 оборота за 0,8 с'), ('gather', 'gather — наклон 45° и повороты головы')]:
        paths = sorted((ROOT / 'previews/bee-final/frames' / name).glob('*.png'))
        frames = [labeled(path, label) for path in paths]
        # GIF durations use centiseconds; distribute 60 frames over exactly one second.
        durations = [round((i + 1) * 100 / 60) * 10 - round(i * 100 / 60) * 10 for i in range(len(frames))]
        if name == 'convert':
            frames.append(frames[0].copy()); durations.append(700)
        palette = frames[0].quantize(colors=192)
        frames = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]
        frames[0].save(ROOT / 'previews' / (name + '.gif'), save_all=True, append_images=frames[1:],
                       duration=durations, loop=0, disposal=2, optimize=False)
    comparison = Image.new('RGB', (1000, 548), BG)
    for x, name, title in [(0, 'hive-before', 'Было — ширина 1,118 блока'),
                           (500, 'hive-final', 'Стало — ширина 0,999 блока')]:
        comparison.paste(labeled(ROOT / 'previews' / name / 'front.png', title, 500), (x, 0))
    comparison.save(ROOT / 'previews/hive-before-after.png')
    for model in ['bee-final', 'hive-final']:
        paths = sorted((ROOT / 'previews' / model / 'textures').glob('*.png'))
        sheet = Image.new('RGB', (8 * 180, 6 * 228), BG)
        for i, path in enumerate(paths):
            tile = labeled(path, path.stem, 180)
            sheet.paste(tile, ((i % 8) * 180, (i // 8) * 228))
        sheet.save(ROOT / 'previews' / (model + '-skins.png'))
    print(json.dumps({'valid': True, 'models': [m['stats'] for m in report['models']]}, indent=2))


if __name__ == '__main__':
    main()
