-- Hunt hit cap (O831): one hit of a common hunt monster on a player takes at most hunt_hitcap_config.lua `share` x the
-- player's pool. server/README.md "One hit of a hunt monster (O831)". Pure rule: hunt_hitcap_core.lua (who is capped);
-- the cut, the pool and the events are the rift guardian's (hitcap_core.lua, rift.lua ChaosRiftHitCapHealth / Mana and
-- RF.capLast, O478): this file is a source of ChaosHitCap, "who is capped and with which share", like nemesis.lua and
-- pinnacle.lua. Tester round 3: a level 248 character with 1,407 health died to one Frost Larva hit of 1,509.
--
-- The cap events are the LAST health and mana events of a player (RF.capLast). The rift, the Nemesis and the pinnacle
-- fights call it when a character enters them; the hunt cap needs it on every character, so the login calls it, and once
-- more `relogMs` later, after every login event that registers a health event of its own (RF.capLast is idempotent: it
-- moves the cap behind the late registrars and Last Breath behind the cap).
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.

if not ChaosHitCap then
	dofile("data/scripts/chaos/hitcap_core.lua")
end
if not ChaosHuntHitCap or not ChaosHuntHitCap.share then
	dofile("data/scripts/chaos/hunt_hitcap_core.lua")
end
ChaosHuntHitCapConfig = dofile("data/scripts/chaos/hunt_hitcap_config.lua")

local K = ChaosHuntHitCap

local function cfg()
	return ChaosHuntHitCapConfig
end

local function try(fn)
	local ok, v = pcall(fn)
	if ok then
		return v
	end
	return nil
end

local function isBoss(m)
	if ChaosTierOf and try(function() return ChaosTierOf(m) end) == "boss" then
		return true
	end
	local mt = try(function() return m:getType() end)
	if mt and (try(function() return mt:isBoss() end) or try(function() return mt.isRewardBoss and mt:isRewardBoss() end)) then
		return true
	end
	return false
end

-- the facts of hunt_hitcap_core.lua K.share for one hit of `attacker` on `victim`
function K.facts(attacker, victim)
	local f = {
		victimPlayer = victim ~= nil and victim.isPlayer ~= nil and victim:isPlayer() == true,
		attackerMonster = attacker ~= nil and attacker.isMonster ~= nil and attacker:isMonster() == true
	}
	if not f.victimPlayer or not f.attackerMonster then
		return f
	end
	local judge = attacker
	local master = attacker.getMaster and attacker:getMaster()
	if master then
		if master.isPlayer and master:isPlayer() then
			f.masterPlayer = true
			return f
		end
		judge = master -- a monster's summon is judged by the monster that called it (pace.lua damageMultOf does the same)
	end
	f.paced = ChaosPace ~= nil and ChaosPace.isPaced ~= nil and ChaosPace.isPaced(judge) == true
	f.boss = isBoss(judge)
	f.tier = ChaosTierOf and try(function() return ChaosTierOf(judge) end) or "normal"
	return f
end

function K.capShare(attacker, victim)
	return K.share(cfg(), K.facts(attacker, victim))
end

ChaosHitCap.setSource("hunt", K.capShare)

local function capLast(cid)
	local player = Player(cid)
	if player and ChaosRift and ChaosRift.capLast then
		pcall(ChaosRift.capLast, player)
	end
end
K._capLast = capLast

local login = CreatureEvent("ChaosHuntHitCapLogin")
function login.onLogin(player)
	if cfg().enabled then
		local cid = player:getId()
		capLast(cid)
		addEvent(capLast, math.max(1, tonumber(cfg().relogMs) or 1000), cid)
	end
	return true
end
login:register()
