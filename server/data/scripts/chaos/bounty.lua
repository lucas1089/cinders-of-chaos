-- Bounty board (client game_bounty, extended opcode ChaosOpcodes.bounty)
--
-- Every day at Chaos.bountyConfig.rollHour the board rolls 4 contracts per level band (hunt, hunt, elite, boss), the
-- same for everyone: the roll is seeded from the date (bounty_core.lua), so a restart gives the same board. Monsters
-- come from bounty_pool.lua (tools/gen_bounty_pool.py: the monsters that spawn on the base map); on a generated world only
-- those its spawn file holds (O1250, mapPool).
-- A player sees the band of their level and the ones next to it, accepts up to maxActive contracts; kills count when
-- the player made the kill (last hit or most damage, summons for their master) or a party member within partyRange
-- did. A finished contract pays at once: gold to the bank, Orbs of Upheaval and Fate to the backpack (inbox when full),
-- experience: a share of what the contract's kills give the player (bounty_config.lua expShare, bounty_core.lua
-- B.expReward; the board shows the amount for the player's level). weeklyNeed contracts in a bounty week give a chest
-- of orbs. Contracts expire at the next roll.
-- State: table chaos_bounty (server/sql/chaos.sql), one row per accepted contract; the weekly bonus week in storage
-- Chaos.storage.bountyWeekBonus. Multi-client: see mcReward in bounty_config.lua.
--
-- Protocol (JSON {action, data}):
--   client -> server  open | accept {key} | abandon {key} | reroll {key}
--   server -> client  board {day, nextIn, open, band, active, maxActive, rerolls, week = {done, need, claimed}, bands = [{index,
--                            label, own, contracts = [{key, type, name, count, tier, level, look, outfit, reward =
--                            {gold, chaos, divine, exp}, state = open|active|done, progress, closed = the board's monster
--                            when it lives in a zone this character has not opened (O1262)}]}]}
--                     progress {key, progress, count, state}
-- Lua 5.1 / LuaJIT compatible.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end

-- the type behind a shown name (chaos_constants.lua "Monster names"; a renamed rift monster or invader is still its type)
local function typeNameOf(creature)
	return Chaos.monsterTypeName and Chaos.monsterTypeName(creature) or creature:getName()
end
dofile("data/scripts/chaos/bounty_core.lua")

Chaos.bountyConfig = dofile("data/scripts/chaos/bounty_config.lua")
local cfg = Chaos.bountyConfig
local B = ChaosBounty
-- pack combat (pace.lua): hunt and elite kill counts x the monster's kill-goal factor (pace_config.lua goal curves)
if not ChaosPaceCore then
	dofile("data/scripts/chaos/pace_core.lua")
end
cfg.goalMult = function(mon)
	local pc = ChaosPaceConfig or dofile("data/scripts/chaos/pace_config.lua")
	return ChaosPaceCore.goalOfEntry(pc, mon)
end
-- experience reward: one kill's base experience (the pool experience x the pace curve, bounty_core.lua B.monsterKillBase)
cfg.killBase = function(c)
	local pc = ChaosPaceConfig or dofile("data/scripts/chaos/pace_config.lua")
	return B.monsterKillBase(c, ChaosPaceCore, pc)
end

-- the experience stage of a level (config.lua experienceStages, the stage a monster kill of that player gets); 1 unknown
local function stageOf(level)
	local ok, v = pcall(function() return Game.getExperienceStage(level) end)
	v = ok and tonumber(v) or nil
	return (v and v > 0) and v or 1
end

-- the elite tiers' experience multipliers as monster_tiers.lua has them (loaded after this file, so read at use)
local function syncTierXp()
	if ChaosTiers then
		for tier in pairs(cfg.tierXp) do
			local t = ChaosTiers[tier]
			if t and tonumber(t.xp) then
				cfg.tierXp[tier] = t.xp
			end
		end
	end
end

-- the reward of contract c for a player now (the exact experience the board shows and payContract pays)
-- (an elite or boss contract pays at least the mean of its band's hunts on today's board, B.huntMean)
function B.rewardFor(player, c)
	syncTierXp()
	local level = player:getLevel()
	local stage = stageOf(level)
	local board = B.board()
	local band = board and board.bands[c.band]
	return B.reward(c, cfg, level, stage, B.huntMean(c, cfg, level, stage, band and band.contracts, B.pool))
end
local OPCODE = ChaosOpcodes.bounty
local TABLE = cfg.table

-- ---------------------------------------------------------------- pool (only monsters this server knows)
-- The scripts load before the monsters, so the pool is checked against MonsterType at the first roll, not here.
local rawPool = dofile("data/scripts/chaos/bounty_pool.lua")

local function filterPool(raw)
	local pool, missing = {hunt = {}, bosses = {}}, 0
	for _, list in ipairs({"hunt", "bosses"}) do
		for _, e in ipairs(raw[list] or {}) do
			if MonsterType(e.name) then
				table.insert(pool[list], e)
			else
				missing = missing + 1
			end
		end
	end
	if missing > 0 then
		print(string.format("[ChaosBounty] %d pool monster(s) unknown to this server were left out", missing))
	end
	return pool
end

