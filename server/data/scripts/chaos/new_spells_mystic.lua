-- new_spells_mystic.lua: the engine side of the Mystic line's new spells (O982 lot 3, docs/NOVAS_MAGIAS.md 8) that lot 0's
-- new_spells_effects.lua leaves to the line. Numbers: new_spells_mystic_config.lua; the casts: data/spells/chaos/_mysticline.lua.
--   Arcane Resonance (aura mana)       every everyMs the covered party members regain `value` of their maximum mana
--   Lucid Haven (aura healingTaken)    a heal a covered player receives is `value` larger
--   Elemental Attunement (elemental)   a covered player's fire, ice, energy and earth hits are `value` larger
--   Arcane Surge (buff)                the caster's spells cost manaCut less and its hits are `damage` larger
--   Overflow (buff)                    every target after the first a cast hits takes beyondFirst more (one cast = one context serial)
--   Muse's Grace (buff)                the hits of a covered player are `damage` larger; Inspiring Illusion's +8% of a party member
--                                      is the same kind of bonus, so the larger counts (no stack)
--   Cinder Cocoon (heal)               the shield takes damage until it is spent or its time ends
-- Against a player every bonus counts half (ChaosClassAuras.pvp).

dofile('data/scripts/chaos/new_spells_config.lua')
dofile('data/scripts/chaos/class_auras_core.lua')
ChaosNewSpells.load()

local N = ChaosNewSpells
local X = ChaosClassAuras
local EVENT = "ChaosMysticLineHealth"

ChaosMysticState = ChaosMysticState or {last = {}, shield = {}}
local STATE = ChaosMysticState
STATE.overflow = STATE.overflow or {}

local function now()
	return (os.mtime and os.mtime()) or os.time() * 1000
end

local function spec(key)
	return N.spells[key]
end

local function hasTimer(creature, key)
	local s = spec(key)
	return s ~= nil and creature:getCondition(CONDITION_ATTRIBUTES, CONDITIONID_COMBAT, N.subOf(s.id)) ~= nil
end

local ELEMENTAL = {}
local function elementalTypes()
	if next(ELEMENTAL) == nil then
		local map = {fire = COMBAT_FIREDAMAGE, ice = COMBAT_ICEDAMAGE, energy = COMBAT_ENERGYDAMAGE, earth = COMBAT_EARTHDAMAGE}
		local s = spec("elemental_attunement")
		for _, e in ipairs((s and s.elements) or {}) do
			if map[e] then
				ELEMENTAL[map[e]] = true
			end
		end
	end
	return ELEMENTAL
end

