# nb3 look tests

Test sheets for the nb3 look over a PixelLab oblique base (owner 2026-12-20, "Pode").
Not in the pair. No outfit id. `gen_pixellab_monsters.py` reads only the keys of its SPEC.

- `ember_cultist.png`: PixelLab `create_character`, mode standard, view oblique, size 88, our words only.
  Rows north, east, south, west. Columns 0-7 the walk (walking-8-frames), 8-11 the idle (breathing-idle).
  128 px cells as PixelLab drew them (not moved to the standing point).
- `ember_cultist_g1/`: Gemini pass 1 over `ember_cultist.png` (walk frames 0, 2, 4, 6 of each row, `gemini_redraw.py ref --tight`), cut by `gemini_redraw.py cut`. Prompt: `ember_cultist_g1_prompt.txt`.
- `ember_cultist_g2/`: Gemini pass 2 over `ember_cultist_g1/` (its own answer, the back view of north fixed). The answer came on white: near-white turned to magenta before the cut. Prompt: `ember_cultist_g2_prompt.txt`.
