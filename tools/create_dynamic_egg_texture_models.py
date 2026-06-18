from __future__ import annotations

import json
import re
import shutil
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EGG_DIR = ROOT / "resourcepack/assets/minecraft/bedrock/egg"
BACKUP_ROOT = ROOT / "tools/backups"
SIMPLE_MANIFEST = ROOT / "resourcepack/aliensimulator_simpleblocks_manifest.json"
EGG_MANIFEST = EGG_DIR / "egg_texture_manifest.json"
GROUPS = {
    "common": ["common", "rare", "epic"],
    "legendary": ["legendary", "mythic"],
}


def path(kind: str) -> Path:
    return EGG_DIR / f"egg_{kind}.model"


def read_zip(model_path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(model_path, "r") as zf:
        return {name: zf.read(name) for name in zf.namelist()}


def write_zip(model_path: Path, entries: dict[str, bytes]) -> None:
    temp = model_path.with_suffix(model_path.suffix + ".tmp")
    with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    temp.replace(model_path)


def backup_existing() -> Path:
    stamp = time.strftime("%Y%m%d_%H%M%S")
    backup = BACKUP_ROOT / f"before_dynamic_egg_texture_models_{stamp}"
    backup.mkdir(parents=True, exist_ok=False)
    for model_path in sorted(EGG_DIR.glob("egg_*.model")):
        shutil.copy2(model_path, backup / model_path.name)
    if EGG_MANIFEST.exists():
        shutil.copy2(EGG_MANIFEST, backup / EGG_MANIFEST.name)
    return backup


def texture_key(base: str, kind: str) -> str:
    return "texture" if kind == base else f"texture_{kind}"


def texture_file(base: str, kind: str) -> str:
    return "texture.png" if kind == base else f"texture_{kind}.png"


def consolidate() -> list[dict[str, str]]:
    rows = []
    for base, kinds in GROUPS.items():
        base_entries = read_zip(path(base))
        entries = {
            name: data
            for name, data in base_entries.items()
            if not (name in {"model.png", "texture.png"} or (name.startswith("texture_") and name.endswith(".png")))
        }
        base_png = base_entries["model.png"]
        entries["model.png"] = base_png
        entries["texture.png"] = base_png
        entries[f"texture_{base}.png"] = base_png
        for kind in kinds:
            png = read_zip(path(kind))["model.png"]
            entries[texture_file(base, kind)] = png
            rows.append(
                {
                    "egg": f"egg_{kind}.model",
                    "model": f"assets/minecraft/bedrock/egg/egg_{base}.model",
                    "bedrock_texture": texture_key(base, kind),
                }
            )
        write_zip(path(base), entries)
    return rows


def update_simple_manifest(rows: list[dict[str, str]]) -> int:
    lookup = {row["egg"]: row for row in rows}
    manifest = json.loads(SIMPLE_MANIFEST.read_text(encoding="utf-8-sig"))
    changed = 0
    for block in manifest.get("blocks", []):
        model = block.get("model", "")
        name = model.rsplit("/", 1)[-1]
        row = lookup.get(name)
        if not row:
            continue
        block["model"] = row["model"]
        block["bedrock_texture"] = row["bedrock_texture"]
        block["egg_rarity"] = name.removeprefix("egg_").removesuffix(".model")
        changed += 1
    SIMPLE_MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return changed


def update_java_credits(rows: list[dict[str, str]]) -> int:
    manifest = json.loads(SIMPLE_MANIFEST.read_text(encoding="utf-8"))
    changed = 0
    for block in manifest.get("blocks", []):
        if "/egg/" not in block.get("model", ""):
            continue
        java_path = ROOT / "resourcepack" / block["java_model"]
        if not java_path.exists():
            continue
        data = json.loads(java_path.read_text(encoding="utf-8"))
        credit = f"Generated from {block['model']} using bedrock_texture={block.get('bedrock_texture', 'texture')}"
        if data.get("credit") != credit:
            data["credit"] = credit
            java_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            changed += 1
    return changed


def main() -> None:
    required = [path(kind) for kinds in GROUPS.values() for kind in kinds]
    missing = [str(model_path) for model_path in required if not model_path.exists()]
    if missing:
        raise FileNotFoundError("Missing source egg models:\n" + "\n".join(missing))
    backup = backup_existing()
    rows = consolidate()
    for kind in ("rare", "epic", "mythic"):
        model_path = path(kind)
        if model_path.exists():
            model_path.unlink()
    EGG_MANIFEST.write_text(json.dumps({"eggs": rows}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest_changed = update_simple_manifest(rows)
    credits_changed = update_java_credits(rows)
    print("egg_models=2")
    print(f"egg_rows={len(rows)}")
    print(f"simple_manifest_rows_updated={manifest_changed}")
    print(f"java_credits_updated={credits_changed}")
    print(f"backup={backup}")


if __name__ == "__main__":
    main()
