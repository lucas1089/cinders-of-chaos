-- brews.lua: the flasks of client pair 113 are drinks (O1104; numbers brews_config.lua, rules brews_core.lua, server/README.md
-- "Brews"). Use a full flask: its bonus works for ten minutes, one brew at a time, and the flask is empty. Use an empty flask: it is
-- filled with a random brew of its grade for gold. No storage key, no opcode; the buff bar shows the condition (chaos_buffs.lua).
-- Assumed engine API (TFS 1.4): Action, Condition, Item:transform, GlobalEvent.
if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
ChaosItemPacks = ChaosItemPacks or dofile("data/lib/chaos_item_packs.lua")
ChaosBrews = ChaosBrews or {}
local M = ChaosBrews
M.cfg = dofile("data/scripts/chaos/brews_config.lua")
M.core = dofile("data/scripts/chaos/brews_core.lua")
local cfg, K = M.cfg, M.core
local full, empty = K.byId(cfg), K.empties(cfg)
local MonsterLoot = dofile("data/lib/chaos_monster_loot.lua")
local Pay = dofile("data/lib/chaos_pay.lua")

local function say(player, text, ...)
	player:sendTextMessage(MESSAGE_STATUS_SMALL, Chaos.t(player, text, ...))
end

-- the three condition types a brew may be; drinking takes the last one off
local function types()
	return {CONDITION_ATTRIBUTES, CONDITION_REGENERATION, CONDITION_HASTE}
end

function M.clear(player)
	for _, t in ipairs(types()) do
		player:removeCondition(t, CONDITIONID_COMBAT, cfg.subId)
	end
end

function M.condition(brew)
	local kind, bonus = brew.kind, brew.kind.bonus[brew.grade]
	local c = Condition(kind.haste and CONDITION_HASTE or kind.regen and CONDITION_REGENERATION or CONDITION_ATTRIBUTES, CONDITIONID_COMBAT)
	c:setParameter(CONDITION_PARAM_SUBID, cfg.subId)
	c:setParameter(CONDITION_PARAM_TICKS, cfg.minutes * 60000)
	if kind.haste then
		c:setParameter(CONDITION_PARAM_SPEED, bonus)
	elseif kind.regen then
		local health = kind.regen == "health"
		c:setParameter(health and CONDITION_PARAM_HEALTHGAIN or CONDITION_PARAM_MANAGAIN, bonus)
		c:setParameter(health and CONDITION_PARAM_HEALTHTICKS or CONDITION_PARAM_MANATICKS, cfg.regenMs)
	else
		for _, name in ipairs(kind.params) do
			c:setParameter(_G[name], kind.percent and 100 + bonus or bonus) -- the engine's percent is 100 + bonus
		end
	end
	return c
end

function M.drink(player, item, brew)
	local ok, need = K.canDrink(cfg, brew, player:getLevel())
	if not ok then
		say(player, "You need level %d to drink this brew.", need)
		return true
	end
	if ChaosCursedChest and ChaosCursedChest.pvpPlace and ChaosCursedChest.pvpPlace(player) then
		say(player, "You cannot drink a brew here.")
		return true
	end
	item:transform(cfg.grades[brew.grade].empty) -- the flask first: nothing below can run twice for one brew
	M.clear(player)
	player:addCondition(M.condition(brew))
	player:getPosition():sendMagicEffect(CONST_ME_MAGIC_BLUE)
	say(player, "The brew works for %d minutes: %s.", cfg.minutes, Chaos.t(player, brew.kind.text, brew.kind.bonus[brew.grade]))
	return true
end

function M.fill(player, item, grade)
	local price = cfg.grades[grade].refill
	if not Pay.pay(player, price) then
		say(player, "Filling this flask costs %d gold.", price)
		return true
	end
	local id = K.refill(cfg, grade, math.random)
	item:transform(id)
	player:getPosition():sendMagicEffect(CONST_ME_MAGIC_GREEN)
	say(player, "You fill the flask for %d gold: %s.", price, ItemType(id):getName())
	return true
end

if cfg.enabled and (ChaosItemPacks.recorded or 0) >= cfg.pair then
	local use = Action()
	function use.onUse(player, item, fromPosition, target, toPosition, isHotkey)
		local id = item:getId()
		if full[id] then
			return M.drink(player, item, full[id])
		elseif empty[id] then
			return M.fill(player, item, empty[id])
		end
		return false
	end
	for id in pairs(full) do
		use:id(id)
	end
	for id in pairs(empty) do
		use:id(id)
	end
	use:register()

	local startup = GlobalEvent("ChaosBrewLoot")
	function startup.onStartup()
		local added, skipped = MonsterLoot.add("brews", K.lootRows(cfg, ChaosItemPacks.huntMonsters(dofile("data/scripts/chaos/bounty_pool.lua"))))
		print(string.format("[Chaos brews] %d loot rows added (%d skipped)", added, skipped))
		return true
	end
	startup:register()
end
