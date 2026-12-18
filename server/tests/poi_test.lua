-- Run from the server/ folder: luajit tests/poi_test.lua (no engine needed; CI runs it with luajit and lua5.3)
-- Covers the points of interest (data/scripts/chaos/poi_core.lua): clean marks and keys, loading the generated data
-- (bad entries dropped), static + runtime merge and the version, the reveal index (range, floor, cell borders, once
-- only), the discoveries text round trip, what a character is shown, the Chaos NPC names; and that the committed
-- data/chaos_poi.lua and poi_config.lua load and are sane.
dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/poi_core.lua")
local P = ChaosPoi
local cfg = dofile("data/scripts/chaos/poi_config.lua")

local fails, checks = 0, 0
local function ok(cond, what)
	checks = checks + 1
	if not cond then
		fails = fails + 1
		print("FAIL " .. what)
	end
end
local function eq(a, b, what)
	ok(a == b, what .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end

-- ------------------------------------------------------------------ marks and keys
local m = P.mark("hunt", 32091.7, 31154, 2, "Hunting: Penguin (level 1-20)", 1)
eq(m.x, 32091, "integer x"); eq(m.r, 1, "discoverable"); eq(m.n, "Hunting: Penguin (level 1-20)", "name")
eq(P.mark("castle", 1, 1, 7), nil, "unknown kind")
eq(P.mark("temple", 0, 1, 7), nil, "x 0")
eq(P.mark("temple", 1, 1, 16), nil, "floor 16")
eq(P.mark("temple", 70000, 1, 7), nil, "x too big")
eq(P.mark("temple", 10, 10, 7, "T").r, 0, "always by default")
eq(P.key(m), "h7d5b79b22", "key: kind letter and hex position")
eq(#P.key(P.mark("dungeon", 65535, 65535, 15)), 10, "keys are 10 characters")
local letters = {}
for kind, letter in pairs(P.KINDS) do
	ok(not letters[letter], "kind letter " .. letter .. " used twice")
	letters[letter] = kind
end

-- ------------------------------------------------------------------ load and merge
local marks, version = P.load({version = "abc", marks = {
	{k = "temple", x = 100, y = 100, z = 7, n = "Temple of Cinderhold", r = 0},
	{k = "hunt", x = 140, y = 100, z = 7, n = "Hunting: Rat (level 1-10)", r = 1},
	{k = "nope", x = 1, y = 1, z = 7},
	"junk",
	{k = "boss", x = 500, y = 500, z = 8, n = "Dreadscale (island boss)", r = 1}
}})
eq(#marks, 3, "bad entries dropped"); eq(version, "abc", "version")
local none, v0 = P.load(nil)
eq(#none, 0, "no data: no marks"); eq(v0, "", "no data: no version")
local runtime = {P.mark("npc", 103, 100, 7, "Material Broker (professions)"), P.mark("temple", 100, 100, 7, "dup")}
local all, v1 = P.merge(marks, runtime, version)
eq(#all, 4, "merged, one mark per kind and tile")
eq(all[1].n, "Temple of Cinderhold", "the static mark wins")
local _, v2 = P.merge(marks, {}, version)
ok(v1 ~= v2, "the runtime marks change the version")
local _, v3 = P.merge(marks, runtime, version)
eq(v1, v3, "same input, same version")
eq(#P.hash("x"), 8, "hash length")

-- ------------------------------------------------------------------ reveal
local idx = P.index(all)
local seen = {}
eq(#P.near(idx, {x = 100, y = 100, z = 7}, 20, seen), 0, "nothing discoverable within 20")
eq(#P.near(idx, {x = 120, y = 100, z = 7}, 20, seen), 1, "exactly at 20 squares")
eq(#P.near(idx, {x = 119, y = 100, z = 7}, 20, seen), 0, "21 squares: not yet")
eq(#P.near(idx, {x = 140, y = 100, z = 6}, 20, seen), 0, "another floor: no")
eq(#P.near(idx, {x = 140, y = 120, z = 7}, 20, seen), 1, "diagonal (Chebyshev)")
eq(#P.near(idx, {}, 20, seen), 0, "no position")
local found = P.reveal(idx, {x = 150, y = 95, z = 7}, 20, seen)
eq(#found, 1, "revealed"); eq(found[1].k, "hunt", "the hunting area")
eq(#P.reveal(idx, {x = 150, y = 95, z = 7}, 20, seen), 0, "only once")
ok(seen["h008c00647"], "the key is remembered")
-- across cell borders (cells of 32)
local edge = P.index({P.mark("hunt", 64, 64, 7, "edge", 1)})
eq(#P.near(edge, {x = 50, y = 50, z = 7}, 20, {}), 1, "a mark in the next cell")
eq(#P.near(edge, {x = 84, y = 84, z = 7}, 20, {}), 1, "a mark in the cell before")

-- ------------------------------------------------------------------ the discoveries text
local text = P.encodeSeen({h008c00647 = true, B01f401f48 = true})
eq(text, "B01f401f48,h008c00647", "sorted, comma-separated")
local back = P.decodeSeen(text .. ",bad,toolongkey123,,x12")
ok(back.h008c00647 and back.B01f401f48, "round trip"); ok(not back.bad and not back.x12, "junk dropped")
local n = 0
for _ in pairs(back) do
	n = n + 1
end
eq(n, 2, "two keys")
eq(next(P.decodeSeen(nil)), nil, "nothing stored")

-- ------------------------------------------------------------------ the view
local view = P.view(all, {})
eq(#view, 2, "a new character sees the temple and the NPC")
view = P.view(all, seen)
eq(#view, 3, "and what it discovered")
eq(view[1].r, nil, "the view does not tell the reveal flag")
eq(P.npcName(cfg, "Material Broker"), "Material Broker (professions)", "a Chaos NPC, any case")
eq(P.npcName(cfg, "Some Guard"), nil, "not ours")
eq(P.npcName(cfg, "Archivist Odrenna"), "Archivist Odrenna (line spell quests)", "the spell quest NPC is a map mark like the other hub NPCs")

-- the hub's stalls (about 700 tiles from the temple) get their NPCs' marks too
dofile("data/scripts/chaos/npc_booths_core.lua")
do
	local stalls = ChaosNpcBoothsCore.booths(ChaosNpcBoothsCore.cfg())
	eq(#stalls, 16, "sixteen hub stalls")
	local temple = ChaosNpcBoothsCore.cfg().temple
	local asked = 0
	local marks = P.hubMarks(cfg, stalls, function(b)
		asked = asked + 1
		return {{name = b.name:upper(), x = b.x, y = b.y, z = b.z}, {name = "Some Guard", x = b.x, y = b.y, z = b.z}}
	end)
	eq(asked, 16, "every stall is looked at")
	eq(#marks, 16, "one mark per hub NPC, other creatures left out")
	local names = {}
	for _, m in ipairs(marks) do
		eq(m.k, P.npcKind(cfg, m.n:match("^[^(,]*"):gsub("%s+$", "")), "an NPC mark, a quest mark for a quest giver: " .. m.n)
		eq(m.r, 0, "always on the map")
		ok(math.abs(m.x - temple.x) > 100, "far from the temple scan: " .. m.n)
		names[m.n] = true
	end
	ok(names["Archivist Odrenna (line spell quests)"], "Archivist Odrenna has a mark")
	ok(names["Material Broker (professions)"], "a configured name is used")
	ok(names["LOOT BUYER"], "an NPC with no configured name is shown by its own")
	eq(#P.hubMarks(cfg, stalls, function() return {} end), 0, "an empty stall has no mark")
	eq(#P.hubMarks(cfg, nil, function() return {} end), 0, "no stalls")
	ok(cfg.hubRadius >= 0 and cfg.hubRadius <= 3, "hub radius is small")
end

-- ------------------------------------------------------------------ O410: quests on the map
do
	eq(P.npcKind(cfg, "Archivist Maelis"), "quest", "the tales' Archivist gives quests")
	eq(P.npcKind(cfg, "ASCENDANT ORACLE"), "quest", "the ascension quest, any case")
	eq(P.npcKind(cfg, "Material Broker"), "npc", "a service NPC")
	for name in pairs(cfg.questNpcs) do
		ok(cfg.npcs[name] ~= nil, "a quest giver is a Chaos NPC with a shown name: " .. name)
	end
	ok(P.KINDS.quest and P.KINDS.questgoal, "quest kinds")
	local stalls = ChaosNpcBoothsCore.booths(ChaosNpcBoothsCore.cfg())
	local quests = 0
	for _, m in ipairs(P.hubMarks(cfg, stalls, function(b) return {{name = b.name, x = b.x, y = b.y, z = b.z}} end)) do
		if m.k == "quest" then
			quests = quests + 1
			eq(m.r, 0, "a quest giver in town is always on the map")
		end
	end
	ok(quests >= 3, "the hub's quest givers are quest marks (" .. quests .. ")")
	local marks = {
		P.mark("quest", 100, 100, 7, "Archivist Maelis (tales and lore)"),
		P.mark("npc", 110, 100, 7, "Warden Ysolde (faction quartermaster)"),
		P.mark("npc", 120, 100, 7, "Mordecai Ashwager, the Gambler"),
		P.mark("hunt", 300, 300, 8, "Hunting: Dragon, Dragon Lord (level 50-120)", 1),
		P.mark("hunt", 400, 300, 8, "Hunting: Dragon Hatchling, Rat (level 5-60)", 1),
		P.mark("hunt", 500, 300, 8, "Hunting: Dragon (level 40-90)", 1),
		P.mark("hunt", 600, 300, 8, "Hunting: Rat (level 1-10)", 1)
	}
	eq(P.findNpc(marks, "archivist maelis"), marks[1], "find an NPC: its name then a bracket")
	eq(P.findNpc(marks, "Mordecai Ashwager"), marks[3], "find an NPC: its name then a comma")
	eq(P.findNpc(marks, "Ward"), nil, "a part of a word is not the NPC")
	eq(P.findNpc(marks, ""), nil, "no name")
	local hm = P.huntMonsters(marks[4])
	eq(#hm, 2, "hunt monsters") eq(hm[2], "dragon lord", "hunt monsters lower case")
	local hs = P.huntsFor(marks, {"Dragon"}, 2)
	eq(#hs, 2, "hunts of a monster, at most the limit") eq(hs[1], marks[4], "in the list's order")
	eq(#P.huntsFor(marks, {"Dragon Hatchling"}, 5), 1, "a whole name only")
	local goals = P.goals({
		{x = 32378, y = 32226, z = 8, n = "Teeth in the Cellars: go down"},
		{npc = "Warden Ysolde", n = "Lantern Road: ask Ysolde"},
		{npc = "Nobody Here", n = "lost"},
		{hunts = {"Dragon", "Rat"}, n = "Dragon Census: 40 dragons"},
		{x = 32378, y = 32226, z = 8, n = "the same tile again"},
		{x = 0, y = 1, z = 7, n = "bad"}, "junk"
	}, marks, {questHunts = 2, questGoalMax = 12})
	eq(#goals, 4, "goals: a place, an NPC, two hunts; unknown NPC, a repeated tile and a bad place left out")
	eq(goals[1].k, "questgoal", "a goal mark") eq(goals[2].x, 110, "the NPC's tile") eq(goals[3].x, 300, "a hunting area")
	eq(goals[2].n, "Lantern Road: ask Ysolde", "the step text")
	eq(#P.goals({{x = 1, y = 1, z = 7}, {x = 2, y = 1, z = 7}, {x = 3, y = 1, z = 7}}, {}, {questGoalMax = 2}), 2, "at most questGoalMax")
	ok(P.goalsHash(goals) ~= P.goalsHash({goals[1]}), "the hash follows the list")
	eq(P.goalsHash({}), P.goalsHash(nil), "no goals")
	ok(cfg.questMs >= 1000 and cfg.questGoalMax > 0, "quest goal config")
end

-- ------------------------------------------------------------------ O415: marks over NPC heads
do
	ok(cfg.marks and cfg.marks.locked == false, "the grey mark for a level-locked quest is off by default")
	ok(cfg.marks.max >= 8, "marks config")
	local merged = P.mergeMarks({
		{npc = "Archivist Maelis", mark = "new"},
		{npc = "archivist maelis", mark = "ready"},
		{npc = "Warden Ysolde", mark = "locked"},
		{npc = "Warden Ysolde", mark = "new"},
		{npc = "Archivist Odrenna", mark = "locked"},
		{npc = "Nobody", mark = "sparkly"}, {npc = "", mark = "new"}, {mark = "new"}, "junk"
	}, cfg)
	eq(merged["archivist maelis"].m, "ready", "the strongest mark wins (ready over new)")
	eq(merged["archivist maelis"].n, "Archivist Maelis", "the name of the first entry is kept")
	eq(merged["warden ysolde"].m, "new", "new over locked")
	eq(merged["archivist odrenna"].m, "locked", "locked alone stays")
	eq(merged["nobody"], nil, "an unknown mark is dropped")
	local n = 0
	for _ in pairs(merged) do n = n + 1 end
	eq(n, 3, "three NPCs")
	-- O1031: progress (grey ?) sits under new and ready, over locked
	local pm = P.mergeMarks({
		{npc = "A", mark = "progress"}, {npc = "A", mark = "locked"},
		{npc = "B", mark = "progress"}, {npc = "B", mark = "new"},
		{npc = "C", mark = "ready"}, {npc = "C", mark = "progress"},
		{npc = "D", mark = "progress"}
	}, cfg)
	eq(pm.a.m, "progress", "progress over locked"); eq(pm.b.m, "new", "new over progress")
	eq(pm.c.m, "ready", "ready over progress"); eq(pm.d.m, "progress", "progress alone stays")
	local many = {}
	for i = 1, 40 do many[#many + 1] = {npc = "Npc " .. string.format("%02d", i), mark = i <= 3 and "ready" or "new"} end
	local capped = P.mergeMarks(many, {marks = {max = 5}})
	local c = 0
	for _ in pairs(capped) do c = c + 1 end
	eq(c, 5, "at most marks.max NPCs")
	ok(capped["npc 01"] and capped["npc 02"] and capped["npc 03"], "the strongest are kept when capped")
	-- diffs: only what changed
	local set, clear = P.markDiff({}, merged)
	eq(#set, 3, "first send: all of them"); eq(#clear, 0, "none cleared")
	eq(set[1].n, "Archivist Maelis", "sorted by name")
	set, clear = P.markDiff(merged, merged)
	eq(#set + #clear, 0, "nothing changed: nothing to send")
	local after = P.mergeMarks({{npc = "Archivist Maelis", mark = "ready"}, {npc = "Warden Ysolde", mark = "ready"}}, cfg)
	set, clear = P.markDiff(merged, after)
	eq(#set, 1, "one changed"); eq(set[1].n, "Warden Ysolde", "which"); eq(set[1].m, "ready", "to ready")
	eq(#clear, 1, "one gone"); eq(clear[1], "Archivist Odrenna", "which")
	set, clear = P.markDiff(after, {})
	eq(#set, 0, "all gone"); eq(#clear, 2, "both cleared")
	set, clear = P.markDiff(nil, nil)
	eq(#set + #clear, 0, "nil lists")
end

-- ------------------------------------------------------------------ the committed data and the config
local data = dofile("data/chaos_poi.lua")
local loaded, ver = P.load(data)
ok(#loaded > 0 and #loaded == #data.marks, "every committed mark is valid (" .. #loaded .. ")")
ok(#ver == 12, "the committed data has a version")
local kinds, keys, discoverable = {}, {}, 0
for _, mk in ipairs(loaded) do
	kinds[mk.k] = (kinds[mk.k] or 0) + 1
	ok(not keys[P.key(mk)], "one mark per kind and tile: " .. P.key(mk))
	keys[P.key(mk)] = true
	ok(mk.n ~= "", "every mark has a name")
	if mk.r == 1 then
		discoverable = discoverable + 1
	end
	if mk.k == "hunt" or mk.k == "boss" then
		eq(mk.r, 1, "hunting areas and bosses are discovered: " .. mk.n)
	end
	if mk.k == "temple" or mk.k == "depot" or mk.k == "craft" then
		eq(mk.r, 0, "temples, depots, crafting are always shown: " .. mk.n)
	end
end
ok((kinds.temple or 0) > 0 and (kinds.hunt or 0) > 0 and (kinds.depot or 0) > 0, "temples, depots and hunting areas")
ok(#P.encodeSeen(keys) < 16 * 1024, "all discoveries fit in a few KB")
-- the portals' action ids come from the owning systems' configs (no number written twice)
local ids = P.portalIds(cfg.portals, function(file) return dofile("data/scripts/chaos/" .. file) end, _G)
local n = 0
for aid, p in pairs(ids) do
	n = n + 1
	ok(P.KINDS[p.kind] ~= nil, "portal " .. aid .. " has a known kind")
	ok(aid >= 47000 and aid < 48000, "portal " .. aid .. " is a Chaos action id")
end
eq(n, #cfg.portals, "every portal of the config resolves to an action id")
eq(P.dig({a = {b = {c = 5}}}, {"a", "b", "c"}), 5, "dig")
eq(P.dig({a = 1}, {"a", "b"}), nil, "dig through a number")
local partial = P.portalIds({{kind = "portal", name = "x", config = "missing.lua", path = {"aid"}},
	{kind = "nope", name = "y", global = {"G", "id"}}, {kind = "guild", name = "z", global = {"G", "id"}}},
	function() return nil end, {G = {id = 47999}})
ok(partial[47999] and partial[47999].kind == "guild", "a global path; a missing config and an unknown kind are left out")
ok(cfg.revealRange > 0 and cfg.checkMs >= 500, "config")

-- ------------------------------------------------------------------ cost: one reveal check of 1000 characters
local bigIdx = P.index(loaded)
local t0 = os.clock()
local sets = {}
for i = 1, 1000 do
	local mk = loaded[(i % #loaded) + 1]
	sets[i] = sets[i] or {}
	P.reveal(bigIdx, {x = mk.x + 5, y = mk.y, z = mk.z}, cfg.revealRange, sets[i])
end
local ms = (os.clock() - t0) * 1000
print(string.format("reveal check of 1000 characters over %d marks: %.2f ms", #loaded, ms))
ok(ms < 200, "a reveal check stays cheap")

print(string.format("poi_test: %d checks, %d failed", checks, fails))
if fails > 0 then
	os.exit(1)
end
