# Ember cultist, full walk and idle (nb3 look test)

From `../ember_cultist.png`. Sheet A: walk frames 0, 2, 4, 6. Sheet B: walk 1, 3, 5, 7. Sheet C: idle 0-3.
Each row of a sheet is one direction (north, east, south, west).
`pass1_*`: Gemini over the PixelLab base, with the head fix (smaller, rounder hood).
`pass2_*`: Gemini over its own pass 1.
`dir1/<dir>`: one sheet a direction: the 12 base frames (walk 0-7, idle 0-3) and a row of `pass2_A` frames as style anchors (`gemini_redraw.py ref --dir`). The anchors are left out of the cut. Answers on another backdrop colour are keyed back to magenta from the border before the cut.
`dir2/<dir>`: the same sheet made of `dir1` and the anchors, redrawn once more by Gemini.
`final/{walk,idle}/<dir>`: the `dir2` answers cut, the anchors left out, all 48 frames on one palette of 48 colours (`gemini_redraw.reduce_sheet` over every frame, then `art_pass`).
