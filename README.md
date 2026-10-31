# AlienSimulator Assets

Resource pack asset builder for AlienSimulator.

## Documentation

- [Alien Simulator (Р”РѕРј Р®СЂРёРЅС‹): РўР—](docs/tz/alien-simulator-tz.md)

## Structure

- `builder.py` - builds one resource pack zip per simulator.
- `rp_config.json` - packs directory, shared pack name, and output paths.
- `resourcepacks/shared/` - assets included in every simulator pack
  (`pack.mcmeta`, `pack.png`, common UI textures, sounds, models).
- `resourcepacks/<simulator>/` - simulator-specific assets, e.g. `resourcepacks/alien/`.
- `resourcepacks/*/pack_config.json` - pack settings (project name, version, NBT key,
  CIT item mapping). The simulator's config is deep-merged over `shared/pack_config.json`.
- `storage/` - extra source assets kept outside the final resource pack layout.

### Shared assets

Every simulator pack is `shared/` with the simulator folder laid on top of it:

- A file at the same path in the simulator folder **overrides** the shared file
  (the builder logs every override).
- `assets/minecraft/sounds.json` is merged by key instead of replaced, so shared
  and simulator sounds coexist.
- Simple-block IDs (`simple_block_<id>`) live in simulator folders; keep ID ranges
  distinct if you ever move simple blocks into `shared/`.

### Adding a simulator

1. Create `resourcepacks/<name>/pack_config.json` with at least
   `{"general": {"project_name": "...", "nbt_key": "..."}}`.
2. Add simulator assets under `resourcepacks/<name>/assets/`.
3. Run `python builder.py <name>`. CI picks up the new folder automatically.
- `storage/pets/` - pet skin sources, metadata, and the reusable model template.

## Deployment

Branch push pipelines detect added, modified, renamed, and deleted files:

- Changes in `storage/` run storage deployment.
- Changes in `resourcepacks/`, `builder.py`, or `rp_config.json` build and deploy
  every simulator pack.
- Changes affecting both groups run both deployments.
- Other changes, such as documentation, run neither deployment.

Changes to `.gitlab-ci.yml` run both deployments to validate the updated pipeline.
New branches and manually started or scheduled branch pipelines run both groups.
Storage deployment uploads the whole storage directory whenever its job runs.
Telegram notifications are disabled.

## Build

```bash
python builder.py          # all simulator packs
python builder.py alien    # one pack
python builder.py --list   # available packs
```

Each pack is written to the configured `output_dir` as
`<project_name>-rp-<version>.zip`, e.g. `AlienSimulator-rp-1.0.0.zip`.
`{pack}` in `--output-dir` or `--output-name` is replaced with the simulator name.

If Minecraft has the configured output ZIP open, the builder keeps a verified
backup, updates the existing file in place, and validates the finished archive.
Reload the resource pack in Minecraft after such a build.

For CI/cache-friendly output names:

```bash
python builder.py --output-dir build/resourcepack --output-name sha1hex
```

To choose the ZIP name yourself, pass `--output-name` (the `.zip` suffix is optional):

```bash
python builder.py --output-dir build/resourcepack --output-name my-pack
```

CI runs `python builder.py --output-dir "build/resourcepack/{pack}" --output-name "$CI_COMMIT_SHA"`
and uploads each pack to `<branch>/rp/<simulator>/<commit>.zip`, using the same
commit identifier as the deployed filename. Copy that commit from GitLab into the
configuration field used to construct the resource-pack URL. This name is a
version identifier, not the ZIP's SHA-1 checksum; the builder still prints the
actual SHA-1 separately. Storage-only commits do not create a new resource pack,
so use the commit of the latest resource-pack build.

To rebuild the shared pet model with 108 dynamic 64x64 skin variants:

```bash
python tools/build_pet_models.py
```

The generated `bedrock/pets/pet.model` stores the common geometry once and
exposes pet skins as `texture`, `texture_2`, ..., `texture_108`.

To bake the chest hop-and-lean animation into OptiFine CIT models:

```powershell
py -3 tools/bake_chest_cit_walk_animation.py
```

The baker keeps the eight-frame glow sheets in `mcpatcher/cit/chest/` as its
source and writes eight synchronized visibility textures to
`textures/cit_chest_animation/`. This is the Java item-model workaround for
CIT's lack of animated element transforms. Each phase texture uses two physical
256x256 frames (hidden/visible); frame interpolation keeps the 0.8-second loop
smooth without creating additional texture files.

To put the same eight-pose `walk` animation into the original Bedrock archives:

```powershell
py -3 tools/add_chest_bedrock_animations.py
```

This updates `chest_aura.model`, `chest_dpet.model`, and `chest_pet.model` in
place. Their filenames, textures, and other archive payloads are preserved.

To rebuild all four MCPatcher event skyboxes as 512x512 faces
(1536x1024 RGB atlas, within Cristalix's custom-sky texture limit):

```powershell
py -3 tools/build_direct_event_skyboxes.py
```

Each event uses its own original remotely painted 2:1 spherical panorama from
`storage/sky/original_event_sources/`. The converter projects the complete
painting, including its lower hemisphere, onto one continuous sphere. No source
cubemap pixels are reused. The build conditions the longitude seam and poles,
adds native-resolution direction-space detail, makes all 12 MCPatcher edges and
eight corners bit-identical, and checks edge derivatives and texture coverage.

The server selects an event sky by freezing the map time:

- Meteor Shower: `/time set 18000`
- Galactic Boss: `/time set 0`
- Egg Rescue: `/time set 6000`
- Star Expedition: `/time set 12000`

Keep `doDaylightCycle` disabled on event maps so the selected sky does not change.

To rebuild the black sky and fog colormaps for dimensions 0 and 1, used by the
vanilla lower sky plane and below-horizon fog:

```powershell
powershell -ExecutionPolicy Bypass -File tools/build_event_void_colormaps.ps1
```
