# AlienSimulator Assets

Resource pack asset builder for AlienSimulator.

## Structure

- `builder.py` - builds the resource pack zip from `resourcepack/`.
- `rp_config.json` - project name, version, NBT key, output paths, and CIT item mapping.
- `resourcepack/` - source resource pack files.
- `storage/` - extra source assets kept outside the final resource pack layout.
- `storage/pets/` - pet skin sources, metadata, and the reusable model template.

## Build

```bash
python builder.py
```

The default output is written to `build/resourcepack/AlienSimulator-rp-1.0.0.zip`.

For CI/cache-friendly output names:

```bash
python builder.py --output-dir build/resourcepack --output-name sha1hex
```

To rebuild the 108 pet models from their 64x64 skins:

```bash
python tools/build_pet_models.py
```
