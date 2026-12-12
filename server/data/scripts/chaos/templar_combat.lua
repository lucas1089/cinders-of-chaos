-- templar_combat.lua: the combat glue of the Templar line (Templar, Inquisitor, Sentinel; docs/CLASSES.md).
-- Ids, numbers and the rules: templar_aura_core.lua (ChaosTemplar, ChaosTemplar.cfg).
--
--   * Defence aura (passive, all three): every second each Templar-line player covers itself and its party members
--     within range; covered players take less damage, and the Sentinel's aura also regenerates health. The strongest
--     aura counts, they do not stack.
--   * Radiant Strikes (passive, all three): a melee weapon hit is followed by a holy strike for a share of it.
--   * Judgement (Inquisitor spell): a timer condition on the target; holy damage it takes, from anyone, is raised.
--   * Aegis of Faith (Sentinel spell): a timer condition on the Sentinel; damage taken is cut for its duration.
--   * Penitent's Wrath (the line's keystone in the main tree, node 376): a melee / ranged hit taken is answered with a
--     holy strike on the attacker (40% of what was taken + 4 x magic level, one every 0.5 s); the own aura's reduction
--     is halved (its party members' too).
-- The aura is shown by the client, not by a map effect: see "the aura check" below (O315).
-- Scripted strikes (the holy strike) are dealt with origin ORIGIN_SPELL inside a guard flag, so they never trigger the
-- weapon-hit rules again. Not ORIGIN_NONE: the engine runs no onHealthChange event for it, so Judgement and the curse never saw the strike.

if not ChaosTemplar then
	dofile("data/scripts/chaos/templar_aura_core.lua")
end
-- ChaosSpell.canAttack (the PvP rules of scripted strikes) lives with the spells; load it into this state too
if not ChaosSpell then
	pcall(dofile, "data/spells/scripts/chaos/_common.lua")
end
local T = ChaosTemplar
if not ChaosAttackRate then
	dofile("data/scripts/chaos/attack_rate_core.lua")
end
-- at most ChaosAttackRate limits[key] triggers per second per player (O426, the 3 attacks per second cap)
local function arGate(pid, key)
	return ChaosAttackRate.gate(pid, key)
end
if not ChaosClassTree then
	dofile("data/scripts/chaos/class_tree.lua") -- the class nodes of the passive tree
end
local CT = ChaosClassTree
if not ChaosKeystoneLabels then
	dofile("data/scripts/chaos/keystone_labels.lua") -- the combat log's keystone rows (optional)
end
local KL = ChaosKeystoneLabels
local function cfg()
	return T.cfg
end
local SUB = T.cfg.ids.subId
if not ChaosQuestBuffs then
	dofile("data/scripts/chaos/quest_buffs_core.lua") -- Mantle of Dawn (level 800 line spell quest buff)
end
local QB = ChaosQuestBuffs
-- O982 lot 7: the new spells of the line (new_spells_templar_config.lua) and the auras' state (class_auras_core.lua, filled by
-- new_spells_effects.lua in this state)
if not (ChaosNewSpells and ChaosNewSpells.load) then
	dofile("data/scripts/chaos/new_spells_config.lua")
	ChaosNewSpells.load()
end
if not ChaosClassAuras then
	dofile("data/scripts/chaos/class_auras_core.lua")
end
local NS = ChaosNewSpells
local CA = ChaosClassAuras
local function newSpec(key)
	return NS.spells and NS.spells[key]
end

local scripted = false -- guard: true while this file deals its own strikes

local function hasTimer(creature, subId)
	return creature:getCondition(CONDITION_ATTRIBUTES, CONDITIONID_COMBAT, subId) ~= nil
end

local function fx(pos, name, fallback)
	if Fx then
		Position(pos):sendMagicEffect(Fx(name, fallback))
	else
		Position(pos):sendMagicEffect(fallback)
	end
end

