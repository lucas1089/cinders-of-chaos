# Sprite craft (O887)

Owner request, pt-BR, 2026-12-06: "leia toda a nossa biblioteca e aprenda como fazer os sprites corretamente".

We read every thing of every volume of the owner's sprite library: 134 volumes, 403,122 things.
Only 33 volumes carry pictures. A seeded sample of up to 300 things per kind per volume was measured, 59,476 in all.
The library has no effects or missiles, so those two kinds were measured on the stock effects 1-371 and missiles 1-115 of our pair.
Only statistics and rules live in git. No library picture, no thing id list and no volume name.

Tools:

- `client/tools/sprites/craft_measure.py` sweeps a library or a pair and writes the bar.
- `client/tools/sprites/craft_bar.json` is the bar: per kind, p10 / p50 / p90 of each metric, per style.
- `client/tools/sprites/craft_check.py` checks our art against it.
  - `craft_check.py check --kind KIND FILE.png...`: a PNG, or a strip of frames with `--cell W,H`.
  - `craft_check.py dat DAT SPR --ids 45274,45300-45310,o:3540,e:12,m:5`: things of a pair.
    It reads every frame, the look on the first frame with 5% of the fullest frame's pixels (8 at least), and a missile in its eight directions.
    A thing with no such frame is EMPTY and fails. A missile fails when one direction fails.
    The bar itself was made from frame 0, 16 phases and the north west of a missile. docs/FIGURAS_MAGIAS_F2.md has both readings side by side.
  - Each row prints the metric, the value, the band and a fix hint when it is off.
  - A piece passes with at most `--allow` rows off (default 3). About 85% of library things pass at 3.
- `client/tools/sprites/new_spell_craft.py` holds the art of the new spells to it, with a versioned list of exceptions.
- Tests: `craft_check_test.py`, `new_spell_craft_test.py` (CI, fx venv). `new_spell_craft.py live` runs on the pair in the job live-pair.

Numbers below are the library median with the 10-90% band, written p50 [p10..p90].

## Two crafts

The library holds two crafts. The bar keeps them apart.

- **Palette art**: under 64 colours. Short ramps, clusters of 2-3 px, hard alpha. Most items, outfits, walls and borders.
- **Painted art**: 64 colours or more. Smooth ramps, soft noise. Many grounds and large decor.

`craft_check` picks the style by the colour count. Force it with `--style`.
Pick one craft per piece and per set. A painted ground under palette walls reads as two games.

## Rules for every kind

- **Light comes from the top left.** Lit side left in 54-66% of things, right in under 25%. The highlight sits top left.
- **Alpha is hard.** Median semi share is 0 for every kind. Soft alpha is a rim of a few border, light or wear pieces.
- **Ramps turn hue.** Lights go warm, shadows go cool. Lights are warmer in 68% of grounds.
- **Shadows are more saturated than lights.** True in 75% of grounds and most walls.
- **Clusters, not noise.** Same-colour clusters average 1.5-2.1 px. Lone pixels are rare. A flat run of 6 px or more covers under 5%.
- **Timing is 100 ms a phase.** p10 and p90 are both 100 for nearly every kind.
- **Frames fill the canvas.** Margins are 0-1 px on items and wear, 3 px on 3x3 outfits.

## Per kind

### Ground

- Full 32x32, opaque. No outline: rim_dark 0.11 [0..0.51].
- Seam 1.76 [0.70..7.95]. A tile must wrap. No frame drawn round the edge.
- Palette grounds: 11 colours, ramp step 8.5, cluster 2.9, lone 0.2.
- Painted grounds: 134 colours, ramp step 1.4, noise 8.9 [3.1..20.4].
- Variants: one picture in 78%, a 4x4 pattern in 10%. Variant difference 0.38.
- Do: a low-contrast texture, 2-3 px clumps, a warm light and a cool shadow.
- Don't: a border, a bright speck, a large flat area, a straight line across the tile.

### Liquid

- A ground with phases: 9 [4..16] phases at 100 ms. Seam 1.42 [0.66..4.69]. No outline.
- The loop closes. Each phase moves a few pixels only.

### Border

