"""Package the native Blockbench hive-slot export and its embedded texture variants."""

import base64
import hashlib
import json
from pathlib import Path
import zipfile


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "model_sources/beeswarm/hive_slot"
PACK = ROOT / "resourcepacks/beeswarm"
SKINS = ROOT / "storage/beeswarm/hive_slot"


def write_entry(archive, name, data):
    entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
    entry.create_system = 3
    entry.external_attr = 0o100644 << 16
    archive.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


def main():
    project = json.loads((SOURCE / "hive_slot.bbmodel").read_text(encoding="utf-8"))
    geometry = json.loads((SOURCE / "hive_slot.geo.json").read_text(encoding="utf-8"))
    textures = project["textures"]
    if len(textures) != 43 or textures[0]["name"] != "basic_icon.png":
        raise ValueError("Expected the basic slot and all 43 source textures")
    cubes = [cube for bone in geometry["minecraft:geometry"][0]["bones"] for cube in bone.get("cubes", [])]
    if len(cubes) != 9:
        raise ValueError("Expected the original nine-cube slot geometry")
    for cube in cubes:
        # Blockbench writes an unset inflate as null; omission means no inflation.
        if cube.get("inflate") is None:
            cube.pop("inflate", None)
    model_bytes = (json.dumps(geometry, indent=2) + "\n").encode("utf-8")
    SKINS.mkdir(parents=True, exist_ok=True)
    target = PACK / "assets/minecraft/bedrock/beeswarm/hive_slot.model"
    target.parent.mkdir(parents=True, exist_ok=True)
    variants = []
    with zipfile.ZipFile(target, "w") as archive:
        write_entry(archive, "model.json", model_bytes)
        for index, texture in enumerate(textures, 1):
            name = texture["name"]
            if Path(name).name != name or not texture["source"].startswith("data:image/png;base64,"):
                raise ValueError(f"Invalid embedded texture: {name}")
            payload = base64.b64decode(texture["source"].split(",", 1)[1], validate=True)
            (SKINS / name).write_bytes(payload)
            write_entry(archive, f"texture_{index}.png", payload)
            if index == 1:
                default_texture = payload
            variants.append({
                "id": name.removesuffix(".png").removesuffix("_icon"),
                "texture_id": index,
                "archive_texture": f"texture_{index}.png",
                "storage_path": f"beeswarm/hive_slot/{name}",
                "sha256": hashlib.sha256(payload).hexdigest(),
            })
        write_entry(archive, "texture.png", default_texture)
        # Same compatibility alias and numbered-skin convention as the existing pet model.
        write_entry(archive, "model.png", default_texture)
    with zipfile.ZipFile(target) as archive:
        if archive.testzip() is not None:
            raise ValueError("Broken hive-slot model archive")
    catalog = {
        "model": "minecraft:bedrock/beeswarm/hive_slot.model",
        "source_model": "assets/minecraft/mcpatcher/cit/basic_hive_slot.json",
        "author": "AnolXD",
        "geometry": "normal slot; gifted source models share these textures and add separate star geometry",
        "variants": variants,
    }
    (SKINS / "catalog.json").write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"Packaged one hive-slot model with {len(variants)} textures: {target}")


if __name__ == "__main__":
    main()
