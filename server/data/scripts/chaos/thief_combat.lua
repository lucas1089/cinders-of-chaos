-- thief_combat.lua: the combat mechanics of the Thief line (Thief, Ninja, Samurai; docs/CLASSES.md).
-- Rules and numbers: classes.lua (ChaosClasses) and Chaos.classes in chaos_constants.lua.
--
--   * Evasion (all three): a chance to dodge melee and ranged hits (monster attacks and player weapons). A dodge
--     takes no damage and shows ChaosCombatFx.dodge.
--   * Shadow Veil (spell, thief/shadow_veil.lua): an invisibility condition (sub id Chaos.classes.subId.stealth).
--     While it lasts monsters drop the player as a target (the spell pulses that) and a monster that still targets it
--     cannot attack it (onTargetCombat below); a hit from anything else, or the player dealing damage, ends it. The
--     first weapon hit out of it is a critical hit (x ambushMultiplier).
--   * Poison Blades (spell): while the buff lasts, weapon hits poison the target (earth damage over a few seconds).
--   * Dual wield (Thief and Ninja): with a light blade (a one-handed sword) in each hand, every melee hit of the main hand is
--     followed by an off-hand strike for ~50% of it. Holding the second sword in the shield hand needs the engine
--     change server/src-patches/0002-dual-wield-and-vocation-attack-speed.patch, which reads the storage
--     classes.lua keeps at 1 for Thieves and Ninjas (Chaos.classes.storage.dualWield).
--   * Ninja guard (O367, Chaos.classes.guard): a monster's hit that lands on a Ninja is cut by a share that grows with the
--     level (the Ninja's tree lanes hold almost no vitality or physical absorb; tools/survival_model.py). O996: the
--     Ranger takes the same cut by its own points (no shield, no block, it died in the packs of its hunts).
--   * Samurai Counter Stance (spell): the next melee hit within 2 s is parried and answered.
--   * Samurai Bushido Focus (spell): crit chance stacks every second without taking damage.
--   * The class section of the passive tree (class_tree.lua): Twin Fangs (off-hand share), Fleet Shadow (evasion),
--     Living Shadow (Ninja keystone: a dodge or the first hit out of stealth opens a window of +25% weapon damage),
--     Iron Parry (Counter Stance answers +50%, the window in the spell), Way of the Blade (Samurai keystone: the stance
--     parries every melee hit while it lasts, a hit keeps half of the Bushido stacks).
--   * Samurai, the duelist off-tank: Counter Stance also takes the guard off every hit it does not parry and taunts.
--   * Blackblood Creed (the line's keystone in the main tree, node 383): EVERY attack poisons as Poison Blades does
--     (auto attacks and all attack spells, single target and area), with or without the buff, the poison +30%; evasion
--     halved. One poison per target per hit, from this same onHealthChange hook; the poison's own ticks never poison.
-- Scripted strikes (off-hand, counter) are dealt with origin ORIGIN_NONE inside a guard flag, so they never trigger
-- the weapon-hit rules again (no off-hand from an off-hand, no poison, no second ambush).

if not ChaosClasses then
	dofile("data/scripts/chaos/classes.lua")
end
-- ChaosSpell.canAttack (the PvP rules of the scripted strikes) lives with the spells; load it into this state too
if not ChaosSpell then
	pcall(dofile, "data/spells/scripts/chaos/_common.lua")
end
if not ChaosQuestBuffs then
	dofile("data/scripts/chaos/quest_buffs_core.lua")
end
local QB = ChaosQuestBuffs
local C = ChaosClasses
if not ChaosAttackRate then
	dofile("data/scripts/chaos/attack_rate_core.lua")
end
-- at most ChaosAttackRate limits[key] triggers per second per player (O426, the 3 attacks per second cap)
local function arGate(pid, key)
	return ChaosAttackRate.gate(pid, key)
end
local CT = ChaosClassTree -- the class nodes of the passive tree (classes.lua loads class_tree.lua)
local function cfg()
	return Chaos.classes
end

local scripted = false -- guard: true while this file deals its own strikes

-- O464: the evasion of the Thief line is one of the dodge sources of the player defence layer (player_defence.lua adds all the
-- sources up, rolls ONE dodge of the sum for attack hits and calls the hooks of the class when it dodged: Living Shadow opens)
ChaosPlayerDefenceSources = ChaosPlayerDefenceSources or {dodge = {}, onDodge = {}}
ChaosPlayerDefenceSources.dodge.thief = function(player)
	local voc = player:getVocation():getId()
	if not C.isThiefLine(voc) then
		return 0
	end
	return 100 * C.dodgeChance(voc, CT.value(player, "ctFleetShadow", "evasion") + QB.evadeBonus(player),
		CT.value(player, "ksBlackbloodCreed", "evasionScale", 1))
end
ChaosPlayerDefenceSources.onDodge.thief = function(player)
	if C.isThiefLine(player:getVocation():getId()) and CT.has(player, "ksLivingShadow") then
		C.livingOpen(player:getId(), C.now())
	end
end

-- ------------------------------------------------------------------------------------------------ new spells (O982 lot 4)
-- The Thief line's new spells (docs/NOVAS_MAGIAS.md 8, data/scripts/chaos/new_spells_thief_config.lua) say what they did with a
-- timer condition of sub id ChaosNewSpells.subOf(id); the hooks below read those timers:
--   Cloak of the Guild, Silent Step (auras)  dodge points for the party the aura covers (ChaosClassAuras state), Silent Step's speed
--   Quickhand (buff)          weapon hits x (1 + attackSpeed): the same damage a second as attacking that much faster
--   Killing Intent (buff)     the bonus of a critical hit x (1 + critDamage)
--   Unwavering Focus (buff)   a chance to parry a weapon hit
--   Falling Petal Counter     a hit in the guard marks ChaosNewSpells.STORAGE.base + 3; the spell's watch cuts back
if not ChaosNewSpells then
	pcall(dofile, "data/scripts/chaos/new_spells_config.lua")
end
local NS = ChaosNewSpells
if NS and not NS.spells.quickhand then
	pcall(NS.load)
end
local function nsSpec(key)
	return NS and NS.spells and NS.spells[key]
end
local function nsHas(creature, key)
	local spec = nsSpec(key)
	return spec ~= nil and creature:getCondition(CONDITION_ATTRIBUTES, CONDITIONID_COMBAT, NS.subOf(spec.id)) ~= nil
end
local function nsNow()
	return (os.mtime and os.mtime()) or os.time() * 1000
end
-- the dodge points an aura of the line gives a player now: the dodge kind, and Silent Step's own dodge with its speed
local function auraDodge(player)
	local X = rawget(_G, "ChaosClassAuras")
	if not X or not X.state then
		return 0
	end
	local row = X.state[player:getId()]
	if not row then
		return 0
	end
	local t, pts = nsNow(), 0
	local d = row.dodge
	if d and t < d.untilMs then
		pts = pts + 100 * (d.value or 0)
	end
	local s, step = row.speed, nsSpec("silentstep")
	if s and step and s.spellId == step.id and t < s.untilMs then
		pts = pts + 100 * (step.dodge or 0)
	end
	return pts
end
ChaosPlayerDefenceSources = ChaosPlayerDefenceSources or {dodge = {}, onDodge = {}}
ChaosPlayerDefenceSources.dodge.thiefAuras = function(player)
	return auraDodge(player)
end

local function hasCond(creature, ctype, subId)
	return creature:getCondition(ctype, CONDITIONID_COMBAT, subId) ~= nil
end

local function stealthed(creature)
	return creature:isPlayer() and hasCond(creature, CONDITION_INVISIBLE, cfg().subId.stealth)
end

local function endStealth(player)
	player:removeCondition(CONDITION_INVISIBLE, CONDITIONID_COMBAT, cfg().subId.stealth)
end

local function scale(value, factor)
	local v = math.floor(math.abs(value) * factor + 0.5)
	return value < 0 and -v or v
end

local function itemAttack(item)
	local a = item:getAttribute(ITEM_ATTRIBUTE_ATTACK)
	if not a or a == 0 then
		a = ItemType(item:getId()):getAttack()
	end
	return a or 0
end

local function lightBlade(item)
	if not item then
		return false
	end
	local it = ItemType(item:getId())
	return C.isLightBlade(it:getWeaponType(), it:getSlotPosition())
end

-- Bushido: the buff condition is the truth; the stacks are counted here (classes.lua)
local function bushidoSync(player, now)
	local cond = player:getCondition(CONDITION_ATTRIBUTES, CONDITIONID_COMBAT, cfg().subId.bushido)
	local id = player:getId()
	if not cond then
		C.bushidoState[id] = nil
		return false
	end
	local s = C.bushidoState[id]
	local left = cond:getTicks()
	-- unknown, or recast (more time left than this state expects): start / refresh
	if not s or left > (s.untilMs - now) + 500 then
		C.bushidoStart(id, now)
		C.bushidoState[id].untilMs = now + left
	end
	return true
end

-- ------------------------------------------------------------------------------------------------ offence
local function offhandStrike(attackerId, targetId, amount, ctype)
	local attacker, target = Player(attackerId), Creature(targetId)
	if not attacker or not target or target:getHealth() <= 0 then
		return
	end
	if target:isPlayer() and ChaosSpell and not ChaosSpell.canAttack(attacker, target) then
		return
	end
	scripted = true
	local ok, err = pcall(doTargetCombat, attacker, target, ctype or COMBAT_PHYSICALDAMAGE, -amount, -amount,
		CONST_ME_DRAWBLOOD, ORIGIN_NONE)
	scripted = false
	if not ok then
		print("[ChaosThief] " .. tostring(err))
	end
end

local function poison(attacker, target, hit, bonus)
	local p = cfg().poisonBlades
	local c = Condition(CONDITION_POISON)
	c:setParameter(CONDITION_PARAM_OWNER, attacker:getId())
	c:setParameter(CONDITION_PARAM_DELAYED, true)
	c:addDamage(p.ticks, p.tickMs, -C.poisonTick(hit, bonus, attacker:getVocation():getId()))
	target:addCondition(c)
end

-- origins that count as an attack for Blackblood Creed: weapon, spell, wand. Never ORIGIN_CONDITION (the poison's own
-- ticks and every other damage over time), ORIGIN_NONE (scripted strikes, reflected damage) or healing.
local ATTACK_ORIGIN = {[ORIGIN_MELEE] = true, [ORIGIN_RANGED] = true, [ORIGIN_SPELL] = true}
if ORIGIN_WAND then
	ATTACK_ORIGIN[ORIGIN_WAND] = true
end

local function onOffence(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	local player = attacker and attacker:getPlayer()
	if not player or scripted or primaryType == COMBAT_HEALING or creature == player then
		return primaryDamage, secondaryDamage
	end
	local voc = player:getVocation():getId()
	if not C.isThiefLine(voc) then
		-- Ranger guard (O996, Chaos.classes.guard byVocation): a monster's hit is cut as the Ninja's below; every other
		-- vocation off the Thief line has no reduction (guardFactor 1)
		local master = attacker:isMonster() and attacker:getMaster() or nil
		local guard = C.guardFactor(voc, player:getLevel(), attacker:isMonster() and not (master and master:isPlayer()))
		if guard ~= 1 then
			return scale(primaryDamage, guard), scale(secondaryDamage, guard)
		end
		return primaryDamage, secondaryDamage
	end
	local amount = math.abs(primaryDamage) + math.abs(secondaryDamage)
	if amount == 0 then
		return primaryDamage, secondaryDamage
	end
	local now = C.now()
	local isWeapon = origin == ORIGIN_MELEE or origin == ORIGIN_RANGED
	local mult, crit, critMult = 1, false, 1

	-- Shadow Veil: dealing damage ends it, the first weapon hit out of it crits
	local m, ends = C.stealthOnAttack(stealthed(player), isWeapon, amount)
	if ends then
		endStealth(player)
		-- Living Shadow (Ninja keystone): the first hit out of Shadow Veil opens the window
		if CT.has(player, "ksLivingShadow") then
			C.livingOpen(player:getId(), now)
		end
	end
	if m > 1 then
		mult, crit, critMult = mult * m, true, m
	end
	-- Quickhand: weapon hits as many more as the faster attacks would land
	if isWeapon and nsHas(player, "quickhand") then
		mult = mult * (1 + (nsSpec("quickhand").attackSpeed or 0))
	end
	-- Living Shadow: weapon hits and strikes in the window
	if isWeapon then
		mult = mult * C.livingFactor(player:getId(), now)
	end

	-- Bushido Focus: crit chance from the stacks (weapon hits; Iaijutsu rolls it itself)
	if isWeapon and C.isSamurai(voc) and bushidoSync(player, now) then
		local bm, bc = C.bushidoRoll(player:getId(), now, math.random())
		if bc and not crit then
			mult, crit, critMult = mult * bm, true, bm
		end
	end
	-- Killing Intent: the bonus part of a critical hit is larger
	if crit and nsHas(player, "killingintent") then
		mult = mult / critMult * (1 + (critMult - 1) * (1 + (nsSpec("killingintent").critDamage or 0)))
	end

	if mult ~= 1 then
		primaryDamage = scale(primaryDamage, mult)
		secondaryDamage = scale(secondaryDamage, mult)
		amount = math.abs(primaryDamage) + math.abs(secondaryDamage)
	end
	if crit and ChaosCombatFx then
		ChaosCombatFx.crit(creature:getPosition(), player:getId())
	end

	-- Poison Blades: weapon hits with the buff; Blackblood Creed (the line keystone): every attack, and a stronger poison
	local creed = CT.has(player, "ksBlackbloodCreed")
	if C.weaponPoisons(isWeapon, hasCond(player, CONDITION_ATTRIBUTES, cfg().subId.poisonBlades), creed)
			or C.creedPoisons(ATTACK_ORIGIN[origin] == true, creed) then
		poison(player, creature, amount, creed and CT.fx.ksBlackbloodCreed.poisonBonus or 0)
	end

	-- The weapon hits of a vocation with a shortened attack interval are cut by now / was (classes.lua speedComp), so
	-- the auto attack's damage per second stays where it was balanced; a Thief with a dagger in each hand also gives
	-- up the share the off-hand strike adds (dualNeutral). Poison above used the full hit on purpose.
	local main, off, comp, neutral
	if isWeapon then
		comp = C.speedComp(voc)
		if origin == ORIGIN_MELEE then
			main, off = player:getSlotItem(CONST_SLOT_LEFT), player:getSlotItem(CONST_SLOT_RIGHT)
		end
	end
	local dual = origin == ORIGIN_MELEE
		and C.dualWieldProc(voc, true, lightBlade(main), lightBlade(off), scripted, amount)
	if dual then
		neutral = C.dualNeutral(voc, itemAttack(main), itemAttack(off))
	end
	local factor = (comp or 1) * (neutral or 1)
	if factor ~= 1 then
		primaryDamage = scale(primaryDamage, factor)
		secondaryDamage = scale(secondaryDamage, factor)
		amount = math.abs(primaryDamage) + math.abs(secondaryDamage)
	end

	-- dual wield (Thief, Ninja): an off-hand strike after each melee hit of the main hand
	if dual then
		local value = C.offhandDamage(amount, itemAttack(main), itemAttack(off), creature:isPlayer(),
			CT.value(player, "ctTwinFangs", "offhandShare"))
		if value > 0 and arGate(player:getId(), "offhand") then
			addEvent(offhandStrike, cfg().dualWield.delayMs, player:getId(), creature:getId(), value,
				primaryType)
		end
	end
	return primaryDamage, secondaryDamage
end

-- ------------------------------------------------------------------------------------------------ defence
local function counterStrike(playerId, targetId, amount)
	local player, target = Player(playerId), Creature(targetId)
	if not player or not target or target:getHealth() <= 0 then
		return
	end
	if ChaosSpell and not ChaosSpell.canAttack(player, target) then
		return
	end
	player:getPosition():sendDistanceEffect(target:getPosition(), CONST_ANI_WHIRLWINDSWORD)
	scripted = true
	local ok, err = pcall(doTargetCombat, player, target, COMBAT_PHYSICALDAMAGE, -amount, -amount,
		CONST_ME_HITAREA, ORIGIN_NONE)
	scripted = false
	if not ok then
		print("[ChaosThief] " .. tostring(err))
	end
end

local function onDefence(player, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	if primaryType == COMBAT_HEALING or not attacker or attacker == player or origin == ORIGIN_CONDITION then
		return primaryDamage, secondaryDamage
	end
	local voc = player:getVocation():getId()
	if not C.isThiefLine(voc) then
		-- Ranger guard (O996, Chaos.classes.guard byVocation): a monster's hit is cut as the Ninja's below; every other
		-- vocation off the Thief line has no reduction (guardFactor 1)
		local master = attacker:isMonster() and attacker:getMaster() or nil
		local guard = C.guardFactor(voc, player:getLevel(), attacker:isMonster() and not (master and master:isPlayer()))
		if guard ~= 1 then
			return scale(primaryDamage, guard), scale(secondaryDamage, guard)
		end
		return primaryDamage, secondaryDamage
	end
	local amount = math.abs(primaryDamage) + math.abs(secondaryDamage)
	if amount == 0 then
		return primaryDamage, secondaryDamage
	end
	local now = C.now()
	local isMelee = origin == ORIGIN_MELEE
	local isWeapon = isMelee or origin == ORIGIN_RANGED

	-- Counter Stance: parry the next melee hit and answer it (Way of the Blade: every melee hit while it lasts); every
	-- other hit taken in the stance is smaller (the guard)
	if C.isSamurai(voc) then
		local cond = player:getCondition(CONDITION_ATTRIBUTES, CONDITIONID_COMBAT, cfg().subId.counter)
		local left = cond and cond:getTicks() or 0
		if C.counterTake(left, isMelee, true) then
			if not CT.has(player, "ksWayOfTheBlade") then
				player:removeCondition(CONDITION_ATTRIBUTES, CONDITIONID_COMBAT, cfg().subId.counter)
			end
			player:getPosition():sendMagicEffect(CONST_ME_BLOCKHIT)
			if ChaosCombatFx then
				ChaosCombatFx.label(player:getPosition(), "PARRY", 35)
			end
			addEvent(counterStrike, 100, player:getId(), attacker:getId(),
				C.counterDamage(amount, CT.value(player, "ctIronParry", "bonus")))
			return 0, 0
		end
		local guard = C.counterGuard(left)
		if guard ~= 1 then
			primaryDamage, secondaryDamage = scale(primaryDamage, guard), scale(secondaryDamage, guard)
			amount = math.abs(primaryDamage) + math.abs(secondaryDamage)
		end
	end

	-- Unwavering Focus: a share of the weapon hits is parried
	if isWeapon and nsHas(player, "unwaveringfocus") and math.random() < (nsSpec("unwaveringfocus").parry or 0) then
		player:getPosition():sendMagicEffect(CONST_ME_BLOCKHIT)
		if ChaosCombatFx then
			ChaosCombatFx.label(player:getPosition(), "PARRY", 35)
		end
		return 0, 0
	end
	-- Falling Petal Counter: struck in the guard, the spell's watch cuts back (the hit still lands)
	if nsHas(player, "fallingpetalcounter") then
		player:setStorageValue(NS.STORAGE.base + 3, 1)
	end

	-- Evasion
	-- Shroud of Knives adds its evasion to the line's (quest_buffs_core.lua)
	-- (O464: with the player defence layer on, it rolled the dodge before this event and this roll is skipped)
	local layer = ChaosPlayerDefence and ChaosPlayerDefence.active()
	if not layer and C.dodges(voc, isWeapon, math.random(), CT.value(player, "ctFleetShadow", "evasion") + QB.evadeBonus(player),
			CT.value(player, "ksBlackbloodCreed", "evasionScale", 1)) then
		if ChaosCombatFx then
			ChaosCombatFx.dodge(player)
		end
		if CT.has(player, "ksLivingShadow") then -- Living Shadow: a dodge opens the window
			C.livingOpen(player:getId(), now)
		end
		return 0, 0
	end

	-- Ninja guard (O367): a monster's hit that lands is x (1 - the reduction of the level); a player's summon is no monster
	local master = attacker:isMonster() and attacker:getMaster() or nil
	local guard = C.guardFactor(voc, player:getLevel(), attacker:isMonster() and not (master and master:isPlayer()))
	if guard ~= 1 then
		primaryDamage, secondaryDamage = scale(primaryDamage, guard), scale(secondaryDamage, guard)
		amount = math.abs(primaryDamage) + math.abs(secondaryDamage)
	end

	-- the hit lands: it ends the stealth and resets the Bushido stacks
	if C.stealthOnHit(stealthed(player), amount, true) then
		endStealth(player)
	end
	if C.isSamurai(voc) and bushidoSync(player, now) then
		C.bushidoOnDamaged(player:getId(), now, CT.value(player, "ksWayOfTheBlade", "keepShare"))
	end
	return primaryDamage, secondaryDamage
end

local event = CreatureEvent("ChaosThiefCombat")
function event.onHealthChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	local ok, a, b = pcall(function()
		local p, s = onOffence(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
		if creature:isPlayer() then
			p, s = onDefence(creature, attacker, p, primaryType, s, secondaryType, origin)
		end
		return p, s
	end)
	if not ok then
		print("[ChaosThief] " .. tostring(a))
		return primaryDamage, primaryType, secondaryDamage, secondaryType
	end
	return a, primaryType, b, secondaryType
end
event:register()

-- register on whatever a player attacks; a monster that targets a stealthed player cannot attack it
-- Chaos.registerOnce / eventKnown (chaos_constants.lua): register on a monster once, not at every hit
local function registerOnce(creature, name)
	local f = Chaos and Chaos.registerOnce
	if f then
		return f(creature, name)
	end
	creature:registerEvent(name)
	return true
end
local function eventKnown(creature, name)
	local f = Chaos and Chaos.eventKnown
	return f ~= nil and f(creature, name)
end
local targetCb = EventCallback
targetCb.onTargetCombat = function(creature, target)
	if not creature or not target then
		return RETURNVALUE_NOERROR
	end
	if creature:isPlayer() then
		registerOnce(target, "ChaosThiefCombat")
	elseif creature:isMonster() and target:isPlayer() and not C.monsterMayTarget(stealthed(target), true)
			and creature:getTarget() == target then -- the stealth first: one condition lookup, no target userdata
		creature:setTarget(nil)
		creature:setFollowCreature(nil)
		creature:removeTarget(target)
		return RETURNVALUE_NOTPOSSIBLE
	end
	return RETURNVALUE_NOERROR
end
targetCb:register(5)

-- The poison on monsters the player never targeted (V19, seen in a client 2026-11-26: Smoke Bomb on three monsters with
-- Blackblood Creed poisoned none). Every Chaos spell deals its hit through the engine's Lua doTargetCombat, which never
-- asks onTargetCombat, so the event above sits only on what the player attacked: an area hit on the others skipped
-- Blackblood Creed and Poison Blades. This second event sits on every monster from its spawn (as the passive tree's
-- ChaosPassiveDealt does) and adds the poison only, on a monster the event above is not on; the damage rules above
-- (stealth, Living Shadow, Bushido, the speed cut, dual wield) stay with the attacked target as before.
local poisonEvent = CreatureEvent("ChaosThiefPoison")
function poisonEvent.onHealthChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	local ok, err = pcall(function()
		if not creature:isMonster() or eventKnown(creature, "ChaosThiefCombat") then
			return
		end
		local player = attacker and attacker:getPlayer()
		if not player or scripted or primaryType == COMBAT_HEALING then
			return
		end
		if not C.isThiefLine(player:getVocation():getId()) then
			return
		end
		local amount = math.abs(primaryDamage) + math.abs(secondaryDamage)
		if amount == 0 then
			return
		end
		local isWeapon = origin == ORIGIN_MELEE or origin == ORIGIN_RANGED
		local creed = CT.has(player, "ksBlackbloodCreed")
		if C.weaponPoisons(isWeapon, hasCond(player, CONDITION_ATTRIBUTES, cfg().subId.poisonBlades), creed)
				or C.creedPoisons(ATTACK_ORIGIN[origin] == true, creed) then
			poison(player, creature, amount, creed and CT.fx.ksBlackbloodCreed.poisonBonus or 0)
		end
	end)
	if not ok then
		print("[ChaosThief] " .. tostring(err))
	end
	return primaryDamage, primaryType, secondaryDamage, secondaryType
end
poisonEvent:register()

-- getId() is still 0 in onSpawn: straight onto the creature, as passivetree_keystones.lua does
local spawnCb = EventCallback
spawnCb.onSpawn = function(self, position, startup, artificial)
	self:registerEvent("ChaosThiefPoison")
	return true
end
spawnCb:register(12)

local login = CreatureEvent("ChaosThiefLogin")
function login.onLogin(player)
	player:registerEvent("ChaosThiefCombat")
	player:registerEvent("ChaosThiefLogout")
	C.syncDualWield(player)
	C.grantOffhand(player)
	return true
end
login:register()

local logout = CreatureEvent("ChaosThiefLogout")
function logout.onLogout(player)
	C.clear(player:getId())
	return true
end
logout:register()

-- Silent Step (O982 lot 4): the speed of the party it covers, a short haste renewed every second while the aura holds them
local silent = GlobalEvent("ChaosThiefSilentStep")
function silent.onThink(interval)
	local ok, err = pcall(function()
		local X, spec = rawget(_G, "ChaosClassAuras"), nsSpec("silentstep")
		if not X or not X.state or not spec then
			return
		end
		local t = nsNow()
		for id, row in pairs(X.state) do
			local s = row.speed
			if s and s.spellId == spec.id and t < s.untilMs then
				local player = Player(id)
				if player then
					local c = Condition(CONDITION_HASTE)
					c:setParameter(CONDITION_PARAM_SUBID, NS.subOf(spec.id)) -- a haste, not the timer: another condition type
					c:setParameter(CONDITION_PARAM_TICKS, 1600)
					c:setParameter(CONDITION_PARAM_SPEED, math.max(1, math.floor(player:getBaseSpeed() * (s.value or 0))))
					player:addCondition(c)
				end
			end
		end
	end)
	if not ok then
		print("[ChaosThief] " .. tostring(err))
	end
	return true
end
silent:interval(1000)
silent:register()
