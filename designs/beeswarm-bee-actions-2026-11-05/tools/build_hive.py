"""Fit the existing hive slot inside a block without changing its UVs or skins."""
from pathlib import Path
import json
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    measured = json.loads((ROOT / 'checks/hive-before-native.json').read_text('utf8'))['total_bounds']
    factor = 15.98 / max(measured['size'])
    center = [(a + b) / 2 for a, b in zip(measured['min'], measured['max'])]
    # Bedrock source X is mirrored when loaded into Blockbench's world space.
    world_offset = [target - factor * old for target, old in zip([0, 8, 0], center)]
    offset = [-world_offset[0], world_offset[1], world_offset[2]]
    with zipfile.ZipFile(ROOT / 'source/hive_slot-before.model') as archive:
        entries = {name: archive.read(name) for name in archive.namelist()}
    geometry = json.loads(entries['model.json'])

    def point(values):
        return [round(value * factor + shift, 7) for value, shift in zip(values, offset)]

    for geo in geometry['minecraft:geometry']:
        for bone in geo['bones']:
            bone['pivot'] = point(bone.get('pivot', [0, 0, 0]))
            for cube in bone.get('cubes', []):
                cube['origin'] = point(cube['origin'])
                cube['size'] = [round(value * factor, 7) for value in cube['size']]
                if 'pivot' in cube:
                    cube['pivot'] = point(cube['pivot'])
                if 'inflate' in cube:
                    cube['inflate'] *= factor
        geo['description'].update(visible_bounds_width=1.05, visible_bounds_height=1.05,
                                  visible_bounds_offset=[0, .5, 0])
    entries['model.json'] = json.dumps(geometry, separators=(',', ':')).encode('utf8')
    with zipfile.ZipFile(ROOT / 'hive_slot.model', 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
    (ROOT / 'hive_slot.geo.json').write_text(json.dumps(geometry, indent=2) + '\n', encoding='utf8')
    fit = {'scale': factor, 'offset': offset, 'source_bounds': measured, 'target_max_units': 15.98}
    (ROOT / 'checks/hive-fit.json').write_text(json.dumps(fit, indent=2) + '\n', encoding='utf8')
    print(json.dumps(fit, indent=2))


if __name__ == '__main__':
    main()
