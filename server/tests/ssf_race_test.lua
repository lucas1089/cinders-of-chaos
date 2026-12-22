-- Run from the server/ folder: luajit tests/ssf_race_test.lua (and lua5.3; CI runs both)
-- Self-Found race (O876): the config (off by default, its storage block, its board in leaderboard_config.lua, the pt-BR of every
-- text), the core (the first-login offer, the answer, the flags, a season mode first, the ladder, leaving) and ssf_race.lua on a
-- mocked engine: the season flags wrapped, and while no season runs trade, party, the market, the gold transfer, the Orb
-- Exchange, item moves and the loot owner tags refused or set by the season Self-Found rules; during a season it stays out.
local checks, failures = 0, 0
local function eq(a, b, msg)
	checks = checks + 1
	if a ~= b then
		failures = failures + 1
		print(string.format("FAIL %s: %s ~= %s", msg, tostring(a), tostring(b)))
	end
end
local function ok(v, msg)
	eq(v and true or false, true, msg)
end

local cfg = dofile("data/scripts/chaos/ssf_race_config.lua")
dofile("data/scripts/chaos/ssf_race_core.lua")
local R = ChaosSsfRaceCore

-- ---------------------------------------------------------------- the config
eq(cfg.enabled, false, "off by default (the owner opens the race)")
ok(cfg.offerMaxLevel >= 1 and cfg.offerMaxLevel <= 20, "the question at a low level only")
ok(cfg.storage.base >= 7100000 and cfg.storage.base + 9 <= 7127999, "the storage block is inside the Chaos range")
local readme = io.open("README.md", "r"):read("*a")
ok(readme:find("| " .. cfg.storage.base .. " - " .. (cfg.storage.base + 9) .. " | Self-Found race", 1, true),
	"the storage block is in server/README.md Storage keys")
local lb = dofile("data/scripts/chaos/leaderboard_config.lua")
local board
for _, b in ipairs(lb.boards) do
	if b.key == cfg.board then
		board = b
	end
end
ok(board and board.mode == "max" and board.noReward, "its own weekly board, best level, title only")
local strings = dofile("data/scripts/chaos/i18n_strings.lua")
local pt = strings.pt or strings["pt-BR"] or strings[2] or strings
local function hasPt(text)
	for _, tbl in pairs(type(pt) == "table" and pt or {}) do
		if type(tbl) == "table" and tbl[text] then
			return true
		end
	end
	return type(pt) == "table" and pt[text] ~= nil
end
ok(cfg.staffTexts.usage:find("/ssfrace", 1, true), "the staff command")
for k, text in pairs(cfg.texts) do
	ok(hasPt(text), "pt-BR of the text " .. k)
end
for _, text in ipairs({board.name, board.info, board.title}) do
	ok(hasPt(text), "pt-BR of the board text " .. text)
end
local sql = io.open("sql/chaos_ssf_race.sql", "r"):read("*a")
ok(sql:find("CREATE TABLE IF NOT EXISTS `" .. cfg.table .. "`", 1, true), "the table is in server/sql")

