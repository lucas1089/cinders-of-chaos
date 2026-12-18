-- Every hunt monster and boss of bounty_pool.lua is listed once (O1046): consumers key the pool by name (loot.lua
-- poolEntry, the class loot and jewelry rows of class_loot.lua / jewelry.lua through MonsterType(name)), so a second line
-- of a name lands on the one type of that name. A base file registered as "Demon (Goblin)" but named "Demon" gave the level
-- 137 Demon the level 8 rows as well; tools/gen_bounty_pool.py now leaves such a type out.
-- Run from server/: luajit tests/bounty_pool_names_test.lua (and lua5.3)
local pool = dofile("data/scripts/chaos/bounty_pool.lua")
local fails = 0
for _, group in ipairs({"hunt", "bosses"}) do
	local seen = {}
	for i, e in ipairs(pool[group] or {}) do
		local key = tostring(e.name):lower()
		if seen[key] then
			fails = fails + 1
			print(string.format("FAIL %s: %s at %d and %d", group, e.name, seen[key], i))
		end
		seen[key] = seen[key] or i
	end
end
-- O1048: the base copy is "Goblin Demon" (tools/patch_base_goblin_demon.py), a level 8 hunt of its own; the Demon line is the
-- level 137 type alone, and the bestiary counts the 34 copies under their own name
local function lines(name)
	local out = {}
	for _, e in ipairs(pool.hunt or {}) do
		if e.name == name then
			out[#out + 1] = e
		end
	end
	return out
end
local function want(cond, what)
	if not cond then
		fails = fails + 1
		print("FAIL " .. what)
	end
end
local gd, demon = lines("Goblin Demon"), lines("Demon")
want(#gd == 1 and gd[1].level == 8 and gd[1].exp == 25 and gd[1].health == 50, "Goblin Demon: one line at level 8")
want(#demon == 1 and demon[1].level == 137, "Demon: one line, the level 137 type")
want(#lines("Demon (Goblin)") == 0, "no Demon (Goblin) line")
local spawns = dofile("data/scripts/chaos/bestiary_spawns.lua")
want(spawns["goblin demon"] and spawns["goblin demon"].spawns == 34, "bestiary spawns: goblin demon, 34")
want(spawns["demon (goblin)"] == nil, "bestiary spawns: no demon (goblin) key")
if #(pool.hunt or {}) < 100 then
	fails = fails + 1
	print("FAIL the pool has " .. #(pool.hunt or {}) .. " hunt monsters")
end
if fails > 0 then
	print(fails .. " failed")
	os.exit(1)
end
print("bounty pool names ok (" .. #pool.hunt .. " hunt, " .. #(pool.bosses or {}) .. " bosses)")
