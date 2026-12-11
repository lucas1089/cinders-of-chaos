-- Run from the server/ folder: luajit tests/hunt_hitcap_elite_test.lua (CI runs it with LuaJIT and Lua 5.3)
-- O970: the Slagborer Queen hits of the live tester run of 2026-12-11, made again from the real files. A level 994 Mystic with
-- 4,710 health in the Sablemourn Ossuary ("Mange Hound, Slagborer", hunt level 530-645) logged single queen hits of 74-86%
-- of its health; the O831 hunt cap holds a hit to 60%. The queen's biggest roll as it reaches the player comes from the real
-- monster file (slagborer_queen.xml), the engine bonus (survival_balance_config.lua), the pace damage (pace_config.lua through
-- pace_core.lua), the late physical boost (monster_damage_config.lua through monster_damage_core.lua), the rank and the
-- modifiers (monster_tiers.lua ChaosTiers / ChaosMods, monster_defence_config.lua crit). The cap is the real hunt rule
-- (hunt_hitcap_core.lua, hunt_hitcap_config.lua) and the real cut (hitcap_core.lua). The player's layers are left out: they
-- only make a hit smaller, so a hit over the line before them is the case to cut.
local checks, fails = 0, 0
local function ok(cond, what)
	checks = checks + 1
	if not cond then
		fails = fails + 1
		print("FAIL " .. tostring(what))
	end
