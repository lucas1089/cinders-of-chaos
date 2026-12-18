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
if #(pool.hunt or {}) < 100 then
	fails = fails + 1
	print("FAIL the pool has " .. #(pool.hunt or {}) .. " hunt monsters")
end
if fails > 0 then
	print(fails .. " failed")
	os.exit(1)
end
print("bounty pool names ok (" .. #pool.hunt .. " hunt, " .. #(pool.bosses or {}) .. " bosses)")
