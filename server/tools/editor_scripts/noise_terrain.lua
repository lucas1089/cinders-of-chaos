-- Cinders of Chaos: noise terrain or a noise cave, inside the map editor (O789; docs/MAP_GUIDE.md "Generator in the
-- map editor"). Tools > Lua Scripts, mode "Custom Lua script", choose this file, change the values below, Generate:
-- the log shows the area; Apply writes it (one Undo removes it). Destination X / Y = the top-left corner,
-- Destination floor = the floor. Then select the area and Edit > Border Options > Borderize Selection: the editor
-- lays the border pieces between the grounds. Grounds only: no decoration, no spawns (generate_area.lua does those).
local P = {
	preset = "cave",   -- cave (cave floor in earth walls), lava (rock floor, cracks, lava pools),
	                   -- highland (rock floor, basalt, mountain), mire (mud and cave floor)
	width = 80,        -- 8-316; width x height at most 100,000 tiles
	height = 60,
	floor = 7,         -- the z written into the buffer (the editor moves it to the Destination floor)
	seed = nil,        -- nil: the seed of the editor window; a number: always the same ground
	scale = nil,       -- tiles per noise cell (bigger: wider shapes); nil: the preset's
	octaves = 4,       -- 1-8: more octaves, rougher edges
	smooth = nil,      -- cave smoothing passes (0-6); nil: the preset's
	bands = nil,       -- nil: the preset's; or {{0.55, "cave"}, {1, "earth"}}: family up to that noise height
	-- cave hunt options (O884; the map editor's "Cave hunt..." dialog fills these):
	algorithm = "noise", -- "noise" or "automata" (cellular automata: random solid start, then the smoothing)
	fill = 0.45,       -- automata only: 0.30-0.70, the share of tiles that start solid
	ground2 = nil,     -- a second open ground family (mud, sand, ...) and ...
	ground2Chance = 0, -- ... the share of the open tiles (0-100 %) it takes
	minRoom = 0,       -- open regions smaller than this many tiles are filled (0 = off)
	maxRoom = 0,       -- open regions larger than this are filled (0 = off); the largest stays when none would
	floorsAbove = 0,   -- 0-2 more cave floors over this one, and ...
	floorsBelow = 0,   -- ... 0-2 under it (each its own seed; no stairs between them)
	mask = nil,        -- nil: the whole box; or height rows of width "0" / "1": only the 1 tiles are written, the
	                   -- mask's edge is solid (the map editor's "Only in the selection" fills it from a hunt zone)
}
-- tests and other scripts may set CINDERS_PARAMS to change the values above
for k, v in pairs(CINDERS_PARAMS or {}) do
	P[k] = v
end
return dofile("tools/editor_scripts/cinders_editor.lua").noiseTerrain(P)
