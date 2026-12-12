-- class_tree.lua: the class part of the passive tree (docs/CLASSES.md "Phase 2b"), ChaosClassTree.
--
-- The tree (passivetree_data.lua, generated from the client's treedata/nodes.lua) has, next to the shared nodes:
--   * per-class keystone variants on nodes 621 (Wrath) and 624 (Resolve) for the Warrior, Ranger and Mystic lines
--     (ChaosClasses.keystoneKey: the base classes keep the old vocation's pair, the Juggernaut, Berserker, Deadeye and
--     Beastmaster swap one keystone for one of their own), and since 2026-10-12 the Iron Sage's Overgrowth on 621 and
--     the Sentinel's Thorns on 624 (the old druid pair; keyed by the class key); since 2026-10-20 a signature pair for
--     every class of the Thief, Necromancer, Monk and Templar lines too (class_keystones_config.lua, keyed by the class
--     key; effects in passivetree_keystones.lua);
--   * a class section for the Thief, Necromancer, Monk and Templar lines (nodes 625-664): a start node of the line,
--     three line nodes and two ascended paths of three nodes, each ending in the ascended class's keystone. The start
--     node is not a node of the server's data: its edges are the root's (node 1), so the section grows from the start
--     like any other branch and every connectivity check (save, refund, build codes) works unchanged.
--   * since O449 the same for the Warrior, Ranger and Mystic lines (nodes 673-705: start nodes 673 / 683 / 693, line nodes,
--     paths, masteries 703-705); their keystones are ks flags read from the passive bonuses (section_keystones_core.lua), only
--     Wolfbond (the wolf factor, read in the spells' Lua state) has a bit and numbers here.
--   * a second keystone for each of those four lines, for the base class and both ascended classes, on main tree
--     leaves (383 Blackblood Creed, 369 Covenant of the Grave, 390 Scarred Discipline, 376 Penitent's Wrath).
--   Nodes a class may hold are marked in the data (`c` = {[class key] = true}); nodes without `c` are for everyone.
--
-- What the class nodes do: their stats are flags (`ks...` keystones, `ct...` class notables) or ordinary tree stats.
-- The numbers of the flags live here (fx below); the combat scripts read them through ChaosClassTree.value(player, key).
-- The flags are kept in one player storage (a bit per key), written by passivetree.lua after every apply, because the
-- spells run in another Lua state than the scripts and the storage is what both see.
--
-- Pure apart from has()/value()/write(), which only use getStorageValue / setStorageValue. Loaded by the scripts
-- (passivetree.lua, the class combat scripts) and the spells (dofile). Tests: server/tests/class_tree_test.lua.
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.

ChaosClassTree = ChaosClassTree or {}
local M = ChaosClassTree

-- the player storage of the flags (Chaos.storage.passiveClassFx)
M.storage = 7100022

-- bit order of the flags: append only (a stored value is re-written at every login anyway)
M.keys = {
	-- keystones of the old lines' ascended classes (nodes 621 / 624 variants)
	"ksImmovable", "ksUndyingRage", "ksHuntersFocus", "ksPackAlpha",
	-- keystones of the class sections
	"ksLivingShadow", "ksWayOfTheBlade", "ksHoardedSouls", "ksBoneColossus", "ksHundredHands", "ksFlowingMercy",
	"ksDivineVerdict", "ksBastion",
	-- class notables
	"ctTwinFangs", "ctFleetShadow", "ctIronParry", "ctSpreadingBlight", "ctLingeringRot", "ctLegion", "ctBannerBearer",
	"ctNerveStrike", "ctDeepMantra", "ctBurningZeal", "ctSanctuary",
	-- the second keystone of the Thief, Necromancer, Monk and Templar lines (any class of the line; main tree nodes 383,
	-- 369, 390, 376, converted from mythic leaves in 2026-10)
	"ksBlackbloodCreed", "ksGraveCovenant", "ksScarredDiscipline", "ksPenitentWrath",
	-- the keystone of the Beastmaster's class section (O449): the wolf factor is read in the spells' Lua state. The five
	-- other keystones of the Warrior, Ranger and Mystic sections are read from the passive bonuses by the keystone script
	-- (section_keystones_config.lua), they need no bit here
	"ksWolfbond"
}
M.bit = {}
for i, key in ipairs(M.keys) do
	M.bit[key] = i - 1
end

-- the numbers (the client tooltips in treedata/nodes.lua repeat them; class_tree_test.lua checks that)
M.fx = {
	-- Juggernaut (621): damage taken -reduction, -lowReduction while below lowHealth of the maximum health
	ksImmovable = {reduction = 0.08, lowReduction = 0.16, lowHealth = 0.5},
	-- Berserker (624): melee weapon hits heal heal x the damage dealt, lowHeal below lowHealth
	ksUndyingRage = {heal = 0.04, lowHeal = 0.08, lowHealth = 0.5},
	-- Deadeye (621): distance weapon hits on the same target +perHit each, at most maxBonus; another target resets
	ksHuntersFocus = {perHit = 0.04, maxBonus = 0.20, resetMs = 6000},
	-- Beastmaster (624): every wolf hit (the companions' bites and the wolf spells) x (1 + bonus), ChaosClasses.wolfFactor (O332; was bites and Feral Command); companions take -reduction damage
	ksPackAlpha = {bonus = 0.35, reduction = 0.20},
	-- Ninja: a dodge or leaving Shadow Veil opens a window of durationMs: weapon hits and strikes +bonus
	ksLivingShadow = {bonus = 0.25, durationMs = 4000},
	-- Samurai: Counter Stance parries every melee hit while it lasts (not only the first); a hit taken keeps keepShare of
	-- the Bushido stacks (instead of none)
	ksWayOfTheBlade = {keepShare = 0.5},
	-- Lich: Soul Hoard +perFreeSlot per empty shade slot (instead of the base 25%), and +withShade while the shade is out
	ksHoardedSouls = {perFreeSlot = 0.40, withShade = 0.15},
	-- Bone Lord: the Bone Golem hits x (1 + hit) and has x (1 + health) health
	ksBoneColossus = {hit = 0.60, health = 0.50},
	-- Shadowfist: a focus crit adds a chi, at most one every icdMs
	ksHundredHands = {chi = 1, icdMs = 1000},
	-- Iron Sage (the line's healer): Kindled Breath also heals the next most hurt party member for `share` of it
	ksFlowingMercy = {share = 0.40},
	-- Inquisitor: a Radiant Strike has chance to judge its target (Judgement's full effect and duration)
	ksDivineVerdict = {chance = 0.20},
	-- Sentinel: aura +reduction and +radius; Aegis of Faith also covers the party members under the aura at partyShare
	ksBastion = {reduction = 0.04, radius = 1, partyShare = 0.5},
	-- Ninja notables
	ctTwinFangs = {offhandShare = 0.15}, -- the off-hand strike: 50% -> 65% of the hit
	ctFleetShadow = {evasion = 0.04}, -- evasion +4%
	-- Samurai notable: Counter Stance answers x (1 + bonus), the stance window +windowMs
	ctIronParry = {bonus = 0.5, windowMs = 1000},
	-- Lich notables
	ctSpreadingBlight = {spread = 1}, -- Withering Curse spreads to one more enemy
	ctLingeringRot = {bonus = 0.25}, -- Soul Rot +25%
	-- Bone Lord notables
	ctLegion = {skeletons = 1}, -- one more skeleton
	ctBannerBearer = {damage = 0.15}, -- Banner of Bones: minions +15% damage more (30% -> 45%)
	-- Shadowfist notable: Pressure Points +perStack per stack more (5% -> 6%)
	ctNerveStrike = {perStack = 0.01},
	-- Iron Sage notable: Mantra of Stone takes reduction off instead of 8%
	ctDeepMantra = {reduction = 0.11},
	-- Inquisitor notable: Radiant Strikes +share of the hit (25% -> 30%)
	ctBurningZeal = {share = 0.05},
	-- Sentinel notable: the aura's regeneration +regen of the maximum health per second (0.4% -> 0.5%)
	ctSanctuary = {regen = 0.001},
	-- The line keystones (one per line, for the base class and both ascended classes; each has a price):
	-- Thief line (383): every attack (auto attack, attack spell, single target or area) poisons as Poison Blades does (buff or not), the poison x (1 + poisonBonus);
	-- evasion x evasionScale. poisonBonus was 0.60 until 2026-10-12: measured, the gain at level 1000 was twice the
	-- computed one and put the Ninja level with the Deadeye (server/data/spells/README.md "Line keystones, masteries
	-- and weapons measured in game")
	ksBlackbloodCreed = {poisonBonus = 0.30, evasionScale = 0.5},
	-- Necromancer line (369): minion hits x (1 + minionHit), minion health x (1 + minionHealth); the own spells
	-- x (1 - ownSpell) (necro_lib.lua ChaosNecro.values; the wand's auto attack and the heals are not spells of the line).
	-- classMinionHit: minionHit of a class instead of the line's (the Bone Lord's damage is 60-65% minions: +50% put it
	-- ahead of the Deadeye on one target, measured 2026-10-12)
	ksGraveCovenant = {minionHit = 0.50, minionHealth = 0.50, ownSpell = 0.25, classMinionHit = {bonelord = 0.20}},
	-- Monk line (390): no evasion; a hit taken from a creature gives `chi` (at most one every icdMs); while holding
	-- minChi or more, damage taken x (1 - reduction)
	ksScarredDiscipline = {chi = 1, icdMs = 2000, minChi = 3, reduction = 0.10},
	-- Templar line (376): a melee / ranged hit taken is answered with a holy strike on the attacker for share x the
	-- damage taken + perMagicLevel x magic level, at most one every icdMs; the own defence aura's reduction x auraScale
	ksPenitentWrath = {share = 0.40, perMagicLevel = 4, icdMs = 500, auraScale = 0.5},
	-- Beastmaster section keystone (O449, node 692): every wolf hit (the companions' bites and the wolf spells) x (1 + bonus)
	-- more, together with Pack Alpha's factor (ChaosClasses.wolfFactor); price: the owner's own bow and crossbow hits x price
	ksWolfbond = {bonus = 0.20, price = 0.92},
}

-- The lines that were tuned without a tree (their kits matched the other classes' numbers with tree points): every
-- damage they deal is x the factor of their level (linear between the points, the end values outside), applied with the
-- tree's damage bonuses (passivetree_effects.lua). It replaces the level factors that stood in for the tree (the Thief
-- line's spellLevelScale, the Monk's, the Templar's, necro_config.lua levelScale). Keyed by class key, else by the line's
-- key. Measured: server/data/spells/README.md "Classes with the passive trees". Classes without an entry: 1.
-- O430 (2026-11-06, owner: "balance the classes that are far from the median DPS"): every class has points at 60, 100, 500, 800 and
-- 1000 now (levels below 60 as before; the curve is interpolated in the logarithm between 100 and 500 and 500 and 1000). They
-- bring every class within +-25% of the level median on 1 target and on 5 targets (server/tools/class_dps_model.py --check; the
-- measured table is server/data/spells/class_dps_measured.csv; the cause per class: server/data/spells/README.md "Class DPS balance
-- (O430)"). The identity pass comments below tell why each curve stood where it did before.
M.classDamage = {
	-- Class identity pass (2026-10-28, owner: every class a clear strength and a real weakness; docs/CLASSES.md "Class identity
	-- (2026-10-28)"): the boss damage of each class against the Deadeye's moved into a band per role (server/tools/boss_model.py,
	-- data/scripts/chaos/boss_balance_config.lua) and the pack cleave (pace_config.lua) into a band per role
	-- (server/tools/pack_model.py). Every class that moved has a point at level 250 with its old level 300 value, so the levels
	-- below 250 play as before, and a point at 800 (the curve between 300 and 1000 was a straight line). The Warrior, Mystic and
	-- Illusionist lines now have entries: the Juggernaut and the Elementalist keep a flat 1 under their own keys (a class entry
	-- wins over the line's).
	warrior = {{60, 1.01}, {100, 0.97}, {300, 0.767}, {500, 0.661}, {800, 0.759}, {1000, 0.818}},
	-- O982 (the Warrior line's new spells): the Juggernaut's level 1000 damage rose about 4% in class_dps_model.py, so 0.86 -> 0.827
	juggernaut = {{60, 1}, {100, 1}, {300, 1}, {500, 1}, {800, 0.913}, {1000, 0.827}},
	mystic = {{60, 1}, {100, 0.888}, {300, 1.38}, {500, 2.205}, {800, 1.71}, {1000, 1.465}},  -- O982 Mystic line: +1..2% to stay neutral with the new spells
	elementalist = {{60, 1}, {100, 1.004}, {300, 1.078}, {500, 1.154}, {800, 1.2}, {1000, 1.233}},  -- O982 Mystic line: neutral with the new spells
	illusionist = {{60, 1}, {100, 1}, {250, 1.05}, {300, 1.1}, {500, 1.276}, {800, 1.387}, {1000, 1.428}},  -- O982 Mystic line: neutral with the new spells
	thief = {{60, 0.48}, {100, 0.768}, {250, 0.786}, {300, 0.924}, {500, 1.061}, {800, 0.767}, {1000, 0.608}},
	ninja = {{60, 0.45}, {100, 0.639}, {300, 0.648}, {500, 0.698}, {800, 0.661}, {1000, 0.638}},
	-- the duelist off-tank: a burst class now (damage between the Juggernaut's and the Ninja's on one target)
	samurai = {{60, 0.3}, {100, 0.87}, {250, 0.79}, {300, 0.969}, {500, 0.995}, {800, 0.84}, {1000, 0.744}},
	-- the Necromancer and the Bone Lord at level 300: 1.0 / 0.75 until 2026-10-12; a build that takes the path to Covenant
	-- of the Grave (physical nodes the C4 build skipped) put both level with or ahead of the Deadeye (README "Line keystones,
	-- masteries and weapons measured in game"); 0.93 / 0.63 until the identity pass (the Bone Lord's boss damage came down:
	-- 0.88-0.91 of the Deadeye's, a pure area class now)
	necromancer = {{60, 0.93}, {100, 0.763}, {250, 0.756}, {300, 0.721}, {500, 0.683}, {800, 0.678}, {1000, 0.704}},
	-- O982 (Necromancer line): the Lich x1.02 at 60 / 100 and x1.032 from 300 on (was 0.5 / 0.5 / 0.505 / 0.522 / 0.534 / 0.54), so its
	-- one target damage stays what it was from 300 to 1500 (the boss and rift derivations hold) and its 5 targets rise under 2%
	-- (class_dps_model.py; the rotation of five moved when Frost Wraith Bolt, Soul Tether and Withering Field joined the pool)
	lich = {{60, 0.51}, {100, 0.51}, {300, 0.5213}, {500, 0.5388}, {800, 0.5512}, {1000, 0.5574}},
	bonelord = {{60, 0.63}, {100, 0.63}, {250, 0.644}, {300, 0.556}, {500, 0.564}, {800, 0.532}, {1000, 0.51}},
	monk = {{60, 0.63}, {100, 0.63}, {250, 0.644}, {300, 0.618}, {500, 0.759}, {800, 0.832}, {1000, 0.877}},
	shadowfist = {{60, 0.49}, {100, 0.608}, {300, 0.608}, {500, 0.678}, {800, 0.698}, {1000, 0.704}},
	ironsage = {{60, 0.61}, {100, 0.769}, {300, 0.888}, {500, 1.233}, {800, 1.132}, {1000, 1.05}}, -- the second healer: damage below the Warrior's at 300, level with it at 1000
	-- O982 (Templar line): the line's new spells moved its level 1000 damage down 3-4% in class_dps_model.py (500 within 2%), so
	-- 1000 x 1.035 / 1.03 and 800 half that; the best-set gains of rotation_sim.py are left to the integration (lot 8).
	-- Was templar {800, 1.12} {1000, 0.998}, inquisitor {800, 0.856} {1000, 0.847}, sentinel {800, 2.197} {1000, 2.033}.
	templar = {{60, 0.78}, {100, 1.295}, {250, 1.34}, {300, 1.217}, {500, 1.318}, {800, 1.14}, {1000, 1.033}},
	inquisitor = {{60, 0.65}, {100, 1.235}, {300, 1.053}, {500, 0.869}, {800, 0.869}, {1000, 0.872}},
	sentinel = {{60, 0.73}, {100, 1.46}, {250, 1.745}, {300, 1.929}, {500, 2.512}, {800, 2.23}, {1000, 2.094}},
	-- the leaders keep a lead of 8-10% (the owner, 2026-10): the Berserker's area damage passed the Elementalist's at
	-- level 300 with tree builds (3441 against 3349), the Beastmaster's came within 4% at level 1000; the identity pass keeps
	-- the Elementalist 8% ahead in area damage (boss_model.py / pack_model.py --check)
	berserker = {{60, 0.78}, {100, 0.733}, {300, 0.624}, {500, 0.615}, {800, 0.571}, {1000, 0.532}},
	-- O306: the companion's own bites became a real share of the damage (tools/companion_model.py); the measured
	-- totals held the old bites (4-8%), so the factor took the gain back (and the pack cleave's high end went from 1 to 2,
	-- pace_config.lua). O332: the wolves became the main source of damage (Pack Howl and Rending Pounce took the place of two
	-- arrow spells, the wolf factor reaches every wolf hit): the factor applies to the rest of the damage (the bows, the
	-- spells and the auto attack; the bites are dealt without an event, so it never touched them) and puts the class
	-- back into its pack and boss bands (pack_model.py / boss_model.py --check call companion_model.apply).
	-- Was {{50, 0.90}, {100, 0.90}, {200, 0.92}, {300, 1.05}, {400, 0.99}, {550, 0.95}, {700, 0.91}, {800, 0.87}, {1000, 0.85}, {1200, 0.81}} until O332.
	-- O982 (Ranger line): level 100 x 0.922, the inverse of the best-set gain of the new spells there (rotation_sim.py); 500 and 1000
	-- stay (the spell factors of the new spells hold them within 3%); was {100, 0.854}
	beastmaster = {{50, 0.97}, {60, 0.97}, {100, 0.7874}, {200, 0.857}, {300, 0.821}, {400, 0.527}, {500, 0.459}, {550, 0.448}, {700, 0.417}, {800, 0.392}, {1000, 0.39}, {1200, 0.365}},
	-- O982 (Ranger line): level 100 x 0.895 for the new spells' gain there (rotation_sim.py; the class band of class_dps_model.py
	-- holds it from the full 0.857), 200 keeps its old value; was {100, 0.48}, no 200 point
	ranger = {{60, 1}, {100, 0.4296}, {200, 0.542}, {300, 0.604}, {500, 0.749}, {800, 0.673}, {1000, 0.627}},
	-- O982 (Ranger line): level 100 x 0.922 for the new spells' gain there (rotation_sim.py), 200 keeps its old value; was
	-- {100, 0.54}, no 200 point
	deadeye = {{60, 1}, {100, 0.4979}, {200, 0.5595}, {300, 0.579}, {500, 0.611}, {800, 0.697}, {1000, 0.76}},
}
function M.damageFactor(classKey, lineKey, level)
	local pts = (classKey and M.classDamage[classKey]) or (lineKey and M.classDamage[lineKey])
	if not pts then
		return 1
	end
	level = level or 0
	if level <= pts[1][1] then
		return pts[1][2]
	end
	for i = 2, #pts do
		local a, b = pts[i - 1], pts[i]
		if level <= b[1] then
			return a[2] + (b[2] - a[2]) * (level - a[1]) / (b[1] - a[1])
		end
	end
	return pts[#pts][2]
end

-- ------------------------------------------------------------------------------------------------ classes and nodes
-- a node `node` of the data ({n, s, v, c}) may be held by class `classKey` (ChaosClasses.classKey)
function M.allowed(node, classKey)
	if not node then
		return false
	end
	if not node.c then
		return true
	end
	return classKey ~= nil and node.c[classKey] == true
end

-- Keep only the nodes of `ids` this class may hold and that still connect to the root through each other.
-- Returns kept (list, in the order of ids), removed (list of {id, why = "unknown" | "class" | "disconnected"}).
function M.sanitize(tree, ids, classKey)
	local removed, set, order = {}, {}, {}
	for _, raw in ipairs(ids or {}) do
		local id = tonumber(raw)
		local node = id and tree.nodes[id]
		if id and id ~= tree.root and not set[id] then
			if not node then
				removed[#removed + 1] = {id = id, why = "unknown"}
			elseif not M.allowed(node, classKey) then
				removed[#removed + 1] = {id = id, why = "class"}
			else
				set[id] = true
				order[#order + 1] = id
			end
		end
	end
	local reached, queue, head = {[tree.root] = true}, {tree.root}, 1
	while head <= #queue do
		local current = queue[head]
		head = head + 1
		for _, neighbour in ipairs(tree.nodes[current].n or {}) do
			if set[neighbour] and not reached[neighbour] then
				reached[neighbour] = true
				queue[#queue + 1] = neighbour
			end
		end
	end
	local kept = {}
	for _, id in ipairs(order) do
		if reached[id] then
			kept[#kept + 1] = id
		else
			removed[#removed + 1] = {id = id, why = "disconnected"}
		end
	end
	return kept, removed
end

-- ------------------------------------------------------------------------------------------------ the flags
local function hasBit(value, b)
	return math.floor(value / 2 ^ b) % 2 == 1
end

-- the storage value for a bonus table (summed node stats): one bit per flag key present
function M.mask(bonuses)
	local v = 0
	for key, b in pairs(M.bit) do
		if bonuses and (bonuses[key] or 0) > 0 then
			v = v + 2 ^ b
		end
	end
	return math.floor(v)
end

function M.maskHas(mask, key)
	local b = M.bit[key]
	return b ~= nil and (mask or 0) > 0 and hasBit(mask, b)
end

function M.write(player, bonuses)
	local v = M.mask(bonuses)
	if player:getStorageValue(M.storage) ~= v then
		player:setStorageValue(M.storage, v)
	end
	return v
end

-- the player holds the node with this flag
function M.has(player, key)
	if not player or not player.getStorageValue then
		return false
	end
	return M.maskHas(player:getStorageValue(M.storage), key)
end

-- the number `field` of the flag `key` when the player holds it, else `default` (0 when not given; an explicit nil
-- stays nil)
function M.value(player, key, field, ...)
	if M.has(player, key) then
		return M.fx[key][field]
	end
	if select("#", ...) > 0 then
		return (...)
	end
	return 0
end

return M
