import argparse
import hashlib
import io
import json
import os
import re
import shutil
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


ROOT_DIR = Path(__file__).resolve().parent
CONFIG_PATH = ROOT_DIR / "rp_config.json"
SHA1_OUTPUT_NAMES = {"sha1", "sha1hex"}
REPRODUCIBLE_ZIP_TIMESTAMP = (1980, 1, 1, 0, 0, 0)
REPRODUCIBLE_ZIP_FILE_MODE = 0o100644
REPRODUCIBLE_ZIP_COMPRESSION_LEVEL = 9
IMAGE_FILE_EXTENSIONS = {
    ".bmp",
    ".gif",
    ".jpeg",
    ".jpg",
    ".png",
    ".tga",
    ".webp",
}


def reproducible_zip_info(filename: str) -> zipfile.ZipInfo:
    """Create platform-independent metadata for a regular ZIP file entry."""
    info = zipfile.ZipInfo(filename, date_time=REPRODUCIBLE_ZIP_TIMESTAMP)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.create_system = 3
    info.external_attr = REPRODUCIBLE_ZIP_FILE_MODE << 16
    return info


def write_reproducible_zip_entry(
    archive: zipfile.ZipFile,
    filename: str,
    payload: bytes,
) -> None:
    archive.writestr(
        reproducible_zip_info(filename),
        payload,
        compress_type=zipfile.ZIP_DEFLATED,
        compresslevel=REPRODUCIBLE_ZIP_COMPRESSION_LEVEL,
    )

IMAGE_FILE_WARNING_KB = 100
IMAGE_FILE_WARNING_BYTES = IMAGE_FILE_WARNING_KB * 1024
OTHER_FILE_WARNING_MB = 1
OTHER_FILE_WARNING_BYTES = OTHER_FILE_WARNING_MB * 1024 * 1024
PACK_CONFIG_NAME = "pack_config.json"
PACK_NAME_PLACEHOLDER = "{pack}"
# JSON files whose top-level keys are merged across layers instead of replaced.
MERGED_JSON_FILES = {"assets/minecraft/sounds.json"}
DONATE_ICONS_DIR = ROOT_DIR / "storage" / "alien" / "donate"
DONATE_ICON_EXCLUDED_PREFIXES = ("alien_banner_",)
DONATE_ICON_EXCLUDED_KEYWORDS = ("booster",)
EVENT_ICON_PREFIX = "event-"
EVENT_CIT_DIR = (
    ROOT_DIR
    / "resourcepacks"
    / "alien"
    / "assets"
    / "minecraft"
    / "mcpatcher"
    / "cit"
    / "donate"
    / "events"
)
CIT_ITEM_ALIASES = {
    # Legacy Bukkit Material.SEEDS / id 295 is wheat_seeds in the client item registry.
    "SEEDS": "wheat_seeds",
}


@dataclass
class Config:
    pack_name: str
    project_name: str
    project_version: str
    layer_dirs: List[Path]
    output_dir: Path
    output_name: Optional[str]
    nbt_key: str
    default_type: str
    exact_types: Dict[str, str]
    keyword_types: Dict[str, str]
    cit_entries: Dict[str, Dict[str, Any]]
    normalize_pet_alpha: bool = False

    @property
    def output_zip(self) -> Path:
        output_name = self.output_name or f"{self.project_name}-rp-{self.project_version}.zip"
        output_name = output_name.replace(PACK_NAME_PLACEHOLDER, self.pack_name)
        if output_name.lower() in SHA1_OUTPUT_NAMES:
            output_name = f"{self.project_name}-rp-{self.project_version}.zip"
        if not output_name.endswith(".zip"):
            output_name = f"{output_name}.zip"
        return self.resolved_output_dir / output_name

    @property
    def resolved_output_dir(self) -> Path:
        return Path(str(self.output_dir).replace(PACK_NAME_PLACEHOLDER, self.pack_name))

    @property
    def should_hash_output_name(self) -> bool:
        return bool(self.output_name and self.output_name.lower() in SHA1_OUTPUT_NAMES)

    @classmethod
    def load(
        cls,
        pack_name: str,
        root: "RootConfig",
        output_dir: Optional[Path] = None,
        output_name: Optional[str] = None,
        project_name: Optional[str] = None,
        project_version: Optional[str] = None,
    ) -> "Config":
        layer_dirs = [root.shared_dir, root.pack_dir(pack_name)]
        raw: Dict[str, Any] = {}
        for layer_dir in layer_dirs:
            raw = deep_merge(raw, read_json(layer_dir / PACK_CONFIG_NAME))

        general = raw.get("general", {})
        exact_types = raw.get("exact_types", {})
        keyword_types = raw.get("keyword_types", {})
        cit_entries = raw.get("cit_entries", {})

        default_type = str(
            os.environ.get("RP_DEFAULT_TYPE", general.get("default_type", "CLAY_BALL"))
        ).upper()

        return cls(
            normalize_pet_alpha=bool(general.get("normalize_pet_alpha", False)),
            pack_name=pack_name,
            project_name=project_name
            or str(os.environ.get("RP_PROJECT_NAME", general.get("project_name", pack_name))),
            project_version=project_version
            or str(os.environ.get("RP_PROJECT_VERSION", general.get("project_version", "1.0.0"))),
            layer_dirs=layer_dirs,
            output_dir=output_dir or root.output_dir,
            output_name=output_name or root.output_name,
            nbt_key=str(os.environ.get("RP_NBT_KEY", general.get("nbt_key", "custom"))),
            default_type=default_type,
            exact_types={
                str(name).lower(): str(item_type).upper()
                for name, item_type in exact_types.items()
            },
            keyword_types={
                str(keyword).lower(): str(item_type).upper()
                for keyword, item_type in keyword_types.items()
            },
            cit_entries={
                str(name).lower(): value
                for name, value in cit_entries.items()
                if isinstance(value, dict)
            },
        )


