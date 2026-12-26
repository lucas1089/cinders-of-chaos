-- rotation_rites.lua: the engine glue of the rotation keystones (O873 item 6). Rules in rotation_rites_core.lua, numbers
-- in rotation_rites_config.lua. Off while the config says enabled = false: then no handler changes anything (on since 2026-12-09).
--   * the tree listener keeps the rites each player holds (the flags rtNarrowRite / rtEchoRite of the tree bonuses);
--   * the spell cooldown event (ChaosSpellEvents "cooldown") shortens the Narrow triad and lengthens the echo spell;
--   * ChaosPassiveDealt (passivetree_effects.lua) asks hitFactor for the Narrow price and onHit for the echo, with the
--     spell of the cast context (ChaosSpellRanks.castSpell).
-- The echo is a share of the hit dealt with ChaosKeystones.depth up, like the keystone procs: no passive bonus a second
-- time, no keystone and no rite react to it.
-- Combat log (keystone_labels_config.lua): the Narrow price is a note row "Keystone: Narrow Rite" (kind k, how much the
-- factor took off the hit), the echo its own row "Keystone: Echoing Rite" (kind p, ChaosKeystoneLabels.run), so the
-- tester bots see both work (server/tools/tester_keytree.py NEEDS).

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not ChaosRotationRitesCore then
	dofile("data/scripts/chaos/rotation_rites_core.lua")
end
ChaosKeystones = ChaosKeystones or {}
ChaosKeystones.depth = ChaosKeystones.depth or 0
ChaosPassiveTree = ChaosPassiveTree or {}
ChaosPassiveTree.listeners = ChaosPassiveTree.listeners or {}

ChaosRotationRites = ChaosRotationRites or {}
local M = ChaosRotationRites
local C = ChaosRotationRitesCore
M.flags = M.flags or {} -- player id -> {narrow, echo} (only players holding one)

local KEY_OF = {}
for key, id in pairs((Chaos.classes and Chaos.classes.ids) or {}) do
	KEY_OF[id] = key
end

local function classKey(player)
	local v = player.getVocation and player:getVocation()
	return v and KEY_OF[v:getId()] or nil
end

local function flagsOf(player)
	return player and player.getId and M.flags[player:getId()] or nil
end

local function onTree(player, bonuses)
	local f = C.flagsOf(bonuses)
	M.flags[player:getId()] = (f.narrow or f.echo) and f or nil
end
M.onTree = onTree
if not M.listening then -- one listener for good; it calls the code of the last load (O1168)
	M.listening = true
	ChaosPassiveTree.listeners[#ChaosPassiveTree.listeners + 1] = function(...)
		return M.onTree(...)
	end
end

local logout = CreatureEvent("ChaosRotationRitesLogout")
function logout.onLogout(player)
	M.flags[player:getId()] = nil
	return true
end
logout:register()

local function labels()
	return rawget(_G, "ChaosKeystoneLabels")
end

-- the Narrow price of one hit value (1 without a rite or off). With `value` (the hit before the factor) the price is
-- noted in the combat log, "Keystone: Narrow Rite": |value| x (1 - factor)
function M.hitFactor(attacker, spellId, ctype, value)
	if not C.enabled() or ctype == COMBAT_HEALING then
		return 1
	end
	local f = flagsOf(attacker)
	if not f then
		return 1
	end
	local factor = C.hitFactor(f, classKey(attacker), spellId, true)
	local v = math.abs(tonumber(value) or 0)
	local KL = labels()
	if factor ~= 1 and v > 0 and KL and KL.note then
		KL.note(attacker, "rtNarrowRite", math.floor(v * math.abs(1 - factor) + 0.5))
	end
	return factor
end

-- the echo of a hit of the echo spell: the same share of it again after echo.delayMs, if the target lives
function M.onHit(attacker, target, value, ctype, spellId)
	if not C.enabled() or ctype == COMBAT_HEALING or not target or (tonumber(value) or 0) >= 0 then
		return
	end
	local f = flagsOf(attacker)
	local share = f and C.echoShare(f, classKey(attacker), spellId, true, ChaosKeystones.depth)
	if not share then
		return
	end
	local amount = C.echoAmount(value, share)
	if amount >= 0 then
		return
	end
	local aid, tid = attacker:getId(), target:getId()
	addEvent(function()
		local a, t = Player(aid), Creature(tid)
		if not a or not t or t:getHealth() <= 0 then
			return
		end
		ChaosKeystones.depth = ChaosKeystones.depth + 1
		local KL = labels()
		local ok, err
		if KL and KL.run then
			ok, err = KL.run("rtEchoRite", pcall, doTargetCombat, a, t, ctype, amount, amount, CONST_ME_NONE, ORIGIN_SPELL)
		else
			ok, err = pcall(doTargetCombat, a, t, ctype, amount, amount, CONST_ME_NONE, ORIGIN_SPELL)
		end
		ChaosKeystones.depth = ChaosKeystones.depth - 1
		if not ok then
			print("[ChaosRotationRites] " .. tostring(err))
		end
	end, C.cfg.echo.delayMs)
end

if ChaosSpellEvents and ChaosSpellEvents.set then
	ChaosSpellEvents.set("cooldown", "rotationrites", function(player, name, id, group, aggressive, cooldownType, ms)
		if C.enabled() and cooldownType == "spell" then
			local f = flagsOf(player)
			if f then
				return C.cooldown(f, classKey(player), id, ms)
			end
		end
		return ms
	end)
end
