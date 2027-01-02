-- The Slaughtering Grounds (O1177): waves of monsters from four gates. Rules: slaughter_core.lua; numbers:
-- slaughter_config.lua; tables: sql/chaos_slaughter.sql; tests: tests/slaughter_test.lua; client: game_slaughter;
-- overview: server/README.md "Slaughtering Grounds (O1177)".
--
--   the arena   built at runtime with Game.createTile, one of maxSlots side by side, dressed by arenalook_core.lua
--   a wave      its monsters come through the four gates and walk to the players. They are monsters of the Infinity Tower's
--               floor of the wave's level (ChaosTowerRun.dress): health, hits, level and loot follow that floor
--   the loot    swept out of every corpse into the locked bag of one player after the other, before any autoloot sees it
--   a rest      every restEvery waves: each player may stop with the whole bag, the leader takes one of three curses and
--               the rest go on; no answer in restTime is a stop. A fall, the Leave button in a wave, a logout or a wave out
--               of time leaves keepFall of the bag
--   the gifts   every card of a curse holds an item of its own for each player (S.gift): shown whole, locked when it is taken
--   the pay     goes through chaos_slaughter_pending: a dead or absent character finds it at the next login; a copy of the bag waits there
--               from every rest on, for a crash of the server (O1255)
--
-- Protocol (JSON {action, data}) on ChaosOpcodes.slaughter:
--   client -> server  query {} | enter {} | leave {} | stop {} | take {i}
--   server -> client  info {...}   the window: rules, my best results, the four ladders
--                     hud {...}    the run: wave, monsters left, clocks, the bag, the curses
--                     rest {...}   the choice of a rest: the three curses, who chooses, the bag
--                     hide {}      no run any more      done {...}   the result
-- Lua 5.1 / LuaJIT compatible.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
if not ChaosTowerBalanceCore then
	dofile("data/scripts/chaos/infinitytower_balance_core.lua")
end
if not ChaosArenaLook then
	dofile("data/scripts/chaos/arenalook_core.lua")
end
if not ChaosDarkTiles then
	dofile("data/lib/chaos_dark_tiles.lua")
end
if not ChaosItemCodec then
	dofile("data/scripts/chaos/item_codec.lua")
end
ChaosSlaughterConfig = dofile("data/scripts/chaos/slaughter_config.lua")
dofile("data/scripts/chaos/slaughter_core.lua")

ChaosSlaughter = ChaosSlaughter or {}
local X = ChaosSlaughter
local S = ChaosSlaughterCore
local B = ChaosTowerBalanceCore
local cfg = ChaosSlaughterConfig
local OPCODE = ChaosOpcodes.slaughter
local T_BEST = Chaos.tables.slaughter
local T_PAY = Chaos.tables.slaughterPending
local CENTER = math.floor(cfg.inner / 2) + 1

-- the runs live on the global: a /reload in the middle of a run must still know them
X.live = X.live or {runs = {}, runOf = {}, monsterRun = {}, built = {}, asked = {}, count = 0}
local L = X.live

local function towerBalance()
	return ChaosTowerBalance or dofile("data/scripts/chaos/infinitytower_balance_config.lua")
end

local function log(text)
	print("[Chaos slaughter] " .. text)
end

local function rarityOf(item)
	return tonumber(item:getCustomAttribute("rarity")) or 0
end

local function isTester(player)
	return Chaos.isTester ~= nil and Chaos.isTester(player) and true or false
end

-- ------------------------------------------------------------------ the arena
local function at(slot, dx, dy) -- 0 .. inner + 1; 0 and inner + 1 are walls
	local b = cfg.arenaBase
	return Position(b.x + slot * cfg.slotSpacing + dx, b.y + dy, b.z)
end

function X.inArena(pos)
	local b = cfg.arenaBase
	return pos.z == b.z and pos.y >= b.y and pos.y <= b.y + cfg.inner + 1
		and pos.x >= b.x and pos.x <= b.x + cfg.maxSlots * cfg.slotSpacing
end

-- the four gates: the middle of each wall, one tile inside
local GATES = {{CENTER, 1}, {cfg.inner, CENTER}, {CENTER, cfg.inner}, {1, CENTER}}

