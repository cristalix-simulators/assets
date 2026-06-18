import argparse
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BEDROCK_ROOT = ROOT / "resourcepack" / "assets" / "minecraft" / "bedrock"


def add_texture_alias(model_path: Path) -> bool:
    with zipfile.ZipFile(model_path, "r") as source_zip:
        entries = {name: source_zip.read(name) for name in source_zip.namelist()}

    if "texture.png" in entries:
        return False
    if "model.png" not in entries:
        raise FileNotFoundError(f"{model_path} has no model.png or texture.png")

    entries["texture.png"] = entries["model.png"]

    temp_path = model_path.with_suffix(model_path.suffix + ".tmp")
    with zipfile.ZipFile(temp_path, "w", zipfile.ZIP_DEFLATED) as output_zip:
        for name, data in entries.items():
            output_zip.writestr(name, data)

    temp_path.replace(model_path)
    return True


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Add texture.png alias to Cristalix .model archives that only have model.png."
    )
    parser.add_argument(
        "--bedrock-root",
        default=str(DEFAULT_BEDROCK_ROOT),
        help="assets/minecraft/bedrock directory.",
    )
    args = parser.parse_args()

    bedrock_root = Path(args.bedrock_root)
    changed = 0
    for model_path in sorted(bedrock_root.rglob("*.model")):
        if add_texture_alias(model_path):
            changed += 1
            print(f"added texture.png -> {model_path.relative_to(bedrock_root).as_posix()}")

    print(f"Updated {changed} model archives.")


if __name__ == "__main__":
    main()
