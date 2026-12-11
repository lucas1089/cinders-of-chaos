# World profiles (O854)

A world profile says how a whole world map is built, in statistics only.
`server/tools/world_learn.py` writes one from a map. The world generator reads one.
`default.json` is written by hand: a dark fantasy world, used when no map was learned.

Schema `chaos-world-profile/1`. JSON, keys sorted, shares round to 4 digits.

## Rules of the format

- No position, coordinate or tile layout. `world_learn.problems()` refuses a field named
  `positions`, `position`, `pos`, `coords`, `coordinates`, `tiles`, `layout`, `cells`, `map`, `rows`, `grid`,
  `x`, `y`, `origin` or `box`, and any nested list.
- A **share map** is `{key: share}`; the shares sum to 1.
- A **histogram** is a share map over buckets. A bucket is `"a-b"` for a <= value < b and `"a+"` for the last.
  Counted histograms use the value itself, with a last `"N+"` bucket.
- A **stats** object is `{n, min, p25, median, p75, max, mean}`. `{"n": 0}` when nothing was measured.
- A **join** key is `"from>to"`: two region classes, or two floors.

## Region classes

`city, house_block, temple, road, forest, plain, water_shallow, water_deep, swamp, sewer, lava, mountain, cave,
dungeon, void`. Each chunk of 32 x 32 tiles of one floor gets one by `CHUNK_RULES` in `world_learn.py`, first match:
void (under 5 % ground), temple, house block (30 % house tiles), city (5 % houses or 25 % protection zone, on the
surface), lava, deep water, sewer (under ground: sewer ground, or wet and built floor), swamp, shallow water, mountain,
road and forest (surface), dungeon (built floor and walls, a building on the surface), cave (under ground), plain.
Ground kinds come from the items.xml name of the ground. Floor 7 is the surface.

## Sections

| Key | What it holds |
| --- | --- |
| `schema`, `key` | the format, the profile name |
| `source` | `name`, `ground_tiles`, `walkable`, `floors`, `chunks`, `towns`, `monsters`, `levels` (bool). Sizes only |
| `regions.classes` | the class list above |
| `regions.chunk` | 32 |
| `regions.shares` | share map of the classes over every chunk that is not void |
| `regions.per_floor` | `{floor: share map of classes}` |
| `regions.land` | land masses: surface groups of chunks, not void or deep water. `count` (16+ chunks), `islands`, `sizes` histogram in chunks, `largest`: up to 8 `{chunks, classes}` |
| `floors.content` | `{floor: share of all ground tiles}` |
| `floors.walkable` | `{floor: walkable share of its ground}` |
| `floors.under_surface` | `{surface class: share map of the classes under it}` |
| `floors.stack_depth` | histogram: floors under a surface chunk that hold ground |
| `floors.floors_above` | histogram: floors above a surface chunk that hold ground |
| `floors.hunt_floors` | histogram: floors a hunt spans |
| `links.count` | `{kind: count}`. Kinds: `stairs, ramp, ladder, hole, rope, grate, trapdoor, pitfall, other, teleport` |
| `links.dead` | floor changes that lead nowhere |
| `links.per_km2` | `{kind: count per million ground tiles}` |
| `links.spacing`, `links.spacing_stats` | distance to the nearest other link on the floor |
| `links.joins` | share map of `"class>class"`: where a link starts and where it lands |
| `links.joins_by_kind` | `{kind: joins}` |
| `links.vertical` | share map of `"z>z"` |
| `links.teleport_range`, `links.teleport_cross_floor` | teleport distance histogram, share that changes floor |
| `hunts.count` | hunts found |
| `hunts.area`, `hunts.area_stats` | walkable tiles per hunt |
| `hunts.floors`, `hunts.by_floor` | floors per hunt; share of hunts with tiles on each floor |
| `hunts.corridor_width` | per hunt tile, the shorter walkable run, `1` to `7+` |
| `hunts.room_size`, `hunts.rooms_per_hunt` | rooms: groups of tiles with width 4+ |
| `hunts.loops`, `hunts.dead_ends` | per hunt, on the graph of rooms and corridors |
| `hunts.entrances.links`, `hunts.entrances.walk` | per hunt: links in or out; groups of walkable ground that touch it |
| `hunts.monsters_per100`, `hunts.pack_size` | density; monsters within 2 tiles of each other |
| `hunts.graph_degree` | neighbour hunts: joined by a link, or within about 8 tiles on a floor |
| `hunts.classes` | share map of the region classes under the hunts |
| `hunts.temple_distance` | distance from the nearest temple to the hunt |
| `hunts.level_band`, `hunts.level_spread`, `hunts.level_by_distance` | with monster levels only: median level, high over low, `{distance bucket: median level}` |
| `cities.count` | houses grouped into cities, 40 tiles apart at most |
| `cities.houses_per_city`, `cities.house_size`, `cities.house_size_stats`, `cities.house_floors` | house numbers |
| `cities.houses_per_street`, `cities.street_width` | entries on one street run; the narrow run at an entry |
| `cities.temple_size` | protection zone tiles round the town temple |
| `cities.depots_per_city`, `cities.counters_per_city` | items named depot or locker; counters |
| `cities.footprint`, `cities.footprint_stats` | tiles of the city box |
| `cities.first_hunt_distance` | temple to the nearest hunt tile |
| `terrain.water` | `tile_count`, `blob_size`, `blob_stats`, `edge_tiles`, `edge_piece_share`, `width`, `shallow_share`, `river_share` |
| `terrain.mountain`, `terrain.lava` | `tile_count`, `blob_size`, `blob_stats`, `edge_tiles`, `edge_piece_share` |
| `terrain.swamp` | `tile_count`, `blob_size`, `blob_stats` |
| `terrain.forest` | `trees`, `blob_size`, `blob_stats` (trees within 3 tiles join), `trees_per100` by class |
| `ids` | `{class: {families, grounds, walls, nature, edges}}`: share maps, keys are item ids or ground names; top 24 and `_rest` |

`default.json` leaves `ids` empty: the generator then takes its own ground families (`areagen_config.lua`).
Its sizes in `source` and the `tile_count` fields are 0: it was not learned.

Distances are the larger of the x and y steps, in tiles.

## continent.json (O972)

`continent.json` is `world_learn.py` run on the old base map, kept as statistics only (`source.name` `old_base_map`).
The campaign mode reads it through `world_continent.continent_knobs`: the branch share of the hunt graph, the ways into
a hunt, the land monsters a 100 tiles and the teleport share. The map itself is never in the repository.
