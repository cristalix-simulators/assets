"""Import the 30 selected tools from verified source archives into the CIT pack.

Usage: py -3 tools/import_beeswarm_tools.py PATH_TO_DOWNLOADED_ARCHIVES
Archive names, download URLs and checksums are in beeswarm_tools.json.
Only new files are written; changed existing assets are never overwritten.
"""

import argparse
import copy
import hashlib
import json
from pathlib import Path
import struct
import zipfile


ROOT = Path(__file__).resolve().parents[1]
PACK_ROOT = ROOT / "resourcepacks" / "beeswarm"
MANIFEST = Path(__file__).with_name("beeswarm_tools.json")
ALLOWED_ANGLES = {-45, -22.5, 0, 22.5, 45}


def resource_path(reference, category, extension):
    namespace, name = reference.split(":", 1) if ":" in reference else ("minecraft", reference)
    if ".." in name.split("/") or name.startswith("/"):
        raise ValueError(f"Invalid resource reference: {reference}")
    return f"assets/{namespace}/{category}/{name}{extension}"


def resolve_model(archive, path, ancestors=()):
    if path in ancestors:
        raise ValueError(f"Model parent cycle: {path}")
    model = json.loads(archive.read(path).decode("utf-8"))
    if "loader" in model:
        raise ValueError(f"Unsupported custom model loader: {path}")
    resolved = {}
    if model.get("parent"):
        parent = resource_path(model["parent"], "models", ".json")
        # Selected tools have complete custom parents in the source archives.
        # A missing parent must not silently lose display transforms or geometry.
        if parent not in archive.namelist():
            raise ValueError(f"Missing model parent: {parent}")
        resolved = resolve_model(archive, parent, (*ancestors, path))
    textures = {**resolved.get("textures", {}), **model.get("textures", {})}
    display = {**resolved.get("display", {}), **model.get("display", {})}
    resolved.update(model)
    resolved["textures"] = textures
    resolved["display"] = display
    return resolved


def resolve_texture(reference, textures):
    visited = set()
    while reference.startswith("#"):
        if reference in visited:
            raise ValueError(f"Texture alias cycle: {reference}")
        visited.add(reference)
        reference = textures[reference[1:]]
    return resource_path(reference, "textures", ".png")


def prepare_tool(tool, archive, source):
    model = resolve_model(archive, tool["model_path"])
    elements = copy.deepcopy(model["elements"])
    if not elements:
        raise ValueError(f"Empty tool: {tool['id']}")
    texture_paths = set()
    for element in elements:
        for corner in ("from", "to"):
            if len(element[corner]) != 3 or any(v < -16 or v > 32 for v in element[corner]):
                raise ValueError(f"Unsupported Java 1.12 model bounds: {tool['id']}")
        rotation = element.get("rotation", {})
        if rotation and rotation.get("angle") not in ALLOWED_ANGLES:
            raise ValueError(f"Unsupported element rotation: {tool['id']}")
        for face in element["faces"].values():
            if len(face.get("uv", [])) != 4:
                raise ValueError(f"Missing explicit UVs: {tool['id']}")
            texture_paths.add(resolve_texture(face["texture"], model["textures"]))
            face["texture"] = "#0"
    if len(texture_paths) != 1:
        raise ValueError(f"Expected one tool atlas, got {texture_paths}")
    original_texture = texture_paths.pop()
    texture_data = archive.read(original_texture)
    if not texture_data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError(f"Invalid PNG: {original_texture}")
    width, height = struct.unpack(">II", texture_data[16:24])
    exported = {
        "credit": f"{source['title']} by {source['author']}; {source['license']}",
        "texture_size": [width, height],
        "textures": {"0": f"./{tool['id']}", "particle": f"./{tool['id']}"},
        "elements": elements,
        "display": model["display"],
    }
    if "ambientocclusion" in model:
        exported["ambientocclusion"] = model["ambientocclusion"]
    return exported, texture_data


