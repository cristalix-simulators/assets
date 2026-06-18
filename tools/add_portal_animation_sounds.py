import argparse
import json
import zipfile
from pathlib import Path
from typing import Any, Dict


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PORTAL_ROOT = ROOT / "resourcepack" / "assets" / "minecraft" / "bedrock" / "portal"
DEFAULT_SOUNDS_ROOT = ROOT / "resourcepack" / "assets" / "minecraft" / "sounds"
IDLE_SOUND = "portals_idle.ogg"
EXIT_SOUND = "portals_exit.ogg"


def sound_keyframe(sound_name: str) -> Dict[str, str]:
    # BlockBench stores the selected OGG effect by base name, while the
    # archive keeps the actual file as <name>.ogg.
    return {"effect": Path(sound_name).stem}


def add_animation_sounds(animation: Dict[str, Any]) -> Dict[str, Any]:
    animations = animation.setdefault("animations", {})

    idle = animations.setdefault("idle", {})
    idle.setdefault("loop", True)
    idle.setdefault("animation_length", 3)
    idle["sound_effects"] = {
        "0.0": sound_keyframe(IDLE_SOUND),
    }

    trigger_sound_animation = {
        "loop": False,
        "animation_length": 2,
        "override_previous_animation": False,
        "sound_effects": {
            "0.0": sound_keyframe(EXIT_SOUND),
        },
    }
    animations["enter"] = trigger_sound_animation
    animations["exit"] = trigger_sound_animation
    return animation


def update_model(model_path: Path, sounds_root: Path) -> None:
    idle_sound = sounds_root / IDLE_SOUND
    exit_sound = sounds_root / EXIT_SOUND
    if not idle_sound.exists():
        raise FileNotFoundError(idle_sound)
    if not exit_sound.exists():
        raise FileNotFoundError(exit_sound)

    with zipfile.ZipFile(model_path, "r") as source_zip:
        entries = {name: source_zip.read(name) for name in source_zip.namelist()}

    if "texture.png" not in entries:
        if "model.png" not in entries:
            raise FileNotFoundError(f"{model_path} has no model.png or texture.png")
        entries["texture.png"] = entries["model.png"]

    animation = json.loads(entries.get("model.animation", b'{"format_version":"1.8.0","animations":{}}'))
    entries["model.animation"] = (
        json.dumps(add_animation_sounds(animation), ensure_ascii=False, indent=2).encode("utf-8")
        + b"\n"
    )
    entries[IDLE_SOUND] = idle_sound.read_bytes()
    entries[EXIT_SOUND] = exit_sound.read_bytes()

    temp_path = model_path.with_suffix(model_path.suffix + ".tmp")
    with zipfile.ZipFile(temp_path, "w", zipfile.ZIP_DEFLATED) as output_zip:
        for name, data in entries.items():
            output_zip.writestr(name, data)
    temp_path.replace(model_path)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Embed portal idle/enter/exit OGG sounds into portal .model animations."
    )
    parser.add_argument("--portal-root", default=str(DEFAULT_PORTAL_ROOT))
    parser.add_argument("--sounds-root", default=str(DEFAULT_SOUNDS_ROOT))
    args = parser.parse_args()

    portal_root = Path(args.portal_root)
    sounds_root = Path(args.sounds_root)
    count = 0
    for model_path in sorted(portal_root.glob("*.model")):
        update_model(model_path, sounds_root)
        count += 1
        print(f"updated {model_path.relative_to(portal_root).as_posix()}")

    print(f"Updated {count} portal model archives.")


if __name__ == "__main__":
    main()
