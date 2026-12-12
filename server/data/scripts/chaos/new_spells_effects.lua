-- new_spells_effects.lua: the engine side of the auras and debuffs of the new spells of every class (O982, docs/NOVAS_MAGIAS.md 5,
-- lot 0). Rules: class_auras_core.lua. The spells run in the spells Lua state; they say what they did with a condition of sub id
-- ChaosNewSpells.SUB_BASE + spell id (CONDITION_ATTRIBUTES, CONDITIONID_COMBAT, no attribute: a timer), the state both see:
--   aura   the caster holds the timer while the aura is up; the think below finds it every second and covers the party
--   debuff the monster holds the timer; the first hit of a player on it after the cast reads the spec (axis, value, durationMs) and
--          enters it in the cap (ChaosClassAuras.addDebuff)
-- The damage hook (one CreatureEvent on every player, and on a monster a player attacks) applies: the damageTaken aura (merged with
-- the Templar's: the larger counts), the damageDealt aura on the hits the player deals, the monster's damageDealt debuff on the hits
-- it deals, its resistance debuff on the hits it takes. With no new spell registered (lot 0) the think and the hook do nothing.

dofile('data/scripts/chaos/new_spells_config.lua')
dofile('data/scripts/chaos/class_auras_core.lua')
ChaosNewSpells.load()

local N = ChaosNewSpells
local X = ChaosClassAuras
local EVENT = "ChaosNewSpellsHealth"

local function now()
	return (os.mtime and os.mtime()) or os.time() * 1000
end

local function hasTimer(creature, spellId)
	return creature:getCondition(CONDITION_ATTRIBUTES, CONDITIONID_COMBAT, N.subOf(spellId)) ~= nil
end

local function specs(slot)
	return N.ofKind(slot)
end

-- -------------------------------------------------------------------------------------------- the aura think
-- every second: each online player who holds a new aura's timer is a source; the members of its party round it are covered
local function sourcesNow(players)
	local auras = specs("aura")
	local out = {}
	if #auras == 0 then
		return out
	end
	for _, pl in ipairs(players) do
		for _, spec in ipairs(auras) do
			if hasTimer(pl, spec.id) then
				local party = pl:getParty()
				out[#out + 1] = {id = pl:getId(), pos = pl:getPosition(), party = party and party:getLeader():getId() or nil,
					radius = spec.radius, kind = X.auraKey(spec), value = spec.value, spellId = spec.id}
			end
		end
	end
	return out
end
X.sourcesNow = sourcesNow

function X.think()
	X.pruneDebuffs(now())
	local online = Game.getPlayers()
	local sources = sourcesNow(online)
	if #sources == 0 and next(X.state) == nil then
		return true
	end
	local players = {}
	for _, pl in ipairs(online) do
		local party = pl:getParty()
		players[#players + 1] = {id = pl:getId(), pos = pl:getPosition(), party = party and party:getLeader():getId() or nil,
			dead = pl:getHealth() <= 0}
	end
	local t = now()
	X.apply(X.collect(sources, players, t), t)
	return true
end

local think = GlobalEvent("ChaosNewSpellsAuras")
function think.onThink(interval)
	local ok, err = pcall(X.think)
	if not ok then
		print("[ChaosNewSpells] " .. tostring(err))
	end
	return true
end
think:interval(X.THINK_MS)
think:register()

-- -------------------------------------------------------------------------------------------- debuffs read on the hit
-- a monster under a new debuff's timer: enter each debuff it holds and has not entered yet (or that was cast again)
function X.readDebuffs(monster, t)
	local list = specs("debuff")
	for _, spec in ipairs(list) do
		local cond = monster:getCondition(CONDITION_ATTRIBUTES, CONDITIONID_COMBAT, N.subOf(spec.id))
		if cond then
			local left = cond:getTicks()
			local untilMs = t + math.max(0, left or spec.durationMs)
			local row = X.debuffs[monster:getId()]
			local have = row and row[spec.id]
			if not have or have.untilMs < untilMs - 200 then
				X.addDebuff(monster:getId(), spec.id, spec.axis, spec.value, untilMs, 0)
			end
		end
	end
end

-- -------------------------------------------------------------------------------------------- the damage hook
-- the element name of a combat type, for the narrowed aura keys (X.auraKey)
local function elementOf(ptype)
	local names = {
		[COMBAT_PHYSICALDAMAGE or -1] = "physical", [COMBAT_FIREDAMAGE or -2] = "fire", [COMBAT_ICEDAMAGE or -3] = "ice",
		[COMBAT_ENERGYDAMAGE or -4] = "energy", [COMBAT_EARTHDAMAGE or -5] = "earth", [COMBAT_DEATHDAMAGE or -6] = "death",
		[COMBAT_HOLYDAMAGE or -7] = "holy",
	}
	return ptype and names[ptype]
end
X.elementOf = elementOf

-- the value of an aura kind and its narrowed keys that fit this hit (an element aura, a damage over time aura)
local function auraFor(id, kind, el, dot, t)
	local v = X.value(id, kind, t)
	local f = 1 + v
	if el then
		f = f * (1 + X.value(id, kind .. ":" .. el, t))
	end
	if dot then
		f = f * (1 + X.value(id, kind .. ":dot", t))
	end
	return f - 1
end

function X.onHealth(creature, attacker, p, s, origin, t, ptype)
	t = t or now()
	local el = elementOf(ptype)
	local dot = ORIGIN_CONDITION ~= nil and origin == ORIGIN_CONDITION
	local victimPlayer = creature:isPlayer()
	local attackerPlayer = attacker and attacker.isPlayer and attacker:isPlayer()
	local f = 1
	if victimPlayer then
		local aura = auraFor(creature:getId(), "damageTaken", el, dot, t)
		if aura > 0 then
			local templar = 0
			if ChaosTemplar and ChaosTemplar.activeAura then
				local ta = ChaosTemplar.activeAura(creature:getId(), ChaosTemplar.now())
				templar = ta and ta.reduction or 0
			end
			f = f * X.mergeTemplar(templar, X.pvp(aura, attackerPlayer))
		end
	end
	if attacker and attacker ~= creature then
		if attackerPlayer then
			local dealt = auraFor(attacker:getId(), "damageDealt", el, dot, t)
			if el then
				dealt = (1 + dealt) * (1 + X.value(attacker:getId(), "elemental:" .. el, t)) - 1
			end
			if dealt > 0 then
				f = f * (1 + X.pvp(dealt, victimPlayer))
			end
			if not victimPlayer then
				X.readDebuffs(creature, t)
				f = f * X.takenFactor(creature:getId(), t, false)
			end
		elseif victimPlayer and attacker.isMonster and attacker:isMonster() then
			X.readDebuffs(attacker, t)
			f = f * X.dealtFactor(attacker:getId(), t, false)
		end
	end
	if f == 1 then
		return p, s
	end
	return X.scale(p, f), X.scale(s, f)
end

local event = CreatureEvent(EVENT)
function event.onHealthChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	if primaryType == COMBAT_HEALING or (#specs("aura") == 0 and #specs("debuff") == 0) then
		return primaryDamage, primaryType, secondaryDamage, secondaryType
	end
	local ok, a, b = pcall(X.onHealth, creature, attacker, primaryDamage, secondaryDamage, origin, nil, primaryType)
	if not ok then
		print("[ChaosNewSpells] " .. tostring(a))
		return primaryDamage, primaryType, secondaryDamage, secondaryType
	end
	return a, primaryType, b, secondaryType
end
event:type("healthchange")
event:register()

-- a monster a player attacks gets the hook once (Chaos.registerOnce), the debuff it holds is read on its hits
local targetCb = EventCallback
targetCb.onTargetCombat = function(creature, target)
	if creature and target and creature:isPlayer() and target:isMonster() and #specs("debuff") > 0 then
		for _, name in ipairs({EVENT, "ChaosNewSpellsDeath"}) do
			if Chaos and Chaos.registerOnce then
				Chaos.registerOnce(target, name)
			else
				target:registerEvent(name)
			end
		end
	end
	return RETURNVALUE_NOERROR
end
targetCb:register(6)

local login = CreatureEvent("ChaosNewSpellsLogin")
function login.onLogin(player)
	player:registerEvent(EVENT)
	player:registerEvent("ChaosNewSpellsLogout")
	return true
end
login:type("login")
login:register()

local logout = CreatureEvent("ChaosNewSpellsLogout")
function logout.onLogout(player)
	X.clear(player:getId())
	return true
end
logout:type("logout")
logout:register()

local death = CreatureEvent("ChaosNewSpellsDeath")
function death.onDeath(creature)
	X.forgetDebuffs(creature:getId())
	return true
end
death:type("death")
death:register()

-- the one-byte fallbacks of the new missiles (data/lib/chaos_new_spell_fx.lua) to ChaosWideMissiles and the engine, once
local startup = GlobalEvent("ChaosNewSpellFxStartup")
function startup.onStartup()
	if not ChaosNewSpellFx then
		pcall(dofile, "data/lib/chaos_new_spell_fx.lua")
	end
	if ChaosNewSpellFx then
		local ok, n = pcall(ChaosNewSpellFx.register)
		if not ok then
			print("[ChaosNewSpellFx] " .. tostring(n))
		end
	end
	return true
end
startup:register()