@dataclass
class RootConfig:
    packs_dir: Path
    shared_pack: str
    output_dir: Path
    output_name: Optional[str]

    @property
    def shared_dir(self) -> Path:
        return self.packs_dir / self.shared_pack

    def pack_dir(self, pack_name: str) -> Path:
        return self.packs_dir / pack_name

    def available_packs(self) -> List[str]:
        if not self.packs_dir.is_dir():
            return []
        return sorted(
            path.name
            for path in self.packs_dir.iterdir()
            if path.is_dir()
            and path.name != self.shared_pack
            and (path / PACK_CONFIG_NAME).is_file()
        )

    @classmethod
    def load(cls, path: Path, packs_dir: Optional[Path] = None) -> "RootConfig":
        path = path.resolve()
        if not path.exists():
            raise FileNotFoundError(f"Config file was not found: {path}")

        paths = read_json(path).get("paths", {})
        config_dir = path.parent
        output_name = os.environ.get("RP_OUTPUT_NAME", paths.get("output_name"))
        root = cls(
            packs_dir=packs_dir
            or resolve_path(
                os.environ.get("RP_PACKS_DIR", paths.get("packs_dir", "resourcepacks")),
                config_dir,
            ),
            shared_pack=str(paths.get("shared_pack", "shared")),
            output_dir=resolve_path(
                os.environ.get("RP_OUTPUT_DIR", paths.get("output_dir", "build/resourcepack")),
                config_dir,
            ),
            output_name=str(output_name) if output_name is not None else None,
        )
        if not root.shared_dir.is_dir():
            raise FileNotFoundError(f"Shared resource pack was not found: {root.shared_dir}")
        return root


def read_json(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        return {}
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return data


def deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def merge_pack_layers(layer_dirs: List[Path], staging_dir: Path) -> None:
    """Overlay pack layers in order; later layers override earlier files."""
    owners: Dict[str, Path] = {}
    merged_json: Dict[str, Dict[str, Any]] = {}

    for layer_dir in layer_dirs:
        if not layer_dir.is_dir():
            raise FileNotFoundError(f"Resource pack layer was not found: {layer_dir}")
        for src in sorted(layer_dir.rglob("*")):
            if not src.is_file() or src.name == ".gitkeep":
                continue
            rel_path = src.relative_to(layer_dir).as_posix()
            if rel_path == PACK_CONFIG_NAME:
                continue

            if rel_path in MERGED_JSON_FILES:
                layer_data = read_json(src)
                existing = merged_json.setdefault(rel_path, {})
                for key in sorted(set(existing) & set(layer_data)):
                    print(
                        f'Layer "{layer_dir.name}" overrides key "{key}" in "{rel_path}"'
                    )
                existing.update(layer_data)
                continue

            previous_owner = owners.get(rel_path)
            if previous_owner is not None:
                print(
                    f'Layer "{layer_dir.name}" overrides "{rel_path}" '
                    f'from "{previous_owner.name}"'
                )
            owners[rel_path] = layer_dir

            dst = staging_dir / rel_path
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    for rel_path, data in merged_json.items():
        dst = staging_dir / rel_path
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )


def resolve_path(value: Any, base_dir: Path) -> Path:
    path = Path(str(value)).expanduser()
    if path.is_absolute():
        return path
    return (base_dir / path).resolve()


def bundle_donate_icons(
    directory: Path = DONATE_ICONS_DIR,
    size: int = 64,
    alpha_threshold: Optional[int] = None,
) -> List[Path]:
    """Crop, scale, and center donation icons on a consistent square canvas.

    Banners and authored pixel-art boosters are intentionally excluded. Each
    processed icon keeps its aspect ratio, is fitted by its visible alpha
    bounds, and is centered with a small margin. Soft alpha is preserved by
    default so diagonal edges remain antialiased.
    """
    if size <= 0:
        raise ValueError("Icon size must be greater than zero")
    if alpha_threshold is not None and not 0 <= alpha_threshold <= 255:
        raise ValueError("Alpha threshold must be between 0 and 255")
    if not directory.is_dir():
        raise FileNotFoundError(f"Donation icon directory was not found: {directory}")

    try:
        from PIL import Image
    except ImportError as error:
        raise RuntimeError(
            "Pillow is required to bundle donation icons. Install it with "
            '"py -m pip install Pillow".'
        ) from error

    processed: List[Path] = []
    for path in sorted(directory.rglob("*.png")):
        if path.name.startswith(DONATE_ICON_EXCLUDED_PREFIXES) or any(
            keyword in path.stem.lower()
            for keyword in DONATE_ICON_EXCLUDED_KEYWORDS
        ):
            continue

        target_size = size

        with Image.open(path) as source:
            icon = source.convert("RGBA")

        visible_bounds = icon.getchannel("A").getbbox()
        if visible_bounds is None:
            raise ValueError(f'Donation icon is fully transparent: "{path}"')
        icon = icon.crop(visible_bounds)

        content_size = max(1, target_size - max(4, round(target_size * 0.06)))
        scale = min(content_size / icon.width, content_size / icon.height)
        resized_size = (
            max(1, round(icon.width * scale)),
            max(1, round(icon.height * scale)),
        )
        if resized_size != icon.size:
            # Preserve authored pixel edges when a small icon needs enlarging.
            # Lanczos is only useful while reducing a genuinely larger source;
            # using it for 32/64 px upscales is what caused blurry donation art.
            resampling = (
                Image.Resampling.LANCZOS
                if scale < 1
                else Image.Resampling.NEAREST
            )
            icon = icon.resize(resized_size, resampling)
        canvas = Image.new("RGBA", (target_size, target_size), (0, 0, 0, 0))
        offset = (
            (target_size - icon.width) // 2,
            (target_size - icon.height) // 2,
        )
        canvas.alpha_composite(icon, offset)

        if alpha_threshold is not None:
            red, green, blue, alpha = canvas.split()
            alpha = alpha.point(lambda value: 255 if value >= alpha_threshold else 0)
            canvas = Image.merge("RGBA", (red, green, blue, alpha))

        temporary_path = path.with_name(f".{path.name}.tmp")
        try:
            canvas.save(temporary_path, format="PNG", optimize=True)
            temporary_path.replace(path)
        finally:
            temporary_path.unlink(missing_ok=True)

        processed.append(path)
        if path.name.startswith(EVENT_ICON_PREFIX):
            EVENT_CIT_DIR.mkdir(parents=True, exist_ok=True)
            cit_path = EVENT_CIT_DIR / path.name
            shutil.copy2(path, cit_path)
            print(f'Added event icon "{path.name}" to CIT item textures')
        print(
            f'Bundled donation icon "{path.name}" as {target_size}x{target_size} '
            f"with {icon.width}x{icon.height} visible content"
        )

    return processed