end
local function eq(a, b, what)
	ok(a == b, tostring(what) .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end
local function read(path)
	local f = assert(io.open(path, "r"))
	local t = f:read("*a")
	f:close()
	return t
end

-- ------------------------------------------------------------------ the queen as the files make her
local xml = read("data/monster/monsters/chaos/pack30/slagborer_queen.xml")
local lmin, lmax = xml:match('<level min="(%d+)" max="(%d+)"/>')
local mlevel = math.floor((tonumber(lmin) + tonumber(lmax)) / 2) -- src-patch 0082: the middle of the range
eq(mlevel, 650, "the queen's level")
local meleeMax = -tonumber(xml:match('<attack name="melee"[^>]-max="(%-?%d+)"'))
local earthMax = -tonumber(xml:match('<attack name="earth"[^>]-max="(%-?%d+)"'))
eq(meleeMax, 980, "melee max of the file")
eq(earthMax, 940, "earth max of the file")

dofile("data/scripts/chaos/pace_core.lua")
dofile("data/scripts/chaos/monster_damage_core.lua")
local pace = dofile("data/scripts/chaos/pace_config.lua")
local boost = dofile("data/scripts/chaos/monster_damage_config.lua")
local survival = dofile("data/scripts/chaos/survival_balance_config.lua")
local defence = dofile("data/scripts/chaos/monster_defence_config.lua")
local P, MD = ChaosPaceCore, ChaosMonsterDamageCore

local tiersText = read("data/scripts/chaos/monster_tiers.lua")
local function rank(key)
	return tonumber(tiersText:match("\n\t" .. key .. ' = {label = "[A-Za-z]+", hp = [0-9.]+, speed = %d+, damage = ([0-9.]+)'))
end
local brutal = tonumber(tiersText:match('brutal = {name = "Brutal",[^}]-damage = ([0-9.]+)'))
local berserker = tonumber(tiersText:match("berserker = {.-0%.5 and ([0-9.]+) or 1%.0"))
eq(rank("magic"), 1.30, "magic rank")
eq(rank("rare"), 1.50, "rare rank")
eq(rank("legendary"), 1.70, "legendary rank")
eq(brutal, 1.4, "Brutal")
eq(berserker, 1.5, "Berserker below half health")
local crit = defence.mods.crit.mult
eq(crit, 1.5, "Ruthless critical hit")

-- the biggest melee roll as it reaches the player, before the rank (onehit_model.py at_player: the same order)
local base = meleeMax * (1 + survival.engineBonus * mlevel) * P.lin(pace.damage, mlevel) * MD.multiplierFor(boost, mlevel)
eq(math.floor(base + 0.5), 1321, "a normal queen's biggest melee roll at the player")
local earth = earthMax * (1 + survival.engineBonus * mlevel) * P.lin(pace.damage, mlevel) -- the boost is physical only
ok(earth < base, "her earth wave hits less than her melee")

-- ------------------------------------------------------------------ the live readings against the ranks
local POOL = 4710 -- the Mystic's maximum health at the 4,006 reading (86%); no mana shield: the pool is the health
local readings = {3245, 3255, 3409, 3565, 2701, 4006} -- the queen's biggest hit of each death of the run
local lo, hi = math.huge, 0
for _, r in ipairs(readings) do
	lo, hi = math.min(lo, r / base), math.max(hi, r / base)
end
ok(lo > 2.0 and hi < 3.1, string.format("the readings are %.2f to %.2f x a normal queen's biggest roll", lo, hi))
ok(base * rank("magic") < readings[5], "no plain magic queen reaches the smallest reading")
local magicMods = base * rank("magic") * brutal * berserker
local rareMods = base * rank("rare") * brutal * berserker
local legendMods = base * rank("legendary") * brutal * berserker
ok(magicMods / POOL > 0.70 and rareMods / POOL > 0.70, "a magic or a rare queen with Brutal and Berserker reaches the readings")
ok(legendMods * crit > POOL, "a legendary one with a Ruthless crit kills from full health")

-- ------------------------------------------------------------------ the hunt cap before and after O970
dofile("data/scripts/chaos/hitcap_core.lua")
dofile("data/scripts/chaos/hunt_hitcap_core.lua")
local H, K = ChaosHitCapCore, ChaosHuntHitCap
local cfg = dofile("data/scripts/chaos/hunt_hitcap_config.lua")
local before = {enabled = cfg.enabled, share = cfg.share, ranks = cfg.ranks, relogMs = cfg.relogMs} -- O831 as it was
local function landed(c, tier, hit)
	local share = K.share(c, {victimPlayer = true, attackerMonster = true, paced = true, boss = false, tier = tier})
	if not share then
		return math.floor(hit), nil
	end
	local p = H.cut(share, -math.floor(hit), 0, H.pool(POOL, 0, false), 0)
	return -p, share
end

-- a magic queen: capped at 0.60 before and after. Her 77% reading was the hit before the cap (the tester helper's health event
-- ran before the cap events, see tools/tester_helper_core.lua H.landed); it landed at 60%
local m, share = landed(before, "magic", magicMods)
eq(share, 0.60, "a magic queen: the common share")
eq(m, math.floor(0.60 * POOL), "a magic queen's hit lands at 60%")

-- a rare or a legendary queen: no cap before O970, the elite share after
local r0 = landed(before, "rare", rareMods)
ok(r0 / POOL > 0.85, string.format("before O970 a rare queen with Brutal and Berserker lands %.0f%% (uncapped)", 100 * r0 / POOL))
local l0 = landed(before, "legendary", legendMods * crit)
ok(l0 > POOL, "before O970 a legendary Ruthless crit kills from full health")
local r1, s1 = landed(cfg, "rare", rareMods)
local l1, s2 = landed(cfg, "legendary", legendMods * crit)
eq(s1, cfg.eliteShare, "a rare queen: the elite share")
eq(s2, cfg.eliteShare, "a legendary queen: the elite share")
eq(r1, math.floor(cfg.eliteShare * POOL), "a rare queen's hit lands at 70%")
eq(l1, math.floor(cfg.eliteShare * POOL), "a legendary Ruthless crit lands at 70%")
ok(POOL - l1 > 0, "the Mystic lives the hit")
ok(r1 > m, "the elite hit stays bigger than the magic one")
-- a hit under the share is never touched
eq(landed(cfg, "rare", base * rank("rare")), math.floor(base * rank("rare")), "a plain rare roll (42%) is untouched")

print(string.format("hunt_hitcap_elite_test: %d checks, %s", checks, fails == 0 and "OK" or (fails .. " failure(s)")))
os.exit(fails == 0 and 0 or 1)
