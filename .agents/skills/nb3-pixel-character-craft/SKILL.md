---
name: nb3-pixel-character-craft
description: Generate true-pixel 2D character and creature sprite sheets for Cinders of Chaos using CC0 2-bone IK pose cards, 2K virtual-pixel block stamping, lossless extraction, and honest gait QC adapted to our oblique dark-fantasy rules.
---

# NB3 Pixel Character Craft (Cinders of Chaos)

Use this workflow when generating new character, NPC, monster, or quadruped sprites with Nano Banana 3 (Gemini image model) or compatible image generators.

## Locations
- Repository Python toolchain (MIT/CC0): `client/tools/sprites/nb3/`
  - `extract_nb3_strip.py` (grid phase alignment, core block sampling, `#FF00FF` chroma-key + fringe cleanup)
  - `assemble_sheet.py` (sheet stitching + gait physics QC + `--emit-meta`)
  - `stabilize_strip.py` (foot-planting, bob span, neck shear, and head-boil metrics)
  - `build_cinders_oblique_mannequins.py` (Cinders-native top-left oblique `64×64` 2-bone-IK walk `2×4` and idle `1×4` cards across `S, E, N, W` with zero mirroring)
  - `build_mannequin_library.py`, `build_quad_mannequins.py`, `build_side2_mannequins.py` (regenerate CC0 pose cards on demand)
- Local prebuilt CC0 pose cards (if installed globally): `~/.gemini/config/skills/nb3-pixel-character-craft/mannequins/`
- Full style & craft standards: `docs/SPRITE_STYLE.md`, `docs/SPRITE_CRAFT.md`, and `CLAUDE.md` (`Monster art`).

## Archetype Mapping
| NB3 Archetype | Cell | Char Height | Card Layout | Cinders Use |
|---|---|---|---|---|
| `chibi_32` | 32×32 | 22–26 px | `4:3 2×4` (104×78) | Small icons / tiny critters |
| `cozy_48` | 48×48 | 33–39 px | `4:3 2×4` (140×105) | Compact NPCs / low summons |
| `studio_64` | 64×64 | 54–59 px | `4:3 2×4` (180×135) | Upright previews only (top-down camera) |
| `cinders_oblique_64` | 64×64 | 33–38 px | `4:3 2×4` (208×156) / `16:9 1×4` (208×117) | Cinders 2×2 outfits and NPCs (canonical oblique lean 18–23 px, `S/E/N/W` zero mirroring) |
| `heroic_128` | 128×128 | 85–91 px | `16:9 1×4` `h0+h1` (256×144) | 4×4 bosses and large hunts |
| `quad_pet_64` | 64×64 | 31–44 px | `4:3 2×4` (200×150) | Quadruped beasts and mounts (compile custom rig via `build_quad_mannequins.py` when proportions differ) |

## The 5 Core Rules (Adapted for Cinders)
1. **Virtual-Pixel Block Law (`>= 10x` real px per block at 2K):** Stamp onto flat `#FF00FF` `ref2` CC0 mannequin cards (`4:3 2×4` for 8 frames in one call, or `16:9 1×4` `h0+h1` for `heroic_128`). Never generate tiny 1× sprites directly.
2. **Dark-Fantasy Face & Palette Budget:** Keep Cinders' low-key dark-fantasy palette (charcoal, navy, plum, one saturated accent on edges). Do NOT use bright anime style starters, white sclera, or wide cartoon mouths. Use 1–2 px glowing/dark eyes at 32–48 px, 2×2/2×3 focused eyes at 64 px, and clean tinted 1 px dark outlines.
3. **Mandatory Held Props in Every Frame:** When a character carries a weapon, staff, lantern, or wings, name the gripping hand and explicitly command that the item stays visible and the same size in ALL 8 frames (e.g., F1–F4 and F5–F8).
4. **Living Spine, Grounded Feet & Back-View Zero-Eyes:** Keep `--lock-head` OFF on `studio_64`, `cinders_oblique_64`, and `heroic_128` so head, shoulders, and hem breathe naturally. Keep `--sym-bob` OFF and verify `floatingFootAlert == false`. For North (`N`) back views, strictly command: `BACK VIEW ONLY — ZERO eyes, ZERO face`.
5. **Lossless Extraction & Honest QC:** Always extract raw sheets with `client/tools/sprites/nb3/extract_nb3_strip.py` and run `assemble_sheet.py --emit-meta` to inspect `clips`, `empty`, `floatingFootRows`, `bobSpanPx`, `neckShearSpanPx`, and `headPixelBoilPct`.

## Mandatory Cinders Overrides
- **Sources:** Never feed purchased, donor, library, Drive, or third-party art to any generator. Inputs are strictly CC0 mannequin cards, text-only prompts in our own words, or our own tracked `OWN_ART` (`gemini_redraw.py`).
- **Oblique Lean & No Horizontal Mirroring:** The client renders creatures leaning up-left (south/east standing lean **9–26 px**, `oblique_lean.py`). Horizontal mirroring (`W <- flip(E)`) flips the lean direction and fails Cinders' oblique view (`walk_sheet.py` measured mirror match 0.20–0.41 vs transpose 0.82–0.93). For final Cinders sheets, use `cinders_oblique_64` and generate **all 4 directions (`S, E, N, W`)** explicitly with `--perspective oblique4` / `oblique4_idle`. Use `assemble_sheet.py` mirroring only for upright previews/drafts or symmetrical flat objects with zero lean.
- **Validation Gates:** After extraction and palette reduction, run `oblique_lean.py`, `walk_sheet.py`, `craft_check.py`, `style_check.py`, `sprite_quality.py`, and the official gate `python3 -I client/tools/sprites/sprite_gate.py --input SHEET` before importing into a pair. Golden references are `class_redraw`, `plaguemedic`, and `crimsonlich`; `ghoulshaman` is discarded as a quality reference.

## Commands
```bash
# Build Cinders oblique 64x64 mannequins (walk 2x4 + idle 1x4, S/E/N/W, zero mirroring)
python3 -I client/tools/sprites/nb3/build_cinders_oblique_mannequins.py --out-dir /tmp/nb3_oblique

# Regenerate upright/quadruped CC0 mannequins if needed
python3 -I client/tools/sprites/nb3/build_mannequin_library.py --out-dir /tmp/nb3_mannequins
python3 -I client/tools/sprites/nb3/build_quad_mannequins.py --preset dog_shiba --name custom_hound --out-dir /tmp/nb3_quad

# Extract a 4:3 2x4 walk generation and 16:9 1x4 idle generation
python3 -I client/tools/sprites/nb3/extract_nb3_strip.py \
  --input raw/char_S_2x4.jpg \
  --archetype cinders_oblique_64 \
  --output strips/char_S_2x4.png
python3 -I client/tools/sprites/nb3/extract_nb3_strip.py \
  --input raw/char_idle_S_1x4.jpg \
  --archetype cinders_oblique_64 \
  --layout 1x4 \
  --output idle_strips/char_S.png

# Assemble non-mirrored 4-direction sheets + QC metadata JSON
python3 -I client/tools/sprites/nb3/assemble_sheet.py \
  --perspective oblique4 \
  --archetype cinders_oblique_64 \
  --input-dir strips \
  --prefix char \
  --output out/char_walk_4dir.png \
  --emit-meta
python3 -I client/tools/sprites/nb3/assemble_sheet.py \
  --perspective oblique4_idle \
  --archetype cinders_oblique_64 \
  --input-dir idle_strips \
  --prefix char \
  --output out/char_idle_4dir.png \
  --emit-meta
```
