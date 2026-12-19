-- story_items.lua: the engine side of O875 "Items with story" (server/README.md "Items with story (O875)").
-- Rules: story_items_core.lua (pure, tests/story_items_test.lua); numbers: story_items_config.lua and the rule families of
-- unique_passives_config.lua. Who wears which rule unique is the unique passives' own active set (unique_passives.lua
-- ChaosUniquePassives.activeOf): the one-per-family and five-at-once limits hold for these too.
-- Hooks (each called from unique_passives.lua or item_mods.lua, guarded by `if ChaosStoryItems`):
--   SI.onHeal(player, st, heal, now)        a heal on the character: Mercy Burns (healburn), Brimming Cup (overheal)
--   SI.onTaken(player, attacker, st, ctx, dmg)   damage taken after the unique passives: barrier, delay, guardian's
--                                           own cut, Second Grave last (deathward)
--   SI.partyShare(player, attacker, p, s)   before any of it: a guardian of the party takes its share (sharepain)
--   SI.onDealt(player, target, st, ctx, total, primaryType)   a direct hit: overkill, echo, chillfire
--   SI.onKill(player, target, st, now)      corpseblast
--   SI.leech(player, life, mana)            item_mods.lua's scripted leech: leechswap
--   SI.decorate(player, item, tip)          item_tooltip.lua: the rare name, the pt-BR name of a rule unique, the market median
-- and a tick of its own (rules.tickMs): the frost trail, the barrier fade, the minions' death event.
-- Every strike is a proc of the unique passives (ChaosUniquePassives.strike): wild monsters only, no other passive reacts.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
ChaosStoryItemsConfig = ChaosStoryItemsConfig or dofile("data/scripts/chaos/story_items_config.lua")
if not ChaosStoryItemsCore then
	dofile("data/scripts/chaos/story_items_core.lua")
end
ChaosStoryItems = ChaosStoryItems or {}
local SI = ChaosStoryItems
local S = ChaosStoryItemsCore
local CFG = ChaosStoryItemsConfig

local function now()
	return os.mtime and os.mtime() or os.time() * 1000
end

local function UP()
	return ChaosUniquePassives
end

local TYPE = {}
for name, key in pairs({physical = "COMBAT_PHYSICALDAMAGE", fire = "COMBAT_FIREDAMAGE", ice = "COMBAT_ICEDAMAGE",
		energy = "COMBAT_ENERGYDAMAGE", earth = "COMBAT_EARTHDAMAGE", death = "COMBAT_DEATHDAMAGE", holy = "COMBAT_HOLYDAMAGE"}) do
	TYPE[name] = _G[key]
end
TYPE.poison = TYPE.earth

-- the rule state of a character lives in its unique passive state
local function stateOf(st)
	st.S.story = st.S.story or S.newState()
	return st.S.story
end

local function strike(player, target, ctype, amount, fx)
	local U = UP()
	if U and U.strike then
		U.strike(player, target, ctype, amount, fx)
	end
end

local function around(pos, radius, limit, skip)
	local U = UP()
	return U and U.monstersAround and U.monstersAround(pos, radius, limit, skip) or {}
end

local function slow(target, pct, ms)
	if not (Condition and CONDITION_PARALYZE) then
		return
	end
	local c = Condition(CONDITION_PARALYZE)
	c:setParameter(CONDITION_PARAM_TICKS, ms)
	c:setFormula(-pct / 100, 0, -pct / 100, 0)
	target:addCondition(c)
end

