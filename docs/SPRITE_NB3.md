# Mannequin redraws (nb3 method)

Owner 2026-12-20, pt-BR: "Instale e use esse método pra gerar sprites. Escreva no .md". Then: "Faça um teste" and "compare com sprites nossas".
Source: nb3-pixel-character-craft, https://github.com/cayden970207/nb3-pixel-character-craft at commit 519beae (2026-12-18).
Its code is MIT. Its mannequins are CC0. Credits: docs/CREDITS.md, Tools.

## The idea

Code draws a greyscale mannequin that walks. The image model only dresses it.
So the walk, the feet and the frame count come from code. The look comes from the model.
Our other routes get the walk from the model or from a template. Those walks drift from frame to frame.

The upstream ships Style Starter pictures too. We never send them: they are third-party art (CLAUDE.md "Monster art", Sources).
We use two parts only: the rig code that draws a mannequin, and the extractor that cuts the answer.

## Install

The upstream is not kept in git. `fetch` clones it outside the repository and checks the files we run.

```
python3 -I client/tools/sprites/nb3_craft.py fetch          # ~/.cache/cinders/nb3, or NB3_DIR
python3 -I client/tools/sprites/nb3_craft.py fetch --check  # sha256 of build_mannequin_library.py and extract_nb3_strip.py
```

A changed upstream is refused. Read the new code, then move `PIN` and `TOOL_SUMS` in `nb3_craft.py`.
The fx venv (numpy, Pillow) runs it. The key is a credential of the environment, as for `gemini_redraw.py`.

## The steps

Work in a folder outside the repository, for example `WORK=/tmp/.../cultist`.

1. **Cards.** `nb3_craft.py cards $WORK/cards [--kind walk] [--lean 0.30]`.
   - Our rig: the upstream heroic rig scaled into a 64 px canvas with an adult head. About 6.5 heads and 48 px tall, feet on row 52.
   - The upstream studio_64 rig is a 2.7 head chibi, not our look.
   - Every frame is sheared to the game's angle before the card is made: k 0.30, about 10 px of lean. The model dresses a figure that already leans. Nothing is sheared after.
   - The output is four 2 x 4 cards (S, E, N, W) on a 180 x 135 grid of magenta, plus `ref1_pose_S.png` and `cards.json`.
   - The upstream draws W by mirroring E. We draw W: a mirror turns the lean the wrong way.
2. **Design (ref1).** Send `ref1_pose_S.png` with the design prompt, at 1:1, 1K. Check it before going on.
3. **Pilot.** Send ref1 and the S card at 4:3, 2K. Check the walk, the size and the lean.
4. **The other directions.** Send E, N and W. Give the model the pilot answer as Image 3, "as tall as Image 3" (see Lessons).
5. **Extract.** `nb3_craft.py extract RAW.png CARD.png $WORK/strips/NAME_D.png`.
   - The upstream extractor cuts the 8 frames: archetype studio_64, the same grid.
   - Then our art pass: alpha 0 / 255, 40 colours, specks, pinholes.
   - One whole shift per strip puts the median feet on the card's feet. A shift per frame would jitter.
6. **Sheet.** `nb3_craft.py sheet $WORK/strips NAME $WORK/out`.
   - The four directions go on one palette of 40 colours.
   - `walk/DIRECTION/frame_NNN.png` in engine order (N E S W).
   - `idle/DIRECTION/` holds 4 breathing phases from the first walk frame (fun_costume_motion.breath_cycle).
7. **Check.** `nb3_craft.py check $WORK/out --kind outfit_2`. It reports the craft bar, the O728 lean, the colours and the height.
8. **Compare.** Put it next to our looks on a pair floor (see Test) before showing.

The import into a pair still goes through a builder of its own, like `gen_banana_monsters.py`. That is the next step for a look we keep.

## The guard

`send` checks every image before the request:
- a card of a `cards.json` that the rig makes again now, pixel for pixel, at `PIN`; or
- an earlier answer of `send`, by its sha256 in `art_import/nb3_requests.csv`.

Anything else is refused, and nothing is sent or logged.
Each request is a row of that log: the date, the model, the sha256 of the inputs and the answer, and the prompt.

## Test of 2026-12-20: Ashen Cultist

The subject was a man-shaped hunt monster with no held weapon.
- A hooded robe in charcoal and ash grey.
- Ember orange on the edges only: the eyes, the hood rim, the seam runes and the knuckle cracks.

| Step | Calls | Result |
|---|---|---|
| ref1 | 1 | Good. It kept the pose, the lean and the dark body with the edge accent. |
| Walk S, E, N, W, first try | 4 | S was 61 px tall, N 47, W 50. E faced south: it was a front view. |
| E again, "strict side profile" | 1 | A true profile, but 57 px tall. |
| S and E with N as Image 3 | 2 | S fell to 56 px. E faced west. |
| N and W with S as Image 3 | 2 | Both 56 px. W was a true profile. |

Kept: S (56 px), E (57), N (56), W (56). Ten calls in all.