class PackBuilder:
    def __init__(self, config: Config) -> None:
        self.config = config
        self.input_dir = Path()

    def build(self) -> None:
        print(
            f'\nBuilding pack "{self.config.pack_name}" from layers: '
            + ", ".join(layer.name for layer in self.config.layer_dirs)
        )
        self.config.output_zip.parent.mkdir(parents=True, exist_ok=True)

        with tempfile.TemporaryDirectory(
            prefix=f"{self.config.project_name}-rp-staging-"
        ) as staging, tempfile.TemporaryDirectory(
            prefix=f"{self.config.project_name}-rp-bundler-"
        ) as tmp:
            self.input_dir = Path(staging)
            merge_pack_layers(self.config.layer_dirs, self.input_dir)

            in_minecraft_dir = self.input_dir / "assets" / "minecraft"
            if not in_minecraft_dir.exists():
                raise FileNotFoundError(
                    "assets/minecraft directory was not found in any layer of pack "
                    f'"{self.config.pack_name}": '
                    + ", ".join(str(layer) for layer in self.config.layer_dirs)
                )

            temp_dir = Path(tmp)
            out_minecraft_dir = temp_dir / "assets" / "minecraft"

            self._process_cit(in_minecraft_dir, out_minecraft_dir)
            self._copy_mcpatcher_non_cit_assets(in_minecraft_dir, out_minecraft_dir)
            self._copy_model_files(in_minecraft_dir, out_minecraft_dir)
            self._copy_standard_minecraft_assets(in_minecraft_dir, out_minecraft_dir)
            self._write_cit_properties_index(out_minecraft_dir)
            self._copy_extra_asset_namespaces(temp_dir)
            self._copy_root_pack_files(temp_dir)
            self._validate_chest_cit_textures(out_minecraft_dir)
            self._write_zip(temp_dir)

        if self.config.should_hash_output_name:
            self._rename_output_to_sha1()

        resourcepack_sha1 = self.sha1_file(self.config.output_zip)
        print(f"\nResource pack SHA-1: {resourcepack_sha1}")
        print(f"\nResource pack saved to: {self.config.output_zip}")

    @staticmethod
    def _validate_chest_cit_textures(minecraft_dir: Path) -> None:
        """Reject incomplete chest models instead of shipping missing texture references."""
        chest_dir = minecraft_dir / "mcpatcher" / "cit" / "chests"
        assets_dir = minecraft_dir.parent.resolve()
        missing = []
        for model_path in sorted(chest_dir.glob("*.json")):
            model = json.loads(model_path.read_text(encoding="utf-8"))
            textures = model.get("textures", {})
            for key, reference in textures.items():
                visited = set()
                while reference.startswith("#"):
                    alias = reference[1:]
                    if alias in visited or alias not in textures:
                        raise ValueError(f"Invalid texture alias {reference} in {model_path.name}")
                    visited.add(alias)
                    reference = textures[alias]
                suffix = reference if reference.endswith(".png") else reference + ".png"
                if reference.startswith("./"):
                    texture_path = model_path.parent / suffix[2:]
                else:
                    namespace, separator, relative = suffix.partition(":")
                    if not separator:
                        namespace, relative = "minecraft", namespace
                    texture_path = assets_dir / namespace / "textures" / relative
                texture_path = texture_path.resolve()
                if not texture_path.is_relative_to(assets_dir):
                    raise ValueError(f"Texture outside resource pack: {reference}")
                if not texture_path.is_file():
                    missing.append(f"{model_path.name} #{key}: {reference}")
                elif texture_path.suffix == ".png":
                    header = texture_path.read_bytes()[:24]
                    if header[:8] != b"\x89PNG\r\n\x1a\n":
                        raise ValueError(f"Invalid chest PNG: {texture_path}")
                    width = int.from_bytes(header[16:20], "big")
                    height = int.from_bytes(header[20:24], "big")
                    if width > 0 and height > width and height % width == 0:
                        metadata = texture_path.with_suffix(".png.mcmeta")
                        if not metadata.is_file():
                            missing.append(f"{model_path.name} #{key}: {reference}.mcmeta")
        if missing:
            raise FileNotFoundError("Missing CIT chest textures; include their files in the repository:\n" + "\n".join(missing))


    def resolve_item_type(self, name: str) -> str:
        normalized_name = name.lower()

        if normalized_name in self.config.exact_types:
            return self.config.exact_types[normalized_name]

        for keyword, item_type in self.config.keyword_types.items():
            if keyword in normalized_name:
                return item_type

        return self.config.default_type

    def resolve_cit_item_name(self, item_type: str) -> str:
        normalized_item_type = item_type.upper()
        return CIT_ITEM_ALIASES.get(normalized_item_type, normalized_item_type)

    def resolve_cit_item_value(self, item_types: str) -> str:
        return " ".join(
            self.resolve_cit_item_name(item_type)
            for item_type in item_types.split()
            if item_type.strip()
        )

    def make_cit_base(self, name: str) -> Dict[str, str]:
        item_type = self.resolve_item_type(name)
        return {
            "type": "item",
            "matchItems": self.resolve_cit_item_value(item_type),
            "_textureItem": item_type.split()[0],
            f"nbt.{self.config.nbt_key}": f"pattern:{name}",
        }

    def make_cit_variants(self, texture_name: str) -> List[Tuple[str, Dict[str, str]]]:
        entry = self.config.cit_entries.get(texture_name.lower(), {})
        raw_match_names = entry.get("match_names", [texture_name])
        raw_items = entry.get("items")
        raw_nbt_key = entry.get("nbt_key")

        match_names = [
            str(match_name).strip()
            for match_name in raw_match_names
            if str(match_name).strip()
        ]
        if not match_names:
            match_names = [texture_name]

        if isinstance(raw_items, list):
            items_value = " ".join(
                str(item).upper() for item in raw_items if str(item).strip()
            )
        elif raw_items is None:
            items_value = None
        else:
            items_value = str(raw_items).upper()
        if items_value:
            items_value = self.resolve_cit_item_value(items_value)

        variants = []
        for match_name in match_names:
            props = self.make_cit_base(match_name)
            if raw_nbt_key:
                nbt_value = props.pop(f"nbt.{self.config.nbt_key}")
                props[f"nbt.{str(raw_nbt_key).strip()}"] = nbt_value
            if items_value:
                props["matchItems"] = items_value
                props["_textureItem"] = (
                    str(raw_items[0]).upper()
                    if isinstance(raw_items, list) and raw_items
                    else str(raw_items).upper()
                ).split()[0]
            variants.append((match_name, props))

        return variants

    def _process_cit(self, in_minecraft_dir: Path, out_minecraft_dir: Path) -> None:
        src_mcpatcher_root = in_minecraft_dir / "mcpatcher"
        if not src_mcpatcher_root.exists():
            return

        src_cit_root = src_mcpatcher_root / "cit"
        if not src_cit_root.exists():
            src_cit_root = src_mcpatcher_root

        dst_cit_root = out_minecraft_dir / "mcpatcher" / "cit"
        all_jsons = {
            f.relative_to(src_cit_root).with_suffix(""): f
            for f in self.find_files(src_cit_root, ".json")
        }

        for png in self.find_files(src_cit_root, ".png"):
            rel_path = png.relative_to(src_cit_root)
            rel_without_suffix = rel_path.with_suffix("")
            name = png.stem

            out_png = dst_cit_root / rel_path
            out_png.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(png, out_png)

            model_json = all_jsons.get(rel_without_suffix)

            if model_json is not None:
                out_json = dst_cit_root / model_json.relative_to(src_cit_root)
                out_json.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(model_json, out_json)

            for match_name, base_props in self.make_cit_variants(name):
                if model_json is not None:
                    props = self.make_output_props(
                        base_props,
                        {"model": f"{name}.json"},
                    )
                    print(
                        f'Writing model properties for "{rel_path.as_posix()}"'
                        f' with match "{match_name}"'
                    )
                else:
                    props = self.make_output_props(
                        base_props,
                        {"texture": name},
                    )
                    print(
                        f'Writing texture properties for "{rel_path.as_posix()}"'
                        f' with match "{match_name}"'
                    )

                out_props = out_png.parent / f"{match_name}.properties"
                self.write_properties(props, out_props)

        self._copy_cit_non_png_files(src_cit_root, dst_cit_root)

        currency_cit = dst_cit_root / "currency"
        if currency_cit.is_dir():
            shutil.copytree(
                currency_cit,
                out_minecraft_dir / "optifine" / "cit" / "currency",
                dirs_exist_ok=True,
            )

        # Modern OptiFine uses optifine/cit; retain mcpatcher for Cristalix.
        booster_cit = dst_cit_root / "donate" / "boosters"
        if booster_cit.is_dir():
            shutil.copytree(
                booster_cit,
                out_minecraft_dir / "optifine" / "cit" / "donate" / "boosters",
                dirs_exist_ok=True,
            )

    def _copy_model_files(self, in_minecraft_dir: Path, out_minecraft_dir: Path) -> None:
        src_models_root = in_minecraft_dir / "bedrock"
        if not src_models_root.exists():
            return

        dst_bedrock_root = out_minecraft_dir / "bedrock"
        sounds_root = in_minecraft_dir / "sounds"

        for model_file in self.find_files(src_models_root, ".model"):
            rel_path = model_file.relative_to(src_models_root)
            out_model = dst_bedrock_root / rel_path
            out_model.parent.mkdir(parents=True, exist_ok=True)

            sound_names = self.find_model_sound_names(model_file)
            if sound_names:
                self.write_model_with_sounds(
                    model_file,
                    out_model,
                    sounds_root,
                    sound_names,
                )
                print(
                    f'Packing model "{rel_path.as_posix()}" with sounds: '
                    f'{", ".join(sound_names)}'
                )
            else:
                shutil.copy2(model_file, out_model)
                print(f'Copying model "{rel_path.as_posix()}"')

    @classmethod
    def find_model_sound_names(cls, model_file: Path) -> List[str]:
        try:
            with zipfile.ZipFile(model_file, "r") as archive:
                try:
                    animation_data = archive.read("model.animation")
                except KeyError:
                    return []
                animation = json.loads(animation_data)
        except (json.JSONDecodeError, zipfile.BadZipFile) as error:
            raise ValueError(f"Invalid model archive: {model_file}") from error

        unsupported_molang = re.search(
            rb"\b(?:ysm|eyelib)\.[A-Za-z0-9_]+|\bv\.[A-Za-z0-9_]+",
            animation_data,
        )
        if unsupported_molang:
            token = unsupported_molang.group(0).decode("ascii", errors="replace")
            raise ValueError(
                f'Model "{model_file}" contains unsupported Cristalix Molang '
                f'token "{token}". Run tools/fix_cristalix_model_molang.py '
                "for this model before building."
            )

        sound_names: List[str] = []
        animations = animation.get("animations", {})
        if not isinstance(animations, dict):
            return sound_names

        for animation_value in animations.values():
            if not isinstance(animation_value, dict):
                continue
            cls.collect_sound_effect_names(
                animation_value.get("sound_effects"),
                sound_names,
            )
        return sound_names

    @classmethod
    def collect_sound_effect_names(cls, value: Any, sound_names: List[str]) -> None:
        if isinstance(value, list):
            for item in value:
                cls.collect_sound_effect_names(item, sound_names)
            return
        if not isinstance(value, dict):
            return

        effect = value.get("effect")
        if isinstance(effect, str) and effect.strip():
            sound_name = effect.strip()
            if not sound_name.lower().endswith(".ogg"):
                sound_name = f"{sound_name}.ogg"
            if Path(sound_name).name != sound_name:
                raise ValueError(f"Model sound must be a filename: {sound_name}")
            if sound_name not in sound_names:
                sound_names.append(sound_name)

        for child in value.values():
            cls.collect_sound_effect_names(child, sound_names)

    @staticmethod
    def write_model_with_sounds(
        model_file: Path,
        out_model: Path,
        sounds_root: Path,
        sound_names: List[str],
    ) -> None:
        with zipfile.ZipFile(model_file, "r") as source_archive:
            source_entries = {
                entry.filename: entry
                for entry in source_archive.infolist()
                if not entry.is_dir()
            }
            sound_data: Dict[str, bytes] = {}
            for sound_name in sound_names:
                embedded_entry = source_entries.get(sound_name)
                if embedded_entry is not None:
                    sound_data[sound_name] = source_archive.read(embedded_entry)
                    continue

                sound_file = sounds_root / sound_name
                if not sound_file.is_file():
                    raise FileNotFoundError(
                        f'Model "{model_file}" references missing sound "{sound_name}"'
                    )
                sound_data[sound_name] = sound_file.read_bytes()

            with zipfile.ZipFile(
                out_model,
                "w",
                compression=zipfile.ZIP_DEFLATED,
                compresslevel=REPRODUCIBLE_ZIP_COMPRESSION_LEVEL,
            ) as output_archive:
                # The client finishes scanning auxiliary files at model.png, so all
                # referenced sounds must be written before the primary texture.
                for sound_name in sound_names:
                    write_reproducible_zip_entry(
                        output_archive,
                        sound_name,
                        sound_data[sound_name],
                    )

                for entry in source_archive.infolist():
                    if entry.is_dir() or entry.filename in sound_data:
                        continue
                    write_reproducible_zip_entry(
                        output_archive,
                        entry.filename,
                        source_archive.read(entry),
                    )

    def _copy_cit_non_png_files(self, src_cit_root: Path, dst_cit_root: Path) -> None:
        for src in sorted(src_cit_root.rglob("*")):
            if not src.is_file() or src.suffix.lower() == ".png":
                continue

            rel_path = src.relative_to(src_cit_root)
            dst = dst_cit_root / rel_path
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    def _copy_mcpatcher_non_cit_assets(
        self,
        in_minecraft_dir: Path,
        out_minecraft_dir: Path,
    ) -> None:
        src_root = in_minecraft_dir / "mcpatcher"
        if not src_root.exists():
            return

        dst_root = out_minecraft_dir / "mcpatcher"
        for src in src_root.iterdir():
            if src.name == "cit":
                continue

            dst = dst_root / src.name
            if src.is_dir():
                shutil.copytree(src, dst, dirs_exist_ok=True)
            elif src.is_file():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)

    @staticmethod
    def _write_cit_properties_index(out_minecraft_dir: Path) -> None:
        """Generate Cristalix's mandatory index for every packed CIT rule."""
        mcpatcher_root = out_minecraft_dir / "mcpatcher"
        cit_root = mcpatcher_root / "cit"
        properties = sorted(
            path.relative_to(out_minecraft_dir).as_posix()
            for path in cit_root.rglob("*.properties")
            if path.is_file()
        ) if cit_root.exists() else []

        index_path = mcpatcher_root / "cit_properties"
        if not properties:
            index_path.unlink(missing_ok=True)
            return

        index_path.parent.mkdir(parents=True, exist_ok=True)
        index_path.write_text("\n".join(properties) + "\n", encoding="utf-8")
        print(f"Indexed {len(properties)} CIT properties")

    def _copy_standard_minecraft_assets(
        self,
        in_minecraft_dir: Path,
        out_minecraft_dir: Path,
    ) -> None:
        excluded_dirs = {"mcpatcher", "bedrock"}

        for src in in_minecraft_dir.iterdir():
            dst = out_minecraft_dir / src.name

            if src.is_dir() and src.name in excluded_dirs:
                continue

            if src.is_dir():
                shutil.copytree(src, dst, dirs_exist_ok=True)
            elif src.is_file():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)

    def _copy_extra_asset_namespaces(self, temp_dir: Path) -> None:
        assets_dir = self.input_dir / "assets"
        if not assets_dir.exists():
            return

        out_assets_dir = temp_dir / "assets"
        for src in assets_dir.iterdir():
            if src.name == "minecraft":
                continue

            dst = out_assets_dir / src.name
            if src.is_dir():
                shutil.copytree(src, dst, dirs_exist_ok=True)
            elif src.is_file():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)

    def _copy_root_pack_files(self, temp_dir: Path) -> None:
        for src in self.input_dir.iterdir():
            if src.is_file():
                shutil.copy2(src, temp_dir / src.name)

    def _write_zip(self, temp_dir: Path) -> None:
        output_zip = self.config.output_zip
        fd, temporary_name = tempfile.mkstemp(
            prefix=f".{output_zip.name}.",
            suffix=".tmp",
            dir=output_zip.parent,
        )
        os.close(fd)
        temporary_zip = Path(temporary_name)

        try:
            with zipfile.ZipFile(
                temporary_zip,
                "w",
                compression=zipfile.ZIP_DEFLATED,
                compresslevel=REPRODUCIBLE_ZIP_COMPRESSION_LEVEL,
            ) as zf:
                self.add_folder_to_zip(
                    zf, temp_dir, arcname_base=temp_dir,
                    normalize_pet_alpha=self.config.normalize_pet_alpha,
                )

            self._validate_zip(temporary_zip, normalize_pet_alpha=self.config.normalize_pet_alpha)

            try:
                os.replace(temporary_zip, output_zip)
            except PermissionError as error:
                self._overwrite_locked_zip(
                    temporary_zip,
                    output_zip,
                    replace_error=error,
                )
        finally:
            temporary_zip.unlink(missing_ok=True)

    @classmethod
    def _overwrite_locked_zip(
        cls,
        source_zip: Path,
        output_zip: Path,
        *,
        replace_error: PermissionError,
    ) -> None:
        """Update a locked Windows ZIP without replacing its directory entry.

        Minecraft may keep the pack open without FILE_SHARE_DELETE, which blocks
        ``os.replace`` while still allowing writes to the existing file.  The
        fallback keeps a byte-for-byte backup and restores it if copying or ZIP
        validation fails.
        """
        if not output_zip.is_file():
            raise RuntimeError(
                f'Cannot replace resource pack: "{output_zip}". Verify that the '
                "output path is writable and run the builder again."
            ) from replace_error

        fd, backup_name = tempfile.mkstemp(
            prefix=f".{output_zip.name}.",
            suffix=".backup",
            dir=output_zip.parent,
        )
        os.close(fd)
        backup_zip = Path(backup_name)
        keep_backup = False

        try:
            original_sha1 = cls.sha1_file(output_zip)
            shutil.copyfile(output_zip, backup_zip)
            if cls.sha1_file(backup_zip) != original_sha1:
                raise RuntimeError(
                    f'Could not create a verified backup of "{output_zip}".'
                )

            try:
                cls._copy_file_contents(source_zip, output_zip)
                if cls.sha1_file(output_zip) != cls.sha1_file(source_zip):
                    raise RuntimeError("The in-place resource pack copy is incomplete")
                cls._validate_zip(output_zip)
            except Exception as update_error:
                try:
                    cls._copy_file_contents(backup_zip, output_zip)
                    if cls.sha1_file(output_zip) != original_sha1:
                        raise RuntimeError("The restored resource pack does not match")
                except Exception as restore_error:
                    keep_backup = True
                    raise RuntimeError(
                        f'Updating the open resource pack failed and automatic rollback '
                        f'also failed. The original backup is preserved at "{backup_zip}".'
                    ) from restore_error

                raise RuntimeError(
                    f'Could not update the open resource pack "{output_zip}". '
                    "The existing pack was restored."
                ) from update_error
        except RuntimeError:
            raise
        except OSError as fallback_error:
            raise RuntimeError(
                f'Cannot replace or update the open resource pack "{output_zip}". '
                "Close Minecraft (or deselect the pack) and run the builder again."
            ) from fallback_error
        finally:
            if not keep_backup:
                backup_zip.unlink(missing_ok=True)

        print(
            f'WARNING: Resource pack is open by another process and was updated '
            f'in place: "{output_zip}". Reload the pack in Minecraft to use the '
            "new contents."
        )

    @staticmethod
    def _copy_file_contents(source: Path, destination: Path) -> None:
        with source.open("rb") as source_file, destination.open("r+b") as output_file:
            output_file.seek(0)
            shutil.copyfileobj(source_file, output_file, length=1024 * 1024)
            output_file.truncate()
            output_file.flush()
            os.fsync(output_file.fileno())

    @classmethod
    def _validate_zip(cls, path: Path, *, normalize_pet_alpha: bool = False) -> None:
        with zipfile.ZipFile(path, "r") as zf:
            broken_entry = zf.testzip()
            if broken_entry is not None:
                raise RuntimeError(
                    f"Generated resource pack contains a broken ZIP entry: {broken_entry}"
                )
            if "pack.mcmeta" not in zf.namelist():
                raise RuntimeError("Generated resource pack does not contain pack.mcmeta")
            cit_properties = sorted(
                name.removeprefix("assets/minecraft/")
                for name in zf.namelist()
                if name.startswith("assets/minecraft/mcpatcher/cit/")
                and name.endswith(".properties")
            )
            if cit_properties:
                index_name = "assets/minecraft/mcpatcher/cit_properties"
                if index_name not in zf.namelist():
                    raise RuntimeError(
                        "Generated resource pack contains CIT rules but no cit_properties index"
                    )
                indexed = sorted(
                    line.strip()
                    for line in zf.read(index_name).decode("utf-8").splitlines()
                    if line.strip()
                )
                if indexed != cit_properties:
                    raise RuntimeError(
                        "Generated cit_properties index does not exactly match packed CIT rules"
                    )
            for name in zf.namelist():
                if normalize_pet_alpha and cls._is_pet_model_path(name):
                    _, fixed_pixels = cls._normalize_pet_model_alpha(
                        zf.read(name),
                        name,
                    )
                    if fixed_pixels:
                        raise RuntimeError(
                            f"Generated resource pack still contains {fixed_pixels} "
                            f"partial-alpha pet skin pixels in {name}"
                        )

    def _rename_output_to_sha1(self) -> None:
        current_zip = self.config.output_zip
        sha1_hex = self.sha1_file(current_zip)
        hashed_zip = self.config.resolved_output_dir / f"{sha1_hex}.zip"
        current_zip.replace(hashed_zip)
        self.config.output_name = hashed_zip.name

    @staticmethod
    def make_output_props(
        base_props: Dict[str, str],
        extra_props: Dict[str, str],
    ) -> Dict[str, str]:
        props = {
            "type": base_props["type"],
            "matchItems": base_props["matchItems"],
            **extra_props,
        }
        for key, value in base_props.items():
            if key not in props and not key.startswith("_"):
                props[key] = value
        return props

    @staticmethod
    def write_properties(props: Dict[str, str], path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)

        lines = ["# Auto-generated\n"]
        for key, value in props.items():
            lines.append(f"{key}={value}\n")
        path.write_text("".join(lines), encoding="utf-8")

    @staticmethod
    def find_files(directory: Path, extension: str) -> List[Path]:
        if not directory.exists():
            return []
        return sorted(f for f in directory.rglob(f"*{extension}") if f.is_file())

    @classmethod
    def add_folder_to_zip(
        cls,
        zf: zipfile.ZipFile,
        folder: Path,
        arcname_base: Optional[Path] = None,
        *,
        normalize_pet_alpha: bool = False,
    ) -> None:
        base = arcname_base or folder.parent
        for file in sorted(folder.rglob("*")):
            if file.is_file():
                archive_path = file.relative_to(base).as_posix()
                file_size = file.stat().st_size
                cls._warn_if_oversized(archive_path, file_size)
                if file.suffix.lower() == ".model":
                    cls._warn_about_model_contents(file, archive_path)
                if normalize_pet_alpha and cls._is_pet_model_path(archive_path):
                    payload, fixed_pixels = cls._normalize_pet_model_alpha(
                        file.read_bytes(),
                        archive_path,
                    )
                    write_reproducible_zip_entry(zf, archive_path, payload)
                    if fixed_pixels:
                        print(
                            f'Bundled pet model "{archive_path}" and normalized '
                            f"{fixed_pixels} partial-alpha skin pixels"
                        )
                else:
                    write_reproducible_zip_entry(
                        zf,
                        archive_path,
                        file.read_bytes(),
                    )

    @staticmethod
    def _is_pet_model_path(archive_path: str) -> bool:
        normalized = archive_path.replace("\\", "/").lower()
        return (
            normalized.startswith("assets/minecraft/bedrock/pets/")
            and normalized.endswith(".model")
        )

    @staticmethod
    def _normalize_pet_model_alpha(
        model_payload: bytes,
        display_path: str,
    ) -> Tuple[bytes, int]:
        """Make visible pet-skin texels opaque while preserving transparent backgrounds."""
        try:
            from PIL import Image
        except ImportError as error:
            raise RuntimeError(
                "Pillow is required to validate alpha in pet model skins. Install it "
                'with "py -m pip install Pillow".'
            ) from error

        source_buffer = io.BytesIO(model_payload)
        output_buffer = io.BytesIO()
        fixed_pixels = 0
        png_count = 0

        try:
            source_archive = zipfile.ZipFile(source_buffer, "r")
        except zipfile.BadZipFile as error:
            raise RuntimeError(f"Invalid pet model archive: {display_path}") from error

        with source_archive:
            broken_entry = source_archive.testzip()
            if broken_entry is not None:
                raise RuntimeError(
                    f"Broken pet model entry: {display_path}!/{broken_entry}"
                )
            with zipfile.ZipFile(
                output_buffer,
                "w",
                compression=zipfile.ZIP_DEFLATED,
                compresslevel=REPRODUCIBLE_ZIP_COMPRESSION_LEVEL,
            ) as output_archive:
                output_archive.comment = source_archive.comment
                for entry in source_archive.infolist():
                    payload = source_archive.read(entry)
                    if entry.filename.lower().endswith(".png"):
                        png_count += 1
                        nested_path = f"{display_path}!/{entry.filename}"
                        try:
                            with Image.open(io.BytesIO(payload)) as source_image:
                                source_image.load()
                                image = source_image.convert("RGBA")
                        except Exception as error:
                            raise RuntimeError(
                                f"Cannot decode pet skin PNG: {nested_path}"
                            ) from error

                        alpha = image.getchannel("A")
                        histogram = alpha.histogram()
                        if sum(histogram[1:]) == 0:
                            raise RuntimeError(
                                f"Pet skin is fully transparent: {nested_path}"
                            )
                        partial_pixels = sum(histogram[1:255])
                        if partial_pixels:
                            alpha = alpha.point(lambda value: 255 if value > 0 else 0)
                            image.putalpha(alpha)
                            normalized_png = io.BytesIO()
                            image.save(normalized_png, format="PNG", optimize=True)
                            payload = normalized_png.getvalue()
                            fixed_pixels += partial_pixels
                    write_reproducible_zip_entry(
                        output_archive,
                        entry.filename,
                        payload,
                    )

        if png_count == 0:
            raise RuntimeError(f"Pet model contains no PNG skins: {display_path}")
        return output_buffer.getvalue(), fixed_pixels

    @classmethod
    def _warn_about_model_contents(
        cls,
        model_path: Path,
        archive_path: str,
    ) -> None:
        with zipfile.ZipFile(model_path, "r") as model:
            for entry in sorted(model.infolist(), key=lambda item: item.filename):
                if entry.is_dir():
                    continue
                nested_path = f"{archive_path}!/{entry.filename}"
                cls._warn_if_oversized(nested_path, entry.file_size)

    @staticmethod
    def _warn_if_oversized(display_path: str, file_size: int) -> None:
        extension = Path(display_path).suffix.lower()
        if extension in IMAGE_FILE_EXTENSIONS:
            limit = IMAGE_FILE_WARNING_BYTES
            limit_text = f"{IMAGE_FILE_WARNING_KB} KB"
            kind = "image"
        else:
            limit = OTHER_FILE_WARNING_BYTES
            limit_text = f"{OTHER_FILE_WARNING_MB} MB"
            kind = "file"

        if file_size <= limit:
            return

        if file_size >= 1024 * 1024:
            size_text = f"{file_size / (1024 * 1024):.2f} MB"
        else:
            size_text = f"{file_size / 1024:.1f} KB"

        print(
            f'WARNING: {kind} "{display_path}" is {size_text} '
            f"(larger than {limit_text})"
        )

    @staticmethod
    def sha1_file(path: Path) -> str:
        digest = hashlib.sha1()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build simulator resource packs layered on top of the shared pack."
    )
    parser.add_argument(
        "packs",
        nargs="*",
        help="Simulator packs to build (directory names in packs_dir). Default: all.",
    )
    parser.add_argument("--config", default=str(CONFIG_PATH), help="Path to rp_config.json.")
    parser.add_argument("--packs-dir", help="Directory that contains shared/ and simulator packs.")
    parser.add_argument(
        "--output-dir",
        help=f'Directory where the zip should be written. "{PACK_NAME_PLACEHOLDER}" '
        "is replaced with the pack name.",
    )
    parser.add_argument(
        "--output-name",
        help="Custom ZIP filename or commit ID (optional .zip suffix). "
        f'"{PACK_NAME_PLACEHOLDER}" is replaced with the pack name. '
        'Use "sha1hex" for the file SHA-1.',
    )
    parser.add_argument("--name", help="Override project name (single pack only).")
    parser.add_argument("--version", help="Override project version.")
    parser.add_argument(
        "--list",
        action="store_true",
        help="List available simulator packs and exit.",
    )
    parser.add_argument(
        "--bundle-donate-icons",
        action="store_true",
        help="Resize storage/alien/donate icons and remove partial edge alpha.",
    )
    parser.add_argument(
        "--donate-icon-size",
        type=int,
        default=64,
        help="Square size for bundled donation icons (default: 64).",
    )
    parser.add_argument(
        "--donate-alpha-threshold",
        type=int,
        help="Optional binary alpha threshold; omitted to preserve smooth edges.",
    )
    parser.add_argument(
        "--icons-only",
        action="store_true",
        help="Process donation icons without building the resource-pack zip.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.icons_only and not args.bundle_donate_icons:
        raise ValueError("--icons-only requires --bundle-donate-icons")

    if args.bundle_donate_icons:
        bundle_donate_icons(
            size=args.donate_icon_size,
            alpha_threshold=args.donate_alpha_threshold,
        )
        if args.icons_only:
            return

    config_path = Path(args.config)
    config_dir = config_path.resolve().parent
    root = RootConfig.load(
        config_path,
        packs_dir=resolve_path(args.packs_dir, config_dir) if args.packs_dir else None,
    )
    available = root.available_packs()
    if args.list:
        print("\n".join(available))
        return

    pack_names = args.packs or available
    if not pack_names:
        raise RuntimeError(f"No simulator packs with {PACK_CONFIG_NAME} found in {root.packs_dir}")
    unknown = [name for name in pack_names if name not in available]
    if unknown:
        raise ValueError(
            f"Unknown pack(s): {', '.join(unknown)}. Available: {', '.join(available)}"
        )
    if args.name and len(pack_names) > 1:
        raise ValueError("--name can only be used when building a single pack")

    configs = [
        Config.load(
            name,
            root,
            output_dir=resolve_path(args.output_dir, config_dir) if args.output_dir else None,
            output_name=args.output_name,
            project_name=args.name,
            project_version=args.version,
        )
        for name in pack_names
    ]
    outputs: Dict[Path, str] = {}
    for config in configs:
        if config.should_hash_output_name:
            continue
        other = outputs.setdefault(config.output_zip, config.pack_name)
        if other != config.pack_name:
            raise ValueError(
                f'Packs "{other}" and "{config.pack_name}" would both be written to '
                f'"{config.output_zip}". Use "{PACK_NAME_PLACEHOLDER}" in --output-dir '
                "or --output-name."
            )

    for config in configs:
        PackBuilder(config).build()


if __name__ == "__main__":
    main()
