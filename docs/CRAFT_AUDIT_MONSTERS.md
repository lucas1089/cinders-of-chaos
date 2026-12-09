# Craft audit of the PixelLab monsters (O906)

Owner 2026-12-06: "faça o recomendado". The O887 craft bar (docs/SPRITE_CRAFT.md, client/tools/sprites/craft_bar.json) applied
to our PixelLab monster outfits as an audit only. Nothing was regenerated and no PixelLab credit was spent. The owner picks which
monsters to redraw later.

## How it was measured

- Pair 107 (dat md5 f74a77062a88ed78abebb1f0c0c87dbd), every drawn outfit of the PixelLab monster sets:
  - O640 (3531-3554), O726 / O729 redraws (3561-3588, the wolf and the crab of the packs left out),
  - O763 (3734-3743), O768 (3744-3746), O847 (3748-3758), O864 (3760-3761, the library seraph 3759 left out).
- `craft_check.py dat` per outfit: kind from the dat, the band of its own style (palette or painted).
- "Rows off" counts the bar's rows outside the 10th to 90th percentile band of the library. Over 3 rows off fails the bar.
- One row off is a hint, not a fault: one library sprite in five sits outside a two-sided row.
- Re-run (the wolf 3564 and the crab 3571 are pack art, the seraph 3759 library art):
  `python3 -I client/tools/sprites/craft_check.py dat DAT SPR --ids o:3531-3554,o:3561-3588,o:3734-3746,o:3748-3758,o:3760-3761`.

## Summary

- 76 outfits. 11 have no row off, 35 one, 12 two, 12 three. 6 fail the bar (4 to 6 rows off).
- Mean 1.63 rows off per outfit. By set: O847 1.09, O640 1.33, O768 1.67, O726 / O729 1.81, O763 1.90, O864 4.50.
- 75 of 76 are palette art. 68 are 3x3, 4 are 4x4, 4 are 2x2.
- **Lean** is off on 38 outfits, all at 20-23 px against the library p90 of 20. Our house band (O728) is 9-26 px, so these are
  not faults by our rule. They are the strongest common hint: aim new art at 10-18 px.
- **Lone pixels** (31) and **small clusters** (16): PixelLab output carries one-pixel specks. A despeck and clump pass by code
  (craft_fix.py) would fix most, but that changes the committed pictures: owner choice.
- **Lord of the Pit** is the worst: big flat clusters, weak rim, no real highlight. A palette cut and a darker rim fix it.

## Rules broken, most first

| Rule | Outfits off | Fix (craft_check.py hint) |
|---|---:|---|
| lean | 38 (38 high) | leans too far: lower the shear |
| lone | 31 (31 high) | too many lone pixels: merge them into their neighbour shade |
| cluster | 16 (1 high, 15 low) | pixel soup: same-colour clusters too small, group shades into 2-6 px clusters |
| lit_x | 7 (7 high) | lit from the wrong side: the library lights from the left / top-left, move lights left |
| luma_p95 | 6 (6 low) | no real highlight: add a light shade on the lit side |
| sat_mean | 6 (6 high) | too saturated: desaturate the body, keep saturation for accents |
| noise | 5 (2 low, 3 high) | too noisy: merge one-pixel specks into clusters, blur then re-snap |
| colour_density | 4 (3 low, 1 high) | flat: too few colours for its size, shade the form with ramps |
| rim_dark | 4 (4 low) | outline too weak: darken the rim against the inside (a selective outline) |
| dither | 4 (4 high) | ordered dither: the library almost never dithers, use clusters or a mid shade |
| flat_runs | 2 (2 high) | long flat runs (banding / flat fill): break runs with a neighbour shade |
| hue_turn | 1 (1 low) | no hue shift: shift shadows toward cool (blue / purple) and lights toward warm (yellow / orange) |

## Every outfit, worst first

Band `lo..hi`, `*` an open side.

