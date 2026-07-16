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

To rebuild all four MCPatcher event skyboxes from their equirectangular sources:

```powershell
powershell -ExecutionPolicy Bypass -File tools/build_event_skybox.ps1
```

The server selects an event sky by freezing the map time:

- Meteor Shower: `/time set 18000`
- Galactic Boss: `/time set 0`
- Egg Rescue: `/time set 6000`
- Star Expedition: `/time set 12000`

Keep `doDaylightCycle` disabled on event maps so the selected sky does not change.