def update_config_text(config_text, tools, nbt_key):
    config = json.loads(config_text)
    entries = config["cit_entries"]
    additions = {}
    for tool in tools:
        entry = {"match_names": [tool["id"]], "items": tool["item"], "nbt_key": nbt_key}
        if tool["id"] in entries:
            if entries[tool["id"]] != entry:
                raise ValueError(f"Existing CIT entry conflicts with imported tool: {tool['id']}")
        else:
            additions[tool["id"]] = entry
    if not additions:
        return config_text
    marker = '  "cit_entries": {\n'
    if config_text.count(marker) != 1:
        raise ValueError("Unexpected pack_config.json formatting; refusing to rewrite unrelated entries")
    lines = json.dumps(additions, ensure_ascii=False, indent=2).splitlines()[1:-1]
    inserted = "\n".join("  " + line for line in lines)
    if entries:
        inserted += ","
    updated = config_text.replace(marker, marker + inserted + "\n", 1)
    json.loads(updated)
    return updated


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    args = parser.parse_args()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    tools = manifest["tools"]
    if len(tools) != 30 or [tool["tier"] for tool in tools] != list(range(1, 31)):
        raise ValueError("Expected exactly 30 ordered tools")
    if len({tool["id"] for tool in tools}) != 30:
        raise ValueError("Duplicate tool IDs")

    archives = {}
    pending = {}
    try:
        for key, source in manifest["sources"].items():
            path = args.source_dir / source["archive"]
            if hashlib.sha512(path.read_bytes()).hexdigest() != source["sha512"]:
                raise ValueError(f"Source archive checksum mismatch: {path}")
            archives[key] = zipfile.ZipFile(path)
        destination = PACK_ROOT / manifest["cit_directory"]
        for tool in tools:
            exported, texture = prepare_tool(tool, archives[tool["source"]], manifest["sources"][tool["source"]])
            pending[destination / (tool["id"] + ".json")] = (
                json.dumps(exported, ensure_ascii=False, indent=2) + "\n"
            ).encode("utf-8")
            pending[destination / (tool["id"] + ".png")] = texture

        attribution = [
            "Beeswarm tools: 30 selected item variants (27 shovels, 3 shears).",
            "Order and Russian labels are project-specific; see tools/beeswarm_tools.json.",
            "",
        ]
        for source in manifest["sources"].values():
            attribution.extend([
                f"{source['title']} {source['version']} - {source['author']}",
                source["project_url"],
                f"License: {source['license']}",
                "https://creativecommons.org/licenses/by/4.0/" if source["license"] == "CC-BY-4.0"
                else "https://opensource.org/license/mit",
                "",
            ])
        attribution.extend([
            "Changes: selected tools renamed tool_01 through tool_30; custom model parents",
            "resolved into each model; texture references made local; particle textures",
            "point to each tool's atlas; new CIT rules use the sim_tool NBT key.",
            "Source element geometry, face UVs, display transforms and PNG pixels are preserved.",
            "The selected variants are not all unique silhouettes; some share geometry.",
            "",
        ])
        credit_path = PACK_ROOT / "assets/minecraft/licenses/beeswarm_tools/ATTRIBUTION.txt"
        pending[credit_path] = "\n".join(attribution).encode("utf-8")
        config_path = PACK_ROOT / "pack_config.json"
        config_text = config_path.read_text(encoding="utf-8")
        updated_config = update_config_text(config_text, tools, manifest["nbt_key"])

        # Check the whole import before writing any files.
        for path, data in pending.items():
            if path.exists() and path.read_bytes() != data:
                raise FileExistsError(f"Refusing to overwrite a changed asset: {path}")
        for path, data in pending.items():
            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
        if updated_config != config_text:
            config_path.write_text(updated_config, encoding="utf-8", newline="\n")
        print(f"Imported {len(tools)} tools with local textures and self-contained models.")
        print(f"CIT key: {manifest['nbt_key']}; values: tool_01 through tool_30.")
    finally:
        for archive in archives.values():
            archive.close()


if __name__ == "__main__":
    main()