| # | Outfit | Monster | Set | Kind | Style | Rows off | Off (value, band) |
|---:|---:|---|---|---|---|---:|---|
| 1 | 3760 | Lord of the Pit | O864 | outfit_4 | palette | 6 | cluster 8.24 (1.7..5.7); colour_density 0.001 (0.006..0.071); flat_runs 0.264 (*..0.203); luma_p95 106 (111..*); noise 9.51 (13..56); rim_dark 0.563 (0.723..1) |
| 2 | 3552 | Pyre Prophet | O640 | outfit_3 | palette | 5 | cluster 1.51 (1.65..5.19); colour_density 0.078 (0.006..0.065); lean 22 (-3.27..20); lone 0.489 (*..0.4); noise 56 (14..50) |
| 3 | 3561 | Paladin's Apparition | O726/O729 | outfit_3 | palette | 5 | cluster 1.63 (1.65..5.19); lean 20 (-3.27..20); lit_x 48 (*..6.84); lone 0.437 (*..0.4); noise 56 (14..50) |
| 4 | 3579 | Capricious Phantom | O726/O729 | outfit_3 | palette | 5 | cluster 1.64 (1.65..5.19); lean 22 (-3.27..20); lone 0.45 (*..0.4); luma_p95 91 (114..*); sat_mean 0.8 (0.059..0.685) |
| 5 | 3541 | Bone Lancer | O640 | outfit_3 | palette | 4 | cluster 1.54 (1.65..5.19); lean 23 (-3.27..20); lone 0.488 (*..0.4); noise 56 (14..50) |
| 6 | 3736 | Rimewrath Lancer | O763 | outfit_3 | palette | 4 | cluster 1.61 (1.65..5.19); lean 21 (-3.27..20); lit_x 14 (*..6.84); lone 0.443 (*..0.4) |
| 7 | 3542 | Pyre Bloat | O640 | outfit_3 | palette | 3 | cluster 1.61 (1.65..5.19); dither 0.003 (*..0.001); lone 0.504 (*..0.4) |
| 8 | 3547 | Soot Fiend | O640 | outfit_3 | palette | 3 | lean 22 (-3.27..20); lone 0.417 (*..0.4); luma_p95 98 (114..*) |
| 9 | 3562 | Guardian of Tales | O726/O729 | outfit_3 | palette | 3 | cluster 1.58 (1.65..5.19); lean 23 (-3.27..20); lone 0.477 (*..0.4) |
| 10 | 3563 | Terrordream | O726/O729 | outfit_3 | palette | 3 | cluster 1.54 (1.65..5.19); lone 0.501 (*..0.4); luma_p95 88 (114..*) |
| 11 | 3570 | Death Priest | O726/O729 | outfit_3 | palette | 3 | cluster 1.61 (1.65..5.19); lone 0.473 (*..0.4); sat_mean 0.693 (0.059..0.685) |
| 12 | 3574 | Rootbound Pilgrim | O726/O729 | outfit_3 | palette | 3 | lean 22 (-3.27..20); lone 0.412 (*..0.4); sat_mean 0.715 (0.059..0.685) |
| 13 | 3575 | Sight of Surrender | O726/O729 | outfit_3 | palette | 3 | lean 22 (-3.27..20); lit_x 22 (*..6.84); lone 0.427 (*..0.4) |
| 14 | 3583 | War Golem | O726/O729 | outfit_3 | palette | 3 | cluster 1.6 (1.65..5.19); lean 21 (-3.27..20); lone 0.473 (*..0.4) |
| 15 | 3734 | Rimehide Mauler | O763 | outfit_3 | palette | 3 | cluster 1.63 (1.65..5.19); lit_x 7.86 (*..6.84); lone 0.449 (*..0.4) |
| 16 | 3737 | Bogwake Mourner | O763 | outfit_3 | palette | 3 | cluster 1.4 (1.65..5.19); lean 22 (-3.27..20); lone 0.564 (*..0.4) |
| 17 | 3742 | Ossuary Matriarch | O763 | outfit_3 | palette | 3 | dither 0.002 (*..0.001); hue_turn 0.529 (0.77..*); lean 22 (-3.27..20) |
| 18 | 3761 | Chaos Angel | O864 | outfit_4 | palette | 3 | colour_density 0.004 (0.006..0.071); lit_x 49 (*..5.46); rim_dark 0.578 (0.723..1) |
| 19 | 3548 | Ember Broodsac | O640 | outfit_2 | palette | 2 | noise 18 (19..51); sat_mean 0.765 (0.08..0.661) |
| 20 | 3550 | Ashen Warlord | O640 | outfit_3 | palette | 2 | cluster 1.57 (1.65..5.19); lone 0.476 (*..0.4) |
| 21 | 3553 | Ashen Brood Queen | O640 | outfit_3 | painted | 2 | colour_density 0.024 (0.041..0.542); dither 0.001 (*..0) |
| 22 | 3567 | Ironhook Corsair | O726/O729 | outfit_3 | palette | 2 | dither 0.002 (*..0.001); lean 22 (-3.27..20) |
| 23 | 3569 | Dark Apprentice | O726/O729 | outfit_3 | palette | 2 | lean 22 (-3.27..20); lone 0.424 (*..0.4) |
| 24 | 3572 | Dawn Strayer | O726/O729 | outfit_3 | palette | 2 | lean 21 (-3.27..20); sat_mean 0.724 (0.059..0.685) |
| 25 | 3577 | Gazer Spectre | O726/O729 | outfit_3 | palette | 2 | lean 22 (-3.27..20); lit_x 24 (*..6.84) |
| 26 | 3581 | Rustguard | O726/O729 | outfit_3 | palette | 2 | lone 0.443 (*..0.4); sat_mean 0.711 (0.059..0.685) |
| 27 | 3745 | Werelion | O768 | outfit_3 | palette | 2 | cluster 1.61 (1.65..5.19); lone 0.474 (*..0.4) |
| 28 | 3746 | Leaf Golem | O768 | outfit_3 | palette | 2 | cluster 1.58 (1.65..5.19); lone 0.493 (*..0.4) |
| 29 | 3754 | Ghoul Shaman | O847 | outfit_3 | palette | 2 | lean 28 (-3.27..20); lone 0.429 (*..0.4) |
| 30 | 3758 | Nyxareth the Void Archon | O847 | outfit_4 | palette | 2 | flat_runs 0.331 (*..0.203); rim_dark 0.27 (0.723..1) |
| 31 | 3532 | Scorched Acolyte | O640 | outfit_3 | palette | 1 | lean 21 (-3.27..20) |
| 32 | 3533 | Soot Arbalist | O640 | outfit_3 | palette | 1 | lean 22 (-3.27..20) |
| 33 | 3534 | Scorch Hound | O640 | outfit_3 | palette | 1 | lone 0.439 (*..0.4) |
| 34 | 3537 | Hollow Penitent | O640 | outfit_3 | palette | 1 | lean 23 (-3.27..20) |
| 35 | 3539 | Slag Brute | O640 | outfit_3 | palette | 1 | lean 23 (-3.27..20) |
| 36 | 3544 | Furnace Ogre | O640 | outfit_3 | palette | 1 | lit_x 13 (*..6.84) |
| 37 | 3545 | Brand Inquisitor | O640 | outfit_3 | palette | 1 | lone 0.433 (*..0.4) |
| 38 | 3546 | Obsidian Ravager | O640 | outfit_3 | palette | 1 | lone 0.408 (*..0.4) |
| 39 | 3549 | Obsidian Knight | O640 | outfit_3 | palette | 1 | lone 0.412 (*..0.4) |
| 40 | 3551 | Molten Colossus | O640 | outfit_3 | palette | 1 | lean 22 (-3.27..20) |
| 41 | 3554 | Veil Witch | O640 | outfit_3 | palette | 1 | lean 22 (-3.27..20) |
| 42 | 3565 | Dark Magician | O726/O729 | outfit_3 | palette | 1 | lean 23 (-3.27..20) |
| 43 | 3566 | Mad Scientist | O726/O729 | outfit_3 | palette | 1 | lean 21 (-3.27..20) |
| 44 | 3576 | Grave Lantern | O726/O729 | outfit_3 | palette | 1 | lean 23 (-3.27..20) |
| 45 | 3580 | Thornveil Wraith | O726/O729 | outfit_3 | palette | 1 | lean 21 (-3.27..20) |
| 46 | 3582 | Pit Delver | O726/O729 | outfit_3 | palette | 1 | lone 0.427 (*..0.4) |
| 47 | 3585 | Shock Head | O726/O729 | outfit_3 | palette | 1 | lean 21 (-3.27..20) |
| 48 | 3586 | Cursed Prospector | O726/O729 | outfit_3 | palette | 1 | lone 0.429 (*..0.4) |
| 49 | 3587 | Ashbound Thrall | O726/O729 | outfit_3 | palette | 1 | lean 21 (-3.27..20) |
| 50 | 3588 | Infernal Phantom | O726/O729 | outfit_3 | palette | 1 | lean 26 (-3.27..20) |
| 51 | 3735 | Sorrowmere Weeper | O763 | outfit_3 | palette | 1 | lean 22 (-3.27..20) |
| 52 | 3738 | Ashfall Penitent | O763 | outfit_3 | palette | 1 | lean 23 (-3.27..20) |
| 53 | 3739 | Soot Hangman | O763 | outfit_3 | palette | 1 | lean 22 (-3.27..20) |
| 54 | 3740 | Emberlode Behemoth | O763 | outfit_3 | palette | 1 | lone 0.428 (*..0.4) |
| 55 | 3741 | Gravelight Warden | O763 | outfit_3 | palette | 1 | lone 0.423 (*..0.4) |
| 56 | 3743 | Umbral Devourer | O763 | outfit_3 | palette | 1 | lean 21 (-3.27..20) |
| 57 | 3744 | Banshee | O768 | outfit_3 | palette | 1 | lone 0.471 (*..0.4) |
| 58 | 3748 | Fury | O847 | outfit_3 | palette | 1 | luma_p95 100 (114..*) |
| 59 | 3749 | Elite Ice Witch | O847 | outfit_3 | palette | 1 | lean 33 (-3.27..20) |
| 60 | 3750 | Greater Death Minion | O847 | outfit_3 | palette | 1 | lone 0.405 (*..0.4) |
| 61 | 3751 | Cobra Assassin | O847 | outfit_3 | palette | 1 | luma_p95 84 (114..*) |
| 62 | 3752 | Lizard Magistrate | O847 | outfit_3 | palette | 1 | lean 36 (-3.27..20) |
| 63 | 3755 | Ice Lich | O847 | outfit_3 | palette | 1 | lean 45 (-3.27..20) |
| 64 | 3756 | Plague Warbringer | O847 | outfit_3 | palette | 1 | lean 31 (-3.27..20) |
| 65 | 3757 | Kaelgor the Infernal Warlord | O847 | outfit_4 | palette | 1 | rim_dark 0.683 (0.723..1) |
| 66 | 3531 | Cinder Imp | O640 | outfit_3 | palette | 0 | none |
| 67 | 3535 | Ember Wisp | O640 | outfit_2 | palette | 0 | none |
| 68 | 3536 | Cinder Crawler | O640 | outfit_2 | palette | 0 | none |
| 69 | 3538 | Magma Maw | O640 | outfit_2 | palette | 0 | none |
| 70 | 3540 | Gloom Stalker | O640 | outfit_3 | palette | 0 | none |
| 71 | 3543 | Cinder Bat | O640 | outfit_3 | palette | 0 | none |
| 72 | 3568 | Knight's Apparition | O726/O729 | outfit_3 | palette | 0 | none |
| 73 | 3573 | Deepforge Fiend | O726/O729 | outfit_3 | palette | 0 | none |
| 74 | 3578 | Twisted Shaper | O726/O729 | outfit_3 | palette | 0 | none |
| 75 | 3584 | Usurper Knight | O726/O729 | outfit_3 | palette | 0 | none |
| 76 | 3753 | Ironbound Troll | O847 | outfit_3 | palette | 0 | none |

