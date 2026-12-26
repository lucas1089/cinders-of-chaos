-- area_hooks.lua: a monster hit by a scripted area spell gets the bonuses of the one the player aims at (O1171)
--
-- The runes, Forms, cards, gems, item modifiers, sets, charms, class passives and the rest put their onHealthChange event on a
-- monster from an onTargetCombat callback. The engine asks those callbacks for the creature a player attacks and for every creature a
-- Combat:execute area reaches, but not for a hit dealt by doTargetCombat: a spell that walks over its area and hits each monster
-- itself (most of ours) reached the others without any of those events, until the player aimed at them once.
-- This file asks the callbacks before such a hit, as the engine does for its own area hits.
--
-- The same attacker and monster are asked again only after AH.againMs: the events stay on the monster, and a new piece of gear is
-- seen a moment later. What the callbacks answer is not used: these hits were never refused by them. The bot review skips these calls
-- (AH.asking), or the second monster of an area would read as a quick new target.
-- Loaded before or after combatlog.lua, which wraps the same function for its labels: the wrapper is put on once per server start and
-- calls AH.before, so a /reload scripts changes the rule and never stacks a second wrapper.
-- Assumed engine API (TFS 1.4.2): doTargetCombat, EventCallback, EVENT_CALLBACK_ONTARGETCOMBAT, Creature:getMaster. Lua 5.1 / 5.3.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua") -- its guard of the protection zones wraps the engine's function first
end

ChaosAreaHooks = ChaosAreaHooks or {}
local AH = ChaosAreaHooks
AH.enabled = true
AH.againMs = 3000
AH.memoMax = 20000
AH.memo, AH.memoSize = {}, 0

local function nowMs()
	return os.mtime and os.mtime() or os.time() * 1000
end

local function creatureOf(v)
	return type(v) == "number" and (v ~= 0 and Creature(v) or nil) or type(v) ~= "number" and v or nil
end

-- a player, or a creature a player leads: its hits carry the player's bonuses
local function ofPlayer(c)
	if c:isPlayer() then
		return true
	end
	local m = c.getMaster and c:getMaster()
	return m ~= nil and m:isPlayer()
end

-- before a hit of doTargetCombat. origin nil is a spell; ORIGIN_NONE runs no health events, so there is nothing to put on
function AH.before(cid, target, ctype, mn, mx, origin)
	if not AH.enabled or AH.asking or ctype == COMBAT_HEALING or origin == ORIGIN_NONE or math.min(tonumber(mn) or 0, tonumber(mx) or 0) >= 0 then
		return
	end
	local attacker, victim = creatureOf(cid), creatureOf(target)
	if not attacker or not victim or not victim:isMonster() or not ofPlayer(attacker) then
		return
	end
	local key, now = attacker:getId() .. ":" .. victim:getId(), nowMs()
	local last = AH.memo[key]
	if last and now - last < AH.againMs then
		return
	end
	if not last then
		if AH.memoSize >= AH.memoMax then
			AH.memo, AH.memoSize = {}, 0
		end
		AH.memoSize = AH.memoSize + 1
	end
	AH.memo[key] = now
	AH.asking = true
	local ok, err = pcall(EventCallback, EVENT_CALLBACK_ONTARGETCOMBAT, attacker, victim)
	AH.asking = nil
	if not ok then
		print("[ChaosAreaHooks] " .. tostring(err))
	end
end

if doTargetCombat and EventCallback and EVENT_CALLBACK_ONTARGETCOMBAT and not AH.raw then
	AH.raw = doTargetCombat
	-- the optional arguments go on exactly as given: the engine reads an explicit nil origin as 0 (combatlog.lua)
	doTargetCombat = function(cid, target, ctype, mn, mx, effect, ...)
		AH.before(cid, target, ctype, mn, mx, (...))
		return AH.raw(cid, target, ctype, mn, mx, effect, ...)
	end
end
