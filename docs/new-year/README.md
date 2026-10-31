# New Year assets in the shared repository

The complete resource pack is now under `resourcepacks/new-year/`; storage remains
under `storage/new-year/`. Build with `python builder.py new-year`.
Deployment uses `<branch>/rp/new-year/<commit>.zip`. Source branch: `nye-dev` at
`ae1343b24b041cd54166a2e1db0c03ced4afc893`. The original reference notes follow.

# NYE Assets

Resource pack asset builder for NYE.

## Structure

- `builder.py` - builds the resource pack ZIP from `resourcepack/`.
- `rp_config.json` - project name, version, NBT key, output paths, and CIT item mapping.
- `resourcepack/` - source resource pack files.
- `resourcepack/assets/minecraft/` - Minecraft resource-pack namespace.

The empty resource pack includes the same base directories as AlienSimulator:
`bedrock`, `blockstates`, `mcpatcher`, `models`, `sounds`, and `textures`.

## Deployment

Branch push pipelines select deployments by changed files:

- `storage/` changes deploy storage.
- `resourcepack/`, `builder.py`, or `rp_config.json` changes build and deploy the
  resource pack named after the full commit SHA.
- Documentation-only changes skip deployment.

Changes to `.gitlab-ci.yml`, new branches, manually started pipelines, and
scheduled branch pipelines run both deployments. Storage uploads its whole
directory when selected. Telegram notifications are disabled.

## Build

```bash
python builder.py
```

The default output is written to `build/resourcepack/NYE-rp-1.0.0.zip`.

CI names the resource pack after the full assets commit SHA: `<CI_COMMIT_SHA>.zip`.
After the resource-pack deployment succeeds, copy that commit SHA into the
configuration field used to construct the pack URL (without `.zip`). Storage-only
commits do not build a new pack: keep the ID from the latest resource-pack build.

To choose your own filename locally:

```bash
python builder.py --output-dir build/resourcepack --output-name my-pack
```

The `.zip` suffix is optional. A commit ID is a filename identifier, not the
archive checksum. The builder still prints the actual ZIP SHA-1 separately;
`--output-name sha1hex` remains available for checksum-based filenames.

## UI sounds

`nye.ui_click` plays the Dota 2 main-menu tab click (Heroes, Armory, Watch,
Learn, Arcade). The source event is `ui_topmenu_activate` in the installed
game's `soundevents/soundevents_dota_ui.vsndevts_c`; the dashboard style binds
it to `.TopBarMenuItem:selected`.

The event starts two original files together at their configured volumes:
`sounds/ui/panorama/panorama_weighty_topmenu_01.vsnd_c` at `0.85` and
`sounds/ui/panorama/panorama_topmenu_select_03.vsnd_c` at `0.6`.
Both were extracted from `pak01_dir.vpk`, decoded with Source 2 Viewer CLI,
and mixed without normalization, trimming, or pitch changes. The result is
`storage/new-year/sounds/nye/ui_click.ogg` (stereo Vorbis,
44,100 Hz, approximately 0.764 seconds).

## Sound storage

Standalone sound effects and music live in `storage/new-year/sounds/`:
`nye/` contains effects, `music/` contains music, and `models/lazer/`
contains the laser model's three sound sources. The laser archive retains
embedded copies required by its animation playback.

Use `${simulator.storage}/new-year/sounds/<relative-path>.ogg` in sound URL
configuration. `urls.json` maps old `minecraft:nye.*` events to storage URLs;
`sounds.json` preserves the old event metadata for migration and is no longer
bundled in the resource pack. Neither JSON file is loaded automatically by the mod.

The lootbox and rebirth configs in `nye-configs` use storage URLs. Hardcoded
Minecraft sound events in the mod/plugin must also be migrated before deploying
this sound-free resource pack. Storage must be published before these URLs work.

## Animated cats

Twenty original generated cats are stored in `storage/new-year/sprites/cats/`.
Each RGBA PNG atlas has four 256x256 frames arranged horizontally (1024x256),
with a 160 ms frame duration and a 640 ms repeating paw wave.
The body and costume are opaque; the background is transparent.
Adjacent JSON files contain frame rectangles, timing, and URL templates;
`catalog.json` lists all twenty characters. The consuming UI must play the frames.
Generated source sheets and prompts are in `model_sources/generated-cats/`;
GIF previews and validation results are in `output/generated-cats/`.
Repack with `python tools/pack_generated_cats.py`. Storage files are deployed
by the existing branch push pipeline.

## Patron model scenes

Ten animated patron scenes live in `resourcepack/assets/minecraft/bedrock/patrons/`.
Each archive includes its character and geometric FX, with the feet at ground level.
Play `idle` for the complete scene or `idle.plain` to hide the added FX.
Imported creature animations are also retained under `source.*` names.
Use `minecraft:bedrock/patrons/<id>.model` with Enginex or legacy `bedrockModel`.

The long mint dragon matching the reference is named `cubee-air_dragon.bbmodel`
inside Cubees, and is exposed as `ice_dragon.model` for this collection.
Sources, credits, conversion notes, and catalog are in `model_sources/patrons/`;
editable Blockbench exports, animation previews, and validation are in
`output/patrons/`. New world placement requires the consuming NPC configuration.
