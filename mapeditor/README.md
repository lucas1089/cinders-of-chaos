# Our map editor (O382)

Our own build of the AGPL-3.0 map editor the owner chose in 2026-11, named **Cinders Map Editor** (O388).
Upstream repository, author and licence: `docs/CREDITS.md` (names stay there, `tools/ci/check_names.py`).
It is a Qt 6 / QML editor with its own QRhi renderer, built with CMake, vcpkg and Visual Studio 2022.

Set up like the client (`client/BASE.md`): the upstream tree is not committed.
This folder holds the pin, our patches and the tools.

| Path | What |
|---|---|
| `UPSTREAM` | The pinned upstream commit, one full sha. |
| `patches/NNNN-*.patch` | Our changes, applied in name order with `git apply` on the pinned commit. |
| `BASELINE_PATCHES` | Patches of the "before" build of the profile: the harness only. |
| `tools/check_patches.sh` | Checks every patch applies in order on a clean copy. |
| `tools/upstream.py` | Prints the upstream repository and the pin for the workflow. |
| `tools/run_profile.py` | Runs builds on a map and writes the timing table. |
| `data/1098/cinders/` | Our grounds as brushes and our palettes (generated, O514, below). |
| `tools/merge_brushes.py` | Merges that folder into the editor's own `data/1098` files. |
| `.github/workflows/mapeditor-build.yml` | Build, tests, artifacts, release for the package, optional profile. |

Pin: `2b98cb3192a74e01bb6b88b05a8ba8185c9ebfa1` (upstream HEAD of 2026-10-28, cloned 2026-11-03).

## Build

In CI: Actions > "Map editor build" > Run workflow.
It also runs on a push to `main` that changes `mapeditor/**`. Never on pull requests.

The job, on `windows-2022`:

1. Checks out upstream at `UPSTREAM` and applies `patches/*.patch` in order.
2. Clones vcpkg at the upstream manifest's `builtin-baseline` (the tag of their `scripts/build-release.ps1`).
3. Restores the vcpkg binary cache (`actions/cache`).
   Key: `vcpkg.json` and `triplets/` of the pinned tree. The baseline is inside `vcpkg.json`.
4. `cmake --preset windows-vcpkg`, then builds `package_all` and the upstream CI test targets (Release).
5. Runs the upstream CI `ctest` subset.
6. Uploads two artifacts:
   - `mapeditor-windows-x64`: the release folder (editor exe, Qt runtime, `data/`, LICENSE, NOTICE, `BUILD_INFO.txt`).
   - `mapeditor-source`: the patched source zip plus `cinders-patches/` (this README, the pin, the patches, `APPLIED.txt`).

Time: the first run builds Qt with vcpkg, about 2 to 3 hours (job limit 6 hours).
The cache keeps Qt; later runs take about 20 to 30 minutes.
Seed the cache with one run without the profile first: both profile builds would otherwise build Qt in parallel.
The Qt binary cache is about 1 to 2 GB of the repository's 10 GB cache space.

Upstream repository for the checkout, in order: the input `upstream_repo`, the repository variable
`MAPEDITOR_UPSTREAM_REPO` (Settings > Secrets and variables > Actions > Variables), else the credits entry
of the map editor (AGPL licence, GitHub source).

Local build (Windows): check out upstream at the pin, `git apply` each patch in order, then run their
`build-release.bat`. On Linux, a prebuilt Qt 6.10.3 (with qtshadertools, about 2 GB) and the
upstream CMake build work (O789); do not build Qt itself with vcpkg on the dev box (disk).

Check the patches on Linux (no build):

```
bash mapeditor/tools/check_patches.sh PATH_TO_UPSTREAM_CLONE
```

## Download with the game's sprites and map

The release of "Map editor build" has the editor alone.
To get the editor ready for our map, take `CindersOfChaos-MapEditor.zip` from a `winpkg-N` release of
the workflow "Windows package" (`.github/workflows/windows-package.yml`).
It holds no game client and no server.

Make one: Actions > "Windows package" > Run workflow.
Tick `editor_only` to build only this download: the jobs `server` and `editor`, then `publish`.
The engine, the clients and the other zips are skipped. About 25 minutes.
Without `editor_only` the full run makes it too, next to the whole game's zip.
Input `map_editor` picks ours (default) or the upstream release, as for the whole zip.