- Sets of 12 pieces are the norm, the most common run after single pieces.
- Transparent 0.64 [0.04..0.94] of the tile. Black outline 0.
- Soft alpha in 24% of borders, almost all of it on the rim.
- The piece carries the ground texture of its family. The edge is ragged, not a ruler line.

### Wall and door

- A 2x2 oblique box: art 46x44, lean 10.6 [-1.4..26.6]. The long axis runs "\" in 60%.
- Lit from the left in 66%, highlight top left in 59%.
- Selective outline: black outline 0.09 [0..0.98], rim dark 0.43. The rim is a dark shade of the wall, not black.
- Palette walls: ramp step about 10.
- Do: a dark top lip, a lit left face, a darker right face.
- Don't: a black rim on every edge, a frontal wall, a flat colour face.

### Decor small (art under 24 px tall)

- Art 29x25. Outline black 0.33, rim dark 0.55. Lit from the left in 54%.
- 36 [6..321] colours, noise 16.7.

### Decor large and multi

- Large: art up to 32x32. Black outline 0.24, rim dark 0.44.
- Multi: art 48x45 [25..99 x 25..118], lean 5.9 [-4.5..25.9]. Black outline 0.31.
- Animated decor runs 6-7 phases at 100 ms.

### Hangable

- Art 40x40, lean 7.9 [0..26.5]. Lit from the left: lit_x -6.2.
- It hangs on a wall face: the lean follows the wall it sits on.

### Light source

- 6 [3..16] phases at 100 ms. Light level 4 is the most common.
- Rim dark 0.73. The flame has no black outline, the holder has.

### Item, weapon, armour, container

- Black outline in 73% of items and 88% of wear. Rim dark 0.99 / 1.0.
- Inner lines 0.19 / 0.24: a few dark lines split the parts.
- Art fills the tile: item 29x27, wear 30x30, margins 0-1.
- Weapons and wear lie on the "\" diagonal in 63% of the long ones.
- Palette items: 17-23 colours, ramp step 17-18, noise 30-38. Strong contrast, short ramps.
- Containers: 58 colours, black outline 0.92.

### Outfit (players and monsters)

- Black outline 0.98-0.99 on every size. Outline thickness about 1.4 px.
- Lit from the left in 55-59%, from the top in 55-61%.
- Old format: 3-4 phases at 100 ms, 4 directions.
- 1x1: art 22x26, 24 colours, ramp step 16.
- 2x2: art 37x39, 65 colours.
- 3x3: art 57x58 [29..77], margins 3. A hunt monster fills the 3x3 canvas.
- 4x4+: art 56x51 [18..122 x 19..119].
- Lean: p50 near 0, p90 18-19. Our O728 band is 9-26 px. Aim for 10-18 px: inside our band and inside the library.

### Effect (stock)

- 11 [7..16] phases at 100 ms, p10 81 ms.
- Plays once in 50%, loops in 47%.
- The last frame fades: fade_last 0.15. The peak sits near the middle: 0.46.
- 7.5 [2..79] colours. Strong steps: ramp step 19.8.
- No dither in the tail. No Bayer fade.
- The stock effects are hard alpha. Our house rule keeps alpha 0 / 144 / 255. The bar does not check semi alpha on effects.

### Missile (stock)

- 3x3 directions. One phase in 52%, 8 phases in 33%. 83 [63..100] ms a phase.
- Art 25x25, lean 11.9: the shot leans with its heading.
- Black outline 0.65, 16 colours.

## Where our art departs

Mean rows off per piece: p102 sample 1.63, cliff art 0.40, ruined heaven 1.37, awakened effects 2.3, realm bosses 4.33.

- **PixelLab and drive monsters** lean 20-23 px. That is inside O728 but past the library p90 of 18-19.
  - The figure is small in the 3x3 canvas: art height 34 against 58, right margin 37.
  - Idle runs 300 ms a phase against 100.
  - Fix: draw at size 88-96, crop to the canvas, aim the lean at 10-18, idle at 100-150 ms.
- **Ruined heaven walls and decor** carry a black outline. Library walls use a dark shade.
  - Fix: selective outline, dark of the inner hue on the shaded side, lighter on the lit side.
