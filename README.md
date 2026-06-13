# AlienSimulator Assets

Resource pack asset builder for AlienSimulator.

## Structure

- `builder.py` - builds the resource pack zip from `resourcepack/`.
- `rp_config.json` - project name, version, NBT key, output paths, and CIT item mapping.
- `resourcepack/` - source resource pack files.
- `assets/` - extra source assets kept outside the final resource pack layout.

## Build

```bash
python builder.py
```

The default output is written to `build/resourcepack/AlienSimulator-rp-1.0.0.zip`.

For CI/cache-friendly output names:

```bash
python builder.py --output-dir build/resourcepack --output-name sha1hex
```