Check (`--kind outfit_2`):
- Colours: 40.
- Lean: south 6.6 px and east 2.6 px. The card had about 10. Below the band of 9 to 26: FAIL.
- Craft bar: 4 to 6 rows off a direction. The off rows are low brightness, noise and the right margin.

### Second round: a stronger lean (k 0.45)

Owner 2026-12-20: "Sim, pode inclinar. Use outros sprites de monstros humanóides pra comparar".
The cards leaned 12 to 15 px. Every direction got Image 3, the south answer, for size and lean.

| Step | Calls | Result |
|---|---|---|
| Walk S | 1 | Lean 11.9 px, 61 px tall. Inside the band. |
| Walk E, N, W with S as Image 3 | 3 | All 60 to 61 px. N leans 9.5. E and W lean 11 to 12 but face the viewer, not the side. |
| E and W again, with the earlier profiles as Image 4 | 2 | E copied the upright profile (lean 2.5). W lost the design and leaned the wrong way (-7.5). |

The lesson: the model keeps the lean in front and back views, but drops it in a side profile.
A strong lean and a true profile did not come together in any east or west answer.
The kept set is S and N at k 0.45 with the profiles of round one for E and W.

## Against our sprites

The comparison stands on the same floor of the pair, with walks of 8 frames.
The south stance is the first idle frame of each look.

| Look | Route | Canvas | Height | Lean S / E | Colours | Craft rows off (N E S W) |
|---|---|---|---|---|---|---|
| Ashen Cultist (test) | nb3 mannequin | 2x2 | 56 | 6.6 / 2.6 | 28 | 6 5 5 4 |
| Crimson Lich (O948) | Gemini redraw of our art | 3x3 | 73 | 29.0 / 9.7 | 34 | 1 1 1 1 |
| Ghoul Shaman (O841) | the owner's art | 3x3 | 60 | 15.4 / 10.7 | 2138 | 6 4 4 5 |
| Ice Lich (O847) | PixelLab oblique | 3x3 | 49 | 13.6 / 3.9 | 55 | 2 1 1 1 |
| Mystic (O618) | PixelLab class redraw | 2x2 | 33 | 21.4 / 16.5 | 22 | 2 1 1 1 |

Second comparison, with six man-shaped monsters of ours (`hum_south.png`, `compare_humanoid.mp4`, not committed):

| Look | Height | Lean S / E | Colours | Craft rows off (N E S W) |
|---|---|---|---|---|
| Cultist, k 0.30 | 56 | 6.6 / 2.6 | 28 | 6 5 5 4 |
| Cultist, k 0.45 | 61 | 11.9 / 2.6 | 27 | 7 5 3 4 |
| Void Mage (O729) | 36 | 22.5 / 16.3 | 28 | 3 0 1 2 |
| Plague Medic (O729) | 33 | 20.6 / 15.6 | 21 | 2 1 1 2 |
| Templar (O729) | 33 | 18.6 / 12.6 | 22 | 0 0 0 1 |
| Storm Mage (O729) | 35 | 21.9 / 19.2 | 35 | 2 2 2 1 |
| Stormguard (O948) | 67 | 33.8 / 22.1 | 34 | 1 2 1 1 |
| Crimson Lich (O948) | 73 | 29.0 / 9.7 | 34 | 1 1 1 1 |

Ours lean 13 to 34 px in south and east. The cultist passes the band in south only.

What it shows:
- **Walk.** The cultist walks best of the five. Its feet and stride come from the rig, so no frame jumps.
- **Angle.** It stands almost upright next to ours. Every one of ours leans clearly up and to the left. The model straightens the card's lean.
- **Presence.** It reads darker and flatter on the floor. Ours carry a brighter accent and a stronger silhouette, like the lich's staff fire.
- **Cost.** It took ten calls for one look. The Crimson Lich took about four.

## Lessons

- **Size.** The model does not hold a size across directions. South and east came out about 20% taller than north.
  An answer of the right size sent as Image 3 fixed it. Send one with every direction after the pilot.
- **Facing.** East and west can come back facing the wrong way or the viewer.
  Write "strict side profile: he faces the right edge of the picture, the hood opening points right, only one eye shows". Check before extracting.
- **Lean.** A card at 10 px came back at 3 to 7 px. At k 0.45 (12 to 15 px) the front and back views kept 9.5 to 12 px.
  The side views kept a lean only when they faced the viewer. Shearing after the model is not allowed for man-shaped figures (CLAUDE.md "Angle first").
- **Verdict.** Use it for front and back views and for walks. Side views still need PixelLab's oblique mode, or a fix to the method.
- **Grid.** The answer is 2400 x 1792 at 2K, so 13.33 px a block on the 180 x 135 grid. The upstream extractor reads it without help.
- **Budget.** Plan for 1 design, 1 pilot, 3 directions and 2 to 4 retries.

## Files

- `client/tools/sprites/nb3_craft.py`: fetch, cards, send, extract, sheet, check.
- `client/tools/sprites/nb3_craft_test.py`: no upstream, no service. It runs in CI with the fx venv.
- `client/tools/sprites/art_import/nb3_requests.csv`: the request log.

The test pictures are not committed: they are a test, not a look of the game. The comparison MP4 is not committed either.