local function lookOf(n)
	local A, l = ChaosArenaLook, cfg.look
	local theme = A.theme(l.themes[n % #l.themes + 1], A.darkIds)
	local variant = math.floor(n / #l.themes) % l.variants + 1
	return A.cached("slaughter:" .. theme.name .. ":" .. variant, function()
		local keep, roads = {{x = CENTER, y = CENTER, r = l.keepRadius}}, {}
		for _, g in ipairs(GATES) do
			keep[#keep + 1] = {x = g[1], y = g[2], r = 1}
			roads[#roads + 1] = {from = {x = g[1], y = g[2]}, to = {x = CENTER, y = CENTER}}
		end
		return {tiles = A.rectTiles(1, 1, cfg.inner, cfg.inner), theme = theme, seed = 700 + variant, mirror = true, keep = keep,
			roads = roads, cover = l.cover, lights = l.lights, wallSize = theme.wallSize or (A.wallSetOf(theme) or {}).size}
	end)
end
X.look = lookOf

local function eachTile(fn)
	local last = cfg.inner + 1
	for dx = 0, last do
		for dy = 0, last do
			fn(dx, dy, dx == 0 or dy == 0 or dx == last or dy == last)
		end
	end
end

local function build(slot, look)
	local A, last = ChaosArenaLook, cfg.inner + 1
	local set = look.walls or not look.wallId and A.WALL_SETS[cfg.walls] or nil
	local function isWall(dx, dy)
		return dx >= 0 and dy >= 0 and dx <= last and dy <= last and (dx == 0 or dy == 0 or dx == last or dy == last)
	end
	if not L.built[slot] then
		local taken
		eachTile(function(dx, dy)
			if Tile(at(slot, dx, dy)) then
				taken = at(slot, dx, dy)
			end
		end)
		if taken then
			return false, string.format("tile %d,%d,%d of slot %d already exists in the map", taken.x, taken.y, taken.z, slot)
		end
	end
	eachTile(function(dx, dy, wall)
		local pos = at(slot, dx, dy)
		local tile = Game.createTile(pos, true)
		if tile and wall then
			if not tile:getGround() then
				Game.createItem(cfg.groundId, 1, pos)
			end
			local id = set and A.wallPieceId(set, isWall, dx, dy) or look.wallId
			if id and not tile:getItemById(id) then
				Game.createItem(id, 1, pos)
			end
		end
	end)
	A.paint(look, cfg.arenaBase.z, at(slot, 0, 0).x, at(slot, 0, 0).y)
	eachTile(function(dx, dy, wall)
		local tile = not wall and Tile(at(slot, dx, dy))
		if tile and not tile:getGround() then
			Game.createItem(cfg.groundId, 1, at(slot, dx, dy)) -- never a hole
		end
	end)
	L.built[slot] = true
	return true
end

local function clear(slot)
	eachTile(function(dx, dy)
		local tile = Tile(at(slot, dx, dy))
		if not tile then
			return
		end
		for _, c in ipairs(tile:getCreatures() or {}) do
			if c:isMonster() then
				c:remove()
			end
		end
		for _, item in ipairs(tile:getItems() or {}) do
			item:remove()
		end
		local ground = tile:getGround()
		if ground and type(ground) ~= "number" and ground.remove then
			ground:remove()
		end
	end)
end

-- ------------------------------------------------------------------ talking to the players
local function send(player, action, data)
	if not (json and json.encode and player and player.sendExtendedOpcode) then
		return
	end
	local text = json.encode({action = action, data = data or {}})
	if Chaos.sendChunked then
		Chaos.sendChunked(player, OPCODE, text)
	else
		player:sendExtendedOpcode(OPCODE, text)
	end
end

local function each(run, fn)
	local ids = {}
	for id in pairs(run.players) do
		ids[#ids + 1] = id
	end
	table.sort(ids)
	for _, id in ipairs(ids) do
		local player, entry = Player(id), run.players[id]
		if player and entry then
			fn(player, entry)
		end
	end
end

local function say(run, text, ...)
	local args, n = {...}, select("#", ...)
	each(run, function(player)
		player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player, text, (unpack or table.unpack)(args, 1, n)))
	end)
end

local function runLeft(run)
	return math.max(0, run.startTime + cfg.runTimeLimit - os.time())
end

local function curseList(run)
	local out = {}
	for _, t in ipairs(run.taken) do
		local card = S.card(cfg, S.curse(cfg, t.key), t.rarity)
		out[#out + 1] = {k = card.key, r = card.rarity, v = card.value}
	end
	return out
end

local function hud(run, player, entry)
	local now = os.time()
	send(player, "hud", {w = run.wave, c = run.cleared, st = run.state, k = run.total - run.remaining, n = run.total,
		t = run.due and math.max(0, run.due - now) or 0, all = now - run.startTime, left = runLeft(run),
		boss = S.isBoss(cfg, run.state == "wait" and run.wave + 1 or run.wave), xp = run.mods.xp, loot = run.mods.loot,
		gold = entry.gold, items = #entry.bag, curses = curseList(run), rest = cfg.restEvery - run.cleared % cfg.restEvery})
end

local function pushHud(run)
	each(run, function(player, entry)
		hud(run, player, entry)
	end)
end

-- the best pieces of the bag for the rest window
local function best(entry, limit)
	local list = {}
	for i, e in ipairs(entry.bag) do
		list[i] = e
	end
	table.sort(list, function(a, b)
		if a.r ~= b.r then
			return a.r > b.r
		end
		return a.n > b.n
	end)
	local out = {}
	for i = 1, math.min(limit, #list) do
		local e = list[i]
		local it = ItemType(e.id)
		out[i] = {id = it and it.getClientId and it:getClientId() or 0, n = e.n, r = e.r, name = it and it:getName() or ""}
	end
	return out
end

local function sendRest(run, player, entry)
	local offers = {}
	for i, c in ipairs(run.offers) do
		local g = entry.gifts and entry.gifts[i]
		offers[i] = {k = c.key, side = c.side, r = c.rarity, v = c.value, xp = c.xp, loot = c.loot,
			item = g and {id = g.cid, name = g.name, r = g.e.r, kind = g.kind, tip = g.tip} or nil}
	end
	send(player, "rest", {w = run.cleared, s = math.max(1, run.due - os.time()), offers = offers, lead = run.leader == player:getId(),
		gold = entry.gold, items = #entry.bag, best = best(entry, 8), boss = S.isBoss(cfg, run.cleared + cfg.restEvery),
		xp = run.mods.xp, loot = run.mods.loot, fall = math.floor(cfg.keepFall * 100)})
end

-- ------------------------------------------------------------------ the pay
local function giveItem(player, item)
	if player:addItemEx(item, false) ~= RETURNVALUE_NOERROR then
		local inbox = player:getInbox()
		if inbox then
			inbox:addItemEx(item, INDEX_WHEREEVER or -1, FLAG_NOLIMIT)
		end
	end
end

local function giveStack(player, id, count)
	local rest = count - (Chaos.giveItem(player, id, count) or 0)
	local inbox = rest > 0 and player:getInbox() or nil
	while inbox and rest > 0 do
		local n = math.min(rest, 100)
		inbox:addItem(id, n, INDEX_WHEREEVER or -1, FLAG_NOLIMIT)
		rest = rest - n
	end
end

-- O1253: a row is dropped only once its items are saved with the character. The row's id and time go into two storages, saved in one
-- transaction with the items and the gold (player:save(), as market.lua does). A crash before the save leaves the row and a character without
-- the items: they come at the next login. A crash after it leaves the row and a character who carries its mark: only the row goes.
local MARK_ID, MARK_AT = Chaos.storage.slaughterPay, Chaos.storage.slaughterPay + 1

-- the character is saved, then the row dropped; false: the row stays and the next X.deliver tries again
local function settle(player, row)
	if not Chaos.saveCharacter(player) then
		log(string.format("%s was not saved: row %d stays", player:getName(), row.id))
		return false
	end
	return db.query(string.format("DELETE FROM `%s` WHERE `id` = %d", T_PAY, row.id)) and true or false
end

-- every waiting row of an online, living character
function X.deliver(player)
	if not player or player:getHealth() <= 0 then
		return 0
	end
	local rows = Chaos.select(string.format("SELECT `id`, `wave`, `keep`, `gold`, `items`, `created_at` FROM `%s` WHERE `player_id` = %d AND `held` = 0 ORDER BY `id`",
		T_PAY, player:getGuid()), {{"id", "n"}, {"wave", "n"}, {"keep", "n"}, {"gold", "n"}, {"items", "s"}, {"created_at", "n"}})
	for _, row in ipairs(rows) do
		if player:getStorageValue(MARK_ID) ~= row.id or player:getStorageValue(MARK_AT) ~= row.created_at then -- not given yet
			player:setStorageValue(MARK_ID, row.id)
			player:setStorageValue(MARK_AT, row.created_at)
			local ok, items = pcall(json.decode, row.items)
			items = ok and type(items) == "table" and items or {}
			if row.gold > 0 then
				player:setBankBalance(player:getBankBalance() + row.gold)
				if ChaosTelemetry and ChaosTelemetry.economy then
					pcall(ChaosTelemetry.economy, player, "faucet", "slaughter", row.gold)
				end
			end
			local given = 0
			for _, e in ipairs(items) do
				if e.c == "plain" then
					giveStack(player, e.id, e.n)
					given = given + 1
				else
					local item, why = ChaosItemCodec.decode(e.id, e.n, e.c, e.d)
					if item then
						if ChaosIdentify and ChaosIdentify.given then ChaosIdentify.given(player, item) end -- O1204: the first one is explained
						giveItem(player, item)
						given = given + 1
					else
						log(string.format("item %d of row %d of %s was not made: %s", e.id, row.id, player:getName(), tostring(why)))
					end
				end
			end
			player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player, "Slaughtering Grounds, wave %d: %s gold in your bank and %d item(s).",
				row.wave, Chaos.num and Chaos.num(player, row.gold) or row.gold, given))
		end
		if not settle(player, row) then
			break -- one mark: the next row waits until this one is settled
		end
	end
	return #rows
end

local function deliverLater(playerId)
	addEvent(function(id)
		local player = Player(id)
		if player then
			X.deliver(player)
		end
	end, 3000, playerId)
end

-- O1255: at every rest the locked loot is copied into a row of the same table with `held` = 1: a crash of the server pays the last copy, all of
-- it. The end of the run (a stop, a fall, a logout, a shutdown) turns that same row into the pay in one statement, so there is never a copy
-- and a pay for one run. A held row found at a login is of a run that a crash ended (a character has one run at a time, and leaving the
-- world ends it): release() makes it a pay. X.deliver reads only rows that are not held.
local function bagText(items)
	return db.escapeString(#items > 0 and json.encode(items) or "[]")
end

local function hold(entry, wave)
	local items, gold = S.share(entry.bag, entry.gold, 1)
	if #items == 0 and gold <= 0 then
		return
	end
	local ok
	if entry.held then
		ok = db.query(string.format("UPDATE `%s` SET `wave` = %d, `gold` = %d, `items` = %s WHERE `player_id` = %d AND `held` = 1",
			T_PAY, wave, gold, bagText(items), entry.guid))
	else
		ok = db.query(string.format("INSERT INTO `%s` (`player_id`, `wave`, `keep`, `gold`, `items`, `created_at`, `held`) VALUES (%d, %d, 100, %d, %s, %d, 1)",
			T_PAY, entry.guid, wave, gold, bagText(items), os.time()))
		entry.held = ok and true or nil
	end
	if not ok then
		log("the loot of character " .. entry.guid .. " at wave " .. wave .. " was not copied")
	end
end

local function release(guid)
	db.query(string.format("UPDATE `%s` SET `held` = 0 WHERE `player_id` = %d AND `held` = 1", T_PAY, guid))
end

local function store(entry, wave, keep)
	local items, gold = S.share(entry.bag, entry.gold, keep)
	local ok = true
	if #items == 0 and gold <= 0 then
		if entry.held then
			ok = db.query(string.format("DELETE FROM `%s` WHERE `player_id` = %d AND `held` = 1", T_PAY, entry.guid))
		end
		items, gold = {}, 0
	elseif entry.held then
		ok = db.query(string.format("UPDATE `%s` SET `wave` = %d, `keep` = %d, `gold` = %d, `items` = %s, `created_at` = %d, `held` = 0 " ..
			"WHERE `player_id` = %d AND `held` = 1", T_PAY, wave, math.floor(keep * 100), gold, bagText(items), os.time(), entry.guid))
	else
		ok = db.query(string.format("INSERT INTO `%s` (`player_id`, `wave`, `keep`, `gold`, `items`, `created_at`) VALUES (%d, %d, %d, %d, %s, %d)",
			T_PAY, entry.guid, wave, math.floor(keep * 100), gold, bagText(items), os.time()))
	end
	if not ok then
		log("the loot of character " .. entry.guid .. " could not be stored" .. (entry.held and ": the copy of the last rest is paid at the next login" or ""))
	end
	return #items, gold
end

-- ------------------------------------------------------------------ the ladders
local function season()
	return ChaosTower and ChaosTower.currentSeason and (ChaosTower.currentSeason()) or 1
end

local ROW = {{"player_id", "n"}, {"wave", "n"}, {"wave_time", "n"}, {"mark_time", "n"}, {"runs", "n"}}

local function myRow(guid, mode)
	return Chaos.select(string.format("SELECT `player_id`, `wave`, `wave_time`, `mark_time`, `runs` FROM `%s` WHERE `season` = %d AND " ..
		"`player_id` = %d AND `mode` = %d", T_BEST, season(), guid, mode), ROW)[1]
end

local function record(run, entry)
	if entry.tester or run.cleared < 1 then
		return
	end
	local mode, team = run.size > 1 and 1 or 0, db.escapeString(run.team)
	local old = myRow(entry.guid, mode) or {wave = 0, wave_time = 0, mark_time = 0}
	local set = {"`runs` = `runs` + 1", "`updated_at` = " .. os.time()}
	db.query(string.format("INSERT IGNORE INTO `%s` (`season`, `player_id`, `mode`) VALUES (%d, %d, %d)", T_BEST, season(), entry.guid, mode))
	if S.better("wave", {wave = run.cleared, time = run.clearedAt}, {wave = old.wave, time = old.wave_time}) then
		set[#set + 1] = string.format("`wave` = %d, `wave_time` = %d, `wave_run` = '%s', `wave_team` = %s", run.cleared, run.clearedAt, run.id, team)
	end
	if run.markAt and S.better("time", {time = run.markAt}, {time = old.mark_time}) then
		set[#set + 1] = string.format("`mark_time` = %d, `mark_run` = '%s', `mark_team` = %s", run.markAt, run.id, team)
	end
	db.query(string.format("UPDATE `%s` SET %s WHERE `season` = %d AND `player_id` = %d AND `mode` = %d", T_BEST, table.concat(set, ", "),
		season(), entry.guid, mode))
	X.boards = nil
end

-- the four ladders, read again at most once a minute and after a new result
local function boards()
	local b = X.boards
	if b and os.time() - b.at < 60 then
		return b.list
	end
	local list = {}
	for mode = 0, 1 do
		for _, k in ipairs({{"wave", "wave", "wave_time"}, {"time", "wave", "mark_time"}}) do
			local pre = k[1] == "time" and "mark" or "wave"
			local rows = Chaos.select(string.format("SELECT t.`player_id`, p.`name`, p.`group_id`, t.`%s` AS `w`, t.`%s` AS `s`, t.`%s_run` AS `run`, " ..
				"t.`%s_team` AS `team` FROM `%s` t JOIN `players` p ON p.`id` = t.`player_id` WHERE t.`season` = %d AND t.`mode` = %d AND " ..
				"t.`%s` > 0 AND p.`group_id` < 4 AND %s ORDER BY %s LIMIT 200", k[2], k[3], pre, pre, T_BEST, season(), mode, k[3],
				Chaos.notTesterSql("p"), k[1] == "time" and "`s` ASC" or "`w` DESC, `s` ASC"),
				{{"player_id", "n"}, {"name", "s"}, {"group_id", "n"}, {"w", "n"}, {"s", "n"}, {"run", "s"}, {"team", "s"}})
			for i, r in ipairs(rows) do
				rows[i] = {guid = r.player_id, name = r.name, group = r.group_id, wave = r.w, time = r.s, run = r.run, team = r.team}
			end
			if ChaosAntibot and ChaosAntibot.filterRanked then
				rows = ChaosAntibot.filterRanked(rows)
			end
			local out = {}
			for i, r in ipairs((S.board(rows, k[1], cfg.ladderRows))) do
				out[i] = {p = r.place, n = mode == 1 and r.team or r.name, w = r.wave, t = r.time}
			end
			list[(mode == 1 and "group_" or "solo_") .. k[1]] = out
		end
	end
	X.boards = {at = os.time(), list = list}
	return list
end

-- O1278: the client (DAT) id of an item type for the window's picture; nil when the server does not know the type
local function clientIdOf(id)
	local it = ItemType(id)
	if not it or not it.getClientId or (it.getId and it:getId() == 0) then
		return nil
	end
	local cid = it:getClientId()
	return cid and cid > 0 and cid or nil
end

-- the uniques only the grounds bring (chaos_unique_items.lua `grounds = true`), by level, for the window: {clientId, name}. All of them, whatever the
-- character's level: a card holds the ones of its level (X.giftPool). nil with the gifts off or none. A unique of another season stays out
function X.rewardItems(player)
	local own, out = {}, {}
	if not cfg.gift.enabled or not (ChaosLoot and ChaosLoot.uniqueList) then
		return nil
	end
	for _, e in ipairs(ChaosLoot.uniqueList() or {}) do
		local blocked = e.season and ChaosSeason and ChaosSeason.uniqueBlocked and ChaosSeason.uniqueBlocked(e.season, player)
		if e.grounds and not e.ascended and not blocked then
			own[#own + 1] = {id = e.id, name = e.name, level = tonumber(e.level) or 0}
		end
	end
	table.sort(own, function(a, b)
		if a.level ~= b.level then
			return a.level < b.level
		end
		return a.id < b.id
	end)
	for _, e in ipairs(own) do
		local cid = clientIdOf(e.id)
		if cid then
			out[#out + 1] = {clientId = cid, name = e.name}
		end
	end
	return #out > 0 and out or nil
end

function X.info(player)
	local mine = {}
	for mode = 0, 1 do
		local r = myRow(player:getGuid(), mode)
		mine[mode + 1] = r and {w = r.wave, t = r.wave_time, m = r.mark_time, runs = r.runs} or {w = 0, t = 0, m = 0, runs = 0}
	end
	send(player, "info", {min = cfg.minLevel, max = cfg.maxPlayers, bossEvery = cfg.bossEvery, restEvery = cfg.restEvery, mark = cfg.markWave,
		fall = math.floor(cfg.keepFall * 100), inside = L.runOf[player:getId()] ~= nil, mine = mine, boards = boards(), season = season(),
		rewardItems = X.rewardItems(player)})
end

-- ------------------------------------------------------------------ leaving a run
local endRun

local function count(run)
	local n = 0
	for _ in pairs(run.players) do
		n = n + 1
	end
	return n
end

local function newLeader(run)
	if run.leader and run.players[run.leader] then
		return
	end
	run.leader = nil
	for id in pairs(run.players) do
		if not run.leader or id < run.leader then
			run.leader = id
		end
	end
end

-- how: "stop" (the whole bag) or "fall" (keepFall); the engine moves a dead character itself (`stay`)
local function removePlayer(run, id, how, stay)
	local entry = run.players[id]
	if not entry then
		return
	end
	run.players[id] = nil
	L.runOf[id] = nil
	local keep = how == "stop" and cfg.keepStop or cfg.keepFall
	local items, gold = store(entry, run.cleared, keep)
	local okR, err = pcall(record, run, entry)
	if not okR then
		log("the result of character " .. entry.guid .. " was not written: " .. tostring(err))
	end
	local player = Player(id)
	if player then
		player:unregisterEvent("ChaosSlaughterDeath")
		player:unregisterEvent("ChaosSlaughterHealing")
		if not stay then
			local town = player:getTown()
			local out = entry.from
			if not out or X.inArena(out) or Chaos.instanceAt and Chaos.instanceAt(out) then
				out = town and town:getTemplePosition() or out
			end
			player:teleportTo(out)
			player:getPosition():sendMagicEffect(CONST_ME_TELEPORT)
		end
		send(player, "hide")
		send(player, "done", {w = run.cleared, t = run.clearedAt or 0, how = how, gold = gold, items = items, keep = math.floor(keep * 100),
			lost = #entry.bag > items and #entry.bag - items or 0})
		deliverLater(id)
	end
	newLeader(run)
	if count(run) == 0 then
		endRun(run)
	end
end

endRun = function(run, how)
	if run.ended then
		return
	end
	run.ended = true
	for id in pairs(run.players) do
		removePlayer(run, id, how or "fall")
	end
	for mid, r in pairs(L.monsterRun) do
		if r == run then
			L.monsterRun[mid] = nil
			ChaosTowerRun.release(mid)
		end
	end
	clear(run.slot)
	L.runs[run.slot] = nil
	if ChaosInstanceLimits then
		ChaosInstanceLimits.freed("slaughter", "the Slaughtering Grounds")
	end
end

-- a timer of a run that does nothing once the run has moved on
local function later(run, seconds, fn)
	run.seq = run.seq + 1
	run.due = os.time() + seconds
	addEvent(function(slot, seq, owner)
		local r = L.runs[slot]
		if r and r == owner and not r.ended and r.seq == seq then
			fn(r)
		end
	end, seconds * 1000, run.slot, run.seq, run)
end

-- ------------------------------------------------------------------ the waves
local function spawnAt(run, gate, i)
	local g = GATES[gate]
	local dx, dy = g[1], g[2]
	local side = math.floor(i / 4) % 3 - 1 -- three tiles wide
	if gate % 2 == 1 then
		dx = dx + side
	else
		dy = dy + side
	end
	return at(run.slot, dx, dy)
end

local function engage(run)
	for mid, r in pairs(L.monsterRun) do
		local monster = r == run and Monster(mid) or nil
		if monster and not monster:getTarget() then
			local near, dist
			each(run, function(player)
				local d = player:getHealth() > 0 and monster:getPosition():getDistance(player:getPosition()) or nil
				if d and (not dist or d < dist) then
					near, dist = player, d
				end
			end)
			if near then
				monster:selectTarget(near)
			end
		end
	end
end

local function engageTick(slot, wave, owner)
	local run = L.runs[slot]
	if run and run == owner and not run.ended and run.wave == wave and run.state == "wave" then
		pcall(engage, run)
		addEvent(engageTick, 1500, slot, wave, owner)
	end
end

local startWave

-- ------------------------------------------------------------------ the gifts of the curses
-- what may lie on this character's cards: uniques and set pieces of the right level, rolled pieces from the Gambler's pools
function X.giftPool(player)
	local G, K, U = ChaosGamble, ChaosGambleCore, ChaosUniqueEquip
	local level, pool = player:getLevel(), {gear = {}, set = {}, unique = {}, own = {}}
	local voc = player:getVocation()
	local name = voc and voc:getName() or ""
	for _, e in ipairs(ChaosLoot and ChaosLoot.uniqueList and ChaosLoot.uniqueList() or {}) do
		local lv = tonumber(e.level) or 0
		local fits = lv <= level and lv >= level * cfg.gift.levelFrom and (e.grounds or not e.bossOnly) and not e.ascended
		if fits and e.season and ChaosSeason and ChaosSeason.uniqueBlocked and ChaosSeason.uniqueBlocked(e.season, player) then
			fits = false
		end
		if fits then
			local rule = U and U.ruleOf(e.id, true, ChaosUniqueSpecs, nil)
			if rule then
				fits = U.allows(rule, level, name)
			else
				local r = G and G.rules and G.rules()[e.id]
				fits = not r or r.level <= level and (r.vocs == nil or r.vocs[name:lower()] == true)
			end
		end
		if fits then
			local list = e.grounds and pool.own or e.set and pool.set or pool.unique
			list[#list + 1] = {id = e.id, unique = true}
		end
	end
	if G and K and G.canUseFor and Chaos.gambleConfig then
		local canUse, sets = G.canUseFor(level, name), G.setEntries()
		for _, slot in ipairs(Chaos.gambleConfig.stock.order) do
			for _, e in ipairs(K.candidates(Chaos.gambleConfig, slot, level, canUse, G.kindOf)) do
				pool.gear[#pool.gear + 1] = {id = e.id}
			end
			for _, e in ipairs(K.setCandidates(Chaos.gambleConfig, slot, level, canUse, sets)) do
				if e.lv >= level * cfg.gift.levelFrom then
					pool.set[#pool.set + 1] = {id = e.id}
				end
			end
		end
	end
	return pool
end

local function makeGift(player, kind, e, ilvl)
	local item
	if e.unique then
		item = Game.createItem(e.id, 1)
		if item and not ChaosMakeUnique(item) then
			item = nil
		end
	else
		item = ChaosCrafting and ChaosCrafting.createItem and ChaosCrafting.createItem(e.id, kind == "rare" and 4 or 5, ilvl)
	end
	if not item then
		return nil
	end
	local codec, data = ChaosItemCodec.encode(item)
	local it, gift = ItemType(e.id), {kind = kind, name = item:getName(), e = {id = e.id, n = 1, c = codec, d = data, r = e.unique and 16 or rarityOf(item)}}
	gift.cid = it and it.getClientId and it:getClientId() or 0
	local T = ChaosItemTooltip
	if T and T.build then
		local attrs
		if item.getClientAttributes then
			local okA, a = pcall(item.getClientAttributes, item)
			attrs = okA and a or nil
		end
		local ok, tip = pcall(T.build, item, {attrs = attrs, setState = ChaosItemSets and ChaosItemSets.stateOf and ChaosItemSets.stateOf(player) or nil})
		if ok and type(tip) == "table" then
			if T.viewTip then
				local okV, err = pcall(T.viewTip, player, item, tip)
				if not okV then
					log("the text of item " .. e.id .. ": " .. tostring(err))
				end
			end
			gift.tip = ChaosDisplayScale and ChaosDisplayScale.itemTip and ChaosDisplayScale.itemTip(tip) or tip
		end
	end
	return gift
end

-- the three items of one player's cards
local function giftsFor(run, player)
	local out, used, pool = {}, {}, X.giftPool(player)
	local M = ChaosItemMods
	local wave = math.min(S.waveLevel(cfg, run.level, run.cleared), math.floor(player:getLevel() * cfg.gift.overLevel))
	local ilvl = M and M.sourceLevel and M.sourceLevel({monsterLevel = wave, tier = "rare"}) or nil
	for i, card in ipairs(run.offers) do
		local kind, e = S.gift(cfg, card.rarity, pool, used)
		out[i] = e and makeGift(player, kind, e, ilvl) or false
		if not out[i] then
			log(string.format("no item for a card of %s (%s %s)", player:getName(), tostring(kind), tostring(e and e.id)))
		end
	end
	return out
end

local function rest(run)
	run.state = "rest"
	each(run, function(_, entry)
		hold(entry, run.cleared)
	end)
	run.offers = S.offer(cfg, math.floor(run.cleared / cfg.restEvery))
	each(run, function(player, entry)
		Chaos.heal(player, player:getMaxHealth())
		player:addMana(player:getMaxMana())
		if cfg.gift.enabled then
			local ok, gifts = pcall(giftsFor, run, player)
			entry.gifts = ok and gifts or nil
			if not ok then
				log("no items on the cards: " .. tostring(gifts))
			end
		end
	end)
	later(run, cfg.restTime, function(r)
		endRun(r, "stop") -- nobody answered: everyone keeps all of it
	end)
	pushHud(run)
	each(run, function(player, entry)
		sendRest(run, player, entry)
	end)
end

local function cleared(run)
	run.cleared = run.wave
	run.clearedAt = os.time() - run.startTime
	if run.wave == cfg.markWave then
		run.markAt = run.clearedAt
	end
	local seconds, boss = os.time() - run.waveStart, S.isBoss(cfg, run.wave)
	each(run, function(player)
		if ChaosUnlocks and ChaosUnlocks.tried then -- O1192: the mission of the new entry
			pcall(ChaosUnlocks.tried, player, "slaughter", run.wave)
		end
		local R = ChaosRiftCore
		local xp = R and ChaosRiftConfig and S.xp(cfg, R.expRatePerMinute(ChaosRiftConfig, player:getLevel()), seconds, boss, run.mods) or 0
		if xp > 0 then
			player:addExperience(xp, true)
		end
	end)
	if S.isRest(cfg, run.wave) then
		say(run, "Wave %d cleared. Stop with all the loot, or go on under a curse.", run.wave)
		rest(run)
	else
		run.state = "wait"
		later(run, cfg.nextDelay, startWave)
		pushHud(run)
	end
end

startWave = function(run)
	run.wave = run.wave + 1
	run.state = "wave"
	run.waveStart = os.time()
	local plan = S.plan(cfg, B, towerBalance(), run.level, run.wave, count(run), run.mods)
	run.total, run.remaining = 0, 0
	for i, s in ipairs(plan.spawns) do
		s.guest = true -- a boss of the grounds hits by its wave (ChaosTowerRun.damageMultOf)
		local monster
		for try = 0, 3 do
			monster = Chaos.createMonsterNamed(s.name, spawnAt(run, (s.gate + try - 1) % 4 + 1, i), true, true, nil, s.level)
			if monster then
				break
			end
		end
		if monster then
			local mid = monster:getId()
			monster:registerEvent("ChaosSlaughterMonster")
			ChaosTowerRun.dress(monster, s, plan.floor)
			if run.mods.speed > 0 then
				monster:changeSpeed(math.floor(monster:getBaseSpeed() * run.mods.speed / 100))
			end
			if run.mods.dealt > 0 then
				monster:registerEvent("ChaosSlaughterWeakness")
			end
			L.monsterRun[mid] = run
			run.total, run.remaining = run.total + 1, run.remaining + 1
		end
	end
	for _, g in ipairs(GATES) do
		at(run.slot, g[1], g[2]):sendMagicEffect(CONST_ME_TELEPORT)
	end
	if plan.boss then
		say(run, "Wave %d: a boss walks in!", run.wave)
	end
	if run.remaining == 0 then
		log("no monster of wave " .. run.wave .. " could be made")
		endRun(run, "stop")
		return
	end
	later(run, plan.boss and cfg.bossTime or cfg.waveTime, function(r)
		say(r, "Time is up: the wave was not cleared.")
		endRun(r, "fall")
	end)
	addEvent(engageTick, 500, run.slot, run.wave, run)
	pushHud(run)
end

local function monsterDead(mid)
	local run = L.monsterRun[mid]
	if not run then
		return
	end
	addEvent(function(id) -- the corpse is filled after the death event
		L.monsterRun[id] = nil
		ChaosTowerRun.release(id)
	end, 10000, mid)
	if run.ended or run.state ~= "wave" or run.dead[mid] then
		return
	end
	run.dead[mid] = true
	run.remaining = run.remaining - 1
	if run.remaining > 0 then
		pushHud(run)
		return
	end
	-- the last corpse is filled after this event: the bag of a rest window shows it
	run.state = "clearing"
	addEvent(function(slot, owner)
		local r = L.runs[slot]
		if r and r == owner and not r.ended and r.state == "clearing" then
			run.dead = {}
			cleared(r)
		end
	end, 100, run.slot, run)
end
X._monsterDead = monsterDead

-- ------------------------------------------------------------------ the locked loot
local COIN = {[2148] = 1, [2152] = 100, [2160] = 10000}

local function sellPrice(item)
	return ChaosItemPrices and ChaosItemPrices.sellPrice and tonumber(ChaosItemPrices.sellPrice(item, item:getCount())) or 0
end

-- one item of a corpse into a bag; the extra of the curses: gold and stacks grow, a piece may bring a second one
local function lock(run, entry, item)
	local id, n, loot = item:getId(), item:getCount(), run.mods.loot
	if COIN[id] then
		entry.gold = entry.gold + math.floor(COIN[id] * n * S.goldMult(cfg, loot))
		return
	end
	if ChaosLoot and ChaosLoot.finalizeRarity then
		item = ChaosLoot.finalizeRarity(item) or item -- an item that leaves a corpse before the engine rolled it
	end
	local r = rarityOf(item)
	local special = item:getCustomAttribute("chaos_unique") or item:getCustomAttribute("chaos_set")
	if item:getType():isStackable() then
		n = S.scaleCount(n, loot)
	end
	if r < cfg.bag.keepRarity and not special then
		local plain = r > 0 or ChaosItemPrices and ChaosAutoSell and ChaosAutoSell.sellable and ChaosAutoSell.sellable(item)
		local gold = plain and sellPrice(item) or 0
		if gold > 0 then
			entry.gold = entry.gold + math.floor(gold * S.goldMult(cfg, loot))
			return
		end
	end
	if #entry.bag >= cfg.bag.maxEntries and not special and r < 5 then
		return
	end
	local codec, data = "plain", nil
	if not ChaosItemCodec.isPlain(item) then
		codec, data = ChaosItemCodec.encode(item)
	else -- one line for all the copies of a plain thing
		for _, e in ipairs(entry.bag) do
			if e.id == id and e.c == "plain" then
				e.n = e.n + n
				return
			end
		end
	end
	entry.bag[#entry.bag + 1] = {id = id, n = n, c = codec, d = data, r = special and 16 or r}
	if r > 0 and not special and loot > 0 and math.random(100) <= loot and #entry.bag < cfg.bag.maxEntries and ChaosCrafting
		and ChaosCrafting.dropItem then
		local level = tonumber(item:getCustomAttribute("combatPowerLevel")) or nil
		local twin = ChaosCrafting.dropItem(id, r, level)
		if twin then
			codec, data = ChaosItemCodec.encode(twin)
			entry.bag[#entry.bag + 1] = {id = id, n = 1, c = codec, d = data, r = r}
		end
	end
end
X._lock = lock

-- the player whose turn it is
local function nextEntry(run)
	local ids = {}
	for id in pairs(run.players) do
		ids[#ids + 1] = id
	end
	if #ids == 0 then
		return nil
	end
	table.sort(ids)
	run.turn = run.turn % #ids + 1
	return run.players[ids[run.turn]]
end

local drop = EventCallback
drop.onDropLoot = function(monster, corpse)
	local run = L.monsterRun[monster:getId()]
	if not run or not corpse then
		return
	end
	local ok, err = pcall(function()
		local entry = not run.ended and nextEntry(run) or nil
		for i = corpse:getSize() - 1, 0, -1 do
			local item = corpse:getItem(i)
			if item then
				if entry then
					lock(run, entry, item)
				end
				item:remove()
			end
		end
	end)
	if not ok then
		log("a corpse was not swept: " .. tostring(err))
	end
end
drop:register(1.95) -- after the loot layer (1) and the tower's drops (1.7), before anything that takes or shows loot (2)

-- ------------------------------------------------------------------ the curses on hits and heals
local healing = CreatureEvent("ChaosSlaughterHealing")
function healing.onHealthChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	local run = L.runOf[creature:getId()]
	local cut = run and run.mods.healing or 0
	if cut > 0 and primaryType == COMBAT_HEALING then
		primaryDamage = math.floor(primaryDamage * (1 - cut / 100))
	end
	return primaryDamage, primaryType, secondaryDamage, secondaryType
end
healing:register()

local weakness = CreatureEvent("ChaosSlaughterWeakness")
function weakness.onHealthChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	local run = L.monsterRun[creature:getId()]
	local keep = 1 - (run and run.mods.dealt or 0) / 100
	if keep < 1 then
		if primaryType ~= COMBAT_HEALING then
			primaryDamage = math.floor(primaryDamage * keep)
		end
		if secondaryType ~= COMBAT_HEALING then
			secondaryDamage = math.floor(secondaryDamage * keep)
		end
	end
	return primaryDamage, primaryType, secondaryDamage, secondaryType
end
weakness:register()

-- ------------------------------------------------------------------ entering
local function groupOf(player)
	local group, party = {player}, player:getParty()
	if party then
		for _, m in ipairs(party:getMembers()) do
			if #group < cfg.maxPlayers and m:getId() ~= player:getId() and m:getPosition().z == player:getPosition().z
				and m:getPosition():getDistance(player:getPosition()) <= cfg.partyRange then
				group[#group + 1] = m
			end
		end
	end
	return group
end

local function refusal(player, m)
	local own = m:getId() == player:getId()
	if m:getLevel() < cfg.minLevel then
		return own and Chaos.t(player, "You need level %d to enter the Slaughtering Grounds.", cfg.minLevel)
			or Chaos.t(player, "%s does not have the required level.", m:getName())
	end
	local other = L.runOf[m:getId()] and "slaughter" or Chaos.inAnyInstance and Chaos.inAnyInstance(m)
	if other and other ~= "hideout" then
		return Chaos.t(player, "%s is inside another instance.", m:getName())
	end
	if Chaos.isMultiClient and Chaos.isMultiClient(m) then
		if Chaos.mcReport then
			Chaos.mcReport(m, "slaughter")
		end
		return m:getName() .. ": " .. Chaos.t(player, Chaos.multiClient.msgDungeon)
	end
	if m:getCondition(CONDITION_INFIGHT, CONDITIONID_DEFAULT) then
		return Chaos.t(player, "%s is in a fight.", m:getName())
	end
	if Chaos.carriesCargo(m) then -- O1353
		return Chaos.t(player, "%s carries a caravan cargo.", m:getName())
	end
end

function X.active()
	local n = 0
	for _ in pairs(L.runs) do
		n = n + 1
	end
	return n
end

function X.start(player)
	local function no(text)
		player:sendCancelMessage(text)
		return false
	end
	if not cfg.enabled then
		return no(Chaos.t(player, "The Slaughtering Grounds are closed."))
	end
	local party = player:getParty()
	if party and party:getLeader():getId() ~= player:getId() then
		return no(Chaos.t(player, "Only the party leader can start the slaughter."))
	end
	local cargo = Chaos.cargoBlock(player) -- O1353: a caravan cargo goes on foot
	if cargo then
		return no(cargo)
	end
	local group = groupOf(player)
	for _, m in ipairs(group) do
		local why = refusal(player, m)
			or m:getId() == player:getId() and ChaosUnlocks and ChaosUnlocks.refusal and ChaosUnlocks.refusal(player, "slaughter")
		if why then
			return no(why)
		end
	end
	if ChaosTesters and ChaosTesters.soloRefusal then
		local why = ChaosTesters.soloRefusal(group, cfg.maxSlots - X.active(), cfg.tester.reserve)
		if why then
			return no(Chaos.t(player, why))
		end
	end
	local IL, slot = ChaosInstanceLimits, nil
	if not (IL and IL.capped("slaughter", X.active(), cfg.limits)) then
		for i = 0, cfg.maxSlots - 1 do
			if not L.runs[i] then
				slot = i
				break
			end
		end
	end
	if not slot then
		local lefts = {}
		for _, r in pairs(L.runs) do
			lefts[#lefts + 1] = runLeft(r)
		end
		return no(IL and IL.busy(player, "slaughter", "slaughter arenas", lefts, cfg.limits)
			or Chaos.t(player, "All slaughter arenas are busy. Try again in a moment."))
	end
	L.count = L.count + 1
	local built, why = build(slot, lookOf(L.count))
	if not built then
		log(why)
		return no(Chaos.t(player, "The arena is not ready. Tell a game master."))
	end
	local names, level = {}, 0
	for i, m in ipairs(group) do
		names[i], level = m:getName(), math.max(level, m:getLevel())
	end
	local run = {slot = slot, id = string.format("%x-%x", os.time(), L.count), players = {}, size = #group, level = level, wave = 0, cleared = 0,
		clearedAt = 0, total = 0, remaining = 0, startTime = os.time(), state = "wait", taken = {}, mods = S.mods(cfg, {}), dead = {}, turn = 0,
		seq = 0, warn = {}, leader = player:getId(), team = table.concat(names, ", "):sub(1, 160)}
	L.runs[slot] = run
	if Chaos.mcGroupNote then
		Chaos.mcGroupNote(group, "slaughter")
	end
	for i, m in ipairs(group) do
		release(m:getGuid()) -- a copy that a refused statement left behind is of an ended run
		run.players[m:getId()] = {id = m:getId(), guid = m:getGuid(), from = m:getPosition(), bag = {}, gold = 0, tester = isTester(m)}
		L.runOf[m:getId()] = run
		m:registerEvent("ChaosSlaughterDeath")
		m:registerEvent("ChaosSlaughterHealing")
		m:teleportTo(at(slot, CENTER + (i - 1) % 2, CENTER + math.floor((i - 1) / 2)))
		m:getPosition():sendMagicEffect(CONST_ME_TELEPORT)
		m:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(m, "The gates open in %d seconds. The loot stays locked until you stop or fall: a fall keeps %d%% of it.",
			cfg.startDelay, math.floor(cfg.keepFall * 100)))
	end
	later(run, cfg.startDelay, startWave)
	addEvent(X._clock, 1000, slot, run)
	pushHud(run)
	return true
end

-- the clock of the whole run: a run out of time is a stop
function X._clock(slot, owner)
	local run = L.runs[slot]
	if not run or run ~= owner or run.ended then
		return
	end
	local left = runLeft(run)
	if left <= 0 then
		say(run, "The grounds close for you: you keep all the loot.")
		endRun(run, "stop")
		return
	end
	if ChaosInstanceLimits then
		ChaosInstanceLimits.warn(run.warn, left, ChaosInstanceLimits.playersOf(run.players), "Slaughtering Grounds", cfg.limits)
	end
	addEvent(X._clock, 1000, slot, owner)
end

-- ------------------------------------------------------------------ the answers
function X.isInside(player)
	return L.runOf[player:getId()] ~= nil
end

-- the Leave button: at a rest a stop, in a wave a fall
function X.leave(player)
	local run = L.runOf[player:getId()]
	if not run then
		if X.inArena(player:getPosition()) then
			player:teleportTo(player:getTown():getTemplePosition())
		end
		send(player, "hide")
		return false
	end
	-- before the first wave is cleared nothing is lost either way
	removePlayer(run, player:getId(), run.state == "rest" and "stop" or "fall")
	return true
end

function X.stop(player)
	local run = L.runOf[player:getId()]
	if not run or run.state ~= "rest" then
		return false
	end
	local wasLeader = run.leader == player:getId()
	removePlayer(run, player:getId(), "stop")
	if not run.ended and wasLeader then
		each(run, function(p, entry) -- the next one chooses
			sendRest(run, p, entry)
		end)
	end
	return true
end

function X.take(player, index)
	local run = L.runOf[player:getId()]
	local card = run and run.state == "rest" and run.offers[tonumber(index) or 0] or nil
	if not card then
		return false
	end
	if run.leader ~= player:getId() then
		player:sendCancelMessage(Chaos.t(player, "The leader of the run chooses the curse."))
		return false
	end
	run.taken[#run.taken + 1] = {key = card.key, rarity = card.rarity}
	run.mods = S.mods(cfg, run.taken)
	each(run, function(member, entry)
		local g = entry.gifts and entry.gifts[tonumber(index)]
		if g then
			entry.bag[#entry.bag + 1] = g.e
			member:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(member, "%s joins your locked loot.", g.name))
		end
		entry.gifts = nil
	end)
	run.state = "wait"
	later(run, cfg.nextDelay, startWave)
	pushHud(run)
	return true
end

local ext = CreatureEvent("ChaosSlaughterExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local msg = Chaos.decode(buffer)
	if type(msg) ~= "table" then
		return
	end
	local a = msg.action
	if a == "query" then
		local now = os.time()
		if L.asked[player:getId()] == now then
			return -- the window reads the database: once a second
		end
		L.asked[player:getId()] = now
		X.info(player)
		local run = L.runOf[player:getId()]
		if run then
			hud(run, player, run.players[player:getId()])
			if run.state == "rest" then
				sendRest(run, player, run.players[player:getId()])
			end
		end
	elseif a == "enter" then
		X.start(player)
	elseif a == "leave" then
		X.leave(player)
	elseif a == "stop" then
		X.stop(player)
	elseif a == "take" then
		X.take(player, type(msg.data) == "table" and msg.data.i or nil)
	end
end
ext:type("extendedopcode")
ext:register()

-- ------------------------------------------------------------------ events
local monsterDeath = CreatureEvent("ChaosSlaughterMonster")
function monsterDeath.onDeath(creature)
	monsterDead(creature:getId())
	return true
end
monsterDeath:register()

local death = CreatureEvent("ChaosSlaughterDeath")
function death.onDeath(player)
	local run = L.runOf[player:getId()]
	if run then
		local name = player:getName()
		removePlayer(run, player:getId(), "fall", true)
		say(run, "%s has fallen.", name)
	end
	return true
end
death:register()

local logout = CreatureEvent("ChaosSlaughterLogout")
function logout.onLogout(player)
	if L.runOf[player:getId()] then
		X.leave(player)
	end
	L.asked[player:getId()] = nil
	return true
end
logout:register()

local login = CreatureEvent("ChaosSlaughterLogin")
function login.onLogin(player)
	player:registerEvent("ChaosSlaughterExtended")
	if X.inArena(player:getPosition()) and not L.runOf[player:getId()] then
		player:teleportTo(player:getTown():getTemplePosition())
	end
	if not L.runOf[player:getId()] then
		release(player:getGuid())
	end
	deliverLater(player:getId())
	return true
end
login:register()

-- the same statements as sql/chaos_slaughter.sql (tests/slaughter_test.lua holds them equal)
X.tables = {
	"CREATE TABLE IF NOT EXISTS `chaos_slaughter` (`season` int(10) unsigned NOT NULL, `player_id` int(11) NOT NULL, `mode` " ..
		"tinyint(3) unsigned NOT NULL, `wave` smallint(5) unsigned NOT NULL DEFAULT 0, `wave_time` int(10) unsigned NOT NULL " ..
		"DEFAULT 0, `wave_run` varchar(24) NOT NULL DEFAULT '', `wave_team` varchar(160) NOT NULL DEFAULT '', `mark_time` " ..
		"int(10) unsigned NOT NULL DEFAULT 0, `mark_run` varchar(24) NOT NULL DEFAULT '', `mark_team` varchar(160) NOT NULL " ..
		"DEFAULT '', `runs` int(10) unsigned NOT NULL DEFAULT 0, `updated_at` int(10) unsigned NOT NULL DEFAULT 0, PRIMARY KEY " ..
		"(`season`, `player_id`, `mode`), KEY `chaos_slaughter_wave` (`season`, `mode`, `wave`, `wave_time`), CONSTRAINT " ..
		"`chaos_slaughter_players_fk` FOREIGN KEY (`player_id`) REFERENCES `players` (`id`) ON DELETE CASCADE) ENGINE=InnoDB " ..
		"DEFAULT CHARSET=utf8",
	"CREATE TABLE IF NOT EXISTS `chaos_slaughter_pending` (`id` int(11) NOT NULL AUTO_INCREMENT, `player_id` int(11) NOT " ..
		"NULL, `wave` smallint(5) unsigned NOT NULL DEFAULT 0, `keep` tinyint(3) unsigned NOT NULL DEFAULT 100, `gold` " ..
		"bigint(20) unsigned NOT NULL DEFAULT 0, `items` mediumtext NOT NULL, `created_at` int(10) unsigned NOT NULL DEFAULT 0, " ..
		"PRIMARY KEY (`id`), KEY `chaos_slaughter_pending_player` (`player_id`), CONSTRAINT " ..
		"`chaos_slaughter_pending_players_fk` FOREIGN KEY (`player_id`) REFERENCES `players` (`id`) ON DELETE CASCADE) " ..
		"ENGINE=InnoDB DEFAULT CHARSET=utf8",
	"ALTER TABLE `chaos_slaughter_pending` ADD COLUMN IF NOT EXISTS `held` tinyint(3) unsigned NOT NULL DEFAULT 0"
}

local start = GlobalEvent("ChaosSlaughterStartup")
function start.onStartup()
	for _, sql in ipairs(X.tables) do
		db.query(sql)
	end
	return true
end
start:register()

-- a clean shutdown: every run is a stop, the bags wait for the next login
local stop = GlobalEvent("ChaosSlaughterShutdown")
function stop.onShutdown()
	for _, run in pairs(L.runs) do
		endRun(run, "stop")
	end
	return true
end
stop:register()

Chaos.registerInstance("slaughter", {label = "the Slaughtering Grounds", inside = X.isInside, at = X.inArena,
	runs = function() -- /instances (instance_limits.lua)
		local out = {}
		for slot, run in pairs(L.runs) do
			out[#out + 1] = {id = slot, what = string.format("slot %d, wave %d (%d cleared)", slot, run.wave, run.cleared), left = runLeft(run),
				players = count(run)}
		end
		return out
	end, close = function(id)
		local run = L.runs[tonumber(id) or -1]
		if not run or run.ended then
			return false, "No slaughter run in slot " .. tostring(id) .. "."
		end
		endRun(run, "stop")
		return true, "Slaughter run in slot " .. id .. " closed."
	end})