-- ------------------------------------------------------------------------------------------------ the aura check
-- The aura has no periodic effect on the map any more (it was a "beat" every 4 s, holy_spiral on the Templar's tile). The
-- client draws it (a sigil under the feet of every Templar-line player and, in a party, a frame over the range; client
-- game_chestaura, O315), told by one small message on ChaosOpcodes.templarAura (118), sent only when the list of what a
-- player sees changed: action "sync", data {t = [{i = creature id, l = 1 Templar | 2 Inquisitor | 3 Sentinel, r = radius,
-- p = 1 when the viewer is that Templar or shares its party, and the Templar is in a party}]}. An empty t clears the
-- player's list. templar_aura_core.lua M.syncEntries / syncDecide hold the rules.
local OPCODE = (ChaosOpcodes and ChaosOpcodes.templarAura) or 118

local function sendSync(player, entries)
	if Chaos and Chaos.send then
		return Chaos.send(player, OPCODE, "sync", {t = entries})
	end
	return player:sendExtendedOpcode(OPCODE, json.encode({action = "sync", data = {t = entries}}))
end

-- templars/players as auraTick built them, byId[id] = the player. Sends what changed; true when a check ran.
local function syncClients(templars, players, byId, now)
	if not T.syncDue(now) then
		return false
	end
	local sent = T.syncSent
	local online = {}
	for _, e in ipairs(players) do
		online[e.id] = true
	end
	T.syncPrune(sent, online)
	local lists = {}
	if #templars > 0 then
		lists = T.syncEntries(templars, players)
	end
	-- viewers with a Templar in view, and the ones that had one (the empty list tells them it is gone)
	local ids = {}
	for id in pairs(lists) do
		ids[id] = true
	end
	for id in pairs(sent) do
		ids[id] = true
	end
	for id in pairs(ids) do
		local entries = T.syncDecide(sent, id, lists[id])
		local p = entries and byId[id]
		if p then
			local ok, err = pcall(sendSync, p, entries)
			if not ok then
				print("[ChaosTemplar] sync: " .. tostring(err))
			end
		end
	end
	return true
end

local function partyKey(player)
	local party = player:getParty()
	if not party then
		return nil
	end
	local leader = party:getLeader()
	return leader and leader:getId() or nil
end

local function auraTick()
	local now = T.now()
	local templars, players, byId = {}, {}, {}
	for _, p in ipairs(Game.getPlayers()) do
		local entry = {id = p:getId(), pos = p:getPosition(), party = partyKey(p), dead = p:getHealth() <= 0,
			voc = p:getVocation():getId()}
		players[#players + 1] = entry
		byId[entry.id] = p
		if T.isTemplarLine(entry.voc) and not entry.dead then
			-- the passive tree: Sanctuary (more regeneration), Bastion (a stronger, wider aura; Aegis covers the party)
			local regen = CT.value(p, "ctSanctuary", "regen")
			local bastion = CT.has(p, "ksBastion") and CT.fx.ksBastion or nil
			-- Penitent's Wrath (the line keystone): the aura's reduction is halved
			local scale = CT.value(p, "ksPenitentWrath", "auraScale", 1)
			if regen > 0 or bastion or scale ~= 1 then
				entry.bonus = {regenPct = T.auraOf(entry.voc).regenPct > 0 and regen or 0,
					reduction = bastion and bastion.reduction or 0, radius = bastion and bastion.radius or 0,
					bastion = bastion ~= nil, scale = scale}
			end
			templars[#templars + 1] = entry
		end
	end
	if #templars == 0 then
		T.applyAuras({}, now)
		syncClients(templars, players, byId, now)
		return
	end
	local fresh = T.collectAuras(templars, players, now)
	T.applyAuras(fresh, now)
	-- the Sentinel's regeneration and the aura's look. A regeneration condition, refreshed every think, not a heal:
	-- a heal (doTargetCombat) printed "You heal X for 12 hitpoints" to the Sentinel and "healed by" to every covered
	-- member once a second (tested in game); the condition's ticks are silent
	for id, aura in pairs(fresh) do
		local p = byId[id]
		if p and Player(aura.source) then
			local amount = T.regenAmount(p:getHealth(), p:getMaxHealth(), aura)
			if amount > 0 then
				local c = Condition(CONDITION_REGENERATION, CONDITIONID_COMBAT)
				c:setParameter(CONDITION_PARAM_SUBID, SUB.auraRegen)
				c:setParameter(CONDITION_PARAM_TICKS, cfg().aura.holdMs)
				c:setParameter(CONDITION_PARAM_HEALTHGAIN, amount)
				c:setParameter(CONDITION_PARAM_HEALTHTICKS, cfg().aura.thinkMs)
				p:addCondition(c)
			end
		end
	end
	syncClients(templars, players, byId, now)
end

local think = GlobalEvent("ChaosTemplarAura")
function think.onThink(interval)
	local ok, err = pcall(auraTick)
	if not ok then
		print("[ChaosTemplar] aura: " .. tostring(err))
	end
	return true
end
think:interval(T.cfg.aura.thinkMs)
think:register()

-- ------------------------------------------------------------------------------------------------ offence
local function radiantStrike(attackerId, targetId, amount)
	local attacker, target = Player(attackerId), Creature(targetId)
	if not attacker or not target or target:getHealth() <= 0 then
		return
	end
	if target:isPlayer() and ChaosSpell and not ChaosSpell.canAttack(attacker, target) then
		return
	end
	-- Divine Verdict (the passive tree): the strike may judge its target (before it lands, so it counts already)
	if CT.has(attacker, "ksDivineVerdict") and math.random() < CT.fx.ksDivineVerdict.chance then
		local c = Condition(CONDITION_ATTRIBUTES, CONDITIONID_COMBAT)
		c:setParameter(CONDITION_PARAM_SUBID, SUB.judgement)
		c:setParameter(CONDITION_PARAM_TICKS, cfg().judgement.durationMs)
		target:addCondition(c)
		KL.note(attacker, "ksDivineVerdict", 0)
		fx(target:getPosition(), "holy_spiral", CONST_ME_HOLYAREA)
	end
	scripted = true
	-- a weapon hit's strike, not a spell: the class spell factor stays off (spell_factor_core.lua)
	local SF = ChaosSpellFactor
	if SF then
		SF.depth = (SF.depth or 0) + 1
	end
	local ok, err = pcall(doTargetCombat, attacker, target, COMBAT_HOLYDAMAGE, -amount, -amount,
		CONST_ME_HOLYDAMAGE, ORIGIN_SPELL)
	if SF then
		SF.depth = SF.depth - 1
	end
	scripted = false
	if not ok then
		print("[ChaosTemplar] " .. tostring(err))
	end
end

-- Penitent's Wrath (the line keystone): the holy answer to a hit the Templar took. Dealt like the keystone procs
-- (passivetree_keystones.lua): ChaosKeystones.depth up, so no passive bonus or keystone runs on it, and the own guard.
local function penitentStrike(playerId, attackerId, amount)
	local player, target = Player(playerId), Creature(attackerId)
	if not player or not target or target:getHealth() <= 0 or player:getHealth() <= 0 then
		return
	end
	if ChaosSpell and not ChaosSpell.canAttack(player, target) then
		return
	end
	player:getPosition():sendDistanceEffect(target:getPosition(), CONST_ANI_HOLY)
	local K = ChaosKeystones
	if K then
		K.depth = (K.depth or 0) + 1
	end
	scripted = true
	local ok, err = KL.run("ksPenitentWrath", pcall, doTargetCombat, player, target, COMBAT_HOLYDAMAGE, -amount, -amount,
		CONST_ME_HOLYDAMAGE, ORIGIN_SPELL)
	scripted = false
	if K then
		K.depth = K.depth - 1
	end
	if not ok then
		print("[ChaosTemplar] " .. tostring(err))
	end
end

-- ------------------------------------------------------------------------------------- the new spells (O982 lot 7)
-- Sentinel's Oath: the answer to a melee hit, dealt like Penitent's Wrath (own guard, ORIGIN_SPELL)
local function oathStrike(playerId, attackerId, amount)
	local player, target = Player(playerId), Creature(attackerId)
	if not player or not target or target:getHealth() <= 0 or player:getHealth() <= 0 then
		return
	end
	if ChaosSpell and not ChaosSpell.canAttack(player, target) then
		return
	end
	scripted = true
	local ok, err = pcall(doTargetCombat, player, target, COMBAT_HOLYDAMAGE, -amount, -amount, CONST_ME_HOLYDAMAGE, ORIGIN_SPELL)
	scripted = false
	if not ok then
		print("[ChaosTemplar] " .. tostring(err))
	end
end

-- the holy bonuses of the new spells on what a player deals: Righteous Fury (buff 433) on its own holy spell hits, Aura of Kindled
-- Faith (aura 423, kind elemental) on the holy damage of the players it covers. The kind's rule: the strongest elemental aura a
-- player stands in counts (ChaosClassAuras.state), so the bonus holds only while that one is Kindled Faith.
local function newSpellOffence(creature, player, p, pType, s, sType, origin)
	local f = 1
	local fury = newSpec("righteousfury")
	if fury and origin == ORIGIN_SPELL and hasTimer(player, NS.subOf(fury.id)) then
		f = f * (1 + fury.value)
	end
	local faith = newSpec("kindledfaith")
	local row = faith and CA.state[player:getId()]
	local el = row and row.elemental
	if el and el.spellId == faith.id and T.now() < el.untilMs then
		f = f * (1 + CA.pvp(el.value, creature:isPlayer()))
	end
	if f == 1 then
		return p, s
	end
	if pType == COMBAT_HOLYDAMAGE then
		p = T.scale(p, f)
	end
	if sType == COMBAT_HOLYDAMAGE then
		s = T.scale(s, f)
	end
	return p, s
end

-- Aura of Kindled Faith: every manaMs each player it covers wins manaShare of its maximum mana
local function faithManaTick()
	local faith = newSpec("kindledfaith")
	if not faith or next(CA.state) == nil then
		return
	end
	local now = T.now()
	for id, row in pairs(CA.state) do
		local el = row.elemental
		if el and el.spellId == faith.id and now < el.untilMs then
			local pl = Player(id)
			local v = pl and math.floor(pl:getMaxMana() * faith.manaShare)
			if v and v > 0 and pl:getHealth() > 0 then
				pl:addMana(v)
			end
		end
	end
end

local faithThink = GlobalEvent("ChaosTemplarFaithMana")
function faithThink.onThink(interval)
	local ok, err = pcall(faithManaTick)
	if not ok then
		print("[ChaosTemplar] faith: " .. tostring(err))
	end
	return true
end
faithThink:interval((newSpec("kindledfaith") or {}).manaMs or 2000)
faithThink:register()

-- damage `creature` takes from a Templar-line attacker: Radiant Strikes
local function onOffence(creature, player, primaryDamage, secondaryDamage, origin)
	local voc = player:getVocation():getId()
	if not T.isTemplarLine(voc) then
		return primaryDamage, secondaryDamage
	end
	local amount = math.abs(primaryDamage) + math.abs(secondaryDamage)
	if amount == 0 or scripted then
		return primaryDamage, secondaryDamage
	end
	local isMeleeHit = origin == ORIGIN_MELEE and not scripted
	if isMeleeHit then
		-- Oath of the Pyre (O982, buff 424): the strike of every weapon hit x (1 + value) while its timer holds
		local oath = newSpec("oathofthepyre")
		local oathF = (oath and hasTimer(player, NS.subOf(oath.id))) and (1 + oath.value) or 1
		local value = T.radiantDamage(voc, amount, creature:isPlayer(), CT.value(player, "ctBurningZeal", "share"),
			QB.holyFactor(hasTimer(player, QB.cfg().subId.mantle)) * oathF)
		if value > 0 and arGate(player:getId(), "radiant") then
			addEvent(radiantStrike, cfg().radiant.delayMs, player:getId(), creature:getId(), value)
		end
	end
	return primaryDamage, secondaryDamage
end

-- ------------------------------------------------------------------------------------------------ the event
local event = CreatureEvent("ChaosTemplarCombat")
function event.onHealthChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	if primaryType == COMBAT_HEALING then
		return primaryDamage, primaryType, secondaryDamage, secondaryType
	end
	local ok, a, b = pcall(function()
		local p, s = primaryDamage, secondaryDamage
		local attackerPlayer = attacker and attacker:getPlayer()
		if attackerPlayer and attackerPlayer ~= creature then
			p, s = onOffence(creature, attackerPlayer, p, s, origin)
			if not scripted then
				p, s = newSpellOffence(creature, attackerPlayer, p, primaryType, s, secondaryType, origin)
			end
		end
		-- Judgement: holy damage on a judged creature, from any source
		if hasTimer(creature, SUB.judgement) then
			p = T.scale(p, T.judgementFactor(primaryType == COMBAT_HOLYDAMAGE, true))
			s = T.scale(s, T.judgementFactor(secondaryType == COMBAT_HOLYDAMAGE, true))
		end
		-- the aura and Aegis of Faith on the player taking the hit (conditions included: poison under the aura hurts less)
		if creature:isPlayer() then
			local voc = creature:getVocation():getId()
			local aegis = T.isSentinel(voc) and hasTimer(creature, SUB.aegis)
			local aura = T.activeAura(creature:getId(), T.now())
			local share = 1
			-- Bastion (the passive tree): the Sentinel's Aegis of Faith also covers the members under its aura, at half
			if not aegis and aura and aura.bastion and aura.source ~= creature:getId() then
				local source = Player(aura.source)
				if source and hasTimer(source, SUB.aegis) then
					aegis, share = true, CT.fx.ksBastion.partyShare
				end
			end
			local f = T.damageTakenFactor(aura, aegis, share, QB.takenFactor(hasTimer(creature, QB.cfg().subId.mantle)))
			if f ~= 1 then
				p, s = T.scale(p, f), T.scale(s, f)
			end
			-- Sentinel's Oath (O982, buff 442): a share of a melee hit taken is struck back as holy damage
			local oath = newSpec("sentinelsoath")
			if oath and attacker and attacker ~= creature and not scripted and origin == ORIGIN_MELEE
					and hasTimer(creature, NS.subOf(oath.id)) then
				local value = math.floor((math.abs(p) + math.abs(s)) * oath.value)
				if value > 0 then
					addEvent(oathStrike, 0, creature:getId(), attacker:getId(), value)
				end
			end
			-- Penitent's Wrath: a melee / ranged hit taken from a creature is answered (what is left of it)
			if attacker and attacker ~= creature and not scripted and (origin == ORIGIN_MELEE or origin == ORIGIN_RANGED)
					and T.isTemplarLine(voc) and CT.has(creature, "ksPenitentWrath") then
				local fx = CT.fx.ksPenitentWrath
				local value = T.penitentDamage(math.abs(p) + math.abs(s), creature:getMagicLevel(), fx)
				if value > 0 and T.penitentReady(creature:getId(), T.now(), fx) then
					addEvent(penitentStrike, 0, creature:getId(), attacker:getId(), value)
				end
			end
		end
		return p, s
	end)
	if not ok then
		print("[ChaosTemplar] " .. tostring(a))
		return primaryDamage, primaryType, secondaryDamage, secondaryType
	end
	return a, primaryType, b, secondaryType
end
event:register()

-- whatever a Templar-line player attacks gets the event (its weapon hits are seen on the victim)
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
	if creature and target and creature:isPlayer() and not eventKnown(target, "ChaosTemplarCombat")
			and T.isTemplarLine(creature:getVocation():getId()) then
		registerOnce(target, "ChaosTemplarCombat")
	end
	return RETURNVALUE_NOERROR
end
targetCb:register(5)

local login = CreatureEvent("ChaosTemplarLogin")
function login.onLogin(player)
	-- every player: a party member of a Templar takes less damage under the aura
	player:registerEvent("ChaosTemplarCombat")
	player:registerEvent("ChaosTemplarLogout")
	return true
end
login:register()

local logout = CreatureEvent("ChaosTemplarLogout")
function logout.onLogout(player)
	T.clear(player:getId()) -- also forgets what the player was told about Templars in view
	return true
end
logout:register()
