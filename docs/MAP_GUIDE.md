# Map building guide

Rules for building new areas so they match the best maps we have. Every number below was measured with
`tools/map/` on real maps. The per-map and per-area numbers are in `docs/map_guide/stats.json` and
`stats.csv`. The pictures are in `docs/map_guide/`. They are rendered at 32 px per tile with our 10.98
sprites and show one floor only: no roofs from the floor above, no creatures and no light.

Review a new area with `tools/map/score_area.py` (see "Reviewing a new area" at the end).

## What was studied

| map | size | notes |
|---|---|---|
| live base map (the map our server runs) | 18.2 M tiles, 5.5 M open, 16 floors, 20 towns, 1 057 houses, 50 338 spawns / 74 071 monsters | full world, items 3.57 |
| map B (a large custom world) | 13.7 M tiles, 3.1 M open, 16 floors, 2 towns, 122 houses, 48 960 spawns | items 3.20, has some custom ids our sprites lack |
| map C (an older full world, same lineage as the live map) | 5.2 M tiles, 1.0 M open, 16 floors, 12 towns, 150 houses, 13 563 spawns | items 3.62 |
| 162 community maps (a local map pack and the shared-drive map collection) | 134 surveyed (10.x ids, 3 000+ tiles), 125 with natural areas ranked, 41 of them full-size (20 000+ natural open tiles) | quests, islands, hunts, whole worlds |

Not analysed: 8 maps with old item ids (items major 1-2), 4 maps with item ids newer than ours (major 4)
and 16 fragments under 3 000 tiles. One converted map ("community 088", 3.6 M open tiles) uses an id table
that does not match ours: every ground shows up as flat and unknown, so its score of 15 says nothing about its
quality. Eight server archives on the shared drive were listed. Seven of them hold no .otbm. The eighth holds
a few small campaign and test maps, which were not used.

Terms used below (they are defined exactly in `tools/map/analyze.py`):

- **open tile**: terrain a player sees: a ground that is not mountain fill, deep water or a lava pool, and no wall on it.
- **deco**: every item that is not ground, border, wall, door or floor change. It covers nature (grass tufts, stones,
  flowers, bushes), furniture, lights and loose items.
- **transition**: two neighbouring tiles whose grounds belong to different families (grass, earth, sand, ice, swamp,
  lava, water, mountain, street).
- **border coverage**: the share of transitions with a border item on either tile. "border or wall" also counts a
  wall or mountain side as the edge.
- **flat block**: a 16x16 block where one ground id covers 95 % or more of the main ground.
- **ground variants**: the number of distinct ground ids of the main family in one 16x16 block.
- **heavy tile**: an open tile with 3 or more deco items (spam).
- **area type**: each 16x16 block of a floor is classed as town, building, dungeon, cave, forest, grassland, dirt,
  desert, ice, swamp, lava, water or exotic.

## Quality ranking

The score (0-100) is computed by `tools/map/collect.py` over natural areas. It weighs border coverage (35),
detail density (20), ground variation (15), no barren blocks (15) and no spam (15).

Best full-size maps: community 001 (100), 060 (98.5), 139 (98.2), 017 (97.9), 018 (94.5), 007 (93.6),
127 (93.2) and 025 (93.1). Next come 137 (91.1), 040 (90.7) and the **live base map at 90.6** (rank 11 of the 44 full-size maps),
**map C 88.9** and **map B 86.7**. The weakest real maps are community 036 (74.6), 117 (73.3), 138 (70.0)
and 107 (69.6). The four "shape" maps (generated terrain, no detail, no borders) score 44.6.

What separates the best maps from the weak ones (medians of the natural areas):

| sign | best maps | weak maps |
|---|---|---|
| ground transitions bordered (or walled) | 91-100 % (most 99-100 %) | 69-100 %; 138 leaves 31 % open |
| flat 16x16 blocks (one ground id) | 0-24 % | 28-43 % |
| barren share (flat **and** under 0.05 deco per tile) | 0-5 % | 21-35 % |
| nature deco per open tile | 0.15-0.31 | 0.07-0.14 |
| forest ground variants per block | 11 | 7 |
| tiles with 3+ deco items | 0.0-0.3 % | 0.0-0.1 % (spam is rare; it is not what makes maps weak) |

So weak maps are not spammy. They are **empty and flat**: big areas of one grass or sand id with nothing on
them, and edges left unbordered. The live map loses points for the same reason: 24 % of its natural blocks
are flat and 7 % are barren, against 0-5 % in the best maps.

## Numbers per area type

Values are the 10th percentile, median and 90th percentile over the best full-size maps (score 88 or more,
18 maps, the live map included). Build inside the p10-p90 range. Aim for the median.

| area | deco / open tile | empty tiles | ground variants / block | flat blocks | lights / 100 tiles | border coverage |
|---|---|---|---|---|---|---|
| town (streets, plazas) | 0.15 / **0.20** / 0.28 | 76-86 % | 1-2 | 43-71 % | 1.2 / 2.5 / 3.6 | 91-98 % |
| building interiors | 0.11 / **0.18** / 0.27 | 77-90 % | 1-2 | 46-88 % | 2.5 / 3.1 / 5.9 | 80-96 % |
| dungeon | 0.11 / **0.17** / 0.24 | 78-90 % | 1-2 | 43-90 % | 2.6 / 4.5 / 9.5 | walls do the edges (99 % with walls) |
| cave | 0.09 / **0.19** / 0.26 | 77-91 % | 3.5-5 | 3-20 % | 0.6 / 4.2 / 6.1 | 49-96 %, 99.6 % with walls |
| forest | 0.33 / **0.39** / 0.46 | 57-67 % | 7 / **11** / 15 | 0-24 % | ~0.3 | 97.5-99.6 % |
| grassland | 0.13 / **0.15** / 0.21 | 79-88 % | 4 / **9** / 12 | 1-45 % | 0.1-1.6 | 95-99 % |
| dirt / earth | 0.17 / **0.22** / 0.26 | 75-84 % | 5 / **11** / 16 | 9-31 % | 0.7-3.5 | 92-99 % |
| desert | 0.03 / **0.11** / 0.19 | 83-97 % | 1-7 | 38-97 % | 0.1-3.0 | 94-100 % |
| ice / snow | 0.02 / **0.07** / 0.13 | 88-98 % | 12 / **14** / 15 | 0-6 % | 0.1-7.8 | 94-99.6 % |
| swamp | 0.08 / **0.14** / 0.20 | 82-93 % | 1 | 79-99 % | 0.6-4.7 | 88-98 % |
| lava | 0.04 / **0.08** / 0.09 | 92-96 % | 1-3 | 38-78 % | 5 / **11** / 20 | 93-99 % |

How to read it:

- **Forest is the densest area**: about 2 tiles in 5 carry a deco item, and every 16x16 block mixes about 11 grass
  ids. The live map's forest reaches 0.39 deco per tile, 15 ground variants and 98 % borders, the same as the best maps.
- **Open land is quieter**. Grassland, desert and ice have 0.07-0.15 deco per tile. Variation comes from ground
  ids (ice and snow mix 14 ids per block), not from clutter.
- **Interiors** carry 0.02-0.06 furniture per tile and 0.18 deco per tile.
- **Caves and dungeons need lights**: 3-5 per 100 open tiles, and lava areas 5-20 (lava itself glows).
- **Spam** (3+ deco items on one tile) stays under 0.5 % of tiles in every good area. Above 1 % it looks cluttered.

## Rules

### Ground and borders
1. **Border every ground transition.** The best maps border 97.5-99.6 % of natural transitions. The rest are edges
   made by a wall or mountain side. Mountain sides and cave walls count as the edge, so no extra border is needed there.
2. Most transitions are bordered from the "higher" ground over the lower one: grass over dirt, dirt over sand,
   snow over ice and so on. The pairs that are always bordered in good maps are dirt-grass, dirt-sand, sand-earth,
   ice-snow, ice-rock, lava-rock, lava-dirt, mud-dirt and dirt-water (100 % each).
3. Pairs that weak areas forget: sand to shallow water (about 45 % bordered even in good maps; a beach needs the
   water border), flowers-ground to grass (60 %), and two cave floors of the same family (muddy floor next to dirt
   floor, 53-63 %). Use the matching border set every time.
4. **Never leave a block of one ground id.** In forest, grassland, dirt and cave, mix the family's variants:
   7-15 grass ids per 16x16 block in forests, 3-5 floor ids in caves, 12-15 ice/snow ids. Rooms in towns,
   buildings and dungeons may use one floor id; that is normal there.
5. Water: put kelp, bubbles, coral and stones on sea floors that players can see. Shore edges need the water
   border on every tile (93-100 % in good maps).

### Detail (decoration)
6. Nature deco does most of the work. In order of use: grass tufts (ids 6216-6219), small stones (3610-3614,
   3621-3623), dry grass (10738-10740, used in desert and dirt), flowers and mushrooms, and ice spikes and lumps
   (6715-6718, 6939-6942) on ice.
7. Scatter deco **evenly**. Over 16x16 blocks of good forest, the quietest quarter still has 0.28-0.35 deco per tile
   and the busiest quarter 0.38-0.55. Clumps followed by empty stretches look like a weak map.
8. One deco item per tile. Two only where it reads naturally (a stone under a bush). Three or more on under 0.5 % of tiles.
9. Trees and bushes are walls on the map. They frame paths and break up open land. Good forests keep 57-67 %
   of open tiles empty, so players can walk.

### Towns
Measured over the 14 towns of the live map with 10 or more houses, map C and the best community worlds:

| item | value |
|---|---|
| town footprint | about 100-200 x 80-160 tiles (live median 132 x 124) |
| street width | median 3-4 tiles. Main streets 4-6, alleys 2. Plazas 25-140 tiles (squares about 5x5 to 12x12) |
| built share of the footprint | 0.14-0.33 (the rest is streets, plazas, gardens and nature) |
| house size | median 40-60 tiles (p25 25, p75 80-90); footprint 6 x 7 (p25 5 x 6, p75 7 x 9) |
| house floors | 77 % of live-map houses have 1 floor and 10 % have 2. The few big houses and guildhalls have 3-5 |
| doors | 1 door per house (2 for big ones). The door sits in the wall line and faces a street |
| roofs | 97-100 % of house tiles have a roof on the floor above |
| house interior | 0.09 furniture per tile (p25-p75 0.05-0.13), 2 beds, 2 windows, deco 0.16 per tile; no empty houses |
| lockers / depot | 6-25 depot lockers per town, in one depot building near the temple |
| street detail | 0.05-0.30 deco per street tile; 75-97 % of street tiles stay empty |
| floor changes | live-map towns have 43 stairs, ladders or holes per 1 000 open tiles, 10x the wilderness |

Construction: walls are one tile thick, as a wall item on the outline tile. Corners use the corner piece. Frame
walls (framework, stone, white stone, sandstone, brick) follow the town's style. Every building has a roof on z-1
over all its tiles. In the pictures the temple sits on its own square with a main street leading to it. See shots
01, 02, 03 and 17.

### Wilderness
These rules come from the pictures and were not measured.
- Paths: dirt or earth roads 2-4 tiles wide, bordered on both sides, winding (no long straight lines).
- Forest edges: trees thin out over 3-6 tiles into grassland. The ground changes with a border and is never cut
  off straight. See shot 06.
- Farms and fields: fenced plots with crop or soil ground, a 1-2 tile path around them. See shot 07.

### Caves
- Floor: earth or dirt-floor family with 3-5 ids per block (live map: earth 9026, dirt floor 9021-9025).
- Walls: cave walls (5639-5642) or mountain walls (4468-4479) on the rock side of every edge. The rock fill is
  mountain ground (919). In the classic style the wall pieces sit on the north and west sides of the floor and the
  south and east edges use the matching border. See shot 10.
- Detail: 0.19 deco per tile, mostly small stones (3610-3623), plus roots, mushrooms and moss near walls.
- Lights: about 4 per 100 open tiles (torches, glowing mushrooms, crystals, coal basins); mines more (shot 11).
- Shape: irregular edges. A straight wall run longer than 4-5 tiles looks built, not grown (compare shot 23).

### Dungeons, tombs, halls
- Floors may be one id per room, but rooms vary: tiles, marble, slate and sandstone, with carpets and patterns.
  Debris (3653-3656) and stones break the floor up (shots 13, 14).
- Walls 1 tile thick with matching pillars, arches and door frames. Furniture 0.012-0.036 per tile: shelves,
  coffins, altars, statues.
- Lights 2.6-9.5 per 100 tiles (wall lamps, coal basins, torch bearers).
- Do not build a long hall of one floor id with nothing on it (shot 22).

### Hunting areas
Measured around every spawn (13 tiles around each monster) on the live map, with map B and map C in brackets:

