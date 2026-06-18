import argparse
import json
import zipfile
from pathlib import Path
from typing import Any, Dict


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PORTAL_ROOT = ROOT / "resourcepack" / "assets" / "minecraft" / "bedrock" / "portal"
SOUND_ENTRIES = {"portals_idle.ogg", "portals_exit.ogg"}
SOUND_ONLY_ANIMATIONS = {"enter", "exit"}


def remove_sounds(animation: Dict[str, Any]) -> Dict[str, Any]:
    animations = animation.get("animations")
    if not isinstance(animations, dict):
        return animation

    for animation_name in SOUND_ONLY_ANIMATIONS:
        animations.pop(animation_name, None)

    for body in animations.values():
        if isinstance(body, dict):
            body.pop("sound_effects", None)

    return animation


def update_model(model_path: Path) -> None:
    with zipfile.ZipFile(model_path, "r") as source_zip:
        entries = {
            name: source_zip.read(name)
            for name in source_zip.namelist()
            if name not in SOUND_ENTRIES
        }

    if "model.animation" in entries:
        animation = json.loads(entries["model.animation"])
        entries["model.animation"] = (
            json.dumps(remove_sounds(animation), ensure_ascii=False, indent=2).encode("utf-8")
            + b"\n"
        )

    temp_path = model_path.with_suffix(model_path.suffix + ".tmp")
    with zipfile.ZipFile(temp_path, "w", zipfile.ZIP_DEFLATED) as output_zip:
        for name, data in entries.items():
            output_zip.writestr(name, data)

    temp_path.replace(model_path)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Remove embedded portal OGG sounds and sound keyframes from portal .model archives."
    )
    parser.add_argument("--portal-root", default=str(DEFAULT_PORTAL_ROOT))
    args = parser.parse_args()

    portal_root = Path(args.portal_root)
    count = 0
    for model_path in sorted(portal_root.glob("*.model")):
        update_model(model_path)
        count += 1
        print(f"updated {model_path.relative_to(portal_root).as_posix()}")

    print(f"Updated {count} portal model archives.")


if __name__ == "__main__":
    main()