-- health taken from a character outside combat (a delayed tick, a guardian's share): never through the damage events
local function hurt(player, n)
	if n <= 0 or player:getHealth() <= 0 then
		return
	end
	local before = player:getHealth()
	pcall(player.addHealth, player, "physical", -n) -- this engine: (type, amount)
	if player:getHealth() == before then
		pcall(player.addHealth, player, -n)
	end
end

local function burst(player, pos, plan, ctype, fx, skip)
	local R = nil
	local U = UP()
	local st = U and U.activeOf and U.activeOf(player)
	if st then
		R = stateOf(st)
	end
	for _, mon in ipairs(around(pos, plan.radius, plan.targets, skip)) do
		if R and not S.allowProc(R, now(), CFG) then
			break
		end
		strike(player, mon, ctype, plan.damage, fx)
	end
end

-- ------------------------------------------------------------------------------------------------ heals
function SI.onHeal(player, st, heal, t)
	if not st or heal <= 0 then
		return heal
	end
	local R = stateOf(st)
	local missing = math.max(0, player:getMaxHealth() - player:getHealth())
	local ob = S.find(st.act, "overheal")
	if ob then
		S.overhealGain(ob, R, heal, player:getHealth(), player:getMaxHealth(), t, CFG)
	end
	local hb = S.find(st.act, "healburn")
	if hb then
		local plan = S.healBurn(hb, R, math.min(heal, missing), player:getLevel(), t)
		if plan then
			local pid = player:getId()
			addEvent(function()
				local p = Player(pid)
				if p and p:getHealth() > 0 then
					burst(p, p:getPosition(), plan, TYPE.fire, CONST_ME_FIREAREA)
				end
			end, 0)
		end
	end
	return heal
end

-- ------------------------------------------------------------------------------------------------ damage taken
local function fromMonster(attacker)
	return attacker ~= nil and attacker:isMonster() and attacker:getMaster() == nil
end

function SI.onTaken(player, attacker, st, ctx, dmg)
	if not st or dmg <= 0 or not ctx.fromMonster then
		return dmg
	end
	local R = stateOf(st)
	local t = ctx.now
	dmg = S.selfLess(S.find(st.act, "sharepain"), dmg)
	local absorbed
	dmg, absorbed = S.overhealAbsorb(S.find(st.act, "overheal"), R, dmg)
	local de = S.find(st.act, "delay")
	if de and dmg > 0 then
		local per, ticks, gap
		dmg, per, ticks, gap = S.delaySplit(de, R, dmg, player:getMaxHealth(), CFG)
		local pid = player:getId()
		for k = 1, ticks do
			addEvent(function()
				local p = Player(pid)
				local U = UP()
				local st2 = p and U and U.activeOf and U.activeOf(p)
				if st2 then
					local R2 = stateOf(st2)
					R2.pending = math.max(0, R2.pending - per)
				end
				if p then
					hurt(p, per)
				end
			end, k * gap)
		end
	end
	local drained
	dmg, drained = S.deathWard(S.find(st.act, "deathward"), R, dmg, player:getHealth(), true, t)
	if drained then
		pcall(player.addMana, player, -player:getMana())
		local pos = player:getPosition()
		if pos.sendMagicEffect then
			pos:sendMagicEffect(CONST_ME_HOLYAREA or CONST_ME_MAGIC_BLUE)
		end
	end
	return dmg
end

-- a party member hit by a monster: the guardians of the party near it take their share. Returns the new damage values.
function SI.partyShare(player, attacker, primaryDamage, secondaryDamage)
	if not fromMonster(attacker) or primaryDamage >= 0 then
		return primaryDamage, secondaryDamage
	end
	local party = player.getParty and player:getParty()
	local U = UP()
	if not party or not (U and U.activeOf) then
		return primaryDamage, secondaryDamage
	end
	local members = party:getMembers() or {}
	members[#members + 1] = party:getLeader()
	local pos = player:getPosition()
	local total = math.abs(primaryDamage) + math.abs(secondaryDamage)
	for _, g in ipairs(members) do
		if g and g ~= player and g:getHealth() > 0 then
			local st = U.activeOf(g)
			local e = st and S.find(st.act, "sharepain")
			local gp = g:getPosition()
			if e and gp.z == pos.z and math.abs(gp.x - pos.x) <= e.radius and math.abs(gp.y - pos.y) <= e.radius then
				local keep, part = S.partyShare(e, total, g:getHealth(), g:getMaxHealth())
				if part > 0 then
					local gid = g:getId()
					addEvent(function()
						local gg = Player(gid)
						if gg then
							hurt(gg, part)
						end
					end, 0)
					local pa = math.floor(math.abs(primaryDamage) * keep / total + 0.5)
					primaryDamage, secondaryDamage = -pa, -math.max(0, keep - pa)
					if secondaryDamage == 0 then
						secondaryDamage = 0
					end
					return primaryDamage, secondaryDamage -- one guardian per hit
				end
			end
		end
	end
	return primaryDamage, secondaryDamage
end

-- ------------------------------------------------------------------------------------------------ damage dealt
function SI.onDealt(player, target, st, ctx, total, primaryType)
	if not st or total <= 0 or ctx.proc then -- a proc of another power never feeds a rule
		return
	end
	local R = stateOf(st)
	local t, level = ctx.now, player:getLevel()
	local pid, tid = player:getId(), target:getId()
	local over = S.overkill(S.find(st.act, "overkill"), total, target:getHealth(), level)
	if over then
		local pos, radius = target:getPosition(), S.find(st.act, "overkill").radius
		addEvent(function()
			local p = Player(pid)
			if not p then
				return
			end
			local best, bd
			for _, m in ipairs(around(pos, radius, 12)) do
				if m:getId() ~= tid then
					local mp = m:getPosition()
					local d = math.max(math.abs(mp.x - pos.x), math.abs(mp.y - pos.y))
					if not bd or d < bd then
						best, bd = m, d
					end
				end
			end
			local U = UP()
			local st2 = U and U.activeOf and U.activeOf(p)
			if best and st2 and S.allowProc(stateOf(st2), now(), CFG) then
				strike(p, best, primaryType, over, CONST_ME_DRAWBLOOD or CONST_ME_NONE)
			end
		end, 0)
	elseif total < target:getHealth() then
		local ec = not ctx.dot and S.echo(S.find(st.act, "echo"), R, ctx.origin, total, CFG) or nil
		if ec then
			R.echoWait = R.echoWait + 1
			addEvent(function()
				R.echoWait = math.max(0, R.echoWait - 1)
				local p, m = Player(pid), Creature(tid)
				if p and m and m:getHealth() > 0 and S.allowProc(R, now(), CFG) then
					strike(p, m, primaryType, ec.damage, CONST_ME_NONE)
				end
			end, ec.delayMs)
		end
		local ch = S.chill(S.find(st.act, "chillfire"), R, tid, ctx.elem, t)
		if ch then
			slow(target, ch.slow, ch.ms)
		end
	end
end

-- ------------------------------------------------------------------------------------------------ kills
function SI.onKill(player, target, st, t)
	local e = st and S.find(st.act, "corpseblast")
	if not e then
		return
	end
	local plan = S.corpseBlast(e, stateOf(st), target:getMaxHealth(), player:getLevel(), t)
	if plan then
		local pid, pos = player:getId(), target:getPosition()
		addEvent(function()
			local p = Player(pid)
			if p then
				burst(p, pos, plan, TYPE[plan.elem] or TYPE.fire, CONST_ME_FIREAREA)
				if pos.sendMagicEffect then
					pos:sendMagicEffect(CONST_ME_EXPLOSIONAREA or CONST_ME_FIREAREA)
				end
			end
		end, 0)
	end
end

-- ------------------------------------------------------------------------------------------------ leech
function SI.leech(player, life, mana)
	local U = UP()
	local st = U and U.activeOf and U.activeOf(player)
	return S.leechSwap(st and S.find(st.act, "leechswap"), life, mana)
end

-- ------------------------------------------------------------------------------------------------ minions
local minionDeath = CreatureEvent("ChaosSIMinionDeath")
function minionDeath.onDeath(creature)
	local master = creature:getMaster()
	local player = master and master:isPlayer() and master or nil
	local U = UP()
	local st = player and U and U.activeOf and U.activeOf(player)
	local e = st and S.find(st.act, "minionburst")
	if not e then
		return true
	end
	local plan = S.minionBurst(e, stateOf(st), creature:getMaxHealth(), player:getLevel(), now(), CFG)
	if plan then
		local pid, pos = player:getId(), creature:getPosition()
		addEvent(function()
			local p = Player(pid)
			if p then
				burst(p, pos, plan, TYPE.death, CONST_ME_MORTAREA)
			end
		end, 0)
	end
	return true
end
minionDeath:register()

-- ------------------------------------------------------------------------------------------------ tick
local lastTick = now()
local function frost(player, st, R, t)
	local e = S.find(st.act, "frosttrail")
	if not e then
		R.trail, R.lastPos = {}, nil
		return
	end
	local fighting = t - (st.S.fightAt or -1e9) <= CFG.rules.fightMs or (player.isPzLocked and player:isPzLocked())
	if S.frostStep(e, R, player:getPosition(), t, fighting) then
		local l = R.trail[#R.trail]
		local lp = Position(l.x, l.y, l.z)
		if lp.sendMagicEffect then
			lp:sendMagicEffect(CONST_ME_ICEAREA or CONST_ME_ICEATTACK)
		end
	end
	local plan = S.frostPulse(e, R, t, player:getLevel(), CFG)
	if not plan then
		return
	end
	local n = 0
	for _, tl in ipairs(plan.tiles) do
		local tile = Tile(Position(tl.x, tl.y, tl.z))
		for _, c in ipairs(tile and tile:getCreatures() or {}) do
			if n >= plan.targets then
				return
			end
			if c:isMonster() and not c:getMaster() and c:getHealth() > 0 and S.allowProc(R, t, CFG) then
				strike(player, c, TYPE.ice, plan.damage, CONST_ME_ICEATTACK)
				slow(c, plan.slow, plan.slowMs)
				n = n + 1
			end
		end
	end
end

local function tick()
	local t = now()
	local dt = t - lastTick
	lastTick = t
	local U = UP()
	if U and U.activeOf then
		for _, player in ipairs(Game.getPlayers()) do
			local ok, err = pcall(function()
				local st = U.activeOf(player)
				if not st or player:getHealth() <= 0 then
					return
				end
				local R = stateOf(st)
				frost(player, st, R, t)
				S.overhealFade(S.find(st.act, "overheal"), R, player:getMaxHealth(), t, dt, CFG)
				if S.find(st.act, "minionburst") then
					for _, m in ipairs(player:getSummons() or {}) do
						if Chaos.registerOnce then
							Chaos.registerOnce(m, "ChaosSIMinionDeath")
						else
							m:registerEvent("ChaosSIMinionDeath")
						end
					end
				end
			end)
			if not ok then
				print("[ChaosStoryItems] " .. tostring(err))
			end
		end
	end
	addEvent(tick, CFG.rules.tickMs)
end

local startup = GlobalEvent("ChaosSIStartup")
function startup.onStartup()
	addEvent(tick, CFG.rules.tickMs)
	return true
end
startup:register()

-- ------------------------------------------------------------------------------------------------ the tooltip
local function lang(player)
	return Chaos.lang and Chaos.lang(player) or "en"
end

function SI.decorate(player, item, tip)
	if type(tip) ~= "table" then
		return
	end
	local L = lang(player)
	local C = ChaosCrafting
	-- a rule unique's name in pt-BR
	if L == "pt-BR" and type(tip.unique) == "table" then
		local pt = S.namePt(item:getId(), CFG)
		if pt then
			tip.name = pt
		end
	end
	-- the rare name (the item's signature is the seed: the same item, the same name)
	local R = ChaosRarity
	local row = R and tip.rarity and R.byId[R.canon(tip.rarity)]
	if row and S.wantsRareName(row.key, CFG) and C and C.signature then
		local ok, sig = pcall(C.signature, item)
		if ok and sig then
			tip.rname = S.rareName(S.seed(sig), L, CFG)
		end
	end
	-- the market median (market_history.lua): tradeable items only. Returns the key it wants; SI.market reads every key of one
	-- tooltip answer with one statsMany call
	local MC, H = ChaosMarketCore, ChaosMarketHistoryCore
	local mcfg = Chaos.marketConfig
	if not (MC and MC.itemRefusal and H and mcfg) then
		return nil
	end
	local it = ItemType(item:getId())
	local function call(o, m)
		local okc, v = pcall(function() return o[m](o) end)
		return okc and v or nil
	end
	local uid = tonumber(call(item, "getUniqueId")) or 0
	local info = {id = item:getId(), count = 1, have = 1, pickupable = call(it, "isPickupable"), movable = call(it, "isMovable"),
		uniqueId = uid >= 1000 and uid < 65536 and uid or 0, actionId = tonumber(call(item, "getActionId")) or 0,
		store = call(item, "isStoreItem") == true,
		storeBound = item.getCustomAttribute ~= nil and item:getCustomAttribute("chaos_storebound") ~= nil}
	if MC.itemRefusal(info, mcfg) ~= nil then
		return nil
	end
	local hcfg = Chaos.marketHistoryConfig or {}
	-- the offer's own key (market.lua itemFacts: tip.rarity, tip.level)
	return {cur = CFG.market.currency, item = item:getId(), rarity = tonumber(tip.rarity) or 0,
		band = H.band(tonumber(tip.level) or 0, hcfg.bandSize or 10), tip = tip}
end

-- the market medians of one tooltip answer: wants = the keys SI.decorate returned
function SI.market(player, wants)
	local MH, H = ChaosMarketHistory, ChaosMarketHistoryCore
	if #wants == 0 or not (MH and MH.statsMany and MH.realmOf and H) then
		return
	end
	local realm = MH.realmOf(player)
	local ok, all = pcall(MH.statsMany, realm, wants)
	if not ok or type(all) ~= "table" then
		return
	end
	local days = (Chaos.marketHistoryConfig or {}).statsDays or 7
	for _, w in ipairs(wants) do
		w.tip.mkt = S.marketView(all[H.key(realm, w.cur, w.item, w.rarity, w.band)], CFG, days)
	end
end
