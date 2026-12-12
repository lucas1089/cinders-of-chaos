-- new_spells_necro_test.lua: the Necromancer line's new spells (O982 lot 5): the config rows, the pure rules of
-- new_spells_necro_core.lua (Dark Pact, Soul Harvest, Graveyard Chill, Calcify, the heals, Requiem's corpses).
-- Run from server/: luajit tests/new_spells_necro_test.lua (also lua5.3)
dofile("data/scripts/chaos/new_spells_config.lua")
ChaosNewSpells.load()
dofile("data/scripts/chaos/new_spells_necro_core.lua")
local N, K = ChaosNewSpells, ChaosNecroNewCore

local checks = 0
local function ok(cond, msg)
	checks = checks + 1
	if not cond then
		error("FAIL " .. msg, 2)
	end
end
local function near(a, b, msg)
	ok(math.abs(a - b) < 1e-9, msg .. " (" .. tostring(a) .. " ~= " .. tostring(b) .. ")")
end

-- the 27 rows: ids 364-390, one key each, every one by the slot order A1 A2 A3 A4 A5 aura buff debuff heal
local slots = {"A1", "A2", "A3", "A4", "A5", "aura", "buff", "debuff", "heal"}
local byId = {}
for key, s in pairs(N.spells) do
	if s.id >= 364 and s.id <= 390 then
		ok(byId[s.id] == nil, "id " .. s.id .. " twice")
		byId[s.id] = key
		ok(s.slot == slots[(s.id - 364) % 9 + 1], key .. ": slot " .. tostring(s.slot))
	end
end
for id = 364, 390 do
	ok(byId[id], "a row for spell id " .. id)
end
ok(N.validate and #N.validate() == 0, "ChaosNewSpells.validate is clean")

-- Dark Pact and Soul Harvest on the caster's spells
near(K.spellFactor(false, false, 0), 1, "no buff: x1")
near(K.spellFactor(true, false, 0), 1.10, "Dark Pact: +10%")
near(K.spellFactor(false, true, 3), 1.06, "Soul Harvest 3 stacks: +6%")
near(K.spellFactor(false, true, 40), 1.20, "Soul Harvest holds at 10 stacks")
near(K.spellFactor(true, true, 10), 1.30, "both add")
ok(K.harvestStack(0) == 1 and K.harvestStack(10) == 10, "a kill adds one stack, at most 10")

-- Graveyard Chill and Calcify on the minions
near(K.minionBonus(true), 0.06, "Graveyard Chill: minions +6%")
near(K.minionBonus(false), 0, "no aura: no bonus")
ok(K.calcifyHit(-100, true) == -85, "Calcify: a minion takes 15% less")
ok(K.calcifyHit(-100, false) == -100, "no Calcify: the hit unchanged")
ok(K.calcifyHealth(1000) == 1250, "Calcify: minions +25% health")

-- the heals
local lo, hi = K.heal("corpse_feast", 100, 50, 1000, true)
ok(lo > 0 and hi > lo, "Corpse Feast heals")
local lo2 = K.heal("corpse_feast", 100, 50, 1000, false)
ok(lo2 < lo, "Corpse Feast heals less without a corpse")
local a1 = K.heal("grave_restoration", 100, 50, 1000)
local a2 = K.heal("grave_restoration", 200, 50, 1000)
local a3 = K.heal("grave_restoration", 100, 100, 1000)
ok(a2 > a1 and a3 > a1, "Grave Restoration reads the level and the magic level")
ok(K.minionHeal("bone_mending", 1000) == 200, "Bone Mending: 20% of a minion's health")
ok(K.minionHeal("grave_restoration", 500) == 100, "Grave Restoration: 20% of the shade's health")

-- Requiem of the Hollow and Dark Pact's price
near(K.corpseFactor(0), 1, "no corpse: x1")
near(K.corpseFactor(3), 1.24, "three corpses: +24%")
near(K.corpseFactor(9), 1.40, "at most five corpses")
ok(K.pactCost(1000) == 100, "Dark Pact takes 10% of the health")
ok(K.pactCost(1) == 0 and K.pactCost(5) <= 4, "Dark Pact never takes the last point")

print("new_spells_necro_test: " .. checks .. " checks ok")
