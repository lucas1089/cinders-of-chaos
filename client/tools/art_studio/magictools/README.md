# MagicTools for Cinders

Local art review, selected from [MagicTools](https://github.com/ellisonleao/magictools#readme).
Run from this directory with Node.js 24, npm and Python 3 with Pillow.
Only the install needs the registry. The client, server and release bundles do
not load these packages. Keep previews out of the game until reviewed.

```sh
npm ci --ignore-scripts --no-audit --no-fund
npm test
python3 -I walk.py ../../sprites/art_import/pixellab_monsters/hound.png
python3 -I walk.py ../../sprites/art_import/autosprite/slagback_hound.png
python3 -I walk.py /path/to/owned/strip.png --layout w8
node cues.cjs preview
```

## Review movement with [Ludo Toolbox](https://github.com/Ludo-AI/ludo-cli) (MIT)

The wrapper runs the local CLI with offline mode on, telemetry and updates
off. No key, paid generation, account or upload. It reads 64 px PNG cells:

| Layout | Grid | Direction order | Walk |
|---|---|---|---|
| PixelLab monster | 4 × 16 | columns N E S W | last eight rows |
| AutoSprite | 8 × 9 | columns N E S W NE SE SW NW | last eight rows |
| Sprgen W8 | 9 × 4 | rows S N E W | last eight columns |

Check the actual ordering before reviewing another export. The tool cannot
infer direction from pixels. It rejects unsupported sizes and empty frames.
Each direction gets a separate JSON entry. Look at the transition from frame
8 to 1 when seam is repeat, then inspect holds and jumps. Higher quality
means more similar endpoints, so duplicate endpoints can score well.
Ground rows are the lowest solid pixels, starting at zero. A moving tail can
change them. Confirm foot position at game scale before editing a sheet.

## Edit with [Pixelorama](https://pixelorama.org/user_manual/palettes/) (MIT)

Import cinders.gpl as a palette. Its 97 RGB entries follow the seven families
in [the sprite guide](../../../../docs/SPRITE_STYLE.md) in order. The labels
identify each family and hex code. Keep a separate working copy of the PNG.
Preserve its grid and transparency. Recheck the walk after exporting.

## Sketch interface sounds with [jfxr](https://github.com/ttencate/jfxr) (BSD-3-Clause)

The last command creates a new directory with editable .jfxr settings and
mono WAV previews for focus, accept and cancel. Use a fresh directory for
each run. The tests measure peak and clipping with Ludo Toolbox. Listen for
fatigue during repeated selections before adopting any cue.

The lockfile pins the two npm packages. Pixelorama is an optional desktop
editor. No third-party artwork, editors or rendered audio are bundled here.
