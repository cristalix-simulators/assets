# New Year quest icons and snowflake nodes

Artwork created with the built-in `image_gen` tool. Art direction references:
the colored menu-item family in `cristalix-icon-builder/references/figma-menu-32.png`
and the hollow frame family in `figma-textures-64.png`.

Runtime assets: `storage/new-year/quest/v1/`.

- 9 transparent 64x64 icons: snowflakes, money, pet chest, aura chest,
  awakening, branch completion, triple opening, guardian slot and pet slot.
- 5 transparent 128x128 snowflake frames: locked, excluded, available,
  affordable and unlocked. Gold indicates a claimable reward; mint indicates
  a completed node.
- All 45 quest nodes use the new artwork. Three final reward perks use the
  same icons as their corresponding nodes.

`prompts.json` records the exact prompts and generated source files.
`sources/` preserves the original generated PNGs. `export.ps1` performs only
the final mechanical export: nearest-neighbor sizing and consistent icon
bounds. Icons fit a 52px silhouette inside a 64px canvas; frame canvases retain
the common alignment of the original state images.

`preview.png` shows the actual exported PNGs at native size and integer zoom.
`validation.json` records dimensions, transparency, silhouettes and SHA-256.
`location-1.png`, `location-2.png` and `location-3.png` are diagrams rendered
from the quest configuration, not screenshots of the Cristalix client.

Validation:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File designs/new-year-quest-icons-2026-11-03/export.ps1
py -3 designs/new-year-quest-icons-2026-11-03/review.py
```

This change only updates artwork and its config references. Quest requirements,
rewards, node positions and progression remain unchanged. Client testing is
still required to verify the actual in-game rendering.
