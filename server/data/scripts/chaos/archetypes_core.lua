-- archetypes_core.lua: the pure rules of the build archetype keystones (ChaosArchetypesCore). No engine calls: plain
-- numbers and tables in, numbers and tables out, so server/tests/archetypes_test.lua covers every rule.
-- Numbers: archetypes_config.lua. Engine glue: archetypes.lua. Design and builds: docs/BUILDS.md.
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.

ChaosArchetypesConfig = ChaosArchetypesConfig or dofile("data/scripts/chaos/archetypes_config.lua")

if not ChaosRound4 then
	dofile("data/scripts/chaos/round4_keystones_core.lua") -- Momentum, Attunement, Open Wounds (O450)
end

ChaosArchetypesCore = ChaosArchetypesCore or {}
local A = ChaosArchetypesCore
A.cfg = ChaosArchetypesConfig
local function cfg()
	return A.cfg
end

-- the flags in the order of the nodes (also the order of the client's names)
A.FLAGS = {}
for _, n in ipairs(ChaosArchetypesConfig.nodes) do
	A.FLAGS[#A.FLAGS + 1] = n.flag
end
-- the round 4 keystones (O450) are new nodes, not converted leaves: their flags follow the 24 of the rounds 1 to 3
for _, n in ipairs(ChaosRound4Config.nodes) do
	A.FLAGS[#A.FLAGS + 1] = n.flag
end

-- ------------------------------------------------------------------------------------------------ small helpers
-- scale a damage value keeping its sign, rounding toward zero
function A.scale(v, m)
	local a = math.floor(math.abs((v or 0) * m) + 1e-6)
	return (v or 0) < 0 and -a or a
end

-- tiles between two positions (king moves); other floors are out of reach
function A.distance(a, b)
	if a.z ~= b.z then
		return math.huge
	end
	return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y))
end

-- the archetype flags a bonus table holds: {flag = true}
function A.flagsOf(bonuses)
	local out, any = {}, false
	for _, flag in ipairs(A.FLAGS) do
		if bonuses and (bonuses[flag] or 0) > 0 then
			out[flag] = true
			any = true
		end
	end
	return out, any
end

-- may class `classKey` take the keystone `flag` (nil list = every class)
function A.classMay(flag, classKey)
	local list = cfg().classes[flag]
	if not list then
		return true
	end
	for _, k in ipairs(list) do
		if k == classKey then
			return true
		end
	end
	return false
end

-- candidates {id, pos} within radius of center, not in `exclude`, nearest first (ties: lowest id), at most max
function A.pickNear(candidates, center, radius, exclude, max)
	local list = {}
	for _, c in ipairs(candidates or {}) do
		local d = A.distance(c.pos, center)
		if d <= radius and not (exclude and exclude[c.id]) then
			list[#list + 1] = {id = c.id, pos = c.pos, d = d}
		end
	end
	table.sort(list, function(a, b)
		if a.d ~= b.d then
			return a.d < b.d
		end
		return a.id < b.id
	end)
	for i = #list, (max or #list) + 1, -1 do
		list[i] = nil
	end
	return list
end

-- ------------------------------------------------------------------------------------------------ prices (own damage)
-- The multiplier of an own hit. ctx = {origin = "melee" | "ranged" | "spell" | "condition" | "other", bow = bool
-- (a bow / crossbow hit), critical = bool, source = nil | "pyre" | "relic" | "effigy" | ... (a hit of an archetype
-- itself: the prices of that archetype do not apply to it), snare = bool (a snare's hit, snares_config.lua storage.hit)}.
-- Type-dependent prices: typeFactor.

-- the configs of the second round's keystones (their numbers live with their systems)
function A.snaresConfig()
	ChaosSnaresConfig = ChaosSnaresConfig or dofile("data/scripts/chaos/snares_config.lua")
	return ChaosSnaresConfig
end

function A.vigilsConfig()
	ChaosVigilsConfig = ChaosVigilsConfig or dofile("data/scripts/chaos/vigils_config.lua")
	return ChaosVigilsConfig
end
function A.hitFactor(flags, ctx)
	local m = 1
	local c = cfg()
	if flags.arPyreOath and ctx.source ~= "pyre" then
		m = m * c.arPyreOath.ownDamage
	end
	if flags.arThornbound and ctx.source ~= "reflect" then
		m = m * c.arThornbound.ownDamage
	end
	if flags.arReliquary and ctx.source ~= "relic" then
		m = m * c.arReliquary.ownDamage
	end
	-- Covenant of Vigils: every hit of yours (vigils_config.lua keystone.ownDamage)
	if flags.arVigils then
		m = m * A.vigilsConfig().keystone.ownDamage
	end
	-- Snarewright's Creed: every hit that is not a snare's (and not damage over time) (snares_config.lua keystone)
	if flags.arSnarewright and not ctx.snare and ctx.origin ~= "condition" then
		m = m * A.snaresConfig().keystone.otherDamage
	end
	if not ctx.source then
		local weapon = ctx.origin == "melee" or ctx.origin == "ranged"
		if flags.arContagion and weapon then
			m = m * c.arContagion.weaponDamage
		end
		if flags.arCascade and not ctx.critical and ctx.origin ~= "condition" then
			m = m * c.arCascade.nonCrit
		end
		if flags.arStormstring and ctx.origin == "ranged" and ctx.bow then
			m = m * c.arStormstring.mainDamage
		end
		if flags.arEffigy and ctx.origin == "spell" then
			m = m * c.arEffigy.ownSpell
		end
		-- the third round: Warrior line
		if flags.arExecutioner and (ctx.origin == "melee" or ctx.origin == "spell") and (ctx.targetFraction or 0) > c.arExecutioner.priceAbove then
			m = m * c.arExecutioner.price
		end
		if flags.arRampage then
			m = m * A.rampageDealt(ctx.rampage)
		end
		-- the fourth round (O450): Momentum's gain on a direct hit (ctx.momentum, the factor the glue read of the speed) and
		-- Open Wounds' price on a fist or one-handed melee hit (ctx.woundHit)
		if flags.arMomentum and ctx.momentum and ctx.origin ~= "condition" then
			m = m * ctx.momentum
		end
		if flags.arOpenWounds and ctx.woundHit then
			m = m * ChaosRound4.openWoundsPrice()
		end
		-- the Ranger line: ctx.distWeapon = a bow, crossbow or thrown weapon hit (not a wand)
		if ctx.distWeapon and ctx.origin == "ranged" then
			if flags.arLongshot then
				m = m * A.longshotFactor(ctx.distance)
			end
			if flags.arBarbed then
				m = m * c.arBarbed.mainDamage
			end
			if flags.arOpeningShot then
				m = m * (ctx.full and (1 + c.arOpeningShot.bonus) or c.arOpeningShot.price)
			end
			if flags.arHobble then
				m = m * (ctx.hobbled and (1 + c.arHobble.bonus) or c.arHobble.price)
			end
		end
	end
	return m
end

-- the multiplier of one damage half of type `ctype` ("fire", "ice", "energy", "holy", "physical", ...)
function A.typeFactor(flags, ctype, ctx)
	local m = 1
	local c = cfg()
	if flags.arWinterLattice and (ctype == "fire" or ctype == "energy") then
		m = m * c.arWinterLattice.otherElements
	end
	if flags.arCinderSigil and ctype ~= "fire" and ctype ~= "holy" and not (ctx and ctx.source == "sigil") then
		m = m * c.arCinderSigil.otherDamage
	end
	-- Attunement (O450): ctx.attuned = the element the tree favours (nil: none)
	if flags.arAttunement and ctx and ctx.attuned then
		m = m * ChaosRound4.attunementFactor(ctype, ctx.attuned)
	end
	return m
end

-- ------------------------------------------------------------------------------------------------ Pyre Oath
-- the aura's fire damage per enemy and tick (before tree bonuses: it is dealt like a spell)
function A.pyreAura(maxHealth, unique)
	local p = cfg().arPyreOath
	return math.floor((maxHealth or 0) * p.auraShare * (1 + (unique and p.uniqueAura or 0)))
end

-- the self burn of a tick: never lethal. `taken` (optional, default 1) is what the player's defence layer makes of a fire hit
-- (1 - fire resistance / 100: the level penalty of player_defence_config.lua takes the resistance below 0, so a level 600
-- character takes 1.6 x; seen in a client 2026-11-25, V8: the cap of health - 1 was put on the hit BEFORE that factor and a
-- Pyre Oath holder low on health died of their own burn). The hit after the factor stays at health + shield - 1 at most.
function A.pyreBurn(maxHealth, health, shield, taken)
	local p = cfg().arPyreOath
	local burn = math.floor((maxHealth or 0) * p.selfBurn)
	local room = (health or 0) + (shield or 0) - 1
	taken = tonumber(taken) or 1
	if taken > 1 then
		room = math.floor(room / taken)
	end
	return math.max(0, math.min(burn, room))
end

function A.pyreRegen(maxHealth)
	return math.floor((maxHealth or 0) * cfg().arPyreOath.regen)
end

-- the aura burns while out of a protection zone and in a fight or with an enemy in reach
function A.pyreActive(inPz, inFight, enemyNear)
	return not inPz and (inFight == true or enemyNear == true)
end

-- Pyre Oath on the client (O518). The client draws the ember ring under every holder and the burn on the monsters the aura
-- struck (client game_chestaura, extended opcode ChaosOpcodes.templarAura = 118, the actions "pyre" and "burn"); the server
-- sends no map effect for it. Pure rules, run by the glue in archetypes.lua:
--   pyre: data {p = [{i = creature id, r = radius}]}, the whole list a viewer sees, only when it changed (empty clears)
--   burn: data {b = [monster id]}, the monsters struck by one tick, to the players who can see the holder
-- holders = list of {id, pos, radius}; viewer = {id, pos}; view = cfg().arPyreOath.look.
function A.pyreRingList(viewer, holders, view)
	local out = {}
	local vp = viewer.pos
	for _, h in ipairs(holders) do
		local p = h.pos
		if p and vp and p.z == vp.z and math.abs(p.x - vp.x) <= view.viewX and math.abs(p.y - vp.y) <= view.viewY then
			out[#out + 1] = {i = h.id, r = h.radius}
		end
	end
	table.sort(out, function(a, b) return a.i < b.i end)
	while #out > view.maxRings do
		out[#out] = nil
	end
	return out
end

function A.pyreRingKey(list)
	local parts = {}
	for i, e in ipairs(list) do
		parts[i] = e.i .. ":" .. e.r
	end
	return table.concat(parts, ",")
end

-- what to send to a viewer: nil when nothing changed since sent[viewerId], else the list (empty = clear). Updates sent.
function A.pyreRingDecide(sent, viewerId, list)
	local key = A.pyreRingKey(list)
	local had = sent[viewerId]
	if key == "" then
		if had == nil then
			return nil
		end
		sent[viewerId] = nil
		return {}
	end
	if had == key then
		return nil
	end
	sent[viewerId] = key
	return list
end

function A.pyreRingPrune(sent, online)
	for id in pairs(sent) do
		if not online[id] then
			sent[id] = nil
		end
	end
end

-- the monster ids of a tick as the burn message carries them: sorted, no repeats, at most `max`
function A.pyreBurnIds(struck, max)
	local seen, out = {}, {}
	for _, e in ipairs(struck) do
		if e.id and not seen[e.id] then
			seen[e.id] = true
			out[#out + 1] = e.id
		end
	end
	table.sort(out)
	while #out > max do
		out[#out] = nil
	end
	return out
end

-- ------------------------------------------------------------------------------------------------ Sanguine Covenant
-- state = {start, sum, frac}: the leech of the last second and the fraction of a health point carried to the next hit.
-- Returns the health to give for a hit that did `amount` damage at `now`.
-- Fix (2026-10, owner item C2: the Sanguine Covenant leech "does not work"): the share was floored per hit, so every hit
-- under 20 damage (5%) gave 0 and an early character never saw a heal; the fraction is carried now. A hit that did no
-- damage (0, nil, not a number) gives nothing and touches no state.
function A.leech(state, now, amount, maxHealth, unique)
	amount = tonumber(amount) or 0
	if amount == 0 or amount ~= amount then
		return 0
	end
	local s = cfg().arSanguine
	local share = s.share + (unique and s.uniqueShare or 0)
	local cap = math.floor((maxHealth or 0) * (s.capPerSecond + (unique and s.uniqueCap or 0)))
	if not state.start or now - state.start >= 1000 then
		state.start, state.sum = now, 0
	end
	local want = math.abs(amount) * share + (state.frac or 0)
	local whole = math.floor(want + 1e-9)
	local give = math.max(0, math.min(whole, cap - state.sum))
	state.sum = state.sum + give
	state.frac = (give == whole) and math.max(0, want - whole) or 0 -- the cap eats the rest
	return give
end

-- The damage that really landed: the health the target lost, at most the hit. The hit event sees the damage before the
-- later events (a boss ward that is immune, a shield, an absorb) change it, and a hit can be larger than what was left
-- (overkill), so the leech reads the target's health after the hit. Nothing lost (immune target, zero damage, a target
-- that was healed meanwhile) is 0: no heal and no division.
function A.landed(amount, healthBefore, healthAfter)
	amount, healthBefore, healthAfter = tonumber(amount) or 0, tonumber(healthBefore) or 0, tonumber(healthAfter) or 0
	local lost = healthBefore - healthAfter
	if lost <= 0 or amount <= 0 then
		return 0
	end
	return math.min(math.abs(amount), lost)
end

function A.healingTaken(value)
	return A.scale(value, cfg().arSanguine.healingTaken)
end

-- ------------------------------------------------------------------------------------------------ Thornbound Oath
-- the reflected damage of a hit. t = {landed, itemReflect (percent of the items), ownMaxHealth, ownLevel, unique,
-- pvp = bool, targetMaxHealth (players), boss = bool, bossState = {start, sum} (per boss), now}
function A.reflect(t)
	local r = cfg().arThornbound
	local share = r.share + (t.unique and r.uniqueShare or 0) + (t.itemReflect or 0) / 100
	local amount = math.floor(math.abs(t.landed or 0) * share)
	amount = math.min(amount, math.floor((t.ownMaxHealth or 0) * r.ownCap))
	if t.pvp then
		amount = math.floor(amount * r.pvpScale)
		amount = math.min(amount, math.floor((t.targetMaxHealth or 0) * r.pvpCap))
	end
	if t.boss then
		amount = math.floor(amount * r.bossScale)
		local s = t.bossState
		if s then
			if not s.start or t.now - s.start >= 1000 then
				s.start, s.sum = t.now, 0
			end
			local cap = math.floor((t.ownLevel or 0) * r.bossPerLevel)
			amount = math.max(0, math.min(amount, cap - s.sum))
			s.sum = s.sum + amount
		end
	end
	return math.max(0, amount)
end

-- ------------------------------------------------------------------------------------------------ Open Hand Creed
-- the engine's maximum weapon damage (Weapons::getMaxWeaponDamage), as monk_chi_core.lua
function A.maxWeaponDamage(level, skill, attack, attackFactor)
	attackFactor = attackFactor or 1
	return math.floor((level or 0) / 5) + ((((skill or 0) / 4) + 1) * ((attack or 0) / 3) * 1.03) / attackFactor
end

-- O472: times the weapon growth a(level) of the Monk's fist (ChaosMonk.weaponGrowth): an empty hand grows with the level like a weapon
function A.fistAttack(level)
	local o = cfg().arOpenHand
	if not rawget(_G, "ChaosMonk") then
		dofile("data/scripts/chaos/monk_chi_core.lua")
	end
	return math.min(o.attackMax, o.attackBase + (level or 0) * o.attackPerLevel) * ChaosMonk.weaponGrowth(level)
end

-- the factor an engine fist hit is scaled by. keystone / unique: what the player has; nil when neither
function A.openHandFactor(level, fistSkill, bestSkill, attackFactor, keystone, unique)
	local o = cfg().arOpenHand
	local m
	if keystone then
		m = o.damage * (unique and (1 + o.uniqueBonus) or 1)
	elseif unique then
		m = (o.uniqueBase or o.damage) * o.uniqueEnable
	else
		return nil
	end
	local engine = A.maxWeaponDamage(level, fistSkill, o.engineAttack, attackFactor)
	if engine <= 0 then
		return 1
	end
	return A.maxWeaponDamage(level, math.max(fistSkill or 0, bestSkill or 0), A.fistAttack(level), attackFactor) * m / engine
end

-- O505 (engine patch 0091, Player:setFistAttack): what an engine that has it is told to roll an Open Hand fist with: the attack value of
-- A.fistAttack and the multiplier that makes the engine's maximum (its own fist skill, the attack set here) the maximum A.openHandFactor
-- wants (the better of the fist and the best melee skill, the keystone's and the unique's damage). nil when neither applies
function A.openHandPush(level, fistSkill, bestSkill, attackFactor, keystone, unique)
	local f = A.openHandFactor(level, fistSkill, bestSkill, attackFactor, keystone, unique)
	if not f then
		return nil
	end
	local o = cfg().arOpenHand
	local attack = A.fistAttack(level)
	local rolled = A.maxWeaponDamage(level, fistSkill, attack, attackFactor)
	local engine = A.maxWeaponDamage(level, fistSkill, o.engineAttack, attackFactor)
	if rolled <= 0 or engine <= 0 then
		return nil
	end
	-- openHandFactor = want / engine(attack 7); the engine will roll `rolled` x mult, so mult = want / rolled = factor x engine / rolled
	return attack, f * engine / rolled
end

-- the attack an empty hand gives the spells that read the weapon's attack (ChaosSpell.meleeAttack: the Thief line's
-- strikes, the Templar line's), nil when neither the keystone nor the unique applies
function A.openHandAttack(level, keystone, unique)
	local o = cfg().arOpenHand
	if keystone then
		return A.fistAttack(level) * o.damage * (unique and (1 + o.uniqueBonus) or 1)
	elseif unique then
		return A.fistAttack(level) * (o.uniqueBase or o.damage) * o.uniqueEnable
	end
	return nil
end

-- ------------------------------------------------------------------------------------------------ the flag storage
-- the storage value of a flag set (a bit per flag, in the order of A.FLAGS)
function A.mask(flags)
	local v = 0
	for i, f in ipairs(A.FLAGS) do
		if flags and flags[f] then
			v = v + 2 ^ (i - 1)
		end
	end
	return math.floor(v)
end

function A.maskHas(mask, flag)
	for i, f in ipairs(A.FLAGS) do
		if f == flag then
			return (mask or 0) > 0 and math.floor(mask / 2 ^ (i - 1)) % 2 == 1
		end
	end
	return false
end

-- for the spells' Lua state (no ChaosPassiveCache there): Open Hand's attack of an empty hand, or nil. Reads the flag
-- storage and the worn Knuckles of the Unbound (a copy that carries chaos_unique).
function A.spellOpenHandAttack(player)
	if not player or not player.getStorageValue then
		return nil
	end
	local keystone = A.maskHas(player:getStorageValue(cfg().storage), "arOpenHand")
	local voc = player.getVocation and player:getVocation()
	local vid = voc and voc.getId and voc:getId()
	for _, v in ipairs(cfg().arOpenHand.noStrikeVocations or {}) do
		if vid == v then
			return nil
		end
	end
	local unique = false
	for id, key in pairs(cfg().uniques) do
		if key == "openHand" then
			for _, slot in ipairs({CONST_SLOT_RING}) do
				local item = slot and player:getSlotItem(slot)
				if item and item:getId() == id then
					local ok, mark = pcall(item.getCustomAttribute, item, "chaos_unique")
					unique = unique or (ok and mark ~= nil and mark ~= 0 and not (ChaosIdentify and ChaosIdentify.is(item)))
				end
			end
		end
	end
	return A.openHandAttack(player:getLevel(), keystone, unique)
end

-- the archetype flags of a storage mask (the spells' Lua state reads the keystones this way)
function A.flagsOfMask(mask)
	local out = {}
	for _, f in ipairs(A.FLAGS) do
		if A.maskHas(mask, f) then
			out[f] = true
		end
	end
	return out
end

-- the archetype uniques a player wears: {key = true} (copies that carry chaos_unique; for the spells' Lua state, which
-- has no archetypes.lua)
local WORN_SLOTS = {"CONST_SLOT_HEAD", "CONST_SLOT_NECKLACE", "CONST_SLOT_ARMOR", "CONST_SLOT_RIGHT", "CONST_SLOT_LEFT",
	"CONST_SLOT_LEGS", "CONST_SLOT_FEET", "CONST_SLOT_RING", "CONST_SLOT_BADGE"}
function A.wornUniques(player)
	local out = {}
	if not player or not player.getSlotItem then
		return out
	end
	for _, name in ipairs(WORN_SLOTS) do
		local slot = _G[name]
		local item = slot and player:getSlotItem(slot)
		local key = item and cfg().uniques[item:getId()]
		if key then
			local ok, mark = pcall(item.getCustomAttribute, item, "chaos_unique")
			if ok and mark ~= nil and mark ~= 0 and not (ChaosIdentify and ChaosIdentify.is(item)) then -- O1176
				out[key] = true
			end
		end
	end
	return out
end

-- ------------------------------------------------------------------------------------------------ chain reactions
-- One queue for every spread (poison, burn, shatter): at most chain.perTick a tick, chain.perChain per chain id,
-- chain.queueMax waiting. queue = {items = {}, perChain = {}}.
function A.newQueue()
	return {items = {}, perChain = {}}
end

-- returns true when the item was queued (false: the queue is full or the chain spent its budget)
function A.enqueue(queue, item)
	local c = cfg().chain
	if #queue.items >= c.queueMax then
		return false
	end
	local key = item.chain or 0
	local used = queue.perChain[key] or 0
	if used >= c.perChain then
		return false
	end
	queue.perChain[key] = used + 1
	queue.items[#queue.items + 1] = item
	return true
end

-- the items to run this tick (oldest first), removed from the queue
function A.drain(queue, n)
	n = n or cfg().chain.perTick
	local out = {}
	while #out < n and #queue.items > 0 do
		out[#out + 1] = table.remove(queue.items, 1)
	end
	return out
end

-- forget the chain budgets of chains with nothing queued (called now and then)
function A.forgetChains(queue)
	local live = {}
	for _, item in ipairs(queue.items) do
		live[item.chain or 0] = true
	end
	for key in pairs(queue.perChain) do
		if not live[key] then
			queue.perChain[key] = nil
		end
	end
end

-- ------------------------------------------------------------------------------------------------ Contagion Rite
-- record = {owner, tick, at, gen, chain}: the last poison tick of an owner on a monster. Returns the spread
-- {owner, tick, ticks, gen, chain, targets, radius} for a death at `now`, or nil.
function A.contagionSpread(record, now, unique)
	local c = cfg().arContagion
	if not record or now - (record.at or 0) > c.recentMs then
		return nil
	end
	local maxGen = c.maxGenerations + (unique and c.uniqueGenerations or 0)
	local gen = (record.gen or 0) + 1
	if gen > maxGen then
		return nil
	end
	local tick = math.max(1, math.floor(math.abs(record.tick or 0) * c.share))
	return {owner = record.owner, tick = tick, ticks = c.ticks, tickMs = c.tickMs, gen = gen, chain = record.chain,
		targets = c.targets + (unique and c.uniqueTargets or 0), radius = c.radius}
end

-- ------------------------------------------------------------------------------------------------ Cascade Edge
function A.cascadeAmount(critHit, unique)
	local c = cfg().arCascade
	return math.floor(math.abs(critHit or 0) * (c.share + (unique and c.uniqueShare or 0)))
end

function A.cascadeIcd(unique)
	local c = cfg().arCascade
	return c.icdMs - (unique and c.uniqueIcdMs or 0)
end

-- the strongest element of the tree bonuses (incrementFire ...), "energy" when none
local ELEMENT_KEYS = {{"fire", "incrementFire"}, {"ice", "incrementIce"}, {"energy", "incrementEnergy"},
	{"earth", "incrementEarth"}, {"death", "incrementDeath"}, {"holy", "incrementHoly"}}
function A.cascadeElement(bonuses)
	local best, value = "energy", 0
	for _, e in ipairs(ELEMENT_KEYS) do
		local v = bonuses and bonuses[e[2]] or 0
		if v > value then
			best, value = e[1], v
		end
	end
	return best
end

-- ------------------------------------------------------------------------------------------------ Stormstring
-- {arcs, share} of a bow hit, or nil
function A.stormArcs(keystone, unique)
	local s = cfg().arStormstring
	if keystone then
		return s.arcs + (unique and s.uniqueArcs or 0), s.share
	elseif unique then
		return s.enableArcs, s.enableShare
	end
	return nil
end

-- ------------------------------------------------------------------------------------------------ Winter's Lattice
function A.shatterAmount(maxHealth, level, unique)
	local w = cfg().arWinterLattice
	local share = w.share + (unique and w.uniqueShare or 0)
	return math.min(math.floor((maxHealth or 0) * share), math.floor((level or 0) * w.perLevel))
end

function A.shatterRadius(unique)
	local w = cfg().arWinterLattice
	return w.radius + (unique and w.uniqueRadius or 0)
end

-- ------------------------------------------------------------------------------------------------ Effigy Covenant
-- a cast: hits = {{id, amount, type}, ...} of one spell cast (the hits of its cast window, archetypes.lua). Returns {count, average, type} when it raises an
-- effigy, else nil (fewer than minTargets)
function A.effigyCast(hits)
	local e = cfg().arEffigy
	if #hits < e.minTargets then
		return nil
	end
	local sum, byType = 0, {}
	for _, h in ipairs(hits) do
		sum = sum + math.abs(h.amount)
		byType[h.type] = (byType[h.type] or 0) + math.abs(h.amount)
	end
	local best, bestV
	for t, v in pairs(byType) do
		if not bestV or v > bestV or (v == bestV and tostring(t) < tostring(best)) then
			best, bestV = t, v
		end
	end
	return {count = #hits, average = math.floor(sum / #hits), type = best}
end

-- the effigies of a player: list (oldest first) of {id, pos, untilTime, nextPulse, cast}. Adds one and returns the
-- ones that must go (over the maximum: the oldest first).
function A.effigyAdd(list, effigy, unique)
	local e = cfg().arEffigy
	list[#list + 1] = effigy
	local gone = {}
	local max = e.max + (unique and e.uniqueMax or 0)
	while #list > max do
		gone[#gone + 1] = table.remove(list, 1)
	end
	return gone
end

-- The keystone's net effect on the spell damage of a pack (2+ targets), as a fraction of the damage without it: the pulses
-- of every standing effigy (max, plus the Idol's) give back share x ownSpell of a cast each (the pulse is a share of the
-- already priced hit) per cast interval, the price takes 1 - ownSpell. castMs: the time between the caster's area casts
-- (default the pulse time: a cast every 2 s); spellShare: the part of the damage that comes from spells (0.96 for the
-- Elementalist's area rotation, 0.88 on one target). One target raises no effigy: A.effigyNetSingle.
function A.effigyNetGain(unique, spellShare, castMs)
	local e = cfg().arEffigy
	local effigies = e.max + (unique and e.uniqueMax or 0)
	local pulses = (castMs or e.pulseMs) / e.pulseMs
	return (spellShare or 1) * (effigies * e.share * e.ownSpell * pulses - (1 - e.ownSpell))
end

-- one target: no effigy (minTargets), only the price
function A.effigyNetSingle(spellShare)
	return -(spellShare or 1) * (1 - cfg().arEffigy.ownSpell)
end

-- the damage of one pulse per enemy
function A.effigyPulse(cast)
	return math.floor((cast and cast.average or 0) * cfg().arEffigy.share)
end

-- ------------------------------------------------------------------------------------------------ Sigil of Cinders
-- the ignite of a fire or holy spell hit: damage per tick, ticks, tick ms
function A.igniteTick(hit)
	local s = cfg().arCinderSigil
	return math.max(1, math.floor(math.abs(hit or 0) * s.igniteShare / s.igniteTicks)), s.igniteTicks, s.igniteTickMs
end

function A.sigilPulse(hit, unique)
	local s = cfg().arCinderSigil
	return math.floor(math.abs(hit or 0) * s.pulseShare * (1 + (unique and s.uniquePulse or 0)))
end

-- a burn spread on death: the record {owner, tick, at, gen, chain} of the last ignite tick, or nil
function A.burnSpread(record, now)
	local s = cfg().arCinderSigil
	if not record or now - (record.at or 0) > s.igniteTickMs * 2 then
		return nil
	end
	local gen = (record.gen or 0) + 1
	if gen > s.spreadGenerations then
		return nil
	end
	return {owner = record.owner, tick = math.max(1, math.floor(math.abs(record.tick or 0))), ticks = s.igniteTicks,
		tickMs = s.igniteTickMs, gen = gen, chain = record.chain, targets = s.spreadTargets, radius = s.spreadRadius}
end

-- ------------------------------------------------------------------------------------------------ Aether Edge
-- hollow: the holder also has Hollow Vessel (the Hollow Palm): the share stays `share`; without it `aloneShare` applies
function A.aetherAmount(shield, unique, hollow)
	local a = cfg().arAetherEdge
	local share = hollow and a.share or (a.aloneShare or a.share)
	return math.floor(math.max(0, shield or 0) * (share + (unique and a.uniqueShare or 0)))
end

function A.aetherHealthPercent()
	return math.floor(cfg().arAetherEdge.maxHealth * 100 + 0.5)
end

-- ------------------------------------------------------------------------------------------------ Reliquary Vow
function A.relicHeal(maxHealth, magicLevel, unique)
	local r = cfg().arReliquary
	return math.floor(((maxHealth or 0) * r.healShare + (magicLevel or 0) * r.healPerMagicLevel)
		* (1 + (unique and r.uniqueBonus or 0)))
end

function A.relicDamage(level, magicLevel, unique)
	local r = cfg().arReliquary
	return math.floor(((level or 0) * r.damagePerLevel + (magicLevel or 0) * r.damagePerMagicLevel)
		* (1 + (unique and r.uniqueBonus or 0)))
end

-- the party damage buff: buffs = {[memberId] = untilTime}; multiplier of a hit by attackerId at now
function A.relicBuff(buffs, attackerId, now)
	local untilTime = buffs and buffs[attackerId]
	if untilTime and untilTime >= now then
		return 1 + cfg().arReliquary.partyDamage
	end
	return 1
end

-- ------------------------------------------------------------------------------------------------ Hollow Vessel
-- the health cut that brings the maximum to arHollowVessel.health: maxHealth = the maximum now (the cut already applied
-- is part of it), applied = that cut. Returns the cut, which is also the health given up.
function A.hollowCut(maxHealth, applied)
	local base = (maxHealth or 0) + (applied or 0)
	return math.max(0, base - cfg().arHollowVessel.health)
end

-- the maximum energy shield: the items' maximum (ChaosEnergyShield.maximum), the health given up, the unique worn
-- aether: the holder also has Aether Edge (the Hollow Palm): the formula is the one it always was. vitality: the tree's health
-- percent; a holder without Aether Edge counts the full health as given up (O452: the cut is taken before the percent, which
-- was lost) and `aloneFromHealth` of it comes back as shield.
function A.hollowShield(itemMax, givenUp, keystone, stillheart, aether, vitality)
	local h = cfg().arHollowVessel
	if not keystone then
		return itemMax or 0
	end
	local more = h.more + (stillheart and h.uniqueMore or 0)
	if aether or not h.aloneFromHealth then
		return math.floor((itemMax or 0) * (1 + more) + (givenUp or 0) * h.fromHealth + 1e-9)
	end
	local full = ((givenUp or 0) + h.health) * (1 + math.max(0, vitality or 0) / 100) - h.health
	return math.floor((itemMax or 0) * (1 + more) + math.max(0, full) * h.aloneFromHealth + 1e-9)
end

-- the recharge per mille added (keystone, Hollowglass Diadem)
function A.hollowRecharge(keystone, diadem)
	local h = cfg().arHollowVessel
	return (keystone and h.recharge or 0) + (diadem and h.diademRecharge or 0)
end

-- a hit the keystone ignores: earth damage over time (poison) and life drain
function A.hollowImmune(ctype, origin)
	return ctype == "lifedrain" or (ctype == "earth" and origin == "condition")
end

-- what the one second think adds to the shield: the part of the last `ms` that lies between earlyMs and the engine's
-- delay after the last hit (the engine recharges from its delay on). sinceHit = ms since the last hit at the think.
function A.earlyRecharge(current, maximum, perMille, sinceHit, ms, engineDelay)
	local h = cfg().arHollowVessel
	current, maximum, ms, engineDelay = current or 0, maximum or 0, ms or 1000, engineDelay or 2000
	if maximum <= 0 or current >= maximum or not sinceHit then
		return 0
	end
	local from = math.max(sinceHit - ms, h.earlyMs)
	local to = math.min(sinceHit, engineDelay)
	if to <= from then
		return 0
	end
	local gain = math.max(1, math.floor(maximum * (perMille or 0) * (to - from) / 1000000))
	return math.min(gain, maximum - current)
end

-- the base of a "percent of maximum health" hit (the rifts): health + maximum shield for a holder
function A.percentBase(maxHealth, maxShield, keystone)
	if keystone then
		return (maxHealth or 0) + (maxShield or 0)
	end
	return maxHealth or 0
end

-- ------------------------------------------------------------------------------------------------ Executioner's Verdict
-- A melee weapon hit or an own spell hit on a monster: the hit (pd, sd, both <= 0) that kills it when it would leave the monster at or below
-- the threshold of its maximum health. Bosses are never executed. Returns pd, sd, executed.
function A.executeHit(health, maxHealth, pd, sd, boss)
	local e = cfg().arExecutioner
	if boss or (health or 0) <= 0 or (maxHealth or 0) <= 0 then
		return pd, sd, false
	end
	local total = math.abs(pd or 0) + math.abs(sd or 0)
	if total <= 0 then
		return pd, sd, false
	end
	if total >= health or health - total > maxHealth * e.threshold then
		return pd, sd, false
	end
	return (pd or 0) - (health - total), sd, true
end

-- ------------------------------------------------------------------------------------------------ Earthbreaker
-- state = {count, at}. One melee weapon hit at `now`: returns the damage multiplier of the hit and whether it slams.
function A.slamStep(state, now)
	local e = cfg().arEarthbreaker
	if state.at and now - state.at > e.windowMs then
		state.count = 0
	end
	state.at = now
	state.count = (state.count or 0) + 1
	if state.count >= e.every then
		state.count = 0
		return 1 + e.mainBonus, true
	end
	return e.price, false
end

function A.slamAmount(hit)
	return math.floor(math.abs(hit or 0) * cfg().arEarthbreaker.slamShare)
end

-- ------------------------------------------------------------------------------------------------ Rampage
-- state = {stacks, untilTime}. A kill at `now` adds a stack and renews the time.
function A.rampageKill(state, now)
	local r = cfg().arRampage
	if (state.untilTime or 0) < now then
		state.stacks = 0
	end
	state.stacks = math.min(r.maxStacks, (state.stacks or 0) + 1)
	state.untilTime = now + r.durationMs
	return state.stacks
end

function A.rampageStacks(state, now)
	if state and (state.untilTime or 0) >= now then
		return state.stacks or 0
	end
	return 0
end

function A.rampageDealt(stacks)
	return 1 + (stacks or 0) * cfg().arRampage.damagePerStack
end

function A.rampageTaken(stacks)
	return 1 + (stacks or 0) * cfg().arRampage.takenPerStack
end

-- ------------------------------------------------------------------------------------------------ Last Stand
-- state = {readyAt, activeUntil}. A hit (pd, sd <= 0) on a player with health, energy shield and maximum health at
-- `now`. Returns pd, sd (cut when the hit would take the player under the floor), and whether Last Stand triggered
-- (the cooldown and the window start). While the window runs every hit is x (1 - reduction).
function A.lastStandHit(state, now, health, shield, maxHealth, pd, sd)
	local l = cfg().arLastStand
	if (state.activeUntil or 0) >= now then
		return A.scale(pd, 1 - l.reduction), A.scale(sd, 1 - l.reduction), false
	end
	if (state.readyAt or 0) > now then
		return pd, sd, false
	end
	local total = math.abs(pd or 0) + math.abs(sd or 0)
	local floorHp = math.floor((maxHealth or 0) * l.floor)
	shield = math.max(0, shield or 0)
	if total <= 0 or (health or 0) <= floorHp or total - shield < (health or 0) - floorHp + 1 then
		return pd, sd, false
	end
	local allowed = shield + health - floorHp
	local k = allowed / total
	state.readyAt = now + l.cooldownMs
	state.activeUntil = now + l.durationMs
	return A.scale(pd, k), A.scale(sd, k), true
end

function A.lastStandHealing(value)
	return A.scale(value, cfg().arLastStand.healingTaken)
end

-- ------------------------------------------------------------------------------------------------ Longshot
-- the multiplier of a distance weapon hit from `distance` squares
function A.longshotFactor(distance)
	local l = cfg().arLongshot
	distance = distance or 0
	if distance <= l.closeRange then
		return l.close
	end
	return 1 + math.min(l.cap, math.max(0, distance - l.minRange) * l.perSqm)
end

-- ------------------------------------------------------------------------------------------------ Barbed Quiver
-- the bleed of a hit: tick, ticks, tickMs (nil when the hit is too small)
function A.bleedOf(amount)
	local b = cfg().arBarbed
	local tick = math.floor(math.abs(amount or 0) * b.share / b.ticks)
	if tick <= 0 then
		return nil
	end
	return tick, b.ticks, b.tickMs
end

-- ------------------------------------------------------------------------------------------------ Hobbling Shot
-- marks = {[creature id] = time the slow ends}
function A.hobbled(marks, id, now)
	return (marks[id] or 0) > now
end

-- does a hit on a target hobble it? (never while it is hobbled; `random` gives 1..100)
function A.hobbleRoll(marks, id, now, random)
	if A.hobbled(marks, id, now) then
		return false
	end
	return (random or math.random)(1, 100) <= cfg().arHobble.chance
end

function A.hobbleMark(marks, id, now)
	marks[id] = now + cfg().arHobble.durationMs
end

return A
