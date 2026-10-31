import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from PIL import Image

from builder import Config, PackBuilder, RootConfig


ROOT = Path(__file__).resolve().parents[1]


class PackIsolationTests(unittest.TestCase):
    def test_alien_item_rules_do_not_leak_into_other_games(self):
        root = RootConfig.load(ROOT / "rp_config.json")
        alien = Config.load("alien", root)
        new_year = Config.load("new-year", root)
        beeswarm = Config.load("beeswarm", root)
        self.assertEqual(PackBuilder(alien).resolve_item_type("carrot_seeds"), "SEEDS")
        self.assertEqual(PackBuilder(new_year).resolve_item_type("carrot_seeds"), "CLAY_BALL")
        self.assertEqual(PackBuilder(new_year).resolve_item_type("wood"), "LOG")
        self.assertEqual(PackBuilder(new_year).resolve_item_type("festive_shears"), "SHEARS")
        self.assertEqual(beeswarm.keyword_types, {})
        self.assertEqual(len(beeswarm.cit_entries), 30)
        self.assertFalse(new_year.normalize_pet_alpha)
        self.assertFalse(beeswarm.normalize_pet_alpha)
        self.assertTrue(alien.normalize_pet_alpha)

    def test_pet_alpha_is_preserved_unless_pack_enables_normalization(self):
        texture = io.BytesIO()
        Image.new("RGBA", (1, 1), (10, 20, 30, 96)).save(texture, format="PNG")
        original = io.BytesIO()
        with zipfile.ZipFile(original, "w") as archive:
            archive.writestr("model.json", "{}")
            archive.writestr("texture.png", texture.getvalue())
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            model = root / "assets/minecraft/bedrock/pets/example.model"
            model.parent.mkdir(parents=True)
            model.write_bytes(original.getvalue())
            for normalize in (False, True):
                output = io.BytesIO()
                with zipfile.ZipFile(output, "w") as archive:
                    PackBuilder.add_folder_to_zip(archive, root, arcname_base=root, normalize_pet_alpha=normalize)
                with zipfile.ZipFile(output) as archive:
                    payload = archive.read(model.relative_to(root).as_posix())
                if not normalize:
                    self.assertEqual(payload, original.getvalue())
                with zipfile.ZipFile(io.BytesIO(payload)) as archive:
                    with Image.open(io.BytesIO(archive.read("texture.png"))) as image:
                        self.assertEqual(image.getpixel((0, 0))[3], 255 if normalize else 96)

    def test_missing_nye_chest_texture_still_fails_the_build(self):
        with tempfile.TemporaryDirectory() as temporary:
            minecraft = Path(temporary) / "assets/minecraft"
            chest = minecraft / "mcpatcher/cit/chests/example.json"
            chest.parent.mkdir(parents=True)
            chest.write_text(json.dumps({"textures": {"0": "minecraft:chests/missing"}}), encoding="utf-8")
            with self.assertRaisesRegex(FileNotFoundError, "Missing CIT chest textures"):
                PackBuilder._validate_chest_cit_textures(minecraft)


if __name__ == "__main__":
    unittest.main()
