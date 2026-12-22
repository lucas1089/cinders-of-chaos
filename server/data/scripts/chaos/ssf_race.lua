-- Self-Found race ladder (O876; numbers and texts ssf_race_config.lua, logic ssf_race_core.lua; server/README.md "Self-Found race
-- (O876)"). OFF by default (ssf_race_config.lua `enabled`).
-- A fresh character is asked once at its first login (level <= offerMaxLevel) whether it races Self-Found; the answer is final
-- (a racer who asks to leave is taken out for good by the staff: /ssfrace leave NAME; players have no chat commands). A racer plays by the season Self-Found rules of
-- season_modes_core.lua on the live realm: ChaosSeason.modeFlagsOfGuid is wrapped so a racer's flags say ssf, and while no season
-- runs this file applies the rules the season files only apply during a season: the item move check (ChaosSeason.onMoveItem), the
-- gold transfer (ChaosSeason.transferBlocked), the market (ChaosSeason.marketRefusal), the Orb Exchange
-- (ChaosSeason.modesOrbRefusal) and its own callbacks for trade, party and the owner tags of loot and dropped items. During a
-- season the season files apply them, with the racer's flags. The bazaar refuses a racer (website bazaar_lib.php). The stash and
-- the depot are per character already, so nothing of the account reaches a racer. Its levels go to the weekly board `ssf_race` of
-- leaderboard_config.lua and its best level to chaos_ssf_race (the race ladder, /ssfrace top for the staff).
if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
dofile("data/scripts/chaos/season_modes_core.lua")
dofile("data/scripts/chaos/ssf_race_core.lua")
Chaos.ssfRaceConfig = dofile("data/scripts/chaos/ssf_race_config.lua")

ChaosSsfRace = ChaosSsfRace or {}
local SR = ChaosSsfRace
local R = ChaosSsfRaceCore
local M = ChaosSeasonModes
SR.rows = SR.rows or {} -- [guid] = row of chaos_ssf_race
SR.wrapped = SR.wrapped or {} -- [name] = the wrapper put on ChaosSeason[name]
SR.count = SR.count or 0 -- racers in the race (the isolation costs nothing while it is 0)

local function C()
	return Chaos.ssfRaceConfig
end

local function T()
	return C().table
end

local function now()
	return os.time()
end

local function log(text)
	print("[ChaosSsfRace] " .. text)
end

local function staff(player)
	local ok, id = pcall(function() return player:getGroup():getId() end)
	return ok and (tonumber(id) or 0) >= (C().staffGroup or 4)
end

local function tester(player)
	return Chaos.storage and Chaos.storage.tester and player:getStorageValue(Chaos.storage.tester) == 1 or false
end

local function key(n)
	return C().storage.base + n
end

local function tr(player, text, ...)
	if Chaos.t then
		return Chaos.t(player, text, ...)
	end
	return select("#", ...) > 0 and string.format(text, ...) or text
end

local function messages()
	local mc = Chaos.seasonConfig and Chaos.seasonConfig.modes
	return mc and mc.messages or {}
end

-- ---------------------------------------------------------------- the table
pcall(function()
	db.query("CREATE TABLE IF NOT EXISTS `chaos_ssf_race` (`player_id` int(11) NOT NULL, `joined_at` int(10) unsigned NOT NULL DEFAULT 0, " ..
		"`left_at` int(10) unsigned NOT NULL DEFAULT 0, `best_level` int(10) unsigned NOT NULL DEFAULT 0, " ..
		"`best_at` int(10) unsigned NOT NULL DEFAULT 0, PRIMARY KEY (`player_id`)) ENGINE=InnoDB DEFAULT CHARSET=utf8")
end)

local COLUMNS = {{"player_id", "n"}, {"joined_at", "n"}, {"left_at", "n"}, {"best_level", "n"}, {"best_at", "n"}}

function SR.load()
	local rows, count = {}, 0
	local ok = pcall(function()
		for _, r in ipairs(Chaos.select(string.format("SELECT `player_id`, `joined_at`, `left_at`, `best_level`, `best_at` FROM `%s`",
			T()), COLUMNS)) do
			rows[r.player_id] = r
			if R.inRace(r) then
				count = count + 1
			end
		end
	end)
	if ok then
		SR.rows, SR.count = rows, count
	end
	return ok
end

function SR.rowOf(guid)
	return SR.rows[tonumber(guid) or 0]
end

function SR.racing(guid)
	return R.flags(C(), SR.rowOf(guid)) ~= nil
end

-- the isolation of this file applies (the race is on, a racer exists and no season runs)
local function own()
	local S = ChaosSeason
	return SR.count > 0 and R.active(C(), S and S.current and S.current() or nil)
end
SR.own = own

-- ---------------------------------------------------------------- joining and leaving
function SR.join(player)
	local guid, t = player:getGuid(), now()
	db.query(string.format("INSERT INTO `%s` (`player_id`, `joined_at`, `left_at`, `best_level`, `best_at`) VALUES (%d, %d, 0, %d, %d) " ..
		"ON DUPLICATE KEY UPDATE `joined_at` = VALUES(`joined_at`), `left_at` = 0", T(), guid, t, player:getLevel(), t))
	SR.rows[guid] = {player_id = guid, joined_at = t, left_at = 0, best_level = player:getLevel(), best_at = t}
	SR.count = SR.count + 1
	player:setStorageValue(key(0), 1)
	player:setStorageValue(key(1), 1)
	player:sendTextMessage(MESSAGE_EVENT_ADVANCE, tr(player, C().texts.joined))
	log(string.format("%s joined the race", player:getName()))
end

-- out of the race for good (the staff, on the player's request); the player may be offline (the mirror is set at its next login)
function SR.leave(guid, name)
	local t = now()
	local row = SR.rowOf(guid)
	if not R.canLeave(row, true) then
		return false
	end
	db.query(string.format("UPDATE `%s` SET `left_at` = %d WHERE `player_id` = %d", T(), t, guid))
	row.left_at = t
	SR.count = math.max(0, SR.count - 1)
	local player = Player(name or guid)
	if player then
		player:setStorageValue(key(1), 0)
		player:sendTextMessage(MESSAGE_EVENT_ADVANCE, tr(player, C().texts.left))
	end
	log(string.format("%s left the race", tostring(name or guid)))
	return true
end

local function seasonMode(player)
	local S = ChaosSeason
	if not S or not S.modeMap then
		return false
	end
	local row = S.modeMap[player:getGuid()]
	return row ~= nil and ((tonumber(row.ssf) or 0) > 0 or (tonumber(row.hc) or 0) > 0) and (tonumber(row.reset) or 0) == 0
end

local function offerInfo(player)
	return {level = player:getLevel(), answered = math.max(0, player:getStorageValue(key(0))), staff = staff(player),
		tester = tester(player), seasonMode = seasonMode(player)}
end

function SR.ask(player)
	if not R.offer(C(), offerInfo(player)) or not ModalWindow then
		return false
	end
	local tx = C().texts
	local w = ModalWindow(C().modal, tr(player, tx.title), tr(player, tx.question))
	w:addButton(1, tr(player, tx.yes))
	w:addButton(2, tr(player, tx.no))
	w:setDefaultEnterButton(2) -- the default is no
	w:setDefaultEscapeButton(2)
	w:sendToPlayer(player)
	return true
end

function SR.answer(player, yes)
	local what = R.answer(C(), offerInfo(player), yes)
	if what == "join" then
		SR.join(player)
	elseif what == "decline" then
		player:setStorageValue(key(0), 2)
		player:sendTextMessage(MESSAGE_INFO_DESCR, tr(player, C().texts.declined))
	end
	return what
end

-- ---------------------------------------------------------------- the ladder
function SR.advanced(player, level)
	local guid = player:getGuid()
	local row = SR.rowOf(guid)
	local best = R.best(row, level)
	if best and C().enabled then
		local t = now()
		row.best_level, row.best_at = best, t
		db.asyncQuery(string.format("UPDATE `%s` SET `best_level` = %d, `best_at` = %d WHERE `player_id` = %d", T(), best, t, guid))
	end
	if R.inRace(row) and C().enabled and ChaosLeaderboard and ChaosLeaderboard.record then
		pcall(ChaosLeaderboard.record, C().board, player, level, "max")
	end
end

function SR.ladder()
	if not C().enabled then return {} end
	local list = {}
	for _, r in pairs(SR.rows) do
		list[#list + 1] = r
	end
	return R.ladder(list, C().ladderRows)
end

-- ---------------------------------------------------------------- the wrappers on ChaosSeason (again after a /reload of season files)
local function wrap(name, make)
	local S = ChaosSeason
	if not S or type(S[name]) ~= "function" or S[name] == SR.wrapped[name] then
		return
	end
	local w = make(S[name])
	SR.wrapped[name] = w
	S[name] = w
end

function SR.wrapSeason()
	local S = ChaosSeason
	if not S then
		return
	end
	-- a racer's flags say ssf (a season mode keeps its own)
	wrap("modeFlagsOfGuid", function(base)
		return function(guid)
			return R.merge(base(guid), R.flags(C(), SR.rowOf(guid)))
		end
	end)
	-- the item move check while no season runs (S.modesMove reads the wrapped flags)
	wrap("onMoveItem", function(base)
		return function(player, item, count, fromPosition, toPosition, fromCylinder, toCylinder)
			local ret = base(player, item, count, fromPosition, toPosition, fromCylinder, toCylinder)
			if ret ~= (RETURNVALUE_NOERROR or 0) or not own() or staff(player) or not S.modesMove then
				return ret
			end
			local ok, why = S.modesMove(player, item, toPosition, toCylinder)
			if ok then
				return ret
			end
			player:sendCancelMessage(tr(player, messages()[why] or messages().loot or "You cannot move that item."))
			return RETURNVALUE_NOTPOSSIBLE or 1
		end
	end)
	wrap("transferBlocked", function(base)
		return function(player, targetGuid)
			if base(player, targetGuid) then
				return true
			end
			if not own() or staff(player) then
				return false
			end
			local f = S.modeFlagsOfGuid(player:getGuid())
			if M.transferAllowed(f, S.modeFlagsOfGuid(tonumber(targetGuid) or 0)) then
				return false
			end
			S.transferBlockedText = messages().bank
			return true
		end
	end)
	wrap("marketRefusal", function(base)
		return function(player, action, d)
			local why = base(player, action, d)
			if why or not own() or staff(player) then
				return why
			end
			local ok, key2 = M.marketAllowed(S.modeFlagsOfGuid(player:getGuid()), action)
			return not ok and tr(player, messages()[key2] or "Self-Found characters cannot buy or sell on the market.") or nil
		end
	end)
	wrap("modesOrbRefusal", function(base)
		return function(player, action)
			local why = base(player, action)
			if why or not own() or staff(player) then
				return why
			end
			local ok, key2 = M.orbAllowed(S.modeFlagsOfGuid(player:getGuid()), action)
			return not ok and tr(player, messages()[key2] or "Self-Found characters cannot use the Orb Exchange.") or nil
		end
	end)
end

local function flagsOf(player)
	if staff(player) then
		return {key = "standard", exempt = true}
	end
	local S = ChaosSeason
	return S and S.modeFlagsOfGuid and S.modeFlagsOfGuid(player:getGuid()) or R.merge(nil, R.flags(C(), SR.rowOf(player:getGuid())))
end
SR.flagsOf = flagsOf

local function refuse(player, why)
	player:sendCancelMessage(tr(player, messages()[why] or messages().trade or "Self-Found characters cannot trade."))
end

-- ---------------------------------------------------------------- own callbacks while no season runs (the season files' run during one)
local trade = EventCallback
trade.onTradeRequest = function(player, target, item)
	if not own() then
		return true
	end
	local ok, why = M.tradeAllowed(flagsOf(player), flagsOf(target))
	if not ok then
		refuse(player, why)
	end
	return ok
end
trade:register(52)

local accept = EventCallback
accept.onTradeAccept = function(player, target, item, targetItem)
	if not own() then
		return true
	end
	local ok, why = M.tradeAllowed(flagsOf(player), flagsOf(target))
	if not ok then
		refuse(player, why)
		refuse(target, why)
	end
	return ok
end
accept:register(52)

local partyJoin = EventCallback
partyJoin.onJoin = function(party, player)
	local leader = party:getLeader()
	if not leader or not own() then
		return true
	end
	local ok, why = M.partyAllowed(flagsOf(leader), flagsOf(player))
	if ok then
		return true
	end
	refuse(player, why)
	leader:sendTextMessage(MESSAGE_INFO_DESCR, tr(leader, messages()[why] or messages().party or "Self-Found characters party only with Self-Found characters."))
	return false
end
partyJoin:register(52)

local function ownerKey()
	local mc = Chaos.seasonConfig and Chaos.seasonConfig.modes
	return mc and mc.ownerKey or "chaos_owner"
end

-- a monster corpse: only its owner takes the loot (the same tag as the season's)
local drop = EventCallback
drop.onDropLoot = function(monster, corpse)
	if not corpse or not own() then
		return
	end
	local ok, ownerId = pcall(function() return corpse:getCorpseOwner() end)
	local owner = ok and ownerId and ownerId ~= 0 and Player(ownerId) or nil
	if owner and not staff(owner) then
		corpse:setCustomAttribute(ownerKey(), owner:getGuid())
	end
end
drop:register(52)

local DEPOTS = {[2589] = true, [2590] = true, [2591] = true, [2592] = true}

-- the owner tag after an allowed move (M.ownerTagAction): an item on the ground stays its first owner's
local moved = EventCallback
moved.onItemMoved = function(player, item, count, fromPosition, toPosition, fromCylinder, toCylinder)
	if not item or not own() or staff(player) then
		return
	end
	local OWNER = ownerKey()
	local guid = player:getGuid()
	local top = item:getTopParent()
	local inventory = top == player
	local depot = not inventory and top and type(top) ~= "boolean" and top.isItem and top:isItem() and DEPOTS[top:getId()] or false
	local act = M.ownerTagAction({inventory = inventory, depot = depot, tag = tonumber(item:getCustomAttribute(OWNER)), mover = guid})
	if act == "clear" then
		item:removeCustomAttribute(OWNER)
	elseif act == "set" then
		local it = ItemType(item:getId())
		if it and it:isPickupable() then
			item:setCustomAttribute(OWNER, guid)
		end
	end
end
moved:register(52)

-- ---------------------------------------------------------------- events
local modal = CreatureEvent("ChaosSsfRaceModal")
function modal.onModalWindow(player, modalWindowId, buttonId, choiceId)
	if modalWindowId == C().modal then
		SR.answer(player, buttonId == 1)
	end
	return true
end
modal:register()

local advance = CreatureEvent("ChaosSsfRaceAdvance")
function advance.onAdvance(player, skill, oldLevel, newLevel)
	if skill == SKILL_LEVEL and newLevel > oldLevel then
		SR.advanced(player, newLevel)
	end
	return true
end
advance:register()

local login = CreatureEvent("ChaosSsfRaceLogin")
function login.onLogin(player)
	player:registerEvent("ChaosSsfRaceModal")
	player:registerEvent("ChaosSsfRaceAdvance")
	SR.wrapSeason()
	player:setStorageValue(key(1), SR.racing(player:getGuid()) and 1 or 0)
	if SR.racing(player:getGuid()) then
		SR.advanced(player, player:getLevel())
		player:sendTextMessage(MESSAGE_INFO_DESCR, tr(player, C().texts.racing, SR.rowOf(player:getGuid()).best_level))
	else
		SR.ask(player)
	end
	return true
end
login:type("login")
login:register()

local startup = GlobalEvent("ChaosSsfRaceStartup")
function startup.onStartup()
	SR.load()
	SR.wrapSeason()
	log(string.format("%s, %d racer(s)", C().enabled and "on" or "off", SR.count))
	return true
end
startup:register()

-- staff only (players have no chat commands): /ssfrace top (the race ladder), status NAME, leave NAME (out of the race for good, at
-- the player's request)
local talk = TalkAction("/ssfrace")
function talk.onSay(player, words, param)
	if not player:getGroup():getAccess() then
		return false
	end
	if not Chaos.staffCommand(player, words, param) then
		return false
	end
	local tx, st = C().texts, C().staffTexts
	local cmd, arg = tostring(param or ""):gsub("^%s+", ""):gsub("%s+$", ""):match("^(%S*)%s*(.*)$")
	cmd = (cmd or ""):lower()
	if cmd == "top" then
		if not C().enabled then return false end
		local lines = {tr(player, tx.title)}
		for i, r in ipairs(SR.ladder()) do
			local name = Chaos.select(string.format("SELECT `name` FROM `players` WHERE `id` = %d", r.player_id), {{"name", "s"}})[1]
			lines[#lines + 1] = string.format("%d. %s %d", i, name and name.name or "?", r.best_level)
		end
		player:showTextDialog(2160, table.concat(lines, "\n"))
	elseif (cmd == "status" or cmd == "leave") and arg ~= "" then
		local row = Chaos.select(string.format("SELECT `id`, `name` FROM `players` WHERE `name` = %s", db.escapeString(arg)),
			{{"id", "n"}, {"name", "s"}})[1]
		local guid = row and row.id or 0
		if cmd == "leave" and SR.leave(guid, row and row.name) then
			player:sendTextMessage(MESSAGE_INFO_DESCR, string.format(st.left, row.name))
		elseif R.inRace(SR.rowOf(guid)) then
			player:sendTextMessage(MESSAGE_INFO_DESCR, string.format("%s: " .. tx.racing, row.name, SR.rowOf(guid).best_level))
		else
			player:sendTextMessage(MESSAGE_INFO_DESCR, string.format(st.notRacing, row and row.name or arg))
		end
	else
		player:sendTextMessage(MESSAGE_INFO_DESCR, st.usage)
	end
	return false
end
talk:separator(" ")
talk:register()