## What the owner can choose

- Leave as is: no outfit breaks the house rules of CLAUDE.md "Monster art".
- A code pass on the committed pictures (no PixelLab): despeck, clump and rim for the six that fail, in a new pair.
- A redraw by PixelLab of the worst ones, held to the bar before import (docs/SPRITE_CRAFT.md "Recipe: PixelLab").


# Audit of 2026-12-09 (O947)

Owner 2026-12-09 (pt-BR): "Pode arrumar. Veja todos os outros que fizemos também pra ver se precisam de correção". It followed
the review of the Rimehide Mauler (white fur drowns the ice accent, lean at the top of the band) and the Lord of the Pit (a loose
lava patch on the back in the north and west views).

## How it was looked at

- Every monster we drew ourselves: O640, O726 / O729 redraws, O763, O768, O841, O847, the Lord of the Pit and the Chaos Angel of
  O864. Not the Fallen Seraph (library art), not Malgrath (pack art), not the wolf and the crab (pack art).
- The committed pictures, read by script: the four standing pictures, idle and walk of each direction.
- Per monster: height, lean per direction (gen_class_redraw.lean), mean body luma, accent share, hue spread, size change
  between directions, walk variance, idle motion, lone pixels, alpha levels.
- Contact sheets and zoomed walk strips were viewed for every monster with a flag.
- Hard alpha (0 / 255) holds on every monster. Every idle moves.