-- O1250: bounty_pool.lua is made from the base map and every install copies it back, so a generated world (the campaign's) asked for monsters
-- it does not have: 95 % of the contracts of levels 8-49. There the pool keeps only what the world's own spawn file holds. The file
-- bounty_pool.lua stays whole: the rifts, the Descent and the loot tables read it too. A spawn file that is missing, empty, unreadable or
-- without a monster for some level band changes nothing, and the console says so.
B.mapCounts = nil -- {lower case name -> spawn entries} once the loaded map cut the pool
local mapText -- the world's spawn file until B.acts reads where its monsters live (campaign.lua loads after this file)

local function mapPool(pool)
	if not (ChaosPlace and ChaosPlace.installed and ChaosPlace.installed()) then
		return pool
	end
	local file = "?"
	local text
	local ok, cut, why, counts = pcall(function()
		file = "data/world/" .. configManager.getString(configKeys.MAP_NAME) .. "-spawn.xml"
		local f = io.open(file, "rb")
		if not f then
			return nil, "cannot be opened"
		end
		text = f:read("*a")
		f:close()
		local found, entries = B.mapSpawns(text)
		if entries == 0 then
			return nil, "names no monster"
		end
		local kept, band = B.onMap(cfg, pool, found)
		return kept, band and ("has no contract monster for " .. band), found
	end)
	if not ok or not cut then
		print(string.format("[ChaosBounty] WARNING: %s %s: the contracts keep the whole pool, also monsters this map may not have",
			file, ok and why or "failed: " .. tostring(cut)))
		return pool
	end
	B.mapCounts, mapText = counts, text
	print(string.format("[ChaosBounty] %d of %d pool monsters spawn on this map", #cut.hunt + #cut.bosses, #pool.hunt + #pool.bosses))
	return cut
end
local boardPool = mapPool(rawPool) -- read once, as the scripts load, not at the first roll with players online

-- names of every pool monster (they get the death event when they spawn)
B.names = {}
for _, list in ipairs({rawPool.hunt or {}, rawPool.bosses or {}}) do
	for _, e in ipairs(list) do
		B.names[e.name:lower()] = true
	end
end
-- reset on every script load, so /reload scripts picks up a regenerated pool (the board is rolled again)
B.pool, B.current = nil, nil

function B.board()
	local day = B.day(os.time(), cfg)
	if not B.current or B.current.day ~= day then
		if not B.pool then
			B.pool, B.poolByName = filterPool(boardPool), nil
		end
		B.current = B.roll(day, cfg, B.pool)
	end
	return B.current
end

-- ---------------------------------------------------------------- closed zones (O1262)
-- The board is the same for everyone. A contract whose monster lives only in acts this character may not enter yet (campaign_core.lua
-- K.actOpen: a chapter of the Confins before the boss that opens it) is another one for them, free: the window shows it before it is taken.
B.acts, B.swapsOf = nil, {}

local function campaign()
	local C, K = ChaosCampaign, ChaosCampaignCore
	return C and K and K.actOpen and C.active and C.active() and C.idx or nil
end

-- where the monsters live, read once (the startup event below, before anyone is online)
local function mapActs()
	local idx = mapText and campaign()
	if not idx then
		return B.acts
	end
	local text = mapText
	mapText = nil
	local ok, acts = pcall(function() return B.mapActs(text, B.actFinder(idx.zones)) end)
	if not ok then
		print("[ChaosBounty] WARNING: the zones of the monsters were not read, contracts may ask for closed ones: " .. tostring(acts))
		return nil
	end
	B.acts = acts
	return acts
end

-- which acts a character may enter -> function(act), and a key of the closed ones (characters with the same key get the same contracts)
local function openActs(player)
	local idx, closed, names = campaign(), {}, {}
	if not idx then
		return nil, ""
	end
	local mask, done = ChaosCampaign.actMask(player), ChaosCampaign.accountDone(player)
	for _, act in ipairs(idx.acts) do
		if not ChaosCampaignCore.actOpen(idx, act.id, mask, done) then
			closed[act.id] = true
			names[#names + 1] = act.id
		end
	end
	return function(act) return not closed[act] end, table.concat(names, ",")
end

-- {[key] = the contract in place of the board's} and the open pool, for this character; nil when every contract is open
local function swapsFor(player)
	local board = B.board()
	if not mapActs() then
		return nil
	end
	local ok, isOpen, key = pcall(openActs, player)
	if not ok or not isOpen or key == "" then
		if not ok then
			print("[ChaosBounty] the open zones of " .. player:getName() .. " were not read: " .. tostring(isOpen))
		end
		return nil
	end
	local kept = B.swapsOf
	if kept.board ~= board then
		kept = {board = board, by = {}}
		B.swapsOf = kept
	end
	if not kept.by[key] then
		local pool = B.openPool(B.pool, B.acts, isOpen)
		kept.by[key] = {pool = pool, swaps = B.swaps(board, cfg, pool)}
	end
	return kept.by[key].swaps, kept.by[key].pool
end

-- the board's contract c as this character gets it: itself, the one in its place, or nil when no open monster exists
function B.forPlayer(player, c)
	local swaps = c and swapsFor(player)
	local s = swaps and swaps[c.key]
	if not s then
		return c
	end
	if s.none then
		return nil, s
	end
	return s
end

local bossNames
function B.isBoss(name)
	if not bossNames then
		bossNames = {}
		for _, e in ipairs(rawPool.bosses or {}) do
			bossNames[e.name:lower()] = true
		end
	end
	return bossNames[tostring(name):lower()] == true
end

-- the pool entry of a monster name (look and level of a rerolled contract)
function B.poolEntry(name)
	if type(name) ~= "string" or not B.pool then
		return nil
	end
	if not B.poolByName then
		B.poolByName = {}
		-- the whole pool: a contract finished before the map cut the pool still shows its monster (O1250)
		for _, list in ipairs({rawPool.hunt or {}, rawPool.bosses or {}, B.pool.hunt or {}, B.pool.bosses or {}}) do
			for _, e in ipairs(list) do
				B.poolByName[e.name:lower()] = e
			end
		end
	end
	return B.poolByName[name:lower()]
end

-- ---------------------------------------------------------------- rerolls (Candlemarks, candlemarks_config.lua)
-- A reroll gives an accepted contract another monster of the same band and type (progress back to 0). Charges are
-- bought (ChaosBounty.addRerolls, the Candlemarks shop) and kept in storage cfg.rerollStorage.
local function rerollsOf(player)
	return math.max(0, tonumber(player:getStorageValue(cfg.rerollStorage)) or 0)
end
B.rerollsOf = rerollsOf

function B.addRerolls(player, n)
	n = math.floor(tonumber(n) or 0)
	if n < 1 or n > 100 then
		return false
	end
	player:setStorageValue(cfg.rerollStorage, rerollsOf(player) + n)
	player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player,
		"Bounty rerolls: %d. Use one on an accepted contract in the Bounty Board.", rerollsOf(player)))
	return true
end

-- ---------------------------------------------------------------- player state
-- B.players[guid] = {day = bounty day, entries = {[key] = {key, day, monster, progress, required, status, mc}},
--                    weekDone = n (completed this bounty week)}
B.players = B.players or {}

local function weekDone(guid, week)
	local resultId = db.storeQuery(string.format(
		"SELECT COUNT(*) AS `n` FROM `%s` WHERE `player_id` = %d AND `status` = 1 AND `mc` = 0 AND `day` >= %d",
		TABLE, guid, week))
	if not resultId then
		return 0
	end
	local n = result.getNumber(resultId, "n")
	result.free(resultId)
	return n
end

-- O1250: a contract accepted before this map cut the pool, for a monster the map does not have, becomes the contract today's board has in
-- its place. The kills made so far stay (one is left to do at least). A monster that came from a bought reroll gives the reroll back.
local function replaceImpossible(player, e, c, day)
	if not B.mapCounts or e.status ~= 0 or type(e.monster) ~= "string" or B.mapCounts[e.monster:lower()] then
		return
	end
	local old = e.monster
	if not B.wholeBoard or B.wholeBoard.day ~= day then
		B.wholeBoard = B.roll(day, cfg, filterPool(rawPool)) -- the board of the day as it was with the whole pool
	end
	local was = B.wholeBoard.byKey[e.key]
	if was and was.name:lower() ~= old:lower() then
		-- the reroll and its mark (day and contract) are saved with the character before the row changes: a crash in between finds the old row
		-- and the mark at the next login, so the reroll is neither lost nor given twice
		local mark = day * 100 + c.band * 10 + (tonumber(e.key:match("%-(%d+)$")) or 0)
		if player:getStorageValue(Chaos.storage.bountyRefund) ~= mark then
			local before = player:getStorageValue(Chaos.storage.bountyRefund)
			player:setStorageValue(cfg.rerollStorage, rerollsOf(player) + 1)
			player:setStorageValue(Chaos.storage.bountyRefund, mark)
			if not Chaos.saveCharacter(player) then
				player:setStorageValue(cfg.rerollStorage, rerollsOf(player) - 1)
				player:setStorageValue(Chaos.storage.bountyRefund, before)
				print(string.format("[ChaosBounty] %s was not saved: the contract %s waits for the next login", player:getName(), e.key))
				return
			end
		end
	end
	e.monster, e.required, e.progress = c.name, c.count, math.min(e.progress, c.count - 1)
	db.query(string.format("UPDATE `%s` SET `monster` = %s, `required` = %d, `progress` = %d WHERE `player_id` = %d AND " ..
		"`day` = %d AND `contract` = %s AND `status` = 0", TABLE, db.escapeString(e.monster), e.required, e.progress, player:getGuid(), day,
		db.escapeString(e.key)))
	player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player,
		"%s does not live in this world. Your bounty is now: %d x %s. Your kills still count.", old, c.count, c.name))
end

local function loadPlayer(player)
	local guid = player:getGuid()
	local day = B.day(os.time(), cfg)
	-- drop unfinished contracts of past days and history older than two weeks
	db.asyncQuery(string.format("DELETE FROM `%s` WHERE `player_id` = %d AND ((`status` = 0 AND `day` < %d) OR `day` < %d)",
		TABLE, guid, day, Chaos.dayKey(os.time() - 15 * 86400)))
	local entries = {}
	for _, row in ipairs(Chaos.select(string.format(
		"SELECT `contract`, `monster`, `progress`, `required`, `status`, `mc` FROM `%s` WHERE `player_id` = %d AND `day` = %d",
		TABLE, guid, day), {{"contract", "s"}, {"monster", "s"}, {"progress", "n"}, {"required", "n"}, {"status", "n"}, {"mc", "n"}})) do
		entries[row.contract] = {key = row.contract, day = day, monster = row.monster, progress = row.progress,
			required = row.required, status = row.status, mc = row.mc}
		local c = B.board().byKey[row.contract] -- rolls it when this is the first login of the server (O1168)
		local e = entries[row.contract]
		if c then
			replaceImpossible(player, e, B.forPlayer(player, c) or c, day)
		end
		if c and e.status == 0 and type(e.monster) == "string" and e.monster:lower() ~= c.name:lower() then
			B.anyReroll = true -- a rerolled contract: kills of monsters off the board count too (B.onKill)
		end
	end
	local week = B.week(os.time(), cfg)
	local st = {day = day, week = week, entries = entries, weekDone = weekDone(guid, week)}
	B.players[guid] = st
	return st
end
B.loadPlayer = loadPlayer -- (GM / test use: reloads a player's contracts from the database)

local function stateOf(player)
	local st = B.players[player:getGuid()]
	local day = B.day(os.time(), cfg)
	if not st then
		return loadPlayer(player)
	end
	if st.day ~= day then
		-- the board rolled: contracts of the old day expire
		B.expire(st.entries, day)
		local week = B.week(os.time(), cfg)
		if week ~= st.week then
			st.week, st.weekDone = week, weekDone(player:getGuid(), week)
		end
		st.day = day
	end
	return st
end

-- ---------------------------------------------------------------- window
local function contractView(player, c, st)
	local e = st.entries[c.key]
	local closed
	if e then
		c = B.overrideOf(c, e, B.poolEntry) -- a rerolled contract shows its own monster and count
	else
		local mine, none = B.forPlayer(player, c) -- O1262: what this character gets, seen before it is taken
		closed = mine and mine.closed or none and none.closed or nil
		c = mine or c
	end
	local outfit = {type = c.look}
	if c.outfit then
		for k, v in pairs(c.outfit) do
			outfit[k] = v
		end
	end
	-- the level shown is the HUNTING level (owner 2026-10-27): the pool level x baseLevelMult (1 since 2026-10-28, O285), as the pace layer reads it
	local shown = c.level
	if tonumber(c.level) and ChaosPaceCore and ChaosPaceCore.entryLevel then
		local okL, lv = pcall(ChaosPaceCore.entryLevel, ChaosPaceConfig or dofile("data/scripts/chaos/pace_config.lua"), c)
		if okL and tonumber(lv) and tonumber(lv) > 0 then
			shown = lv
		end
	end
	return {
		key = c.key, type = c.type, name = c.name, count = c.count, tier = c.tier, level = shown,
		look = c.look, outfit = outfit, reward = B.rewardFor(player, c),
		state = not e and "open" or (e.status == 1 and "done" or "active"),
		progress = e and e.progress or 0,
		closed = closed -- the board's monster, in a zone this character has not opened: the contract shown takes its place
	}
end

-- open = true: the client shows the window (menu, !bounty); otherwise it only refreshes an open window
function B.sendBoard(player, open)
	local board = B.board()
	local st = stateOf(player)
	local level = player:getLevel()
	local visible, own = B.visibleBands(level, cfg)
	local bands, swapped = {}, 0
	for _, i in ipairs(visible) do
		local band = board.bands[i]
		local list = {}
		for _, c in ipairs(band.contracts) do
			local v = contractView(player, c, st)
			list[#list + 1] = v
			swapped = swapped + (v.closed and 1 or 0)
		end
		bands[#bands + 1] = {index = i, label = band.label, own = (i == own), contracts = list}
	end
	local now = os.time()
	Chaos.send(player, OPCODE, "board", {
		day = board.day,
		nextIn = math.max(0, B.nextRoll(now, cfg) - now),
		band = own,
		active = B.activeCount(st.entries, board.day),
		maxActive = cfg.maxActive,
		rerolls = rerollsOf(player),
		open = open and true or false,
		week = {done = st.weekDone, need = cfg.weeklyNeed,
			claimed = player:getStorageValue(Chaos.storage.bountyWeekBonus) == B.week(now, cfg)},
		bands = bands
	})
	if open and swapped > 0 and st.toldClosed ~= board.day then
		st.toldClosed = board.day
		player:sendTextMessage(MESSAGE_STATUS_DEFAULT or MESSAGE_STATUS_SMALL, Chaos.t(player,
			"%d contracts of today ask for monsters of zones you have not opened. Your board shows the ones you get instead, for free.", swapped))
	end
end

local function notify(player, message, look)
	player:sendExtendedOpcode(ChaosOpcodes.notifications, json.encode({action = "bounty", message = message,
		monsterLookType = (look and look > 0) and look or nil}))
end

-- ---------------------------------------------------------------- rewards
local function giveStack(player, id, count)
	if count <= 0 then
		return false
	end
	local rest = count - Chaos.giveItem(player, id, count)
	if rest <= 0 then
		return false
	end
	local inbox = player:getInbox()
	while inbox and rest > 0 do
		local n = math.min(rest, 100)
		inbox:addItem(id, n, INDEX_WHEREEVER or -1, FLAG_NOLIMIT)
		rest = rest - n
	end
	return true
end

local function giveWeekly(player, bandIndex)
	local r = B.weeklyReward(bandIndex, cfg)
	local chest = Game.createItem(cfg.weeklyChestId, 1)
	if not chest then
		return
	end
	if cfg.weeklyChestName then
		chest:setAttribute(ITEM_ATTRIBUTE_NAME, cfg.weeklyChestName)
	end
	local container = Container(chest:getUniqueId())
	-- the chest holds only a few stacks (a present: 5): what does not fit goes to the backpack / inbox afterwards
	local overflow = {}
	local function put(id, count)
		if not container:addItem(id, count) then
			overflow[#overflow + 1] = {id = id, count = count}
		end
	end
	if r.chaos > 0 then
		put(cfg.items.chaos, r.chaos)
	end
	if r.divine > 0 then
		put(cfg.items.divine, r.divine)
	end
	local extra = {}
	for _, e in ipairs(cfg.weeklyExtra or {}) do
		put(e.id, e.count)
		extra[#extra + 1] = string.format(", %d %s", e.count, e.name)
	end
	-- gems (data/lib/chaos_gems_config.lua rewards.bountyWeekly)
	local gems = ChaosGems and ChaosGems.rewardGems("bountyWeekly", {band = bandIndex}) or {}
	for _, g in ipairs(gems) do
		put(g.id, g.count)
	end
	if #gems > 0 then
		extra[#extra + 1] = ", " .. ChaosGems.listText(gems)
	end
	local inbox = false
	if player:addItemEx(chest, false) ~= RETURNVALUE_NOERROR then
		local box = player:getInbox()
		if box then
			box:addItemEx(chest, INDEX_WHEREEVER or -1, FLAG_NOLIMIT)
			inbox = true
		end
	end
	for _, o in ipairs(overflow) do
		inbox = giveStack(player, o.id, o.count) or inbox
	end
	player:setStorageValue(Chaos.storage.bountyWeekBonus, B.week(os.time(), cfg))
	local text = Chaos.t(player, "Weekly bounty bonus: a %s with %d Orbs of Upheaval and %d Orbs of Fate%s.%s",
		cfg.weeklyChestName or Chaos.t(player, "chest"), r.chaos, r.divine, table.concat(extra),
		inbox and Chaos.t(player, " It is in your inbox.") or "")
	player:sendTextMessage(MESSAGE_EVENT_ADVANCE, text)
	notify(player, text)
end

local function payContract(player, c, e)
	if e.mc == 1 and not cfg.mcReward then
		player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player,
			"Bounty completed: %s. Another character from your connection was online during the hunt: no reward.", c.name))
		return false
	end
	local r = B.rewardFor(player, c)
	if r.gold > 0 then
		player:setBankBalance(player:getBankBalance() + r.gold)
	end
	local inbox = giveStack(player, cfg.items.chaos, r.chaos)
	inbox = giveStack(player, cfg.items.divine, r.divine) or inbox
	-- gems (data/lib/chaos_gems_config.lua rewards.bounty: chance by contract type, quality by the level band)
	local gems = ChaosGems and ChaosGems.rewardGems("bounty", {type = c.type, band = c.band}) or {}
	for _, g in ipairs(gems) do
		inbox = giveStack(player, g.id, g.count) or inbox
	end
	-- spell support runes (data/lib/chaos_supports_config.lua rewards.bounty)
	local runes = ChaosSupports and ChaosSupports.rewardRunes("bounty", {type = c.type, band = c.band}) or {}
	for _, g in ipairs(runes) do
		inbox = giveStack(player, g.id, g.count) or inbox
	end
	if r.exp > 0 then
		-- the stage is already in r.exp (B.rewardFor); addExperience adds it as it is, no bonus, as the board showed
		player:addExperience(r.exp, true)
	end
	local parts = {}
	if r.gold > 0 then
		parts[#parts + 1] = Chaos.t(player, "%s gold (bank)", r.gold)
	end
	if r.chaos > 0 then
		parts[#parts + 1] = r.chaos .. (r.chaos > 1 and " Orbs of Upheaval" or " Orb of Upheaval")
	end
	if r.divine > 0 then
		parts[#parts + 1] = r.divine .. (r.divine > 1 and " Orbs of Fate" or " Orb of Fate")
	end
	if #gems > 0 then
		parts[#parts + 1] = ChaosGems.listText(gems)
	end
	if #runes > 0 then
		parts[#parts + 1] = ChaosSupports.listText(runes)
	end
	if r.exp > 0 then
		parts[#parts + 1] = Chaos.t(player, "%s experience", r.exp)
	end
	player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player, "Bounty completed: %s. Reward: %s.%s", c.name,
		table.concat(parts, ", "), inbox and Chaos.t(player, " Your backpack was full: the orbs are in your inbox.") or ""))
	if not (ChaosGapFx and ChaosGapFx.on(player, "bounty")) then -- O606
		player:getPosition():sendMagicEffect(CONST_ME_FIREWORK_YELLOW)
	end
	if ChaosRift and ChaosRift.onBountyPaid then
		ChaosRift.onBountyPaid(player, c) -- a chance of a tier-1 Rift Key (rift_config.lua bountyKey)
	end
	return true
end

-- ---------------------------------------------------------------- accept / abandon
local function accept(player, key)
	if type(key) ~= "string" then
		return
	end
	local board = B.board()
	local st = stateOf(player)
	local ok, c = B.canAccept(board, st.entries, key, (B.visibleBands(player:getLevel(), cfg)), cfg)
	if not ok then
		player:sendCancelMessage(Chaos.tx(player, c))
		B.sendBoard(player)
		return
	end
	local mine, none = B.forPlayer(player, c)
	if not mine then
		player:sendCancelMessage(Chaos.t(player, "%s lives in a zone you have not opened, and no other monster fits this contract.", none.closed))
		return
	end
	if mine ~= c then
		c = mine
		B.anyReroll = true -- the kills of a monster off the board count too (B.onKill)
	end
	local now = os.time()
	local mc = Chaos.isMultiClient(player) and 1 or 0
	st.entries[key] = {key = key, day = board.day, monster = c.name, progress = 0, required = c.count, status = 0, mc = mc}
	db.asyncQuery(string.format("INSERT INTO `%s` (`player_id`, `day`, `contract`, `monster`, `progress`, `required`, " ..
		"`status`, `mc`, `accepted_at`) VALUES (%d, %d, %s, %s, 0, %d, 0, %d, %d) ON DUPLICATE KEY UPDATE `monster` = VALUES(`monster`), `progress` = 0, " ..
		"`required` = VALUES(`required`), `status` = 0, `mc` = VALUES(`mc`), `accepted_at` = VALUES(`accepted_at`)",
		TABLE, player:getGuid(), board.day, db.escapeString(key), db.escapeString(c.name), c.count, mc, now))
	local what = c.type == "elite" and string.format("%d %s+ %s", c.count, c.tier, c.name)
		or string.format("%d x %s", c.count, c.name)
	player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, "Bounty accepted: %s. It expires at the next roll.", what))
	if mc == 1 and not cfg.mcReward then
		player:sendTextMessage(MESSAGE_EVENT_ADVANCE,
			Chaos.t(player, "Another character from your connection is online: you may hunt, but this contract will pay no reward."))
	end
	B.sendBoard(player)
end

local function reroll(player, key)
	local st = stateOf(player)
	local board = B.board()
	local e = type(key) == "string" and st.entries[key]
	local c = e and board.byKey[key]
	if not c or e.status ~= 0 or e.day ~= board.day then
		return
	end
	if rerollsOf(player) < 1 then
		player:sendCancelMessage(Chaos.t(player, "You have no bounty reroll."))
		return
	end
	local avoid = {}
	for _, bc in ipairs((board.bands[c.band] or {}).contracts or {}) do
		avoid[bc.name:lower()] = true
	end
	for k, oe in pairs(st.entries) do
		if k ~= key and type(oe.monster) == "string" then
			avoid[oe.monster:lower()] = true
		end
	end
	if type(e.monster) == "string" then
		avoid[e.monster:lower()] = true
	end
	local _, open = swapsFor(player) -- a bought reroll gives no monster of a closed zone either (O1262)
	local rand = B.rng(os.time() + player:getGuid() * 7 + rerollsOf(player))
	local held = B.overrideOf(c, e, B.poolEntry)
	local nc
	if open then
		nc = B.openContract(held, cfg, open, avoid, rand)
	else
		nc = B.rerollContract(held, cfg, B.pool, avoid, rand)
	end
	if not nc then
		player:sendCancelMessage(Chaos.t(player, "No other monster fits this contract."))
		return
	end
	player:setStorageValue(cfg.rerollStorage, rerollsOf(player) - 1)
	e.monster, e.required, e.progress = nc.name, nc.count, 0
	B.anyReroll = true
	db.asyncQuery(string.format("UPDATE `%s` SET `monster` = %s, `required` = %d, `progress` = 0 WHERE `player_id` = %d AND " ..
		"`day` = %d AND `contract` = %s", TABLE, db.escapeString(nc.name), nc.count, player:getGuid(), e.day, db.escapeString(key)))
	player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, "Bounty rerolled: now %d x %s.", nc.count, nc.name))
	B.sendBoard(player)
end

local function abandon(player, key)
	local st = stateOf(player)
	local e = type(key) == "string" and st.entries[key]
	if not e or e.status ~= 0 then
		return
	end
	st.entries[key] = nil
	db.asyncQuery(string.format("DELETE FROM `%s` WHERE `player_id` = %d AND `day` = %d AND `contract` = %s",
		TABLE, player:getGuid(), e.day, db.escapeString(key)))
	player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, "Bounty abandoned: %s.", e.monster))
	B.sendBoard(player)
end

-- ---------------------------------------------------------------- kills
-- direct: the player made the kill (not only a party member in range)
local function creditKill(player, c, tierName, direct)
	local st = stateOf(player)
	local e = st.entries[c.key]
	if not e or e.status ~= 0 or e.day ~= B.current.day then
		return
	end
	-- a party member below the contract band's min level gets no credit for others' kills (bounty_core.lua B.partyCounts)
	if not direct and not B.partyCounts(c, cfg, player:getLevel()) then
		return
	end
	-- a rerolled contract counts its own monster only (c is the board's contract or the player's override)
	if type(e.monster) == "string" and e.monster:lower() ~= c.name:lower() then
		return
	end
	if e.mc == 0 and Chaos.isMultiClient(player) then
		e.mc = 1
	end
	local crossed, done = B.addKill(e, cfg.progressNotices)
	if not crossed then
		return
	end
	db.asyncQuery(string.format("UPDATE `%s` SET `progress` = %d, `status` = %d, `mc` = %d, `completed_at` = %d " ..
		"WHERE `player_id` = %d AND `day` = %d AND `contract` = %s", TABLE, e.progress, e.status, e.mc,
		done and os.time() or 0, player:getGuid(), e.day, db.escapeString(c.key)))
	Chaos.send(player, OPCODE, "progress", {key = c.key, progress = e.progress, count = e.required,
		state = done and "done" or "active"})
	if done then
		local paid = payContract(player, c, e)
		notify(player, Chaos.t(player, "Bounty completed: %s (%d/%d).%s", c.name, e.progress, e.required,
			paid and "" or Chaos.t(player, " No reward (multi-client).")), c.look)
		if paid then
			e.justPaid = true -- factions.lua onBounty pays the reputation of this contract, not of the day's earlier ones (O1168)
			if ChaosLeaderboard and ChaosLeaderboard.record then ChaosLeaderboard.record("bounty", player, 1) end -- leaderboard.lua
			e.justPaid = nil
			if ChaosCharms and ChaosCharms.onSource then -- a charm drop (charms.lua)
				pcall(ChaosCharms.onSource, player, "bounty", {level = player:getLevel()})
			end
			st.weekDone = st.weekDone + 1
			local week = B.week(os.time(), cfg)
			if st.weekDone >= cfg.weeklyNeed and player:getStorageValue(Chaos.storage.bountyWeekBonus) ~= week then
				giveWeekly(player, B.bandOf(player:getLevel(), cfg))
			end
		end
		B.sendBoard(player)
		return
	end
	player:sendTextMessage(MESSAGE_STATUS_DEFAULT or MESSAGE_STATUS_SMALL,
		Chaos.t(player, "Bounty: %s %d/%d.", c.name, e.progress, e.required))
	for _, pct in ipairs(crossed) do
		player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, "Bounty %s: %d%% done (%d/%d).", c.name, pct, e.progress,
			e.required))
		if pct == 50 then
			notify(player, Chaos.t(player, "Bounty halfway: %s %d/%d.", c.name, e.progress, e.required), c.look)
		end
	end
end

local function playerOf(creature)
	if not creature then
		return nil
	end
	if creature:isPlayer() then
		return creature
	end
	local master = creature:getMaster()
	if master and master:isPlayer() then
		return master
	end
	return nil
end

function B.onKill(creature, killer, mostDamageKiller)
	-- a husk of a dense rift gives no kill credit (rift.lua, server/README.md "Rifts", Density)
	if ChaosRift and ChaosRift.isHusk and ChaosRift.isHusk(creature) then
		return
	end
	local board = B.board()
	local name = typeNameOf(creature):lower()
	local list = board.byName[name] or {}
	-- rerolled contracts hunt monsters that may not be on the board: their holders are checked below
	if #list == 0 and not B.anyReroll then
		return
	end
	local id = creature:getId()
	local dead = ChaosTierDead and ChaosTierDead[id]
	local tier = dead and dead.tier or (ChaosTierOf and ChaosTierOf(creature)) or "normal"
	local killers, seen = {}, {}
	for _, k in ipairs({playerOf(killer), playerOf(mostDamageKiller)}) do
		if k and not seen[k:getId()] then
			seen[k:getId()] = true
			killers[#killers + 1] = k
		end
	end
	if #killers == 0 then
		return
	end
	local credited = B.credit(killers, function(p)
		local party = p:getParty()
		if not party then
			return nil
		end
		local members = party:getMembers()
		members[#members + 1] = party:getLeader()
		return members
	end, function(p) return p:getPosition() end, cfg.partyRange, function(p) return p:getId() end)
	for _, c in ipairs(list) do
		if B.matches(c, typeNameOf(creature), tier) then
			for _, p in ipairs(credited) do
				creditKill(p, c, tier, seen[p:getId()] == true)
			end
		end
	end
	for _, p in ipairs(credited) do
		local st = B.players[p:getGuid()]
		for key, e in pairs(st and st.entries or {}) do
			local c = board.byKey[key]
			if e.status == 0 and c and type(e.monster) == "string" and e.monster:lower() == name
					and c.name:lower() ~= name then
				local own = B.overrideOf(c, e, B.poolEntry)
				if B.matches(own, name, tier) then
					creditKill(p, own, tier, seen[p:getId()] == true)
				end
			end
		end
	end
end

-- ---------------------------------------------------------------- what a person sees (the tester bots, O599)
-- For the tester bots' `!tester bounty` (tools/tester_helper.lua checks that the asker is a tester): the contracts of the visible bands that
-- a hunt mark lists (B.testerCandidates: the smallest first, with where they spawn), the contracts the character holds with their progress,
-- and for the first one held `guide` (B.guide: the nearest living monster of that name within 40 tiles, else the hunt mark). Reads only.
-- `name` (optional) answers "where does monster X spawn" for any monster: the marks that list it and the nearest one.
function B.probe(player, name)
	local pos = player:getPosition()
	local at = {x = pos.x, y = pos.y, z = pos.z}
	local marks = ChaosPoi and ChaosPoi.all or {}
	local board = B.board()
	local st = stateOf(player)
	local out = {level = player:getLevel(), pos = at, day = board.day, maxActive = cfg.maxActive, active = {}, candidates = {}}
	local visible, contracts = B.visibleBands(player:getLevel(), cfg), {}
	for _, bi in ipairs(visible) do
		for _, c in ipairs(board.bands[bi] and board.bands[bi].contracts or {}) do
			contracts[#contracts + 1] = B.forPlayer(player, c)
		end
	end
	local taken, first = {}, nil
	for key, e in pairs(st.entries) do
		if e.day == board.day then
			taken[key] = true
			local held = board.byKey[key]
			local row = {key = key, name = e.monster, progress = e.progress, required = e.required, status = e.status,
				type = held and held.type or nil, tier = held and held.tier or nil}
			out.active[#out.active + 1] = row
			if e.status == 0 and not first then
				first = row
			end
		end
	end
	table.sort(out.active, function(a, b) return a.key < b.key end)
	for _, kind in ipairs({"hunt", "elite", "boss"}) do
		local list = kind == "hunt" and out.candidates or {}
		for i, c in ipairs(B.testerCandidates(contracts, taken, marks, player:getLevel(), at, kind)) do
			if i > 6 then
				break
			end
			list[#list + 1] = {key = c.key, name = c.name, count = c.count, level = c.level, distance = c.distance, tier = c.tier,
				mark = {x = c.mark.x, y = c.mark.y, z = c.mark.z, n = c.mark.n}}
		end
		if kind ~= "hunt" then
			out[kind] = list -- out.elite, out.boss (O650)
		end
	end
	-- the nearest living monster of a name within `radius` tiles on the bot's floor; with `rank` the ones of that tier or better come first (an
	-- elite contract); `crowd` counts the players (not testers) within 40 tiles of it
	local function nearestMonster(monsterName, center, radius, rank)
		local best, bd, bestRank
		for _, cr in ipairs(Game.getSpectators(Position(center.x, center.y, center.z), false, false, radius, radius, radius, radius) or {}) do
			if cr:isMonster() and not cr:getMaster() and typeNameOf(cr):lower() == monsterName:lower() then
				local p = cr:getPosition()
				if p.z == pos.z then
					local d = math.max(math.abs(p.x - pos.x), math.abs(p.y - pos.y))
					local good = rank == nil or (B.TIER_RANK[(ChaosTierOf and ChaosTierOf(cr)) or "normal"] or 0) >= rank
					if not bd or (good and not bestRank) or (good == bestRank and d < bd) then
						best, bd, bestRank = {x = p.x, y = p.y, z = p.z}, d, good
					end
				end
			end
		end
		return best, bestRank
	end
	local function playersNear(center, radius)
		local n = 0
		for _, cr in ipairs(Game.getSpectators(Position(center.x, center.y, center.z), false, true, radius, radius, radius, radius) or {}) do
			if cr:isPlayer() and cr ~= player and cr:getId() ~= player:getId() and not (Chaos.isTester and Chaos.isTester(cr)) then
				n = n + 1
			end
		end
		return n
	end
	if first then
		table.sort(out.active, function(a, b) return a.key < b.key end)
		local isBoss = first.type == "boss"
		local mark = B.nearestMark(isBoss and B.bossMarks(marks, first.name) or B.spawnMarks(marks, first.name), at)
		local monster, elite = nearestMonster(first.name, at, 20, first.type == "elite" and (B.TIER_RANK[first.tier] or 1) or nil)
		local crowded
		if isBoss then
			local c = monster or mark
			crowded = c ~= nil and playersNear(c, 40) > 0 or playersNear(at, 40) > 0
		end
		out.guide = B.guide({active = first, pos = at, mark = mark, monster = monster, reach = 5, crowded = crowded})
		out.target = first.key
		out.eliteInSight = first.type == "elite" and elite or nil
	end
	if type(name) == "string" and name ~= "" then
		local list = B.spawnMarks(marks, name)
		local mark, d = B.nearestMark(list, at)
		out.where = {name = name, marks = #list, nearest = mark and {x = mark.x, y = mark.y, z = mark.z, n = mark.n} or nil, distance = d}
	end
	return out
end

local death = CreatureEvent("ChaosBountyDeath")
function death.onDeath(creature, corpse, killer, mostDamageKiller, lastHitUnjustified, mostDamageUnjustified)
	B.onKill(creature, killer, mostDamageKiller)
	return true
end
death:register()

-- only monsters of the pool get the death event
local spawn = EventCallback
spawn.onSpawn = function(self, position, startup, artificial)
	if B.names[typeNameOf(self):lower()] and not self:getMaster() then
		self:registerEvent("ChaosBountyDeath")
	end
	return true
end
spawn:register()

-- the zones of the monsters are read before anyone is online (campaign.lua has its data by then)
local start = GlobalEvent("ChaosBountyStartup")
function start.onStartup()
	mapActs()
	mapText = nil -- a world without campaign data has no closed zone
	return true
end
start:register()

-- ---------------------------------------------------------------- the daily roll
local roll = GlobalEvent("ChaosBountyRoll")
function roll.onThink(interval)
	local before = B.current and B.current.day
	local board = B.board()
	if before and before ~= board.day then
		for _, player in ipairs(Game.getPlayers()) do
			stateOf(player)
			player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player, "The bounty board has new contracts (Adventure > Bounty Board)."))
		end
	end
	return true
end
roll:interval(60000)
roll:register()

-- ---------------------------------------------------------------- events
local login = CreatureEvent("ChaosBountyLogin")
function login.onLogin(player)
	player:registerEvent("ChaosBountyExtended")
	player:registerEvent("ChaosBountyLogout")
	loadPlayer(player)
	return true
end
login:type("login")
login:register()

local logout = CreatureEvent("ChaosBountyLogout")
function logout.onLogout(player)
	B.players[player:getGuid()] = nil
	return true
end
logout:type("logout")
logout:register()

local ext = CreatureEvent("ChaosBountyExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local msg = Chaos.decode(buffer)
	if not msg then
		return
	end
	-- per action (ratelimit.lua): requests that hit the database cannot be flooded
	if Chaos.limited and Chaos.limited(player, "bounty." .. tostring(msg.action), 300) then
		return
	end
	local data = type(msg.data) == "table" and msg.data or {}
	if msg.action == "open" then
		B.sendBoard(player, true)
	elseif msg.action == "accept" then
		accept(player, data.key)
	elseif msg.action == "abandon" then
		abandon(player, data.key)
	elseif msg.action == "reroll" then
		reroll(player, data.key)
	end
end
ext:type("extendedopcode")
ext:register()

