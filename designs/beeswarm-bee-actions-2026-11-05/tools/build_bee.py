"""Replace BeeSwarm gathering and conversion motion, preserving the current skins."""
from pathlib import Path
import json
import math
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def key(time):
    return f'{time:.6f}'.rstrip('0').rstrip('.') or '0'


def vec(values):
    return [round(float(value), 7) for value in values]


def sample(length, frequency, fn):
    count = round(length * 120)
    return {key(i * length / count): vec(fn(i * length / count, 2 * math.pi * frequency * i * length / count)) for i in range(count + 1)}


def reset_channels(bones):
    result = {bone['name']: {'rotation': [0, 0, 0], 'position': [0, 0, 0], 'scale': [1, 1, 1]} for bone in bones}
    for name in ('PollenLeft', 'PollenRight', 'Honey'):
        result[name]['scale'] = [0, 0, 0]
    return result


def smooth(value):
    value = min(1, max(0, value))
    return value * value * (3 - 2 * value)


def gather_rotation(time, phase):
    enter = smooth(time / .3)
    leave = 1 - smooth((time - 1.7) / .3)
    tilt = 45 * min(enter, leave)
    # Begin the side-to-side motion only once the bee is pointing into the flower.
    progress = min(1, max(0, (time - .3) / 1.4))
    yaw = 9 * math.sin(4 * math.pi * progress) * math.sin(math.pi * progress)
    return [tilt, yaw, 0]


def main():
    with zipfile.ZipFile(ROOT / 'source' / 'bee-before.model') as archive:
        entries = {name: archive.read(name) for name in archive.namelist()}
    geometry = json.loads(entries['model.json'])
    animation = json.loads(entries['model.animation'])
    bones = geometry['minecraft:geometry'][0]['bones']

    convert = reset_channels(bones)
    # 90-degree increments keep both turns explicit even in interpolating loaders.
    convert['Body']['rotation'] = {key(i * .1): [0, i * 90, 0] for i in range(9)}
    gather = reset_channels(bones)
    gather['Body']['rotation'] = sample(2, 1, gather_rotation)
    for side, sign in [('Left', 1), ('Right', -1)]:
        convert['Wing' + side]['rotation'] = sample(.8, 5, lambda t, p, sign=sign: [0, 0, sign * 40 * math.sin(p)])
        gather['Wing' + side]['rotation'] = sample(2, 5, lambda t, p, sign=sign: [0, 0, sign * 40 * math.sin(p)])
    animation['animations']['convert'] = {'loop': False, 'animation_length': .8, 'bones': convert}
    animation['animations']['gather'] = {'loop': True, 'animation_length': 2, 'bones': gather}
    entries['model.json'] = json.dumps(geometry, separators=(',', ':')).encode('utf8')
    entries['model.animation'] = json.dumps(animation, separators=(',', ':')).encode('utf8')
    (ROOT / 'bee.geo.json').write_text(json.dumps(geometry, indent=2) + '\n', encoding='utf8')
    (ROOT / 'bee.animation.json').write_text(json.dumps(animation, indent=2) + '\n', encoding='utf8')
    with zipfile.ZipFile(ROOT / 'bee.model', 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
    print(json.dumps({'convert': {'duration': .8, 'turns': 2, 'loop': False},
                      'gather': {'duration': 2, 'pitch': 45, 'yaw_limit': 9, 'loop': True},
                      'geometry_unchanged': True, 'textures': sum(name.endswith('.png') for name in entries)}, indent=2))


if __name__ == '__main__':
    main()