## Fixed by code (pair 117)

`client/tools/sprites/fix_monster_craft.py` rewrites the committed pictures by fixed rules. No PixelLab credit was spent.

- **remap**: the body by luma onto a dark ramp (slate, plum, ash, charcoal), the accent hue lifted. Rimehide Mauler, Gazer
  Spectre, Paladin's Apparition, Chaos Angel.
- **shear**: stand the figure up by a negative k. Rimehide Mauler, Ice Lich, Lizard Magistrate.
- **cracks**: a lava blob over 40 pixels becomes body colours and keeps a thin crack line. Lord of the Pit north and west.
- **tips**: lava wholly in the top fifth is cleared. Lord of the Pit west walk.
- **specks**: lone pixels removed. Lord of the Pit, Chaos Angel.

The record `art_import/monster_craft.csv` holds the picture digest before and after. The sets' tables keep the pair 116 form
(`*.pair116.csv`, `*.pair116.sums`) for `live` while `PAIR_ASSETS` is under 117.

`craft_check.py check` on the south standing picture after the fix:

- Pass: Rimehide Mauler 1 row off, Gazer Spectre 1, Paladin's Apparition 2, Ice Lich 1, Lizard Magistrate 1 (lean: the library
  band ends at 20, our house band at 26).
- Fail, as before the fix: Lord of the Pit 6 rows off (6 before), Chaos Angel 5 (3 before). Both are 7x7 bosses held to the
  4x4 band. The dark body lowers the library's highlight and texture rows on the angel. Our house rule (a dark low-key body)
  wins here; a redraw with texture clusters and a darker rim would lift both.