-- Inspiring Illusion of another party member within 8 sqm (passivetree_keystones.lua gives the hit +8% then)
local function inspired(player)
	local party = player:getParty()
	if not party or not ChaosPassiveCache then
		return false
	end
	local members = party:getMembers() or {}
	members[#members + 1] = party:getLeader()
	local pos = player:getPosition()
	for _, m in ipairs(members) do
		if m and m:getId() ~= player:getId() then
			local b = ChaosPassiveCache[m:getId()]
			local mp = m:getPosition()
			if b and b.ksInspiringIllusion and mp.z == pos.z and math.max(math.abs(mp.x - pos.x), math.abs(mp.y - pos.y)) <= 8 then
				return true
			end
		end
	end
	return false
end

-- the cast context of a hit (ChaosSupports): serial or nil
local function serialOf(attacker)
	if not (ChaosSupports and ChaosSupports.ctxDecode and ChaosSupports.config) then
		return nil
	end
	local ok, serial = pcall(ChaosSupports.ctxDecode, attacker:getStorageValue(ChaosSupports.config.storageContext))
	if ok and serial and serial > 0 then
		return serial
	end
	return nil
end

-- Overflow: true when this hit is not the cast's first target
local function beyondFirst(attacker, victimId, t)
	local serial = serialOf(attacker)
	if not serial then
		return false
	end
	local aid = attacker:getId()
	local row = STATE.overflow[aid]
	if not row or row.serial ~= serial then
		row = {serial = serial, first = victimId, at = t}
		STATE.overflow[aid] = row
		return false
	end
	return row.first ~= victimId
end

-- the factor of a hit a player deals (1 when none applies)
local function dealtFactor(attacker, victim, ptype, t)
	local f = 1
	local vsPlayer = victim:isPlayer()
	local s = spec("arcane_surge")
	if s and hasTimer(attacker, "arcane_surge") then
		f = f * (1 + X.pvp(s.damage, vsPlayer))
	end
	s = spec("muses_grace")
	if s and hasTimer(attacker, "muses_grace") and not inspired(attacker) then
		f = f * (1 + X.pvp(s.damage, vsPlayer))
	end
	local el = X.value(attacker:getId(), "elemental", t)
	if el > 0 and elementalTypes()[ptype] then
		f = f * (1 + X.pvp(el, vsPlayer))
	end
	s = spec("overflow")
	if s and hasTimer(attacker, "overflow") and beyondFirst(attacker, victim:getId(), t) then
		f = f * (1 + X.pvp(s.beyondFirst, vsPlayer))
	end
	return f
end

-- Cinder Cocoon: the shield takes what it can of a hit (p and s are negative damage); returns the rest
local function shieldTake(player, p, s, t)
	local sh = STATE.shield[player:getId()]
	if not sh then
		return p, s
	end
	if t >= sh.untilMs or sh.left <= 0 then
		STATE.shield[player:getId()] = nil
		return p, s
	end
	local function take(v)
		if v >= 0 or sh.left <= 0 then
			return v
		end
		local a = math.min(sh.left, -v)
		sh.left = sh.left - a
		return v + a
	end
	p, s = take(p), take(s)
	if sh.left <= 0 then
		STATE.shield[player:getId()] = nil
	end
	return p, s
end

local M = {}
ChaosMysticLineEffects = M
M.dealtFactor = dealtFactor
M.shieldTake = shieldTake

function M.onHealth(creature, attacker, p, ptype, s, stype, t)
	t = t or now()
	if ptype == COMBAT_HEALING then
		if creature:isPlayer() then
			local v = X.value(creature:getId(), "healingTaken", t)
			if v > 0 then
				return X.scale(p, 1 + v), X.scale(s, 1 + v)
			end
		end
		return p, s
	end
	if attacker and attacker ~= creature and attacker.isPlayer and attacker:isPlayer() then
		local f = dealtFactor(attacker, creature, ptype, t)
		if f ~= 1 then
			p, s = X.scale(p, f), X.scale(s, f)
		end
	end
	if creature:isPlayer() then
		p, s = shieldTake(creature, p, s, t)
	end
	return p, s
end

local event = CreatureEvent(EVENT)
function event.onHealthChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	local ok, a, b = pcall(M.onHealth, creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType)
	if not ok then
		print("[ChaosMysticLine] " .. tostring(a))
		return primaryDamage, primaryType, secondaryDamage, secondaryType
	end
	return a, primaryType, b, secondaryType
end
event:type("healthchange")
event:register()

-- a monster a player attacks gets the hook once, so the player's hits on it are read
local targetCb = EventCallback
targetCb.onTargetCombat = function(creature, target)
	if creature and target and creature:isPlayer() and target:isMonster() then
		if Chaos and Chaos.registerOnce then
			Chaos.registerOnce(target, EVENT)
		else
			target:registerEvent(EVENT)
		end
	end
	return RETURNVALUE_NOERROR
end
targetCb:register(6)

-- Arcane Resonance: mana every everyMs to the players the aura covers
local manaThink = GlobalEvent("ChaosMysticLineMana")
function manaThink.onThink(interval)
	local ok, err = pcall(function()
		local t = now()
		for _, pl in ipairs(Game.getPlayers()) do
			local v = X.value(pl:getId(), "mana", t)
			if v > 0 and pl:getHealth() > 0 then
				pl:addMana(math.max(1, math.floor(pl:getMaxMana() * v)))
			end
		end
	end)
	if not ok then
		print("[ChaosMysticLine] " .. tostring(err))
	end
	return true
end
manaThink:interval((spec("arcane_resonance") and spec("arcane_resonance").everyMs) or 2000)
manaThink:register()

-- Arcane Surge: spells cost manaCut less while it holds
if ChaosSpellEvents and ChaosSpellEvents.set then
	ChaosSpellEvents.set("cost", "mysticline", function(player, name, id, group, aggressive, mana, health)
		local s = spec("arcane_surge")
		if s and mana and mana > 0 and hasTimer(player, "arcane_surge") then
			mana = math.floor(mana * (1 - s.manaCut) + 0.5)
		end
		return mana, health
	end)
end

local login = CreatureEvent("ChaosMysticLineLogin")
function login.onLogin(player)
	player:registerEvent(EVENT)
	player:registerEvent("ChaosMysticLineLogout")
	return true
end
login:type("login")
login:register()

local logout = CreatureEvent("ChaosMysticLineLogout")
function logout.onLogout(player)
	local id = player:getId()
	STATE.shield[id] = nil
	STATE.overflow[id] = nil
	STATE.last[id] = nil
	return true
end
logout:type("logout")
logout:register()
