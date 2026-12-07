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