-- ---------------------------------------------------------------- the core
local on = {enabled = true, offerMaxLevel = 8}
ok(R.offer(on, {level = 1, answered = 0}), "a fresh character is asked")
ok(not R.offer(cfg, {level = 1, answered = 0}), "nobody is asked while the race is off")
ok(not R.offer(on, {level = 9, answered = 0}), "not above the offer level")
ok(not R.offer(on, {level = 1, answered = 2}), "asked once: a no is final")
ok(not R.offer(on, {level = 1, answered = 1}), "asked once: a yes is final")
ok(not R.offer(on, {level = 1, staff = true}), "never staff")
ok(not R.offer(on, {level = 1, tester = true}), "never a tester bot")
ok(not R.offer(on, {level = 1, seasonMode = true}), "not a character that plays a season mode")
eq(R.answer(on, {level = 1}, true), "join", "yes joins")
eq(R.answer(on, {level = 1}, false), "decline", "no declines")
eq(R.answer(on, {level = 30}, true), nil, "a late answer does nothing")
local racer = {player_id = 5, joined_at = 100, left_at = 0, best_level = 20, best_at = 100}
local quitter = {player_id = 6, joined_at = 100, left_at = 200, best_level = 50, best_at = 150}
eq(R.flags(on, racer).ssf, true, "a racer is Self-Found")
eq(R.flags(on, racer).race, true, "and marked as a racer")
eq(R.flags(cfg, racer), nil, "no flags while the race is off")
eq(R.flags(on, quitter), nil, "no flags after leaving")
eq(R.flags(on, nil), nil, "no row, no flags")
local std = {key = "standard", ssf = false, hc = false, fallen = false}
eq(R.merge(std, R.flags(on, racer)).ssf, true, "a standard character who races plays Self-Found")
eq(R.merge(std, nil), std, "no race: the base flags")
local hc = {key = "hc", ssf = false, hc = true}
eq(R.merge(hc, R.flags(on, racer)), hc, "a season Hardcore character keeps its season mode")
eq(R.merge(nil, R.flags(on, racer)).ssf, true, "no base flags at all")
ok(R.active(on, nil), "the race applies the rules itself without a season")
ok(not R.active(on, {id = 1}), "a season's own files apply them during a season")
ok(not R.active(cfg, nil), "and nothing while off")
eq(R.best(racer, 21), 21, "a new best level")
eq(R.best(racer, 20), nil, "the same level is no new best")
eq(R.best(quitter, 60), nil, "a quitter's level is not stored")
local lad = R.ladder({racer, quitter, {player_id = 7, joined_at = 1, left_at = 0, best_level = 20, best_at = 50},
	{player_id = 8, joined_at = 1, left_at = 0, best_level = 90, best_at = 400}}, 2)
