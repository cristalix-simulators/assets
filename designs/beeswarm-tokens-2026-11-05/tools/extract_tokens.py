"""Combine the supplied BeeSwarm tokens without changing their geometry or pixels."""
from pathlib import Path
import copy
import hashlib
import io
import json
import zipfile

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path('C:/Users/zbodn/Downloads/Telegram Desktop/resource-pack-5.0.0-1.zip')
PREFIX = 'assets/minecraft/bedrock/token/'
DEFAULT = 'red-boost'
RESOURCE_PATH = 'minecraft:bedrock/beeswarm/token.model'
EXPECTED_SOURCE_SHA256 = 'b94e4b85402adfa93504cc66a2b4b0e3c280d22477cf6012938c975e8543fd1d'


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf8')


def main():
    for folder in ['textures', 'source', 'checks', 'previews']:
        (ROOT / folder).mkdir(parents=True, exist_ok=True)
    source_bytes = SOURCE.read_bytes()
    assert sha256(source_bytes) == EXPECTED_SOURCE_SHA256, 'Source archive changed; inspect it first.'
    textures, variants, extras = {}, [], []
    original_geo, original_anim = None, None
    geometry_bytes = animation_bytes = None
    source_records = []
    with zipfile.ZipFile(io.BytesIO(source_bytes)) as archive:
        assert archive.testzip() is None
        members = sorted(n for n in archive.namelist() if n.startswith(PREFIX) and n.endswith('.zip'))
        assert len(members) == 56
        for member in members:
            token_id = Path(member).stem
            with zipfile.ZipFile(io.BytesIO(archive.read(member))) as token:
                assert token.testzip() is None
                geo_raw, anim_raw = token.read('model.json'), token.read('model.animation')
                geo, anim = json.loads(geo_raw), json.loads(anim_raw)
                if original_geo is None:
                    original_geo, original_anim = geo, anim
                    geometry_bytes, animation_bytes = geo_raw, anim_raw
                assert geo == original_geo, member
                assert anim == original_anim, member
                pngs = [n for n in token.namelist() if token.read(n).startswith(b'\x89PNG\r\n\x1a\n')]
                assert len(pngs) == 1, member
                source_png = pngs[0]
                data = token.read(source_png)
                with Image.open(io.BytesIO(data)) as im:
                    im.load()
                    assert im.size == (32, 32)
                    pixel_hash = sha256(im.convert('RGBA').tobytes())
                texture_key = 'triangulate-backup' if token_id == 'triangulate~' else token_id
                textures[texture_key] = data
                (ROOT / 'textures' / (texture_key + '.png')).write_bytes(data)
                entry = {
                    'id': token_id,
                    'texture_key': texture_key,
                    'archive_texture': texture_key + '.png',
                    'storage_path': 'beeswarm/token/' + texture_key + '.png',
                    'source_archive_entry': member,
                    'source_texture_entry': source_png,
                    'sha256': sha256(data),
                    'rgba_sha256': pixel_hash,
                }
                if token_id in ('template', 'triangulate~'):
                    entry['role'] = 'template' if token_id == 'template' else 'backup'
                    if token_id == 'triangulate~':
                        entry['same_pixels_as'] = 'template'
                    extras.append(entry)
                else:
                    variants.append(entry)
                source_records.append({**entry, 'geometry_sha256': sha256(geo_raw), 'animation_sha256': sha256(anim_raw)})
        (ROOT / 'source' / 'original-token.bbmodel').write_bytes(archive.read('assets/minecraft/mcpatcher/cit/token.bbmodel'))
    assert len(variants) == 54 and len(extras) == 2
    assert next(e for e in extras if e['role'] == 'backup')['rgba_sha256'] == next(e for e in extras if e['role'] == 'template')['rgba_sha256']
    (ROOT / 'source' / 'model.json').write_bytes(geometry_bytes)
    (ROOT / 'source' / 'model.animation').write_bytes(animation_bytes)
    geo = copy.deepcopy(original_geo)
    geo['minecraft:geometry'][0]['description']['identifier'] = 'geometry.beeswarm.token'
    write_json(ROOT / 'model.json', geo)
    (ROOT / 'model.animation').write_bytes(animation_bytes)
    (ROOT / 'texture.png').write_bytes(textures[DEFAULT])
    with zipfile.ZipFile(ROOT / 'token.model', 'w', compression=zipfile.ZIP_DEFLATED) as out:
        out.write(ROOT / 'model.json', 'model.json')
        out.writestr('model.animation', animation_bytes)
        out.writestr('texture.png', textures[DEFAULT])
        for key, data in sorted(textures.items()):
            out.writestr(key + '.png', data)
    catalog = {
        'model': RESOURCE_PATH,
        'source_archive': SOURCE.name,
        'source_sha256': EXPECTED_SOURCE_SHA256,
        'default_texture_key': DEFAULT,
        'default_texture_alias': 'texture',
        'texture_size': [32, 32],
        'variant_count': len(variants),
        'extra_texture_count': len(extras),
        'animations': {key: {'length': value['animation_length'], 'loop': value.get('loop', False)} for key, value in original_anim['animations'].items()},
        'variants': variants,
        'extras': extras,
    }
    write_json(ROOT / 'catalog.json', catalog)
    geometry = geo['minecraft:geometry'][0]
    report = {
        'source': str(SOURCE),
        'source_sha256': EXPECTED_SOURCE_SHA256,
        'source_archives': len(source_records),
        'gameplay_variants': len(variants),
        'extras': 2,
        'unique_pixel_textures': len({e['rgba_sha256'] for e in source_records}),
        'common_geometry': True,
        'common_animation': True,
        'geometry_change': 'identifier only: geometry.unknown -> geometry.beeswarm.token',
        'texture_changes': 'none; every source PNG is preserved byte for byte',
        'backup_filename_change': 'triangulate.png~ -> triangulate-backup.png; bytes preserved',
        'bones': len(geometry['bones']),
        'cubes': sum(len(b.get('cubes', [])) for b in geometry['bones']),
        'animations': catalog['animations'],
        'source_records': source_records,
    }
    write_json(ROOT / 'checks' / 'extraction.json', report)

    # Contact sheet for identifying the source textures; the PNG assets are untouched.
    font = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 16)
    title = ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', 26)
    cells = variants + extras
    sheet = Image.new('RGB', (1200, 112 + 7 * 184), '#242b33')
    draw = ImageDraw.Draw(sheet)
    draw.text((24, 18), 'BeeSwarm: 54 токена + шаблон и резервный дубль', fill='#ffffff', font=title)
    draw.text((24, 62), 'Текстуры 32×32 из resource-pack-5.0.0-1.zip, исходные пиксели сохранены.', fill='#c2ccd8', font=font)
    for i, entry in enumerate(cells):
        x, y = (i % 8) * 150, 112 + (i // 8) * 184
        with Image.open(ROOT / 'textures' / entry['archive_texture']) as im:
            im = im.convert('RGBA').resize((128, 128), Image.Resampling.NEAREST)
            sheet.paste(im, (x + 11, y), im)
        label = entry['texture_key']
        if len(label) > 18:
            cut = label.rfind('-', 0, 18) + 1
            label = label[:cut] + '\n' + label[cut:]
        draw.multiline_text((x + 6, y + 132), label, font=font, fill='#dce5ef', spacing=2)
    sheet.save(ROOT / 'previews' / 'source-textures.png')
    print(json.dumps({k: v for k, v in report.items() if k != 'source_records'}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
