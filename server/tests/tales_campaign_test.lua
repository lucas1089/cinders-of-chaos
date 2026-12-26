-- Run from the server/ folder: luajit tests/tales_campaign_test.lua (CI runs it with luajit and lua5.3)
-- The tales on the campaign world (O1119): tales_campaign_config.lua over tales_config.lua by tales_campaign_core.lua. The rows only change
-- words and targets, both languages, no town of the base map left, the fallback when a zone changes, the tales of the Reaches
-- (slots, storages, levels, rewards against the curve of the Archivist's tales), and the base map untouched.
local function eq(a, b, m) if a ~= b then error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2) end end
dofile("data/scripts/chaos/tales_core.lua")
local M = ChaosTalesCore
local D = "data/scripts/chaos/"
local A = dofile(D .. "tales_campaign_core.lua")
local function rowsOf() return dofile(D .. "tales_campaign_config.lua") end

-- every monster the rows name, as one hunt (tools/world_campaign.py tale_faults holds them to the real world)
local function allHunts(skip)
	local r, names, seen = rowsOf(), {}, {}
	local function add(list)
		for _, n in ipairs(list or {}) do
			if n ~= skip and not seen[n] then seen[n] = true names[#names + 1] = n end
		end
	end
	for _, t in pairs(r.tales) do for _, s in pairs(t.steps or {}) do add(s.monsters) end end
	for _, t in ipairs(r.high) do for _, s in ipairs(t.steps) do if (s.count or 0) > 1 then add(s.monsters) end end end
	return {{name = "Estrada das Cinzas", low = 8, high = 2500, monsters = names}}
end
local function load(hunts)
	local before = ChaosPlace
	ChaosPlace = {place = function(key, step)
		if key == "tale.hunts" then return {zones = hunts} end
		if hunts and key:find("%.visit$") or hunts and key:find("%.elite$") then step.campaignZone = "Estrada das Cinzas" end
		return step
	end}
	local c = dofile(D .. "tales_config.lua")
	ChaosPlace = before
	return c
end
local function by(c, key) for _, t in ipairs(c.tales) do if t.key == key then return t end end end

local base, world = load(nil), load(allHunts())
local rows = rowsOf()
eq(#M.problems(world), 0, "config sound: " .. table.concat(M.problems(world), "; "))

-- the base map: nothing changes, no tale of the Reaches
eq(by(base, "cellar_teeth").steps[2].monsters[1], "Rat", "the base map keeps its rats")
eq(by(base, rows.high[1].key), nil, "no tale of the Reaches on the base map")
assert(by(base, "troll_toll").steps[2].text.en:find("in Mirewake", 1, true), "and its towns")

-- the campaign: rows of known tales, same steps, counts, slots and rewards
for key, r in pairs(rows.tales) do
	local o, t = by(base, key), by(world, key)
	assert(o and t, "a tale of tales_config.lua: " .. key)
	assert(type(r.zone) == "string", "a zone: " .. key)
	for i, s in pairs(r.steps or {}) do
		assert(o.steps[i], key .. ": no step " .. tostring(i))
		assert(not s.monsters or o.steps[i].kind == "kill", key .. ": monsters belong to a kill")
		assert(not s.reply or o.steps[i].kind == "talk", key .. ": a reply belongs to a talk")
		assert(o.steps[i].kind ~= "elite", key .. ": the world writes the elite's text")
		for _, k in ipairs({"kind", "count", "npc", "count"}) do assert(s[k] == nil, key .. ": " .. k .. " stays") end
	end
	eq(#o.steps, #t.steps, key .. " steps") eq(o.slot, t.slot, key) eq(o.minLevel, t.minLevel, key)
	eq(o.rewards.gold, t.rewards.gold, key) eq(o.requires, t.requires, key)
	for i, s in ipairs(o.steps) do eq(s.count, t.steps[i].count, key) eq(s.kind, t.steps[i].kind, key) end
end
eq(by(world, "cellar_teeth").steps[2].monsters[1], "Swampling", "the campaign's own targets")
eq(#by(world, "cellar_teeth").steps[2].monsters, 2, "and only them")

-- words: both languages, no town of the base map, no substitute note, the monsters of a kill named, no long dash
local GONE = {"Mirewake", "Bellwatch", "Thornmere", "Ashstrand", "Rimeholt", "Anvildeep", "Brassgate", "Nightwrack", "Slagdelve", "Dunescar",
	"also counts", "também conta", "\226\128\148", "\226\128\147"}
local talks = 0
for _, t in ipairs(world.tales) do
	local texts = {t.name, t.story, t.outro}
	for _, s in ipairs(t.steps) do
		texts[#texts + 1] = s.text
		texts[#texts + 1] = s.reply
		if s.kind == "talk" then
			talks = talks + 1
			local w = rows.npcs[s.npc]
			assert(s.text.en:find(s.npc .. " in " .. w.en, 1, true), t.key .. ": " .. s.text.en)
			assert(s.text.pt:find(w.pt .. ",", 1, true), t.key .. ": " .. s.text.pt)
			assert(not s.text.en:find("in Cinderhold", 1, true) and not s.text.pt:find("em Cinderhold", 1, true), t.key)
		elseif s.kind == "kill" and s.count > 1 and (rows.tales[t.key] or t.slot >= 90) then
			for _, n in ipairs(s.monsters) do
				local short = n:gsub(" Wrym$", "")
				assert(s.text.en:find(short, 1, true) and s.text.pt:find(short, 1, true), t.key .. " names " .. n)
			end
		end
	end
	for _, x in ipairs(texts) do
		assert(type(x.en) == "string" and type(x.pt) == "string" and x.en ~= "" and x.pt ~= "", "both languages: " .. t.key)
		for _, g in ipairs(GONE) do
			assert(not x.en:find(g, 1, true) and not x.pt:find(g, 1, true), t.key .. " still says " .. g)
		end
	end
	assert(#t.story.en <= 560 and #t.story.pt <= 640, "a story fits the window: " .. t.key .. " " .. #t.story.en .. " " .. #t.story.pt)
end
assert(talks >= 20, "talk steps: " .. talks)
assert(world.story.text.en:find("Brenmoor Camp", 1, true) and world.story.text.pt:find("%s", 1, true), "the story's first word")

-- a zone changed in the Forge: the tale keeps its old story with a target that lives there; a tale of the Reaches is not offered
local changed = load(allHunts("Swampling"))
local t = by(changed, "cellar_teeth")
eq(t.steps[2].monsters[1], "Rat", "the old story")
assert(#t.steps[2].monsters == 3 and t.steps[2].text.pt:find("também conta", 1, true), "with a substitute")
eq(by(load(allHunts("Umbral Devourer")), "last_horizon"), nil, "no hunt, no tale")
local c2 = load(nil)
local left = A.apply(c2, rowsOf(), allHunts("Swampling"), {})
eq(#left, 1, "the rows left out") eq(left[1][1], "cellar_teeth") eq(left[1][2], "Swampling")

-- without a map (the wiki): every row, the zone in the elite's text
local wiki = load(nil)
eq(#A.apply(wiki, rowsOf(), nil, {["Estrada das Cinzas"] = "Ash Road"}), 0)
eq(by(wiki, "cinderhold_1").steps[1].text.en, "Defeat Gnawbone the Page-Eater at the marked spot in Ash Road")

-- the tales of the Reaches: every slot from 90 on once, none left out, their own storages, levels rising, rewards within the curve
local H = dofile(D .. "forge_hunts_core.lua")
local curve = dofile(D .. "forge_hunts_config.lua")
local lastLevel, seen, slotOf = 599, {}, {}
for _, h in ipairs(rows.high) do
	assert(not slotOf[h.slot], "a slot of its own: " .. h.key) slotOf[h.slot] = true
	assert(h.minLevel > lastLevel and h.band[1] == h.minLevel and h.band[2] <= 2500, "levels rise: " .. h.key) lastLevel = h.minLevel
	for _, k in ipairs({M.stateKey(h), M.countKey(h)}) do
		assert(k >= 7103430 and k <= 7103499 and not seen[k], "own storage: " .. h.key) seen[k] = true
	end
	local gold, xp, rep = H.worth(curve, h.minLevel)
	assert(h.rewards.gold <= gold * 1.05 and h.rewards.gold >= gold * 0.7, h.key .. " gold " .. h.rewards.gold .. " of " .. gold)
	assert(h.rewards.xpLevels <= xp * 1.05 and h.rewards.rep <= rep * 1.05, h.key .. " experience and reputation")
	assert(world.factions[h.faction] and h.zone, h.key)
end
for i = 90, 89 + #rows.high do assert(slotOf[i], "slot " .. i .. " is used") end
eq(M.stateKey({slot = 110}), 7103470) eq(M.countKey({slot = 124}), 7103499)
eq(M.stateKey({slot = 90}), 7103430) eq(M.countKey({slot = 109}), 7103469) eq(M.stateKey({slot = 89}), 7102169, "the Forge's block stays")
-- a tale starts at least every 250 levels from 560 up
local starts = {}
for _, x in ipairs(world.tales) do if x.minLevel >= 560 then starts[#starts + 1] = x.minLevel end end
table.sort(starts)
for i = 2, #starts do assert(starts[i] - starts[i - 1] <= 250, "a gap from " .. starts[i - 1] .. " to " .. starts[i]) end
print("tales_campaign_test: OK (" .. #world.tales .. " tales)")