| item | value |
|---|---|
| corridor width (narrowest walkable run through a tile) | median 7 (8, 6), p25 4, p75 11. About 4 % of hunt tiles are 1 wide and 7 % are 2 wide |
| rooms vs corridors | 68 % of hunt tiles are in rooms (5+ wide). Room size median 27 tiles, p75 64-71 |
| loops | 13-14 per 1 000 hunt tiles. Every hunt has at least one circuit, so players can run a loop |
| dead ends | 17-25 per 1 000 hunt tiles (short side pockets; good safe spots) |
| monsters per spawn | mean 1.1-1.5 (most spawns hold 1 monster with radius 1; groups of 3-8 for packs) |
| distance between spawn points | median 4-7 tiles (p25 3-4, p75 4-8) |
| density | 4.0-5.0 monsters per 100 walkable hunt tiles since pack combat (server/README.md "Pack combat (pace)": monsters die 2-30x faster, packs of 3-7; before 2.7-4.4). By area: forest/grass 1.2-1.7, desert/ice 1.7-2.0, dirt 2.2, swamp 2.5, cave 2.7-3.2, dungeon 3.3-3.6, lava 1.3-3.9 |
| depth | 64 % of live-map spawns are on floors 7-11 and 21 % on floors 12-15. Above ground (0-6) holds 14 % |
| floor changes | caves have 4 per 1 000 open tiles, dungeons 3.4. On the live map 98 % of ladders have a tile above, 79 % of stairs and 70 % of holes have a tile directly below |

Layout rule: build a loop of rooms (5-10 wide, 25-70 tiles) joined by 3-4 wide corridors. Add 1-2 dead-end pockets
per 50x50 area as safe spots. Put 1 monster per spawn point every 4-7 tiles. Give each room 1-3 lights.

### Asymmetric areas (standing rule)
Owner rule, 2026-10-30: **every new area is asymmetric.** Never one round area, never one square, never one
rectangle. The outline is irregular, lopsided and grown, not drawn. This holds for hunts, caves, forests and every
other new map. The planner does it by default and QA fails a new plan that breaks it.

Reference look, owner approved 2026-10-30 ("ficou excelente"): `server/tools/areaplan/asym/asym_forest_test.json`
(forest, 60x50, seed 4242). It was a small test; real hunts use the same rules at their band size. Match this look:
lobed outline with a hook and a notch, a rock island inside, rough rock rim, mixed ground patches, trees and bushes
spread, no straight side.

How the planner builds it (`server/data/scripts/chaos/areagen_core.lua`, `server/tools/area_plan_core.py`):
- A zone without a `shape` is `lobes` outside dungeon biomes: 3-6 overlapping lobes of different size and stretch,
  each beside the one before, off the centre, with a different reach per direction, a rough rim and a smoothing pass.
  Never a disc, never a box. Integer maths on the seeded generator, so the same seed gives the same bytes in LuaJIT and
  Lua 5.3. `room` stays the default only in dungeon biomes (built halls); `cave` (round blobs) and `arena` (round)
  are still there when a plan asks for them.
- Compass places (`north`, `southwest`, ...) are a direction only: each zone drifts up to 9 % of the area by the seed.
- `wild` and `tunnel` paths wander: a waypoint every 4-6 tiles pushed 2-3 tiles to one side or the other, and the
  walker keeps 8 tiles from the border so no clamp flattens it.
- Straight sides are broken: where a side of the walkable shape runs straight over 3 tiles, a 3-wide bump (2 deep)
  or a notch pushes it out every 6-7 tiles.
- Plans built before the rule keep their old outline: the ids in `legacy_plans` of
  `server/tools/areaplan/shape_rules.json`. They only warn. The list may only shrink; a new plan never goes in it.

QA scores the walkable tiles of every floor with 300 or more tiles (the footprint before the trees and bushes of the
decoration took tiles). Limits in `server/tools/areaplan/shape_rules.json`, code in `server/tools/area_plan_shape.py`:

| score | meaning | limit |
|---|---|---|
| mirror overlap left-right and top-bottom | intersection over union of the mask with its mirror image in the bounding box (circle, square, rectangle: 1.0) | at most 0.80 each |
| bounding box fill | walkable tiles / bounding box tiles (square, rectangle: 1.0; circle 0.79) | at most 0.62 |
| convex hull fill | walkable tiles / convex hull area (disc, box: about 1.0) | at most 0.86 |
| longest straight edge run | consecutive edge tiles on one side (the generator breaks runs over 3; the guide's 4-5 rule for walls) | at most 7 |

A new plan that breaks a limit gets an `ERROR` in QA (compile stops); a legacy plan gets a `WARN`. The test area
`server/tools/areaplan/asym/asym_forest_test.json` (a forest hunt of 60 x 50) scores mirror 0.37 / 0.35, box 0.42, hull
0.55, run 5. `server/tools/area_planner_test.py` checks a circle, a square, a rectangle, an ellipse and a plus fail and
a generated outline passes. Show the picture to the owner after the first compile, as always.

## Pack items in the map editor (palette)

The map editor reads the server's items.otb / items.xml, so the pack items (server/README.md "Pack items and monsters") are in
its item list by id and name. Each ground is followed by its 12 border pieces in this order: north, south, east and west
edge, north-west, north-east, south-west and south-east corner, then the four inner corners (named after where the higher
ground lies: the "north edge" goes on a tile with the ground to its north). A border piece goes on the
lower neighbour tile, like a stock border, and draws the rim of the higher ground; rules 1-4 above apply.

**Brushes (O514): the editor borders these grounds by itself.** In the map editor, open the palette `Cinders` (terrain tab).
It holds the 12 grounds, the water and the shores. Each ground is a brush named `cinders <ground name>` (the names of the
table below, for example `cinders thick lush grass`). Paint with the brush and, with auto-border on, the editor puts the right
border pieces on the lower tiles, next to stock grounds as well as next to our other grounds. Which ground draws over which is
its z order (higher draws its border over lower): our grasses and loam over stock grass, stock grass over our floors, clay and
fine sand, everything of ours over stock dirt and sand. Stock earth and mountain still draw over ours.
Still by hand: shores (place them from the palette, 19 pieces per set named after the land sides), water (no brush), lake
objects, dock props and trees (RAW palette `Cinders objects`), a border piece you want to fix (RAW palette
`Cinders border pieces`), and a border between two of our grounds that you want the other way round (paint the pieces by id).
Pieces of the 12: the editor's edges are our n, e, s, w, its outer corners our nw, ne, sw, se, its inner corners our in_nw,
in_ne, in_se, in_sw (server/README.md "Editor brushes (O514)"). The brushes are merged into the editor's own files by the build
and the package; they are not seen in the running editor yet.

**The sky (O857, O863, O906).** Palette `Cinders ruined heaven` (terrain): the five ruined heaven floors and the open sky void.
Paint the void first, then a floor on it: the floor's void lip hangs on the void tiles round it, and between two floors the
higher one lays its lip. Palette `Cinders heaven`: the nine heaven floors, with the heaven void lip over the void. The void
faces of O857, the lips and the void lips are in the RAW palettes for a fix by hand.

| ground | id | speed | border pieces |
|---|---|---|---|
| thick lush grass | 36300 | 150 | 36301-36312 |
| dense grass | 36313 | 150 | 36314-36325 |
| dry prairie grass | 36326 | 150 | 36327-36338 |
| meadow grass | 36339 | 150 | 36340-36351 |
| bright grass | 36352 | 150 | 36353-36364 |
| loam | 36365 | 110 | 36366-36377 |
| flagstone floor | 36378 | 100 | 36379-36390 |
| jade tile floor | 36391 | 100 | 36392-36403 |
| violet slate floor | 36404 | 100 | 36405-36416 |
| red clay | 36417 | 110 | 36418-36429 |
| fine sand | 36430 | 120 | 36431-36442 |
| fresh snow | 36443 | 150 | 36444-36455 |

Other pack items: water 36456-36463 (deep lake water, shallows over sand, pebbles and weeds, lagoon, murky, mountain lake,
mountain shallows; animated, the four shallows walkable), shores 36464-36577 (border pieces placed on the water tile next to
land: grass, sand, rock, snow, stone rim, mud; pieces named after the land sides, `in_` pieces for two or more sides,
straight pieces vary along the shore by themselves), lake objects 36578-36626 (reeds, lilies, rocks, logs, buoys: use them
like rule 5), dock props 36627-36650, trees 36100-36298 (even ids) with their stumps one id higher (36101-36299). Monsters:
goblins and forest creatures in the editor's creature list (tools/windows/editor_creatures.py writes it from monsters/chaos).

## Pictures

Coordinates are the top-left tile. Each shot is 30 x 20 tiles.

| file | what it shows | where |
|---|---|---|
| 01_town_street.jpg | cobbled main street 4 wide, framework houses, lamps and signs at the doors | live 32332,32204,7 |
| 02_town_temple_square.jpg | temple on its square, marble, fountain, street to it | live 32345,31768,7 |
| 03_house_garden.jpg | white stone house with hedge garden, pond, bordered grass | live 32346,32780,7 |
| 04_jungle_village.jpg | wooden huts on jungle grass, mixed ground, tufts everywhere | live 32578,32728,7 |
| 05_swamp_town.jpg | swamp settlement: mud, grass and water, all shores bordered | live 32935,32055,7 |
| 06_forest_river.jpg | river with full shore border, forest edge thinning out, a ruin | live 32602,32222,7 |
| 07_farmland.jpg | fenced fields, bordered paths | live 32202,32830,7 |
| 08_desert.jpg | sand, grey sand and earth mixed and bordered, dry grass, stones | live 33050,31374,7 |
| 09_ice_settlement.jpg | snow and ice mixed, a fenced field, shore borders | live 31994,31358,7 |
| 10_cave_classic.jpg | classic cave: walls on north/west sides, stones scattered | live 33018,31118,13 |
| 11_cave_mine_lit.jpg | grey-stone mine hall with many lights | live 33434,31310,8 |
| 12_cave_jungle.jpg | jungle cave with water pools, roots, plants | live 32666,32846,9 |
| 13_dungeon_tomb.jpg | sandstone tomb: pillars, patterned floors, bookcases, debris | live 32970,32398,10 |
| 14_dungeon_halls.jpg | marble halls with patterned floors | live 32954,32398,13 |
| 15_lava.jpg | basalt with lava streams, every lava edge bordered | live 33626,32638,14 |
| 16_community_forest_coast.jpg | best-ranked community world: coast, rocks, forest | community 127, 1994,1614,7 |
| 17_community_village.jpg | best-ranked community world: village street | community 060, 1050,1070,7 |
| 18_weak_unbordered_draft.jpg | WEAK: grass, stone and water with no borders | community 138, 538,1166,7 |
| 19_weak_barren_grass.jpg | WEAK: one grass id, almost no deco | community 036, 1290,926,7 |
| 20_weak_patch_edges.jpg | WEAK: dark-grass patches framed by hedges, beds on grass | community 036, 1002,830,7 |
| 21_weak_blocky_lava.jpg | WEAK: square lava blobs, blocky shapes | map B, 378,1918,15 |
| 22_weak_flat_hall.jpg | WEAK: one floor id, a row of lamps, nothing else | map B, 1978,782,15 |
| 23_weak_box_cave.jpg | WEAK: box-shaped cave room, plain floor | map C, 32858,31806,8 |

## The live base map: references and weak spots

Good references to copy from (the best-scoring 16x16 blocks of each type in the block survey):

- Forest: 32640,31120,7 and 32624,31232,6 (0.72 deco per tile in the densest blocks, 15 ground variants).
- Grassland: 33200,31456,7. Dirt: 32208,32832,7. Desert: 33056,31376,7 and 33248,31360,7. Ice: 32048,31104,6.
- Caves: 33440,31312,8 (mine) and 32000,32080,12. Dungeons: 32912,32560,9 and 33440,32064,10.
- Towns: the town around temple 32957,32076,7 is the densest (46 % built, 0.32 deco per street tile, street
  width 3). Wider, more open towns are around 32369,32241,7 and 32787,31276,7.

Weak spots (checked with `score_area.py` on 48 x 48 areas):

- 32560-32607, 32752-32799, z7 (next to the town at 32594,32745): flat grassland with 0.02 deco per tile and
  98 % empty tiles.
- 32992-33071, 32848-32927, z7: desert with 0.015 deco per tile.
- 31312-31359, 32800-32847, z10 and 31232-31279, 32880-32927, z12: dungeons with one floor id, 0.07-0.09 deco
  per tile and 0-1.3 lights per 100 tiles.
- 33056-33103, 31056-31103, z14: a cave with too much deco (0.8 per tile, 3.4 % of tiles with 3+ items).
- 32336-32383, 32768-32815, z7: town edge where 5.5 % of transitions are unbordered.

Over the whole live map: 24 % of natural 16x16 blocks are flat and 7 % are barren. These are the areas to touch up
first. Many of its town streets are bare: the median is 0.09 deco per street tile, while the densest town has 0.32.

### Fixes of the installed map (2026-10-21)

`server/tools/patch_map_fixes.py` (install step `mapfixes`, README "Map fixes") is the place for changes to the base
map that are not a content plan: the broken teleports of `server/tools/teleport_fixes.csv`, the sea round the
teleport hall (`hunt_teleports_config.lua` `hall.fill`: void -> deep water 28915-28918 with the water border pieces
29166-29177 on the shore: n 29166, e 29167, w 29168, s 29177, two sides 29169-29172, a corner 29173-29176) and the
portal gallery at Cinderhold's temple (`temple_portals_config.lua`; it replaced the NPC arcade of 2026-10-21 on the same
tiles). Cinderhold's temple itself is tidied by `server/tools/patch_temple_tidy.py` (install step `templetidy`, README
"Temple tidy (O386)"): the base map items of `temple_portals_config.lua` `tidy` go (the second purple teleport to the
teleport room, the leaves of the east side room) with their floating texts. Floor changes that lead nowhere (a hole over nothing, a ramp under a wall) are found by `server/tools/check_dead_holes.py`
and taken off by `patch_dead_holes.py` (install step `deadholes`, `server/tools/dead_holes.csv`, README "Dead holes").
Add a row or a config entry and run the install again. The
team never edits the map by hand; the owner's hand edits go through the map master below.