One top folder, `CindersOfChaos-MapEditor\`, with what the whole zip's `mapeditor\` holds:

- the editor exe and its updater, LICENSE, NOTICE, `source\` (the source zip), `CHANGES.txt`;
- `data\1098\` with our brushes, the game's `items.xml` and `creatures.xml`;
- `client\`: Tibia.dat, the single Tibia.spr (the editor cannot read the client's shards), Tibia.otfi, items.otb;
- `cinders\` (Tools > Lua Scripts) and `worldgen\` (File > New world);
- `world\`: the server's map, the .otbm with its spawn and house files;
- `open-map-editor.bat`, `map-editor-settings.ps1`, `README.txt`, `PACKAGE_INFO.txt`.

Extract it and run `open-map-editor.bat`. It presets the 10.98 client folder and puts the map first in "Recent maps".
Both downloads come from one script, `tools/windows/mapeditor_package.sh` (fetch, things, folder, pair, bundle).
The download's own files are in `tools/windows/mapeditor-package/`.
An edited map goes back to the server through the map master (docs/MAP_GUIDE.md "Editing the live map").

## Add a patch

1. Clone upstream, check out the pin, apply the existing patches as commits (`git am mapeditor/patches/*.patch`).
2. Make one small change. Commit it with a header like the others: area, what, why, "result identical" or what changes.
3. `git format-patch -1 --zero-commit --no-signature` and save it as `patches/NNNN-short-name.patch` (next number).
4. Run `tools/check_patches.sh`. Add a row to the table below: expected gain, measured or not.
5. A harness-only patch (timing, no behaviour) also goes into `BASELINE_PATCHES`.

Keep upstream behaviour identical except speed. Behaviour changes need the owner's yes and their own row.
Owner yes so far: English texts, the name, the updater on our releases (O388, patches 0007-0009).

## Move the pin

1. Put the new upstream sha in `UPSTREAM`.
2. Run `tools/check_patches.sh` on a fresh clone. Rebase a patch that fails (`git am -3`, fix, `format-patch` again).
3. Drop patches upstream has taken. Check the test list of the build step against their release workflow.
4. Run the workflow with `profile: true` and compare.

## Profile

Actions > "Map editor build" > Run workflow with `profile: true`.
Inputs: `profile_runs` (3), `pan_seconds` (8), `profile_backend` (opengl-mesa or d3d11-warp), `assets_ref`.

What it does:

- Builds a second editor with only `BASELINE_PATCHES` (upstream plus the harness), the "before".
- Job `profile-data` (Linux): prepares the server folder like the Windows package
  (`tools/windows/prepare_server.sh`, the map master of `world/`), keeps `items.otb`, `items.xml` and the map.
- Job `profile` (Windows): joins `things/things-1098.tar.xz.part*` into `Tibia.dat` / `Tibia.spr`,
  writes `Tibia.otfi` (`tools/windows/editor_versions.py`), puts Mesa llvmpipe `opengl32.dll` next to both exes.
- `tools/run_profile.py` starts each build in turn, `profile_runs` times per scenario:
  `--load-profile --profile-map MAP --profile-client DIR --profile-version 1098 --profile-pan S --profile-exit`.
  Scenarios: `surface` (floor 7, light and animation on) and `zoomedout` (tile size 8, floor 5 with lower floors).
- The job summary gets the table: ready time (process start to the first complete frame), peak working set,
  frames and fps while panning, frame interval avg / p50 / p95 / p99 / worst, the load stages in ms
  (QML, OTBM, palette visibility, atlas, minimap and more), the map and atlas counts.
  Logs: artifact `mapeditor-profile-logs`.

The runner has no GPU: rendering is software. Compare the two builds of one run, not absolute FPS.

The pan mode is patch 0001. Run it by hand on a Windows PC with a GPU:

```
editor.exe --load-profile --profile-map C:\maps\world.otbm --profile-client C:\client --profile-version 1098 ^
  --profile-pan 8 --profile-tile-size 16 --profile-lighting 1 --profile-animations 1 --profile-exit 2> log.txt
python -I mapeditor\tools\run_profile.py --parse log.txt
```

Options of the pan mode: `--profile-pan SECONDS`, `--profile-pan-speed TILES_PER_S` (60), `--profile-tile-size N`,
`--profile-floor Z`, `--profile-lighting 0|1`, `--profile-animations 0|1`, `--profile-lower-floors 0|1`,
`--profile-timeout SECONDS` (60). The camera moves east, then south. Every presented frame is timed.
The FPS limit of the settings is lifted for the run; the workflow sets `QSG_NO_VSYNC=1`.

## Patches

Gains are judged from the code. "Not yet measured": the CI profile run will tell.

| Patch | What | Expected gain | Measured |
|---|---|---|---|
| 0001 profile-map-pan | Pan mode for timing runs (`--profile-pan` and view options), `--profile-timeout`. Harness only. | None (measuring) | n/a |
| 0002 light-grid-ignores-animation | The light grid cache key ignores data version bumps made only by item animation phases. Before, every water or torch phase change rebuilt the CPU light grid of all visible floors and uploaded the light texture. | Large with lighting preview on and animated items on screen: no light rebuild per phase | Not yet |
| 0003 overlays-ignore-animation | Grid, wall outline, pathing and floor change overlays keep their data across animation phases (same key as 0002). | Medium: one tile scan and upload less per phase change | Not yet |
| 0004 skip-idle-effect-buffer | No per-frame effect collection, allocation and dirty buffer while no placement effect runs. | Small, every frame | Not yet |
| 0005 skip-selection-lookups | Chunk instance collection skips three hash lookups per quad when nothing is selected. Chunks are collected again on every animation phase. | Medium with many animated chunks on screen | Not yet |
| 0006 palette-lazy-alias-lookup | Item search looks up brush aliases only for rows whose name and id miss. About 40k rows per keystroke. | Medium: faster search typing in the item palette | Not yet |
| 0007 english-ui | The Polish texts in English (O388, below). | None (texts) | n/a |
| 0008 cinders-map-editor-name | The name Cinders Map Editor, the exe names, our settings key, the AGPL notice in About (below). | None (name) | n/a |
| 0009 updater-our-releases | The self-updater reads our releases; the version counts up; `update-keep.txt` (below). | None (updates) | n/a |
| 0010 classic-panel-plain-centre | Classic theme panels: flat centre instead of the tiled grain (seams every 99 px, below). | None (looks) | n/a |
| 0011 minimap-window-around-focus | The minimap bitmap is a window around the view centre on a floor wider than 8192 tiles (below). | None (fix) | n/a |
| 0012 minimap-export-formats-scale-box | File > Export Minimap writes PNG, JPG or WebP, at 1/8 to 8 pixels a tile, for one floor, a floor range or all floors, the whole floor or a box (O789, below). | None (feature) | n/a |
| 0013 ground-border-preview | A ground brush shows its ground and the border pieces the stroke would lay under the cursor, before the click (O789, below). | None (feature) | n/a |
| 0014 search-all-palettes | "Search All Palettes" in the palette panel; Find Item names the palettes of each result and opens it there (O789, below). | None (feature) | n/a |
| 0015 select-same-context-tools | Select Same, Replace Same with Current Brush, Erase Top Layer, Re-borderize Around, Borderize Selection and Capture Brush on the map's right-click menu and the Edit menu (O824, below). | None (feature) | n/a |
| 0016 quick-palettes | A Recent strip of the last 18 brushes and a row of palette groups over the palette grid; groups can be renamed (O824, below). | None (feature) | n/a |
| 0017 scenario-panel | Tools > Scenario Panel: words become an area in one undo step; generator core `editor/core/cindersscenario.h` (O824, below). | None (feature) | n/a |
| 0018 organic-brush | "Organic shape" switch of the brush size box: a click paints a noise-edged blob (O824, below). | None (feature) | n/a |
| 0019 palette-card-core | Rules of the palette groups and item cards, header-only core `editor/core/cinderspalettecard.h` (O825, below). | None (rules) | n/a |
| 0020 palette-groups-cards-toolbar | Palette toolbar (sort, kind, tag, Group, Cards), grouped cells with badges and a member picker, the hover item card (O825, below). | None (feature) | n/a |
| 0021 select-same-brush-group | Select Same > Same Brush Group in View / on Whole Floor (O825, below). | None (feature) | n/a |
| 0022 selection-tools-core | Rules of Learn from Map, Auto-complete and Auto-organize Selection, header-only core `editor/core/cindersselection.h` (O824, below). | None (rules) | n/a |
| 0023 scenario-learn-from-map | Learn from Map in the scenario panel, Tools menu and right-click menu: a profile of shares becomes a preset and a prompt word (O824, below). | None (feature) | n/a |
| 0024 auto-complete-organize-selection | Auto-complete Selection and Auto-organize Selection on the right-click and Tools menus (O824, below). | None (feature) | n/a |
| 0025 palette-stamps-scatter-core | Rules of the usage palettes, Used together with, stamps and the scatter brush, header-only cores `editor/core/cindersusage.h` and `editor/core/cindersstamps.h` (O836, below). | None (rules) | n/a |
| 0026 usage-palettes-used-together | Palette from Selection / from Map as a My Palette, the Used with strip of the current brush (O836, below). | None (feature) | n/a |
| 0027 stamps-scatter-brush | Stamps with weighted variants, random turn and mirror; the scatter brush with density and spacing (O836, below). | None (feature) | n/a |
| 0040 rule-cores-json-tiles | JSON reader / writer and the shared tile core of the rule cores: seeded noise, border and wall piece rules, ground brushes, borderize (O837, below). New files only. | None (rules) | n/a |
| 0041 auto-rules-core | Auto rules engine, `editor/core/cindersautorules.h`, JSON rule format `cinders-autorules/1` (O837, below). New file only. | None (rules) | n/a |
| 0042 wfc-core | Fill by example: wave function collapse trained on a painted area, `editor/core/cinderswfc.h` (O837, below). New file only. | None (rules) | n/a |
| 0043 colour-sketch-core | Colour sketch to map, `editor/core/cinderssketch.h` (O837, below). New file only. | None (rules) | n/a |
| 0044 map-lint-core | Map error rules of the tile and house audits (O511, O513) in C++, `editor/core/cindersmaplint.h` (O837, below). New file only. | None (rules) | n/a |
| 0045 room-furnish-core | Room furnished by a theme kit of the area planner, `editor/core/cindersfurnish.h` (O837, below). New file only. | None (rules) | n/a |
| 0046 path-brush-plan-export-core | Road brush (A*, smoothing, width 1-3, road ground) and the area plan export, `editor/core/cinderspath.h` (O837, below). New file only. | None (rules) | n/a |
| 0047 auto-rules-ui | Tools > Auto rules while painting (in the stroke's undo step), Apply auto rules to selection, Auto rule groups; the status line of the rule tools (O839, below). | None (feature) | n/a |
| 0048 fill-example-furnish-ui | Tools > Learn sample from selection, Fill selection by example, Furnish room... (O839, below). | None (feature) | n/a |
| 0049 colour-sketch-import | File > Import > Colour sketch...: a PNG becomes grounds at the cursor or the selection corner (O839, below). | None (feature) | n/a |
| 0050 map-errors-panel | Tools > Map errors: a docked or floating panel of the map audit findings for the selection or the whole map (O839, below). | None (feature) | n/a |
| 0051 road-brush-plan-export | Road brush under the brush size (width 1-3, road ground); File > Export > Export area plan... (O839, below). | None (feature) | n/a |
| 0052 full-hunt-core | Full hunt generator, `editor/core/cindershunt.h` (O845, below). New file only, on top of the scenario core of 0017. | None (rules) | n/a |
| 0053 full-hunt-panel | Scenario panel: full hunts with spawns, the word map, recipe chips, Reformulate prompt, Save to Template, monster counts, the staged animation (O845, below). | None (feature) | n/a |
| 0054 auto-brushes-core | Auto brushes from a map, `editor/core/cindersautodoodad.h` (O848, below). New file only, on top of the tile core of 0040. | None (rules) | n/a |
| 0055 auto-brushes-panel | Tools > Auto brushes: scan the selection, the floor or the map and import ground, wall and doodad brushes with their confidence (O848, below). | None (feature) | n/a |
| 0056 bulk-spawn-edit | Edit Spawns in Selection: radius of every spawn and respawn time of every creature (or one monster) at once (O849, below). | None (feature) | n/a |
| 0057 floors-above-shaded-draw-below | View > Shade floors above (0-90 %); brush option Draw on floor below with an X / Y offset (O849, below). | None (feature, off by default) | n/a |
| 0058 light-strength-overlay | View > Show light strength: a ring in the light's colour and its level on lit tiles only (O849, below). | None (feature, off by default) | n/a |
| 0059 decay-in-item-tooltip | items.xml `decayTo` and `duration` read; the item card and tooltip show the decay chain, an hourglass on palette cells (O849, below). | None (feature) | n/a |
| 0060 creature-animation-on-map | View > Animate creatures (idle frames of the dat) and Show creature names with the spawn time (O849, below). | None (feature, off by default) | n/a |
| 0061 reach-overlay | Tools > Check reach: unreached pockets, dead ends and chokepoints on the map (O850, below). | None (feature) | n/a |
| 0062 spawn-fill | Fill with spawns on a selection; View > Spawn Density Map (O850, below). | None (feature) | n/a |
| 0063 river-lake-brush | River brush and Lake tool beside the road brush (O850, below). | None (feature) | n/a |
| 0064 plateau-raise | Raise as plateau: a selection one floor up with cliff, lip and ramps (O850, below). | None (feature) | n/a |
| 0065 mirror-paint | Brush option Mirror painting (X, Y, both, turn 2, turn 4) with a centre on the map (O850, below). | None (feature) | n/a |
| 0066 smooth-edges | Smooth ground edges of a selection (O850, below). | None (feature) | n/a |
| 0067 light-fill | Light this area with a decor kit; View > Light coverage (O850, below). | None (feature) | n/a |
| 0068 thin-density | Thin decoration / Add decoration to a density (O850, below). | None (feature) | n/a |
| 0069 floor-links | Stairs to the floor above, linked teleports, a hole and its ladder (O850, below). | None (feature) | n/a |
| 0070 house-maker | Make house from selection: tiles, doors, entry, beds, rent and problems of a room (O850, below). | None (feature) | n/a |
| 0071 replace-rules | Replace and swap items: rule lists with filters on a selection or the whole map (O850, below). | None (feature) | n/a |
| 0072 map-stats | Map statistics: grounds, items, monsters, density and houses, CSV export (O850, below). | None (feature) | n/a |
| 0073 hunt-zones | Hunt zones dock: named zones by box or polygon, overlaps, counts, <map>.zones.json (O850, below). | None (feature) | n/a |
| 0074 presave-check | File > Check before saving: the map checks in one list with a verdict (O850, below). | None (feature) | n/a |
| 0075 safe-spots | Find safe spots and stuck spawns: tiles no monster of a spawn reaches, pillars, stuck spawns, camping (O850, below). | None (feature) | n/a |
| 0076 id-registry | Action and unique IDs dock: map and script uses, duplicates, unhandled ids, reserved ranges, free ids (O850, below). | None (feature) | n/a |
| 0077 map-compare | Compare with another map file: added, removed, changed and moved tiles by region (O850, below). | None (feature) | n/a |
| 0078 portal-graph | Teleports and stairs graph: broken links, one-way traps, orphan areas, hops from a temple (O850, below). | None (feature) | n/a |
| 0079 hunt-route | Plan hunt route: a loop over the spawns, minutes a loop and exp an hour (O850, below). | None (feature) | n/a |
| 0080 town-check | Check towns: temple, depot, NPCs, houses, travels and a hunt exit, a score per town (O850, below). | None (feature) | n/a |
| 0081 command-palette | Ctrl+Shift+P / View > Command palette: every action and hotkey command by English or pt-BR words (O851, below). | None (feature) | n/a |
| 0082 tools-hub | Cinders tools dock: every Cinders tool grouped, with help, hotkey and Open (O851, below). | None (feature) | n/a |
| 0083 bookmarks | Bookmarks dock and right-click Bookmark this position; Ctrl+1..9; <map>.bookmarks.json (O851, below). | None (feature) | n/a |
| 0084 map-notes | Map notes: pins with text and a colour, View > Show notes, a dock; <map>.notes.json (O851, below). | None (feature) | n/a |
| 0085 measure-ruler | Tools > Measure: straight, Manhattan and walking steps between two tiles (O851, below). | None (feature) | n/a |
| 0086 room-library | Room and area library dock: committed room chunks with a minimap preview, placed as a paste (O851, below). | None (feature) | n/a |
| 0087 learn-classes-review | Learn from Map asks Review grounds first: the class of every ground id can be changed (O851, below). | None (feature) | n/a |
| 0088 fill-empty-only | Tools > Place only on empty tiles for the generators; N tiles kept in the status line (O851, below). | None (feature) | n/a |
| 0089 editor-followups | Esc cancels the teleport B pick, hole and ladder ids checked, safe spots in Check before saving, bridges by name (O852, below). | None (feature) | n/a |
| 0090 room-save | Select > Save selection to room library: the selection as a library room next to the map, <map>.rooms/ (O853, below). | None (feature) | n/a |
| 0091 region-lock | Region locks: rectangles that refuse every edit, a dock and an overlay; <map>.locks.json (O853, below). | None (feature) | n/a |
| 0092 show-only | View > Show only: the map drawn with some kinds of things only, with presets (O853, below). | None (feature) | n/a |
| 0093 fill-enclosed | Tools > Fill enclosed area / Select enclosed area at the hovered tile (O853, below). | None (feature) | n/a |
| 0094 variety-pass | Select > Variety pass: a seeded share of grounds and decoration swapped for other variants of their brush (O853, below). | None (feature) | n/a |
| 0095 wall-fix | Select > Fix walls in selection: wall pieces laid again from the wall brushes (O853, below). | None (feature) | n/a |
| 0096 new-world | File > New world: a whole world (continents, cities, houses, sewers, hunts) from the world generator in one dialog (O856, below). | None (feature) | n/a |
| 0097 new-world-followups | New world passes `--items-xml` and `--client-pair`; Cancel stops the whole process tree (O861, below). | None (feature) | n/a |
| 0098 lock-followups | Region locks also hold against undo and redo, borders at a lock's edge are made again, house entries on a locked tile are refused (O861). | None (feature) | n/a |
| 0099 show-only-minimap | View > Show only also filters the minimap (O861). | None (feature) | n/a |
| 0100 wall-fix-joins | Select > Fix walls and doors: joins of related wall brushes, doors and poles; doors out of line turned after a confirm (O861). | None (feature) | n/a |
| 0101 generate-here | File > Generate here: an area planner hunt compiled for the selection's box and imported there (O861). | None (feature) | n/a |
| 0109 ui-polish | Spacing on the 4 px grid, one warning amber, quiet confidence text, window titles without the menu ellipsis, sentence case in our docks and dialogs (below, UI polish). | None (look) | n/a |
| 0110 qml-load-fixes | New world and the scenario panel load in Qt 6.4: no `opened` property over Popup's FINAL one, no `onTextEdited` on a DmeTextField, no `checkable` on a DmeButton (below, UI polish). | None (fix) | n/a |
| 0111 concept-core | `editor/core/cindersconcept.h`: a concept learned from a selection (shares, no position), its JSON file and noise-driven variations bordered by our border rule (O881, below). | None (feature) | n/a |
| 0112 concept-ui | Right-click "Save concept...", the scenario panel's Generate 4x on worker threads and the floating V1..Vn / Confirm / +4 / x bar (O881, below). | None (feature) | n/a |
| 0120 context-menu | The short right-click menu of the map: tile header, gear, Visible items, entries by context from one registry, EN / pt-BR (O882, below). | None (feature) | n/a |
| 0121 magic-wand | Magic wand here (W): the connected area of the same ground selected (O882). | None (feature) | n/a |
| 0122 wfc-hole-fill | WFC auto-complete on selection: the empty tiles filled from the ring, pink preview, Confirm / Variation / Cancel (O882). | None (feature) | n/a |
| 0123 artisanal-borders | Beautiful, Beautify and Mountain artisanal borders of the selection (O882). | None (feature) | n/a |
| 0124 auto-organize-panel | The Auto-organize selection panel: patterns, alignment pad, walkable trail, options (O882). | None (feature) | n/a |
| 0125 concept-short-menu | "Save concept..." of O881 on the short right-click menu of 0120 (selection group, after Auto-organize; the command `cinders_concept_save`), the same request as the full menu (O881 + O882). | None (feature) | n/a |
| 0170 join-edges-core | Core of Join neighbours: roads, rivers and grounds of the ring round a new area paired, routed in and feathered (O884). | None (feature) | n/a |
| 0171 layer-regen-core | Core of Regenerate checked: a new run's ground, mountain, tunnels, stairs or spawns taken over the old run (O884). | None (feature) | n/a |
| 0172 auto-analyze-core | Core of Auto-analyze map: clusters of creatures as hunt zone proposals with a level band (O884). | None (feature) | n/a |
| 0173 hunt-extract-core | Core of the hunt extractor: a hunt zone as a template file (O884). | None (feature) | n/a |
| 0174 hangables-core | Core of Hang wall pieces: a decor kit's hangables spaced along each wall run (O884). | None (feature) | n/a |
| 0175 hint-chips-core | Core of the hint chips, EN and pt-BR (O884). | None (feature) | n/a |
| 0176 live-monsters-core | Core of the live monsters of the in-game preview (O884). | None (feature) | n/a |
| 0177 polish-core | Core of the preset icons and store, the Original toggle and the done sound (O884). | None (feature) | n/a |
| 0178 border-design-core | Core of the Border Design grid with Inverted and the New Ground / New Wall forms (O884). | None (feature) | n/a |
| 0179 cave-options-core | Core of the Cave hunt dialog over the script pack's noise cave (O884). | None (feature) | n/a |
| 0180 item-names-pt-core | Core of the pt-BR item names: a small table of its own (O884). | None (feature) | n/a |
| 0181 zone-generate-core | Core of Generate in hunt zone: a zone or polygon as the generators' mask, its grid by progress (O884). | None (feature) | n/a |
| 0182 batch-cd-tools | The map view side of 0170-0181 (mapview_cindersmore.cpp) (O884). | None (feature) | n/a |
| 0183 batch-cd-menus | Tools menu entries, status bar hint chips and pt-BR item names (O884). | None (feature) | n/a |
| 0184 cave-border-dialogs | The Cave hunt and New Ground / New Wall dialogs (O884). | None (feature) | n/a |
| 0185 batch-cd-hooks | Map view hooks of the O884 follow-up: Join neighbours, Regenerate checked for the cave and Generate here, the progress grid, the done sound, live monsters in the in-game preview (O884). | None (feature) | n/a |
| 0186 batch-cd-panels | The ticks, buttons and menu entries of the O884 follow-up (O884). | None (feature) | n/a |
| 0187 walls-borders-review | The map view side of the walls and borders review: seam shores, the whole seam bordered, windows, the cave mask and its borders (O884). | None (feature) | n/a |
| 0188 variants-tilecard-core | Cores of the variations picker and the tile card: seeds, keys, texts, outline, floor maps, chips; container card, item labels, selection size (O902). | None (feature) | n/a |
| 0189 scenario-variations | Generate 1x-4x in the scenario panel and the full hunt, the floating V1-Vn bar, floor tabs with 20 x 20 maps, prompt chips, Beautiful borders on the last area (O902). | None (feature) | n/a |
| 0190 tile-card-labels | The tile card on hover, item labels with counts and the selection size on the map; items.xml containerSize read (O902). | None (feature) | n/a |
| 0191 wand-area-core | Core of the brush wand: the key of a tile (wall brush, else ground brush), the 4-neighbour flood, Area % nearest first, add / remove, texts (O913). | None (feature) | n/a |
| 0192 brush-replace-core | Core of Replace items: From scan with tile counts, To search with piece counts, the wall plan with aligned pieces and kept doors, the ground plan with borders and seeded variants, lock counts, texts (O913). | None (feature) | n/a |
| 0193 before-after-core | Core of Before / After: the box, snapshots, the changed tile count by the map compare core, the comparison line, texts (O913). | None (feature) | n/a |
| 0194 brush-wand-ui | The brush wand tool (Alt+W), Area % by Alt+scroll, Ctrl to add or remove, its right-click entry and options (O913). | None (feature) | n/a |
| 0195 replace-items-dialog | The Replace items dialog (Alt+R), its right-click entry and menu action, one undo step (O913). | None (feature) | n/a |
| 0196 before-after-view | The Before / After window, the snapshot, its right-click entries and the View menu action (O913). | None (feature) | n/a |
| 0199 map-search-core | Core of the Map search dock: the input of each kind parsed, text without case or accents, items in containers at any depth, teleport destinations by tile, box or off the map, selection limit, cancel and progress, one order of results, labels and the export file in English and pt-BR (O933). | None (feature) | n/a |
| 0200 map-search-dock | The Map search dock (Search > Map search..., Ctrl+Alt+F): kind picker, whole map or selection, a worker thread with progress and Cancel, double-click to go to the tile and select it, Export to a text file (O933). | None (feature) | n/a |
| 0205 audit-fix-core | Core of the audit fixes: PZ monsters, items with no look, islands no one reaches, leftovers, teleports to nowhere; the fix plan with locked tiles counted, texts (O934). 0199-0204 are kept for the Map search patches. | None (feature) | n/a |
| 0206 paint-mask-core | Core of the paint mask: the mask copied from the selection, the floor above, refusals per stroke, overlay colours, texts (O934). | None (feature) | n/a |
| 0207 audit-fix-panel | The audit rows in the Map errors panel, Fix / Select per row, Fix all per kind, one undo step, counts before and after (O934). | None (feature) | n/a |
| 0208 paint-mask | Paint mask (Shift+M) and its floor above entry, the edit guard shared with the region locks, overlay and status bar line (O934). | None (feature) | n/a |
| 0240 view-polish-core | Core of View polish: wind sway (which items, the offset of a cell), ground particles (families, spawner with a cap and a seed), the creation effect themes, the frame time clock, the words; the View > View polish menu rows (O939). | None (feature) | n/a |
| 0241 view-polish | View > View polish: Wind sway, Ground particles, Frame time overlay and the settings panel (strength, density, creation effect theme). All off by default, visual only (O939). | Small with the options off; sway rebuilds the chunks with trees about 8 times a second while on | n/a |
| 0220 town-builders-core | Core of the Town builder: walled capital, open trade town, street grid, depot, temple, shop and house district for a box, every walkable tile reached, deterministic by seed, refusals in English and pt-BR (O937). | None (feature) | n/a |
| 0221 dungeon-styles-core | Core of Dungeon styles: BSP rooms, maze with a treasure room, cellular ruins, Voronoi chambers, drunkard-walk catacombs, hybrid rooms and caves, a keep mask, stairs by the area planner's rule, every walkable tile reached (O937). | None (feature) | n/a |
| 0222 town-dungeon-dialog | Tools > Generate > Town builder... and Dungeon styles...: one dialog, a coloured preview, Build in one undo step, real houses, lockers with depot ids, PZ flags, notes (O937). | None (feature) | n/a |
| 0230 spawn-group-core | Core of Group nearby spawns: the spawns of a selection covered again by the fewest spawns of radius up to 12, creatures and respawn times kept, locks respected, before / after; the auto first spawn rule (O938). | None (feature) | n/a |
| 0231 creature-edit-core | Core of the creature editor: checks, the sorted list, creatures.xml written and read with addons and mount, the sprite indexes of the preview (O938). | None (feature) | n/a |
| 0232 paste-border-core | Core of Borderize on paste and Borderize visible area: the pasted tiles and their ring, the view's box with a limit (O938). | None (feature) | n/a |
| 0233 floor-swap-core | Core of Swap floors: the two floors, the columns with locked and empty ones left out, spawns that leave creatures behind, the swap (O938). | None (feature) | n/a |
| 0234 doodad-grid-core | Core of the auto brush grid: rows of a scan, sorting, weights in place, accept / reject, the accepted keys (O938). | None (feature) | n/a |
| 0235 spawn-group-ui | Tools > Hunts > Group nearby spawns... and the Auto first spawn toggle of the creature brush (O938). | None (feature) | n/a |
| 0236 creature-editor | Tools > Hunts > Creature editor...: a palette creature with colours, addons and mount, a live preview, Add to palette and Export creatures.xml; CreatureStore keeps lookaddons and lookmount (O938). | None (feature) | n/a |
| 0237 paste-border-floor-swap | Tools > Brushes > Borderize on paste (default on) and Borderize visible area; Tools > Selection > Swap floors... (O938). | None (feature) | n/a |
| 0238 auto-brush-grid | Tools > Learn and auto > Auto brush grid...: the auto brush proposals of 0055 as a sortable table, accept / reject, weights in place, import of the accepted rows (O938). | None (feature) | n/a |
| 0210 notes-board-core | Core of the notes board: status (to do / in progress / done), colour tags with names, author, created / updated times, a status history, an area box, the card moves of a drag, filters, notes file version 2 that old editors still read, texts in English and pt-BR (O936). | None (feature) | n/a |
| 0211 notes-board-dock | The Notes dock as a board of three columns (drag a card between them), filters, an author field, the area box of a note from the selection, "Show boxes on the map", a double-click goes to the note (O936). | None (feature) | n/a |
| 0212 special-items-core | Core of the special item highlight: the rules list (ids and ranges, a colour, a label), its errors by line, the default list from the loaded items, the colour table, the id labels, the minimap dots (O936). | None (feature) | n/a |
| 0213 special-items-overlay | View > Overlays > "Highlight special items", "Special items list..." and "Show action and unique ids" (U): tinted outlines on the map, dots on the minimap, A: / U: labels (O936). | None (feature) | n/a |
| 0214 project-bundle-core | Core of the project bundle: bundle.json, the brushes that differ from stock, clean names, the import plan (add, rename, skip, same) and its report in English and pt-BR (O936). | None (feature) | n/a |
| 0215 project-bundle-dialog | File > Export / Import > "Export project bundle..." and "Import project bundle...": brushes, palettes, stamps, concepts, rooms and hunt templates in one folder, the plan shown before the import (O936). | None (feature) | n/a |
| 0216 workspace-layout-core | Core of the workspace: quick bar pins and layout presets (Compact, Complete, the user's own), capture and apply of the dock prefs, JSON readers that clean every value (O936). | None (feature) | n/a |
| 0217 workspace-pins-layouts | "Pin to quick bar" in the palette's item menu and the Pinned strip of the quick bars; View > Workspace with the presets, "Save layout as..." and "Delete layout" (O936). | None (feature) | n/a |
| 0250 coop-core | Core of live co-op mapping: framed binary protocol with a version and size limits, the salted password challenge, the host's order of edits, conflicts by the hash of the tile before, read-only and lock refusals, presence, chat, history, texts (O940). | None (feature) | n/a |
| 0251 coop-live | File > Co-op: host or join over TCP, the map sent in chunks, own undo steps to the host, the others' edits written in order, cursors with name tags and chat bubbles, the co-op panel, own locks, the last editor in the tile card (O940). | None (feature) | n/a |
| 0260 quest-lore-core | Core of Quest and lore: prompt words in English and pt-BR, nine tones of our own word tables, 3-5 steps (kill, collect, reach, talk) from the area's monsters, items, NPCs and walkable spots, lore text, sign and book places, map notes, the quest skeleton Lua in the main quest step shape, all from a seed (O941). | None (feature) | n/a |
| 0261 quest-lore-dialog | Tools > Hunts > "Quest and lore...": the area (selection or a hunt zone), prompt, seed and options, a preview with marks and the Lua, Build writes `<map>.quests/<key>.lua` and lays the sign, the book and the notes in one undo step (O941). | None (feature) | n/a |
| 0280 left-items-core | Cores of the left items of O825, O836 and O839, no Qt: `cinderslintfix.h` (a fix per tile rule of the map lint, or the reason none is safe), `cindersplanstrokes.h` (roads and rivers clipped to the export region), `cinderspaltags.h` (user tags of palette items, the reorder move), `cindersstamppeek.h` (the next stamp of the stamp brush). | None (new headers) | n/a |
| 0281 map-errors-lint-fix | Map errors: a Fix button on the rows of the tile rules with a fix, Fix all of a code, one undo step, locked tiles refused and counted (O839). | None (feature) | n/a |
| 0282 plan-export-rivers | The river brush keeps the rivers it lays; File > Export area plan writes them as the plan's water rivers beside the roads (O839). | None (feature) | n/a |
| 0283 context-menu-rule-tools | The rule tools on the short right-click menu: auto rules, learn sample, fill by example, furnish room, map errors (O839). | None (feature) | n/a |
| 0284 stamp-preview | The stamp brush shows the next stamp under the cursor with the click's seed (O836). | None (feature) | n/a |
| 0285 palette-tags-reorder-doodad-cards | User tags of palette items, drag to reorder My Palettes, card and badges on the Doodad grid (O825). | None (feature) | n/a |
| 0290 generate-mountain-core | Core of Generate with mountain: a scenario or full hunt result lifted one floor onto a mountain by the 0146 core, houses kept on the ground, floors above moved up, spawns moved with their tiles (O955). | None (new header) | n/a |
| 0291 hunt-test-core | Core of Test hunt in preview: entrance, reach (0061), spawn density, a route and exp an hour (0079), stuck spawns and safe spots (0075), report lines in English and pt-BR (O955). | None (new header) | n/a |
| 0292 border-paint-core | Core of Design borders without ground: the Border Design pieces (0178) round a region, outer, inner (inverted slots) or both, weighted variants by position, replace of earlier pieces (O955). | None (new header) | n/a |
| 0293 generate-mountain | The scenario panel's "With mountain" box, Ctrl held on Generate, Tools > Generate > Generate with mountain; the lifted result in the same undo step (O955). | None (feature) | n/a |
| 0294 hunt-test-preview | "Test" on the V1..Vn bar and Tools > Hunts > Test hunt in preview: report, marks and a walking marker over the preview, nothing written (O955). | None (feature) | n/a |
| 0295 border-paint | Tools > Brushes > Design borders without ground, Shift+B: the Border Design grid in a paint mode, side, replace, Lay on selection, one undo step (O955). | None (feature) | n/a |
| 0340 ai-helpers-core | Core of the optional AI helpers, no Qt and no network: requests of plain text, the key masked, HTTP errors, answers held to the word table, a plan set to the box and its refusals, the validator's output, sign and book texts, region names (O960). | None (new header) | n/a |
| 0341 ai-helpers | Tools > Settings > "AI helpers..." (key, model name, timeout in the user's own settings, off by default), Reformulate prompt / Plan from text / Name regions with AI, "Reformulate (AI)" in the scenario panel, Generate here takes a checked plan (O960). | None (feature) | n/a |
| 0342 quest-lore-ai-texts | Quest and lore: "AI texts" puts pt-BR (and English) sign and book texts in the preview (O960). | None (feature) | n/a |
| 0343 qml-hover-and-flow-fixes | Our checkboxes answer `hovered` (the tooltips of the brush size box gave "hovered is not defined" in the profile log of 2026-12-10); the turn label of the room library no longer anchors inside its Flow. | None (fix) | n/a |
| 0344 qml-load-fixes | Found by running the Windows build under Wine (2026-12-10): `DmeButton` answers `hoverEnabled` / `hovered` (the variant bar of 0294 set `hoverEnabled` and no map could load: "Could not load the editor interface"); the Batch I dialog property `result` renamed `pageResult` (FINAL in Qt); the cave dialog without `leftPadding`; EditorScene proxies `openMode()` / `openStairs()` (New Ground, New Wall, Design borders, Floor links); blueprint cells with empty `items`; Flow anchors in the scenario dialog and brush size box; the AI plan buttons wrap; submenus as wide as their longest label in every theme; wind brush title and buttons (EN / pt-BR in `cinderswindmark.h`). | None (fix) | n/a |
| 0345 profile-pan-window | The pan harness of 0001 finds the window through the map view when the root object is not the window (every pan run of the profile ended "exit 3" right after "Map ready" on the runner, 2026-12-10), and records `pan_no_window` / `pan_no_view`. In BASELINE_PATCHES too. | None (harness) | n/a |
| 0346 profile-pan-hook | `--profile-pan N` logged no `map_pan_complete` (Wine test, 2026-12-10): the hook of `initialViewReady` looked for the map view under the root object, the Main.qml shell, not the editor window its Loader makes. The view is asked of the editor scene (`profileMapView()` in Main.qml), then searched under the root and every window; `profile_hook_no_view` when none. The readiness timeout no longer ends a pan that has begun. In BASELINE_PATCHES too. | None (harness) | n/a |
| 0347 wine-test-fixes | Found by the Wine test of the Windows build on our full map (2026-12-10). A map opens on the first town's temple, else on the tile nearest the middle of a floor that holds tiles (it opened at 24342,23908,7, empty); a remembered view is kept only with tiles under it. A map just read is clean: the `mapChanged` of the async load no longer marks it dirty (`map.otbm *`, a save question on close, autosave of the whole map). The cave dialog's checkboxes are the themed `DmeCheckBox` (white boxes before); "NPCs too" and "Also single items" of Batch I toggle. Dialogs get `fitWidth` / `fitHeight` from `DmeDialog`; the cave and Batch I dialogs (Map health, Load spawn file) stay inside the window and scroll. The editor window opens at 1400 x 900, held inside the screen. Map health runs on a worker thread with its step, a bar and Cancel (the same score; about 30 s of a frozen window before; the status line goes to the GUI thread, animation ticks skip a frame while it holds the map). The hidden Tile Map Generator entry no longer leaves an empty row in Tools > Generate. Quit: no restore point on the save of Quit (it wrote the whole map again while the process waited), `Qt.quit()` after the editor window closes, the health worker joined when the view goes. | None (fix) | n/a |
| 0348 wine-test-fixes-2 | Found by the Wine test of main 9162e858c (2026-12-11). Ctrl+Q is Exit by default: the unsaved prompt, then the app quits (it was Close map, which left the welcome screen; Close map moves to Ctrl+F4, a binding the user saved is kept), and the Exit key quits from the welcome screen too. The start view: the first town is the lowest town id; the start tile is centred by the rule of Go To on a view size of at least 0 and kept in the middle while the window is laid out (the view had a negative width at the load, so the temple of Mirewake opened 19 tiles left of the view), until anything else moves the view. Go To fills in the tile in the middle of the view (it read the top-left corner). Cave hunt: Destination x / y / z on its own line under the grid, wrapping when narrow; the dialog is 680 wide and its grid takes two columns in a narrower window. Tools > Generate > "Generate with mountain" lines up with its neighbours (a mark after the label shows it is on, no check box room). Startup crash under Wine (3 of 8 starts, a fault in a system library right after `render_driver`): no thread of ours starts there, not fixed. | None (fix) | n/a |
| 0349 generate-with-mountain-proxy | Found by the Wine test of 0348: Tools > Generate > "Generate with mountain" did nothing (`Cannot assign to non-existent property "withMountain"`): the menu sets it on the scenario panel's proxy in `EditorScene.qml`, while 0293 put it only on the lazily loaded panel. The proxy now has `withMountain`, kept in the panel's own Settings (category `cindersScenario`): pushed into the panel when it loads or the menu changes it, taken back when the panel's box changes it, so the menu's mark and the box agree. The cave hunt dialog is as tall as its content (at most 640 and the window), no empty area under Generate / Close. | None (fix) | n/a |
| 0350 cinders-ui-theme | Cinders UI (O967): the editor in the game client's style, the default style. See "Editor in the client's style (UI revamp)". | None (look) | n/a |
| 0351 cinders-ui-theme-gaps | Cinders UI follow-up (Wine test of 0349-0350): the fluent palette, Preferences, Find Item, stock progress bar and tooltip, Map Properties button order, scenario word chips in Cinders UI; Esc closes Preferences in every style; the palette's Recent / Pinned rows, the toolbar's view buttons and the status bar's Floor / Zoom no longer overlap. See "Editor in the client's style (UI revamp)". | None (look) | n/a |
| 0310 landmark-core | Core of the landmark structures, no Qt: `cinderslandmark.h`, twelve named buildings with size, seed, door side, theme, wall set, props, torches, stairs and ruin share; every walkable tile reached from the main door (O957). | None (new header) | n/a |
| 0311 blueprint-core | Core of the building blueprints, no Qt: `cindersblueprint.h`, JSON beside the map, validation, quarter turns, the built-in layouts as blueprints, a library put into a town plan (O957). | None (new header) | n/a |
| 0312 landmark-blueprint-ui | Tools > Generate > "Landmark structure..." (the town builder dialog's Landmark page) and "Building blueprints..." (a grid editor); the town builder reads `<map>.blueprints/` (O957). | None (feature) | n/a |

All forty-one apply on the pin (`check_patches.sh`, and `patch -p1 --fuzz=0` in order on an export of the pin,
2026-12-02). 0040-0046 (O837) add new header files only and change no editor file. 0047-0051 (O839) wire them into
the menus and the palette bar, so they come after 0046 in the order. 0015-0021 compiled on Windows and passed the upstream `ctest` subset in `mapeditor-build.yml` run
46683079787 (main 6df4c53, O824, O825, below). 0022-0027 and 0047-0051 still need a `mapeditor-build.yml` run.
CI builds them on Windows. 0001-0014 were also built on Linux (Qt 6.10.3, gcc, O789) and passed
the upstream CI `ctest` subset plus `ground_border_priority`, `map_item_locations`, `map_goto_render` and
`advanced_brush_qml` (all QML tests) under Xvfb.

## English and the name (O388)

Owner request 2026-11-03: "translate the whole map editor to English. Rename it to Cinders Map Editor."

Upstream is English except one area, which was Polish (not Portuguese). Found by a search of every string literal of
`editor/` and `libs/` (Polish letters, then every word missing from an English word list), patch 0007:

- the procedural brush bar (`ProceduralBrushBar.qml`): 31 texts, buttons, tooltips, the status line, the options;
- the procedural library dialog (`GenerationLibraryDialog.qml`): 35 texts, its status messages, the structure tab;
- the pattern errors of `proceduralgeneration.cpp` (7) and `mapview_generation.cpp` (3), the style suffix
  " · revised" of `generationlibrary.cpp`;
- the UI colorize presets (`uitheme.cpp`: Classic, Green, Red, Purple, Gold, Turquoise, Graphite);
- Tools > "Procedural brush…", the AI assistant example, the default custom generator profile name ("My cave");
- `docs/custom-map-generator.md`, shipped in the program folder's `docs/`, translated whole.

Everything else the user sees was English already: menus, dialogs, status bar, Lua script runner, weather preview,
path builder, palettes, tilesets and brush names (`data/`). Comments in Polish stay.

Patch 0008, the name:

| What | Before | Ours |
|---|---|---|
| Programs | upstream names | `CindersMapEditor.exe`, `CindersMapEditorUpdater.exe` (CMake `OUTPUT_NAME`; the release package script and its test follow) |
| Settings (QSettings) | the upstream organisation and application | `Cinders` / `CindersMapEditor`: `HKCU\Software\Cinders\CindersMapEditor`, its own app data folder |
| Titles | upstream name | "Cinders Map Editor": main window, start window, error dialog, in-game preview, updater |
| About | upstream name, link, sponsor | our name, version, the upstream link kept, "Based on ... by its authors, GNU AGPL-3.0", "Modified by Cinders of Chaos since 2026-11", where the source is |
| Windows version resource | icon only | product name, company, licence line, source line |
| Map stamp | "Saved with" + upstream name | "Saved with Cinders Map Editor" (the old stamp is replaced on save like the others) |

The release folder keeps LICENSE, NOTICE and the upstream README. The settings start empty once (new key); the
package presets them (`map-editor-settings.ps1`, key from `tools/windows/editor_release.py settings-key`: ours first,
then the upstream names).

## Self-updater (O388)

Owner 2026-11-03: keep the updater and its button, but update from our releases. Patch 0009:

- It reads `update-manifest.json` (upstream format: `schemaVersion` 1, `version`, `downloadUrl`, `sha256`, `size`,
  `releasePageUrl`, `notes`) of the release `mapeditor-latest` of `DME_RELEASE_REPOSITORY` (CMake, default
  `lucas1089/cinders-of-chaos`; the workflow passes `github.repository`). Unauthenticated GitHub API: the repository
  must stay public, 60 checks an hour per IP.
- The zip must be a `*-windows-x64.zip` under `github.com/<repo>/releases/download/`. Size and SHA-256 are checked
  before the install (as upstream), and again by the updater program.
- Version: upstream version + `DME_BUILD_NUMBER` (the run number): `1.1.43.57`. Newer run, newer version.
- The updater unpacks the zip and copies its files over the program folder; it removes nothing. Files listed in
  `update-keep.txt` of the program folder are never overwritten. The package lists `data/1098/creatures.xml` and
  `data/1098/items.xml` there (the game's lists). Folders the package adds (`client`, `cinders`, `inbox`, `source`)
  are not in the zip, so they stay.

The release job writes the manifest into each `mapeditor-<short>` release and copies it to the rolling release
`mapeditor-latest`, unless that names a newer version (a re-run of an old run). The pruning of old releases never
removes the one `mapeditor-latest` names.

## Brushes of our grounds (O514)

Owner request 2026-11-12: the editor should border our 12 pack grounds by itself.

The editor reads one `data/1098/brushes.json` and one `tilesets.json` (JSON). It has no include for a second file, so
there is no patch: `tools/merge_brushes.py DATA_DIR` merges our entries into those two files.

- `server/tools/gen_editor_brushes.py` writes `data/1098/cinders/cinders_brushes.json` and `cinders_tilesets.json` from
  `server/data/items/art_items.csv` and the planner's z orders (`--check` in CI; a change of the pack items needs a new run).
- Brushes `cinders <ground name>` with one `outer` border set each (`cinders_<ground>`, 12 pieces), palettes `Cinders`
  (terrain), `Cinders objects` and `Cinders border pieces` (RAW). Shores are palette only (19 pieces, not the editor's 12 slots).
- The sky (O857 follow-up): brushes of the five ruined heaven floors (their lips over every lower ground), the open sky void
  and the nine heaven floors; over the open sky and the kit void each floor lays its void lip of pair 107. Palettes
  `Cinders ruined heaven`, `Cinders heaven` (terrain) and their objects, border pieces and `Cinders sky void lips` (RAW).
  Test: brush "cinders ruined heaven open sky" as a field, "cinders ruined heaven cracked sky marble" on it; the lip must hang
  on the void tiles round the marble.
- The merge keeps every stock entry, replaces our own on a second run, and refuses a ground that names an id a stock ground
  owns. `.github/workflows/mapeditor-build.yml` runs it on the release folder of the patched build, so the zip of the
  self-updater carries it; the fragment and the tool go into `cinders-patches/` of the source zip. `windows-package.yml` runs
  it again on the unpacked editor (idempotent; also for the upstream fallback).
- Piece mapping, z orders and the proof: `server/README.md` "Editor brushes (O514)". Docs for the owner: `docs/MAP_GUIDE.md`
  "Pack items in the map editor".
- Checks: `server/tools/gen_editor_brushes_test.py`, `tools/merge_brushes_test.py`, `tools/ci/check_editor_palette.py`.
- Not verified in the running editor. Test: open the editor, palette `Cinders`, brush "cinders thick lush grass", paint a
  patch on stock grass, then "cinders loam" next to it; the border pieces must appear on the lower tiles.
- On a move of the pin: re-read `brushstore.cpp` (schema, slot order, `getBrushTo`) and `terrainborderalignment.h`; the test
  holds the rule as `editor_pieces`.

## Brush from a painted sample (O741)

A new tile pack gets its brush from a small map the owner paints, not from a hand list.

- Paint the new ground on any other ground in a sample map: a plus or a notched blob (inner corners), a 1-wide corridor,
  single tiles. Lay its border pieces by hand on the lower tiles around it. Save as OTBM.
- `python3 -I server/tools/brush_from_sample.py SAMPLE.otbm --ground ID --key SHORT --z 3400` finds which item is
  which of the 12 pieces. It reads all 256 neighbour patterns, by our rule (`ChaosAreaGenCore.borderPieces`) and the
  editor's. It prints each piece with its votes, then gaps and conflicts with positions.
- With no gap and no conflict it prints the brush JSON (format of `gen_editor_brushes.py`) and 13 `art_items.csv` rows.
  `--json OUT` writes the JSON. `--write` appends the rows to `server/data/items/art_items.csv`; nothing else writes it.
- Then add the ground's z order to `EDITOR_Z` of `gen_editor_brushes.py` and run it. The merge step stays the same.
- Test: `server/tools/brush_from_sample_test.py` (synthetic samples). Not run on a real painted sample yet.

## Panel seams and minimap (O586)

Owner 2026-11-16, two screenshots: vertical seams over the palette and the top bar, and a black Minimap window.
Found by reading the pinned code; **not run**: there is no Qt and no editor on the dev box. Check on the next build.

**Seams, patch 0010.** The default theme is `classic` (`core/uitheme.cpp`, key `ui/style`). Its panels are
`qml/themes/classic/controls/ClassicPanel.qml`: a `BorderImage` of `ui/panel_flat.png` (68 x 68: a 1 px bevel,
dark on the left and top, light on the right and bottom, around a 66 px grain) with border 1 and
`horizontalTileMode` / `verticalTileMode` Repeat. The screenshots are at 150% scale: 66 px x 1.5 = 99 px, the
spacing of the seams, and the seam pixels (39, then 60) are the dark bevel column of the image (38 to 43).
The top bar, the palette and the minimap window all use it through `DmePanel`. Why only the vertical joins show
is not clear from the code. The fix does not tile: Stretch slices for the 1 px bevel and a flat rectangle for
the centre (the grain averages 71 of 255; times `Backend.uiTheme.tint` like `UiTheme::texture`; the Windows
classic style keeps its own flat texture). The grain of the panels is gone. Other tiled frames (dialog
background `popupwindow.png`, menus, the Tibia-UI theme) were not in the screenshots and are not touched; if
the same seams show there, the same cure applies.

**Minimap, patch 0011.** `MapMinimapService::rebuild` (`editor/map/mapservices.cpp`) builds one Indexed8 bitmap
of the floor, from the smallest tile x and y, and cuts it at 8192 x 8192. Floor 7 of our map holds the base
world (x about 31700 to 34500) and hunt areas on the same floor (`areagen_config.lua` origins from x 14400), a
span of about 20000 tiles. The bitmap started at the hunt areas and ended near x 22591; the base world was
outside it. `MinimapView::paint` (`editor/map/minimapview.cpp`) then drew only its dark fill and the white view
rectangle, which is what the screenshot shows (the rectangle is drawn after the `img.isNull()` return, so the
bitmap existed). The fix: the bitmap is a window of at most 8192 tiles around the focus tile (the view centre;
the centre tile of the town and preview minimaps), rebuilt when the focus comes within 512 tiles of a side that
has more map behind it. A floor of 8192 tiles or less behaves as before. A tile edited outside the window but
inside the floor is skipped.
What was read and ruled out: patches 0001-0006 do not touch the minimap (no patch mentions it); the colour
path is sound for our client files (`datattributes.h`: for client 1010 and up the wire code 29 of our dat is the
minimap colour, `datreader.cpp` reads its u16; `colorIndexForTile` takes the top item with a colour); the
bitmap is rebuilt on every `setDat` / `setOtb` / `setOtbm`. If the minimap is still black after the fix, the
next suspect is a floor-7 tile whose items carry no minimap colour: open the item properties of a grass tile
("Minimap color" row).
Test: open the map, press M, the window must show the world around the view; pan 600 tiles east, the window
follows; go to a hunt area at x 14400, the window rebuilds there (one pause, the "minimap" stage of the load profile).

## Features of another editor (O789)

The owner asked for the useful features another open editor shows. No code, text or art of it was used; each
feature was written from the description only. What ours had at the pin and what was added:

| Feature | State | Where |
|---|---|---|
| Live autoborder preview | Added, 0013 | `MapView::renderCollectGhostInstances` (`editor/map/mapview_render.cpp`) |
| Walk preview in the editor | Had it | In-game preview: `editor/preview/ingamepreviewcontroller.cpp`, WASD / arrows, collisions, floor changes |
| Minimap export to PNG / JPG / WebP | Added, 0012 | `MapView::exportMinimapImage` (`editor/map/mapview_edit.cpp`), `ExportMinimapDialog.qml` |
| GPU light preview | Had it | `editor/map/lightfield.h` (dat light level and colour), Lighting button of the in-game preview: brightness 0-255, ambient colour |
| Search all palettes, item finder | Search all added, 0014; the finder had it | `PalettePanel.qml`, `TilesetStore::locationsForItem`, `FindItemDialog.qml` |
| Lua automation, noise, script dialogs | Noise added to our script pack; dialogs skipped | `server/tools/editor_scripts/noise_terrain.lua` and `cinders_noise.lua` (below) |

Skipped: script dialogs and live map reads from scripts. The Lua engine (`luascriptengine.cpp`, Lua 5.1) gives
a script `dme.setGround / addItem / clearTile / getTile / log` and parameters from the Scripts panel; a dialog that a
script builds needs a new engine API and a QML host for it, a bigger change than a patch here. The parameters
of the Scripts panel (`CINDERS_PARAMS`) cover what our scripts ask.

**Minimap export, patch 0012.** File > Export Minimap. Choose the file and the format (WebP shows only when the
Qt image plugin is there: the patch adds `qtimageformats[webp]` and the `jpeg` feature of `qtbase` to
`vcpkg.json` and keeps `qjpeg` / `qwebp` in the deployed plugins, so the first CI run after it builds Qt again,
about 2 to 3 hours). Floors: all, the ground floor (7), current, one floor, a range ("Floor Range") or
the selected tiles; several floors write one file per floor, `NAME_Z.EXT`. Scale: 1/8, 1/4, 1/2, 1, 2, 4 or 8 pixels a tile. "Only the box": X / Y
to X / Y in tiles, or "From selection". Without a box the image covers the floor's tiles. JPG and WebP take a
quality 1-100. The limits stay: 32768 px a side, 64 million pixels.
For scripts: `exportMinimapImage({path, mode, floor, fromFloor, toFloor, scale, box, format, quality})`
returns the files and the tile box.

**Ground border preview, patch 0013.** Pick a ground brush (Terrain palette) and move over the map: the ground
and the border pieces of the footprint and of the ring around it show as a ghost before the click. The pieces
come from the same border rule the click uses, on names only; the map is not changed. Ring tiles whose borders
stay the same show nothing. Edit > Border Options > "Border Preview Under Cursor" turns it off; with "Border
Automagic" off only the ground shows. Choosing the brush loads the sprites of its border pieces into the atlas.

**Search all palettes, patch 0014.** Tick "Search All Palettes" under the palette search box: the text then
searches every palette and tileset at once ("All palettes (N)"); untick it to go back to the open tileset. The
Fluent theme has the same switch in the palette menu. Search > Find Item shows under each result the palettes
that hold it (`Item > Trinkets, RAW > Others`) and "Show in Palette" opens the first of them with the item
chosen.

## Scenario panel, quick palettes and select same (O824)

The owner sent two videos of another editor and asked for the same kind of tools. Each feature was written from
the description only; no code, text or art of another editor was looked up or used. What ours had at the pin:

| Feature | At the pin | Where | Added |
|---|---|---|---|
| Recent brushes | Recent palette kind (20 entries, Clear Recent) | `PaletteController.qml` (`recentBrushesJson`), `PalettePanel.qml` | Recent strip of 18 over the grid, 0016 |
| Palette groups | My Palettes: named palettes from a multi-selection, add, delete | `PaletteController.qml` (`customPalettesJson`), `PalettePanel.qml` | Groups row, rename, save Recent as a group, 0016 |
| Filter, grid / list, icon size | Had it | `PalettePanel.qml` | Nothing |
| Copy, cut, delete, properties, copy position | Had it (right-click menu, Copy Position / Copy Position As) | `MapWorkspace.qml` | Nothing |
| Borderize selection | Edit > Border Options > Borderize Selection (Ctrl+B) | `MainMenuBar.qml` | Also on the right-click menu, 0015 |
| Capture brush | Select X Brush / Select RAW entries per item | `MapWorkspace.qml`, `ContextBrushes.js` | One "Capture Brush" entry for the clicked tile, 0015 |
| Select same | Not there | | 0015 |
| Erase top layer, re-borderize around | Not there | | 0015 |
| Area generators | Terrain Generator (learns a profile from the map), Ground Prefab Generator, Dungeon Generator, procedural brush, Lua preview layer | `mapterraingenerator.cpp`, `mapterrainprofile.cpp`, `mapgroundclustergenerator.cpp`, `mapview_lua.cpp` | Scenario panel from words, 0017; Learn from Map for the panel, 0023 |
| Fill empty tiles, tidy stacks | Not there (Borderize Selection, Randomize only) | | Auto-complete and Auto-organize Selection, 0024 |
| Placement sparkle | Had it (effect 3 on placed tiles) | `mapview_render.cpp` | Delayed start for the animated creation, 0017 |
| Organic brush shape | Square or circle only | `mapbrushcontroller.h` | Organic shape, 0018 |

All three parts the owner listed are written now: Learn from Map (0023), Auto-complete and Auto-organize Selection
(0024), rules in 0022. They still need a Windows build run and a try on a map.

**Select same, patch 0015.** Click a tile with the right button: Select Same > "Same Item in View" (or "in Selection") picks every tile of the
current floor whose top item is the clicked item (or the item clicked in the tile's item list), "Same ground"
"Same Ground ..." every tile with the same ground brush (the same ground id when it has no brush). The search runs in the selection
when more than one tile is selected, else in the visible map area; "... on Whole Floor" searches the whole floor.
It stops at 100,000 tiles and says so in a toast. Edit > Select Same (Ctrl+Shift+A) does the same for the one
selected tile. Then Delete, Cut, Copy and Replace Items work on the result as usual, and Edit > Replace Same with
Current Brush puts the current brush on every matching tile (a ground brush with its borders) in one undo step.

**More right-click tools, patch 0015.** Erase Top Layer removes the top item (never the ground) of each selected
tile, or of the clicked tile. Borderize Selection runs the existing borderize on the selection. Re-borderize Around
borders the clicked tile and 2 tiles round it again (with a selection: the selection and 1 tile round it). Capture Brush makes the brush of the clicked tile the
current brush (doodad, door, wall, carpet, table or ground; the raw item when it has none).

**Quick palettes, patch 0016.** Over the palette grid: the Recent strip shows the last 18 brushes used (a click
picks one again, Clear empties the list, "Save as group" saves the strip as a new group). The Groups row shows
the groups of My Palettes as buttons: a click opens the group, a right click renames it, adds the Recent strip
to it or deletes it. A multi-selection of the grid becomes a group with the grid's menu, My Palettes > New
palette. Everything lives in the editor settings, never in the map.

**Scenario panel, patch 0017.** Tools > Scenario Panel... (Ctrl+Shift+E). Type what the area is and press
Generate in area. Words in English or Portuguese: cave / caverna, forest / floresta, desert / deserto, swamp /
pântano / mire, lava, snow / neve, grass / grama / plains, road / estrada / caminho, river / rio, water / água,
ruins / ruínas, mountain / montanha, beach / praia (plurals work too). "with", "com", "and", "e" or a comma join
them: the first is the base ground, the others are blobs of their ground inside it (cave with forest: cave
ground with grass patches and trees) or winding paths (road, river). The area is the selection of the current
floor, its shape kept; with nothing selected it is a box of the chosen size (20 to 120) round the cursor, else
the view centre. "New variation" draws a new seed ("Variation #N"); the same words, size and seed give the same
area. Floors 1-3 also write the floors below (cave or earth ground). Decoration % scales the trees, bushes and
stones the table gives each ground; trees never stand side by side. Preview shows a small picture first, Show on
map the result as a ghost, Apply writes it. Apply is one undo step on every floor: Ctrl+Z or Undo removes it.
The changed tiles and their ring get borders from the editor's own border rule. "Animate creation" shows the
area in waves from the centre over about 0.8 s with a sparkle on the changed tiles; the end state is the same with
it off. Presets keep the words, size, seed and floors in the settings. The log shows what was written
("cave: 438 SQMs", "Auto-border: ...", "Done, 2/2 concepts applied ... Ctrl+Z undoes.").

The generator is `editor/core/cindersscenario.h`, plain C++17 with no Qt, tested by
`mapeditor/tools/scenario_core_test.cpp` (CI cuts the header out of patch 0017). Its grounds and decorations
come from `data/1098/cinders/cinders_scenarios.json`, written by `server/tools/gen_editor_scenarios.py` from our
brushes (`mapeditor/data/1098/cinders/`), the area planner families (`areagen_config.lua`), the noise presets of
our script pack and the decoration kits; `merge_brushes.py` copies it into the package.

**Organic brush, patch 0018.** Tick "Organic shape" under the brush sizes: a brush of size 1 or more paints a
blob with a noisy edge instead of a square or a circle, borders it as usual and sparkles on the painted tiles.
Each click draws a new blob; the outline on the map shows the next one. The switch stays in the settings.

**Learn from Map, patches 0022 and 0023.** Select a painted area of the current floor (at least 25 tiles with a
ground), type a name in the panel's "Preset name" and press "Learn from Map (Aprender do mapa)"; Tools > "Learn from
Map (Aprender do mapa)..." and the same entry of the right-click menu open the panel and learn at once. The profile
holds shares and statistics only, the same ideas as `server/tools/area_style_learn.py` (O743): the ground brushes and
their ids by share, the decoration groups (the doodad brush, else the item) with their density on the ground they
stood on and whether they block, the wall brushes by share. Border pieces are left out (the borders are laid again).
No position or layout is kept, so a generated area never copies the selection (the test holds an 8 x 8 window copy
guard like O743). The name's letters and digits run together become a prompt word ("Minha Caverna" ->
"minhacaverna"); a word the table already has ("cave", "caves") is refused. In the table the dominant ground with its
decoration is the main concept under that word, every other ground of 5% or more a patch concept the prompt pulls in
right after it (its share corrected for the generator's order and its square-root rule), a smaller ground joins the
main one's ids; the decoration chances are set so that, tried in order with one piece a tile, each group lands on its
learned density (the generator still keeps decoration off edge tiles and blocking pieces apart, so a dense blocking
group comes out thinner). Walls stay in the profile only: the generator lays no walls. The profile is kept as JSON in
the panel's settings (`learnedJson`, beside `presetsJson`, category `cindersScenario`) with a preset of the same name
whose prompt is the word; the panel puts the profiles back into the table each time it opens, and deleting the preset
deletes the profile. "minhacaverna with road" works like any prompt.

**Auto-complete Selection, patches 0022 and 0024.** "Auto-complete Selection (Auto-completar seleção)" on the
right-click menu and the Tools menu fills the empty tiles of the selection on the current floor: a selected tile with no
ground, and a position with no tile inside the area. The area is the last dragged rectangle when every tile in it is
selected and it holds the whole selection, else the holes the selection encloses (cells not reachable from the
outside through unselected cells). The ground is the dominant ground brush of the selection (most tiles, a variation
per tile; its most common id when it has no brush). House tiles without a ground are left alone and counted. The
filled tiles join the selection; they and their ring get borders by the editor's own rule. One undo step; at most
100,000 tiles.

**Auto-organize Selection, patches 0022 and 0024.** "Auto-organize Selection (Auto-organizar seleção)" tidies every
selected tile of the floor: one ground at the bottom (a second ground without attributes goes; one with attributes stays
right above it), a later copy of an item with the same id and count where neither has attributes goes, the bottom items
(borders, walls) by their items.otb top order, the other items in the order they had: the rule of
`MapView::placeItemOnFloor`. Then the borders of the selection are laid again. One undo step; the toast counts the
tiles, duplicates, extra grounds and moves.

Both have hotkey commands without a default key (`auto_complete_selection`, `auto_organize_selection`, Tools). The
rules are `editor/core/cindersselection.h` (patch 0022), plain C++17 over the scenario core, tested by
`mapeditor/tools/selection_core_test.cpp` (CI cuts both headers out of patches 0017 and 0022). The editor side is
`editor/map/mapview_cinderstools.cpp`; `generateScenario` expands a learned word with its patch concepts.

**What is checked here and what CI must prove.** The patches apply on the pin (`check_patches.sh`). The changed
C++ files pass `g++ -fsyntax-only` against the Qt 6.4 headers of a Linux machine and the QML files parse with
`qmlformat`. Windows CI built 0015-0021 and passed the upstream `ctest` (run 46683079787); the owner still tries the
panel on a map. 0022-0024 were checked the same way on 2026-12-02 (`mapview_cinderstools.cpp`,
`mapview_scenario.cpp`, `hotkeysettings.cpp` with `-Wall -Wextra`, four QML files with `qmlformat`, the whole series
applied with `--fuzz=0` on an export of the pin); they need a `mapeditor-build.yml` run before a release.

## Palette groups and item cards (O825)

The owner sent a video ("improved1") of a palette with grouped cells, corner badges, a hover card per item and a
toolbar over the grid, and asked for the same. Written from the description only; no code, text or art of another
editor was used. What ours had at the pin and after O824:

| Feature | Before | Where | Added |
|---|---|---|---|
| Search box that filters the grid live | Had it (120 ms debounce; name, id, brush aliases) | `PalettePanel.qml` (`palSearch`), `palettefilter.cpp` | Nothing; while it has text nothing is grouped |
| Search all palettes, hide invisible / named items | Had it (0014 for search all) | `PalettePanel.qml` | Nothing |
| Recent strip, groups of My Palettes | 0016 | `QuickPaletteBar.qml` | Nothing |
| Grid / list, icon size | Had it | `PaletteItemGrid.qml` | Nothing |
| Item details | Tooltip with name, server and client id | `PaletteItemGrid.qml` | Hover card, 0020 |
| Sort, filter by kind or tag, group / ungroup | Not there | | Toolbar row, 0020 |
| Grouped cells, badges, expand | Not there (the Doodad palette has its own grid of doodad brushes) | | 0020 |
| Select all of a brush group on the map | Select Same item or ground (0015) | `mapview_selectsame.cpp` | Same Brush Group, 0021 |

**Toolbar, patch 0020.** Under the Recent strip, for the item grid (not the Doodad, Creature or House palette):
Sort (palette order, ID, name, kind), a kind filter (grounds, walls, carpets, tables, doodads, doors, plain items),
a tag filter (walkable, unpassable, unmovable, blocks missiles, pickupable, stackable, hangable, rotatable, light,
minimap colour), Group / Ungroup, Cards, and Reset (back to palette order, all kinds, any tag). The choices are
kept in the editor settings, category `cindersPalette`. Group starts off, Cards on. With the defaults the grid
shows the same cells as before; only the tooltip became the card.

**Groups, patch 0020.** With Group on, one cell stands for each brush of the open palette: a ground with its
variants, the pieces of a wall, a carpet or a table, the items of a doodad, a door and its other state. The first
member in the palette order (after the sort) stands for it. A yellow triangle in the top-right corner marks a cell
that holds a group or variants; a round yellow dot marks a doodad with a multi-tile composite. A click picks the
cell as before and opens the member picker under it (up to 64 thumbs, the brush's own items after the palette's);
a click on a member picks that one. The palette's right-click menu adds "New Palette from Group (N)..." and "Copy
Group Server IDs". While the search box has text the grid is not grouped, so every match shows.

**Item card, patch 0020.** With Cards on, resting the pointer on a cell shows a dark card beside it: icon, name,
brush name, the kind line (`Carpet | SID 4398 / CID 4858`), Properties (minimap colour with its swatch, the
rotation cycle of items.xml `rotateTo` as "Rotates (2/8)" or "Rotates to N" for a chain that does not come back,
light level and colour, ground speed), Attributes as coloured dots (walkable, unpassable, unmovable, blocks
missiles, pickupable, stackable, hangable, rotatable, light) and a right column by kind: Variants (the first 3
thumbs, then "N+"), Composite (the first multi-tile composite at its offsets), Wall Pieces (Pole, H, V, NW, NE,
SW, SE, the ends, the T pieces, Cross, labelled), Carpet Layout (3 x 3: CNW N CNE / W center E / CSW S CSE),
Table Pieces, or the door's other state ("Opens to" / "Closes to").
Decay ("Decays to") came with patch 0059 (O849, below): items.xml is read for name, type, `rotateTo`, floor change
and, since 0059, `decayTo` and `duration`. A field with no value is not shown.

The card is an Item on the window's content item like `GithubToolTip` (the editor window is not an
ApplicationWindow); the member picker is a Popup like the palette's menus.

**Same Brush Group, patch 0021.** Right-click a tile, Select Same > "Same Brush Group in View" (or "in Selection")
or "on Whole Floor": every tile with an item of the brush the clicked item belongs to (`BrushStore::paletteBrushKey`:
a door first, then wall, carpet, table, doodad, ground). Same limit and toast as Select Same. Replace Same refuses a
group (it takes one item or ground).

**Code.** The rules are `editor/core/cinderspalettecard.h` (patch 0019), plain C++17 with no Qt: kinds and their
English / pt-BR names, the kind line, properties and attributes from the facts the editor has, the minimap colour
(6 x 6 x 6 cube, 51 a step), the rotation cycle, the "N+" rule, the carpet layout, the wall and table piece labels
(wall slot index = the sides it joins: north 1, west 2, east 4, south 8; 16 the extra slot), the badge, the card's
right column, and the sort / kind / tag / group rules. `mapeditor/tools/palette_card_test.cpp` tests it (CI cuts
the header out of patch 0019). The editor side: `Backend::paletteCard`, `Backend::paletteArrange`
(`editor/core/backend.cpp`), `BrushStore::paletteBrushInfo` and `paletteBrushKey` (`editor/core/brushstore.cpp`),
`PaletteViewBar.qml`, `PaletteItemCard.qml`, `PaletteItemGrid.qml`, `PalettePanel.qml`.

**Checked here.** The patches apply on the pin. `brushstore.cpp`, `backend.cpp` and `mapview_selectsame.cpp` pass
`g++ -fsyntax-only -Wall -Wextra` against the Qt 6.4 headers of a Linux machine; the QML files parse with
`qmlformat`. Windows CI built it and passed the upstream `ctest` (run 46683079787); the owner still tries the
toolbar and the card on a palette.

The card and the badges on the Doodad palette's own grid, a drag to reorder cells and user tags came later
(patches 0280 and 0285): see "Left items of O825, O836 and O839".

## Look groups and duplicate sprites (O838)

Owner 2026-12-02: build the editor features of the O835 research; item 10 of its top 10 is "group by look and find
duplicates, local only". No editor patch: the result is palette data the editor already reads.

- `tools/group_by_look.py DAT SPR [ITEMS_XML] --otb ITEMS_OTB --out DIR [--editor-data EDITOR/data/1098]` reads the
  client's pair with `client/tools/sprites/datspr.py` and, per item, the first frame of its look: an exact picture
  key, a 128-bit perceptual hash (`datspr.phash` at 8) and a 64-bin colour histogram.
- Exact duplicate looks (same picture), near duplicates (hash within `--near-bits` 6, histogram within
  `--near-hist` 0.15, same footprint, cropped size within 25%; candidates from 8 bands of 16 bits, so every pair
  within 7 bits is found without an all-pairs loop) and exact duplicate sprites (same record bytes among the
  sprites items use).
- Look groups: a greedy leader pass in id order per footprint (`--group-bits` 24, `--group-hist` 0.30). Same input,
  same groups, byte for byte.
- Writes only into `--out`, and refuses a folder inside the repository: `look_groups.csv`, `look_duplicates.csv`,
  `look_duplicate_sprites.csv` and `look_groups_tilesets.json` (schema of the editor's `tilesets.json`: `raw` >
  "Look groups" and "Look duplicates", server ids from `--otb`; `--lang pt` names them "Grupos por aparência" and
  "Duplicados por aparência"). No picture is written.
- `--editor-data` merges those two palettes into the editor's `tilesets.json` with `merge_brushes.merge_tilesets`
  (every other palette kept, idempotent). The self-updater replaces `tilesets.json`: run it again after an update.
- The pair is not in git and never leaves the machine. Test: `tools/group_by_look_test.py` (synthetic pair, otb with
  escaped bytes, items.xml; ci.yml art job, fx venv). Owner steps in pt-BR: `docs/EDITOR_CENARIO.md` "Grupos por
  aparência e sprites duplicados (O838)".
- Not done: "similar items" on the item card (needs an editor patch that reads the CSV); not tried in the running
  editor yet.

## Usage palettes, theme palettes, stamps and scatter (O836)

The owner asked on 2026-12-02 for three items of the editor research: palettes from what a map uses with "used
together with" suggestions, theme palettes made from our decoration kits and area generator families, and stamps
with weighted variants plus a scatter brush. Written from the ideas only; no code, text or art of another editor
was used.

| Feature | Before | Added |
|---|---|---|
| A palette of what an area or a map uses | My Palettes by hand, Recent strip (0016) | Palette from Selection / from Map, 0026 |
| Brushes that go with the current one | Not there | Used with strip, 0026 |
| Theme palettes | Our ground palettes only (O514) | 22 "Cinders theme" palettes in Collections, data only |
| Multi-tile pieces placed again | Copy and paste, prefabs, doodad composites | Stamps with weighted variants, 0027 |
| Spread small items over an area | Randomize, doodad brush one click at a time | Scatter brush, 0027 |

**Palette from Selection / from Map, patch 0026.** The palette bar gets a Usage row: "From selection" (Palette from
Selection / Paleta da seleção) reads the selected tiles, "From map" (Palette from Map / Paleta do mapa) every tile
of the map. Every brush (or plain item with no brush) counts once per tile it stands on; border pieces the editor
lays itself are left out. The new My Palette ("Usage: selection", "Usage: map", numbered when the name is taken)
holds one cell per brush, its most used item, most used first, at most 64. A map over 3,000,000 tiles is read with
a stride and the line under the row says so.

**Used with, patch 0026.** The same read feeds the "Used with" strip (Used together with / Usado junto com): for
the current brush, up to 12 brushes most often on or next to (8 neighbours) its tiles. The score is the share of
the brush's tiles that have the other one near times the lift (that share over the other's share of all tiles), so
a ground found everywhere does not crowd out a piece that really goes with the brush; at least 3 tiles together.
A click picks one; the tooltip gives the share and the lift. "Read map" reads without making a group. Nothing is
kept in the map.

**Theme palettes (data only).** `server/tools/gen_editor_scenarios.py` also writes
`mapeditor/data/1098/cinders/cinders_themes.json` (`--check` holds it, CI): "Cinders theme: area THEME" for each
of the 12 themes of `areagen_config.lua` (the top ground of each family it names, then its decoration, obstacle,
light and prop ids by weight; the `dark` variant left out, it names art of later pairs by key), "Cinders theme: kit
KIT" for each of the 9 kits of `server/tools/areaplan/decor_kits.json` (its groups by slot weight), and "Cinders
theme: area grounds". `merge_brushes.py` puts them in the editor's Collections palette (category `collection`,
empty at the pin) and drops every older "Cinders theme" palette first. A click on a cell uses that item's brush.

**Stamps, patch 0027.** The palette bar gets a Stamps row. "+ Selection" makes a stamp of the selected tiles of the
floor (at most 32 x 32 and 1024 cells; "Keep the ground / Guardar o chão" keeps the ground items, border pieces are
always left out and laid again). A right click on a stamp: add the selection as one more variant (at most 16), set
the weights (1-100), Random turn / Girar ao acaso, Random mirror / Espelhar ao acaso, rename, delete. Stamps live
in the editor settings (`cindersStamps/stampsJson`). A click on a stamp makes it the brush; a click on the map
places one variant by weight, centred on the tile, in one undo step. A turn or a mirror is only used when every
item of the variant allows it: an item of a closed `rotateTo` cycle of 2 or 4 turns along it, an item with no
direction stays, and a wall, door, border, carpet or table piece or an open `rotateTo` chain keeps the variant as
drawn. Ground cells are bordered again. A click on the active stamp or any other brush ends it.

**Scatter brush, patch 0027.** Under the brush size: "Scatter brush / Pincel de espalhar" with Density (1-100 %)
and Spacing (0-8 tiles), kept in the settings. With a raw item or decoration brush, a drag spreads items over the
footprint: each free tile (a ground and nothing but border pieces) takes an item with the density, never two
closer than the spacing (straight-line distance), counting the set's items already round the brush and the ones of the
stroke; a tile is never filled twice. The items are the brush's own (a decoration brush picks a composite each
time) or the scatter set: "Scatter these items / Espalhar estes itens" on the cells selected in the palette grid or
on a group of My Palettes. One stroke is one undo step. A ground, wall, carpet, table or door brush paints as
before.

**Code.** The rules are `editor/core/cindersusage.h` and `editor/core/cindersstamps.h` (patch 0025), plain C++17
with no Qt, tested by `mapeditor/tools/usage_core_test.cpp` and `stamps_core_test.cpp` (CI cuts both headers out
of patch 0025, `-Wall -Wextra` and address / undefined sanitizers). The editor side is
`editor/map/mapview_cinderspalettes.cpp` (0026), `editor/map/mapview_cindersstamps.cpp` and the dispatch in
`mapview_brush_core.cpp` (0027), `QuickPaletteBar.qml`, `PaletteBrushSizeSelector.qml`, `PalettePanel.qml`.

**Checked here.** The whole series applies on the pin (`check_patches.sh` and `patch -p1 --fuzz=0`). The changed
C++ files pass `g++ -fsyntax-only -Wall -Wextra` against the Qt 6 headers of a Linux machine; the QML files parse
with `qmlformat`. Not built yet: 0025-0027 need a `mapeditor-build.yml` run and a try on a map before a release.

The stamp preview under the cursor came later (patches 0280 and 0284): see "Left items of O825, O836 and O839".
Left: stamps shared between machines (they live in one editor's settings), suggestions learned across maps (each read
is one map or one selection).
## Rule cores (O837)

Owner 2026-12-02 (pt-BR): build the editor features of the research on other map editors. Written from the ideas
only. No code was copied from another editor; GPL tools were read for ideas, never for code. Six features, each a
plain C++17 header under `editor/core/` with no Qt, deterministic by seed. Each has a g++ test in `mapeditor/tools/`,
run with `-Wall -Wextra` and under the address and undefined behaviour sanitizers. The CI step "Map editor rule cores
(O837)" cuts the headers out of the patches with awk. The patches add new files only: no editor file and no
`CMakeLists.txt` changes. Patches 0047-0051 wire them into the UI (O839, "Rule tools in the editor" below); the plan
per core that they followed is below.

| Core | Patch | Test | What it does |
|---|---|---|---|
| `cindersjson.h`, `cinderstilecore.h` | 0040 | `json_tile_core_test.cpp` | JSON for the rule, sketch, kit and plan files. Seeded hash and noise. The 13 border slots, the border piece and wall piece rules of our area generator (the 256 + 16 patterns held to `server/tools/map_tile_rules.py` through `map_lint_vectors.json`). The ground brushes of `cinders_brushes.json`. `borderize()` lays the pieces of every higher ground. |
| `cindersautorules.h` | 0041 | `autorules_core_test.cpp` | Auto rules. A rule file (`cinders-autorules/1`; example `mapeditor/data/1098/cinders/cinders_autorules.json`: shores, wall torches, meadow flowers, road edges, snow, cave) holds groups of rules. A rule matches neighbour conditions (`ground`, `groundNot`, `has`, `hasNot`, `empty` at a dx, dy) and places, replaces or removes items. Options: `chance`, `noise` (scale, min, max), `every` x / y, `flipX`, `flipY`, `rotate`, `stop`. Every random choice reads map coordinates and the seed, so a stroke gives the same tiles as the whole map. Bad rules are named and left out. |
| `cinderswfc.h` | 0042 | `wfc_core_test.cpp` | Fill by example. `learn()` turns a painted sample into labels (ground plus kept items) and the neighbour pairs seen in each direction, with weights. `solve()` fills a region: fixed cells kept, lowest entropy first, weighted pick, propagation, backtracking (limit 2,000), 4 seeded restarts. Then a fallback lays the best agreeing label and counts the disagreements. Tested: valid fills, fixed borders, a contradiction, a three colour map, domino rooms that need backtracking, no 8 x 8 window copied from the sample. |
| `cinderssketch.h` | 0043 | `sketch_core_test.cpp` | Colour sketch to map. A picture through `ImageView` (a QImage in the editor, `parsePpm()` for tools). A palette of colour to ground brush (`cinders_sketch.json`, or the colours of the scenario panel's concepts). Majority per block of N x N pixels within a tolerance; unknown colours counted, never guessed; lone specks smoothed; then `borderize()`. |
| `cindersmaplint.h` | 0044 | `maplint_core_test.cpp`, `map_lint_vectors_test.py` | Map error rules: the tile audit of `audit_map_tiles.py` (O511) and the house audit of `audit_houses.py` (O513) over an abstract tile view. Each finding has an English and pt-BR label and its fix. The Python test builds synthetic maps with `audit_map_synth`, runs the Python audits and holds their findings in `map_lint_vectors.json` (`--write` rebuilds it). The C++ test must give the same 33 findings on the same 4 cases. |
| `cindersfurnish.h` | 0045 | `furnish_core_test.cpp` | Room furnished by theme with a kit of `server/tools/areaplan/decor_kits.json` (crypt, vault, cave, ...), by the rules of `area_plan_decor.py`. Hung pieces on walls with the room south or east of them, corners (cobwebs only north-west), props against the walls, centre pieces with 2-5 details, light props, floor detail dense at the walls. The door path is reserved. Nothing stands on a door or is drawn over it. A blocking piece goes only where the walkable tiles stay joined. Density and light 0-2.5. |
| `cinderspath.h` | 0046 | `path_core_test.cpp`, `plan_export_test.py` | Road brush: A* through the clicked points with a turn penalty and tile costs, string pulling, width 1-3, the road ground painted into a plan for `borderize()`. Plan export: a region with its marked zones, roads, river strokes and raised rectangles becomes `{"region", "plan"}`, the plan in `chaos-area-plan/1`. Zones get `at` and `place`, a road gives paths between the zones it joins, a zone no road joins gets a path from the nearest one, rivers take their main direction, raised rectangles become plateaus. `notes` lists what was clamped or left out. `path_core_test --write` writes `plan_export_vectors.json` and the test holds it; `plan_export_test.py` runs `area_plan_core.validate` (no ERROR) and `layout` on each plan. |

**Wiring plan (the UI step, wired by O839).** Each core is called from a new `mapview_cinders*.cpp` beside the
`mapview_cinderstools.cpp` of 0024, inside one undo step (the editor's action queue). Its English and pt-BR words
come from the core's labels.

- Auto rules: Tools > "Auto Rules..." (`panelTitle()`). A dock lists the groups of `cinders_autorules.json` as check
  boxes, with a seed. "Run on Selection" builds a `cinders_tile::Grid` of the selection plus a 3 tile ring, calls
  `cinders_autorules::run(set, grid, opts)` with `opts.mask` set to the selection and the origin to its corner, and
  lays the changes. A check box "After each stroke" runs it on the stroke's box from the brush release handler.
- Fill by example: right-click > "Learn Neighbours from Selection" (`learnLabel()`) keeps `learn(grid)` for the
  session. "Fill Like Sample (WFC)" (`menuLabel()`) on a selection calls `solve()`: selected empty tiles `FILL`,
  selected painted tiles fixed, the rest `OUTSIDE`. It lays `tiles()` and shows `fallbackCells` in the status bar.
- Colour sketch: File > Import > "Map from Colour Sketch..." (`menuLabel()`). A QImage wrapped in an `ImageView`. A
  dialog asks pixels per tile, tolerance, smoothing and the palette file (default `cinders_sketch.json`, or the
  scenario table). A preview of `plan()` lists the unknown colours. OK lays `tiles()` at the clicked position.
- Map lint: Tools > "Check Map for Errors...". A `TileView` over the floor or the selection, the item facts from
  items.otb / items.xml, then `lintTiles()` and `lintHouses()` in a list. A row click selects the tile. The label
  follows the editor language.
- Furnish: right-click on a selection > "Furnish Room by Theme..." (`menuLabel()`). A `Room` from the selection
  (walls by the wall brushes, doors by the door items), the themes of `decor_kits.json` (`themeLabel()`), density,
  light and seed. Preview, then the placements as items.
- Road brush and export: "Road Brush" (`roadLabel()`) in the brush box. Clicks collect points; a `CostGrid` of the
  floor (water, walls and blocking items 0); `route()`, `smooth()`, `widen()` with the brush size 1-3, `paintRoad()`
  and `borderize()` on the touched box. File > Export > "Export Area Plan..." (`exportLabel()`): the selection is the
  region, the mapper marks zone rectangles in a small dialog, the session's road and water strokes go in. The JSON is
  saved for `server/tools/area_planner.py`, the notes shown first.
- Data: `merge_brushes.py` copies `cinders_scenarios.json`, and since O839 also `cinders_autorules.json`,
  `cinders_sketch.json` and `decor_kits.json` into `data/1098/cinders/` (case `test_rule_files` in
  `merge_brushes_test.py`).

**Checked here.** The series 0001-0024 plus 0040-0046 applies with `check_patches.sh` and with `patch -p1 --fuzz=0`
on an export of the pin. Each header passes `g++ -std=c++17 -fsyntax-only -Wall -Wextra` on its own. No file of
0040-0046 includes Qt, so there is nothing to check against the Qt headers. All seven tests pass with `-Wall -Wextra
-Werror` and under the sanitizers. Not built on Windows yet: 0047-0051 call them.

## Rule tools in the editor (O839)

Patches 0047-0051 call the O837 cores from five new files beside `mapview_cinderstools.cpp`:
`editor/map/mapview_cindersrules.cpp`, `mapview_cindersfill.cpp`, `mapview_cinderssketch.cpp`,
`mapview_cinderslint.cpp` and `mapview_cindersroad.cpp`. They share `editor/map/mapview_cinders_p.h`, which keeps the
state of a session and includes the cores. Qt defines `slots` as a macro and the tile core has a member of that name,
so the header sets the macro aside while it reads the cores. Menu words are English with the pt-BR in brackets, the
way 0024 shows them (`cindersRuleLabel()`). Each tool that changes the map is one undo step, and the grounds it lays
are bordered by the editor's own border logic. The line of the last tool shows in the fluent status bar and as a
toast. The data files come from `data/1098/cinders/`, copied there by `merge_brushes.py`. The ground brushes come
from the editor's `data/1098/brushes.json`, where `merge_brushes.py` puts ours.

| Patch | Where | What it does |
|---|---|---|
| 0047 | Tools > Auto rules while painting / Apply auto rules to selection / Auto rule groups | Reads `cinders_autorules.json`. With the switch on, each brush stroke runs the rules on the stroke's box grown by the rules' reach, inside the stroke's undo step; an erase stroke runs nothing. A group switched off is kept in the settings. |
| 0048 | Tools > Learn sample from selection / Fill selection by example / Furnish room... | The sample is kept for the session, border pieces left out. The fill takes the selected tiles with nothing on them; painted tiles of the selection and its ring are kept. The status line gives the disagreements when no full solution was found. Furnish room: kit, density and light 0-250 %, variation; wall brush pieces are walls, door items are doors, a tile that holds an item is left alone. |
| 0049 | File > Import > Colour sketch... | PNG through QImage. Palette `cinders_sketch.json` or the scenario panel's colours; a palette brush not in `brushes.json` is named. Pixels per tile, smoothing, tolerance, variation. Preview with counts and the unknown colours. Lays at the cursor or the selection corner; house tiles left alone. At most 1024 x 1024 tiles. |
| 0050 | Tools > Map errors | Panel docked left or right of the map, or floating. Scope selection or whole map; Refresh; a filter per code; double-click goes to the tile or the house entry. Border sets and wall brushes from `brushes.json`: a wall brush made of horizontal, vertical, corner and pole pieces only. Houses judged whole. At most 5,000 rows listed. |
| 0051 | Brush size box > Road brush; File > Export > Export area plan... | Clicks add road points; Lay road routes round water, walls, doors, houses and blocking items, widens to 1-3 and lays the road ground in one undo step. Export: the selection is the region, zones and raised rectangles from later selections, the session's roads on the region's floor; notes first, then the JSON for `server/tools/area_planner.py`. |

Eight new hotkey commands, unbound by default. New QML: `dialogs/CindersFurnishDialog.qml`,
`dialogs/CindersSketchDialog.qml`, `dialogs/CindersPlanExportDialog.qml`, their `tools/*DialogTool.qml` wrappers and
`components/CindersMapErrorsPanel.qml`.

**Checked here.** The series applies with `check_patches.sh` and with `patch -p1 --fuzz=0` on an export of the pin;
the result equals the work tree. Every changed `.cpp` passes `g++ -std=c++20 -fsyntax-only -Wall -Wextra` against the
Qt 6 headers of a Linux machine. Every changed QML file parses with `qmlformat`. The O837 core tests pass. Not built
or run yet: it needs a `mapeditor-build.yml` run and a try on a map.

River strokes in the export, a fix button in the Map errors panel and the right-click entries came later (patches
0280-0283): see "Left items of O825, O836 and O839". Left: a road preview of the route under the cursor before the
click.

## Full hunts in the scenario panel (O845)

Owner 2026-12-03: "Pode fazer tudo. Depois eu compilo e testo", after videos of another editor that makes a whole hunt
from a sentence. Written from the description only (the O824 rule): no code, text or art of another editor.

A prompt with a hunt word (`hunt`, `caça`, `caçada`) makes a full hunt instead of a flat area. Patch 0052 adds the
core `editor/core/cindershunt.h` (pure C++17, test `mapeditor/tools/hunt_core_test.cpp` cut from the patch in CI).
Patch 0053 wires it into `editor/map/mapview_scenario.cpp` and `editor/qml/dialogs/ScenarioDialog.qml`.

- Theme: one of the `hunts.themes` of `cinders_scenarios.json` (dragon, volcano, ice, desert, forest, undead, swamp,
  orc), by a word ("dragão", "gelo", "cripta"); else the theme whose base is the first concept named; else dragon.
- Ground: the theme's base concepts through the scenario generator, then the theme's own decoration kit.
- Mountain: the rock concept (`mountain`, ground 919, bordered by the editor) on the floor of the area; the top one
  floor up (a lower z) with a lip of rock, none on a flat plateau; a second tier two floors up when Floors is 3.
  The panel's Floors box counts the mountain's floors with the ground in hunt mode (2-3); the work floor must have a
  floor above it.
- Tunnels: 3 SQMs wide (an opening by a 3 x 3 window removes any narrower crack), to an inner cave (`+with cave`,
  `+boss`) or across the mountain; `+crater` opens a bowl with a pool of the theme's liquid.
- Stairs: the area planner's rule (O740, O745): stone stairs 3687 up north on a south edge, 3688 up west on an east
  edge, the stairs ground 411 above, a notch three tiles wide, the landing and the arrival kept clear. One a peak by
  default, two with `+with ramps`, a west one more with `+with stairs`.
- Spawns: spaced centres (8 tiles, 6 dense) over empty walkable cells, never on rock, water, the liquid or lava, nor
  by the stairs; 2-3 creatures a spawn (3-5 dense), radius 3 (4 dense), spawn time 60 s. The monsters are those of
  the bounty pool (`bounty_pool.lua`) whose names hold the theme's words, with their hunting level: outside the
  weakest third, the tunnels the middle, the top the strongest; "level N" keeps the monsters of 0.7-1.3 x N (the 3
  nearest when fewer). `+boss` puts the strongest alone in the cave. A creature the editor's creature list lacks is
  left out and named in the log.
- Monster menu (owner 2026-12-03: "Coloque um menu com os nomes e lvls de todos os monstros que temos"): every
  hunt monster of the bounty pool with its level (`hunts.monsters`, 829 today), a search box and a level range, a
  tick per monster. The ticked ones replace the theme's monsters (any theme); none ticked, the theme picks by level.
  The choice is kept in the settings and in a template.
- Panel: each word and what it became (unknown red), recipe chips (+ridge, +jagged, +flat plateau, +twin, +crater,
  +with ramps, +with stairs, +with cave, +dense, +with lake, +boss) that add or remove their word, Reformulate prompt
  (offline, by the table: "full hunt: dragon mountain, cave, level 300"), Save to Template (the old presets list),
  the spawn and monster counts, the preview with stairs yellow and creatures red. Animate creation plays the stages
  in order with their text: Laying the ground, Raising the mountain, Carving tunnels, Cutting the stairs, Placing
  spawns. Everything is one undo step.
- The "hunts" section of the table is written by `server/tools/gen_editor_scenarios.py` (themes, recipe words and
  chips, decoration kits by group of `decor_kits.json`, monsters from the bounty pool); an older table without it
  keeps the plain scenario panel.

**Checked here.** Both patches apply with `check_patches.sh`. The core test passes, also under the address and
undefined sanitizers. `mapview_scenario.cpp` passes `g++ -std=c++17 -fsyntax-only -Wall -Wextra` against the Qt 6
headers of a Linux machine; the QML parses with `qmlformat`. Not built or run yet: it needs a `mapeditor-build.yml`
run and a try on a map. Not done: roofs (no building in a hunt), a floor below the mountain.

## Auto brushes from a map (O848)

Owner 2026-12-04 (pt-BR): "Consegue colocar auto reconhecimento de objetos simples e compostos?", with pictures of
another editor's panel that scans a map and proposes brushes. Written from the pictures and the idea only: no code,
text or art of another editor.

**Core, patch 0054.** `editor/core/cindersautodoodad.h`, plain C++17 on the tile core of 0040, no Qt. A `Scanner`
reads one `cinders_tile::Grid` per floor region (ground, then the items bottom first) and `finish()` gives proposals,
each with a confidence 0-1 and `missing` (an id no brush of `brushes.json` holds yet).

- Grounds and their 12 border pieces. Ground ids join into families: an existing ground brush, else one item name
  seen side by side at least `minCount` times; a name two families share gets " (look id)". A border piece (a piece
  of a border set, or an always-on-top item of order 1) votes, for each higher ground round its tile, for the slots
  the editor's border rule gives (`cinders_tile::borderPieces`); ids of one name count as one ground there. The piece
  takes the ground and slot with the most votes; its confidence is the share of its tiles that allow that slot. A
  family's confidence is filled slots / 12 times the mean piece confidence ("12/12"). The z order: a known brush keeps
  its own; a new one goes above the grounds it borders and below the grounds that border it.
- Walls. Pieces of one name stem ("stone wall (vertical)" is "stone wall") vote for the slot their wall neighbours of
  the same stem give, by the bits of the editor's `computeWallItem` (n 1, w 2, e 4, s 8). The half slots 0 pole,
  3 corner, 6 horizontal and 9 vertical are always written; a full slot only when its own winner differs.
- Doodads. Two items seen at one offset (up to 3 tiles, the same tile too) in at least 90 % of the times of each, at
  least twice, are one composite: the links joined, the offsets from a spanning tree, the top-left tile first; links
  that disagree halve the confidence. The rest are singles; a partner at 50-90 % lowers a single's confidence to
  1 minus that share, so it lands in the pending tab. One proposal per item name; composites wider than tall, taller
  than wide and square are three alternates; a category and the editor's doodad tileset come from words of the name
  (bed, table, tree, stone, statue, sign, torch...). Pickupable items only when asked.
- `groundDraft`, `borderSet`, `wallDraft` and `doodadDraft` give the objects in the format of the editor's
  `brushes.json`; the order of the regions never changes the result.

Test: `mapeditor/tools/autodoodad_core_test.cpp` on synthetic maps (grass blobs bordered by the editor's border rule:
all 12 pieces back at 100 %; rooms laid by the wall rule; beds, 2 x 2 tables, trees, a weak pair, coins). CI cuts the
headers out of the patches ("Map editor auto brushes (O848)"), with `-Werror` and under the address and undefined
behaviour sanitizers.

**Panel, patch 0055.** Tools > "Auto brushes (Brushes automáticos)", a panel docked left or right of the map or
floating, like Map errors. Scope: the selection, the floor shown (all of it, not only the screen) or the whole map;
the tiles are read in blocks of 128 x 128, every n-th block when the map is over 3,000,000 tiles (the status line
says so; neighbours across a block edge are not seen). Auto-import threshold 100, 90 or 75 %, "Missing in brushes
only", "Pickupable items", Scan, and Scan and import (every row at or above the threshold that adds ids). Four tabs
with their counts at or above / below the threshold: Grounds + 12 borders (each slot with its picture and id, the
filled count, the z order), Doodads & composites (category, singles, composites, footprint), Walls, Pending. A filter
by name or id and a sort by confidence or name; Select all, Select pending, Clear, Import selected; Import or Update
per row. A new name can be edited before import; a known brush keeps its name.

Import goes through the editor's brush store only: `saveGroundBrush()` with an outer border to any ground,
`saveAdvancedBrush()` with the core's wall and doodad drafts. Update never takes anything away: a ground gets pieces
in its empty slots of the outer border and its missing ids at its lowest chance, a wall the slots it lacks, a doodad
the singles and composites with new ids. The look goes to a tileset: grounds to terrain "Nature", walls to terrain
"Walls", doodads by their category (a combo per row). Nothing changes the map. MapView gains
`cindersAutoBrushScan(scope, pickupable)` and `cindersAutoBrushImport(rows, tilesetStore)`
(`editor/map/mapview_cindersautobrush.cpp`); new QML `components/CindersAutoBrushPanel.qml`; one hotkey command,
unbound.

**Checked here.** The series applies with `check_patches.sh`. The changed C++ files pass `g++ -std=c++20
-fsyntax-only -Wall -Wextra` against the Qt 6 headers of a Linux machine; the QML parses with `qmlformat`. The core
test passes under the sanitizers. Not built or run yet: it needs a `mapeditor-build.yml` run and a try on a map.

Left: a resize handle on the docked panel, overlap between the read blocks, filling an empty border slot from a
picture that looks alike.

## Ideas of another editor, part 2 (O849)

Owner 2026-12-04 (pt-BR): "Pode fazer todos", after the list of what a newer release of another editor added. Written
from word descriptions only; that editor's code was never read. Each patch keeps a small rule core without Qt under
`editor/core/`, tested by a g++ test in `mapeditor/tools/` (CI step "Map editor spawns, floors, light, decay and
creatures (O849)" cuts the headers out of the patches, `-Werror` and the sanitizers).

| Patch | Core and test | What it does |
|---|---|---|
| 0056 | `cindersspawnedit.h`, `spawnedit_core_test.cpp` | Right-click or Tools > "Edit Spawns in Selection...": radius 1-10 of every spawn whose centre is in the selection, respawn time 1-3600 s of every creature in it, or of one monster picked from the names found there. NPCs never change. One undo step; the selection may span floors. The upstream item properties dialog still edits one spawn. |
| 0057 | `cindersfloorshade.h`, `floorshade_core_test.cpp` | View > "Shade floors above" with a darkness of 0-90 %: up to two floors above (within the same floor group) drawn opaque and darkened. Brush option "Draw on floor below" with an X / Y offset of -2..2: a stroke paints the floor below through the editor's own brush, so grounds are bordered as usual. The offsets are kept; the switch is not. |
| 0058 | `cinderslightring.h`, `lightring_core_test.cpp` | View > "Show light strength" (ring and number, ring only, number only): a soft disc and ring of the light's radius (its level, 1-12 tiles) in the light's colour, only on tiles with a light. Works beside the upstream "Show light sources". |
| 0059 | `cindersdecay.h`, `decay_core_test.cpp` | items.xml `decayTo` and `duration` (the larger of a min / max pair). The palette item card and tooltip show "Decays to: NAME (ID) after N s", the chain up to 6 steps ("→ …" when cut, "(loops)" on a loop, "disappears" with no target); an hourglass badge on palette cells of items that decay. |
| 0060 | `cinderscreatureanim.h`, `creatureanim_core_test.cpp` | View > "Animate creatures": the idle frame group of each placed creature plays with the dat timing (500 ms a frame when none); old-format outfits stand still. View > "Show creature names": the name small above the creature (NPCs blue) and the spawn time below, from 40 % zoom up. Only built chunks are rebuilt. |

**Checked here.** The series 0001-0060 applies with `check_patches.sh`. The changed C++ files pass `g++ -std=c++20
-fsyntax-only -Wall -Wextra` against the Qt 6.4 headers of a Linux machine, except `maprhiview.cpp` (0057, 0060):
Qt 6.4 has no QQuickRhiItem, so its small diff waits for the Windows build. The QML parses with `qmlformat`. Not built
or run yet. Built on Windows with the series 0001-0088 (`mapeditor-build.yml`, 2026-12-04).

Left: Draw on floor below for the drag-rectangle fill and the cursor preview; a light disc whose source lies more than
64 px outside the view; the hourglass on palette cells shown before items.xml loads.

## Rule tools for map building (O850)

Owner 2026-12-04 (pt-BR): "Coloque mais coisas pra simplificar e ajudar a geração de mapas" and "Quero o map editor
mais completo possível". Each patch adds a rule core without Qt under `editor/core/` with a g++ test in
`mapeditor/tools/` (CI step "Map editor rule tools for map building (O850)" cuts the headers out of the patches,
`-Werror` and the sanitizers), its dialog or panel, one unbound hotkey and English / pt-BR words. Every tool is one
undo step; nothing changes until a tool is used.

| Patch | Core and test | What it does |
|---|---|---|
| 0061 | `cindersreach.h`, `reach_core_test.cpp` | Tools > "Check reach" or right-click "Check reach from here": walkable tiles reached from the click or from every stairs / teleport of the floor; unreached pockets red, dead-end tips amber, chokepoints yellow on the map; a list panel with double-click to go. |
| 0062 | `cindersspawnfill.h`, `spawnfill_core_test.cpp` | Right-click on a selection "Fill with spawns...": level, density, spacing, radius, creatures a spawn, respawn, seed and the hunt monster list (none ticked: by level window); floor changes, water and house tiles kept free. View > "Spawn Density Map" with band thresholds. |
| 0063 | `cindersriver.h`, `river_core_test.cpp` | River brush (clicks, Enter or double-click lays it; width 1-6, meander 0-3, ford or bridge) and Lake (selection or click and radius, roughness, islands); grounds bordered by the editor's own logic. |
| 0064 | `cindersplateau.h`, `plateau_core_test.cpp` | Right-click "Raise as plateau...": ramps 1-3 (stairs 3687 north / 3688 west, ground 411 above), cliff ground 919, top ground kept or chosen, seed; a preview of the ramps. |
| 0065 | `cindersmirror.h`, `mirror_core_test.cpp` | Brush option "Mirror painting" (X, Y, both, turn 2, turn 4), centre by right-click "Set mirror centre here" (tile or edge), a guide line; strokes and pastes laid again mirrored with border, wall and `rotateTo` pieces turned. |
| 0066 | `cinderssmooth.h`, `smooth_core_test.cpp` | Right-click "Smooth ground edges...": iterations, smallest island, jitter, seed; changed cells re-laid with borders. |
| 0067 | `cinderslightfill.h`, `lightfill_core_test.cpp` | Right-click "Light this area...": the fewest lights of a decor kit for the dark tiles (target level, spacing, cap, seed), dark before / after. View > "Light coverage". |
| 0068 | `cindersthin.h`, `thin_core_test.cpp` | Right-click "Thin decoration..." (target per 100 tiles, keep clusters) and "Add decoration to density..." (palette selection or a My Palette group); doors, floor changes, teleports, containers and house items never removed. |
| 0069 | `cinderslink.h`, `link_core_test.cpp` | Right-click "Add stairs to floor above here..." (the best three spots, then stairs, notch and top tile), "Link teleports from here..." (pick B, two-way or one-way, item 1387 with destinations), "Hole and ladder here". A refusal shows the reason. |
| 0070 | `cindershousemake.h`, `housemake_core_test.cpp` | Right-click or Tools "Make house from selection...": the room read from the selection (walls, doors, windows, beds, roof), sqm as the house audit counts, beds, rent by an editable table, name and id suggestions, problems with fix lines and the leak tile marked; Create (refused on a blocking problem) sets the house tiles, doors and entry in one undo step. |
| 0071 | `cindersreplace.h`, `replace_core_test.cpp` | Tools "Replace and swap items..." dock: rules (id, range or name text to a weighted list, remove, or swap A / B) with filters (on ground, near ids, chance, skip houses, layer, keep order), selection or whole map, seed, preview counts and refused reasons, the first 200 edits marked; rule sets saved as JSON. |
| 0072 | `cindersmapstats.h`, `mapstats_core_test.cpp` | Tools "Map statistics...": map, selection or floor; tabs Summary, Grounds, Items, Monsters, Density (per floor and per hunt zone) and Houses; Copy and Export CSV. |
| 0073 | `cindershuntzone.h`, `huntzone_core_test.cpp` | "Hunt zones" dock: zones from a selection box or a polygon by clicks, floors, level band, theme, overlaps with double-click to go, monster and density counts, outlines and names on the map; kept in `<map>.zones.json` beside the map, loaded with it and saved with it. |
| 0074 | `cinderspresave.h`, `presave_core_test.cpp` | File "Check before saving...": map lint, reach pockets, zone densities, house problems, unnamed items and item tiles without ground in one list with a verdict (Ready to save / Save with warnings / Fix errors first) and a button to the tool that fixes each row; optionally on every Save (off by default). |
| 0075 | `cinderssafespot.h`, `safespot_core_test.cpp` | Tools "Find safe spots and stuck spawns...": player tiles in a spawn's area its monsters cannot reach (melee, 8 ways, diagonals need free sides), pillar spots with one approach, spawns that reach too few tiles, spawns close to a protection zone or a floor change; a list dock with filters and marks (red, amber, purple, yellow). Read only. |
| 0076 | `cindersidregistry.h`, `idregistry_core_test.cpp` | Tools "Action and unique IDs" dock: the action and unique ids of the map (containers too) against a server data folder's Lua and XML (`actionid` / `uniqueid`, from / to ranges, `:aid(...)` / `:uid(...)`, a `for` range), duplicate unique ids, ids no script handles, unused script ids, reserved ranges, kind clashes; Suggest free ids; Copy CSV. |
| 0077 | `cindersmapdiff.h`, `mapdiff_core_test.cpp` | Tools "Compare with another map file...": another .otbm read on its own (or the open map's saved file again), both streamed by floor, row and column; added, removed, ground, item, house / flag changes and moved items, counts per floor and the changed regions with double-click to go; marks green, red, amber and blue. Runs on the UI thread. |
| 0078 | `cindersportalgraph.h`, `portalgraph_core_test.cpp` | Tools "Teleports and stairs graph...": teleports, stairs, holes, ladders and ropes as links between a box round each temple and the hunt zones; broken links, teleport loops and chains, one-way traps, orphan areas; a tree of areas with hops from the nearest temple; Copy DOT. |
| 0079 | `cindershuntroute.h`, `huntroute_core_test.cpp` | Tools "Plan hunt route...": a hunt zone or the selection, the entrance by right-click "Set hunt route entrance here" or the first link into it; a loop over the spawns (nearest neighbour and 2-opt over walking distance), minutes a loop, monsters and exp a loop, exp an hour and the walking share, unreachable spawns named; the path drawn on the map. Monster exp and health typed in the dialog. |
| 0080 | `cinderstowncheck.h`, `towncheck_core_test.cpp` | Tools "Check towns...": per town of the map the temple walkable and outside a house, a depot near it, NPCs and house entries reached, NPC walk boxes without doors or floor changes, travel lines (typed in the dialog) to towns that exist, a way to a hunt zone; a score and a grade per town, findings with their fix. |

**Checked here.** The series 0001-0080 applies with `check_patches.sh`. The changed C++ files pass `g++ -std=c++20
-fsyntax-only -Wall -Wextra` against the Qt 6.4 headers; `maprhiview.cpp` is untouched. The QML parses with
`qmlformat`. Built on Windows with the series 0001-0088 (`mapeditor-build.yml`, 2026-12-04); not tried on a map yet.

Left: cliff face pieces on a raised plateau; creatures in a mirrored paste; the stairs search reach (24 tiles) fixed;
the house record of Make house is made before the undo step; a changed ground of Replace is re-bordered on the floor
shown only; the map compare blocks the editor while the other map loads. Bridges by name, Esc on the teleport pick,
the hole and ladder id check and the safe spot rows before saving: patch 0089 (O852, below).

## Usability (O851)

Owner 2026-12-04 (pt-BR): "Seja criativo e pense na usabilidade. Quero o map editor mais completo possível." The tools
are written from our own words; where a rule is worth a test it is a core without Qt under `editor/core/` with a g++
test in `mapeditor/tools/` (CI step "Map editor usability (O851)").

| Patch | Core and test | What it does |
|---|---|---|
| 0081 | `cinderspalette.h`, `palette_core_test.cpp` | Ctrl+Shift+P or View > "Command palette (Paleta de comandos)": every menu action and hotkey command, matched in English and pt-BR (subsequence score, accents folded), its hotkey and menu path, recent ones first; Enter runs it. |
| 0082 | none | Dock "Cinders tools (Ferramentas Cinders)": every Cinders tool grouped Generate, Paint, Check, Fix, Data, with a one-line help, its hotkey and Open; a search field. |
| 0083 | `cindersbookmarks.h`, `bookmarks_core_test.cpp` | Right-click "Bookmark this position (Marcar posição)"; a dock to go, rename, delete and reorder; Ctrl+1..9 go to the first nine; kept in `<map>.bookmarks.json`. |
| 0084 | `cindersnotes.h`, `notes_core_test.cpp` | Right-click "Add note here (Adicionar nota)": text and a colour, pins on the map with a tooltip (View > "Show notes"), a dock with go to, edit, done and delete; kept in `<map>.notes.json`. |
| 0085 | `cindersmeasure.h`, `measure_core_test.cpp` | Tools "Measure (Medir)": click A and B; straight (Chebyshev) and Manhattan steps, the floor delta and the walking steps with and without diagonals (search box of 32 tiles margin, at most 512 a side); a line with the numbers; Esc or a right-click ends it. |
| 0086 | `cindersroomlib.h`, `roomlib_core_test.cpp` | Dock "Room and area library (Biblioteca de salas e áreas)": the repository folder picked once; the room chunks of `server/tools/areaplan/` read by our own xz (LZMA2) and OTBM chunk reader, a minimap preview, Place as a paste at the cursor that can be turned. Tile flags are not carried by the paste (counted), teleport destinations keep their coordinates, area plans are listed but need the planner first. The test also reads the 14 committed chunks from the repository root. |
| 0087 | `cinderslearnreview.h`, `learnreview_core_test.cpp` | Learn from Map opens "Review grounds (Revisar chãos)" first: every ground id of the box with its sprite, count and the learner's class, changeable to another class, a ground brush or "leave out"; the profile is learned from the reviewed tiles. |
| 0088 | `cindersemptytile.h`, `emptytile_core_test.cpp` | Tools "Place only on empty tiles (Só em tiles vazios)": scenario panel, full hunts, Lua noise ground and caves, spawn fill, river / lake, plateau and furnish skip a tile that already holds what they would write (a ground, items above the ground, a creature or spawn; a house tile never counts as empty), judged on the map before the run; "N tiles kept" in the status line. |

**Checked here.** The series 0001-0088 applies with `check_patches.sh`. The changed C++ passes `-fsyntax-only` against
the Qt 6.4 headers and the QML parses with `qmlformat`. The Windows build of `mapeditor-build.yml` (2026-12-04)
compiles the series 0001-0088. Not tried on a map yet.

## Follow-ups (O852)

Four gaps of the O850 tools, closed in patch 0089 by new code on top of the earlier patches. The rules are in
`editor/core/cindersfollowup.h` (no Qt) with the g++ test `mapeditor/tools/followup_core_test.cpp` (CI step "Map
editor follow-ups (O852)").

- **Link teleports (0069).** While B is picked, Esc cancels the pick, as a right-click does. The status line says so in
  English and pt-BR.
- **Hole and ladder (0069).** The hole and ladder ids are checked against the loaded item types first. The hole must
  exist and change the floor down; the ladder must exist, be usable (or be named a ladder) and change no floor. A
  refusal names the id and the reason; nothing is placed.
- **Check before saving (0074).** The safe spot core of 0075 runs on every floor with a spawn (at most 1024 x 1024
  tiles round the view). New rows: SPAWN_BLOCKED (error), SPAWN_STUCK and SAFE_SPOT (warnings), PILLAR and SPAWN_CAMP
  (info). "Open tool" opens the safe spot panel.
- **River brush (0063).** A bridge id the item types do not hold is replaced by a bridge picked by its name, with a
  note. 0 still means no bridge. The defaults read the heading from the name (horizontal, east, west / vertical,
  north, south), lowest id first; with no heading word, the first two plain bridges.

**Checked here.** The series 0001-0089 applies with `check_patches.sh`. The changed C++ passes `-fsyntax-only` against
the Qt 6.4 headers and the QML parses with `qmlformat`. Not built on Windows yet; not tried on a map yet.

## More tools (O853)

Six tools in patches 0090-0095, one each. Each has a pure core in `editor/core/` (no Qt) and a g++ test in
`mapeditor/tools/` (CI step "Map editor more tools (O853)"). Each has English and pt-BR text, a hotkey command, a
command palette entry and a card in the tools hub.

- **Save selection to room library (0090, `cindersroomsave.h`).** Select menu or right-click. Name and tags are asked.
  The entry and its chunk go to `<map folder>/<map name>.rooms/` (entries/ and imports/), in the format the library
  of 0086 reads. Saved rooms list first in the library dock, can be searched by tag and deleted. A map inside the
  repository folder is refused. Creatures, spawns, house ids and item text or contents are not kept: the status line
  counts them.
- **Region locks (0091, `cinderslocks.h`).** A lock is a rectangle of one floor. While it is on, the map reader puts
  every edited tile of it back when the edit ends and the status line says how many. Locks are made from the
  selection or in the Region locks dock, and kept in `<map>.locks.json`. View > Show locks draws them.
- **Show only (0092, `cindersshowonly.h`).** View > Show only: ground, borders, walls, decoration, items, creatures,
  spawns, zones, and presets (terrain, structure, decoration only, loot, creatures and spawns, ground only). Only the
  drawing changes; editing still sees every item. Show everything turns it off.
- **Fill enclosed area (0093, `cindersfloodfill.h`).** Tools menu or right-click, at the hovered tile. The region of
  the same ground (or no ground), closed by walls, blocking items or another ground, is filled with the palette's
  ground brush and bordered again, or only selected. An open region is refused ("it leaks"), as is one over 65536
  tiles.
- **Variety pass (0094, `cindersvariety.h`).** Select menu or right-click. A dialog asks the seed, the share and
  grounds and / or decoration. Each chosen item may be swapped for another variant of its ground brush or doodad
  alternate, by chance weight. Borders and walls are never touched. The same seed gives the same result.
- **Fix walls in selection (0095, `cinderswallfix.h`).** Select menu or right-click. Each wall piece gets the piece
  its neighbours of the same brush ask for, with the brush's own fallback. A piece already right is kept (windows and
  variants stay). Doors are never changed; a door out of line is counted.

**Dropped and replaced.** Autosave and recovery was asked for as 0093. The base editor has it already (Preferences,
autosave and the recovery offer at start), so 0093 is Fill enclosed area instead. The base Randomize Selection swaps
grounds only, unseeded, on every tile; the variety pass adds a seed, a share, decoration and the stack places.

**Left.** Undo and redo are not refused by a lock, a border at a lock's edge can stay old, and house entry changes are
not guarded. Show only does not change the minimap. The wall fix counts only neighbours of the same brush. All four
are closed by O861 (patches 0098-0100, "Follow-ups 2 (O861)" below).

**Checked here.** The series 0001-0095 applies with `check_patches.sh`. The changed C++ passes `-fsyntax-only` against
the Qt 6.4 headers and the QML parses with `qmlformat`. Not built on Windows yet; not tried on a map yet.

## New world in one click (O856)

File > "New world... (Novo mundo)" makes a whole map at once with the repository's world generator
(`server/tools/world_gen.py`, O855; server/README.md "World generator (O855)"). No map needs to be open. Also a card
on the tools hub (Generate), the command palette and the hotkey command `cinders_new_world`. Patch 0096.

**The form.** Preset: three realms (Terra, Ceu, Inferno), Terra alone, or Terra and Inferno. Size: small, medium or
large (continent box, city and hunt room sizes). Seed (1 to 2000000000). Each continent on or off. Hunts per
continent (2 to 16) and houses per city (1 to 8); 0 keeps the realm's own number. A name (the folder and file id is
made from it, accents folded) and an optional learned world profile (`world_learn.py`, O854). The dialog shows the
summary and the spec before it runs. The rules are in `editor/core/cindersworldgen.h` (no Qt), tested by
`mapeditor/tools/worldgen_core_test.cpp`; the same form gives the same spec bytes, and the medium three realms are
`server/tools/areaplan/world/examples/three_realms.json` but for its notes. `world_form_test.py` holds the vectors
(`world_form_vectors.json`, written by the core test with `--write`) to the generator's own spec check and builds the
small form.

**Where it writes.** The world goes to `<folder>/<id>`, a folder the user picks. That folder must be new or empty
and never the open map's folder: the open map is never touched. `<id>-spec.json` is written first, then the
generator writes `<id>.otbm`, `<id>-spawn.xml`, `<id>-house.xml` and the manifest `<id>.json` there and nowhere else.

**Which generator and Python.** In this order:

1. The package: `worldgen\` next to the editor (below): the generator files, `python\python.exe` and
   `luajit\luajit.exe`.
2. The repository folder of the room library (Tools > Room library, O851), with a Python named in the dialog or
   found on the PATH (`python3`, `python`, `py -3` on Windows) and luajit on the PATH.

Without a generator or a Python, the dialog writes the spec and `<id>-command.txt` (the exact command, LUAJIT set,
REM lines for what is missing) and shows the command. Run it by hand, then open the map.

**While it runs.** The generator runs as a separate process (QProcess) with `--progress`: its `PROGRESS` lines move
the bar and the status line (continent, city, sewer, hunt k of n, link caves, joining, writing, audit), the last log
lines show below. Cancel kills the process. When it ends the map opens in a new tab with its spawn and house files
(also Open world); QA errors are listed.

**Package.** `windows-package.yml` ships `mapeditor\worldgen`: the generator and the files it reads with the
repository layout (`mapeditor/worldgen_files.txt`, copied by `mapeditor/tools/pack_worldgen.py files`, with
`FILES.txt` of sha256), the Python 3.12.10 embeddable package with numpy 2.2.6 (the audits) and luajit.exe cross-built
with mingw from a pinned LuaJIT commit (`pack_worldgen.py runtime`; every download is checked against
`pack_worldgen.py pins`). The editor's updater copies only the files of its release zip, so it
keeps `worldgen\`; a newer generator comes with a newer package. Credits: `docs/CREDITS.md` (Python, NumPy, LuaJIT).
`pack_worldgen_test.py` builds a world from the pack alone and gets the same bytes as from the repository.

**Left.** Cancel kills Python; a luajit child of it may run a few seconds longer. The dialog does not pass
`--items-xml` or `--client-pair`: no beds in the houses and no Sky art (O857); the command line does both.
A large world takes minutes. The first two are closed by O861 (patch 0097, "Follow-ups 2 (O861)" below).

**Checked here.** The series 0001-0096 applies with `check_patches.sh`. The core test passes with `-Werror`, under the
address and undefined sanitizers and with clang. The changed C++ passes `-fsyntax-only` against the Qt 6.4 headers and
the QML parses with `qmlformat`. Not built on Windows yet; the mingw luajit.exe build and the package step have not
run yet (the workflow is manual).

## Follow-ups 2 (O861)

Five patches, 0097-0101: the limits left by O853 and O856, and one new tool for the world generator's pieces. Each
change has a pure core in `editor/core/` (no Qt) and a g++ test in `mapeditor/tools/` (CI step "Map editor follow-ups
2 (O861)", `-Werror` and the address and undefined sanitizers). Text is English and pt-BR.

- **New world: beds, the pair and Cancel (0097, `cindersworldrun.h`).** The dialog has a Client pair number and an
  items.xml row. The generator gets `--items-xml`: the file picked, else the editor's own `data/<version>/items.xml`,
  so the city houses get beds. It gets `--client-pair`: the number set, else the pair the loaded items show (server
  id 49264 of the ruined heaven: 97; 48606 of the Christmas decor: 93; 48564 of the cliff pieces: 83), so the Sky
  continent gets the ruined heaven art at pair 97. The dialog's notes say what was chosen and why. Cancel stops the
  whole tree: on Windows the generator joins a job object right after it starts (closing or terminating the job ends
  it and every luajit it started); elsewhere it runs in its own process group, which gets SIGTERM and, 1.5 s later,
  SIGKILL. The package list `mapeditor/worldgen_files.txt` also ships `area_planner.py` and `area_import.py` (for
  Generate here).
- **Region locks: undo, redo, edges, house entries (0098, `cinderslockguard.h`).** Undo and redo skip a locked tile:
  its snapshot leaves the step (the status line counts the tiles and houses skipped), the rest of the step runs. After
  an edit group, the ring of tiles just outside a lock on the current floor gets its borders made again when automagic
  is on, so a border at a lock's edge does not stay old; the locked tiles are not touched. Setting a house entry on a
  locked tile, or moving one off it, is refused with a status line.
- **Show only on the minimap (0099, `cindersshowmini.h`).** The minimap takes the colour of the topmost item Show only
  still draws that has one, so a filtered view and its minimap agree; the minimap cache is keyed by the filter. Export Minimap
  stays unfiltered.
- **Fix walls and doors (0100, `cinderswalljoin.h`).** Select menu or right-click, "Fix walls and doors...". Joins:
  Same brush (the rule of 0095), Related (the default: also a door or a lone pole of any wall brush, and every piece of
  a brush of the same family: the name in lower case without a number at the end and without damaged, broken, ruined,
  cracked, crumbling, mossy, burnt, old or worn), or Any wall. Doors: a door's line comes from its neighbours (west or
  east, north or south; a full line of two sides wins). A door out of line can be turned to the door of the same brush
  and type on the other line, the same open, closed and locked state first. Apply asks first ("Turn N doors out of
  line to the line of their walls?") with Turn them, Walls only and Cancel; a door with no twin is counted. Preview only
  counts; Apply is one undo step. The quick "Fix walls in selection" of 0095 stays.
- **Generate here (0101, `cindersgenhere.h`).** File > "Generate here... (Gerar aqui)", right-click, the tools hub
  (Generate), hotkey command `cinders_generate_here`. Select a box on one floor (24 x 24 to 200 x 200), pick a biome
  (the area planner's 14), a layout (Loop: a camp and three hunt zones in a ring; Chain: a camp and two zones in a row;
  Open: a camp and one large zone), a level band, a seed and a name. The box becomes an area plan
  (`chaos-area-plan/1`, origin 14800, 14800 on the box's floor); `server/tools/area_planner.py compile` runs as a
  separate process with Cancel (the same process tree code as 0097, `editor/map/mapview_cindersproc_p.h`), found beside
  New world's generator with New world's Python. When it ends well the box is emptied (one undo step; the area's rock
  is no tile) and the written OTBM is imported at the box with the offset box - origin, its tiles replacing the box's
  (another undo step). Locked regions keep their tiles. No spawns: Spawn fill (O850) after. The zone size of each
  layout comes from a table measured with the planner's own placement (seeds 1, 5, 99 and 12345); a layout that does
  not fit the box is refused before the run with the smallest square it takes. `generate_here_test.py` lays out every
  cell of the tables again with the planner and compiles the plans of `generate_here_vectors.json` (written by
  `genhere_core_test.cpp --write`): no validation or QA error, every tile inside the box.

**Left.** Undo skips a locked tile's snapshot for good: after the lock is removed, that step cannot bring the tile
back. The edge borders are made again on the current floor only, and only with automagic on. Generate here made one
floor with no water, plateau or building; phase 2 (O862) adds them. It needs the planner and luajit like New world;
without them it says what is missing and does not run. Link hunts and Teleport room came in O862.

**Checked here.** The series 0001-0101 applies with `check_patches.sh`. The five core tests pass with `-Werror` and
under the address and undefined sanitizers; `generate_here_test.py` passes with the real planner. The changed C++
passes `-fsyntax-only` against the Qt 6.4 headers and the QML parses with `qmlformat`. Not built on Windows yet; not
tried on a map yet.

## Link hunts, teleport room and Generate here phase 2 (O862)

Three patches, 0102-0104: the two tools O861 left out, and the planner's other parts in Generate here. Each has a
pure core in `editor/core/` (no Qt) and a g++ test in `mapeditor/tools/` (CI step "Map editor link hunts, teleport
room and Generate here phase 2 (O862)", `-Werror` and the address and undefined sanitizers). Text is English and pt-BR.

- **Link hunts (0102, `cinderslinkhunts.h`).** File > "Link hunts... (Ligar hunts)", right-click, the tools hub
  (Generate), hotkey command `cinders_link_hunts`. Two areas on one floor: two hunt zones of `<map>.zones.json` (O850),
  or a selection of exactly two parts (8-connected; the two largest). They are joined on foot the way the world
  generator joins two hunts of a continent: a hole in each area and a cave one floor below between them, a ladder under
  each hole. The core picks the hole spots of each area by the generator's rule (a walkable, clear tile whose eight
  neighbours are walkable and clear, off the protection zone, spawn centres, floor changes, teleports, house tiles and
  locked regions, nearest the other area first) and marks the tiles of the floor below the cave may not cover (any tile
  already there). `server/tools/link_hunts.py` (beside `world_gen.py`, found like New world's generator) compiles the
  cave with `world_gen.link_plan` and `compile_or_fail` (a cave biome, a level band, a seed), refuses a cave that
  would cover a busy tile, picks the ends by the generator's own test, and writes one OTBM at the map's positions: the
  hole tiles hold only the hole (8972), the cave's ladders are 1386. The editor imports it with no offset in the merge
  mode, one undo step. Too far apart (a cave over 200 a side) is refused before the run.
  `linkhunts_core_test.cpp --write` writes `link_hunts_vectors.json` (east and west, north and south, a busy floor
  below); `link_hunts_test.py` runs those requests through the real tool and reads the OTBM back.
- **Teleport room (0103, `cindersteleroom.h`).** File > "Teleport room... (Sala de teleporte)", right-click, the tools
  hub (Generate), hotkey command `cinders_teleport_room`. Select the room (5 x 5 to 64 x 64, one floor). Destinations:
  hunt zones (the walkable tile nearest the zone's middle), bookmarks (O851), and typed lines "Name; x, y, z" (at most
  60). Each teleport (1387) stands on a walkable, clear tile on the odd rows and columns of the box, so a lane runs
  between any two; the arrival (the walkable lane tile nearest the middle) and its neighbours stay free; the teleport
  back takes the southmost place nearest the middle and goes to a bookmark or a typed position; the rest take the
  destinations in reading order. Each teleport can get a map note with its destination's name (O851). Refused when the
  room has fewer places than teleports. Lay the teleports is one undo step; the notes go with it since O865.
- **Generate here phase 2 (0104, `cindersgenhere.h`).** The form adds: monsters of the pool (two bounty pool monsters
  of the level band, themed by the biome with the world generator's words, on every hunt zone as `world_gen` spreads
  them: max(2, zone tiles / 45) a zone, packs of 2 from 4 on, respawn 90 s), a lake in the last hunt zone (O739, radius
  2-3), a plateau (O744: one of 8-10, height 1, one ramp, in the field of the Open layout grown to a ragged room of
  min(W - 24, 36) x min(H - 12, 36)), 0-2 buildings in the camp grown round them (O740: a house of 6 x 6, or a shop of
  8 x 7 with two floors above) with 0-2 floors above, and a second floor below (a ragged zone under the first hunt zone,
  joined by stairs). The rules come from runs of the real planner with seed retries: a plateau needs an open biome,
  the Open layout, a box of 40 x 40 or more and a floor other than 0 and 8; water needs an open biome; one building
  needs 40 x 40, two buildings or a shop 70 x 56; floors above stay below the top floor (underground, below the ground
  floor); a second floor not on floor 15. `server/tools/generate_here.py` runs in place of `area_planner.py compile`:
  it adds the spawns (`--spawns`), tries the plan's seed and then seed + 7919 k as `world_gen.compile_or_fail` (at
  most 12 in all since O865, the seed kept is printed) and writes the planner's files and `<id>-plan-used.json`. The editor empties
  the floor below too with a second floor, and imports the spawn file with monsters and the house file with buildings.
  With every option off the plan is the O861 one byte for byte. `genhere_core_test.cpp --write` adds a "phase2" row to
  `generate_here_vectors.json` (each option alone, then all of them); `generate_here_test.py` compiles each through
  `generate_here.py` with no QA error and finds its parts in the compile.

`mapeditor/worldgen_files.txt` ships `generate_here.py` and `link_hunts.py` with the generator.

**Left.** Done in O865 (section "Follow-ups 3 (O865)"): plateaus of height 2 in every layout, 1-3 lakes, a village
in a hunt zone, the teleport room's notes in its undo step, a chain of hunts in one run.

**Checked here.** The series applies in order (each patch is one commit of the editor tree on 0001-0101). The three
core tests pass with `-Werror`; `link_hunts_test.py` and `generate_here_test.py` pass with the real tools;
`pack_worldgen_test.py` passes. The changed C++ passes `-fsyntax-only` against the Qt 6.4 headers and the QML passes
`qmllint` with no syntax error. Not built on Windows yet; not tried on a map yet.

## Follow-ups 3 (O865)

Four patches, 0105-0108: what O862 left, and one fill for every hunt zone. Each has a pure core in `editor/core/` (no
Qt) and a g++ test in `mapeditor/tools/`. Generate here and Link hunts run in the O862 CI step (the header parts of
0105 and 0107 applied on the 0101 and 0102 headers); the two new cores in "Map editor follow-ups 3 (O865)". Both
steps use `-Werror` and the address and undefined sanitizers. Text is English and pt-BR.

- **Generate here phase 3 (0105, `cindersgenhere.h`).** Three more options. A plateau in every layout: the Loop's
  ridge, the Chain's far end or the Open field grows to a ragged room for it, of height 1 or 2 (a second tier on top,
  the planner's 17 x 19 footprint). Lakes 1-3: each in a hunt zone of its own where one is free (plain zones first,
  then the village's, then the plateau's); lakes that share a zone take its diagonals (NE, SW, NW, SE, a quarter off
  the middle) so they stay apart. A village of 2-4 houses (6 x 6, no floor above) inside a hunt zone, out of the camp:
  the Loop's hollow, the Chain's middle, the Open field, its zone grown round them (10 a house, 2 x 2 for four).
  The box sides each option takes were measured with the real planner and the seed retries: a plateau 44 / 64 / 40
  (Loop / Chain / Open), of height 2 60 / 80 / 50 and never on floors 0, 1, 8 or 9; a village 64 / 56 / 46; two lakes
  in one zone 12 x 12, three 16 x 16; the Open field holding two of plateau, village and lakes 60 a side. Refused:
  lakes, plateau and village together outside the Loop; an Open plateau of height 2 with water, a village or a second
  floor. The stairs of a second floor go down from a hunt zone without the plateau and the village. One lake, the Open
  plateau of height 1 and every option off keep the O862 plan byte for byte. `generate_here.py` tries 12 seeds (a
  plateau of height 2 needs a clear middle some routes cross). `genhere_core_test.cpp --write` adds the "phase3" row of
  `generate_here_vectors.json` (11 plans); `generate_here_test.py` compiles each with no QA error and checks the
  plateau's floors and ramps, the lakes (count, 8 apart), the houses in their zone and the floor below.
- **Teleport room undo (0106, `cindersnoteundo.h`).** Ctrl+Z on the Teleport room's step takes its notes off the
  list with the teleports; Ctrl+Y puts both back. The notes (`<map>.notes.json`) are no map data, so a ledger records
  which undo step wrote which notes and reads only the map's undo, redo and edit operation counts: a step pushed since
  it last looked clears the redo stack (the undone notes are forgotten), the oldest steps trimmed at the undo limit
  shift it, a map loaded clears it. An undo takes off the newest copy of each note (text, colour, place); a note the
  mapper deleted is skipped. `noteundo_core_test.cpp` drives it with a fake undo stack of the editor's rules.
- **Link hunts chain (0107, `cinderslinkhunts.h`).** Two more sources: "A chain of hunt zones" (the numbers of the zone
  list in the order typed, "1, 3, 4") and "A chain of the selection's parts" (from the part farthest from the middle,
  each next the nearest). 2-8 areas, one floor; each area and the next get a hole, a cave one floor below and the
  ladders, the way one link joins two. Errors: the form's once, each link's named "Link k:". The floor below is read
  round every cave. `link_hunts.py` takes the request (schema `cinders-link-hunts-chain/1`) and compiles the links in
  turn (seed + 7919 k, id `<id>_<k>`): the cave tiles of the links before are busy (their view frames are not), a
  spot within 2 tiles of a hole made before is dropped, so a middle area gets two holes apart; two caves need about
  17 tiles between the holes of a middle area. One OTBM, one undo step; a link refused refuses the chain, named.
  The vectors add three rooms in a row, four in a bend, and a chain blocked under its second link.
- **Fill all hunts (0108, `cindersfillhunts.h`).** Tools > "Fill all hunts with monsters (Preencher todas as hunts com
  monstros)", next to "Fill with spawns...". Every hunt zone of `<map>.zones.json` gets the spawn fill of O850 on each
  of its floors, only on its own walkable tiles, with the monster menu's bounty pool monsters of its level band (the
  spawn fill's rule round the band's middle when fewer than 3 lie in it), at density 2.5, one undo step. Skipped and
  named: no level band, over 512 a side, creatures in it already, no area. Each zone and floor gets its seed from the
  run's seed, its name and the floor, so a zone added later leaves the others as they were.

**Left.** The fill takes the spawn fill's defaults (no form: the Fill with spawns dialog sets them per selection).
A chain is one floor. The village's houses have no floor above.

**Checked here.** The series applies on the pinned upstream (`check_patches.sh`, 0001-0108). The core tests pass with
`-Werror` and the sanitizers; `generate_here_test.py`, `link_hunts_test.py` and `pack_worldgen_test.py` pass with the
real tools. The changed C++ passes `-fsyntax-only` against the Qt 6.4 headers and the QML passes `qmllint` with no
syntax error. Not built on Windows yet; not tried on a map yet.

## Scenario words and shaping tools (O883)

Ten patches, 0140-0149. **Numbering:** O881 takes the numbers after 0110 and O882 takes 0120 onward, so O883 starts at
0140; the gap 0111-0139 is theirs (`check_patches.sh` applies in name order, a gap is fine). Eight pure cores in
`editor/core/` (no Qt), each with a g++ test in `mapeditor/tools/`, and two UI patches. The CI step is "Map editor
scenario words and shaping tools (O883)" (`-Werror`, the address and undefined sanitizers). Text is English and
pt-BR. Ideas come from editor videos only, written by us; no code of another editor was read.

Batch A, scenario words (the scenario panel of O824):

- **"+ create" a concept (0140, `cindersconceptstore.h`).** A prompt word the table does not know gets a "(+ criar)" chip.
  A click drafts a concept of the map with the palette pick in the list its kind needs (a path word is a path, the
  rest a patch) and saves it to `<map>.concepts/<key>.json` beside the map. Format `"cinders-concept"` version 1:
  key, kind (ground, patch, path, decoration, spawn), names en / pt, words, weighted `grounds`, `doodads`, `walls`,
  `creatures`, density, share, width, colour. The "Concepts (Conceitos)" button opens the concept editor: "+ Concept",
  the table concepts read only (Copy makes a user copy), tabs Grounds / Doodads / Walls / Creatures, a filter, the
  palette pick added with a weight (added to when it is there), Remove, Delete. A user concept never shadows a table
  word. **Joined with O881 (queue integration):** O881's core is `cindersconcept.h` (0111), so this one is
  `cindersconceptstore.h` (namespace `cinders_concept_store`, test `conceptstore_core_test.cpp`). Both write
  `<map>.concepts/` with `"format": "cinders-concept"`, version 1, and read each other's files. An O881 area concept
  (`"schema": "cinders-concept/1"`, learned ground / stack / wall objects) shows here read only, its ground, stack
  and wall piece ids weighted by share; its word works in the prompt, Copy makes an editable user copy, and the file
  is written back exactly as read. O881 reads a user concept as ground parts by weight with its doodads on every
  ground; keys either reader does not know are kept and written back. The O883 save call is
  `cindersUserConceptSave` (O881 has `cindersConceptSave(name)`).
- **Houses from a plain prompt (0141, `cindershouseprompt.h`).** "casa com cama e tocha", "2 houses, L-shape, 2
  floors", "pequena casa redonda com telhado": square, L or round, small or big, one or two storeys (stone stairs up
  north, the stairs ground above), beds of two tiles, torches on the north and west walls, a table and a chair when
  furnished, the roof ground over the top storey. Every wall piece by the map tile audit's wall rule
  (`cinders_tile::wallPiece`, the door a gap in its run), the door in a straight wall with its outside free. The
  house tiles stop under the roof: the roof storey of a one-storey house is no house tile. After Apply the borders of
  each house's ground floor and the ring round it are laid again. The house tiles, door and entry come from the house maker (0070), so the house audit rules
  hold. Apply registers each house with the next free id and the first town, its rent, tiles, door ids and entry.
  A house word with no bed, torch or roof word gets beds and a roof; "sem telhado" leaves the roof out.
- **Monster words (0142, `cindersmonsterword.h`).** Monster names in a plain prompt become spawns: "grass with pig
  spawn", "floresta com elfos", "3 wolf spawns, level 10". Names from the hunt menu of `cinders_scenarios.json`
  (bounty_pool.lua) and its pt-BR aliases (`"hunts"` `"aliases"`, `HUNT_ALIASES` of gen_editor_scenarios.py: lobo,
  urso, porco, elfo, aranha ...); plurals fold. "level N" keeps 0.7-1.3 x N (the 3 nearest when fewer). Spawns by the
  spawn fill of O850 on the generated walkable tiles, off the floor changes and the edge, 8 apart.
- **Regenerate one layer (0143, 0144, `cindershunt.h`, `cindershuntlayer.h`).** 0143 gives each layer of a full hunt
  (O845) its own seed; 0 takes the hunt's seed, so a hunt without them is the hunt it always was. After a full hunt
  the panel shows ticks Base terrain, Mountain, Tunnels, Stairs, Spawns and "Refazer marcados": the ticked layers get
  a new seed, the rest keep theirs, the layers drawn on a ticked one move with it (named). Only the cells that differ
  are written, one undo step; the new spawns replace the area's old ones.

Batch B, shaping tools (the brush bar under the brush size):

- **Rotate selection (0145, `cindersrotate.h`).** "↻ 90°" and "↺ 90°": the selected tiles turned round
  the selection's centre, per floor. Ticks Chão (ground too), Itens (border and wall pieces to their turned slot,
  other items by their rotate cycle, the mirror tables of 0065), Bordas (re-border the moved tiles and the ring),
  Paredes. No border piece is turned: with Bordas the borders of the box and of the ring round it are laid again
  by the map tile audit's border rule (`cinders_tile::borderize` on our ground table); a tile whose ground or a
  neighbour's the table does not know goes to the editor's border logic. With Paredes every wall of the box and the
  ring takes its piece by the audit's wall rule (the exact node of a full brush). A locked tile (0091) or another house's tile refuses the
  whole turn, named. The selection follows the turn. One undo step.
- **Mountain brush (0146, `cindersmountain.h`).** Clicks add stroke points, a double-click or "Lay mountain" raises
  it: the rock face on this floor, the top one floor up. Ramps 1-3 use the plateau rule of 0064 (O744 stairs, every
  top tile reached); ramps 0 lays the shape with no stairs. Stone or earth cliff faces and lip pieces of pair 83
  (gen_cliff_art.py, items 44564-44605) when the loaded items have them, else the gravel set; never a bare dark
  strip. The full hunt (0143) lays the same cliff faces under its floors above and the lip round the top, by the
  plateau face rule, when the items have pair 83. A stroke beside an old
  mountain joins it. Size 1-12, organic edge. One undo step a stroke.
- **Diagonal walls (0147, `cindersdiagwall.h`).** "Diagonal steps": a click sets the start, the next the end. The stair
  of wall pieces is 4-joined, each piece by the map tile audit's wall rule from its neighbours on the stair and the
  walls of its family on the map (a door is a gap; a full brush takes its exact node); a brush with "diagonals"
  pieces in brushes.json lays them on a pure diagonal. "Snap to 45°". Locked and house tiles are skipped and named;
  an old wall beside the stair takes the piece of its own brush its new neighbour asks for.

**Left.** Houses take the first town; a map
without towns gets the houses without a town. The mountain brush's top ground has no picker in the bar yet (the
option `top` takes a ground brush name; without it the default top). Rotate turns per floor, not across floors.

**Checked here.** The series applies on the pinned upstream (`check_patches.sh`, 0001-0149, rebased on 0111-0125). The core
tests pass with `-Werror` and the sanitizers. The changed C++ passes `-fsyntax-only` against the Qt 6.4 headers and
the QML passes `qmllint` with no syntax error. Not built on Windows yet; not tried on a map yet.

**Walls and borders (owner follow-up).** The scenes of the cores (houses, rotate, mountain, diagonal stair, full hunt)
were written as OTBM and run through `audit_map_tiles.py` (orphan borders, wall pieces, doors, roofs), a check of
the border rule itself and `audit_houses.py`. Before the fix: 2 wall mismatches on the diagonal stair, 4 in the
houses, 11 roof share findings (the roof marked as house tiles), 40 bare rock edges in the hunt and 20 tiles of the
rotated block against the border rule. After: none. The core tests hold each case.

## Batches C and D (O884)

Eighteen patches, 0170-0187: the rest of the map editor catalog of the owner's recordings, built from what the frames
show. Twelve pure cores in `editor/core/` (no Qt), each with a g++ test in `mapeditor/tools/` run with `-Werror` and
the address and undefined sanitizers (CI step "Map editor batches C and D (O884)"); then the map view side (0182),
the menus (0183) and two dialogs (0184). Labels are English and pt-BR.

- **Join neighbours (0170, `cindersjoinedge.h`).** A new area is joined to the map round it. A ring of tiles round
  the box is read: where a road, a river or a ground touches the box. A road or river that ends on the ring is paired
  with the nearest crossing of its kind (a river never on its own side), or led to the same kind inside the area; a
  road with nothing goes to the middle, a river goes across. Routes are A* with a seeded wiggle and go round blocked
  tiles. The ring's grounds feather 3 tiles into the area. One summary line.
- **Regenerate checked (0171, `cinderslayerregen.h`).** The generator draws an area from one seed, so one layer
  cannot be drawn alone. The area runs again with a new seed and only the checked layers come from the new run:
  ground, mountain, tunnels, stairs, spawns. Mountain, tunnels and stairs go together (one holds the others). Old
  spawns on tiles that stay are kept.
- **Auto-analyze map (0172, `cindersautoanalyze.h`).** Tools > "Auto-analyze map (Analisar mapa)": clusters of
  creatures (10 tiles apart at most, 6 or more) become hunt zone proposals with a box and a margin, a level band from
  the monster menu's levels (p10 x 0.85 down to a ten, p90 x 1.2 up to a ten) and a name. A cluster that lies mostly
  in a zone is skipped; a large one is split. "Add as hunt zone (Adicionar como zona de caça)" keeps them.
- **Hunt extractor (0173, `cindershuntextract.h`).** Tools > "Extract hunt to template...": each hunt zone to
  `<map>.templates/<id>.json` (format `cinders-hunt-template/1`): size, floors, level band, monsters, creature
  positions from the box, walkable tiles, density.
- **Hang wall pieces (0174, `cindershangables.h`).** Select a room: the hangables of a decor kit
  (`decor_kits.json` roles `wall_h`, `wall_v` and their light roles) go on its walls, 4 apart, a light every third,
  seeded; pieces hung already count. One undo step.
- **Hint chips (0175, `cindershints.h`).** The keys of the tool in use at the foot of the status bar, at most four,
  state first. Tools > "Show hint chips" hides them.
- **Live monsters (0176, `cinderswander.h`).** The in-game preview's creatures wander round their spawn: step time
  from the speed, a radius, walkable tiles only, health bar colours like the game client, fixed 25 ms slices.
- **Polish (0177, `cinderspolish.h`).** Ten icons drawn in code, a preset store with a name and an icon per kind
  (`cinders-presets/1`, QSettings), the Original toggle (the mapper's own words next to the reworded ones) and a short
  two-note sound made in code as a WAV.
- **Border Design, New Ground, New Wall (0178, `cindersborderdesign.h`).** Tools > "New Ground..." shows the 12 border
  slots on a grid: the outer ring and the inner corners. "Inverted" turns the design inside out: each piece moves to
  the other side and the block is saved as the inner border. New Wall takes the horizontal, vertical, corner and pole
  pieces. Check lists the faults; Save writes the brush through the brush store (the brushes.json format of 0054).
- **Cave hunt (0179, `cinderscaveopts.h`).** Tools > "Cave hunt... (Caverna...)": the script pack's noise cave
  (`noise_terrain.lua`) with new options: noise or cellular automata with a fill share (0.30-0.70), a second ground and
  its chance, the smallest and largest room kept, 0-2 floors above and below. Five presets with icons, the mapper's
  own after them. Generate writes `cinders_cave_run.lua` into the pack folder and runs it; Apply is one undo step.
  The Lua side is in `server/tools/editor_scripts/cinders_editor.lua`; with the defaults the cave is byte for byte the
  one of before (`server/tests/editor_scripts_test.lua`).
- **pt-BR item names (0180, `cindersitemnames.h`).** The status bar reads "Grass #4526 (grama)". The item files have
  English names only and the repository has no pt-BR item name list, so this is a small table of its own: the common
  grounds, walls, doors, lights and our 12 ground brushes. Other names get the word of their last ground word, marked
  "~". Tools > "Item names in pt-BR" turns it off.
- **Generate in hunt zone (0181, `cinderspolyarea.h`).** Tools > "Generate in hunt zone": the hunt zone under the
  selection (its boxes and polygon, the zone's own even-odd rule at tile centres) becomes the selection, cut to 316 a
  side, so every generator takes it as its mask. A grid of 8 x 8 cells lights in row order with the progress. This may
  overlap with another worker's zone generation in O883; this one only reads the zone file of 0073.

**Follow-up (0185-0186, `mapview_cindersfollow.cpp`).** The cores above get their buttons.

- **Join neighbours (Continuar vizinhos).** A tick in the scenario panel (full hunts too) and in Generate here, on by
  default. The scenario runs it on the generated area before it is kept: a road becomes the path concept, a river the
  water concept, the ring's grounds feather in. Generate here runs it on the box after the import, as one more undo
  step: a road or water tile takes the scenario table's ground, a feathered tile the ring's ground; locked tiles stay.
- **Regenerate checked (Refazer marcados).** After a generation. Cave hunt: three layer ticks (rock shape, grounds and
  second ground, floors above and below) and the button; the ticked layers get new seeds, the others keep theirs
  (`cinders_editor.lua` takes `groundSeed` and `floorsSeed`; 0 is the shape seed, so the cave of before is unchanged).
  Generate here: three ticks over the stages (base terrain, water and decoration; plateaus, buildings, stairs and other
  floors; spawns) and the button. The box is kept before the run; the new run goes in on a new seed; then every cell
  of a stage not ticked goes back to the last run, spawns by the core's rule. That is one more undo step after the
  import. The full hunt's "Refazer marcados" of the scenario panel is O883's (patch 0144); this one is the cave's and
  Generate here's only, so a merge keeps one button per panel.
- **Live monsters (Monstros vivos).** View > "Live monsters". In the in-game preview the placed monsters within 30
  tiles of the walker walk inside their spawn's radius (3 with no spawn), with their walk phases, names and the full
  health bar. No combat. NPCs stand. Off puts every monster back on its tile.
- **Original.** A button beside "Reformulate prompt" once a prompt was reworded: it shows the words typed, a second
  click the new words.
- **Sound when done.** Tools > "Sound when done", off by default, also in the Cave hunt dialog. The build links no Qt
  Multimedia, so the sound is the platform beep (what QApplication::beep calls, through GuiPrivate); no new link
  dependency. The WAV of 0177 stays for a later build with Qt Multimedia.
- **Progress grid.** The scenario's reveal waves and Generate here's planner lines (`HereProgress`: monsters chosen,
  each refused seed, the QA lines, the written file, the kept seed) light the grid over the area. Tools > "Show the
  grid while generating" turns it off; it goes 1.5 s after the end.
- New Ground and New Wall in the Tools menu now open the right mode of the Border Design dialog.

**Walls and borders review (0170, 0174, 0178, 0179, 0181, 0187).** Every wall and border piece these cores write was
checked against the map lint (`cindersmaplint.h`, held to `audit_map_tiles.py`: ORPHAN_BORDER, WALL_MISMATCH). Each
fix has a test that failed on the core before it.

- **Join neighbours.** `seam()` makes the border pieces round the seam again: every area cell and every ring cell
  that touches the area, by `borderize()` over the joined window (the 12 pieces by neighbour mask). The pieces of the
  ground that stood in the box before go; the ring's grounds stay. Shores come from the same window with the ring's
  water counted as water, so a river that runs on over the seam has no shore across itself (the scenario's own rule
  counted outside the area as land). The scenario's area cells get them in the result; the ring's water tiles when
  the scenario is kept (`cindersSeamShore`). Generate here borders every tile of the box edge and of the ring row
  round it, not only the tiles the join changed, and lays the seam's shores in the same undo step. Test: a road
  plaza replaced by sand had orphan and missing pieces with the old ring; after `seam()` the lint finds none and
  every piece is the expected one.
- **Hang wall pieces.** A face must draw the straight piece of its side: wall on both sides along the line and none
  across it, doors counted as wall (the editor's wall rule joins them). Corners, T joins, line ends drawn as poles,
  doors and windows (an item whose name holds "window") take nothing. The seed moves a whole run by one tile, and no
  two pieces of a line come closer than the spacing, across runs too. Test: 60 seeds on a room with a T join, a
  window and a free wall line; the old core put pieces on the window, the line ends, and closer than the spacing.
- **Border Design, New Ground, New Wall.** A new ground's border needs all 12 pieces. A new wall needs its
  horizontal, vertical, corner and pole pieces. The draft fills the full slots 4 and 8 too: the editor's half slot
  rule drew a pole for a wall with a neighbour east only or south only, where the lint wants a straight piece.
  `resolveWall()` mirrors the editor's rule; on all 16 masks the draft now draws what the lint wants (the old draft
  failed 18 tiles). The inverted slots are checked by quadrants: an edge flips to the other edge, an outer corner to
  the inner corner of the opposite direction.
- **Cave hunt and a hunt zone.** "Only in the selection (Só na seleção)" hands the selection (a hunt zone after
  "Generate in hunt zone") to the script as a mask of rows (`maskRows`). The script writes the mask's tiles only and
  keeps the mask's edge solid on every floor, so the cave's walls close at the polygon's edge. Apply
  (`cindersCaveApply`) borders every written tile and the ring round it, floor by floor; the script lays grounds
  only, and before this nothing bordered the cave.

**Left.** A regenerate of Generate here is two undo steps (the import, then the cells put back). The live monsters walk at the speed 220
(the creature list has no speed). The progress grid moves while Generate here's window is open; with it closed the
grid shows the start and the end only. The cave's borders are one more undo step after its tiles. Windows are found
by item name; a window item named otherwise takes a piece.

**Checked here.** The series applies on the pinned upstream (`check_patches.sh`, 0001-0187; 0182-0187 rebased on 0111-0149 in the queue integration). The core tests pass with
`-Werror` and the sanitizers. `mapview_cindersmore.cpp`, `mapview_cindersrules.cpp`, `mapview_cindersfollow.cpp`,
`mapview_cindersgenhere.cpp`, `mapview_scenario.cpp` and `ingamepreviewscene.cpp` pass `-fsyntax-only` against the
Qt 6.4 headers; the QML passes `qmllint` with no syntax error. Not built on Windows yet; not tried on a map yet.

## Editor ideas from a video (O902)

Three patches, 0188-0190. The owner sent recordings of another map editor. The ideas were written down in words
and built our own way; no code of that editor was read. Nothing here calls an outside AI or web service.

**Gap table.** What the recordings show against what our editor had before O902.

| # | Idea | Before | Now |
|---|------|--------|-----|
| 1 | Generator panel: prompt box, concept chips, tabs | have (scenario panel 0017, concepts 0111) | modifier chips added under the prompt (0189) |
| 2 | Generate 4x with progress, V1-V4 picker, hover, keys 1-4, Enter, Esc, Discard, PgUp / PgDn, 1x-4x, Regenerate | partial: saved concepts only (O881) | done for scenario prompts and full hunts (0189) |
| 3 | Live 20 x 20 preview map with floor tabs | missing | done (0189) |
| 4 | One click "Beautiful borders" | have for a selection (0123) | one click on the last generated area (0189) |
| 5 | Container card on hover, item labels with counts, creature names and health bars, corner minimap | partial: icon tooltips; names and bars (0060), minimap dock | card and labels done (0190) |
| 6 | Floors 1-7, X / Y go to, layer list, WFC button, undo of a whole generation | have (upstream, 0042, 0122, one undo step) | no change |
| 7 | Waterfall over two floors with Upper / Lower tabs | missing | not built: no waterfall items in our pair yet |
| 8 | Seed on the version, floors badge, +4, dashed outline | missing | done (0189) |
| 9 | Selection size "29 x 21 SQM" | missing | done (0190) |
| 10 | Hover label "ID 4608 · deep water", NPC names | name in the status bar (0180), NPC names (0060) | hover label done (0190) |
| 11 | Border design, New ground / New wall, palette tabs, scenario button, Ctrl+Click generate with mountain | have all but Ctrl+Click (0178, upstream, 0017) | Ctrl+Click done (0290, 0293; "Batch E (O955)") |
| 12 | Background map load with a progress card and Cancel | have (upstream loading overlay) | no change |

**Cores (0188).** `editor/core/cindersvariants.h`: the seeds of 1-16 versions (V1 keeps the panel's seed, +4 goes on
with the same list), the picker keys (1-4, Enter, Esc, PgUp / PgDn inside the shown version's floors), the texts in
English and pt-BR ("Generate 4x" / "Gerar 4x", "V2 · Seed #N" / "Semente", "Ground" / "Térreo", "Floor +1" /
"Andar +1", "Below 1" / "Subsolo 1"), the dashed outline of the area, the 20 x 20 floor map by majority and the prompt
chips (river, road, lake, mountain, forest, ruins, beach, caves; "+ with river" / "+ com rio"). `cinderstilecard.h`:
the tile card (topmost container first, "name · ID n · used/cap", contents with stack counts, nested containers,
"Empty container" / "Recipiente vazio", "+N more items", "+N more container on tile", the position), the hover label
of a tile with no container, the item labels merged by id and the selection size in SQM. Tests:
`mapeditor/tools/variants_core_test.cpp` and `tilecard_core_test.cpp` (CI step "Map editor variations and tile card
(O902)", `-Werror` and the sanitizers).

**Variations (0189).** The scenario panel and the full hunt get "Variations (Variações)": 1x 2x 3x 4x and
"Generate Nx". The generator keeps its result in the map view, so the versions are made one after the other on the GUI
thread, one per event loop turn, not on threads. A floating bar over the map shows V1-Vn with the seed in the tooltip,
the shown version's seed and floors badge. Hover or keys 1-4 draw a version over the map with a dashed outline; Enter
or "Confirm Vn" makes it again from its seed and writes it like Apply, one undo step; Esc or Discard drops them;
PgUp / PgDn walk its floors; "+4" adds four more. The keys work only while the bar shows. "+" is left to the floor
hotkey. The panel shows the shown version's picture and a 20 x 20 map per floor tab. "Beautiful borders (Bordas
bonitas)" runs the artisanal borders of 0123 over the last area written by Apply or Confirm.

**Tile card (0190).** Hovering a tile with a container shows the card; any other tile shows "ID 4608 · deep water".
View > "Item labels (Rótulos dos itens)", off by default, names loose items with counts ("Gold coin 14x"). View >
"Selection size" draws the box size at its corner. View > "Tile card" turns the card off. `ItemsXmlReader` now reads
`containerSize`.

**Checked here.** `check_patches.sh` applies 0001-0190 on the pin. Both core tests pass with `-Werror` and the
sanitizers. `mapview_cindersvariants.cpp`, `mapview_cinderstilecard.cpp`, `mapview_scenario.cpp`, `otbreader.cpp`,
`itemsxmlreader.cpp` and the moc output of `mapview.h` pass `-fsyntax-only` against the Qt 6 headers. `qmlformat`
parses the changed QML. `CindersVariantBar.qml` and `CindersTileInfoLayer.qml` load and run in the `qml` runtime on
fakes. **Not checked:** no full or Windows build, `ScenarioDialog.qml` not loaded at runtime, the keys not tried
against the other shortcuts or text fields, not tried on a real map.

## Magic wand, replace items and before / after (O913)

Six patches, 0191-0196. The owner described three tools of a map editor in a video. The ideas were written down in
words and built our own way; no code of another editor was read. Nothing here calls an outside service.

**Brush wand (0191, 0194).** Select > "Magic wand (wall or ground brush)" or Alt+W turns the tool on; Esc turns it
off. A click selects the tiles joined to the clicked one by their sides (4 neighbours) that share its wall brush, or,
on a tile with no wall, its ground brush (a ground with no brush matches by item id). A wall stops a ground flood
unless "Walls close a ground area" is off. Area % (25, 50, 75, 100) keeps that share of the flood, nearest first in
breadth-first order; Alt+scroll steps it while the tool is on. A plain click replaces the selection, Ctrl+click on a
tile outside the selection adds, Ctrl+click on a selected tile removes. The status bar says "1,234 tiles selected
(wall stone wall: 12 of 24, 50%, added)". The flood stops at 1024 tiles a side and 131072 tiles. The older W wand of
0121 (same item ids) stays as it was.

**Replace items (0192, 0195).** Select > "Replace items...", the right-click menu or Alt+R on a selection, else on the floor shown in
view. Two tabs, Walls and Grounds, each with its count. The From list names the brushes found with their tile counts;
the To list is searched by name or id and shows the pieces of each brush; a double-click replaces. Walls: "Auto-align"
picks each new piece by the wall fix rules (0095, 0100) from the neighbours that hold the new brush or are about to;
a door stays a door of the new brush, matched by type, open and locked state, else the nearest door; a tile with no
matching piece is left and counted. Grounds: "Auto-borderize" lays borders again on the ring round each changed tile,
on the floor shown only; "Randomize" picks the ground's weighted variants seeded by position. One undo step. Locked
tiles (0091) are refused and counted in the result line.

**Before / After (0193, 0196).** View > "Before / After...", or the right-click menu on a selection or a tile. The
box is the selection's box on the floor shown, else the visible area, at most 160 tiles a side (cut round the
middle). Before is the map file on disk (as loaded or last saved, read into its own reader like Compare maps, 0077)
or a snapshot taken with "Take snapshot". Both pictures are drawn from the item thumbnails, 32 px a tile: no light,
no creatures. The window lays them one over the other with a line to drag or scroll, the labels BEFORE and AFTER,
the box size, the floor and "N tiles changed" from the map compare core. Nothing on the map changes.

"Re-borderize around" was already in the Tile group of the right-click menu (0015, 0120); the three new entries sit
next to it.

**Checked here.** The three core tests (`wandarea_core_test.cpp`, `brushreplace_core_test.cpp`,
`beforeafter_core_test.cpp`) pass with `-Werror` and the sanitizers on the headers cut from the patches (CI step
"Map editor magic wand, replace items and before / after (O913)"). 0191-0196 apply with `patch -p1 --fuzz=0` on a
tree of 0001-0190 rebuilt here and give the edited tree byte for byte. The new and changed C++ files pass
`-fsyntax-only` against the Qt 6 headers; `qmlformat` parses the changed QML. **Not checked:** `check_patches.sh`
against the pin (no clone of the pin here), no full or Windows build, not run on a map.

## Menus in groups

Two patches, 0197-0198. The View and Tools menus had about sixty entries each in one flat list, every label
"English (pt-BR)", and both ran off the screen. Now each has a short top level and submenus:

- **View:** Command palette, Cinders tools, Show palette, Show minimap, Zoom In / Out / Normal, then
  Map layers (grid, client box, waypoints, wall outlines, pathing; creatures, their animation and names, Live monsters;
  spawns, houses and the zone toggles), Floors (shade, lower floors, floors above and their darkness), Light (light,
  sources, strength and its style, coverage and its target), Overlays and cards (tooltips, Tile card, Item labels,
  Selection size, Placement effect, Spawn Density Map and its thresholds, Show only, Before / After), Notes and
  bookmarks (bookmarks, Go to bookmark, notes, room library, region locks), Weather, Status (FPS, Work Timer, Activity,
  In-game preview window).
- **Tools:** Numbered zones, then Generate (the generators, Scenario Panel, Cave hunt), Hunts (hunt zones, analyze,
  extract, generate in zone, fill all hunts, hunt route; spawns edit and fill, Check Reach, safe spots), Learn and auto
  (Learn from Map, auto-complete, auto-organize, auto rules and their groups, learn sample, fill by example, auto
  brushes), Brushes (river, plateau, symmetry, smooth edges, thin decoration, light this area; New Ground / New Wall,
  hang wall pieces; place only on empty tiles), Selection (fill / select enclosed, make house, replace and swap,
  furnish room, floor links, measure), Check (map errors, statistics, IDs, compare maps, teleports graph, towns),
  Settings (hint chips, pt-BR item names, sound when done, grid while generating, Menu language), and the Tileset &
  Brush Manager.

Every action keeps its id, hotkey, check state, enabled rule and handler; only its place and its label change. Each
label is in one language: the right-click menu's language (0120, QSettings `cindersContextMenu/lang`), also set in
Tools > Settings > Menu language. The words of the menu bar itself (View, Tools, File, ...) stay English. Labels are
at most 40 characters. The English words are the old labels, so the tools hub's Open and the hotkey list still match
them.

**Core (0197).** `editor/core/cindersmenus.h` holds both menus as one ordered table (entries by their hotkey command
id where they have one, submenus, separators) with the English and pt-BR words, the label in a language, the lookup of
both words from a label as shown, the layout rules (keys unique, both languages, 40 characters, at most 18 entries a
menu, separators only between entries) and the menus as indented lines.

**Menus (0198).** MainMenuBar.qml builds the same tree, each label `menuBar.mt(key)` (MapView.cindersMenuText). The
command palette walks submenus as before and takes both words of an entry from MapView.cindersMenuWords; the entries
filled at run time (Show only kinds and presets, auto rule groups) carry both in `cindersWords`. So every entry is
still found by its English and its pt-BR words. The tools hub's paths name the new submenus.

**Checked here.** `menus_core_test.cpp` passes with `-Werror` and the sanitizers on the header cut from 0197 (CI step
"Map editor menus in groups"); `menu_groups_patch_test.py` holds 0198 to the core: every hotkey id, shortcut, check,
enabled, visible and handler line the old menus had is put back (counted), every label is a row of the core and every
row is used once, no two-language label is left; with `SRC_TREE` it reads the View and Tools menus of the patched
MainMenuBar.qml as a tree and holds it to the core's rows, separators included (run here on the pin with 0001-0198).
`check_patches.sh` applies 0001-0198 on the pin. `mapview_cindersmenus.cpp` passes `g++ -fsyntax-only` against the
Qt 6 headers of a Linux machine and `qmlformat` parses the changed QML. **Not checked:** no full or Windows build, not
run in the editor.

## Map search (O933)

Two patches, 0199-0200. One dock finds things on the whole map or in the selection: Search > "Map search..."
("Busca no mapa..."), Ctrl+Alt+F, or the command palette. Ctrl+Shift+F was taken by Replace Items, so the hotkey is
Ctrl+Alt+F (rebindable in the hotkey list as "Map search"). The entry sits in the Search menu next to Find Item and
Jump to Item; the View and Tools groups of 0197-0198 are unchanged.

**Kinds.** A picker holds seven kinds; the box under it takes what to find:

- **Text**: words written on a sign, a book or a letter, or in an item's description. Case does not count, accents
  are folded ("sao" finds "São"), runs of spaces and line breaks count as one space.
- **Action id**, **Unique id**, **Depot id**: one id ("2001"), a range ("1000-1999"), a list ("100, 200-210"), or empty
  for any id other than 0.
- **Item**: server ids and ranges as above, else words of the item's name ("forcefield").
- **Creature**: words of a creature's name on a spawn; empty lists every creature. NPCs say so.
- **Teleport**: by destination. Empty: every teleport. "x, y, z": one tile ("0, 0, 0" too); each part may be a
  range ("1000-1100, 900-950, 7"); six numbers are two corners of a box. The tick "Only destinations off the map"
  (or the words off / fora) finds destinations of 0,0,0, a floor above 15, or outside the map's width and height.

Every item is searched, the items inside containers too, at any depth; the label of a nested one names its
containers ("letter (2598) "Welcome..." in backpack > bag > chest").

**Run.** The tiles that can hold an answer are copied under the data lock (only tiles with a creature for Creature,
only tiles with item attributes for the id, text and teleport kinds), then a worker thread runs the core: a progress
bar, Cancel (or Esc in the box) stops it between tiles. Results come sorted by floor, y, x and the place of the item
on the tile, whatever the order of the map's tiles; the first 5000 are listed and the status line counts them all
("12345 results, the first 5000 listed"). A double-click on a row (or Enter) centres the view on the tile and
makes that tile the selection. Export writes the list to a text file: a header with the kind, the input and the
scope, then "x, y, z<TAB>label" a line. Nothing on the map changes.

**Words.** The dock, its kinds, hints, errors, labels and the export follow the right-click menu's language
(QSettings `cindersContextMenu/lang`, also Tools > Settings > Menu language); the menu entry too. The dock remembers
its side, kind, scope and the off-the-map tick (QSettings group `cindersMapSearch`) and sits after the Region locks
dock among the later docks.

**Core (0199).** `editor/core/cinderssearch.h`: parse, fold, match over a plain tile and item model (containers by an
explicit stack, no recursion limit), the selection scope, the Job with its cancel flag and progress, the collector
that keeps the first N by order, labels, status line and export text. **Dock (0200).**
`mapview_cinderssearch.cpp` (`cindersSearchStart / Cancel / Rows / Jump / Export / Texts`, signals
`cindersSearchProgress` and `cindersSearchFinished`), `CindersSearchPanel.qml`, the Search menu action and the hotkey.

**Checked here.** `search_core_test.cpp` passes with `-Werror` and the sanitizers (CI step "Map editor map search
(O933)"): parsing of every kind and its errors, text without case or accents, a letter three containers deep and a
chain 2000 containers deep, ids by range and list, items by id and name, teleports at 0,0,0, in a box, off the map
with and without the map size, depot ids, creatures and NPCs, the selection limit, cancel before the first tile,
progress, the same results in the same order with the tiles reversed, the first 10 of 1000 kept, the labels, status
line and export in both languages. `check_patches.sh` applies 0001-0200 on the pin, and `patch -p1 --fuzz=0` in
order on an export of the pin gives the edited tree byte for byte; `menu_groups_patch_test.py` with `SRC_TREE` still
passes. `mapview_cinderssearch.cpp` passes `g++ -std=c++17 -Wall -Wextra -fsyntax-only` against the Qt 6 headers of
a Linux machine and `qmlformat` parses the changed QML. **Not checked:** no full or Windows build, not run on a map.

## Audit fixes and paint mask (O934)

Four patches, 0205-0208. The numbers 0199-0204 are left free on purpose: the Map search work takes the next numbers
after 0198, and this series starts at 0205 so the two do not clash. The gap is fine; the patches apply in name order.

**Audit fixes (0205, 0207).** Five checks the map lint did not make, shown in the Map errors panel (0050) beside the
lint rows when "Audit fixes" is ticked, each with a fix:

| Check | Fix |
|---|---|
| A monster (not an NPC) on a protection zone tile | Fix takes it out of the spawn |
| An item id the client data has no look for | Fix removes those items, after a confirm |
| A walkable island no one reaches from the temples, a start at the cursor, or by stairs and teleports when ticked (the reach core of 0061, the floor shown) | Fix clears the island after a confirm, or Select only selects it |
| A corpse or decaying leftover lying on the map (a decaying moveable item, or one named as remains) | Fix removes it |
| A teleport to 0, 0, 0, off the map or to a place with no tile | Fix selects it only (never deleted) |

Every row has Fix (an island also Select); Fix all fixes the kind picked in the filter. A fix is one undo step. Tiles
of a region lock that is on (0091) are refused and counted. An item that changed since the scan is left. After a fix
the panel scans again and the log says the count before and after ("Corpse or decaying leftover: fixed 9 of 12 (3 locked
tiles refused); before 15, after 6."). The islands look at the floor shown: the selection's box on it, else the whole floor, at most 1024 x 1024
round the view centre. The texts are in English and pt-BR.

**Paint mask (0206, 0208).** Tools > Selection > "Paint mask", Shift+M, also in the command palette. Turning it on
copies the selection into the mask (an empty selection is refused). From then on every manual brush stroke and the
eraser write only inside the mask; "Mask also the floor above" lets a stroke write one floor up of the masked tiles
too. The mask is a copy, so it stays while the selection changes; loading a map turns it off. A stroke's tiles
outside the mask go through the edit guard of the region locks: the reader keeps them and the status says
"N tiles outside the mask kept". The guard asks the mask only during a brush stroke, so tools, undo and redo are not
held by it. The overlay draws the mask's rim, a faint wash inside and the floor above; the status bar says
"Mask on: N tiles" ("Máscara ligada: N pisos").

**Checked here.** `auditfix_core_test.cpp` and `paintmask_core_test.cpp` pass with `-Werror` and the sanitizers on
the headers cut from the patches (CI step "Map editor audit fixes and paint mask (O934)"). `check_patches.sh` applies
0001-0208 on the pin, and `patch -p1 --fuzz=0` in order gives the same tree. `menu_groups_patch_test.py` with
`SRC_TREE` holds the two new menu rows of 0208 (it now reads the core rows of the tree it checks). The new and
changed C++ files pass `g++ -fsyntax-only` against the Qt 6 headers of a Linux machine; `qmlformat` parses the
changed QML. **Not checked:** no full or Windows build (the editor needs a newer Qt than this machine has), not run
on a map. A `mapeditor-build.yml` run is still needed.

## View polish (O939)

Two patches, 0240-0241. View > "View polish" ("Acabamento da vista") holds four entries; every one is off by default
and only changes what the view draws, never the map, the undo list or the saved file.

- **Wind sway (Balanço do vento).** Trees, bushes, tall grass, reeds, ferns and the like move a few pixels sideways.
  An item sways when its name has one of the words of the core (tree, palm, bush, grass, reed, fern, ...) and none of
  the "still" words (dead, stump, log, trunk, fallen, stone, ...), and it is not a ground, a pickupable item, a
  hangable or a wall, door or border piece of the brushes. Each tile has its own phase, so a wood does not move as
  one block; a tree swings up to 3 px each way, grass 2, at strength 100; the trunk row of a tall tree moves a third
  of its crown. The time moves in steps of 120 ms: on each step only the built chunks that hold swaying items are
  built again (the way "Animate creatures" of 0060 does it), so the cost follows the trees on screen.
- **Ground particles (Partículas do chão).** A light layer over the map view: leaves drift over grass and moss, dust
  is blown over sand, embers rise over lava, flakes fall over snow and ice. The family comes from the words of the
  tile's ground name. Under a roof (floors 0-7) there are none; under 8 px a tile there are none. The spawner runs
  fixed 25 ms slices with a seeded generator, so the same tiles and time give the same particles whatever the frame
  rate, and it never holds more than 400 (a full layer drops new spawns, it does not queue them).
- **Creation effect themes (Efeito de criação).** The reveal of the scenario panel's "Animate creation" (waves over
  the new area and a sparkle on each tile, O824 and the staged hunt reveal of O845) in four themes: **Sparkle**
  (Brilho) is the reveal of before, wave for wave and step for step, and stays the default; **Fade** (Esmaecer) shows
  the tiles in a scattered seeded order with no sparkle; **Rise** (Subir) goes from the south edge up, each sparkle
  coming up 12 px into its place; **Sweep** (Varrer) goes from west to east. A full hunt keeps its stages; the theme
  orders the waves inside each stage.
- **Frame time overlay (Tempo de quadro na tela).** Top right of the map view: the mean time between the map view's
  frames of the last second, FPS and the worst frame ("16.7 ms · 60 FPS · worst 21.0 ms"; pt-BR "16,7 ms · 60 FPS ·
  pior 21,0 ms"), "idle" when no frame came for a second. The host editor's "Show FPS" (View > Status) stays as it
  was.
- **View polish settings... (Ajustes do acabamento...).** A small panel in the map view: the two toggles with the
  wind strength and particle density sliders, the four theme buttons and the frame time toggle. Esc or × closes it.

The words follow the right-click menu's language (QSettings `cindersContextMenu/lang`, also Tools > Settings > Menu
language); the command palette finds the entries by both words, and the four commands are in the hotkey list
(unbound). The values are kept in the app settings (`cindersWindSway`, `cindersWindStrength`,
`cindersGroundParticles`, `cindersParticleDensity`, `cindersRevealTheme`, `cindersFrameTime`).

**Core (0240).** `editor/core/cindersviewfx.h`: `classify`, `swayOffset`, `cellOffset`, `family`, `Particles`
(configure, setTiles, advance, dots), the themes (`wave`, `stepMs`, `sparkles`, `riseOffset`), `FrameClock` and
`frameText`, the words. The patch also adds the View > View polish rows to `cindersmenus.h` (0197).
**UI (0241).** `mapview_cindersviewfx.cpp` (sway classification cache, chunk tracking and the step tick), the sway
offset in `appendItemQuads` (`mapview_chunks.cpp`), the theme in `applyScenario` (`mapview_scenario.cpp`) and the
Rise lift in `renderCollectEffectInstances`, `cindersgroundfxitem.cpp` (QML type `CindersGroundParticles`, a scene
graph layer like the weather layer), the frame clock in `MapRhiView::countFrame`, `CindersViewPolishPanel.qml`, the
menu in `MainMenuBar.qml`, the layer, overlay and panel in `MapWorkspace.qml`.

**Live view broadcast.** Not done: the pinned upstream has no live collaborative mode (no host / join of a map
server; `editor/core/activityservice.h` only reports a mapper's activity to a team server), so a read-only spectator
join had nothing to join. Co-op editing is a separate task.

**Checked here.** `viewfx_core_test.cpp` passes with `-Werror` and the sanitizers on the header cut from 0240 and the
0197 menu core with the 0240 rows applied (CI step "Map editor view polish (O939)"); `menus_core_test.cpp` passes on
that patched core too, and `menu_groups_patch_test.py` with `SRC_TREE` reads the tree's own `cindersmenus.h`, so
the new submenu is held to its rows. `check_patches.sh` applies 0001-0241 on the pin. The changed C++ files except
`maprhiview.cpp` (QQuickRhiItem is not in the local Qt 6.4 headers) pass `g++ -std=c++20 -fsyntax-only -Wall -Wextra`;
`qmlformat` parses the changed QML. **Not checked:** no full or Windows build, not run on a map, the sway's chunk
rebuild cost not measured.

## Town builders and dungeon styles (O937)

Three patches, 0220-0222. Tools > Generate holds two new entries after "Cave hunt...": "Town builder..."
("Construtor de cidade...") and "Dungeon styles..." ("Estilos de masmorra..."). Both are in the command palette in
English and pt-BR. They open one dialog for the box of the selection on this floor, in the Generate here way:
Preview shows the plan as coloured marks, Build lays it in one undo step, Cancel drops the marks.

**Town builders (0220).** `editor/core/cinderstown.h`, seven kinds:

- **Walled capital** (box at least 50 x 50): a city wall with a gate in the middle of each side, a street inside the
  wall, a cross of streets 3 wide, a plaza round the centre with a statue, a temple, a depot and two shops in the
  plaza's corners with their doors on the cross, houses on the grass between.
- **Open trade town** (44 x 44): the same without the wall, and market stalls in rows on the plaza.
- **Street grid** (20 x 20): streets of 1-4 tiles every 8-40 tiles, houses in the blocks.
- **Depot** (7 x 7): 1-60 lockers on the back and side walls, each facing the floor; booths with two-deep dividers
  or an open hall; the door on any side. When fewer lockers fit, the log says how many.
- **Temple** (7 x 8): the altar at the back, the temple position marked two tiles in front of it, pillars in a wide
  temple, benches facing the altar with the aisle kept, the priest's spot.
- **Shop** (6 x 7): a counter, the shopkeeper's spot behind it, shelves at the back.
- **House district** (12 x 12): N houses (0-40) in tidy rows with a street in front of the doors.

Houses come from the house prompt core of patch 0141 and the house maker of 0070: furnished or empty, 1 or 2
storeys, beds, real house tiles. Rooms and the plaza can be a protection zone. Items are our data: the counter,
bench and bookcase of `building_families.json`, the altar, pillar, statue and torches of `decor_kits.json`, the
flagstone, jade tile and meadow grass of `cinders_brushes.json`, the stone walls and wood doors of the area planner,
the stock depot lockers. The same seed gives the same plan; another seed gives other house plans.

**Dungeon styles (0221).** `editor/core/cindersdungeon.h`, six styles: BSP rooms joined by corridors, a backtracking
maze with a treasure room at its far end, cellular-automaton ruins (caves with broken room outlines), Voronoi
chambers with openings, drunkard-walk catacombs with 3 x 3 burial rooms, and a hybrid of rooms and caves. Pockets
under 6 tiles are filled and the rest joined by tunnels. Walls ring the built floor; a door stands where a corridor
meets a room and leads on at both sides. The entrance stairs sit near the middle of the south side, the exit stairs
on the farthest tile, both by the area planner's stair brush: stone stairs up north with a wall or rock north and a
clear landing south, the stairs ground one floor up, the arrival north of it. The chest goes to the farthest room.
A box of 16 x 16 to 256 x 256.

**Rules both keep.** Every walkable tile is reached, checked by the reach core of patch 0061 (stairs as links for a
dungeon); a plan that leaves one out is refused, never laid. Refusals and notes are English and pt-BR.

**Dialog (0222).** `mapview_cinderstown.cpp` (`cindersTownTexts / Preview / Confirm / Cancel`),
`CindersTownDialog.qml` (QSettings group `cindersTown`) and its tool host. A town builder refuses a box with a locked
or a house tile, because it lays the whole box. Its houses become real houses: house tiles, doors with their door
ids, the house list with entry and rent. Lockers take the depot id of the map's first town. Protection zone tiles
get the flag. The temple position, NPC spots and the market are map notes in the same undo step. The tick "Set the
temple position on the town" also sets it on the first town; Ctrl+Z does not undo that call, and the log says so. A
dungeon keeps locked and house tiles as they are and makes the rest of the box rock with the dungeon cut in it. The
stairs ground goes one floor up, with a floor for its arrival when that tile has no ground. A ground of a ground
brush takes a variant of its brush by position; an id items.otb does not know is left out and counted.

The dungeon style pick lives in this dialog, not in the cave dialog: the cave hunt dialog stays as it was.

**Checked here.** `town_core_test.cpp` and `dungeon_core_test.cpp` pass with `-Werror` and the sanitizers (CI step
"Map editor town builders and dungeon styles (O937)"). Town: every kind at several sizes and six seeds built with
full reach, no cell left out, no overlap between houses and buildings, wall pieces; the same plan for the same seed;
the least size of each kind builds and one tile less is refused; 192 x 192 builds; locker counts, booths and hall,
lockers facing floor, PZ on and off; doors on all four sides; altar, temple mark, NPC spot; capital, trade town,
grid widths, house counts, storeys, furnishing; the ids of `itemsOf`. Dungeon: every style at 16 x 16 to 100 x 80
and twelve seeds with full reach by the reach core and by a plain flood, the stairs rule, doors in walls with their
run, closed edges and wall pieces; style traits; the same seed gives the same plan and another seed another; a keep
mask leaves exactly the masked cells; 256 x 256 for every style; refusals; the ids of `itemsOf`.
`check_patches.sh` applies 0001-0222 on the pin; `menu_groups_patch_test.py` with `SRC_TREE` passes.
`mapview_cinderstown.cpp` passes `g++ -std=c++20 -Wall -Wextra -fsyntax-only` against the Qt 6 headers of a Linux
machine. **Not checked:** no full or Windows build, the QML not loaded, not run on a map.

## Spawns, creature editor, paste borders and floor swap (O938)

Nine patches, 0230-0238: five pure cores (0230-0234) and four UI patches (0235-0238). Every entry sits in a group of
the Tools menu of 0197-0198 with a row of its own in `cindersmenus.h`, so it shows in the command palette in English
and pt-BR; its dialog follows the menu language (QSettings `cindersContextMenu/lang`). Each edit is one undo step,
and a locked tile (region locks, 0091) is refused or left out.

**Group nearby spawns.** Tools > Hunts > "Group nearby spawns..." ("Agrupar spawns próximos..."). The spawns whose
centre is selected, and the creatures inside them, are covered again by as few spawns as a greedy cover finds, each of
radius up to the largest radius set (12 at most, 25 x 25). Every creature stays on its tile with its respawn time;
only spawn centres move. A new centre goes on a tile that exists first. A locked centre stays, and no new centre is put
on a locked tile. With "Give a spawn to creatures that have none" the selected creatures outside every spawn are
covered too. Preview says spawns before and after; Group writes it.

**Auto first spawn.** Tools > Hunts > "Auto first spawn" ("Spawn automático"), a toggle kept in the settings
(`cindersSpawnTools/autoFirstSpawn`, off by default). A creature placed by the creature brush on a tile no spawn
covers grows the nearest spawn of the floor to reach it (radius up to 12, its centre not locked) instead of making a
spawn of radius 1 there. With no spawn in reach the brush makes one as before.

**Creature editor.** Tools > Hunts > "Creature editor..." ("Editor de criaturas..."). Name, NPC, an outfit look type
or an item look, head / body / legs / feet (0-132, each with its swatch), first and second addon, and a mount look
type. The preview draws the outfit from the loaded client files with its colours: the mount under the rider, the rider
in the mounted pose when the outfit has one, then the base and each addon worn, in four facings. A look type the
client lacks says so. "Add to palette" keeps the creature in the creatures list of the client profile (the file the
creature palette reads, `data/<version>/creatures.xml`); "Export creatures.xml..." writes the whole list to a file.
`CreatureStore` now reads and writes `lookaddons` and `lookmount`, only when set, and the older creature manager keeps
them when it saves a creature.

**Borderize on paste.** Tools > Brushes > "Borderize on paste" ("Bordas ao colar"), on by default
(`cindersPasteBorder/on`). After Ctrl+V the pasted tiles of the floor shown and a ring of one tile round them get their
borders laid again, inside the paste's own undo step. **Borderize visible area** ("Bordas na área visível"): every tile
in view of the floor shown, one undo step, refused above 500 x 500 tiles.

**Swap floors.** Tools > Selection > "Swap floors..." ("Trocar andares..."). The selected columns of floor A and floor
B change places: items in their order with their attributes, tile flags, house, zones, the spawn centre and the
creature. By default the floor shown and the one above (Z - 1; from floor 0 the one below); any two floors can be
picked. A column with a locked tile on either floor stays as it is, an empty pair is skipped; the report counts both,
the spawns moved, and spawns that held creatures outside the selection (those creatures stay where they are).

**Auto brush grid.** Tools > Learn and auto > "Auto brush grid..." ("Grade de brushes automáticos..."). The proposals
of the last auto brush scan (0054-0055, the panel's or one made here) in a table: kind, name, confidence, items and
count, a click on a heading sorts (again: the other way). Each row is accepted or rejected; "Accept the sure ones"
takes every row at or above 90 %. "Weights" opens the row's items and border pieces with their weights (1-10000),
changed in place in the proposal. "Import accepted" writes the accepted rows through the auto brush import of 0055. A
new scan clears the choices.

**Cores.** `cindersspawngroup.h`, `cinderscreatureedit.h`, `cinderspasteborder.h`, `cindersfloorswap.h`,
`cindersdoodadgrid.h`. **UI.** `mapview_cindersspawngroup.cpp`, `mapview_cinderscreatureedit.cpp`,
`mapview_cinderspasteborder.cpp`, `mapview_cindersfloorswap.cpp`, `mapview_cindersdoodadgrid.cpp`, the dialogs
`CindersSpawnGroupDialog.qml`, `CindersCreatureEditorDialog.qml`, `CindersFloorSwapDialog.qml`,
`CindersDoodadGridDialog.qml`, the creature brush, `commitPasteAt`, `CreatureStore`, the menu rows and the hotkey list.

**Checked here.** `spawngroup_core_test.cpp`, `creatureedit_core_test.cpp`, `pasteborder_core_test.cpp`,
`floorswap_core_test.cpp` and `doodadgrid_core_test.cpp` pass with `-Werror` and the sanitizers (CI step "Map editor
spawns, creature editor, paste borders and floor swap (O938)"). The menus step now applies the rows of later patches on
the cut core, and `menu_groups_patch_test.py` holds every later row to one label (with `SRC_TREE`, the tree to its own
core). `check_patches.sh` applies 0001-0238 on the pin. The changed C++ files pass `g++ -fsyntax-only -Wall -Wextra`
against the Qt 6 headers of a Linux machine, `moc` reads `mapview.h` and `creaturestore.h`, and `qmlformat` parses the
new and changed QML. **Not checked:** no full or Windows build, not run on a map.

## Notes board, highlights, bundles and layouts (O936)

Eight patches, 0210-0217: four cores with tests and four UI patches. Every word follows the right-click menu's
language (QSettings `cindersContextMenu/lang`); menu entries carry their English and pt-BR words. Nothing here changes
the map, except the notes file next to it.

**Notes board (0210-0211).** The notes of `<map>.notes.json` get a status (to do, in progress, done), a colour tag
(the dock's seven colours, each with a name), an author (the "Author" field of the dock, QSettings
`cindersNotes/author`), created and updated times and a status history (from, to, when, who). A note can hold an area
box on its floor: "Area from selection" in the card's detail, "Remove area", "Select the area". The file is version 2: every
field of version 1 is still written, so an older editor reads the notes and skips the new fields; a version 1 file
reads as before (a done note is done, the others to do). The Notes dock opens as a board (Board / List buttons):
three columns, a card dragged to another column takes its status and its place, filters by colour tag, author and
a word, "Show boxes on the map" draws the boxes, a double-click goes to the note.

**Special item highlight (0212-0213).** View > Overlays > "Highlight special items" draws a tinted outline round the
tiles that hold an item of the list and coloured dots on the minimap. "Special items list..." edits the list, one rule
a line: `ID` or `LOW-HIGH`, an optional `#rrggbb`, an optional label (`1548 #ff40ff invisible wall`); `;` starts a
comment; bad lines are named by their line number and left out. The default list comes from the loaded items: names
with invisible, magic wall, forcefield or blocker, one colour each, and items with no client look in red.
"Show action and unique ids" (key U, rebindable) labels items with `A:1000`, `U:2001`. The list is kept in QSettings
`cindersHighlight/rules`.

**Project bundle (0214-0215).** File > Export > "Export project bundle..." writes `<map>.cindersbundle/` into a chosen
folder: `bundle.json` and the files. It holds the brushes of `brushes.json` that differ from stock (a snapshot
`brushes.stock.json` is made next to it at the first export; until then every brush goes), the My Palettes groups,
the quick bar stamps, the concepts, the saved rooms and the hunt templates of the open map. File > Import > "Import
project bundle..." reads one: the plan comes first (added, renamed, skipped, already the same) by the rule for a taken
name, Rename (`lava (2)`) or Skip; "Import" then merges the brushes (the brush store reloads), copies the files beside
the map, and adds the palettes and stamps through the editor's own lists. The bundle is a folder, not an archive.

**Workspace (0216-0217).** The palette's item menu has "Pin to quick bar" (the item, or every selected cell): a Pinned
strip sits at the top of every quick bar, at most 24, kept in QSettings `cindersQuickBar/pinsJson`. A click picks the
pin, a right click unpins it, a drag along the strip moves it; "Clear pinned" empties it. View > Workspace lists the
presets: Compact (no Cinders docks), Complete (tools hub, map search, notes, bookmarks and map errors on the right),
then the user's own; "Save layout as..." and "Delete layout". The editor is a QML scene with no saved window state,
so a layout holds the dock prefs of the Cinders docks (shown, side, width, float place), and a user layout also the
palette (collapsed, width) and the in-game preview (shown, side). Kept in QSettings `cindersWorkspace/presetsJson`.

**Cores.** `cindersnoteboard.h` (with a part of `cindersnotes.h`), `cindershighlight.h`, `cindersbundle.h`,
`cinderslayout.h`. **UI.** `mapview_cindersnotes.cpp`, `mapview_cindershighlight.cpp`, `mapview_cindersbundle.cpp`,
`mapview_cinderslayout.cpp`, `CindersNotesPanel.qml`, `CindersHighlightDialog.qml`, `CindersBundleDialog.qml`,
`MapOverlay.qml`, `minimapview.cpp`, `QuickPaletteBar.qml`, `PalettePanel.qml`, `MainMenuBar.qml`, `EditorScene.qml`.

**Checked here.** `noteboard_core_test.cpp`, `highlight_core_test.cpp`, `bundle_core_test.cpp` and
`layout_core_test.cpp` pass with `-Werror` and the sanitizers (CI step "Map editor notes board, highlights, bundles
and layouts (O936)"). `check_patches.sh` applies 0001-0200 and 0210-0217 on the pin; `menu_groups_patch_test.py` with
`SRC_TREE` still passes. The new `.cpp` files pass `g++ -fsyntax-only` against the Qt 6 headers of a Linux machine and
`qmllint` parses the changed QML. **Not checked:** no full or Windows build, not run in the editor; a drag from the
palette grid onto the quick bar is not there (the item menu pins).

## Live co-op mapping (O940)

Two patches, 0250-0251. Several people edit one map at the same time over the network.

**Host.** File > Co-op > "Host session..." ("Hospedar sessão..."): port (8171 by default), password, max users (2-32,
the host counts), display name. The map shown is the session's map and stays the truth. The panel shows the host's own
addresses: people on the same network join at one of them.

**Join.** File > Co-op > "Join session..." ("Entrar em sessão..."): host address, port, password, display name, "Join
read-only". The host's map arrives in chunks (the line says "Receiving the map: N %"), is unpacked to a folder
`cinders-coop-*` under the system temp folder and opens in a new tab. It needs the same client data as the host's map.
The copy stays there after the session; Save As keeps it elsewhere.

**Edits.** Every undo step (and every undo or redo) is sent as the tiles before and after, the same snapshots the undo
system keeps. The host gives each edit the next number and every copy applies them in that order. If a tile changed on
the host before an edit reached it (the hash of "before" differs), the host refuses those tiles and sends back its own
state: the editor puts the tile back and the status says how many were corrected. Others' edits do not enter the local
undo history; an own undo is sent like any edit and is checked the same way.

**Presence.** The other users' cursors on the floor shown, a frame and a name tag in their colour, the last chat line
as a bubble for 6 s. The co-op panel (File > Co-op, or View > Notes and bookmarks > "Co-op users and chat"): the users
with host and read-only tags; the host ticks a user read-only or kicks them (a kicked address is refused for the rest
of the session); a click on a user lists their last 50 edits with "Go"; the chat. The tile card adds "Last edit: Name
(#N)". The status bar says "Hosting on port N, M users" or "In Name's session, M users".

**Locks.** The host's region locks (0091) hold for every user. Tools > Selection > "Co-op: lock the selection for me"
locks the selection's box for this user (8 at most, 1024 tiles a side); the others see it in the owner's colour and
cannot edit there. The editor's guard refuses those tiles before they change; a read-only user cannot edit at all.

**Protocol.** Frames of "CO", the protocol version, a type and a 32-bit length; 16 MiB a frame, a map bundle of at most
512 MiB, names of 32 characters, chat lines of 500, 65536 tiles an edit. A bad frame closes that connection. The
password never goes on the wire: the host sends a salt and a nonce, the client answers an HMAC-SHA256 proof over both
nonces with a PBKDF2 key of the password, and the host proves the same back. Five wrong passwords from one address in
a minute are refused for the rest of the minute. The texts follow the right-click menu's language
(`cindersContextMenu/lang`), English or pt-BR.

**Network and risks.** Use it on a local network. Over the internet the host must forward the port on its router, which
opens it to anyone who finds it. The traffic is not encrypted: the map and the chat can be read on the way; only the
password is protected. Use a long password, host only while you need it, and stop hosting when done. A tunnel or VPN
between the users is safer than a forwarded port.

**Not synced.** The house list, towns, waypoints and map properties go with the map when a user joins, but changes to
them during the session are not sent; tile flags, items, spawns and house tiles are. The host's map is written to a
temporary recovery copy each time a user joins, which takes a moment on a large map.

**Checked here.** `coop_core_test.cpp` passes with `-Werror` and the sanitizers on the header cut from 0250 (CI step
"Map editor live co-op (O940)"): SHA-256, HMAC and PBKDF2 vectors, frames and their round trips, malformed and
oversized frames refused, the join and the password challenge (the password not in any byte sent), the try limit,
ordering and conflicts, read-only and lock refusals, the map in chunks with edits queued meanwhile, kick, presence,
chat, a fuzz loop, and a session over real TCP sockets on 127.0.0.1. `check_patches.sh` applies 0001-0251 on the pin
and gives the edited tree byte for byte; `menu_groups_patch_test.py` with `SRC_TREE` holds the two new menu rows. The
new and changed C++ files pass `g++ -fsyntax-only` against the Qt 6 headers of a Linux machine and `moc` of
`mapview.h` compiles; `qmlformat` parses the changed QML. **Not checked:** no full or Windows build (the editor needs a
newer Qt than this machine has), never run between two editors.

## Quest and lore (O941)

Two patches, 0260-0261. Tools > Hunts > "Quest and lore..." ("Missão e lore...") is also in the command palette in
English and pt-BR. It makes a small quest for one area: the selection's box on this floor, or a hunt zone of 0073.

**Prompt.** A few words in English or pt-BR, such as "plague 4 steps kill collect level 300" or "maldição 3 passos
falar". A tone word picks the voice: ash (the default), curse, plague, war, frost, sea, shadow, relic or beast. A
number before "steps" / "passos" sets the count, one after "level" / "nível" the level. Kind words (kill, collect,
reach, talk and their pt-BR words) are asked first. Unknown words are listed in the log and ignored.

**What it makes.** Everything comes from the seed, the prompt and the area. The same input gives the same quest, in
any order of the tiles. Another seed gives another quest.

- A quest name from the tone's titles and places.
- 3-5 steps. Kill names the most common monster of the area and a count. Collect names a pickupable item seen there.
  Reach names a walkable spot, near a landmark when one has a name. Talk names an NPC of the area. No kind comes twice
  in a row. With two spots or more the first step is a reach; the last is a talk when an NPC stands there, else a kill.
- A short lore text in English and pt-BR, with pt-BR contractions done right.
- A sign at the start, the walkable spot nearest the middle of the south edge, and a book near the last step, both
  with the lore text. The ids are the lowest readable items whose names hold "sign" and "book", or the ones typed in.
- Map notes for the sign, the book and each step, through the notes core of 0084, in one colour.
- A server quest skeleton: `<map>.quests/<key>.lua`, the step shape of `mainquest_config.lua` (key, chapter, level,
  minutes, conditions count / visit / talk, title, hint and done texts in a `T(en, pt)` pair). It goes beside the map,
  never into `server/`; a person copies and finishes it.

**Text.** Only the word tables of `cindersquestgen.h`, written for this project. No network call, no generator.

**Dialog (0261).** `mapview_cindersquest.cpp` (`cindersQuestTexts / Preview / Confirm / Cancel`),
`CindersQuestDialog.qml` (QSettings group `cindersQuest`) and its tool host. Preview shows the outline, the Lua and the
step places as marks. Build needs a saved map, writes the Lua first, then lays the items and the notes in one undo
step. A locked tile is left out and counted, as is an id items.otb does not know. Areas over 1,000,000 tiles are
refused.

**Checked here.** `questgen_core_test.cpp` passes with `-Werror` and the sanitizers on the headers cut from 0040,
0073, 0083, 0084 with the 0210 part, and 0260 (CI step "Map editor quest and lore (O941)"): the word tables, the
prompt in both languages with accents and capitals, slugs, plurals, Lua strings, contractions, readable id picks; a
sample area with determinism, shuffled input and twelve seeds; step counts and no kind twice; the options; areas with
only walks, three and four tiles, only monsters, none, a faulty zone and a polygon zone; the Lua loads in luajit and
lua5.3. `check_patches.sh` applies 0001-0261 on the pin; `menu_groups_patch_test.py` with `SRC_TREE` holds the new
row. `mapview_cindersquest.cpp` passes `g++ -fsyntax-only` against the Qt 6 headers of a Linux machine; `qmllint`
finds no error in the dialog. **Not checked:** no full or Windows build, the QML not loaded, not run on a map.

## AI helpers (O960)

Three patches, 0340-0342. Four helpers that ask a language model for words. **All are optional and off by default.**
The offline rules stay the default, and they judge every answer before it reaches the map. The service is the Claude
API (the Messages endpoint over HTTPS).

**Settings.** Tools > Settings > "AI helpers..." ("Ajudantes de IA..."): on / off, the API key, the model name and the
timeout (10-600 s, 90 by default). The user types the key and the model name; no model name is filled in or written
anywhere in the editor. Both are kept in the user's own editor settings on that computer (QSettings group
`cindersAi`, plain text, like the other settings), never in the map, the editor's files or this repository. "Clear"
removes the key. With the helpers off, or no key, or no model name, every helper says so and where to set it.

**What goes out.** Text only: never a map picture, a sprite, a map file or purchased art. Each kind of request is
shown before it is sent the first time: the address, the headers with the key masked (`****` and its last four
characters) and the whole body. "Show requests again" shows every kind once more.

- **Reformulate (A1, row 18 of the gap report).** Tools > Generate > "Reformulate prompt with AI..." and the scenario
  panel's "Reformulate (AI)" beside its offline Reformulate. The sentence and the panel's word table go out (concepts,
  joiners, stop words, hunt, recipe and theme words, monster names). The answer's first line is kept, and every word the
  table and the panel's own word classes do not know is dropped and listed; a number stays only after a level word.
  When nothing known is left, the sentence stays as typed. "Revert to original" (the panel's Original) puts the
  sentence back.
- **Plan from text (A2).** Tools > Generate > "Plan from text with AI...". A paragraph, the planner's
  `areaplan/schema.json`, an example plan, the biomes of Generate here and the selection's box (24 x 24 to 200 x 200,
  one floor) go out. The answer's JSON object is read; a plan with no name, biome, zones or entry, an unknown biome or
  an item id is refused with the reasons. The schema, id, size, floors (1-2), level band, seed and origin are set to the
  box and listed. Then `area_planner.py validate PLAN --json` and `area_planner.py stats PLAN` (the compile's QA) run
  beside `world_gen.py`, as Generate here finds them. Only a plan that passes both is offered: "Generate here with this
  plan" runs Generate here (0101-0105) with the plan in place of its own (form field `planJson`).
- **Sign and book texts (A3).** Quest and lore (O941) gets "AI texts" when the helpers are on. After a Preview, the
  quest's title, tone, steps and the names of its monsters, items and NPCs go out (never a position). pt-BR texts (and
  English, unless the text language is Portuguese) come back for the sign and the book, made plain, refused with
  markup, braces or a link, cut on a character to 120 / 700 bytes a language. They replace the word table texts of the
  preview in its language mix; Build lays them. A new Preview makes the word table texts again.
- **Region names (A4).** Tools > Learn and auto > "Name regions with AI...". The hunt zones go out as a plain list:
  kind, size, floors, level band, theme, monster names with counts, ground names (no position). A name in English and
  pt-BR (2-40 bytes of letters, spaces, hyphens, apostrophes) and a prompt held to the word table come back per zone.
  Ticked names are laid as the zones' names (pt-BR or English); the prompts can be copied. The region list is a plain
  type of the core (`cinders_ai::Region`), so structural regions of a later Auto Learn can use it too.

**Code.** `editor/core/cindersai.h` (0340, pure, no Qt, no network; on the JSON reader of 0040),
`editor/map/mapview_cindersai.cpp` (`cindersAiSettings / SetSettings / Prepare / Send / Poll / Cancel / Apply`;
QNetworkAccessManager with the transfer timeout; the planner runs in a temporary folder), `CindersAiDialog.qml`
(settings, reformulate, plan, regions), `CindersAiRunner.qml` (show, send, poll, cancel for any dialog), the scenario
panel button and the Generate here `planJson` field (0341), the Quest and lore button and `cindersQuestAiInput /
cindersQuestAiApply` (0342 and 0341). Menu rows `ai_reformulate`, `ai_plan`, `ai_region_names`, `ai_settings` with
their hotkey commands; the command palette finds them in English and pt-BR.

**Checked here.** `ai_core_test.cpp` passes with `-Werror` and the sanitizers on the headers cut from 0040 and 0340
(CI step "Map editor AI helpers (O960)"), with canned answers and no network: settings errors (off, no key, a key or a
model with a space), the masked key, the body (one user message of plain text, the model typed, no sampling field, no
picture, no key), the shown request, HTTP errors 401 / 404 / 429 / 500 / 529, a refusal, a cut-off and an empty answer,
the timeout text, the word table check, the plan read and set to the box with its refusals and the validator's output,
the lore texts cut and refused, the region names and prompts. `check_patches.sh` applies 0001-0285 and 0340-0342 on
the pin; `menu_groups_patch_test.py` with `SRC_TREE` holds the four rows and `menus_core_test.cpp` passes on the
patched core. `mapview_cindersai.cpp`, `mapview_cindersquest.cpp` and `mapview_cindersgenhere.cpp` pass
`g++ -fsyntax-only` against the Qt 6 headers of a Linux machine; the QML parses with `qmlformat`. **Not checked:** no
full or Windows build, the QML not loaded, never sent to the API.

## Waterfall tool (O943)

Two patches, 0270-0271. Tools > Brushes > "Waterfall..." ("Cachoeira...") is also in the command palette in English
and pt-BR. It lays one of the waterfall sets of client pair 116 (O942) down a cliff.

**Pieces.** `server/tools/gen_editor_brushes.py` writes `data/1098/cinders/cinders_waterfalls.json` (schema
`cinders-waterfalls/1`) from the area generator's table areagen_config.lua `waterfalls`. Seven sets: classic,
curtain, glacial, jade, night, night glow and swamp. Each has a south and an east face, except the curtain: south
only, three tiles wide. `merge_brushes.py` checks the file and copies it into the package.

**Use.** Pick a set, a height of 1-4 floors and a heading: auto, south or east. Select the lip tile at the top of
the cliff on the floor shown: the west tile of a south face, the north tile of an east face. With several tiles
selected the one with the lowest y, then x, counts. Lay puts the lip pieces on the top floor, a fall on each floor
below, and the foam on the floor at the foot, in one undo step. Floors above are drawn one tile up and left, so the
falls lie on the same x, y one floor apart; the lips sit one tile further along the width. Auto tries south, then
east. The pool is not laid: paint it with the brushes.

**Refusals.** Nothing is laid when the cliff is missing. The status line names the first place: no ground on the top
under a lip, a ground in front of the lip on the top floor (no drop), or no ground under the foam. A locked tile of
the 0091 region locks refuses the whole fall and is counted. An id that items.otb does not know is skipped and
counted.

**Code.** `cinderswaterfall.h` (0270): `fromJson`, `stack` (the geometry of the area generator's
`A.waterfallStack` without the pool and the stream), `anchorOf`, `plan`, `report`. 0271:
`mapview_cinderswaterfall.cpp` (`cindersWaterfallTexts / Run`), `CindersWaterfallDialog.qml` and its tool host, one
row in `cindersmenus.h`, one menuBar label, a hotkey row.

**Checked here.** `waterfall_core_test.cpp` passes with `-Werror` on the headers cut from 0040 and 0270, against the
committed json (CI step "Map editor Waterfall tool (O943)", also under the sanitizers): every set and heading, the
stack of each height, the anchor, the refusals with their first place, locks, the report in both languages.
`check_patches.sh` applies 0001-0271 on the pin; `menu_groups_patch_test.py` with `SRC_TREE` holds the new row.
`mapview_cinderswaterfall.cpp` passes `g++ -fsyntax-only` against the Qt 6 headers of a Linux machine; `qmllint`
finds no error in the dialog. **Not checked:** no full or Windows build, the QML not loaded, not run on a map.

## Batch E (O955)

Six patches, 0290-0295: three cores and their Qt sides. Every entry is in the command palette in English and pt-BR.

**Generate with mountain (0290, 0293).** The scenario panel has a "With mountain (Com montanha)" box. Ctrl held on
Generate, Preview or Generate Nx does the same for one run. Tools > Generate > "Generate with mountain" ticks the box
and opens the panel. The result of a scenario prompt or a full hunt is lifted one floor before it is kept:

- the area shrunk by a margin of 2 is the top, one floor up; the mountain core of 0146 lays the rock face, the lip
  and one ramp by the plateau rule, with the cliff pieces of pair 83 when items.otb has them;
- the walkable top carries the area's decoration; the face and the foot keep the ground floor's;
- the houses of a plain prompt stay on the ground with one ring round them;
- the floors above of a full hunt go one further up and are cut where no top holds them; spawns move with their
  tiles or are dropped;
- no floor above, an area under 16 tiles after the margin or masks that do not match: the result stays as it was and
  the log says why.

The preview, the variations and Apply / Confirm show and write the lifted result as any other, so the mountain is in
the same undo step as the area. Options: `mountainMargin`, `mountainRamps`, `mountainCliff` (stone, earth, none).
This closes row 11 of "Editor ideas from a video (O902)".

**Test a hunt before Confirm (0291, 0294).** The V1..Vn bar has a "Test (Testar)" button. Tools > Hunts > "Test hunt
in preview" runs it on any preview shown. A simulated player walks the floor in view of the shown version:

- the entrance: the walkable edge nearest the south middle, else stairs or a ladder, else the first walkable tile;
- reach from it by the reach core of 0061, over the area's own cells; the tiles round the area come from the map;
- spawn density per 100 reached tiles: sparse under 2, crowded over 12;
- a loop of the spawns on the way and an exp-an-hour guess by the hunt route core of 0079; the hunt table has no
  exp or health, so a monster's numbers are guessed from its level (health 25 + 12 x level, exp 3 x level);
- stuck spawns and safe spots by the core of 0075.

Five report lines show under the bar, pt-BR on hover, and in the panel's log. The last line is "Ready to confirm." or
what to look at first. Marks go on the map: entrance green, pockets red, stuck spawns orange, safe spots yellow,
spawns off the way purple. A marker then walks the route. Nothing is written. The marks go when another version is
shown, on Confirm, on Discard and when the preview is cleared. A version now keeps its own spawns.

**Design borders without ground (0292, 0295).** Tools > Brushes > "Design borders without ground", Shift+B, opens the
Border Design grid of New Ground (O884) in a paint mode. Fill the 12 slots, pick a side and press "Lay on selection":

- Both, Outer only ("Só por fora") or Inner only ("Só por dentro"); inner pieces take the inverted slot of the design;
- the pieces go round the selection of the floor in view as decoration; the grounds stay;
- variants are picked by weight and map position, so a run gives the same pieces each time;
- "Replace earlier manual borders" takes the design's earlier pieces off first, so a second run changes nothing;
- region locks and "Place only on empty tiles" are kept and counted; one undo step.

**Code.** `cindersgenmountain.h` (`raise`, `Lift`), `cindershunttest.h` (`run`, `lines`, `markColour`, `guess`),
`cindersborderpaint.h` (`plan`, `sideFrom`). Qt side: `mapview_cindersgenmountain.cpp` (`cindersLiftOnMountain`,
`cindersCtrlHeld`), `mapview_cindershunttest.cpp` (`cindersVariantTest`, signal `cindersHuntTested`),
`mapview_cindersborderpaint.cpp` (`cindersDesignBorders`); ScenarioDialog, CindersVariantBar and
CindersBorderDesignDialog; three rows in `cindersmenus.h`, three hotkey rows, three menuBar labels.

**Checked here.** `genmountain_core_test.cpp`, `hunttest_core_test.cpp` and `borderpaint_core_test.cpp` pass with
`-Werror` on the headers cut from the patches, also under the sanitizers (CI step "Map editor batch E (O955)").
`check_patches.sh` applies 0001-0295 on the pin; `menu_groups_patch_test.py` with `SRC_TREE` holds the three rows and
their order. The three new `.cpp` files and the changed `mapview_scenario.cpp` and `mapview_cindersvariants.cpp` pass
`g++ -fsyntax-only` against the Qt 6 headers of a Linux machine; `qmlformat` parses the changed QML. **Not checked:**
no full or Windows build, the QML not loaded, not run on a map.
## Batch I (O959)

Three patches, 0330-0332, eleven rows of the gap report. Every new entry is in the menus in groups, the command
palette and the hotkey list, with its English and pt-BR label. Most of them open one dialog,
`CindersBatchIDialog.qml`, on their own page.

**Hunt presets (#23).** Tools > Learn and auto > "Hunt presets..." (Tools > Hunts holds 18 entries). Select a hunt you like on any map and learn it: the
walkable share, grounds, walls and decoration by share, monsters and spawns per 100 walkable tiles and a guessed
biome. No position is kept. Presets are files of the user's settings folder; a pack of them can be shared. "Use"
hands the preset to the spawn fill of patch 0062 on the selection. `cindershuntpreset.h`.

**Story tour (#26).** Tools > Learn and auto > "Story tour of the regions...". An animated pass over the map's regions: the camera
follows a trail from region to region, each box lights up with its label and confidence. It reads
`<map>.regions.json`, the regions the structural Auto Learn (patches 0300-0309, another batch) writes. Any list of
regions in that form works too. Without the file the page says so. `cindersstory.h`.

**Replay, random theme, screen shake (#34).** View > View polish > "Replay last creation" plays the creation effect
of the last reveal again. The theme list gains "Random": each reveal picks a theme other than the last one. A
shake slider (0 off, the default) shakes the view a little at the end of a reveal. `cindersviewfx.h` grows in
0331.

**Unmapped families as draft brushes (#36).** Tools > Learn and auto > "Unmapped item families...". Reads the
`look_groups.csv` of `group_by_look.py` (O838), keeps the items no brush or palette uses, and writes draft brushes in
the brushes.json form to `cinders/drafts/unmapped_brushes.json`: a ground brush when every item is a ground, else a
doodad brush. Nothing is merged by itself. `cindersunmapped.h`.

**Load spawn file (#52).** Tools > Hunts > "Load spawns from XML...". Reads a server spawn XML and merges it into the
map's spawns, moved by an offset, in one undo step. Never over a creature already there; a tile off the map, with
no ground or locked (0091) refuses its creature; an unknown name is refused unless kept. Counts and the first
refusals go to the log. `cindersspawnload.h`.

**Map health score (#68).** Tools > Check > "Map health score...". One score of 0-100 and one per category (tiles, houses,
reach, spawns, items, links) from the counts of Check before saving and the audit codes. Weighted per 1000 tiles;
the total stays at most 10 points over the worst category. `cindershealth.h`.

**Play vision box and torch check (#73).** View > Light > "Play view and torch check...". The box of tiles a player sees round the
mouse (15 x 11, the kept 18 x 14, our zoomed-out 21 x 15, or custom), the rest dimmed. The torch check shades the
box by the map's lights plus a carried light (torch, light spells) and counts the dark walkable tiles.
`cindersplayview.h`.

**Wind brush (#75).** Tools > Brushes > "Wind brush". A click marks the top item of a tile as swaying, Ctrl+Click
takes the mark off or marks it still. The marks live in `<map>.notes.json` under `"wind"`; the notes writer carries
the key. The View polish sway of 0240 reads them first, then its rule by name. `cinderswindmark.h`.

**Guided tours (#79).** Tools > Settings > "Guided tours...". Three tours: "Your first forest", "Your first hunt",
"Your first city". A card names the next step; "Show me" opens the command palette with the tool's words; a step
ticks itself when the editor sees it done. Progress is kept in the settings. `cinderstour.h`.

**Co-op watch link (#81).** In the Co-op panel the host can turn on a watch token. Whoever joins with
`cinders-coop://HOST:PORT/watch/TOKEN` is read-only for the whole session. The token goes through the password
challenge of 0250, never over the wire. Moderation by the host: mute for 10 minutes, kick, ban a name for the
session, chat off for watchers, slow mode 1-300 s. LAN or the owner's own server only; nothing is published.
`cinderscoopwatch.h`; `cinderscoop.h` grows in 0331.

**Music playlist (#83).** Tools > Settings > "Background music...". The user's own sound files (.ogg .mp3 .wav .flac .m4a
.opus); no music ships. Shuffle, repeat off / all / one, volume, a fade between tracks; the list is kept in the
settings. Playback needs Qt Multimedia: CMake links it when it is found (`CINDERS_HAVE_MULTIMEDIA`), else the page
keeps the list and says playback is not built in. `cindersplaylist.h`.

**Code.** 0330: the ten headers above, plain C++17 on `cindersjson.h`, no Qt. 0331: `cindersviewfx.h` (replay,
random theme, shake, the wind mark in the sway) and `cinderscoop.h` (watch token, link join, moderation). 0332:
`mapview_cindersbatchi.cpp`, edits of `mapview_scenario.cpp`, `mapview_cindersviewfx.cpp`,
`mapview_cindersnotes.cpp`, `mapview_input.cpp`, `mapview_cinderscoop.cpp`, `CindersBatchIDialog.qml` and its tool
host, the View polish and Co-op panels, menu rows in `cindersmenus.h`, hotkey rows, CMake.

**Checked here.** `health`, `spawnload`, `unmapped`, `huntpreset`, `story`, `playview`, `tour`, `playlist`,
`coopwatch`, `windmark` and `viewfx2` core tests pass with `-Werror` and under the sanitizers on the headers cut from
0040, 0240, 0250 and 0330 with the 0331 parts applied; `coop_core_test.cpp` and `viewfx_core_test.cpp` still pass on
the grown headers (CI step "Map editor batch I (O959)"). `check_patches.sh` applies 0001-0285 and 0330-0332 on the
pin; `menu_groups_patch_test.py` with `SRC_TREE` holds the rows. The new and changed `.cpp` files pass
`g++ -fsyntax-only` against the Qt 6 headers of a Linux machine (without Qt Multimedia); `qmllint` finds no syntax
error in the QML. **Not checked:** no full or Windows build, the Multimedia branch not compiled, the QML not
loaded, not run on a map. Patches 0290-0329 of other batches may touch the same CMake, menu and QML context.

## Left items of O825, O836 and O839

Six patches, 0280-0285. 0280 adds four header cores, no Qt, no editor file changed. 0281-0285 wire them.

**Map errors: Fix (0281).** A row of a tile rule with a fix has a Fix button; a code picked in the filter has
"Fix all (N)" ("Corrigir todos (N)"). `cinderslintfix.h` plans the fix on the tile as it is now: a duplicate item
removed, the ground moved to the bottom, an unknown id removed, an orphan border removed and the borders laid again, a
wall piece replaced by the piece its brush asks for, a blocking item off a special tile, a missing ground taken from
the one most of the 8 neighbours have (ties: the lowest id). A step that finds another id at its index is left out. One undo step,
borders laid again floor by floor; tiles of a region lock are refused and counted. Codes with no safe fix (blocked
doors and teleports, roofs with no support, piles) name the manual step in English and pt-BR. Status line: "Map errors: 3 of 4
fixed, 1 locked." and its pt-BR.

**Rivers in the plan export (0282).** A river the river brush lays (not a preview) is kept with its clicked course,
floor and width. File > Export area plan writes the session's rivers as `water.rivers` beside the roads, with a
Rivers box and a count in the dialog. `cindersplanstrokes.h` clips both: a road that leaves the region is split into
its runs inside, a river keeps its points inside, a stroke on another floor or outside is left out, each with a note.
The preview names "2 roads and 1 river of this session" and its pt-BR.

**Right-click entries (0283).** With a selection: Apply auto rules, Learn sample from selection, Fill selection by
example, Furnish room... and Map errors in selection. Without one: Map errors (whole map). Each is a registry line
with its hotkey command, so the bound key shows on the right and Visible items can hide it. Map errors opens the
panel and checks that scope at once.

**Stamp preview (0284).** While a stamp is set, the cursor ghost shows the variant the next click places, turned and
mirrored as the click will, every item of every cell. The brush's seed step lives in `cindersstamppeek.h`, so the
preview and the click take the same seed. The status line names the variant, turn and mirror. The ghost is worked out
on a hover move and cached by stamp, seed state and tile; the render sync only reads it.

**Palette (0285).** User tags: the item menu has My tags (Minhas etiquetas): tick a tag to put the item or the
selected cells in it or take them out, or make a new one (up to 64 tags, 24 letters). The bar's tag filter lists them
as "#name"; the tag it filters by can be renamed (a taken name merges) or deleted. They live in the palette settings
as `{name: [server ids]}`. Drag to reorder: a group of My Palettes in its own order, with nothing sorted, grouped,
searched or filtered, takes a drag; a cell dropped on another takes its place and the target is outlined. My
Palettes now always show their own order. The Doodad palette's own grid gets the hover card and the corner badges of
the other palettes: a triangle on a brush with variants, a dot on a composite (every prefab is one).

**Left out.** Stamps shared between machines: a stamp lives in one editor's settings, and a shared store needs a sync
service the editor does not have. A stamp can still be copied as its JSON.

**Checked here.** `lintfix_core_test.cpp`, `planstrokes_core_test.cpp`, `paltags_core_test.cpp` and
`stamppeek_core_test.cpp` pass with `-Werror` on the headers cut from 0025, 0040, 0044, 0046 and 0280, also under the
sanitizers (CI step "Map editor left items of O825, O836 and O839"). `check_patches.sh` applies 0001-0285 on the pin.
Every changed C++ file passes `g++ -std=c++20 -fsyntax-only -Wall -Wextra` against the Qt 6 headers of a Linux
machine; every changed QML file parses with `qmlformat`. `menus_core_test` and `menu_groups_patch_test.py` pass (no
menu-bar row changed). **Not checked:** no full or Windows build, the QML not loaded, not run on a map.

## Batch F (O956)

Six patches, 0300-0305: three header cores (0300, 0302, 0304, no Qt) and their editor side (0301, 0303, 0305). Each
entry is one row of `cindersmenus.h` and one hotkey row, so the command palette finds it in English and pt-BR.

**Learn map structure (0300-0301).** Tools > Learn and auto > "Learn map structure..." ("Aprender estrutura do
mapa..."). The whole map is read once: the ground kind of every tile by its items.xml name, houses, the protection
zone, town temples (a tile within 3 of one), walls, trees and mountain pieces by name, and every monster with its level
from the scenario monster table. `cindersautolearn.h` classes each 32 x 32 chunk of each floor by the chunk rules of
the world learner (`server/tools/world_learn.py`, O854: the same features as shares of the ground tiles, the same rules
in the same order, first match) and the hunt rule of the auto-analyze (0172, O884): a chunk with at least N monsters
(default 3) that is no city is a hunt, its level band by the same percentiles. The structure is city (city, house
block, temple), hunt, cave (anything under floor 7) or biome; void chunks (under 5 % ground) are left out. The
confidence is 0.55 when the weakest share just meets its threshold and 1 at twice it, 0.35-0.65 for the fallback
rules, 0.45 + 0.05 a monster for a hunt, lowered for a chunk with few ground tiles. Joined chunks of one floor with
the same structure (and class, for caves and biomes) are one region; its confidence is the mean weighted by ground
tiles. Each region has a scenario prompt in both languages: "forest hunt dragon level 65", "caça floresta dragon
nível 65", "cave with water", "swamp", "open trade town". The window lists the regions (filter by structure); Go
there selects the region's chunks (at most 256 a side round its middle) and centres on it; Open in generator opens
the scenario panel with the prompt (`scenarioDialog.openWith`, the panel's new `promptOnOpen`), or the town builder
(0222) for a city. The overlay colours the chunks of the floor shown (city amber, hunt red, cave purple, biome
green), stronger where the rule is surer, and follows the floor; at most 1024 tiles a side round the view. Nothing
on the map changes.

**Import a map into this map (0302-0303).** Tools > Generate > "Import map into this map..." ("Importar mapa neste
mapa..."). Pick an .otbm (read once with its .spawn.xml and .house.xml, again only when the file changes; the open
map itself is refused), an X / Y / Z offset ("At the selection" puts its north-west corner on the first selected tile
of the floor shown and its highest floor with items on the floor shown) and a mode: only empty tiles, replace where
the import has content, or add the imported items on top (an imported ground is left out where the map has one).
Preview marks the imported tiles of the floor shown as a ghost: cyan written, amber on top, grey left out (the tile
has items), red locked. Import writes the tiles in one undo step: items with their attributes, teleport
destinations moved by the offset (one off the map cleared), flags, zones, spawns and creatures (the map's stay in
empty-only and on-top), house tiles under new house ids after the map's highest. Tiles off the map and tiles of the
0091 region locks are left out and counted. Houses and towns: a town of the same name (case and spaces ignored) is
the map's own, else a town is added with its temple moved; a house keeps rent and entry (moved; an entry off the map
is dropped) and its name, made unique in its town with " (2)". They go into the map's house and town lists, which
are not part of the undo step: an undo takes the tiles back, the added houses and towns stay (the log says so).
Spawns and houses can each be turned off. The guildhall flag of an imported house is not kept (the editor has no
setter for it).

**Backup history (0304-0305).** Tools > Check > "Backup history..." ("Histórico de backups..."). Restore points of
the open map go to `<map>.backups/` next to its .otbm: `20261210-143005_save.otbm` with its `.spawn.xml` and
`.house.xml`, written by the editor's recovery writer on a worker thread. Reasons: timed (every N minutes while the
map has edits since the last point; EditorScene checks once a minute), save (every save by hand), manual, restore
(the map as it is, written right before a restore, so a restore can be taken back from the list). The folder keeps
at most N points (default 20) and N MB (default 512); the oldest go first, the newest stays. `index.tsv` keeps the
tiles changed since the point before (the reader's changed tile count, by edit step: a tile changed in two steps
counts twice). Settings live in the window (category `cindersBackups`). The list shows time, reason, tiles changed
and size, newest first. Compare reads a point and marks the tiles of the selection's box (else the view, at most 160
a side) that differ from the map now, with "N tiles changed" from the Before / After core (0193). Restore (whole map,
or the view only) asks first, writes the point first, then writes every tile that differs from the point (a hash of
each tile's blob) as the point has it and clears the tiles the point does not have, in one undo step; tiles of a
region lock stay and are counted. Houses and towns are not restored, only tiles. Delete removes a point's files, Open
folder opens the folder. A map with no file yet has no points.

**Code.** 0300 `cindersautolearn.h`; 0301 `mapview_cindersautolearn.cpp` (`cindersAutoLearnTexts / Run / Overlay /
Go`), `CindersAutoLearnDialog.qml`, `ScenarioDialog.qml` `promptOnOpen`. 0302 `cindersmapimport.h`; 0303
`mapview_cindersmapimport.cpp` (`cindersMapImportTexts / Here / Run / Clear`), `CindersMapImportDialog.qml`. 0304
`cindersbackups.h`; 0305 `mapview_cindersbackups.cpp` (`cindersBackupTexts / Reset / List / Make / Tick / Compare /
Restore / Delete`, signal `cindersBackupsChanged`), `CindersBackupsDialog.qml`, the prefs, timer and save hook in
`EditorScene.qml`.

**Checked here.** `autolearn_core_test.cpp`, `mapimport_core_test.cpp` and `backups_core_test.cpp` pass with
`-Werror` on the headers cut from 0040, 0073, 0077, 0172, 0193, 0300, 0302 and 0304, also under the sanitizers (CI
step "Map editor batch F (O956)"). `check_patches.sh` applies 0001-0305 on the pin. `menus_core_test` and
`menu_groups_patch_test.py` (also with `SRC_TREE`) pass. The three new C++ files pass `g++ -std=c++20 -fsyntax-only
-Wall -Wextra` against the Qt 6 headers of a Linux machine; every changed QML file parses with `qmlformat`. **Not
checked:** no full or Windows build, the QML not loaded, not run on a map.
## Batch G (O957)

Three patches, 0310-0312. 0310 and 0311 add two header cores, no Qt, no editor file changed. 0312 wires them.
Built from the gap report's ideas in our own words; no code of another editor.

**Landmark structures (0310, 0312).** Tools > Generate > "Landmark structure..." (Estrutura marcante...) opens the
town builder dialog of 0222 on its Landmark page. Select a box on the floor first. Twelve shapes:

| Shape | What it lays |
|---|---|
| Cross cathedral | Nave with a round apse and a transept; an aisle to the altar, pillars, benches facing the altar, statues |
| Round arena | Oval wall, a ring corridor, tiers of benches facing the sand, a barrier with gates, braziers |
| Royal citadel | Curtain wall round a grass bailey, four corner towers with stairs up, a keep with a throne |
| Cloister court | Walled walk round a courtyard, an arcade of pillars, a fountain with benches |
| Arch and colonnade | Paved avenue with no outer wall, pillar rows, a solid arch with a passage, a monument |
| Arcane observatory | Square hall with shelves, a round tower in the middle with its stairs up |
| Ritual hall | Octagon with an eight-pointed star floor, pillars on its tips, the altar and braziers |
| Frost citadel | The citadel in ice, ice blocks in the bailey |
| Volcanic forge | Hall cut by a lava channel with a bridge, forges and work stones, a store room |
| Desert temple | Walled sand court, a paved way between obelisks to a pillared sanctum and its shrine |
| Ruined castle | The citadel with wall gaps, rubble and a fallen tower (ruin share 0-60 %) |
| Undead crypt | Hall of sarcophagi and skull pillars, burial chambers on both sides |

Options: seed, main door side, theme (grounds of our brushes) or the shape's own, walls (the area planner's stone,
ruin and dark stone brushes) or the theme's, floor, aisle and yard brushes by name (our ground brushes), props,
torches, stairs and the ruin share. Every walkable tile is reached from the main door (reach core of 0061).
Stairs follow the area planner's stair brush: stone stairs north, the stairs ground one floor up, a floor for the
arrival when that tile has none. A door stands only in a wall between two walkable tiles. Preview shows the plan as marks; Build lays it in
one undo step; tiles outside the shape stay. A box with a locked or house tile is refused.
The same seed gives the same plan.

**Building blueprints (0311, 0312).** Tools > Generate > "Building blueprints..." (Plantas de prédios...) is a grid
editor of the town builder's depot, temple, shop, house and park. Pick an item by id or take the palette's item,
pick a layer (1-15) and a tool: paint item, paint ground, erase layer, clear cell, door, protection zone, solid,
temple mark, NPC mark, remove mark. Hover a cell for its ground and items by name. Every edit is validated:

- errors: the door off the edge or on a corner, a blocked door, a cell outside the footprint, two items on one
  layer, a layer outside 1-15, an id outside 1-65535, walkable cells the door does not reach, a mark off a walkable
  cell, a house door with no door item, a house with a hole in its outline;
- warnings: an open outline of a depot, temple or shop, a depot with no locker, a temple with no temple mark, a
  shop with no NPC mark, items with no ground.

Save writes `<map>.blueprints/<kind>.json` (a map with no file yet is refused). "Built-in" starts from the town
builder's own layout, "From selection" takes the selection on this floor (the door is the first edge cell with a door
item), "Turn" turns it a quarter clockwise with its items (the town kit's pairs, else items.otb's rotate-to), "Use
built-in" removes the file.

The town builder reads the folder when "Use the map's building blueprints" is ticked (on by default). A depot,
temple or shop blueprint replaces the room of that kind, turned to its door side, its door on the room's door. A house
blueprint makes every house again: house tiles, door, entry and the blueprint's name. A park blueprint goes once on
free grass of a capital, trade town, street grid or district. A blueprint that does not validate is not used; one
larger than its lot, or one that cuts the way of the town, is taken back and the log says why.

JSON (version 1):

```
{"version": 1, "kind": "shop", "name": "Corner shop", "w": 7, "h": 6, "door": {"x": 3, "y": 5},
 "cells": [{"x": 3, "y": 1, "ground": 406, "items": [{"id": 1617, "layer": 1}], "pz": true}],
 "marks": [{"kind": "npc", "x": 3, "y": 2}]}
```

Tests: `landmark_core_test.cpp` (every shape at five sizes, four door sides and six seeds: reach, closed outline,
doors, wall pieces, torches, the stair rule, determinism, the shape traits) and `blueprint_core_test.cpp` (JSON,
validation, turns, the built-in layouts, the library in one-room kinds and in towns of every kind, determinism).
CI step "Map editor landmark structures and building blueprints (O957)". `check_patches.sh` applies 0001-0312 on the
pin; `menu_groups_patch_test.py` holds the two new menu rows. Not built on Windows yet.

## UI polish (unslop)

Patch 0109 is a polish pass over our own docks and dialogs (`Cinders*.qml`). No feature, layout or core changes.

- **Spacing.** Every gap and padding sits on the 4 px grid: gaps of 6 are 8, 10 are 12, 3 are 4, 1 is 2. Paddings
  of 10 are 12, row margins of 6 are 8. A dialog with a fixed height grows by what its columns gained.
- **Colour.** One warning amber `#f0a020` and one positive green `#3fb950` for text and marks. Before, three ambers and
  three greens were mixed. The map overlay legends keep the colours the map draws. Small boxes use one radius, 4.
- **Quiet chrome.** The auto brush confidence is plain text ("90%", amber below 100%), not a filled pill. Percent
  reads "N%" everywhere. Close buttons draw "×" like the host editor.
- **Copy.** Window titles drop the menu ellipsis in both languages. The old replace left it in the pt-BR half.
  "Floor links" and "Edit spawns in selection" are sentence case. That title, the spawn edit buttons, the thin seed and
  the monster search read in English and pt-BR like the other dialogs.

Kept on purpose: menu entries and buttons keep "..." because the host editor writes it in all its own menus. The
command palette matcher and the core labels key on it too. Host menu entries next to ours keep their title case, and
so do the hotkey names. Checked: `check_patches.sh` (0001-0109) and `qmlformat` parse every changed QML file. Not
built on Windows yet.

Patch 0110 fixes three QML load errors a Qt 6.4 render found. New world declared `opened`, which is FINAL on Popup:
now `worldOpened`. Its name field used `onTextEdited`, which DmeTextField does not have: now `onTextChanged`. The
scenario panel set `checkable` on a DmeButton, which has none. Checked: every `Cinders*.qml` dialog, panel and tool,
and `ScenarioDialog.qml`, load and create with the `qml` runtime on stubs (0001-0110).

## Editor in the client's style (UI revamp)

Owner 2026-12-11: "Rode o mesmo revamp de UI e UX no map editor. Ele deve ficar com o mesmo estilo do cliente do
jogo." Patch 0350 adds the style **Cinders UI** (id `cinders`), the look of the client's design system
(`docs/UI_DESIGN_SYSTEM.md`): flat, dark and quiet, warm neutrals, one accent per meaning.

- **Default.** A new install starts in Cinders UI. An install that saved another style moves to it once
  (`ui/cindersStyleV1`); File > Preferences > style can pick any style after that. `DME_UI_STYLE_OVERRIDE=cinders`
  forces it for a test.
- **Layout.** Cinders UI uses the flat layout of the editor's gray style: every place that tests the gray style also
  takes `cinders` (toolbar, activity rail, document tabs, palettes, dialogs, menus, scroll bars, tooltips).
- **Colours.** `editor/qml/themes/cinders/CindersTheme.js`: `g("#hex")` returns the literal unchanged in every other
  style and its role's colour in Cinders UI. The colour literals of the gray controls, the `style/` routers, the
  dark shell and all our own docks and dialogs (`Cinders*.qml`, the scenario panel, the palette bar and cards) are
  wrapped in it. Roles: greys by lightness onto the neutral ramp (inset, base, raised, hover, borders, text);
  selection, focus and the primary action ember (the gray style's gold, the dark style's blue and green primary);
  red loss, green done, yellow attention, blue information; Qt alpha (`#AARRGGBB`) kept; map legends and overlay
  colours kept. `c(name)` gives a token, `onAccent()` the dark text on ember fills (primary label, check mark).
- **Shape and spacing.** Corners of the gray controls 2 px (the kit's chamfer). Dialogs: 12 px padding, a 28 px
  title bar (`surface.title`) with the title left and a close control right (only where Esc closes the dialog;
  hover turns it red). Confirm dialogs: the buttons at the bottom right, the primary action rightmost, Cancel left
  of it, 16 px between the message and the buttons.
- **Kept.** Every id, hotkey, menu entry and behaviour. The other styles look as before: `g()` is the identity there.
- **One source.** `CindersTokens.js` is generated from `client/tools/gen_ui_kit.py` (`TOKENS`, `SPACE`, `SIZES`,
  `FONT_ROLES`) by `mapeditor/tools/gen_editor_theme.py`, which rewrites the file inside patch 0350 (the literals come
  from 0350 and 0351); `--check` fails
  when the patch drifts from the client tokens; `--map` lists every wrapped colour and its role. Test:
  `gen_editor_theme_test.py`. After a token change: run the generator, then `tools/check_patches.sh`.
- **Not yet.** A focus ring on the gray button and check box (they take no keyboard focus today); Enter does not run
  the primary button of a dialog; dialogs with their own button rows keep their order; fonts stay the system font
  (the client's bitmap fonts are not in the editor); stock Qt Quick Controls that no router covers (some
  `ComboBox`, `CheckBox`, `SpinBox`, `Menu` used directly) keep the host style (0351 covers the progress bar and the
  tooltip).

**Follow-up 0351 (Wine test of 0349 and 0350, 2026-12-11).**

- **Fluent palette.** `themes/fluent/Colors.js` `c(key)` colours panels in every style (the procedural brush bar
  "Paint from fragments of your own map", Preferences, the fluent status bar). In Cinders UI it answers from
  `CindersTheme.f(key)`: the `fluent` table of `CindersTokens.js` (`FLUENT` in `gen_editor_theme.py`) names the token
  of each role (toolbar `surface.title`, selected `surface.selected`, accent and slider fill ember). The Fluent colour
  overrides stay local to Fluent.
- **Preferences.** The selected entry and the sliders follow the table; its grey literals are wrapped. The selection
  colour still at its default `#4A9EC7` shows as the ember accent in Cinders UI and is saved as the default, so the
  other styles keep their blue; a colour the user picked is kept everywhere (`MapViewSettings.qml`,
  `CindersTheme.accentIfDefault`).
- **Find Item.** The last accent literal `#4a9fc2` is wrapped (ember); the selected "Find by" card is tinted from it.
- **Stock controls.** `style/DmeProgressBar.qml` (inset track, ember fill; the five progress bars of the scenario,
  New world, Generate here, generation library and tile map dialogs) and `style/CindersStockStyle.qml` in the scene
  (the shared tooltip of `ToolTip.text`: tooltip surface, primary text, strong edge). Both set the palette only while
  Cinders UI is on.
- **Map Properties.** In Cinders UI OK sits bottom right, Cancel left of it.
- **Scenario word chips.** The neutral raised chip; a matched word has the ember edge, a joiner is quiet, an unknown
  word red.
- **Layout, every style.** The palette's Recent and Pinned rows keep their buttons inside the dock (the label elides,
  "Save as group" hides when too narrow). The toolbar's view buttons show only while they fit right of the edit
  tools, so a dock (Notes) no longer puts them over NL and PvP. The status bar's Floor / Zoom moves left of the work
  timer or hides, and the coordinates clip before it.
- **Esc.** Preferences closes on Esc in every style (Classic left the focus on the map): it takes the focus when open,
  and a window shortcut lives while it is open.

Checked: `check_patches.sh` (0001-0351), `menu_groups_patch_test.py` with `SRC_TREE` on the patched tree,
`gen_editor_theme.py --check` and its test (the 0351 literals, the fluent table, the routers), `qmllint` on the changed
files, and a `qml` smoke on stubs: `Colors.c` in Cinders UI and in gray, the progress bar and tooltip palettes set and
given back, the selection default ember in Cinders UI and blue in gray with the saved value unchanged. Not built on
Windows yet.

Checked (0350): `check_patches.sh` (0001-0350), `menu_groups_patch_test.py` with `SRC_TREE` on the patched tree, `qmllint`
(no syntax error in a changed file), every changed QML file compiles with the `qml` runtime on the upstream test
stubs (the same errors as before the patch, all from stub types), and a runtime smoke: the gray button, check box,
confirm dialog and the `DmeButton` router switch live between gray and Cinders UI. Not built on Windows yet.

## Concepts and variations (O881)

Two patches, 0111-0112. Our own design, made from a description of the workflow only. No other editor's code was read.

**The workflow.** Select a finished area, right-click, "Save concept... (Salvar conceito...)". The dialog says what is
kept: grounds, decoration items, walls, loose items and their proportions. Give a name, Save. Later select an empty
area, open the scenario panel and type the name: the saved names the prompt starts show as chips. "Generate 4x (Gerar
4x)" or Enter makes four variations, each on its own worker thread. The panel's bar and line follow them
("Generating 4 variations in parallel... 35%"), and the shown variation is the panel's thumbnail. A floating bar over
the map lists V1 V2 V3 V4. Hover shows a variation in place, a click keeps it. Nothing is written yet: the preview is
drawn over the map. "Confirm Vn" writes the shown one in one undo step. "+4" makes four more seeds. x or Esc cancels.

- **Core (0111, `cindersconcept.h`).** `learn()` reads the selected tiles of one floor: the ground brushes and their
  shares, how clumped each is and its patch size, which grounds touch, the decoration and loose stacks on each ground
  with their density and whether they stand apart (trees, boulders), the wall brushes with their pieces, share and run
  length. Border items are left out; the border rule lays them again. At least 25 ground tiles, at most 100,000.
  `generate()` makes a new layout for a box and its mask from a seed. Each ground gets a noise field at its learned
  patch size, cut at its share's quantile, smoothed and grown or shrunk to the share. Grounds that never touched in
  the source are kept apart. Walls are laid as runs. Decoration and loose stacks go by density on their own ground,
  blocking ones apart. Only tiles of the mask change. When an 8x8 window equals one of the source the seed moves on
  (at most 16 tries). The border rule (`cinderstilecore.h` borderize) runs over the box and two rings of map tiles
  round it, so the outside edge gets its pieces too, open water included. Each variation is one call, deterministic
  from its seed, safe on its own thread.
- **File.** `<map folder>/<map name>.concepts/<name>.json`, schema `cinders-concept/1` with `"format":
  "cinders-concept"` and `"version": 1`; the user's data folder (`concepts/`) for a map with no file. Shares, counts
  and item ids only, never a position. A user concept of O883 in the same folder (`cindersconceptstore.h`) is read
  too: its grounds by weight, its doodads on every ground; unknown keys are kept and written back.
- **Editor (0112).** The menu entry is also in Select and the tools hub (hotkey command `cinders_concept_save`).
  Confirm writes through the editor's own placement and borders each changed tile's ring with the editor's border
  logic. Place only on empty tiles, region locks and house tiles hold.

**Checked here.** The series applies on the pinned upstream (`check_patches.sh`, 0001-0112). The core test
(`mapeditor/tools/concept_core_test.cpp`, CI step "Map editor concepts and variations (O881)") learns a synthetic swamp
and checks four seeds in an oval of open water: ground shares within 0.04 and densities within 0.035 of the source,
nothing off the mask, no source window, moss and mud kept apart, borders on the new grounds and on the water, four
different plans, the same plans from worker threads, the JSON round trip, the guard forcing a retry, the errors and
both languages. It passes with `-Werror` and the address and undefined sanitizers. The changed C++ and its moc output
pass `-fsyntax-only` against the Qt 6.4 headers. The new and changed QML loads and creates with the `qml` runtime on
stubs. Not built on Windows yet; not tried on a map yet.

**Left.** One floor a concept. Spawns and creatures are not part of a concept.

## Context menu and layout tools (O882)

Five patches, 0120-0124. The numbers 0111-0119 stay free for O881 (concepts and variations), which takes the numbers
right after 0110. Both series touch `mapview.h`, `mapview_cinders_p.h`, `CMakeLists.txt` and `QmlFiles.cmake` next to
the flood fill lines; whichever lands second rebases its patches on the other. O881's "Save concept..." joins the menu
with one `r.add(...)` line in `mapview_cindersctxmenu.cpp` and one case in `MapWorkspace.cindersCtxRun` (patch 0125; the
O882 patches were rebased onto 0111-0112). The features
come from a video and screenshots of another editor only: no code of another editor was read. Each patch has a pure
core in `editor/core/` (no Qt) and a g++ test in `mapeditor/tools/`; CI step "Map editor context menu and layout tools
(O882)" cuts the headers from the patches and runs the five tests with `-Werror` and the sanitizers. Text is English
and pt-BR.

- **Short right-click menu (0120, `cindersctxmenu.h`).** A right click opens a short menu. The header names the tile,
  "Tile (x, y, z)", with a gear. With a selection: the hint "Left-drag to move", Copy (Ctrl+C), Cut (Ctrl+X), Rotate
  90°, Borderize selection (Ctrl+B), Delete (Del). Without one: Select selection (C), Tile properties, Pick brush,
  Select raw, Select raw (ground), Flood fill area here (Shift+F), Re-borderize around, Copy coordinate, Erase top
  layer. Each row has an icon and its key on the right: the bound hotkey of its command, else the entry's hint. The
  gear opens "Visible items": a checkbox per entry, grouped Selection and Tile & tools, the menu language (EN or
  pt-BR), the magic wand's options, and Done. The hidden ids and the language stay in the settings group
  `cindersContextMenu`. "All actions..." opens the full menu as before. Entries come from one registry with an order
  per entry: a later patch adds its own, an entry added later shows by default, an id no longer known is dropped on the
  next save. New hotkeys: "Selection tool" (C); "Fill enclosed area" gets Shift+F.
- **Magic wand (0121, `cindersmagicwand.h`).** "Magic wand here" on the menu and the hotkey W select the connected area
  of the same ground round the tile, north, south, east and west. "Same ground family" takes every item of the ground's
  brush; "Include decoration on it" (on by default) takes tiles with decoration on that ground, off it closes the area
  like another ground. Border pieces never stop it, walls and doors do. A window of 1024 tiles, at most 131072 tiles;
  the status line says when it stopped. The key is W because F shows the creatures.
- **WFC auto-complete over a hole (0122, `cindersholefill.h`).** "WFC auto-complete on selection" fills the empty tiles
  in the box of the selection from the painted tiles up to 8 away, with the WFC core of 0042. The painted tiles that
  touch the hole are fixed constraints, so the seam matches the ring; a ground pair seen in the sample is allowed in
  all four directions. Ground variants and decoration come back in the sample's shares; a blocking stack never lands
  beside another where the sample has none; house tiles are neither sample nor constraint. A pink preview first; a bar
  on the map offers Confirm (one undo step, then the editor's border logic borders the hole and its ring), Variation (a
  new seed) and Cancel. At most 256 x 256.
- **Artisanal borders (0123, `cindersartisan.h`).** Three menu entries on the selection, one undo step, bordered again.
  Beautiful: a seeded domain warp moves the edges, straight runs over 4 are broken by area-neutral notches, specks and
  spurs and thin stubs go, each brush keeps its area within 3 %. Beautify: smoothing only (the majority filter of 0066, small patches
  and spurs removed, the area balanced back). Mountain: Beautiful with a wider, slower noise and runs of at most 3, on
  the rock brush (name with mountain, rock, cliff or cave; else the brush with the smallest area); rock under 2 tiles
  thick is filled out. House tiles and doors stay; each run draws a new seed.
- **Auto-organize panel (0124, `cindersorganize.h`).** "Auto-organize selection..." opens a panel. Patterns: Trail +
  margin, Clearing / plaza, Symmetrical / wall. A 3x3 alignment pad pulls the decoration to a side, a corner or the
  middle. "Generate walkable trail": axis auto / horizontal / vertical, curvature 0-100 %, a trail ground from our
  brushes, width 1-3 and margin 0-3; the trail is routed by the road router of 0046 over walkable tiles only and joins
  two opposite sides. It follows a seeded smooth wave; the curvature sets how far the wave swings. Options: apply auto-border, fill empty tiles, randomize ground variants, preserve walls and
  doodads, keep creatures on walkable tiles. Preview marks the trail orange, its margin pale and the moved decoration
  green; Variation draws a new seed and previews; Apply is one undo step. Nothing outside the selection changes; house
  tiles never do. The plain per tile tidy of 0022 stays on the full menu.

**Left.** The hole fill takes the selection's box; a hole wider than 256 needs two runs. The trail joins two sides of
the box, not two chosen points. The menu's language switch covers our menu only.

**Checked here.** The series applies on the pinned upstream (`check_patches.sh`, 0001-0125). The five core tests pass
with `-Werror` and the sanitizers. The changed C++ passes `-fsyntax-only` against the Qt 6.4 headers and `qmlformat`
parses every changed QML file. Not built on Windows yet; not tried on a map yet.

## Batch H (O958)

Eight patches, 0320-0327: four pure cores, then their UI. Rows 8, 9, 14 and 30-33 of the editor gap report, written
from the ideas only. Every new menu entry is also in the command palette in English and pt-BR.

**Smart Auto Border** (Tools > Brushes, "Borda automática inteligente..."; 0320, 0324). Select grounds on the floor
shown. Each ground brush is natural, water, ice or a town floor by the words of its name, English or pt-BR; the panel
lists the brushes and sets a kind by hand, kept in the settings. Border pieces go only between two natural grounds,
laid by the area planner's border rule as soft inward blends. A cell beside water, ice or a town floor keeps the
borders it has; each skip can be turned off. Preview marks the tiles whose borders change. Apply swaps their managed
border items for the planned pieces in one undo step. House tiles, doors and locked tiles stay.

**Optional Border Picker** (Tools > Brushes, "Escolher borda opcional..."; 0320, 0324). Lists every mountain or
gravel set the brushes use: each optional border in use, and the outer border of a brush whose name says mountain,
rock, cliff, gravel, pebble or stone. Equal sets are one choice, with the brushes that use it. The picked set is
drawn with its item pictures on a 7 x 7 island, each of the 12 pieces where the editor lays it. A click sets a slot
to the item id below, the current brush item by default; 0 empties it. Save keeps the set as the optional border of
the chosen ground brush through the editor's own brush store; its items and borders stay.

**Erosion patterns** (Auto-organize panel of 0124; 0321, 0325). Two more patterns: Erosion and Bordered erosion.
The edge band of one ground, the most common one by default, is eaten by seeded noise. The chance falls from the
edge inward over the band, every eaten cell stays joined to the edge and lone specks go. An eaten cell takes the
ground across the nearest edge, or the one asked. Bordered erosion lays a ring of a second ground, 1 or 2 tiles wide,
on the eaten side. Variation draws a new seed. Apply lays the grounds and borders them again in one undo step.

**Hunt Layout Pattern** (Tools > Hunts, "Padrão de layout de hunt..."; 0322, 0326). The selection becomes a hunt
corridor (one winding way of 2-5 tiles, spawn spots along it), a natural cluster (2-12 caves joined by passages) or a
tactical route (a way with side pockets and cover beside it). Walkable cells take the floor ground, wall cells the
wall ground (none keeps them), cover cells the cover item. Every walkable cell is reached from the entry. Preview
colours each cell by its role; after Apply the spawn spots stay marked for Fill spawns until the panel closes.

**Placement profiles and mix** (palette; 0323, 0327). The palette item menu has "Placement profile..." ("Perfil de
colocação..."): density, cluster size, noise scale and amount, an anchor near a mountain, near water or in the open
with its reach, rotation fixed, auto (a random quarter turn) or facing away from the anchor, spacing and the weight in
a mix. The profiles are kept with the palette settings as JSON. Ctrl+Click on two or more Doodad cells arms the
scatter brush with them as a mix. A dab whose set holds an item with a profile places by the profiles: each tile
picks its item by weight, clusters grow round seeded centres, the anchor reads the ground brush names round the
footprint, turns go through the item's rotate chain. A set with no profile keeps the plain scatter of 0026. The mix
covers raw items; a prefab doodad keeps its own brush.

**Code.** Cores: `cinderssmartborder.h`, `cindersoptborder.h` (0320), `cinderserosion.h` (0321),
`cindershuntpattern.h` (0322), `cindersplacement.h` (0323). UI: `mapview_cinderssmartborder.cpp`,
`CindersSmartBorderDialog.qml`, `CindersOptBorderDialog.qml` (0324); `mapview_cinderserosion.cpp` and the Organize
dialog (0325); `mapview_cindershuntpattern.cpp`, `CindersHuntPatternDialog.qml` (0326);
`mapview_cindersplacement.cpp`, `CindersPlacementPopup.qml`, the palette menu and grid, the scatter dab (0327). Three
rows in `cindersmenus.h` with their menuBar labels and hotkey rows.

**Checked here.** `smartborder`, `optborder`, `erosion`, `huntpattern` and `placement_core_test.cpp` pass with
`-Werror` on the headers cut from 0040 and 0320-0323, also under the sanitizers (CI step "Map editor batch H
(O958)"). `check_patches.sh` applies 0001-0327 on the pin; `menu_groups_patch_test.py` with `SRC_TREE` holds the new
rows; `menus_core_test.cpp` passes on the patched menu core. The new and changed C++ files pass `g++ -fsyntax-only
-Wall -Wextra` against the Qt 6 headers of a Linux machine; the QML files parse with `qmlformat`. **Not checked:** no
full or Windows build, the QML not loaded, not run on a map.

## Findings without a patch yet

Read from the code at the pin. Each needs a profile number before a patch.

- **Atlas size limit.** The atlas is one texture, 128 sprites wide (4096 px).
  At the usual 16384 px limit that is 65,536 sprites (256 MiB).
  If our map uses more unique sprites, the atlas texture fails and the map draws nothing.
  The profile prints `map_sprite_counts unique_sprites`: check it first. Fix if needed: wider atlas or atlas pages.
- **Palette thumbnails in memory.** At client load every item thumbnail is composed and kept (no LRU).
  With about 40k item types that is 160 MiB or more. A lazy thumbnail cache would cut it, but changes upstream tests.
- **Palette visibility scan.** Every item is composed with QPainter at client load (upstream measured 1.7 s for 19k).
  For our 40k types expect 3 to 4 s. A direct pixel check is faster but may differ on semi-transparent pixels.
- **Animation invalidates whole chunks.** An animation phase change drops the cached quads of every chunk holding that
  item; the worker rebuilds them and the scene cache redraws. With animated water on most of the map this is the main
  cost while animations are on. A real fix keeps phases in the instance data (bigger change).
- **Lower floors are drawn fully.** Floors under solid ground are still drawn (fill cost on floors 0-6 and below
  ground). Occlusion by opaque ground needs per-chunk coverage data; not started.
- **Atlas growth.** Growth keeps 1024 free slots; each growth copies and uploads the whole atlas. Fine at load, small
  stalls when many new items are placed. Not changed: a larger headroom can pass the texture limit.
- **Already good upstream:** lighting work stops when the preview is off; atlas updates upload only new rows;
  the SPR is decoded lazily (memory mapped during bulk work); save writes through a 64 KiB buffer; the minimap
  is one 8-bit image per floor.

## Release (O387)

Job `release` of the same workflow, after a green build from `main` (push or dispatch; never pull requests).
It runs only when the patched build and its `ctest` step passed: the artifacts exist only then.
It publishes the GitHub release `mapeditor-<short sha>` of this repository (prerelease, never "latest").
Artifacts expire after 30 days; releases do not.

| Asset | What |
|---|---|
| `mapeditor-<short>-windows-x64.zip` | The release folder in one top folder of the same name. |
| `mapeditor-<short>-source.zip` | The patched source with `cinders-patches/` (AGPL). |
| `BUILD_INFO.txt` | Program version, upstream sha and repository, variant, our patches, our commit, the run. |
| `SHA256SUMS.txt` | The three files above. |
| `update-manifest.json` | The self-updater's manifest of this build (O388). |

Release `mapeditor-latest` (rolling, prerelease): only `update-manifest.json` of the newest build. Do not delete it.

One tag per commit. A new build never changes a release a package is downloading.
A rebuild of the same commit replaces its own release. The newest 5 are kept.
The job has `contents: write`; the rest of the workflow stays read only.

## Package

`windows-package.yml` input `map_editor`: `ours` (default) or `upstream`.

- `ours`: the newest `mapeditor-<hex>` release of this repository (`tools/windows/editor_release.py latest-tag`).
  `editor_release.py verify --ours` checks both zips and `BUILD_INFO.txt` against `SHA256SUMS.txt`.
  It also wants the patched variant, a full upstream sha and our patch list.
- No such release, or three bad downloads: a `::warning::` and the upstream release. Packaging never blocks.
- `upstream`: the upstream rolling release, as in O381.

Both go through the same later steps: `data\1098` creatures and items are the game's,
the settings key is read from the exe, the source zip goes to `mapeditor\source`.
Updater: kept for our build with `CindersMapEditorUpdater.exe` (O388), with `mapeditor\update-keep.txt`; removed for
upstream and for an older build of ours (it would install upstream).
Settings key: ours (`Software\Cinders\CindersMapEditor`) when the program holds it, else the upstream key named after
the upstream repository (`upstream_repo` of `BUILD_INFO.txt`, else the credits).
`mapeditor\CHANGES.txt` says "our build of ...: upstream commit <sha> + our patches 0001..0006" and our commit.
The release notes and the package `BUILD_INFO.txt` name the build that shipped.
A fallback to upstream says "the UPSTREAM release" in the release notes.

AGPL-3.0: whoever gets our build must be able to get its exact source.
So the package ships the patched source zip of the same release next to the editor, with LICENSE and NOTICE.
Never ship one without the other.

The updater installs our releases only (O388). After an update, `BUILD_INFO.txt` names the new build and its source is
the `-source.zip` of that release; `mapeditor\source` and `CHANGES.txt` still describe the packaged one.