- **Ruined heaven grounds** are too flat.
  - Clusters 10-34 px, flat runs 0.47-0.8, ramps of 2-6 shades with step 17-20, no hue turn, flat saturation.
  - Fix: hue ramps (shadows cool and saturated, lights warm), break long runs into 2-3 px clumps.
- **Glow halos** are noisy: noise 100 against about 20.
- **Realm bosses** have a colour density of 0.001-0.002 and a weak rim. Fix: a palette cut and a darker outline.
- **Awakened effects** run 80 ms and have 0.74 semi alpha. Fix: 100 ms, more 255 pixels in the core.
- **Code-drawn wings** are noisy against the wear band.

A code fix guided by the bar took six of our pieces from 21 rows off to 4 (two grounds, two walls, a light, a decor piece).

Pair 107 (O906) applied the rules by code (client/tools/sprites/craft_fix.py) to the sets a script draws byte for byte:
- **Ruined heaven**: the colour map (darks cool, lights warm, saturated materials kept), a selective outline on walls and decor,
  despeck and clumps. Rows off 157 to 51 over 115 pieces, fails 11 to 0, no piece worse (`gen_ruined_heaven.py recraft`).
- **Awakened effects**: 100 ms a phase and the kit missiles 83 ms (`gen_awakened_fx.py retime`). Rows off 131 to 43 over 96
  things. The 144 glow level stays: the house rule keeps alpha 0 / 144 / 255.
- **Cliff art** stays as drawn: 0.40 rows off a piece is already inside the bar.
- **Void lips** (`gen_void_lip.py`, 72 new pieces) are drawn inside the bar: every piece passes.
- **PixelLab monsters**: audit only, nothing redrawn. Table and choices: docs/CRAFT_AUDIT_MONSTERS.md.

## Recipe: code-drawn art

1. Pick the kind and the craft. Read its band: `craft_check.py kinds`, then the bar.
2. Fill the canvas to the kind's art size and margins.
3. Build ramps of 4-6 shades per material. Step about 10 for walls, 17 for items and outfits.
   - Each step down turns 8-12 degrees toward blue and gains saturation.
   - Each step up turns toward orange and loses a little saturation.
4. Light from the top left. Highlight top left, darkest shade bottom right.
5. Outline by kind:
   - outfits, items, wear: black or near black, 1 px;
   - walls and decor: a dark shade of the inner hue, lighter on the lit side;
   - grounds and liquids: none.
6. Texture in 2-3 px clumps of the next shade. No lone pixels, no runs of 6 px.
7. Grounds wrap: draw on a torus, test the seam on a 3x3 tiling.
8. Alpha 0 or 255. Alpha 144 only for a glow layer on effects.
9. Animation at 100 ms a phase. Loops close. One-shot effects end faded.
10. Run `craft_check.py check --kind KIND` on the PNG. Fix every row off.

## Recipe: PixelLab and its fix-up passes

Prompts, in our words only (the monster art rules of CLAUDE.md hold):

- Man-shaped: `create_character`, mode `standard`, view `oblique`, 4 directions, size 88-96 for 3x3, 112 for 4x4.
- Name the light: "lit from the upper left, dark low-key body, one accent hue on the edges".
- Name the outline: "thin black outline, hue-shifted shading, short palette".
- Never send a library picture or any third-party picture to PixelLab.

Fix-up passes, in order, by code:

1. Crop and scale to the canvas: art about 57x58 in 3x3, margins 3.
2. Lean: measure with `oblique_lean.lean`, aim 10-18 px.
3. Palette cut to 24-96 colours with ramps kept.
4. Hard alpha: under 128 to 0, over to 255. Drop specks.
5. Outline: close gaps to a 1 px dark rim.
6. Timing: 100 ms walk, 100-150 ms idle.
7. `craft_check.py check --kind outfit_3` on every direction.

## Re-measure

```
craft_measure.py run --src LIB_RAW --src LIB_BIG --out lib.jsonl --cap 300 --jobs 8
craft_measure.py stock DAT SPR --out stock.jsonl
craft_measure.py bar --stats lib.jsonl --stats stock.jsonl --write
```

The library is read as data only. It stays outside the repository.