## Editing the live map (map master)

The owner can change the live map by hand in the map editor. The edited map becomes the "map master": every later
build starts from it, and the server update puts it on the VPS (server/README.md "Map master").

For the owner:

1. Download the newest `CindersOfChaos-Windows.zip` from the GitHub releases (the newest `winpkg-N`). Always start
   from the newest one: it holds the current map with every install step and every earlier master in it. An edit
   made on an older zip would bring old content back.
2. Extract it. The map editor is in the zip (`mapeditor\`, our build Cinders Map Editor, AGPL-3.0 with its source
   zip; `docs/CREDITS.md`, `mapeditor/README.md`). Run
   `open-map-editor.bat`: it sets the editor's 10.98 client folder to `mapeditor\client`, puts the `.otbm` of
   `server\data\world` (the only `.otbm` there) first in the editor's "Recent maps" and starts it; click the map there
   (the editor opens no map from the command line; package `README.txt`, "Map editor").
3. Edit and save. Keep the file name. Test it locally if you like: `start-server.bat` loads the saved map.
4. Send us that one `.otbm` file (zip it if the channel limits the size), with a line on what you changed.

What stays and what does not:

- Ground, walls, decoration, doors, stairs, teleports and their destinations, signs and books: kept.
- Monster and NPC spawns: not kept. The spawn file comes from the install steps, so a spawn placed in the editor is
  gone after the next build. Ask for those changes in words (where, which monster, how many).
- Houses: do not add, remove or resize houses, and do not move their doors or entries. The house file comes from the
  install steps too and would no longer match the house tiles of the map.
- Places the install steps build keep their design: the hunt teleport hall (its teleports, signs and floors), the sea
  round it, the portal gallery at Cinderhold's temple and the teleports of `teleport_fixes.csv` are written again by each
  install. The items of the temple tidy (the east purple teleport, the leaves) are taken off again too. A change there needs a change in the config; ask us.
- Content areas (the planned hunts, the Chronicle areas, the Idle Hall): small hand edits inside them stay. An area
  rebuilt to more than half of its tiles is left as the owner made it, and a later change of its plan does not reach
  it any more.

For the team (publishing a master, server/README.md "Map master"):

```
python3 -I server/tools/map_master.py pack edited.otbm <windows-assets checkout>/world --note "owner: market square"
# commit world/MAP_MASTER.json, world/SHA256SUMS and every world/map-master.otbm.xz.part* on windows-assets; push
```

Then run the `Windows package` workflow (the new zip has the map with the install steps on top) and "Atualizar
servidor" in the admin app (the VPS gets it at the restart; the old map is kept in `map-backups`).

## Checklist for a new area

1. Every ground transition has a border or a wall. `score_area.py` border_or_wall is 0.97 or more, and the water
   shore is bordered on every tile.
2. No 16x16 block of natural ground uses one ground id. Forest has 6+ variants per block, cave 3+ and ice 10+.
3. Deco per open tile is inside the band for the area type (table above). No empty stretch bigger than about 8x8
   outside streets, plazas and arenas.
4. Fewer than 1 % of tiles have 3+ deco items.
5. Caves and dungeons have 2+ lights per 100 tiles. Lava areas have 5+.
6. Edges are irregular: no straight wall or border run longer than 4-5 tiles in natural areas.
7. Hunting area: a loop exists, corridors are 3-12 wide (median), there is a dead-end pocket or two, monsters
   1.5-5 per 100 walkable tiles, and spawn points 4-7 tiles apart.
8. Floor changes lead somewhere: each ladder has a walkable tile above, and each stair or hole lands on a walkable tile below.
9. Buildings: walls 1 thick, a roof over every tile, 1 door to the street, 2 beds and furniture in each house,
   and stairs inside multi-floor houses.
10. Render the area (`render.py`) and look at it next to the matching shot in `docs/map_guide/`.

## Reviewing a new area

```
# score a rectangle (exit code 1 when a value is out of band)
python3 -I tools/map/score_area.py world.otbm items.otb items.xml X0 Y0 X1 Y1 Z [Z2 ...] \
    --dat Tibia.dat [--type cave] [--spawn world-spawn.xml] [--png out.png --spr Tibia.spr]

# render a crop at 32 px per tile
python3 -I tools/map/render.py world.otbm items.otb items.xml Tibia.dat Tibia.spr X0 Y0 X1 Y1 Z out.png

# survey a whole map, then rank several surveys (writes stats.json / stats.csv)
python3 -I tools/map/survey.py world.otbm items.otb items.xml out.json --dat Tibia.dat \
    --spawn world-spawn.xml --house world-house.xml --blocks out_blocks.npz
python3 -I tools/map/collect.py OUT_DIR a.json b.json ...
```

An area type needs at least 3 blocks of 16x16 in the rectangle to be judged. Use rectangles of 48x48 or more, or
force the type with `--type`. The bands are in `BANDS` at the top of `score_area.py`. They come from the 10-90 %
range of the best maps, widened a little.

## Generated areas

Caves, wastes, rift-like halls and dungeon layouts can be generated from a seed instead of drawn
(server/README.md "Generated areas"). Towns and story areas stay hand-made. The server builds the areas at startup.
The same model can be written as an OTBM piece for the map editor.

### Make or change an area
1. Add or edit an entry in `areas` of `server/data/scripts/chaos/areagen_config.lua`:
   - `kind`: `cave`, `dungeon` or `waste`; `theme`; `seed`;
   - `origin`: top-left of the first floor, inside x/y 14336-15359 (a queue dungeon also 24576-25599, below), not
     overlapping another area;
   - `size`, `floors`, `linksPerFloor`, `layout` (below), `spawns`, `boss`;
   - `entrance` and `back` on the world map, and `minLevel`.
2. Look at it before it goes live:
   ```
   python3 -I server/tools/areagen_export.py summary                  # tiles, monsters, density, problems
   python3 -I server/tools/areagen_export.py preview OUT items.otb items.xml Tibia.dat Tibia.spr --dark --sheet
   python3 -I server/tools/areagen_export.py otbm OUT                 # OUT/<id>.otbm + <id>-spawn.xml
   python3 -I tools/map/score_area.py OUT/<id>.otbm items.otb items.xml X0 Y0 X1 Y1 Z --dat Tibia.dat \
       --type cave --spawn OUT/<id>-spawn.xml                         # the bands of this guide
   ```
3. A new seed gives a new layout. Keep the seed of a layout you like. Change only the numbers you want to change.
   Then run `luajit tests/areagen_test.lua` from `server/` and update the fixed checksum the test prints.
4. Restart the server. `/areagen status`, `/areagen goto <id>`.

### The knobs
| knob | effect | typical |
|---|---|---|
| `layout.fill` (cave, waste) | share of rock at the start: higher = narrower passages | cave 0.45-0.48, waste 0.34-0.38 |
| `layout.steps`, `spread` | smoothing passes; `spread` 1-2 keeps more pillars | 4-5, 1-2 |
| `layout.minRegion` | pockets smaller than this are filled; bigger ones are joined by a tunnel | 40-60 |
| `layout.tunnelRadius` | 1 = 3-wide tunnels, 2 = 5-wide | 1-2 |
| `layout.rooms`, `room`, `corridor`, `loops`, `bossRoom` (dungeon) | room count and size, corridor width, extra circuits | 9-13 rooms of 7-12, corridor 3, loops 2-4 |
| `spawns.density` | monsters per 100 walkable tiles outside the safe radius | hunts 4.5 (band 4.0-5.0, pack combat), queue dungeons 8-8.75 in packs of 6-7 (at least 100 monsters a run) |
| `spawns.roomCap` (dungeon) | most monsters per 100 tiles of one room | 5-5.5 (queue dungeons 16) |
| `spawns.packChance`, `packMin`, `packMax` | the share of points that are packs and their size | hunts 60, 2-4; queue dungeons 100, 6-7 |
| `spawns.minDistance`, `packChance`, `packMax` | spacing of spawn points, packs | 4-5, 15-30 %, 2-3 |
| `spawns.level` | the level the monsters are scaled to | the area's band |
| `theme.decor.share`, `clusters` | single pieces per walkable tile, clusters per 1000 tiles | cave 0.10, dungeon 0.12, waste 0.08 |
| `theme.lights.per100`, `props.per100` | lights and wall furniture per 100 walkable tiles | caves 2.5 (+ lava), dungeons 4.5-5 and 2.5-3 |
| `theme.patches`, `pools` | share and radius of second grounds and lava pools | 0.05-0.10, 0.025-0.03 |

### Palettes
- A theme names ground families (`families`: weighted ground ids and a z order), border sets (`borders`, `pieces`),
  walls, decoration, obstacles, lights and props.
- Use only ids that `areagen_export.py check items.otb items.xml Tibia.dat --dark` passes.
- New border sets come from the live map. `python3 -I tools/map/derive_borders.py MAP items.otb items.xml neighbours IDS`
  shows which grounds real maps put next to a ground. `... edges OVER UNDER --lua` prints the 12 pieces as a table. A
  set whose winning piece is under about 70 % is not a clean set: pick another pair.
- `... walls H V C P` prints the piece per wall pattern.
- The rules of this guide apply to generated areas too: border every transition (the generator does), mix ground ids,
  keep decoration even, 2+ lights per 100 tiles underground, loops and dead ends in hunts, 1.5-5 monsters per 100 tiles.

### What it does not do
- No houses, roofs, towns or quest logic.
- One monster level is shown per type: the native one. The scaling is in health, damage and experience.
- Generated tiles cannot be protection zones. The arrival is a spawn-free radius with the exit portal next to it.

## Area planner

A plan says what an area is; our code turns it into tiles, checks them and draws them for review. The plan is
semantic JSON and never holds an item id. A person writes it by hand, or an AI writes it when the owner sets up an
endpoint on their own machine. `server/tools/area_planner.py` validates, compiles, renders and keeps the approved
plans (server/README.md "Area planner").

### The plan
Schema `chaos-area-plan/1`: `server/tools/areaplan/schema.json`. Examples: `server/tools/areaplan/examples/`
(`swamp_hunt.json`, `crypt_boss.json` with 2 floors and a boss, `lava_cave.json`, `temple_throne.json`: a dense
temple with a nave, chapels and a boss throne room, `village_square.json`: a village square with buildings).

| key | what |
|---|---|
| `id`, `name`, `biome`, `size` [w, h] (24-200), `floors` (1-4), `level` [lo, hi] | the area |
| `seed`, `origin`, `decoration` (sparse, normal, dense), `light` (dark, dim, normal, bright) | optional |
| `zones` | `id`, `floor`, `shape` (room, cave, arena), `size` (small, medium, large, huge or [w, h]), `at` or `place` (compass), `role` (hunt, camp, boss, treasure, passage), `pz`, `ragged` (sides bite in 0-4 tiles, no straight edges) |
| `paths` | `from`, `to` (same floor), `width` 1-6, `style` corridor, tunnel or wild (ragged sides) |
| `connections` | `stairs`, `ladder` (hole and ladder, both ways), `hole` (one way down), `teleport` (any two zones, `two_way`) |
| `entry`, `exit` | the arrival zone (floor 1); the exit portal's zone and optional world target |
| `buildings` | a temple, depot, shop or house (`kind`) in a `zone`: `at` or auto, `door` (n, e, s, w, route), `size`, `wall`, `floor`, `roof`, `pz`, `npc`, `slots` ("Buildings" below) |
| `spawns`, `boss`, `npcs`, `chests` | monster names from our list with count, pack and respawn, in a `zone` or along a `path` ([from, to], outside the zones), `spread` for even coverage; the boss in the boss room; NPCs of our list; quest chests with a quest key and a `reward` (item names, gold, experience); `new` NPCs with `lines`; `chest_action` |

Biomes map to our areagen themes (`python3 -I server/tools/area_planner.py catalogue`): cave (emberdeep), lava and
waste (cinderfall), swamp (emberdeep with wide mud, swamp trees and glowing mushrooms; with the pair 24 switch on, the
pair 24 swamp ground and water and acid pools), marsh (the open-air swamp on z7: the pair 24 swamp ground as the
floor with grass and mud patches, water and acid pools, swamp trees, reeds; stock grass and mud without pair 24; no rock: a thicket of green trees
and bushes on the floor ground walls the paths and fills the whole plan rectangle as its view frame), crypt (ossuary), vault, catacomb, hall, abyss, sanctum (the rift
themes), forest (16 stock grass ids, dirt patches, the grass border set, stock trees) and ice (27 stock snow ids, ice
sheets and grey rock with the snow and ice border sets, snowy trees). `forest_pack` and `ice_pack` use the pack
grounds and need the packitems step. `harvest` (a farmland at night: autumn grass, tilled soil, corn stubble, mud
road and grave grass of the pair 33 kit with its three border sets, corn, pumpkins, scarecrows, tombstones and
jack-o'-lanterns) and `harvest_crypt` (crypt flagstones and bone dust in crypt brick walls, urns, skull niches, black
candles) use the pair 33 kit and need the pack33items step and the client pair 33 ("Haunted Harvest" below). Every
id comes from our tables: `areagen_config.lua`, `chaos_dark_tiles.lua`, `chaos_pack33_kit.lua`,
`chaos_theme_items.lua`, `data/items/art_items.csv`, `rift_config.lua` (the chest), the stock grounds and borders
listed in `server/tools/areaplan_build.lua`, and the decoration kits in `server/tools/areaplan/decor_kits.json`.

### Rules the validator checks
- The schema: unknown keys are refused, so an item id cannot slip in.
- Every zone is reachable from the entry over paths, stairs, holes (down only) and teleports.
- Monsters exist (close names are suggested), and their level fits the band's tier window (the bounty board's six
  tiers); a band may touch two neighbouring tiers. Wrong picks get a list of monsters of the right level.
- No spawn in a PZ zone. The boss room has exactly one way in; a one-way teleport out does not count.
- Teleport, stairs, chest, NPC and spawn targets exist. Stairs and holes join floors next to each other.
- The outline of a new plan is asymmetric ("Asymmetric areas" above): mirror overlap, box fill, hull fill and straight run.
- Zones fit inside the 4-tile rim with 3 tiles between them. Each message ends with a fix an AI can apply.
- Chest rewards name items of our item tables (close names are suggested); two quest keys may not share a storage;
  a `new` NPC may not reuse an existing name.

### What compile does
1. Lays the zones out (fixed `at`, compass `place`, or next to their neighbours) and routes each path around the other
   zones; the boss room is never crossed. Holes go inside the upper zone; the zone below is placed under them.
2. Runs the area generator with a planned layout (`layout.plan`, `links` in `areagen_core.lua`): our grounds, patches,
   pools, auto-borders, walls, decoration, lights, hole and ladder. Same seed, same bytes in LuaJIT and Lua 5.3.
3. Places the stair brush (stairs ground above, stone stairs below), teleports (with their destination), the exit
   portal (action id 47951 or a world target), chests against a wall (with the area's chest action id), NPCs, the
   boss and the spawn points (4 tiles apart, packs on one point), flags PZ tiles, and roofs dungeon floors at z 7 or
   above.
3b. Dresses the area with the biome's decoration kit (below).
4. QA on the written file: OTBM structure and attributes, known tile flags, no id outside the biome's catalogue, every
   ground transition bordered and no walkable edge open, every zone and the boss reached, one way into the boss room,
   no spawn on a PZ or blocked tile, density inside 1-6 per 100 tiles (warning), no walkable tile cut off by the
   decoration and nothing on a protected tile, under 1 % of tiles with 3+ decoration items (warning).
5. Stats: walkable tiles, monsters per 100 walkable tiles and per screen (15 x 11), steps from the entry to the boss
   and to each zone.

### Use
```
python3 -I server/tools/area_planner.py validate my_area.json
python3 -I server/tools/area_planner.py compile my_area.json OUT        # OUT/<id>.otbm, -spawn.xml, .json
python3 -I server/tools/area_planner.py render my_area.json OUT items.otb items.xml Tibia.dat Tibia.spr
python3 -I server/tools/area_planner.py stats my_area.json
python3 -I server/tools/area_planner.py approve my_area.json             # into the knowledge base
python3 -I server/tools/area_planner.py suggest swamp 50 140             # numbers and monsters for a new plan
python3 -I server/tools/area_planner.py similar my_area.json
python3 -I server/tools/area_planner.py plan --from-prompt "a two-floor crypt for 150-280 with a boss" --out my_area.json
python3 -I server/tools/area_planner.py place OUT/my_area.otbm world.otbm copy.otbm --at X Y Z \
    --spawn world-spawn.xml copy-spawn.xml                              # a COPY of the map with the area in it
python3 -I server/tools/area_planner.py install OUT SERVER_DIR          # chest script and new NPCs into data/
python3 -I server/tools/area_planner.py check-kits items.otb items.xml Tibia.dat
```
Open the `.otbm` (or the placed copy) in the map editor, check it with `tools/map/score_area.py`, then use the copy.
The planner never writes the world map. Render only for review: the pair stays out of git.

### Decoration
The generator's scatter alone reads clean but bare, so compile dresses every area with its biome's kit
(`decor_kits.json`: groups of stock items of one look and role, `check-kits` verifies them on the pair):

| rule | what |
|---|---|
| halls (dungeon rooms 11x9 and up, every room at `dense`) | one pillar look in two mirrored rows 2 tiles in from the walls, every 4 tiles; statues in the inner corners |
| boss room | the throne 1-2 tiles north of the boss, a brazier on each side |
| walls | torches and candles (as often as `light` asks), tapestries, banners, carvings on the north and west walls of rooms, one colour per area, every 4 tiles |
| light props | braziers, lava holes, glowing mushrooms, crystals against the walls, about 1 per 100 tiles x `light` |
| corners | cobwebs, stalagmites, bones, reeds in the room corners |
| wall props | coffins, crates, barrels, rubble, rocks, reeds along the walls |
| clusters | an anchor piece 2-3 tiles from a wall and 2-5 small pieces around it, about 2 per 100 tiles |
| path edging | small pieces along the sides of the corridors and tunnels |
| floor detail | 14 % of the tiles next to a wall, 8 % one tile further, 3 % in the middle: dense at the edges, open where the fights are |

Never on a spawn, teleport (or its landing), link, chest, NPC or the boss; nothing blocking inside a planned path or on
the walk from the arrival to every zone and special tile, and a blocking piece only where its neighbours stay joined.
`decoration` scales every rate (sparse x0.55, normal x1, dense x1.5); a kit may raise its own rates (lava). The
result sits above the bands of rule 6 on purpose (owner, 2026-10-13: "more decoration"); `stats` shows decoration per
open tile, lights per 100 tiles and the spam share.

### Proposals for new sprites (not drawn)
- A stair-down ground and a stone stair in the dark stone and rift floor colours (the stock stairs are light grey).
- Wall-hung torches and moss for cave rock and mountain edges (the hung pieces fit only built walls).
- More snow and ice variants with soft drifts, and a frozen water ground with its border, for the ice biome.
- A flat roof and roof edge set matching the dark stone walls.

### Buildings (O515)
A plan may list `buildings`. Each one is a prefab (`server/tools/areaplan/prefabs/<kind>.json`: temple, depot, shop, house) with
its door on the side the plan names, or on the side that faces the nearest route. The compile stamps the floor, a wall
ring with the pieces the generator's `A.wallPiece` picks ("Towns", Construction), one door in the wall line, a roof on the floor
above over every tile, counters, altars, benches, shelves and decor, then checks that the entry reaches the door and
every counter or altar front, that nothing blocks the door, that the roof covers the footprint and that no building
overlaps a route or another building. House footprints follow the table in "Towns" (6 x 7, p25 5 x 6, p75 7 x 9).
`server/tools/areaplan/examples/village_square.json` is a village square with a temple, a depot, two shops and three
houses. Details, limits and what is not done (houses.xml rows, rents, beds, depot lockers, towns): server/README.md
"Buildings in the planner (O515)".

### What it does not do
- No towns on the map and no house rows: a `house` building is a shape with a door, a roof and furniture, not a house of
  the game (no `houses.xml` entry, rent or beds). A flat roof also covers a dungeon above ground.
- The chest script gives items, gold and experience; quest logic beyond that is hand-written.

### Content plans
`server/tools/areaplan/plans/`: sixteen production plans for the thin level bands (docs/CONTENT.md). CI validates and
compiles them with the examples. Each has its own `origin`, one 200 x 200 cell in the empty block east and south of
the generated areas (rows y 14340, 14540, 14940 and 15140; the plaza at 14800, 14800 sits in the free band between),
so they never overlap each other, the generated areas or the plaza. Since 2026-10-14 each is four times the first
draft (owner: "Deixe-as 4x maior"; "Todas devem ser grandes e cheias de monstros"): twice the side, 12-17 zones in
loops, 3.2-3.5 monsters per 100 walkable tiles; since pack combat (the same day, server/README.md "Pack combat (pace)")
4.1-4.6 in packs of 3 (respawn 45 s for 300-599, 75 s for 600+), no zone above the validator's 8 per 100:

| Plan | Band | Size | Origin x, y, z | Arrival |
|---|---|---|---|---|
| bonechoir_catacomb | 200-290 | 148 x 120 | 14700, 14340, 10 | 14773, 14363, 10 |
| sulphur_gallery | 215-299 | 164 x 124 | 14900, 14340, 10 | 14931, 14401, 10 |
| wyrmspine_hollows | 500-640 | 176 x 136 | 15100, 14340, 9 | 15134, 14366, 9 |
| pyrarch_crucible | 520-690 | 172 x 140 | 14700, 14540, 10 | 14733, 14651, 10 |
| widowmere | 480-640 | 168 x 132 | 14900, 14540, 8 | 14983, 14565, 8 |
| corsairs_reach | 780-900 | 172 x 132 | 15100, 14540, 9 | 15133, 14605, 9 |
| hexwood_thicket | 720-840 | 184 x 144 | 14700, 14940, 7 | 14791, 15054, 7 |
| mirefang_basin | 880-999 | 176 x 140 | 14900, 14940, 8 | 14934, 14967, 8 |
| rimecrown_depths | 1000-1120 | 180 x 140 | 15100, 14940, 7 | 15189, 14967, 7 |
| cinderglass_sanctum | 1120-1300 | 192 x 152, 2 floors | 14700, 15140, 9 | 14795, 15260, 9 |
| slagmourn_foundry | 1000-1150 | 188 x 168 | 14340, 14700, 10 | 14376, 14783, 10 |
| hollowmass_reliquary | 1150-1300 | 184 x 156, 2 floors | 14340, 14920, 9 | 14431, 15043, 9 |
| gallowfen_mire | 1300-1450 | 184 x 176 | 14900, 14700, 8 | 14991, 14734, 8 |
| voidscar_chasm | 1400-1500 | 192 x 176, 2 floors | 15100, 14700, 11 | 15252, 14787, 11 |
| gravehorn_deeps | 1500-1750 | 188 x 172, 2 floors | 14340, 15140, 10 | 14433, 15173, 10 |
| duskmarrow_crater | 1750-2000 | 192 x 176, 2 floors | 15305, 14340, 9 | 15342, 14427, 9 |

The last four sit west of the generated areas' column (x 14340, below y 14686) and in the band between rows 14540
and 14940 east of the plaza (x 14900 and 15100, y 14700), at least 10 tiles from every other plan, the generated
areas, the plaza and the two chronicle cells (14900, 15140 and 15100, 15140).

**The fixed areas of `server/tools/areaplan/chronicle/`** (2026-10-14): the Capital Memorial's plaza at 14800, 14800, 7
(48 x 40), the Cinderscar Breach at **14910**, 15140, 7 (128 x 104; moved 10 east of its cell so it keeps 18 tiles
from cinderglass_sanctum, which ends at x 14891) and the Ossuary Stair at 15100, 15140, 9 (120 x 104; 60 tiles below
mirefang_basin and rimecrown_depths). Every one is 10+ tiles from every plan and generated area in x and y, whatever
the floor; the base map has no tile within 10 of any of them (checked with `tools/map/otbm.py`). Install step
`contentareas` places them at their origins with their spawns, without a teleport: their ways in are runtime portals
in the capital (chronicle_config.lua `areas` gate, memorial_config.lua `plaza.portal`). Dry run and real run on a
copy of the base map (2026-10-14): 19 areas and the room placed, the second run changed nothing.

**The placed rooms of `server/tools/areaplan/rooms/`** (2026-10-15): the Idle Hall (server/README.md "Idle Hall") at
**14600, 14760, 7** (44 x 28), in the free band between slagmourn_foundry (ends x 14527), pyrarch_crucible (ends
y 14679), the generated areas (end y 14675), hollowmass_reliquary and hexwood_thicket (start y 14920 / 14940) and the
plaza (starts x 14800): 70+ tiles from each (`tools/idle_hall_test.py` holds it 10+ from every plan and generated
area). Step `contentareas` places this folder like the chronicle folder: a fixed area at its origin, no teleport; the
way in is idlehall.lua's move, the way out the plan's exit portal.
The two **Halls of Services** (2026-10-15 to 2026-10-22) are gone: their plans are deleted, no portal leads to
14560, 14820, 7 or 14560, 14870, 7 (66 x 34 each) any more, and a character who logs in there is sent to the temple
(`npc_booths_config.lua` `retiredHalls`). A map that had them placed keeps the unreachable tiles; the band is free for
a new plan once the owner's map master no longer holds them. Biome `townhall` (the temples' white marble floor 406 and
grey stone walls 1049 / 1050 / 1051 / 1053) stays in `areaplan_build.lua` for a later town building.

The two 1500-2000 plans (2026-10-14, on the 1300-2000 hunting monsters, server/README.md "Late game") take the
last free cell, 14340, 15140 (gravehorn_deeps, 64 tiles below hollowmass_reliquary), and a new column at x 15305
(duskmarrow_crater, 13 tiles east of voidscar_chasm's 15292 and 29 east of wyrmspine_hollows). Its origin stays inside
the schema's 14336-15359; the area runs to x 15497, where the map has no tiles (the full map read with
tools/map/otbm.py: no tile in x 15295-15510, y 14330-14545 nor in x 14330-14545, y 15130-15355). The block is now full:
a next plan goes further along that column (x 15305, rows 14540, 14700, 14940) after the same check.
Teleports: 16 plans in the room's 20 slots (4 spare).

**The hall fill block x 15616-17663, y 14336-15359** (2026-10-22, owner: "And the hunts of the upper floors? Did we
fill all the ones that were missing?"). The hall had 31 empty hunt slots on z 6 and 10 on z 5 (server/README.md "Hall
order"). 41 plans fill them, one each, in a grid east of the first block: columns from x 15620 every 204 tiles (10),
rows from y 14340 every 204 (5), so two plans are 13+ tiles apart and the first column is 120+ east of
duskmarrow_crater. The full base map read with `tools/map/otbm.py` has no tile in x 15360-17663, y 14336-15359. The
schema's `origin.x` reaches 17663 for them. The same rules as above: 4.1-4.5 monsters per 100 walkable tiles in packs
of 3, no zone above 8 per 100, no spawn on the camp's protection zone, a camp portal back, a reward chest on 26 of them.
z 6 takes bands 500-615 up to 950-1050, 15 levels apart; z 5 1050-1200 up to 1850-2000, 75-100 apart:

| Plan | Band | Biome | Size | Origin x, y, z | Arrival |
|---|---|---|---|---|---|
| gloomtooth_caverns | 500-615 | cave | 161 x 144 | 15620, 14340, 9 | 15699, 14454, 9 |
| brackwater_sloughs | 515-630 | swamp | 160 x 130 | 15824, 14340, 8 | 15855, 14404, 8 |
| sablemourn_ossuary | 530-645 | crypt | 168 x 129 | 16028, 14340, 9 | 16111, 14442, 9 |
| thornmantle_glade | 545-660 | forest | 180 x 125 | 16232, 14340, 7 | 16321, 14364, 7 |
| embergut_rift | 560-675 | lava | 176 x 127 | 16436, 14340, 10 | 16575, 14402, 10 |
| frostvein_reach | 575-690 | ice | 167 x 133 | 16640, 14340, 7 | 16722, 14445, 7 |
| graveknell_catacombs | 590-705 | catacomb | 179 x 130 | 16844, 14340, 10 | 16932, 14365, 10 |
| umbral_sink | 605-720 | abyss | 180 x 126 | 17048, 14340, 11 | 17191, 14402, 11 |
| cinderscour_barrens | 620-735 | waste | 174 x 129 | 17252, 14340, 7 | 17338, 14442, 7 |
| grimlock_vaults | 635-750 | vault | 167 x 135 | 17456, 14340, 9 | 17538, 14366, 9 |
| blackmarble_halls | 650-765 | hall | 177 x 125 | 15620, 14544, 9 | 15654, 14605, 9 |
| rotbloom_sanctum | 665-780 | sanctum | 178 x 139 | 15824, 14544, 9 | 15912, 14570, 9 |
| hollowmaw_grotto | 680-795 | cave | 164 x 137 | 16028, 14544, 9 | 16059, 14611, 9 |
| leechwater_fen | 695-810 | swamp | 178 x 141 | 16232, 14544, 8 | 16320, 14655, 8 |
| dreadmourn_crypt | 710-825 | crypt | 180 x 142 | 16436, 14544, 9 | 16525, 14571, 9 |
| gallowroot_wilds | 630-770 | forest | 163 x 131 | 16640, 14544, 7 | 16769, 14608, 7 |
| scorchpit_delve | 740-855 | lava | 167 x 130 | 16844, 14544, 10 | 16976, 14608, 10 |
| glacierfang_shelf | 755-870 | ice | 174 x 138 | 17048, 14544, 7 | 17081, 14612, 7 |
| bonewright_galleries | 770-885 | catacomb | 175 x 126 | 17252, 14544, 10 | 17286, 14606, 10 |
| nightrend_abyss | 785-900 | abyss | 174 x 140 | 17456, 14544, 11 | 17489, 14613, 11 |
| sunderstone_wastes | 800-915 | waste | 171 x 130 | 15620, 14748, 7 | 15755, 14812, 7 |
| ironwick_treasury | 815-930 | vault | 161 x 128 | 15824, 14748, 9 | 15951, 14811, 9 |
| obsidian_colonnade | 830-945 | hall | 180 x 127 | 16028, 14748, 9 | 16171, 14810, 9 |
| mildewveil_sanctum | 845-960 | sanctum | 178 x 126 | 16232, 14748, 9 | 16266, 14810, 9 |
| deepgrudge_warrens | 860-975 | cave | 162 x 144 | 16436, 14748, 9 | 16516, 14862, 9 |
| sorrowfen_marsh | 875-990 | swamp | 176 x 128 | 16640, 14748, 8 | 16674, 14811, 8 |
| shroudhallow_tomb | 900-1100 | crypt | 160 x 127 | 16844, 14748, 9 | 16923, 14772, 9 |
| hagthorn_weald | 905-1020 | forest | 169 x 137 | 17048, 14748, 7 | 17131, 14856, 7 |
| pyreglass_chasm | 920-1035 | lava | 166 x 133 | 17252, 14748, 10 | 17383, 14813, 10 |
| rimeblood_glacier | 935-1050 | ice | 166 x 130 | 17456, 14748, 7 | 17488, 14812, 7 |
| lanternless_catacombs | 950-1050 | catacomb | 175 x 141 | 15620, 14952, 10 | 15706, 15063, 10 |
| scaldmoor_expanse | 1050-1200 | waste | 188 x 143 | 15824, 14952, 7 | 15917, 14979, 7 |
| vespergloom_halls | 1150-1300 | hall | 186 x 158 | 16028, 14952, 9 | 16120, 15077, 9 |
| wormcoil_depths | 1250-1400 | cave | 181 x 153 | 16232, 14952, 9 | 16375, 15027, 9 |
| shiverspine_ridge | 1350-1500 | ice | 182 x 143 | 16436, 14952, 7 | 16580, 15022, 7 |
| hushbone_barrows | 1450-1600 | crypt | 189 x 166, 2 floors | 16640, 14952, 9 | 16676, 15034, 9 |
| carrionwood | 1350-1650 | forest | 186 x 149 | 16844, 14952, 7 | 16936, 15070, 7 |
| dreadcoffer_vaults | 1625-1775 | vault | 191 x 170, 2 floors | 17048, 14952, 9 | 17142, 15087, 9 |
| paleflame_sanctum | 1700-1850 | sanctum | 184 x 166, 2 floors | 17252, 14952, 9 | 17343, 15083, 9 |
| blightmaw_bog | 1800-2200 | swamp | 184 x 146 | 17456, 14952, 8 | 17547, 14980, 8 |
| worldscar_abyss | 1850-2000 | abyss | 184 x 161, 2 floors | 15620, 15156, 11 | 15766, 15235, 11 |
| ironhorn_slagworks | 155-185 | lava | 176 x 127 | 15824, 15156, 10 | 15963, 15218, 10 |
| venomthread_fen | 165-195 | swamp | 176 x 128 | 16028, 15156, 8 | 16062, 15219, 8 |
| azuregate_reliquary | 180-220 | sanctum | 178 x 126 | 16232, 15156, 9 | 16266, 15218, 9 |
| drownbell_depths | 196-240 | abyss | 174 x 140 | 16436, 15156, 11 | 16469, 15225, 11 |
| wanwick_cloister | 370-430 | crypt | 168 x 129 | 16640, 15156, 9 | 16723, 15258, 9 |
| brinescar_strand | 390-450 | waste | 174 x 129 | 16844, 15156, 7 | 16930, 15258, 7 |
| rustcog_warrens | 420-480 | cave | 161 x 144 | 17048, 15156, 9 | 17127, 15270, 9 |
| mossgrave_tangle | 450-506 | forest | 180 x 125 | 17252, 15156, 7 | 17341, 15180, 7 |

With these, 58 plans and the 45 base hunts take all 103 slots of the hall (48 on z 7, 37 on z 6, 18 on z 5). A next
hunt needs a new slot first (`room.wings`) and a free cell: the grid's last row has 9 cells free east of
worldscar_abyss (x 15824-17456, y 15156), each room for a plan up to 190 x 200. (Taken since: eight by O139, the last one, x 17456, is free.)

**The O375 row y 15700** (2026-11-03, server/README.md "Hall coverage (O375)"): nine plans in the annex block below the
annexes (they end at y 15624), the same grid of 204 from x 15620; `schema.json` allows the block (y 15400-16383) and the
map has no tile there (it lies outside the world, x 30700-34600). Six small hunts for the ground floor and three late ones
for floor 5. The hall grew for them: z 7 to 10 modules a side, z 5 one module a side (`room.wings`):

| Plan | Band | Biome | Size | Origin x, y, z | Arrival |
|---|---|---|---|---|---|
| thistlewood_hollow | 6-12 | forest | 96 x 80 | 15620, 15700, 7 | 15663, 15710, 7 |
| copperdelve_mine | 11-17 | cave | 100 x 84 | 15824, 15700, 8 | 15843, 15712, 8 |
| ashgrave_barrow | 18-26 | crypt | 104 x 86 | 16028, 15700, 9 | 16071, 15771, 9 |
| murkreed_fen | 24-34 | swamp | 106 x 88 | 16232, 15700, 8 | 16308, 15745, 8 |
| chitinmaw_warren | 44-56 | cave | 112 x 92 | 16436, 15700, 9 | 16516, 15712, 9 |
| scalewatch_bastion | 50-62 | hall | 114 x 94 | 16640, 15700, 9 | 16662, 15740, 9 |
| anvilmourn_wastes | 1500-1650 | waste | 168 x 136 | 16844, 15700, 7 | 16918, 15819, 7 |
| oathgrave_ossuary | 1750-1900 | catacomb | 150 x 122 | 17048, 15700, 10 | 17066, 15760, 10 |
| pyrecrown_caldera | 1900-2100 | lava | 172 x 140 | 17252, 15700, 10 | 17351, 15721, 10 |

With them 80 plans and the 37 base hunts of `tools/hall_hunts.csv` take 117 of the hall's 119 slots (56 of 56 on z 7,
40 of 41 on z 6, 21 of 22 on z 5). The row has one more cell (x 17456), and a row at y 15904 has ten.

**O759** (2026-11-24, server/README.md "Hunts for 2282-2500 (O759)"): six late hunts for floor 5 take the last cell of
the row y 15700 and five cells of the row y 15904. z 5 grew to 3 modules a side (`room.wings`, 30 slots):

| Plan | Band | Biome | Size | Origin x, y, z | Arrival |
|---|---|---|---|---|---|
| rimewrath_steppe | 2150-2350 | ice | 168 x 136 | 17456, 15700, 7 | 17489, 15804, 7 |
| sorrowmere_crossing | 2200-2400 | forest | 172 x 134 | 15620, 15904, 7 | 15644, 15924, 7 |
| ashfall_hamlet | 2250-2450 | waste | 170 x 132 | 15824, 15904, 7 | 15845, 15966, 7 |
| cindervein_hollows | 2300-2500 | cave | 176 x 140 | 16028, 15904, 9 | 16127, 15923, 9 |
| gravelight_necropolis | 2350-2500 | crypt | 160 x 128, 2 floors | 16232, 15904, 9 | 16262, 15975, 9 |
| umbral_maw | 2400-2500 | abyss | 164 x 130 | 16844, 15904, 11 | 16867, 15940, 11 |

With them 86 plans and the 37 base hunts take 123 of 127 slots (56 of 56 on z 7, 40 of 41 on z 6, 27 of 30 on z 5). The
row y 15700 is full. The row y 15904 has x 16436 and 16640 free (Malgrath's lair stands at 16600, 16000, 11: keep a plan
there off z 11) and x 17048 to 17456.

**The dungeon block x/y 24576-25599** (2026-10-14, owner approval: the queue dungeons 6-9 of `areagen_config.lua`,
server/README.md "Generated areas"). The 14336-15359 block is full, so the four deep dungeons got a block of their
own outside the world (world x 30700-34600, y 30900-33850). Checked with `tools/map/otbm.py` on the full map
(18,388,336 tiles): no tile and no spawn in x/y 24576-25599, the nearest tile is 5,315 sqm away (30851, 30914, 9);
the rift slots use 20480-21503 and every other runtime area 2000-15359. Cells of 256 sqm, z 9 (z 10 free too):

| Dungeon | Cell origin x, y, z | Size, floors |
|---|---|---|
| The Marrow Crypts (6, level 1000) | 24576, 24576, 9 | 52 x 42, 1 |
| The Iron Crucible (7, level 1300) | 24832, 24576, 9 | 52 x 42, 1 |
| The Fallen Sanctum (8, level 1600) | 24576, 24832, 9 | 52 x 42, 1 |
| The Pyre Throne (9, level 2000) | 24832, 24832, 9 | 52 x 42, 1 |
| The Weekly Challenge (10, level 800; O390, `weekly_challenge_config.lua`) | 25088, 24576, 9 | 52 x 42, 1 |
| The Dim Cellars (11, level 50; O1174) | 25344, 24576, 9 | 104 x 84, 1 |
| The Sporebound Cloister (12, level 100; O1174) | 25088, 24832, 9 | 104 x 84, 1 |
| The Unlit Priory (13, level 300; O1174) | 25344, 24832, 9 | 104 x 84, 1 |
| The Crowfoot Gaol (14, level 400; O1203) | 24576, 25088, 9 | 104 x 84, 1 |
| The Silkbound Barrow (15, level 700; O1203) | 24832, 25088, 9 | 104 x 84, 1 |
| The Waxen Masquerade (16, level 1150; O1203) | 25088, 25088, 9 | 104 x 84, 1 |

The block has room for five more cells (25344, 25088 and the row y 25344; 25088, 24576 holds the
Weekly Challenge, built at startup with the week's seed, not one of `areagen_config.lua` areas). `tests/areagen_test.lua`
holds every area to one of the two blocks and apart from the others.

**The way in: the teleport room.** `install_all.py` step `contentareas` (`server/tools/install_content_areas.py`)
places every plan at its own origin, with its spawns and chest script, and grows the teleport room of Cinderhold
(the hub the "Teleports" portals beside Cinderhold's temple lead to; floor 6, "More Teleports", of the
three-floor hall at 31627-31669, 32251-32261) by five alcove modules on each side:
20 new teleports, one per plan in the order of `hunt_teleports_config.lua` (a plan missing there comes after, by band),
room for 14 plans and 6 spare. Each teleport has the plan's name and band on its sign and floating over it, and two
monsters of the plan in the cells beside it, like the room's own. Below the band's floor
it refuses (in the player's language); the camp portal of a placed plan leads back to the middle of the room. Safe to
re-run; it reads the plans at run time (a moved or resized plan that was placed already is refused: restore
`<map>.otbm.bak` and install again: `touch <map>.otbm.restore` and `install_all.py` restores it itself, server/README.md "Restore the map"). Details: server/README.md "Hunt teleports".
```
python3 -I server/tools/install_content_areas.py SERVER_DIR/data --dry-run      # what it would do
python3 -I server/tools/install_all.py SERVER_DIR --only contentareas            # do it
```
Placing one by hand (a copy of the map, for the map editor):
```
python3 -I server/tools/area_planner.py compile server/tools/areaplan/plans/widowmere.json OUT
python3 -I server/tools/area_planner.py render server/tools/areaplan/plans/widowmere.json OUT items.otb items.xml Tibia.dat Tibia.spr
python3 -I server/tools/area_planner.py place OUT/widowmere.otbm world.otbm copy.otbm --at 14900 14540 8 \
    --spawn world-spawn.xml copy-spawn.xml
python3 -I server/tools/area_planner.py install OUT SERVER_DIR      # the chest script, when the plan has chests
```
- Keep the origin of the table in `--at`: the chest script keys its chests by the origin, and `place` rewrites it
  when the area moves.
- A new plan gets its teleport at the next install; a line in `hunt_teleports_config.lua` `plans` (id and display
  monster) chooses its place and monster. More plans than slots: raise `modules` of a side there.
- The monsters of the 650-1300 plans spawned nowhere before. Check their art in the client first
  (server/data/monster/CUSTOM_MONSTERS.md).
- After placing, rerun `gen_bounty_pool.py`, `gen_bestiary_spawns.py` and `gen_poi.py`, so the bounty board, the
  bestiary and the map markers know the new spawns (admin app: Comandos > Ações rápidas > Mapa e conteúdo > Dados de spawn > Gravar dados
  de spawn, O765; shell: `chaos-ctl.sh spawn-data --write`), and `content_audit.py` to see the bands again.

### Hunt annexes (O337)
Five rare base hunts (Emerald Mage, Scaledrake, deathrattle, Blackblade, fangclaw) were too small for the hunt audit and have no room beside them, so each has a planned cave of its own: `server/tools/areaplan/annexes/<id>.json`, x 14336-17663, y 15400-16383 (the annex row below the first content block and the hall-fill block; `schema.json` allows it), floor 9, a fixed area (no hall teleport). Its way in is a portal in the base hunt (`tools/hunt_annexes.json`, `patch_hunt_annexes.py`), its way out the plan's exit portal. Same rules as every plan: asymmetric lobes, the hunt's monsters and band, 3.3-4.3 monsters per 100. A new annex: a plan in the folder, a row in the JSON, `python3 -I server/tools/hunt_annexes_test.py`. server/README.md "Hunt annexes (O337)".

### Imported hunts (O335)
Four hunts are cuts of free community maps (author RyuKage, docs/CREDITS.md), not generated: `server/tools/area_import.py`,
plans of schema `chaos-area-import/1` in `server/tools/areaplan/plans/`, their tiles a committed chunk in
`server/tools/areaplan/imports/<id>.otbm.xz` (the planner's OTBM format, ids of the base range only) and the spec that made it
(`<id>.spec`: source rectangle, origin, density, monster mix). The source maps are not in git. The installer treats them as
any plan: origin, teleport slot by level band, spawns, places file. The free block for them is x 17800-18300, y 14340-14700,
floor 7, 10 tiles from every other plan on the same floor or one floor away (`area_import_test.py` checks it).

| Plan | Band | Size | Origin x, y, z | Arrival | Biome | Walkable | Monsters (count) |
|---|---|---|---|---|---|---|---|
| brickhold_depths | 260-340 | 168 x 151 | 17800, 14340, 7 | 17883, 14414, 7 | dungeon | 4222 | Phantom Shade 54, Shadowgeist 36, Shadow Reaper 30, Grimbone 24 |
| cinderbrick_halls | 300-470 | 137 x 166 | 18000, 14340, 7 | 18068, 14415, 7 | dungeon | 5254 | Fire Man 66, Cinderclaw 39, Gallows Fledgling 33, Barrow Haunt 30 |
| dunereach_isle | 570-700 | 111 x 136 | 18150, 14540, 7 | 18196, 14608, 7 | waste | 6298 | Cunning Hyaena 45, Snake Master 24, Ashbound Thrall 36, Slagback Hound 21 |
| rimewind_isle | 900-1000 | 239 x 146 | 17869, 14540, 7 | 17982, 14618, 7 | ice | 6896 | Elite Ice Dragon 42, Elite Yeti 42, Elite Ice Witch 33, Ice Dragon 21 |
| emberwell_grotto | 620-720 | 218 x 141 | 18754, 14332, 11 | 18893, 14374, 11 | lava | 5054 | Slagborer 69, Slagborer Queen 60, Blazebringer 60, Ashmaw Warlord 33 |
| fernshadow_isle | 1880-2000 | 176 x 202 | 18268, 14220, 7 | 18350, 14378, 7 | forest | 6978 | Gnarlback 93, Mirecoil Wyrm 75, Pyre Stork 72, Pyrewing Tyrant 66 |
| hushvault_crypts | 1450-1600 | 228 x 134 | 18192, 14703, 11 | 18356, 14759, 11 | crypt | 4884 | Bonepicker 72, Ashveil Hierarch 57, Hollowhorn 51, Cinderskull Reaver 36 |
| sinkmire_rings | 1280-1400 | 281 x 203 | 18458, 14264, 9 | 18604, 14392, 9 | swamp | 7246 | Marshlight Hollowseer 126, Blightcrown Matron 72, Gloamfang Ravager 60, Limb Hoarder 60 |

The last four (O791, owner 2026-11-28) are cuts of a map donated to the owner (docs/CREDITS.md), in the block x 18192-18691,
y 14220-14596 on floors 7, 9 and 11. Their mixes are ours, chosen by level band, at 4.4 monsters per 100 walkable tiles
(the halls' number of the newer plans); no monster of the donated map ships. The cut also drops every teleport of items.xml
type (the donated map's gates are magic forcefields of otb group 0) and every pickupable item (weapons and rings on its
showcase tables).

Each of the four cuts was too small for a hunt (the hunt audit's `small`: a full sweep under 45 s), so each grew by wings of
our own tiles: `server/tools/area_import_arena.py build server/tools/areaplan/imports/<id>.wings` draws them into
`<id>_wings.otbm.xz` and rewrites the plan's box, spawns, stats and `overlay` block (per wing: box, walkable, rooms); the
donor's chunk never changes and `compile` lays the overlay over it. The sizes above are with the wings (walkable 2.6-2.8 x the
cut's, sweeps 66-108 s). A wings spec names the wing boxes and targets, the cut's grounds by class (`cut`: mass, liquid,
other), the floor, patches, room floor and walls, the mass and liquid grounds with their border pieces and on which ground the
pieces lie, the decoration slots (floor, wall side, open ground, light, room side, room floor), places kept free of spawns
(`clear`), `takeover` rectangles of the cut whose blocking tiles take our floor (to join a pocket of the cut), and the
blocking and walkable id lists. Because two floors apart the client draws nothing of the other area, boxes keep 10 tiles
from every plan on their floor or the next one only (`area_import_test.py`).

### Imported rooms (O791)
A room of a donated or free map (`area_import.py` room mode, O790) is a plan of `server/tools/areaplan/import_rooms/`, its
chunk in `imports/` beside the hunts'. Install step `importrooms` (`install_import_rooms.py`) places it at its origin byte for
byte through the map write guard and puts its boss block into the spawn file. The spec may name `pz` (source rectangles: the
exact protection zone), a `boss` (`monster`, source `at`, `respawn`) and teleport rows with `"to": null` (that gate goes).
The first is the Molten Altar (`molten_altar`, levels 620-720): a portal hall over a lava lake, cut 30 x 19 with 90 walkable
tiles and a protected antechamber of 21 tiles, Ormathulak's lair off the Emberwell Grotto (bosslair_config.lua). Its three
west gates lead to the grotto; the thirteen others of the source are gone. The hall was too small for the boss (owner
2026-11-28), so an arena of our own tiles opens east of it: 27 x 25 tiles of slate, four lava pools in a rim of rock, four lit
pillars, four coal basins, 615 walkable tiles of fighting floor, the boss in the middle. The room is now 58 x 37 (origin
16000, 15491, 5), 708 walkable tiles.

A room that is too small for its use gets an arena overlay: `area_import_arena.py` draws our own tiles from an arena spec
(`imports/<id>.arena`: the rows of the arena floor, its doors, the boss, the ground weights, the wall family of the cut, the
border pieces, the props, the blocking and walkable ids) into a second chunk (`imports/<id>_arena.otbm.xz`), and `compile`
lays it over the cut. The donor's chunk never changes. Walls go round the arena on the outside ring as the cut's own walls do,
each piece by the wall rule of its neighbours (the cut's walls counted); a lava pool sits in a rim of rock floor so its
border pieces (our `dark_rock` set) are right by the border rule. Keep a lava frame round the room (the client sees 9 x 7
tiles beyond a player). `build --check` holds the committed files to the spec.

What the cut does (`area_import.py extract`): keeps ground, border, wall and decoration items of known ids; drops unknown ids,
containers, doors, keys, signs, fields, fluids, teleports, all action and unique ids, all tile flags; removes floor changes
(a stair that was the ground takes the commonest ground around it, so no stair leads nowhere); keeps only the walkable set
joined to the arrival plus 10 tiles around it (the player sees 9 x 7 tiles beyond); adds a 7 x 7 protection zone camp around
the arrival and the exit forcefield (action id 47951, the way back to the hall). Spawns: farthest-point points 5 tiles apart,
none within 10 tiles of the arrival, packs of 3, 3.2-3.4 monsters per 100 walkable tiles in the halls and 2.0 on the open
islands (the guide's open-land numbers), the monster mix in regions. The imported maps keep their own shape; the generated
areas' asymmetry rule does not apply to them. Not imported: the first map's areas (custom ids 44011-55072 that are not ours),
every town and house, the thin coastal belt of the grass island (a strip, not a hunt), the multi floor mountain halls (their
stairs lead to floors that would be cut).

Re-extract after a change of a spec: `python3 -I server/tools/area_import.py extract server/tools/areaplan/imports/ID.spec SOURCE.otbm ASSETS_DIR`
(ASSETS_DIR: items.otb, items.xml and the Tibia.dat of the installed server, Tibia.spr for `preview`). Then `install_content_areas.py` on a
restored map (a changed plan is refused once placed).

### Haunted Harvest (event areas of the pair 33 kit)
The seasonal haunted village (server/README.md "Haunted Harvest"; owner 2026-10-21: a Halloween / haunted map) is two
fixed plans in `server/tools/areaplan/events/`, at the column x 15305 below the Hollow Crypt (the base map has no tile
in x 15295-15510, y 14330-15120 on any floor, checked with `tools/map/otbm.py`; `gen_harvest_places_test.py` holds both
10+ tiles from every other plan and generated area):

| Plan | Biome | Band | Size | Origin x, y, z | Arrival |
|---|---|---|---|---|---|
| haunted_harvest | harvest | 450-650 | 156 x 132 | 15305, 14700, 7 | 15382, 14804, 7 |
| harvest_catacombs | harvest_crypt | 500-650 | 112 x 96 | 15305, 14880, 8 | 15326, 14898, 8 |

- **The village** (decoration normal, light dark): the **crossroads** (south, camp, PZ: the arrival from the Harvest
  Portals, Widow Hessa, the exit portal) between the **pumpkin fields** (southwest) and the **hamlet** of the hedge
  witches (southeast: a barn and three huts, candy cauldrons); the **corn maze** in the middle; the **west furrows**,
  the **gibbet hill** (northwest, the cursed bell) and the **dead orchard** (east) around it; the **graveyard**
  (north, behind an iron fence, twelve graves) and the **ruined chapel** (northeast, crypt stone walls, the crypt
  seal) at the far end, about 100 steps from the arrival. Loops: fields - furrows - gibbet hill - graveyard, maze -
  graveyard, hamlet - orchard - chapel - graveyard.
- **The catacombs** (decoration dense, light dark): the **seal stair** (northwest, camp, PZ: the arrival from the seal,
  the exit portal), the **coffin gallery** (upright coffins) and the **candle vault** leading to the **ossuary hall**
  and the **bone pits**, the **ritual chamber** (south: the ritual circle) and the **King's Crypt** (southeast, the
  boss room, four graves), reached only by the circle's portal; its own teleport leads back to the stair.
- The plans hold no item id, like every plan. The kit's art comes in three ways: the biomes' grounds, borders, walls,
  scatter and lights (`server/tools/areaplan_build.lua`, "kit:" rows), the decoration overlay
  `areaplan/decor_pack33_kit.json` (kits `haunted_harvest` and `harvest_crypt`, merged only while
  `ChaosHarvestArt.PAIR33` is on), and the set pieces and mechanics of `data/scripts/chaos/harvest_places.lua`, which
  `server/tools/gen_harvest_places.py` chooses on the compiled tiles and `harvest_event.lua` places at startup (the
  corn maze, the chapel walls, the fence, the huts, haystacks, scarecrows, trees, gibbets, pumpkin patches, graves,
  coffins, cauldrons, the bell, the seal and the circle).
- Change a plan, the kit or the overlay, then run `python3 -I server/tools/gen_harvest_places.py` (CI `--check`) and
  `python3 -I server/tools/gen_harvest_places_test.py`. The places are chosen as with the switch on.
- Placed by `install_all.py --only contentareas` only while the switch is on (on since 2026-10-21, with pair 33). A plan
  that changed after it was placed is refused there: restore `<map>.otbm.bak` and install again.
- Review pictures: `area_planner.py render` needs a client pair with the kit (pair 33, on windows-assets 1c7c58df); without that pair a
  schematic of the compiled tiles (ground families, blocking pieces, set pieces, mechanics and spawns in flat colours)
  is what can be drawn. The kit's own art is never given to an AI tool (docs/SPRITE_STYLE.md, import-only).

## Generator in the map editor

O381 (owner 2026-11-03). The map editor of the Windows package runs Lua 5.1 scripts (Tools > Lua Scripts, mode
"Custom Lua script"). `mapeditor\cinders\` holds our area generator and every area plan for it; the package build makes
the folder with `server/tools/gen_editor_scripts.py` (nothing of it is committed). Two entry scripts, parameters at the
top (open them in Notepad):

- `generate_area.lua`: a new area from `areagen_core.lua` with the planner's biomes (`tools/areaplan_build.lua`, library
  use): `biome`, `width`, `height`, `floors`, `seed` (nil: the editor window's seed), `level` (the monsters' band:
  `monsters.lua` holds our monsters and their hunting level), `decoration`, `light`, `boss`, `dark`. The same seed
  gives the same area. The log lists the arrival, the exit portal, holes and ladders and the spawns, counted from the
  Destination; `generated_spawns.txt` has the whole spawn list.
- `paint_plan.lua`: one compiled plan of `server/tools/areaplan/{plans,annexes,chronicle,rooms,events}`
  (`plan = "<id>"`; `plans\index.txt` lists them). The build compiles each plan like the install does
  (`area_plan_compile.py`, an imported hunt by `area_import.py`) and writes its tiles and view frame as rows of server
  ids (`plans\<id>.lua`); the script only reads them and writes tiles. The log names the Destination that puts the
  area where the server has it. `plans\<id>-notes.txt`: the monsters, boss, NPCs, item attributes (chest and portal
  action ids, teleport targets) and protection zone tiles.
- `noise_terrain.lua` (O789): ground only, from a seeded value noise (`tools/editor_scripts/cinders_noise.lua`, the
  same numbers in Lua 5.1, LuaJIT and 5.3). `preset`: `cave` (cave floor in earth walls, smoothed like a cave),
  `lava` (rock floor, cracks, lava pools), `highland` (rock floor, basalt, mountain), `mire` (mud and cave floor);
  `width`, `height` (8-316), `seed`, `scale` (tiles per noise cell), `octaves`, `smooth` (cave passes 0-6) and
  `bands` (`{{0.55, "cave"}, {1, "earth"}}`: a ground family of `areagen_config.lua` up to that noise height).
  The log gives the tiles of each band, the walkable ones and the largest walkable region. Then select the area
  and Edit > Border Options > Borderize Selection: the editor lays the border pieces.
  Cave options (O884; the editor's Tools > "Cave hunt..." fills them): `algorithm` (`noise`, or `automata`: a random
  solid start of `fill` 0.30-0.70, then the smoothing), `ground2` and `ground2Chance` (a second open ground family on
  that share of the open tiles), `minRoom` / `maxRoom` (open regions under or over that many tiles are filled; the
  largest stays), `floorsAbove` / `floorsBelow` (0-2 more cave floors, each its own seed, no stairs between them).
  The defaults keep the cave of before.

In the editor: set the Destination (X / Y = the top-left corner, floor = the deepest floor of the area), Generate (the
log, nothing written yet), Apply (one change: Undo takes it out). The editor's API takes server ids (items.otb) and
checks each against the loaded client, so use the package's 10.98 client (`mapeditor\client`).

Limits of the editor's scripts: 100,000 tiles, 500,000 items and 1,024 items on one tile, 120 seconds. The generator
refuses a size over 100,000 tiles before it writes anything; a plan over it is painted one floor per run (`floor = z`;
every plan of today is under 42,000 tiles with its frame). The API writes no creatures, spawns, action ids, teleport
targets or tile flags: those stay in the log and the notes, and the plans keep them on the server through the install.

Code: `server/tools/editor_scripts/` (the entry scripts, `cinders_editor.lua`, the pack README and `dme_mock.lua`, a
stand-in of the editor's runner for the tests). Tests: `server/tests/editor_scripts_test.lua` (LuaJIT, Lua 5.3 and Lua
5.1: tiles, allowed ids, same seed same map, refusals, one floor, the floor split, the noise and its presets) and
`server/tools/gen_editor_scripts_test.py` (a pack of three real plans painted in LuaJIT and Lua 5.1 against the
compiled `.otbm`).

## Map inbox

How the owner gets a new area: they describe it in chat, Claude makes the plan, and the owner looks at it in the map
editor on their Windows PC before anything goes onto the server. `server/tools/area_inbox.py` keeps the entries
(`server/tools/areaplan/inbox/<id>/`), `chaos-ctl.sh areas-publish` serves them, `fetch-areas.bat` fetches them.

### The flow
1. The owner asks in chat ("a swamp hunt for level 500, three rooms, a boss at the end").
2. Claude, in a cloud session, writes the plan (the planner's AI adapter when an endpoint is set, else by hand from the
   examples and the validator's fixes) and runs `python3 -I server/tools/area_inbox.py new --plan PLAN.json --prompt
   "THE WORDS" [--level LO HI] [--id ID]` (or `new --from-prompt "TEXT"`, which needs the endpoint of `area_plan_ai.py`
   and exits 2 with the set-up text without one). The helper validates, compiles and prints the stats; an error writes
   nothing. Claude commits the entry on a branch.
3. The owner merges it into main and updates the server (admin app: Painel > Atualizar servidor). Then the admin app,
   Comandos tab > card "Mapas pedidos" > "Publicar áreas" (`chaos-ctl.sh areas-publish`) builds the files and shows
   `url=...`. On the PC, `fetch-areas.bat` (in the package folder) asks for that address once, downloads every pending
   and approved area into `mapeditor\inbox\<id>\` (each file checked against its sha256), lists them and opens the
   one picked in the map editor (`open-map-editor.bat PATH`).
4. The owner says what to change or "approve". Claude runs `area_inbox.py approve ID` (pending -> approved) or edits the
   plan and publishes again.
5. `area_inbox.py promote ID [--origin X Y Z]` (approved -> installed) moves the plan to `server/tools/areaplan/plans/`,
   the folder `install_content_areas.py` reads (server/README.md "Hunt teleports"). It needs an `origin` and refuses one
   that lands on another plan's box (on any z, closer than 10 tiles; `--force` overrides). It does not touch the map: the install
   (`install_all.py`, step `contentareas`, or `install_content_areas.py DATA_DIR --dry-run` first) and the tests it prints
   are the remaining steps. A new hunt also changes the progression model (`progression_model.lua --check`) and the
   hunt teleport room (more plans than slots is refused: raise `modules` in `hunt_teleports_config.lua`).

### The owner's taste (apply to every new area)
Lessons from the owner's rounds on Sunken Mirewood. Start every new plan from them, not from the bare examples.
- Big: an open-air hunt is about 160 x 130 tiles or more, with large rooms (30-40 tiles a side), not small pockets.
- Wide paths: width 5, never a thin corridor.
- The biome's own colours: a swamp is green swamp ground and trees, not brown cave rock.
- No grey rock and no black void around the area: the view frame is filled (a thicket biome fills it with blocking
  trees on the floor's ground).
- A big room in the middle, and the rest spread over the map: no large empty block of rock or thicket left between
  the rooms.
- Asymmetric: no area all round, all square or all rectangular ("Asymmetric areas" above; the planner builds lobes by default).
- Nothing straight: `ragged: true` on hunt zones and `style: "wild"` on paths (the boss path may stay a tunnel).
- Monsters everywhere: spawns on the trails between rooms too (`path` spawns), every spawn `spread: true` with pack 1,
  so the monsters are spread evenly over the area, not packed in some spots and missing in others.
- Show the rendered picture after each change, then wait for "approve".

### Lessons from the owner's reference pictures (2026-12-17)
Nineteen screenshots of other maps, sent by the owner "to learn from". Only the lessons are kept here, in words.
No picture is in git. Each point says what the planner does today.
- **Raised islands on a base soil.** Volcano hunts: grey cobble platforms one floor up, rimmed by a dark cliff,
  over red volcanic soil. Rings of plateau hold a pool or a ring of lava inside. Today: plateaus (O744), and
  `plateaus.pool` (O1054) puts a lava pool on each top with a walkable ring round it.
- **Veins between pools.** Thin winding lines of lava or blood cracks run from pool to pool over the floor, as
  decoration on walkable ground. They tie the rooms together and point the way. Today: plan field `veins`
  (O1054) draws the walkable lava cracks from pool to pool.
- **Pools hug the cliffs.** Lava and blood pools sit at the foot of a wall or cliff, in bays, not in the open middle
  of a room. Today: pools are placed by the zone's patches with no wall rule (gap).
- **Light pools in a rhythm.** Lit circles overlap evenly. In tombs, braziers stand at a fixed step along every
  corridor wall. Today: lights by density and spacing, no wall rhythm.
- **Alcoves that repeat.** Long walls of temples hold the same short set of props in every bay: rubble, a vase, a fire,
  a plant. The repetition reads as built on purpose. Today: decoration is scattered, never repeated by bay (gap).
- **Symmetry for built places only.** Temples, statue galleries and boss arenas are mirror images: pillars or crystal
  spikes at the corners, a central altar, stairs in pairs. Open hunts stay asymmetric (rule above). Today: the
  asymmetry rule applies to everything but the room prefabs; no symmetric arena mode (gap).
- **Statue gallery.** Statues on pedestals in two rows, each on a patch of a second floor (a grate or a blood net),
  a lit table at the head. Today: plan field `set_pieces.galleries` (O1054), two rows of three statues, a lit altar.
- **Small decor everywhere, big props in clusters.** Hunts carry a small item (dead bush, ember, crystal, pebble)
  every few tiles over the whole floor. Trees, rocks and bone piles stand in groups of 2-4. Today: kits and clusters
  (O743) do this; the reference density of small decor is higher than ours.
- **Towns live.** Tilled fields fenced off, cut logs, a well, a pond with lily pads, dirt trails between the houses,
  every house furnished with a carpet in the middle of its main room. Desert towns: houses with broken walls, cracked
  darker trails, a pyramid at the end of the main street. Today: plan field `town` (O1054): trails from every door,
  hedged gardens, a well, yards, flowers on a lake shore; no carpet, tilled soil, fence or log piece yet (manifest `gaps`).
- **Shores have two edges.** Grass meets sand softly, sand meets water with a bright foam line, and grass on a cliff
  meets water with a brown earth lip. Rocks in the water carry foam too. Today: sand shores (O739); no foam on rocks.
- **Dark interiors.** A vampire hall is nearly black, lit only by red candles and lamps, with long tables, coffins and
  a red carpet down the middle. Darkness is part of the look. Today: light is a density, there is no dark theme.

Second batch (19 pictures and a video, same day):
- **Avenues with a beat.** A walkway on top of a wall crosses a lava field with paired braziers at a fixed step on both
  sides. A snow temple has two rows of lit pillars along a carpet runner with inlays. Each pair sits the same distance
  from the last. This is the strongest pattern of the batch. Today: none (gap, joins "Alcoves that repeat").
- **Built over the hazard.** Halls stand on arches over lava, with lava running under every arch. Raised platforms of
  an arena are joined by short bridges over the lower ground. Today: bridges and fords over water only (O739).
- **Nature takes the edges of built floors.** Snow drifts, ice and moss spill over the temple tiles at the edges and in
  the corners. A built floor is never a clean rectangle. Today: ruin share breaks walls (O740), not the floor edges.
- **Large tone patches.** Every biome lays 2-4 tones of its own ground (light and dark sand, light and dark ice, three
  earth shades) in big organic blobs, 6-20 tiles across. The variety comes from the blobs, not from noise per tile.
  Today: plan field `tones` (O1054), 2-4 tones of the biome's second grounds in blobs 6-20 tiles across.
- **Ridges that wind.** Desert and canyon hunts are cut by long winding rock ridges, one tile of cliff with a rim, with
  boardwalks crossing between them. Today: plan field `ridges` (O1054), one tile of mountain with its rim, cut open
  every few tiles; no boardwalk yet.
- **Arena of four biomes.** One square boss arena whose four corners each melt into a different biome: lava, bones,
  ice and a swamp with water. Today: one theme per zone.
- **Floating ruins.** Pieces of a built dungeon float over black void, with big crystal spikes sticking out of the void
  around them. Today: the sky kit has a void with a lip (O906); no spikes in the void.
- **A village round a square.** A small island village: four houses with different roofs round a cobbled crossroads,
  a fountain or a compass rose in the middle, gardens and rocks to the shore. Today: plan field `town` (O1054): a square with a statue and pillars, a well, gardens.
- **Frozen lakes.** Deep dark water with a ring of lighter ice shelf, snow banks on the shelf. Trees stand in dense
  clumps on snow mounds and the rest stays open. Today: lakes have one shore ring.

Third batch (20 pictures, same day):
- **A ring of lights round the boss.** A square arena floating on a blood sea: 12 braziers in a ring round a caged
  altar, tall bone spikes on every outer pillar, black root shadows where the platform meets the sea. The ring is the
  shape players read as "boss here". Today: none (joins "Symmetry for built places only").
- **Shrine of four.** A statue on a patch of cracked tiles with a brazier at each corner of the patch. Small, easy to
  drop into any hunt as a landmark or a quest spot. Today: plan field `set_pieces.shrines` (O1054).
- **Guards at the crossing.** Every bridge and gate is flanked by a pair of statues or obelisks at its ends. Today:
  `set_pieces.guards` (O1054), guardian pairs at the bridge ends and beside the building doors.
- **Chasms crossed by wood.** Desert canyons hold black chasm pits between the ridges, crossed by plank bridges,
  boardwalks that turn at right angles, and long logs laid over the gap. Today: plan field `chasms` (O1054), black pits with a rock rim and straight plank
  bridges; no turning boardwalk or log yet.
- **Vents in the lava.** A lava corridor has walls on both sides and diagonal grates over lava channels below them.
  Today: none.
- **Ruins on four sides.** A ruined temple in a forest is a square with stairs up from every side and a dark pit in the
  middle; an octagon ruin has a checker floor broken by dirt. Today: ruins are houses with gaps (O740).
- **Cliffs as thin ridges.** Ice and rock cliffs run as one-tile winding ridges with a stair cut through them, so a
  plain floor is split into terraces without blocking the view. Same lesson as "Ridges that wind"; seen again in the
  owner's own "after" pictures. Today: plan field `ridges` (O1054).
- **Trophy plaza.** A cross-shaped plaza on arches over the sea, a cage on every arm holding a monster on show, a
  waterfall under one arch. A good shape for a hall of bosses beaten. Today: the trophy system (O932) has no hall.
- **Two water tones.** Shallow turquoise and deep blue in big blobs, a rope bridge over the deep channel between two
  green shores. Today: water families exist; the planner lays one tone per lake.

Fourth and fifth batches (39 pictures, same day):
- **Island hunt in a lava sea.** A whole hunt as land masses in a lava sea, joined by stone bridges, each mass cut by
  winding ridges into terraces, with a temple, a grate pit and a chasm as landmarks. A clear shape for a full hunt.
  Today: plan field `islands` (O1054) floods a floor as a water or lava sea round the zones, the paths as bridges of
  planks or cobbled pavement, and ridges cut the large islands; no temple or grate pit yet.
- **Pits and chasms framed by walls.** Dark chasm or tar fields inside a built floor, ringed by a wall, crossed by
  a plank bridge, logs or a grate. Today: none (joins "Chasms crossed by wood").
- **Boss on a skull dais.** A huge skull prop over a circle dais at the head of a carpet runner, a pair of crystal
  spikes and orbs at its sides, the hall floor broken by void cracks at the edges. Today: boss floor is a ground family
  (O940s `bossFloor`), no dais or runner.
- **Scaffolds and wrecks as landmarks.** Wooden scaffolds, a beached ship on a dock, a dock with barrels: big built
  props that tell a story, one per area. Today: decoration kits hold small props only.
- **Plazas with a centre.** A statue on a raised pedestal ringed by four pillars, a grid of tiles round it; a fountain
  between two guard statues at a water gate. Same family as "Shrine of four" and "Guards at the crossing".
  Today: `set_pieces.plazas` (O1054), a statue ringed by four pillars on a cracked diamond.
- **Treasure spots.** A pile of gold coins spilling out of a ruined corner, a chest and weapon racks in a side room.
  Small rewards for looking around. Today: chests exist (O1032); `set_pieces.treasure` (O1054) puts crates and a
  barrel in nooks; gold piles as decor do not (gold on the floor would be loot).
- **Water ruins.** A broken stone pier into shallow water, lily pads and rocks in the water, a ruined wall half sunk.
  Today: water has no ruin pieces.
- **Lava falls over a wall.** Lava runs down the outside of a built wall in long streaks. Today: waterfalls only (O943).

Sixth batch (20 pictures, same day):
- **Light pools as the look.** Volcano and swamp hunts at night: every few tiles a light source (red crystal, ember,
  torch) casts a soft pool, and the map reads as warm islands on a dark ground. Grey stone plateaus with a dark rim
  sit on red soil, rings of plateau enclose lava. Same as "Raised islands" and "Light pools in a rhythm"; the strongest
  example of both.
- **Streams in the forest.** A one-tile stream winds across a clearing, a fallen giant log in the middle, flowers and
  bushes on the stream banks. Today: rivers are wide (O739); no one-tile stream.
- **Desert town of ruined walls.** Sandstone wall stubs, not whole houses, make rooms along a cracked red trail,
  braziers at the crossings, a pyramid at the top of the main street, palms and the sea at the edges. Same as
  "Towns live" (desert line). Today: `town` style `ruins` (O1054) on the waste with a `ruin` share: cracked trails,
  braziers, a shrine as the landmark.
- **Tomb in rings.** A square tomb of nested corridors: an outer ring of alcoves with fires, rubble and plants, an
  inner ring, a treasure room in the centre. Lights at every corner. Same as "Alcoves that repeat".
- **Temple of three crosses.** Three red cross mosaics in a row on a stone floor, guard statues at the gate. A pattern
  laid three times reads as made on purpose.

### What is in git
Only `plan.json` and `meta.json` (status, the owner's words, a note, level band, size, stats, and the sha256 of each compiled
file). The `.otbm`, the frame, the spawn xml, the manifest and the pictures are made again from the plan by `build ID
OUT_DIR`: the compile is deterministic (same plan, same bytes, in `area_inbox_test.py`), so a binary in git would only
add weight (about 35 KB an area, more with pictures) and drift when the generator changes. `build` says when the bytes
differ from the hashes of the day the entry was made. Pictures (`ID_z<z>.png`, `ID_map.png`) need the render inputs
(`--assets DIR` or `$AREAINBOX_ASSETS` with `items.otb`, `items.xml`, `Tibia.dat`, `Tibia.spr`, plus numpy and Pillow);
without them `build` and `publish` skip the pictures with a message. `chaos-ctl.sh areas-publish --pictures` passes the
server's items and the spectator pair.

### Commands
`new`, `list [--json]`, `check [ID...]` (CI: every entry validates and compiles), `approve`, `build`, `publish OUT_DIR`,
`promote`, `remove` (a pending or approved entry). Statuses: `pending`, `approved`, `installed` (the plan is in `plans/`;
the entry keeps only its `meta.json`).

### Where the files are served
`areas-publish` builds into `CHAOS_DL_DIR/areas-<TOKEN>/` (the site's `dl/` folder, default `/var/www/chaos/dl`): `list.txt`
(`id|status|lo-hi|name`), `index.json` and one folder per area with `ID.otbm`, `ID-frame.otbm`, `ID-spawn.xml`, `ID.json`,
`plan.json`, `NOTE.txt` and `files.txt`. The site has no login for static files, so the folder is protected by its name:
TOKEN is 32 random hex digits (`/var/lib/chaos/areas/token`, mode 600). Map pieces hold no secret and no account data.
`areas-publish --rotate` makes a new TOKEN and deletes the old folder. The folder is built beside the old one and swapped in,
so a failed build leaves the published one as it was. Nothing is written into the game server's map.



## Gerar um mundo inteiro (O855)

Um arquivo de mundo gera o mapa todo: continentes, cidades, casas, esgoto, hunts e ligações.

1. Copie `server/tools/areaplan/world/examples/three_realms.json` e mude nomes, níveis e tamanhos.
2. Rode `python3 -I server/tools/world_gen.py MEU_MUNDO.json --out PASTA`.
3. Abra `PASTA/<id>.otbm` no editor de mapa. As casas ficam em `<id>-house.xml`, os monstros em `<id>-spawn.xml`.
4. Leia `<id>-notes.txt`: posição dos templos, NPCs, missões, portais e o que falta de arte.

Cada continente tem uma cidade com templo, depot, lojas e casas reais. A sala de teleporte leva a cada hunt e ao esgoto.
As hunts se ligam a pé por cavernas, com buraco e escada. O único caminho entre continentes é o portal do templo.

Opções:

- `--seed N` gera outro mundo com a mesma receita.
- `--profile P.json` usa um perfil de mundo (O854).
- `--items-xml ITEMS.xml` coloca as camas nas casas.
- `--client-pair N` liga a arte do Céu a partir do par 97 (O857).

Mesmo arquivo e mesma seed dão o mesmo mapa. Se o QA mostrar ERROR, mude a seed ou os tamanhos.

### Um mundo novo pelo editor (O856)

O editor de mapa faz o mesmo com um clique.

1. No editor: File > New world (Novo mundo). Também no painel de ferramentas (Gerar) e na paleta de comandos.
2. Escolha a predefinição: três reinos (Terra, Céu, Inferno), só Terra, ou Terra e Inferno.
3. Escolha tamanho, seed, continentes, hunts por continente e casas por cidade. Zero usa o número do reino.
4. Dê um nome e escolha uma pasta. O mundo vai para `<pasta>/<id>`, que deve ser nova ou vazia.
5. Clique em Iniciar. A barra mostra a etapa. Cancelar para o gerador.
6. No fim o mapa abre numa aba nova, com monstros e casas. Ou use Abrir mundo.

O mapa aberto nunca é alterado. O pacote do Windows traz o gerador, o Python e o luajit em `mapeditor\worldgen`.
Sem eles, o editor grava o spec e o comando em `<id>-command.txt`. Rode esse comando à mão.
O diálogo tem o número do par do cliente e a linha do items.xml (O861). Vazios, ele usa o items.xml do próprio editor
(camas nas casas) e o par que os itens carregados mostram (97 liga a arte do Céu). As notas do diálogo dizem o que
foi escolhido. Cancelar para o gerador e todos os luajit que ele abriu.

### Gerar uma hunt na seleção (O861)

O editor faz uma hunt do planejador de áreas dentro de uma caixa do mapa aberto.

1. Selecione uma caixa em um andar só, de 24 x 24 até 200 x 200.
2. File > Generate here (Gerar aqui). Também no clique direito, no painel de ferramentas (Gerar) e na paleta.
3. Escolha o bioma, o formato, os níveis, a seed e o nome.
   - Anel: um acampamento e três zonas de caça em volta.
   - Corrente: um acampamento e duas zonas em fila.
   - Aberto: um acampamento e uma zona grande.
4. Clique em Gerar. O planejador roda à parte. Cancelar para ele.
5. No fim a caixa é esvaziada e a área entra nela. São dois passos de desfazer.

O acampamento é zona de proteção. Não há spawns: use o Preenchimento de spawns (O850) depois.
Regiões travadas mantêm os tiles. Um formato que não cabe na caixa é recusado antes, com o tamanho que precisa.
O editor usa o mesmo Python e a mesma pasta do repositório de Novo mundo.

### NPCs, missões, estradas e o Céu (O860)

O mundo gerado já vem pronto para jogar. Tudo vem ligado por padrão.

- **NPCs.** Cada cidade tem sacerdote no templo, lojista em cada loja, banqueiro no depot e o guardião da sala de teleporte.
  Com mais de um continente, o barqueiro fica no templo e só leva de templo a templo.
  O salão de NPCs tem um guia e um fornecedor. Os nomes são do tema; troque em `npcs` do continente.
- **Arquivos dos NPCs.** Ficam em `PASTA/npc/` (XML) e `PASTA/npc/scripts/` (Lua).
  Copie as duas pastas para `data/npc/` do servidor. Os NPCs já estão em `<id>-spawn.xml`.
- **Missão.** Cada continente tem uma sala de missão com um baú no fim. O baú dá a recompensa uma vez por personagem.
  O script fica em `PASTA/scripts/chaos_world/<id>_quests.lua`. Copie para `data/scripts/` do servidor.
  Mude nome e recompensa em `quest` do continente, só com nomes de itens, nunca ids.
- **Sala de teleporte.** Além das hunts e do esgoto, tem portal para a missão e para o salão de NPCs.
- **Estradas.** Ligam a cidade às hunts vizinhas e as hunts entre si, pela superfície.
- **Terra entre as áreas.** O chão vem da área mais próxima, com bordas certas. A auditoria do mapa fica limpa.
- **Céu.** Com `--client-pair 97`, todo o Céu usa a arte do céu em ruínas (O857): cidade, hunts, esgoto, salão e missão.

Para desligar uma parte, use `features` no arquivo do mundo. Exemplo: `"features": {"roads": false}`.
`"features": false` desliga tudo e dá o mundo do O855, byte a byte.
`travel_cost` define o preço da viagem do barqueiro. O padrão é 0.

Leia `<id>-notes.txt`: lá estão a posição de cada NPC, o baú da missão, o action id, o storage e as estradas.