eq(#lad, 2, "the ladder is cut to its rows")
eq(lad[1].player_id, 8, "the highest level first")
eq(lad[2].player_id, 7, "then the earliest to reach the same level")
local ok2, why = R.canLeave(racer, false)
ok(not ok2 and why == "confirm", "leaving asks for a confirm")
ok(R.canLeave(racer, true), "a racer may leave")
ok2, why = R.canLeave(quitter, true)
ok(not ok2 and why == "not", "a quitter cannot leave again")

-- ---------------------------------------------------------------- ssf_race.lua on a mocked engine
RETURNVALUE_NOERROR, RETURNVALUE_NOTPOSSIBLE, MESSAGE_EVENT_ADVANCE, MESSAGE_INFO_DESCR, SKILL_LEVEL = 0, 1, 19, 22, 8
local queries = {}
db = {query = function(q) queries[#queries + 1] = q return true end, asyncQuery = function(q) queries[#queries + 1] = q end,
	escapeString = function(s) return "'" .. tostring(s) .. "'" end}
local callbacks, events = {}, {}
setmetatable(_G, {__index = function(_, k)
	if k == "EventCallback" then
		return setmetatable({}, {__index = {register = function(self) callbacks[#callbacks + 1] = self end}})
	end
end})
local function eventObject(name)
	local o = {}
	o.register = function() events[name] = o end
	o.type = function() end
	o.separator = function() end
	return o
end
CreatureEvent, GlobalEvent, TalkAction = eventObject, eventObject, eventObject
ItemType = function() return {isPickupable = function() return true end} end
local seasonCfg = dofile("data/scripts/chaos/season_config.lua")
local rows = {}
Chaos = {seasonConfig = seasonCfg, storage = {tester = 7102900}, t = function(_, text, ...)
	return select("#", ...) > 0 and string.format(text, ...) or text
end, select = function(q)
	local name = q:match("WHERE `name` = '(P%d+)'")
	if name then
		return {{id = tonumber(name:sub(2)), name = name}}
	end
	return q:find("FROM `players`", 1, true) and {{name = "P?"}} or rows
end, staffCommand = function(p) return p.group >= 4 end}
local season
local base = {}
ChaosSeason = {
	current = function() return season end,
	modeMap = {},
	modeFlagsOfGuid = function(guid) return {key = "standard", ssf = false, hc = false, fallen = false} end,
	onMoveItem = function() return 0 end,
	transferBlocked = function() return false end,
	marketRefusal = function() return nil end,
	modesOrbRefusal = function() return nil end,
	modesMove = function(player, item) base.moved = (base.moved or 0) + 1 return item.ok, item.why end
}
local S = ChaosSeason
local players = {}
local function newPlayer(guid, level, group)
	local p = {guid = guid, level = level, group = group or 1, st = {}, cancel = {}, msgs = {}}
	function p:getGuid() return self.guid end
	function p:getId() return self.guid end
	function p:getLevel() return self.level end
	function p:getName() return "P" .. self.guid end
	function p:getGroup() local g = self.group return {getId = function() return g end, getAccess = function() return g >= 4 end} end
	function p:showTextDialog(_, text) self.dialog = text end
	function p:getStorageValue(k) return self.st[k] or -1 end
	function p:setStorageValue(k, v) self.st[k] = v end
	function p:sendCancelMessage(t) self.cancel[#self.cancel + 1] = t end
	function p:sendTextMessage(_, t) self.msgs[#self.msgs + 1] = t end
	function p:registerEvent() end
	players[guid] = p
	return p
end
Player = function(id)
	if type(id) == "string" then
		return players[tonumber(id:match("^P(%d+)$"))]
	end
	return players[id]
end
local modals = {}
ModalWindow = function(id, title, text)
	local w = {id = id, title = title, text = text, buttons = {}}
	function w:addButton(b, t) self.buttons[b] = t end
	function w:setDefaultEnterButton(b) self.enter = b end
	function w:setDefaultEscapeButton(b) self.escape = b end
	function w:sendToPlayer(p) modals[#modals + 1] = {player = p, w = self} end
	return w
end
local recorded = {}
ChaosLeaderboard = {record = function(boardKey, who, value, mode) recorded[#recorded + 1] = {board = boardKey, who = who, value = value} end}

dofile("data/scripts/chaos/ssf_race.lua")
local SR = ChaosSsfRace
local C = Chaos.ssfRaceConfig
ok(queries[1] and queries[1]:find("CREATE TABLE IF NOT EXISTS `chaos_ssf_race`", 1, true), "the table is made at load")
local function cb(field)
	for _, c in ipairs(callbacks) do
		if c[field] then
			return c[field]
		end
	end
end
ok(cb("onTradeRequest") and cb("onTradeAccept") and cb("onJoin") and cb("onDropLoot") and cb("onItemMoved"), "its own callbacks")

-- off: nobody is asked, nothing is wrapped into a refusal
local fresh = newPlayer(1, 1)
events.ChaosSsfRaceStartup.onStartup()
events.ChaosSsfRaceLogin.onLogin(fresh)
eq(#modals, 0, "off: no question")
ok(S.modeFlagsOfGuid ~= nil and SR.wrapped.modeFlagsOfGuid == S.modeFlagsOfGuid, "the season flags are wrapped once")
local wrappedOnce = S.modeFlagsOfGuid
SR.wrapSeason()
eq(S.modeFlagsOfGuid, wrappedOnce, "a second wrap leaves the wrapper alone")

-- on
C.enabled = true
events.ChaosSsfRaceLogin.onLogin(fresh)
eq(#modals, 1, "on: a fresh character is asked")
eq(modals[1].w.id, C.modal, "the race window")
eq(modals[1].w.enter, 2, "enter means no")
eq(modals[1].w.escape, 2, "escape means no")
local declines = newPlayer(2, 3)
events.ChaosSsfRaceLogin.onLogin(declines)
events.ChaosSsfRaceModal.onModalWindow(declines, C.modal, 2, 0)
eq(declines.st[C.storage.base], 2, "a no is stored")
events.ChaosSsfRaceLogin.onLogin(declines)
eq(#modals, 2, "and never asked again")
events.ChaosSsfRaceModal.onModalWindow(fresh, C.modal, 1, 0)
ok(SR.racing(1), "a yes joins the race")
eq(fresh.st[C.storage.base], 1, "the answer is stored")
eq(fresh.st[C.storage.base + 1], 1, "the racing mirror is set")
ok(queries[#queries]:find("INSERT INTO `chaos_ssf_race`", 1, true), "the row is written")
eq(SR.count, 1, "one racer")
local high = newPlayer(3, 40)
events.ChaosSsfRaceLogin.onLogin(high)
eq(#modals, 2, "a character above the offer level is not asked")
local gm = newPlayer(4, 1, 5)
events.ChaosSsfRaceLogin.onLogin(gm)
eq(#modals, 2, "staff is not asked")
local bot = newPlayer(9, 1)
bot.st[7102900] = 1
events.ChaosSsfRaceLogin.onLogin(bot)
eq(#modals, 2, "a tester bot is not asked")

-- the flags
eq(S.modeFlagsOfGuid(1).ssf, true, "the racer's flags say Self-Found")
eq(S.modeFlagsOfGuid(2).ssf, false, "a standard character's do not")

-- no season: the rules of this file
season = nil
local std2 = declines
eq(cb("onTradeRequest")(fresh, std2), false, "a racer cannot trade")
ok(fresh.cancel[#fresh.cancel]:find("cannot trade", 1, true), "with the Self-Found reason")
eq(cb("onTradeRequest")(std2, fresh), false, "nobody trades with a racer")
eq(cb("onTradeAccept")(std2, fresh), false, "nor accepts")
eq(cb("onTradeRequest")(std2, high), true, "two standard characters trade")
local party = {getLeader = function() return std2 end}
eq(cb("onJoin")(party, fresh), false, "a racer does not join a standard party")
local racer2 = newPlayer(5, 2)
SR.join(racer2)
eq(cb("onJoin")({getLeader = function() return racer2 end}, fresh), true, "racers party together")
eq(cb("onJoin")({getLeader = function() return racer2 end}, gm), true, "staff is exempt")
ok(S.transferBlocked(fresh, 2), "a racer sends no gold")
ok(S.transferBlocked(std2, 1), "and receives none")
ok(not S.transferBlocked(std2, 3), "standard to standard stays open")
ok(S.marketRefusal(fresh, "list"), "no market listing")
ok(S.marketRefusal(fresh, "buy"), "no market buy")
eq(S.marketRefusal(fresh, "cancel"), nil, "a cancel stays open")
eq(S.marketRefusal(std2, "buy"), nil, "the market of a standard character")
ok(S.modesOrbRefusal(fresh, "place"), "no Orb Exchange order")
eq(S.modesOrbRefusal(std2, "place"), nil, "a standard character's order")
eq(S.onMoveItem(fresh, {ok = false, why = "loot"}, 1, {}, {x = 1}), 1, "someone else's loot is refused")
ok(fresh.cancel[#fresh.cancel]:find("own loot", 1, true), "with the loot reason")
eq(S.onMoveItem(fresh, {ok = true}, 1, {}, {x = 1}), 0, "its own item moves")
local corpse = {attr = {}}
function corpse:getCorpseOwner() return 1 end
function corpse:setCustomAttribute(k, v) self.attr[k] = v end
cb("onDropLoot")({}, corpse)
eq(corpse.attr[seasonCfg.modes.ownerKey], 1, "the corpse carries its owner")
local item = {attr = {}}
function item:getTopParent() return {isItem = function() return false end} end
function item:getCustomAttribute(k) return self.attr[k] end
function item:setCustomAttribute(k, v) self.attr[k] = v end
function item:removeCustomAttribute(k) self.attr[k] = nil end
function item:getId() return 2148 end
cb("onItemMoved")(fresh, item, 1)
eq(item.attr[seasonCfg.modes.ownerKey], 1, "an item dropped on the ground is its dropper's")
function item:getTopParent() return fresh end
cb("onItemMoved")(fresh, item, 1)
eq(item.attr[seasonCfg.modes.ownerKey], nil, "back in the inventory: the tag goes")

-- a season runs: the season files apply the rules with the racer's flags, this file stays out
season = {id = 3}
eq(cb("onTradeRequest")(fresh, std2), true, "during a season the season's own callback decides")
ok(not S.transferBlocked(fresh, 2), "and the season's transfer rule")
eq(S.marketRefusal(fresh, "list"), nil, "and the season's market rule")
eq(S.modesMove ~= nil and S.onMoveItem(fresh, {ok = false, why = "loot"}, 1, {}, {x = 1}), 0, "and the season's move rule")
eq(S.modeFlagsOfGuid(1).ssf, true, "the racer still plays Self-Found in a season")
S.modeMap[2] = {hc = 1, ssf = 0, reset = 0}
season = nil

-- the ladder and the board
recorded = {}
events.ChaosSsfRaceAdvance.onAdvance(fresh, SKILL_LEVEL, 1, 12)
eq(SR.rowOf(1).best_level, 12, "the best level grows")
eq(recorded[1] and recorded[1].board, "ssf_race", "the racer's level goes to its own board")
eq(recorded[1] and recorded[1].value, 12, "the level")
events.ChaosSsfRaceAdvance.onAdvance(std2, SKILL_LEVEL, 3, 4)
eq(#recorded, 1, "a standard character's level does not")
eq(SR.ladder()[1].player_id, 1, "the race ladder")

-- leaving: a staff command (players have no chat commands)
local msgs = #fresh.msgs
local talk = events["/ssfrace"]
eq(talk.onSay(fresh, "/ssfrace", "leave P1"), false, "a player's words are plain chat")
ok(SR.racing(1), "a player cannot use it")
talk.onSay(gm, "/ssfrace", "status P1")
ok(gm.msgs[#gm.msgs]:find("P1: You race Self-Found", 1, true), "the staff sees a racer's state")
talk.onSay(gm, "/ssfrace", "top")
ok(gm.dialog and gm.dialog:find("1. P", 1, true), "the staff sees the race ladder")
talk.onSay(gm, "/ssfrace", "leave P1")
ok(not SR.racing(1), "left for good")
ok(gm.msgs[#gm.msgs]:find("P1 left", 1, true), "the staff is told")
eq(fresh.st[C.storage.base + 1], 0, "the mirror is cleared")
eq(S.modeFlagsOfGuid(1).ssf, false, "a standard character again")
eq(cb("onTradeRequest")(fresh, std2), true, "and trades again")
events.ChaosSsfRaceModal.onModalWindow(fresh, C.modal, 1, 0)
ok(not SR.racing(1), "no way back into the race")
ok(#fresh.msgs > msgs, "told")

-- the load
rows = {{player_id = 7, joined_at = 1, left_at = 0, best_level = 5, best_at = 1}, {player_id = 8, joined_at = 1, left_at = 9, best_level = 5, best_at = 1}}
SR.load()
eq(SR.count, 1, "the racers of the table at startup")
ok(SR.racing(7) and not SR.racing(8), "who races and who left")
C.enabled = false
gm.dialog = nil
talk.onSay(gm, "/ssfrace", "top")
eq(gm.dialog, nil, "no staff ladder while off")
eq(#SR.ladder(), 0, "no direct ladder while off")
eq(S.modeFlagsOfGuid(7).ssf, false, "off again: nobody is isolated")

if failures > 0 then
	print(string.format("ssf_race_test: %d of %d checks FAILED", failures, checks))
	os.exit(1)
end
print(string.format("ssf_race_test: %d checks ok", checks))