## Left for the owner

- **Banshee** (3744): a PixelLab redraw. The south walk turns the dress into trousers. Code cannot fix that.
- Pale bodies kept as drawn: Shockhead, Pilgrim, Prophet, Relic Bearer, Shaman. A remap like the four above fixes each.
- Size jumps between directions: Leaf Golem, Werelion. A redraw of the side views fixes it.
- The small hunt humanoids lean 19-23 px. That is inside the band. New art aims at 10-18 px.

## Verdict per monster

| Outfit | Key | Set | Size | Verdict |
|---|---|---|---|---|
| 3531 | imp | O640 | 3x3 | ok |
| 3532 | acolyte | O640 | 3x3 | ok |
| 3533 | arbalist | O640 | 3x3 | ok |
| 3534 | hound | O640 | 3x3 | ok: sheared at build (beast) |
| 3535 | wisp | O640 | 2x2 | ok: a light by design (bright body) |
| 3536 | crawler | O640 | 2x2 | ok |
| 3537 | penitent | O640 | 3x3 | ok |
| 3538 | maw | O640 | 2x2 | ok |
| 3539 | brute | O640 | 3x3 | ok |
| 3540 | stalker | O640 | 3x3 | ok |
| 3541 | lancer | O640 | 3x3 | hint: walk varies (0.24) |
| 3542 | bloat | O640 | 3x3 | hint: walk varies a lot (0.37) |
| 3543 | bat | O640 | 3x3 | ok: sheared at build (beast) |
| 3544 | ogre | O640 | 3x3 | ok |
| 3545 | inquisitor | O640 | 3x3 | ok |
| 3546 | ravager | O640 | 3x3 | ok |
| 3547 | fiend | O640 | 3x3 | ok |
| 3548 | broodsac | O640 | 2x2 | ok: a glowing sac by design |
| 3549 | knight | O640 | 3x3 | ok |
| 3550 | warlord | O640 | 3x3 | ok: wings, AS_DRAWN |
| 3551 | colossus | O640 | 3x3 | ok |
| 3552 | prophet | O640 | 3x3 | hint: pale body (luma 78); owner choice |
| 3553 | broodqueen | O640 | 3x3 | ok |
| 3554 | veilwitch | O640 | 3x3 | ok |
| 3561 | seraph | O726 / O729 | 3x3 | fixed: pale gold body to charcoal, gold accent kept |
| 3562 | relicbearer | O726 / O729 | 3x3 | hint: pale body (luma 70); owner choice |
| 3563 | aberration | O726 / O729 | 3x3 | ok |
| 3565 | voidmage | O726 / O729 | 3x3 | ok |
| 3566 | plaguemedic | O726 / O729 | 3x3 | hint: walk varies (0.24) |
| 3567 | seacaptain | O726 / O729 | 3x3 | ok |
| 3568 | templar | O726 / O729 | 3x3 | ok |
| 3569 | stormmage | O726 / O729 | 3x3 | ok |
| 3570 | voidpriest | O726 / O729 | 3x3 | ok |
| 3572 | dawnstrayer | O726 / O729 | 3x3 | ok |
| 3573 | forgefiend | O726 / O729 | 3x3 | ok |
| 3574 | pilgrim | O726 / O729 | 3x3 | hint: pale body (luma 71); owner choice |
| 3575 | surrender | O726 / O729 | 3x3 | ok |
| 3576 | lantern | O726 / O729 | 3x3 | ok |
| 3577 | gazer | O726 / O729 | 3x3 | fixed: pale body to dark plum, violet accent kept; lean -> 16/12/17/15 |
| 3578 | shaper | O726 / O729 | 3x3 | hint: 10 lone pixels |
| 3579 | phantom | O726 / O729 | 3x3 | ok |
| 3580 | thornwraith | O726 / O729 | 3x3 | ok |
| 3581 | rustguard | O726 / O729 | 3x3 | ok |
| 3582 | delver | O726 / O729 | 3x3 | ok |
| 3583 | golem | O726 / O729 | 3x3 | ok |
| 3584 | usurper | O726 / O729 | 3x3 | ok |
| 3585 | shockhead | O726 / O729 | 3x3 | hint: white hair and 22 lone pixels; owner choice |
| 3586 | prospector | O726 / O729 | 3x3 | ok |
| 3587 | thrall | O726 / O729 | 3x3 | ok |
| 3588 | infernal | O726 / O729 | 3x3 | ok |
| 3734 | rimehide | O763 | 3x3 | fixed: white fur to dark slate, ice only on the edges; lean 21/16/19/21 -> 15/10/14/15 |
| 3735 | sorrowweeper | O763 | 3x3 | ok |
| 3736 | rimelancer | O763 | 3x3 | ok |
| 3737 | bogwake | O763 | 3x3 | ok |
| 3738 | penitent | O763 | 3x3 | ok |
| 3739 | hangman | O763 | 3x3 | ok |
| 3740 | behemoth | O763 | 3x3 | ok |
| 3741 | warden | O763 | 3x3 | ok |
| 3742 | matriarch | O763 | 3x3 | ok (very dark body, luma 6) |
| 3743 | devourer | O763 | 3x3 | ok |
| 3744 | banshee | O768 | 3x3 | redraw advised (PixelLab): the south walk turns the dress into trousers, loose specks over the head in the north walk; pale ghost body by design |
| 3745 | werelion | O768 | 3x3 | hint: size jumps 1.5x between directions |
| 3746 | leafgolem | O768 | 3x3 | hint: size jumps 2x between directions; walk varies (0.27) |
| 3747 | ghoulshaman | O841 | 3x3 | not changed: the owner's own art (O841) |
| 3748 | fury | O847 | 3x3 | ok |
| 3749 | icewitch | O847 | 3x3 | ok |
| 3750 | deathminion | O847 | 3x3 | ok |
| 3751 | cobra | O847 | 3x3 | ok |
| 3752 | lizard | O847 | 3x3 | fixed: stood up by shear -0.25; east lean 18 now inside the band (was an AS_DRAWN exception) |
| 3753 | troll | O847 | 3x3 | ok |
| 3754 | shaman | O847 | 3x3 | hint: light body (luma 81); owner choice |
| 3755 | icelich | O847 | 3x3 | fixed: stood up by shear -0.30; east lean 10 now inside the band (was an AS_DRAWN exception) |
| 3756 | plaguebringer | O847 | 3x3 | ok: north / south lean 31-34, east 22 inside the band |
| 3757 | warlord | O847 | 4x4 | ok: wings, AS_DRAWN |
| 3758 | voidwitch | O847 | 4x4 | hint: walk varies a lot (0.38); north / south lean 43-44, east 22 inside the band, AS_DRAWN |
| 3760 | pitlord | O864 | 7x7 | fixed: the loose lava patch on the back (north, west) turned into thin cracks like the front; flames over the horns cleared in the west walk; lone specks removed |
| 3761 | angel | O864 | 7x7 | fixed: bright violet body to ash, violet accent kept; lone specks removed |
