-- Chaos item modifiers on the character: the totals of the equipped items' Chaos modifiers (data/lib/chaos_item_mods.lua,
-- custom attributes "chaos_mod_<key>") applied to the player. Overview: server/README.md "Item modifiers".
--
-- Like customs/rarity/base_rarity.lua, the totals are worked out again when an item is put on or taken off
-- (EventCallback onItemMoved) and at login; a check every few seconds catches items that left a slot another way
-- (decay, a script). The totals are kept in memory per player (ChaosItemModsCache) and capped per modifier; nothing
-- is written to storages, so nothing can stack across logins.
--   movement speed     Creature:changeSpeed by the difference to what was applied before (% of the base speed)
--   attack speed       none here: it is the weapon's own attack interval (chaos_item_mods.lua M.syncAttackSpeed)
--   gearspeed          Attack Speed of worn pieces: the player-level bonus (M.setPlayerAttackSpeed, engine patch 0078)
--   elites and bosses  damage dealt to magic / rare / legendary monsters and bosses (onHealthChange on the target,
--                      registered by onTargetCombat, like passivetree_effects.lua)
--   life / mana on kill  CreatureEvent onKill, monsters only
--   dodge, block       the player defence layer (player_defence.lua, O464): avoidance of attack hits
--   penetration        the monster defence layer (monster_defence.lua, O464): physpen off the armour share, elepen off the
--                      capped resistance
--   reflect, thorns, damage taken from monsters  onHealthChange on the player (hits from creatures)
--   healing done       onHealthChange on the healed player (the healer's bonus)
--   on your hits       onHealthChange on the target (registered by onTargetCombat): damage over time
--                      (hits of conditions you own), execute (a non-boss monster your hit leaves at or below N% health
--                      dies), health / mana on hit, and the ailment chances: bleeding (physical), ignite (fire), poison
--                      (earth) deal a share of the hit over a few seconds (conditions owned by you), chill slows, shock
--                      makes the monster take more damage from everyone for a few seconds
--   health regeneration  the equipment check every 3 s heals 3 x the total
--   mana regeneration  the same check gives the percent of the vocation's own mana regeneration of those 3 s (manaregen)
--   maximum life / mana  one CONDITION_ATTRIBUTES each (sub ids 7222 / 7223), flat points, like the tree's vitality / spirit
--   strength, dexterity, intelligence and spell damage  handed to the passive tree's numbers (passivetree_effects.lua: the
--                      same character stat curves and the same damage increment, so the tree's soft caps hold the sums)
--   life / mana leech  a share of the damage of your hits (tenths of a percent, no chance), at most 20% of the maximum per
--                      second together; damage over time does not leech (lifeleech, lifeleechw, manaleech, manaleechw)
--   weapon damage      local to the weapon: its attack attribute (chaos_item_mods.lua M.syncWeaponDamage)
--   quiver             counts only while a bow or crossbow is held (ChaosItemMods.fits); its base's implicit modifiers
--                      join the totals like set bonuses; archery.lua applies Distance Fighting and Attack Speed with
--                      Bows, weapon_styles.lua the critical strike, element share and extra projectile
--   cooldown / mana cost reduction  on the spell side (data/spells/chaos/_supports.lua, after a cast, as the
--                      Quickening and Thrift supports)
--   experience         EventCallback onGainExperience
--   gold find          EventCallback onDropLoot (priority 2, as Paragon's gold find)
--   item / rarity find read by loot.lua (ChaosItemMods.playerBonus)
-- The gems in the sockets of the same items (data/lib/chaos_gems.lua) are summed on the same path: their totals
-- (ChaosGems.totals) are worked out here with the modifiers' and handed to gems.lua (ChaosGems.applyTotals); gem
-- Movement Speed is added to the modifier's under the modifier's cap.
-- Lua 5.1 / LuaJIT compatible.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end

-- the type behind a shown name (chaos_constants.lua "Monster names"; a renamed rift monster or invader is still its type)
local function typeNameOf(creature)
	return Chaos.monsterTypeName and Chaos.monsterTypeName(creature) or creature:getName()
end
if not ChaosCrafting then
	dofile("data/lib/chaos_crafting.lua") -- loads chaos_item_mods.lua
end

-- O474: the damage over time rules (data/scripts/chaos/dot_core.lua): the tick predicate and the gear ailment stacks
if not ChaosDot then
	dofile("data/scripts/chaos/dot_config.lua")
	dofile("data/scripts/chaos/dot_core.lua")
end

-- pack effects (data/lib/chaos_pack_fx.lua, switch ChaosPackFx.PACK_FX, on since 2026-10-13; off: exactly the stock effect as before)
if not ChaosPackFx then
	pcall(dofile, "data/lib/chaos_pack_fx.lua")
end
local function packFx(pos, use, stock)
	if ChaosPackFx then
		return ChaosPackFx.send(pos, use, stock)
	end
	if stock then
		pos:sendMagicEffect(stock)
	end
	return false
end
local M = ChaosItemMods
ChaosItemModsCache = ChaosItemModsCache or {} -- player id -> totals {key -> value}
local cache = ChaosItemModsCache
-- player id -> {speed = n, sig = "..."}. On the module's table: the check below is one timer chain started at the server
-- start, and /reload scripts loads this file again without starting it again (O1168). A file-local table left the chain
-- on the old one: gear froze for every later login and the boots' speed was added twice.
M.applied = M.applied or {}
local applied = M.applied
for _, state in pairs(applied) do
	state.sig = nil -- new code or numbers: count the worn pieces again, only the difference is applied
end
local CHECK_INTERVAL = 3000 -- ms between two checks of the same player's equipment
-- the players online are checked in this many groups (player id modulo CHECK_SLICES), one group every
-- CHECK_INTERVAL / CHECK_SLICES ms, so every player is still checked every CHECK_INTERVAL ms. A check of everyone in one
-- tick held the game loop for 50-120 ms at 200 online (250 ms and more when a Lua GC cycle ended in it; server/README.md
-- "Game loop stalls")
local CHECK_SLICES = 12
local guard = false -- reflect / thorns hits must not trigger more reflect / thorns

-- ---------------------------------------------------------------- equipped items
local SLOT_BITS = M.slotBits()

local function equipped(player)
	local items, sig = {}, {}
	for slot in pairs(SLOT_BITS) do
		local item = player:getSlotItem(slot)
		if item and M.fits(item, slot, SLOT_BITS, player) then
			local mods = M.read(item)
			local gems = ChaosGems and ChaosGems.read(item)
			local veil = ChaosVeiled and ChaosVeiled.read(item) -- an unveiled modifier counts too (veiled.lua)
			if #mods > 0 or (gems and gems.filled > 0) or (veil and veil.state == "open") then
				items[#items + 1] = item
				if veil and veil.state == "open" then
					sig[#sig + 1] = slot .. "v" .. veil.key .. veil.value
				end
				for _, m in ipairs(mods) do
					sig[#sig + 1] = slot .. m.key .. m.value
				end
				for i = 1, gems and gems.count or 0 do
					if gems.gems[i] > 0 then
						sig[#sig + 1] = slot .. "g" .. i .. ":" .. gems.gems[i]
					end
				end
			end
		end
	end
	table.sort(sig)
	return items, table.concat(sig, ",")
end

-- ---------------------------------------------------------------- totals and speed
local function applySpeed(player, state, totals)
	local want = M.speedBonus(player:getBaseSpeed(), totals.movespeed or 0)
	if want ~= state.speed then
		player:changeSpeed(want - state.speed)
		state.speed = want
	end
end

-- maximum life and mana of the worn pieces: one flat CONDITION_ATTRIBUTES each, replaced when the number changes (the tree's
-- vitality and spirit are 7220 / 7221, the gems 7240)
local POOLS = {
	maxlife = {CONDITION_PARAM_STAT_MAXHITPOINTS, 7222},
	maxmana = {CONDITION_PARAM_STAT_MAXMANAPOINTS, 7223}
}
local INT32_MAX = 2147483647

function M.applyPools(player, totals)
	local state = applied[player:getId()]
	state.pools = state.pools or {}
	for key, info in pairs(POOLS) do
		local want = math.max(0, math.min(INT32_MAX, math.floor(totals[key] or 0)))
		if want ~= (state.pools[key] or 0) then
			player:removeCondition(CONDITION_ATTRIBUTES, CONDITIONID_DEFAULT, info[2], true)
			if want > 0 then
				local c = Condition(CONDITION_ATTRIBUTES, CONDITIONID_DEFAULT)
				c:setTicks(-1)
				c:setParameter(CONDITION_PARAM_SUBID, info[2])
				c:setParameter(info[1], want)
				player:addCondition(c)
			end
			state.pools[key] = want
		end
	end
end

-- Strength, Dexterity, Intelligence and Spell Damage go onto the passive tree's bonus table (passivetree_effects.lua reads
-- bonuses.gearStrength ... in the character stat curves and the damage increment); applyAll copies them again after a tree save
function M.feedTree(player, totals)
	local b = ChaosPassiveCache and ChaosPassiveCache[player:getId()]
	if b then
		b.gearStrength, b.gearDexterity = totals.strength or 0, totals.dexterity or 0
		b.gearIntelligence, b.gearSpell = totals.intelligence or 0, totals.spelldamage or 0
	end
end

function M.refresh(player, force)
	local id = player:getId()
	local state = applied[id] or {speed = 0, sig = nil}
	applied[id] = state
	local items, sig = equipped(player)
	-- item sets (itemsets.lua): the active set bonuses' modifier numbers, added to the items' before the caps
	local setMods
	if ChaosItemSets and ChaosItemSets.refresh then
		local setSig
		setMods, setSig = ChaosItemSets.refresh(player)
		sig = sig .. "|" .. tostring(setSig or "")
	end
	-- charms (charms.lua): the placed charms' gear-catalogue numbers (already under the charm caps), added like the
	-- set bonuses before the gear caps
	if ChaosCharms and ChaosCharms.extra then
		local charmMods, charmSig = ChaosCharms.extra(player)
		sig = sig .. "|c" .. tostring(charmSig or "")
		setMods = ChaosCharms.merge(setMods, charmMods)
	end
	-- the quiver's implicit modifiers (data/lib/chaos_archery_config.lua quivers), while it counts (a bow or crossbow
	-- in the hands), added like the set bonuses before the caps. The quiver is worn in the off-hand (engine patch 0023)
	local quiver = player:getSlotItem(CONST_SLOT_RIGHT)
	if quiver and ChaosArchery and M.kindOf(quiver) == "quiver" and M.fits(quiver, CONST_SLOT_RIGHT, SLOT_BITS, player) then
		setMods = ChaosArchery.merge(ChaosArchery.merge({}, setMods), ChaosArchery.implicits(quiver:getId()))
		sig = sig .. "|q" .. quiver:getId()
	end
	if not force and sig == state.sig then
		return cache[id]
	end
	state.sig = sig
	-- veiled modifiers (chaos_veiled.lua): catalogue numbers under the catalogue's caps, their own keys capped apart
	local veilOwn
	if ChaosVeiled and ChaosVeiled.totals then
		local veilMods
		veilMods, veilOwn = ChaosVeiled.totals(items)
		setMods = ChaosVeiled.merge(setMods, veilMods)
	end
	local totals = M.totals(items, setMods)
	for k, v in pairs(veilOwn or {}) do
		totals[k] = v
	end
	if ChaosGems and ChaosGems.totals then
		local gemTotals = ChaosGems.totals(items)
		local def = M.byKey.movespeed
		totals.movespeed = (totals.movespeed or 0) + (gemTotals.movespeed or 0)
		if def and def.cap then
			totals.movespeed = math.min(def.cap, totals.movespeed)
		end
		if ChaosGems.applyTotals then
			ChaosGems.applyTotals(player, gemTotals)
		end
	end
	cache[id] = totals
	applySpeed(player, state, totals)
	M.applyPools(player, totals)
	M.feedTree(player, totals)
	if ChaosEnergyShield and ChaosEnergyShield.apply then
		ChaosEnergyShield.apply(player, totals) -- maximum and recharge of the energy shield (engine patch 0015)
	end
	M.setPlayerAttackSpeed(player, "gear", totals.gearspeed or 0) -- Attack Speed of worn pieces (engine patch 0078)
	if ChaosArchery and ChaosArchery.apply then
		ChaosArchery.apply(player, totals) -- the quiver's Distance Fighting and Attack Speed with Bows (archery.lua)
	end
	return totals
end

-- a player's capped total of one modifier (0 when none or offline)
function M.playerBonus(player, key)
	if not player then
		return 0
	end
	local ok, id = pcall(function() return player:getId() end)
	local totals = ok and cache[id]
	return totals and totals[key] or 0
end

-- ---------------------------------------------------------------- equip / unequip
local moved = EventCallback
moved.onItemMoved = function(player, item, count, fromPosition, toPosition, fromCylinder, toCylinder)
	-- a drop that leaves its corpse before the tick that gives its rarity back as a number (C.shield)
	if ChaosCrafting and ChaosCrafting.unshield and ChaosCrafting.unshield(item) then
		M.sendUpdate(item)
	end
	-- an item of the numbers before O461 (no version mark) gets today's when it moves (it is read first anyway)
	if ChaosCrafting and ChaosCrafting.upgradeItem then
		ChaosCrafting.upgradeItem(item)
	end
	local inv = CONTAINER_POSITION or 0xFFFF
	local fromSlot = fromPosition.x == inv and math.floor(fromPosition.y / 64) % 2 == 0
	local toSlot = toPosition.x == inv and math.floor(toPosition.y / 64) % 2 == 0
	if fromSlot or toSlot then
		M.refresh(player)
	end
end
moved:register(11) -- after base_rarity.lua (10)

-- this engine's Creature:addHealth takes (damage type, amount); a one-argument call heals nothing (Chaos.heal)
local function heal(creature, amount)
	if Chaos.heal then
		return Chaos.heal(creature, amount)
	end
	local before = creature:getHealth()
	amount = math.min(math.floor(amount), creature:getMaxHealth() - before)
	if amount > 0 then
		creature:addHealth("healing", amount)
		if creature:getHealth() == before then
			creature:addHealth(amount)
		end
	end
end

M.regenFrac = M.regenFrac or {}
local regenFrac = M.regenFrac -- player id -> the part of a mana point the last tick could not give

local function regenerate(player)
	local totals = cache[player:getId()]
	local per = totals and totals.regen or 0
	if per > 0 and player:getHealth() > 0 and player:getHealth() < player:getMaxHealth() then
		heal(player, M.regenAmount(per, CHECK_INTERVAL))
	end
	-- Mana Regeneration: a percent more of the vocation's own regeneration, in the same tick
	local pct = totals and totals.manaregen or 0
	if pct > 0 and player:getHealth() > 0 and player:getMana() < player:getMaxMana() then
		local voc = player:getVocation()
		local id = player:getId()
		local amount, frac = M.manaRegenAmount(voc and voc:getManaGainAmount() or 0, voc and voc:getManaGainTicks() or 0, pct,
			CHECK_INTERVAL, regenFrac[id])
		regenFrac[id] = frac
		if amount > 0 then
			player:addMana(amount)
		end
	end
end

-- one group of the players online (CHECK_SLICES above); the next group CHECK_INTERVAL / CHECK_SLICES ms later
-- called by its name on the module, so that the chain runs the code of the last load
function M.checkSlice(slice)
	for _, player in ipairs(Game.getPlayers()) do
		local id = player:getId()
		if id % CHECK_SLICES == slice and applied[id] then
			M.refresh(player)
			regenerate(player)
		end
	end
	addEvent(function(n) ChaosItemMods.checkSlice(n) end, CHECK_INTERVAL / CHECK_SLICES, (slice + 1) % CHECK_SLICES)
end

local startup = GlobalEvent("ChaosItemModsStartup")
function startup.onStartup()
	addEvent(function(n) ChaosItemMods.checkSlice(n) end, CHECK_INTERVAL / CHECK_SLICES, 0)
	return true
end
startup:register()

-- ---------------------------------------------------------------- damage
local function now()
	return os.mtime and os.mtime() or os.time() * 1000
end

local function isElite(creature)
	if not creature or not creature:isMonster() then
		return false
	end
	local tier = type(ChaosTierOf) == "function" and ChaosTierOf(creature) or "normal"
	if tier ~= "normal" then
		return true
	end
	local mt = creature:getType()
	local ok, boss = pcall(function() return mt and mt:isBoss() end)
	return ok and boss or false
end

-- bosses, world bosses and rift / omen guardians are never executed
local function executeProof(creature)
	local mt = creature:getType()
	local ok, boss = pcall(function() return mt and mt:isBoss() end)
	if ok and boss then
		return true
	end
	local run = ChaosRift and ChaosRift.monsterRun and ChaosRift.monsterRun[creature:getId()]
	if run and run.bossIds and run.bossIds[creature:getId()] then
		return true
	end
	local wb = ChaosWorldBoss and ChaosWorldBoss.state
	return wb ~= nil and wb.bossId == creature:getId()
end

local function playerOf(creature)
	if not creature then
		return nil
	end
	if creature:isPlayer() then
		return creature
	end
	local master = creature:getMaster()
	return master and master:isPlayer() and master or nil
end

local NOT_ELEMENTAL = {}
for _, n in ipairs({"COMBAT_PHYSICALDAMAGE", "COMBAT_HEALING", "COMBAT_LIFEDRAIN", "COMBAT_MANADRAIN", "COMBAT_NONE",
		"COMBAT_UNDEFINEDDAMAGE"}) do
	if _G[n] then
		NOT_ELEMENTAL[_G[n]] = true
	end
end

-- shocked monsters: id -> until (ms)
local shocked = {}
local shockedCount = 0
local function shock(creature)
	shocked[creature:getId()] = now() + M.config.ailment.shockMs
	shockedCount = shockedCount + 1
	if shockedCount > 500 then
		shockedCount = 0
		local t = now()
		for id, untilMs in pairs(shocked) do
			if untilMs < t then
				shocked[id] = nil
			end
		end
	end
	packFx(creature:getPosition(), "item_shock", CONST_ME_ENERGYHIT or CONST_ME_ENERGYAREA or 12)
	if ChaosPack29Vfx then -- pair 29 (switch off: nothing): the shocked aura while the shock lasts
		pcall(ChaosPack29Vfx.hold, creature, "shocked", M.config.ailment.shockMs)
	end
end
M.shocked = shocked

local function isShocked(creature)
	local untilMs = shocked[creature:getId()]
	if untilMs and untilMs >= now() then
		return true
	end
	shocked[creature:getId()] = nil
	return false
end

local DOTS = {
	bleedchance = {ctype = "COMBAT_PHYSICALDAMAGE", effect = "CONST_ME_DRAWBLOOD", use = "item_bleed"},
	ignitechance = {ctype = "COMBAT_FIREDAMAGE", effect = "CONST_ME_HITBYFIRE", use = "item_ignite"},
	poisonchance = {ctype = "COMBAT_EARTHDAMAGE", effect = "CONST_ME_HITBYPOISON", use = "item_poison"}
}

-- O474: a gear ailment is a stack, not one engine condition: up to ChaosDotConfig.ailment.maxStacks per type per target per owner
-- (a fourth replaces the weakest), each `rounds` ticks `interval` ms apart worth `share` % of the hit that caused it together.
-- The beat of a target deals the sum of its stacks as ORIGIN_CONDITION damage owned by the player, so everything that reads a
-- condition keeps working (Damage over Time, the spread uniques, Contagion, the combat log, the armour skip). The beat runs on
-- the item module's own clock (addEvent every `interval`); a target that died or a player who left ends it. No jump on death:
-- the spread uniques take the burn on.
local stackBook = {} -- "playerId:key:targetId" -> {list = stacks, pid, cid, ctype}
M.stackBook = stackBook

local function stackBeat(slot)
	local rec = stackBook[slot]
	if not rec then
		return
	end
	local owner, target = Player(rec.pid), Creature(rec.cid)
	if not owner or owner:getHealth() <= 0 or not target or target:getHealth() <= 0 then
		stackBook[slot] = nil
		return
	end
	local sum = ChaosDot.stackStep(rec.list)
	if sum > 0 then
		doTargetCombat(owner, target, rec.ctype, -sum, -sum, CONST_ME_NONE or 0, ORIGIN_CONDITION)
	end
	if #rec.list > 0 and Creature(rec.cid) and Creature(rec.cid):getHealth() > 0 then
		addEvent(stackBeat, ChaosDotConfig.ailment.interval, slot)
	else
		stackBook[slot] = nil
	end
end

local function addDot(target, player, key, hit)
	local d = DOTS[key]
	local ctype = d.ctype and _G[d.ctype]
	if not ctype then
		return
	end
	local a, dc = M.config.ailment, ChaosDotConfig.ailment
	local slot = player:getId() .. ":" .. key .. ":" .. target:getId()
	local rec = stackBook[slot]
	local running = rec ~= nil and #rec.list > 0
	if not rec then
		rec = {list = {}, pid = player:getId(), cid = target:getId(), ctype = ctype}
		stackBook[slot] = rec
	end
	ChaosDot.stackAdd(rec.list, ChaosDot.ailmentTick(hit, a.share, dc.rounds), dc.rounds, dc.maxStacks)
	-- O944: the stacks and their owner, for the debuff icons under the monster's bar (debuff_icons.lua)
	local DI = ChaosDebuffIcons
	if DI and DI.markCreature and DI.kindOfCombat and DI.state then
		local kind = DI.kindOfCombat(DI.state.cfg, _G, ctype)
		if kind then
			DI.markCreature(target:getId(), kind, dc.rounds * dc.interval, player:getId(), #rec.list)
		end
	end
	if not running then
		addEvent(stackBeat, dc.interval, slot)
	end
	packFx(target:getPosition(), d.use, _G[d.effect])
end

local function chill(target)
	if not CONDITION_PARALYZE or not Condition then
		return
	end
	local a = M.config.ailment
	local c = Condition(CONDITION_PARALYZE)
	c:setParameter(CONDITION_PARAM_TICKS, a.chillMs)
	c:setFormula(-a.chillSlow / 100, 0, -a.chillSlow / 100, 0)
	target:addCondition(c)
	packFx(target:getPosition(), "item_chill", CONST_ME_ICEATTACK or CONST_ME_ICEAREA or 43)
	if ChaosPack29Vfx then -- pair 29 (switch off: nothing): the frozen aura while the chill lasts
		pcall(ChaosPack29Vfx.hold, target, "frozen", a.chillMs)
	end
end

-- life and mana leech (lifeleech ... in tenths of a percent): the share of the damage a hit of yours dealt, healed at once. The
-- weapon's own modifier ("w") counts the hits of weapon attacks only (melee, ranged, wand), the other every hit. Damage over
-- time never reaches this (the caller). Together they give back at most config.leech.maxPct of the maximum per second
-- (M.leechLimit); the part of a point a hit cannot give is carried over to the next one (M.leechGain).
local leechState = {} -- player id -> {lifeFrac, manaFrac, life = {t0, got}, mana = {t0, got}}
local function leech(player, creature, totals, hit, origin)
	local weapon = origin == ORIGIN_MELEE or origin == ORIGIN_RANGED or origin == ORIGIN_WAND
	local lifeT = (totals.lifeleech or 0) + (weapon and totals.lifeleechw or 0)
	local manaT = (totals.manaleech or 0) + (weapon and totals.manaleechw or 0)
	-- O875 Inverted Thirst (story_items.lua): the life leech restores mana instead
	if lifeT > 0 and ChaosStoryItems and ChaosStoryItems.leech then
		local okL, l2, m2 = pcall(ChaosStoryItems.leech, player, lifeT, manaT)
		if okL and type(l2) == "number" and type(m2) == "number" then
			lifeT, manaT = l2, m2
		end
	end
	if lifeT <= 0 and manaT <= 0 then
		return
	end
	local id = player:getId()
	local st = leechState[id]
	if not st then
		st = {life = {}, mana = {}}
		leechState[id] = st
	end
	-- only what the target had left counts
	local dealt = math.min(hit, math.max(0, creature:getHealth()))
	if lifeT > 0 and player:getHealth() > 0 then
		local want = M.leechGain(st.life, dealt, lifeT)
		if want > 0 then
			local give = M.leechLimit(st.life, now(), player:getMaxHealth(), want)
			if give > 0 then
				heal(player, give)
			end
		end
	end
	if manaT > 0 then
		local want = M.leechGain(st.mana, dealt, manaT)
		if want > 0 then
			local give = M.leechLimit(st.mana, now(), player:getMaxMana(), want)
			if give > 0 then
				player:addMana(give)
			end
		end
	end
end

local function roll(pct)
	return pct > 0 and math.random(1, 100) <= pct
end

-- after a hit of yours landed: health / mana on hit and the ailment rolls
local function onHit(creature, player, totals, hit, origin)
	leech(player, creature, totals, hit, origin)
	if (totals.lifeonhit or 0) > 0 then
		heal(player, totals.lifeonhit)
	end
	if (totals.manaonhit or 0) > 0 then
		player:addMana(totals.manaonhit)
	end
	if not creature:isMonster() then
		return -- ailments only on monsters
	end
	for key in pairs(DOTS) do
		if roll(totals[key] or 0) then
			addDot(creature, player, key, hit)
		end
	end
	if roll(totals.chillchance or 0) then
		chill(creature)
	end
	if roll(totals.shockchance or 0) then
		shock(creature)
	end
end

-- the keys that need the hit event on the target (any of them > 0)
local OFFENCE = {"bossdamage", "execute", "dot", "lifeonhit", "manaonhit", "bleedchance",
	"ignitechance", "poisonchance", "chillchance", "shockchance", "lifeleech", "lifeleechw", "manaleech", "manaleechw"}
local function offensive(totals)
	if not totals then
		return false
	end
	for _, k in ipairs(OFFENCE) do
		if (totals[k] or 0) > 0 then
			return true
		end
	end
	return ChaosVeiled ~= nil and ChaosVeiled.offensive(totals) -- the veiled damage hooks
end

-- O474: one predicate for "a damage over time tick" (dot_core.lua): an engine condition tick or a scripted tick of a dot spell
local function isDotTick(origin, attacker, creature)
	if ChaosDot then
		return ChaosDot.isTick(origin, attacker, creature)
	end
	return origin == ORIGIN_CONDITION
end

-- your hits on a monster (and shocked monsters' hits from anyone)
local dealt = CreatureEvent("ChaosItemModsDealt")
function dealt.onHealthChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	if guard or primaryType == COMBAT_HEALING then
		return primaryDamage, primaryType, secondaryDamage, secondaryType
	end
	local p = playerOf(attacker)
	local totals = p and cache[p:getId()]
	local tick = p ~= nil and isDotTick(origin, p, creature)
	if totals then
		local pct = totals.bossdamage or 0
		if pct > 0 and isElite(creature) then
			primaryDamage = M.scale(primaryDamage, pct)
			secondaryDamage = M.scale(secondaryDamage, pct)
		end
		if tick and (totals.dot or 0) > 0 then
			primaryDamage = M.scale(primaryDamage, totals.dot)
			secondaryDamage = M.scale(secondaryDamage, totals.dot)
		end
		-- veiled hooks (chaos_veiled.lua): Veilpiercer on healthy monsters, Last Ember while you are low
		local vp = ChaosVeiled and creature:isMonster() and ChaosVeiled.dealtPct(totals, {targetHp = creature:getHealth(),
			targetMax = creature:getMaxHealth(), ownHp = p:getHealth(), ownMax = p:getMaxHealth()}) or 0
		if vp > 0 then
			primaryDamage = M.scale(primaryDamage, vp)
			secondaryDamage = M.scale(secondaryDamage, vp)
		end
	end
	if p and creature:isMonster() and isShocked(creature) then
		local s = M.config.ailment.shockPct
		primaryDamage = M.scale(primaryDamage, s)
		secondaryDamage = M.scale(secondaryDamage, s)
	end
	-- a legendary power's own hit (item_powers.lua strike, ChaosPowers.depth > 0) executes nothing and rolls no on-hit:
	-- Smoldering Aura's ticks on six monsters had rolled the ailments, life / mana on hit and Execute every 3 s
	local powerHit = ChaosPowers ~= nil and (ChaosPowers.depth or 0) > 0
	if totals and creature:isMonster() and not powerHit then
		local hit = math.abs(primaryDamage) + math.abs(secondaryDamage)
		if (totals.execute or 0) > 0 and M.executes(creature:getHealth(), creature:getMaxHealth(), hit, totals.execute)
				and not executeProof(creature) then
			primaryDamage = creature:getHealth()
			packFx(creature:getPosition(), "item_execute", CONST_ME_MORTAREA or 18)
		end
		if hit > 0 and not tick and p == attacker then
			onHit(creature, p, totals, hit, origin)
		end
	end
	return primaryDamage, primaryType, secondaryDamage, secondaryType
end
dealt:register()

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
	if creature and target and target:isMonster() and not eventKnown(target, "ChaosItemModsDealt") then
		local p = playerOf(creature)
		if p and offensive(cache[p:getId()]) then
			registerOnce(target, "ChaosItemModsDealt")
		end
	end
	return RETURNVALUE_NOERROR
end
targetCb:register()

-- hits taken (dodge, block, damage from monsters, reflect, thorns) and heals received (the healer's Healing Done)
local taken = CreatureEvent("ChaosItemModsTaken")
function taken.onHealthChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	if guard then
		return primaryDamage, primaryType, secondaryDamage, secondaryType
	end
	if primaryType == COMBAT_HEALING then
		local healer = playerOf(attacker)
		local pct = healer and M.playerBonus(healer, "healing") or 0
		if pct > 0 then
			primaryDamage = M.scale(primaryDamage, pct)
		end
		return primaryDamage, primaryType, secondaryDamage, secondaryType
	end
	if not attacker or attacker == creature then
		return primaryDamage, primaryType, secondaryDamage, secondaryType
	end
	local totals = cache[creature:getId()]
	if not totals then
		return primaryDamage, primaryType, secondaryDamage, secondaryType
	end
	-- O464: dodge and block are the player defence layer's (avoidance of attack hits); these rolls stay for the switch off
	local layer = ChaosPlayerDefence and ChaosPlayerDefence.active()
	if not layer and (totals.dodge or 0) > 0 and math.random(1, 100) <= totals.dodge then
		creature:getPosition():sendMagicEffect(CONST_ME_BLOCKHIT)
		if M.onAvoid then
			M.onAvoid(creature, attacker, "dodge", math.abs(primaryDamage) + math.abs(secondaryDamage)) -- Glacial Ward (item_powers.lua), sets
		end
		return 0, primaryType, 0, secondaryType
	end
	-- block: physical hits of a weapon or a claw (melee and ranged attacks), all of it
	if not layer and (totals.block or 0) > 0 and primaryType == COMBAT_PHYSICALDAMAGE
			and (origin == ORIGIN_MELEE or origin == ORIGIN_RANGED) and math.random(1, 100) <= totals.block then
		creature:getPosition():sendMagicEffect(CONST_ME_BLOCKHIT)
		if M.onAvoid then
			M.onAvoid(creature, attacker, "block", math.abs(primaryDamage) + math.abs(secondaryDamage))
		end
		return 0, primaryType, 0, secondaryType
	end
	if (totals.monsterreduction or 0) > 0 and attacker:isMonster() then
		primaryDamage = M.scale(primaryDamage, -totals.monsterreduction)
		secondaryDamage = M.scale(secondaryDamage, -totals.monsterreduction)
	end
	-- veiled hooks (chaos_veiled.lua): Gravebound while low, Hexbreaker against bosses, Ashen Ward against elements
	if ChaosVeiled then
		local mt = attacker:isMonster() and attacker:getType()
		local okB, boss = pcall(function() return mt and mt:isBoss() end)
		local vr = ChaosVeiled.takenPct(totals, {hp = creature:getHealth(), maxHp = creature:getMaxHealth(),
			monster = attacker:isMonster(), boss = okB and boss == true, elemental = primaryType ~= COMBAT_PHYSICALDAMAGE
			and not NOT_ELEMENTAL[primaryType]})
		if vr > 0 then
			primaryDamage = M.scale(primaryDamage, -vr)
			secondaryDamage = M.scale(secondaryDamage, -vr)
		end
	end
	local attackerId = attacker:getId()
	local back = 0
	if (totals.reflect or 0) > 0 then
		local landed = math.min(math.abs(primaryDamage) + math.abs(secondaryDamage), creature:getHealth()
			+ (creature.getEnergyShield and creature:getEnergyShield() or 0)) -- a hit on the energy shield counts
		back = back + M.reflected(landed, totals.reflect)
	end
	if (totals.thorns or 0) > 0 and origin == ORIGIN_MELEE then
		back = back + totals.thorns
	end
	if back > 0 then
		guard = true
		doTargetCombatHealth(creature:getId(), attackerId, COMBAT_PHYSICALDAMAGE, -back, -back, CONST_ME_NONE)
		guard = false
	end
	return primaryDamage, primaryType, secondaryDamage, secondaryType
end
taken:register()

-- ---------------------------------------------------------------- kills
local killed = {} -- monster id -> true (onKill may run for more than one killer)
local kill = CreatureEvent("ChaosItemModsKill")
function kill.onKill(player, target)
	if not target or not target:isMonster() or target:getMaster() then
		return true
	end
	local totals = cache[player:getId()]
	if not totals then
		return true
	end
	local key = player:getId() .. ":" .. target:getId()
	if killed[key] then
		return true
	end
	killed[key] = true
	addEvent(function() killed[key] = nil end, 2000)
	if (totals.lifeonkill or 0) > 0 then
		heal(player, totals.lifeonkill)
	end
	if (totals.manaonkill or 0) > 0 then
		player:addMana(totals.manaonkill)
	end
	if ChaosVeiled and ((totals.veil_bloodharvest or 0) > 0 or (totals.veil_soulharvest or 0) > 0) then -- chaos_veiled.lua
		local h, mp = ChaosVeiled.killRestore(totals, player:getMaxHealth(), player:getMaxMana())
		if h > 0 then
			heal(player, h)
		end
		if mp > 0 then
			player:addMana(mp)
		end
	end
	return true
end
kill:register()

-- ---------------------------------------------------------------- experience and gold
local xpCb = EventCallback
xpCb.onGainExperience = function(self, source, exp, rawExp)
	local pct = M.playerBonus(self, "experience")
	if pct > 0 and source then
		return M.experience(exp, pct)
	end
	return exp
end
xpCb:register(1)

local COINS = {{2160, 10000}, {2152, 100}, {2148, 1}} -- crystal, platinum, gold coin
local goldCb = EventCallback
goldCb.onDropLoot = function(self, corpse)
	local owner = corpse and Player(corpse:getCorpseOwner())
	local pct = owner and M.playerBonus(owner, "goldfind") or 0
	if pct <= 0 then
		return
	end
	local value = 0
	for slot = 0, corpse:getSize() - 1 do
		local item = corpse:getItem(slot)
		if item then
			for _, coin in ipairs(COINS) do
				if item:getId() == coin[1] then
					value = value + item:getCount() * coin[2]
				end
			end
		end
	end
	local exact = value * pct / 100
	local extra = math.floor(exact)
	if math.random() < exact - extra then
		extra = extra + 1
	end
	for _, coin in ipairs(COINS) do
		local n = math.floor(extra / coin[2])
		extra = extra - n * coin[2]
		while n > 0 do
			local stack = math.min(n, 100)
			corpse:addItem(coin[1], stack)
			n = n - stack
		end
	end
end
-- after the stock loot (0) and the Chaos loot layer (1), before autoloot (3), so autoloot picks the extra coins up
goldCb:register(2)

-- ---------------------------------------------------------------- drops
-- The engine rolls the rarity of a corpse's items in Monster::dropLoot AFTER every Lua onDropLoot callback. loot.lua
-- forges every gear drop with a rarity itself (ChaosCrafting.forgeDrop: item level, tiers, prefixes and suffixes) and
-- keeps the rarity as text meanwhile, which the engine's pass skips (ChaosCrafting.shield). Right after the engine is
-- done, this gives those rarities back as numbers (and sends the items again, so open corpses show the frames).
local PENDING = "chaos_mods_pending"
function M.afterDrop(corpse)
	local ok = pcall(function() corpse:setCustomAttribute(PENDING, 1) end)
	if ok then
		local pos = corpse:getPosition()
		addEvent(M.fixCorpses, 0, {x = pos.x, y = pos.y, z = pos.z})
	end
end

function M.fixCorpses(pos)
	local tile = Tile(Position(pos.x, pos.y, pos.z))
	for _, corpse in ipairs(tile and tile:getItems() or {}) do
		if corpse:isContainer() and corpse:getCustomAttribute(PENDING) then
			corpse:removeCustomAttribute(PENDING)
			for _, item in ipairs(corpse:getItems(true)) do
				if ChaosCrafting.unshield(item) then
					M.sendUpdate(item)
				end
			end
		end
	end
end

-- ---------------------------------------------------------------- login / level / logout
local login = CreatureEvent("ChaosItemModsLogin")
function login.onLogin(player)
	player:registerEvent("ChaosItemModsTaken")
	player:registerEvent("ChaosItemModsKill")
	player:registerEvent("ChaosItemModsAdvance")
	player:registerEvent("ChaosItemModsLogout")
	M.refresh(player, true)
	return true
end
login:register()

-- the movement speed share follows the base speed, which grows with every level
local advance = CreatureEvent("ChaosItemModsAdvance")
function advance.onAdvance(player, skill, oldLevel, newLevel)
	if skill == SKILL_LEVEL and applied[player:getId()] then
		applySpeed(player, applied[player:getId()], cache[player:getId()] or {})
	end
	return true
end
advance:register()

local logout = CreatureEvent("ChaosItemModsLogout")
function logout.onLogout(player)
	applied[player:getId()] = nil
	cache[player:getId()] = nil
	leechState[player:getId()] = nil
	regenFrac[player:getId()] = nil
	if ChaosGems and ChaosGems.forget then
		ChaosGems.forget(player)
	end
	return true
end
logout:register()
