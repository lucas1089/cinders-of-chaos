-- Run from the server/ folder: luajit tests/npc_lib_test.lua (CI runs it with LuaJIT and Lua 5.3)
-- The base NPC library patch (tools/patch_base_npcs.py) on condensed copies of the stock files (the lines the patch
-- matches are verbatim), then the patched functions with a mock engine: replies as lists of lines (Yberius "twist of
-- fate"), nodes without text, the blessing cost tags, delayed lines for a player who logged out. Also the NPC
-- spellName rewrite of tools/rename_spells.py (a new name with an apostrophe must stay valid Lua).
local fails, checks = 0, 0
local function ok(cond, what)
	checks = checks + 1
	if not cond then
		fails = fails + 1
		print("FAIL " .. what)
	end
end
local function eq(a, b, what)
	ok(a == b, (what or "check") .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end
local load = loadstring or load

-- ---------------------------------------------------------------- condensed stock files
local STOCK_HANDLER = [[
NpcHandler = {}
NpcHandler.__index = NpcHandler
TAG_PLAYERNAME = "|PLAYERNAME|"

	-- Translates all message tags found in msg using parseInfo
	function NpcHandler:parseMessage(msg, parseInfo)
		local ret = msg
		for search, replace in pairs(parseInfo) do
			ret = string.gsub(ret, search, replace)
		end
		return ret
	end

	--    shallDelay is a boolean value. If it is false, the message is not delayed. Default value is true.
	function NpcHandler:say(message, focus, publicize, shallDelay, delay)
		if type(message) == "table" then
			return self:doNPCTalkALot(message, delay or 6000, focus)
		end
		if shallDelay == "wait" then -- the talk delay of the stock file: the text waits as it is now
			addEvent(function(text, focusId)
				if Player(focusId) then
					said[#said + 1] = text
				end
			end, 1000, message, focus)
			return
		end
		said[#said + 1] = message
	end

	function NpcHandler:unGreet(cid)
		if not self:isFocused(cid) then
			return
		end

		local callback = self:getCallback(CALLBACK_FAREWELL)
		if callback == nil or callback() then
			if self:processModuleCallback(CALLBACK_FAREWELL) then
				local msg = self:getMessage(MESSAGE_FAREWELL)
				local player = Player(cid)
				local playerName = player and player:getName() or -1
				local parseInfo = { [TAG_PLAYERNAME] = playerName }
				self:resetNpc(cid)
				msg = self:parseMessage(msg, parseInfo)
				self:say(msg, cid, true)
				self:releaseFocus(cid)
			end
		end
	end

	function NpcHandler:onFarewell(cid)
		self:unGreet(cid)
	end

	function NpcHandler:onCreatureDisappear(creature)
		local cid = creature:getId()
		if getNpcCid() == cid then
			return
		end

		local callback = self:getCallback(CALLBACK_CREATURE_DISAPPEAR)
		if callback == nil or callback(cid) then
			if self:processModuleCallback(CALLBACK_CREATURE_DISAPPEAR, cid) then
				if self:isFocused(cid) then
					self:unGreet(cid)
				end
			end
		end
	end

	function NpcHandler:onWalkAway(cid)
		if self:isFocused(cid) then
			local callback = self:getCallback(CALLBACK_CREATURE_DISAPPEAR)
			if callback == nil or callback() then
				if self:processModuleCallback(CALLBACK_CREATURE_DISAPPEAR, cid) then
					local msg = self:getMessage(MESSAGE_WALKAWAY)

					local player = Player(cid)
					local playerName = player and player:getName() or -1
					local playerSex = player and player:getSex() or 0

					local parseInfo = { [TAG_PLAYERNAME] = playerName }
					local message = self:parseMessage(msg, parseInfo)

					local msg_male = self:getMessage(MESSAGE_WALKAWAY_MALE)
					local message_male = self:parseMessage(msg_male, parseInfo)
					local msg_female = self:getMessage(MESSAGE_WALKAWAY_FEMALE)
					local message_female = self:parseMessage(msg_female, parseInfo)
					if message_female ~= message_male then
						if playerSex == PLAYERSEX_FEMALE then
							selfSay(message_female)
						else
							selfSay(message_male)
						end
					elseif message ~= "" then
						selfSay(message)
					end
					self:resetNpc(cid)
					self:releaseFocus(cid)
				end
			end
		end
	end
]]

local STOCK_MODULES = [[
StdModule = {}

	-- Usage:
		-- keywordHandler:addKeyword({"offer"}, StdModule.say, {npcHandler = npcHandler, text = "I sell many powerful melee weapons."})
	function StdModule.say(cid, message, keywords, parameters, node)
		local npcHandler = parameters.npcHandler
		if npcHandler == nil then
			error("StdModule.say called without any npcHandler instance.")
		end
		local onlyFocus = (parameters.onlyFocus == nil or parameters.onlyFocus == true)
		if not npcHandler:isFocused(cid) and onlyFocus then
			return false
		end

		local parseInfo = {[TAG_PLAYERNAME] = Player(cid):getName()}
		npcHandler:say(npcHandler:parseMessage(parameters.text or parameters.message, parseInfo), cid, parameters.publicize and true)
		if parameters.reset then
			npcHandler:resetNpc(cid)
		end
		return true
	end

	function StdModule.bless(cid, message, keywords, parameters, node)
		local npcHandler = parameters.npcHandler
		if npcHandler == nil then
			error("StdModule.bless called without any npcHandler instance.")
		end

		local player = Player(cid)
		if player:isPremium() or not parameters.premium then
			if player:hasBlessing(parameters.bless) then
				npcHandler:say("Gods have already blessed you with this blessing!", cid)
			elseif not player:removeTotalMoney(parameters.cost) then
				npcHandler:say("You don't have enough money for blessing.", cid)
			else
				player:addBlessing(parameters.bless)
				npcHandler:say("You have been blessed by one of the five gods!", cid)
			end
		end
		npcHandler:resetNpc(cid)
		return true
	end

	function StdModule.travel(cid, message, keywords, parameters, node)
		return true
	end
]]

local STOCK_NPC = [[
local func = function(cid, text, type, e, pcid)
	if Player(pcid):isPlayer() then
		local creature = Creature(cid)
		creature:say(text, type, false, pcid, creature:getPosition())
		e.done = true
	end
end

function doCreatureSayWithDelay(cid, text, type, delay, e, pcid)
	if Player(pcid):isPlayer() then
		e.done = false
		e.event = addEvent(func, delay < 1 and 1000 or delay, cid, text, type, e, pcid)
	end
end
]]

-- ---------------------------------------------------------------- mock engine
said, events, players, creatures = {}, {}, {}, {}
function addEvent(fn, delay, ...)
	events[#events + 1] = {fn = fn, args = {...}, delay = delay}
	return #events
end
local function runEvents()
	local list = events
	events = {}
	for _, e in ipairs(list) do
		e.fn((table.unpack or unpack)(e.args))
	end
end
function Player(cid) return players[cid] end
function Creature(cid) return creatures[cid] end
function getFormattedWorldTime() return "14:05" end

local function makePlayer(cid, level, money)
	local p = {cid = cid, level = level, money = money, blessings = {}}
	function p:getName() return "Tester%1" end -- a "%" in the replacement must stay plain text
	function p:getLevel() return self.level end
	function p:isPlayer() return true end
	function p:isPremium() return true end
	function p:hasBlessing(b) return self.blessings[b] == true end
	function p:addBlessing(b) self.blessings[b] = true end
	function p:removeTotalMoney(amount) -- data/lib/core/player.lua compares the amount with numbers
		if amount <= self.money then
			self.money = self.money - amount
			return true
		end
		return false
	end
	players[cid] = p
	return p
end
local npcLines = {}
local npc = {}
function npc:say(text, type, ghost, target) npcLines[#npcLines + 1] = {text = text, target = target} end
function npc:getPosition() return {x = 1, y = 1, z = 7} end
creatures[9] = npc

-- ---------------------------------------------------------------- the patch tool
local function runPython(fn, text)
	local path = os.tmpname()
	local f = assert(io.open(path, "wb"))
	f:write(text)
	f:close()
	local cmd = "python3 -I -c \"import sys; sys.path.insert(0, 'tools'); import patch_base_npcs as p; "
		.. "t = open(sys.argv[1]).read(); n, s = p." .. fn .. "(t); "
		.. "open(sys.argv[1], 'w').write(n); print(s)\" " .. path
	local h = assert(io.popen(cmd))
	local status = (h:read("*a") or ""):gsub("%s+$", "")
	h:close()
	f = assert(io.open(path, "rb"))
	local out = f:read("*a"):gsub("\r\n", "\n") -- Python on Windows writes \r\n
	f:close()
	os.remove(path)
	return out, status
end

local SKIP = dofile("../tools/ci/testskip.lua")
if SKIP.python("npc_lib_test.lua", "the patch checks") then
	-- the stock library: the table reply fails like on the server (npchandler.lua:311)
	assert(load(STOCK_HANDLER))()
	local h = setmetatable({}, NpcHandler)
	local okStock, err = pcall(h.parseMessage, h, {"a", "b"}, {[TAG_PLAYERNAME] = "x"})
	ok(not okStock and tostring(err):find("table") ~= nil, "stock: gsub on a table fails (" .. tostring(err) .. ")")

	local patched = {}
	for _, t in ipairs({{"patch_npchandler", STOCK_HANDLER, "handler"}, {"patch_modules", STOCK_MODULES, "modules"},
			{"patch_npc_lib", STOCK_NPC, "npc"}}) do
		local text, status = runPython(t[1], t[2])
		eq(status, "patched", t[3] .. ": patch applies to the stock lines")
		local again, status2 = runPython(t[1], text)
		eq(status2, "already", t[3] .. ": second run")
		eq(again, text, t[3] .. ": second run changes nothing")
		local _, status3 = runPython(t[1], "local x = 1\n")
		ok(status3:find("unexpected", 1, true) ~= nil, t[3] .. ": unknown file reported: " .. status3)
		patched[t[3]] = text
	end

	-- ------------------------------------------------------------ the patched library
	assert(load(patched.handler))()
	assert(load(patched.modules))()
	assert(load(patched.npc))()
	local talked
	function NpcHandler:doNPCTalkALot(msgs, interval, cid)
		talked = {msgs = msgs, interval = interval, cid = cid}
		for i, line in ipairs(msgs) do
			doCreatureSayWithDelay(9, line, 1, (i - 1) * interval + 700, {}, cid)
		end
	end
	function NpcHandler:isFocused() return true end
	function NpcHandler:resetNpc() end
	local handler = setmetatable({}, NpcHandler)
	local player = makePlayer(100, 150, 100000)

	-- Yberius "twist of fate": four lines, the cost tag filled for level 150 ((150 - 20) * 200)
	local twist = {npcHandler = handler, text = {
		"This is a special blessing ... |PLAYERNAME|?",
		"It only works when you're killed by other adventurers. ...",
		"Would you like to receive that protection for a sacrifice of |PVPBLESSCOST| gold, child?"}}
	local okSay, sayErr = pcall(StdModule.say, 100, "twist of fate", {"twist of fate"}, twist)
	ok(okSay, "a table reply no longer fails: " .. tostring(sayErr))
	eq(talked and #talked.msgs, 3, "said line by line")
	eq(talked and talked.msgs[1], "This is a special blessing ... Tester%1?", "player name filled, % kept")
	eq(talked and talked.msgs[3], "Would you like to receive that protection for a sacrifice of 26000 gold, child?",
		"twist of fate cost for level 150")
	eq(#twist.text, 3, "the script's own table is not changed")
	eq(twist.text[3]:find("|PVPBLESSCOST|", 1, true) ~= nil, true, "the tag stays in the script's table")
	runEvents()
	eq(#npcLines, 3, "three delayed lines")
	eq(npcLines[3] and npcLines[3].target, 100, "said to the player")

	-- the player logs out during a long reply: the remaining lines are dropped, no error
	npcLines = {}
	StdModule.say(100, "twist of fate", {"twist of fate"}, twist)
	players[100] = nil
	local okEvents, evErr = pcall(runEvents)
	ok(okEvents, "logged out during the reply: " .. tostring(evErr))
	eq(#npcLines, 0, "nothing said to a player who left")
	local okDelay, delayErr = pcall(doCreatureSayWithDelay, 9, "x", 1, 0, {}, 100)
	ok(okDelay, "doCreatureSayWithDelay for a player who left: " .. tostring(delayErr))
	players[100] = player

	-- a node without text (Seymour "dead rat": the action says the line): no error, nothing said
	said = {}
	local okNil, nilErr = pcall(StdModule.say, 100, "5 dead rats", {}, {npcHandler = handler})
	ok(okNil, "a node without text: " .. tostring(nilErr))
	eq(#said, 0, "nothing said for it")

	-- strings as before, with the other tags
	said = {}
	StdModule.say(100, "time", {"time"}, {npcHandler = handler, text = "It is |TIME|, |PLAYERNAME|."})
	eq(said[1], "It is 14:05, Tester%1.", "|TIME| and the name")
	said = {}
	StdModule.say(100, "spiritual", {}, {npcHandler = handler, text = "Sacrifice |BLESSCOST| gold."})
	eq(said[1], "Sacrifice 20000 gold.", "blessing cost capped at level 120")

	-- a line a script says itself, without StdModule.say (O1336): the name is filled the same way
	local function says(message, focus, delay)
		said = {}
		handler:say(message, focus, nil, delay)
		return said[1]
	end
	eq(says("Thanks |PLAYERNAME|, bye |PLAYERNAME|.", 100), "Thanks Tester%1, bye Tester%1.", "own line: every tag, % kept")
	eq(says("100% done, %1 {trade}.", 100), "100% done, %1 {trade}.", "own line without the tag: as it is")
	eq(says("", 100), "", "an empty line stays")
	eq(says("It is |TIME|.", 100), "It is |TIME|.", "own line: only the name is filled")
	eq(says("Obrigado, |PLAYERNAME|! Até logo.", 100), "Obrigado, Tester%1! Até logo.", "a translated line")
	for _, name in ipairs({"Ana", "O'Neil", "Two Words", "a%b", "%PLAYER%0", "x.*[y]", "|PLAYERNAME|"}) do
		players[102] = {getName = function() return name end}
		eq(says("Hi |PLAYERNAME|!", 102), "Hi " .. name .. "!", "the name " .. name)
	end
	players[102] = nil
	eq(says("Hi |PLAYERNAME|!", 102), "Hi |PLAYERNAME|!", "no such player: the line as it is, no error")
	local okNobody, nobodyErr = pcall(says, "Hi |PLAYERNAME|!", nil)
	ok(okNobody and said[1] == "Hi |PLAYERNAME|!", "no player given: the line as it is (" .. tostring(nobodyErr) .. ")")
	eq(says(nil, 100), nil, "nothing to say stays nothing")

	-- a list of lines, said one by one; the script's own list keeps its tags for the next player
	local list = {"Well done, |PLAYERNAME|. ...", "Nothing here.", "Farewell, |PLAYERNAME|!"}
	talked, events, npcLines = nil, {}, {}
	handler:say(list, 100, nil, nil, 50)
	eq(talked and table.concat(talked.msgs, "/"), "Well done, Tester%1. .../Nothing here./Farewell, Tester%1!", "own list")
	eq(talked and talked.interval, 50, "own list: the pause between the lines stays")
	eq(list[1], "Well done, |PLAYERNAME|. ...", "own list: the script's lines are not changed")
	runEvents()
	eq(npcLines[3] and npcLines[3].text, "Farewell, Tester%1!", "own list: the last line said")
	npcLines = {}
	handler:say(list, 100)
	players[100] = nil
	ok(pcall(runEvents) and #npcLines == 0, "own list: the player left, no error and nothing said")
	players[100] = player

	-- a delayed line has the name before it waits; the player may leave or another may talk meanwhile
	events = {}
	eq(says("Wait, |PLAYERNAME|.", 100, "wait"), nil, "delayed: not yet")
	makePlayer(101, 8, 0).getName = function() return "Other" end
	handler:say("You too, |PLAYERNAME|.", 101, nil, "wait")
	runEvents()
	eq(table.concat(said, "/"), "Wait, Tester%1./You too, Other.", "delayed: each player's own name")
	says("Wait, |PLAYERNAME|.", 100, "wait")
	players[100] = nil
	ok(pcall(runEvents) and #said == 0, "delayed: the player left, no error and nothing said")
	players[100] = player

	-- the farewell in the player's language (O1337): the four ways a talk ends, with the callbacks of ChaosI18n.npcMessages
	dofile("data/scripts/chaos/chaos_constants.lua")
	dofile("data/scripts/chaos/i18n_core.lua")
	CALLBACK_GREET, CALLBACK_FAREWELL, CALLBACK_CREATURE_DISAPPEAR, CALLBACK_ONTRADEREQUEST = 5, 6, 2, 12
	MESSAGE_GREET, MESSAGE_FAREWELL, MESSAGE_WALKAWAY, MESSAGE_SENDTRADE = 1, 2, 16, 21
	MESSAGE_WALKAWAY_MALE, MESSAGE_WALKAWAY_FEMALE, PLAYERSEX_FEMALE = 22, 23, 0
	function getNpcCid() return 9 end
	function selfSay(text) said[#said + 1] = text end
	local lines, xmlFile = {}, assert(io.open("data/npc/Veyra the Apothecary.xml", "rb"))
	for key, value in xmlFile:read("*a"):gmatch('key="message_(%w+)" value="([^"]*)"') do lines[key] = value end
	xmlFile:close()
	local function talkers(source)
		assert(load(source))()
		local h = setmetatable({focus = {[103] = true, [104] = true}, callbacks = {}, seen = {}, messages = {
			[MESSAGE_GREET] = "Hello.", [MESSAGE_FAREWELL] = lines.farewell, [MESSAGE_WALKAWAY] = lines.walkaway,
			[MESSAGE_WALKAWAY_MALE] = "Good bye.", [MESSAGE_WALKAWAY_FEMALE] = "Good bye."}}, NpcHandler)
		function NpcHandler:getMessage(id) return self.messages[id] end
		function NpcHandler:setMessage(id, text) self.messages[id] = text end
		function NpcHandler:getCallback(id) return self.callbacks[id] end
		function NpcHandler:setCallback(id, fn) self.callbacks[id] = fn end
		function NpcHandler:processModuleCallback() return true end
		function NpcHandler:isFocused(cid) return self.focus[cid] == true end
		function NpcHandler:releaseFocus(cid) self.focus[cid] = nil end
		function NpcHandler:resetNpc() end
		h.callbacks[CALLBACK_FAREWELL] = function(cid) h.seen[#h.seen + 1] = tostring(cid) return h.stay ~= true end
		ChaosI18n.npcMessages(h)
		return h
	end
	for cid, lang in pairs({[103] = 1, [104] = -1}) do -- 103 reads pt-BR, 104 English
		local p = makePlayer(cid, 8, 0)
		function p:getName() return cid == 103 and "Ana" or "Bob" end
		function p:getSex() return 0 end
		function p:getStorageValue(k) return k == ChaosI18n.STORAGE and lang or -1 end
	end
	local function named(text, name) return (text:gsub("|PLAYERNAME|", name)) end
	local enBye, ptBye = named(lines.farewell, "Bob"), named(ChaosI18n.text("pt-BR", lines.farewell), "Ana")
	local enWalk, ptWalk = lines.walkaway, ChaosI18n.text("pt-BR", lines.walkaway)
	ok(ptBye ~= named(lines.farewell, "Ana") and ptWalk ~= enWalk, "both lines have a pt-BR text: " .. ptBye .. " / " .. ptWalk)
	local function ends(h, how, cid)
		said, h.focus[cid] = {}, true
		h[how](h, how == "onCreatureDisappear" and {getId = function() return cid end} or cid)
		return table.concat(said, "/")
	end
	local stockTalk = talkers(STOCK_HANDLER)
	eq(ends(stockTalk, "onFarewell", 103), named(lines.farewell, "Ana"), "stock: a pt-BR player reads the English farewell")
	eq(ends(stockTalk, "onWalkAway", 103), enWalk, "stock: and the English line of who walks away")
	local talk = talkers(patched.handler)
	for round = 1, 2 do -- one after the other: neither leaves its language to the next
		eq(ends(talk, "onFarewell", 103), ptBye, "bye, pt-BR, round " .. round)
		eq(ends(talk, "onFarewell", 104), enBye, "bye, English")
		eq(ends(talk, "onWalkAway", 103), ptWalk, "walks away, pt-BR")
		eq(ends(talk, "onWalkAway", 104), enWalk, "walks away, English")
		eq(ends(talk, "onCreatureDisappear", 103), ptBye, "leaves the game or the screen, pt-BR")
		eq(ends(talk, "onCreatureDisappear", 104), enBye, "leaves the game or the screen, English")
	end
	eq(talk.seen[1] .. talk.seen[2], "103104", "the script's own callback gets the player")
	eq(talk.focus[103] == nil and talk.focus[104] == nil, true, "and the talk is over")
	talk.stay = true
	eq(ends(talk, "onFarewell", 103), "", "a callback that says no still keeps the talk")
	eq(talk.focus[103], true, "with its player")
	ok(pcall(talk.onFarewell, talk, 999) and pcall(talk.onWalkAway, talk, 999), "somebody without a talk: nothing, no error")
	for _, name in ipairs({"CALLBACK_FAREWELL", "CALLBACK_CREATURE_DISAPPEAR"}) do -- an install with one of the two gets the other
		local func = name == "CALLBACK_FAREWELL" and "NpcHandler:unGreet" or "NpcHandler:onWalkAway"
		local from = patched.handler:find(name, patched.handler:find(func, 1, true), true)
		local half = patched.handler:sub(1, from - 1) .. patched.handler:sub(from):gsub("callback%(cid%)", "callback()", 1)
		local whole, halfStatus = runPython("patch_npchandler", half)
		ok(half ~= patched.handler and halfStatus == "patched" and whole == patched.handler, name .. " alone is put right: " .. halfStatus)
	end
	local oddBye = patched.handler:gsub("callback%(cid%) then", "callback(nil) then")
	local keptBye, oddStatus = runPython("patch_npchandler", oddBye)
	ok(oddStatus:find("unexpected", 1, true) ~= nil and keptBye == oddBye, "other lines are reported and left alone: " .. oddStatus)
	for _, func in ipairs({"unGreet", "onWalkAway"}) do -- the new lines in a note do not stand for the function that runs
		local a = patched.handler:find("\tfunction NpcHandler:" .. func, 1, true)
		local _, b = patched.handler:find("\n\tend\n", a, true)
		local head = patched.handler:find("\n", a, true) -- the end of the function's first line
		local lines = patched.handler:sub(head + 1, b)
		local dashed = "\t--" .. lines:gsub("\n(.)", "\n\t--%1")
		for where, note in pairs({["block note"] = "--[[ a note\n" .. lines .. "]]\n", ["levelled note"] = "\t--[=[ a note ]]\n" .. lines .. "]=]\n",
				["line notes"] = dashed, ["string"] = "local _ = [==[\n" .. lines .. "]==]\n"}) do
			for _, inside in ipairs({false, true}) do -- before the whole file, and as the first lines of the function itself
				local what = func .. ", " .. where .. (inside and " inside it" or " outside")
				local function runs(call)
					local body = lines:gsub("callback%(cid%)", call, 1)
					return (inside and "" or note) .. patched.handler:sub(1, head) .. (inside and note or "") .. body .. patched.handler:sub(b + 1)
				end
				local noted, notedStatus = runPython("patch_npchandler", runs("callback(nil)"))
				ok(notedStatus:find("unexpected", 1, true) ~= nil and noted == runs("callback(nil)"), what .. ": does not hide other lines: " .. notedStatus)
				noted, notedStatus = runPython("patch_npchandler", runs("callback()"))
				ok(notedStatus == "patched" and noted == runs("callback(cid)"), what .. ": nor the stock ones: " .. notedStatus)
				noted, notedStatus = runPython("patch_npchandler", runs("callback(cid)"))
				ok(notedStatus == "already" and noted == runs("callback(cid)"), what .. ": patched stays: " .. notedStatus)
			end
		end
	end
	assert(load(patched.handler))()

	-- a server with the patch of before (no name): it ends at the same file as the stock one; an unknown opening stays
	local function cut(text, from, to)
		local a = assert(text:find(from, 1, true))
		local b = assert(text:find(to, a, true))
		return text:sub(1, a - 1) .. text:sub(b)
	end
	local before = cut(patched.handler, "\t\t-- Chaos: the player's name", "\t\tif type(message) == \"table\"")
	ok(before:find("named", 1, true) == nil and before:find("nothing to say", 1, true) ~= nil, "the file of an earlier install")
	local again, status = runPython("patch_npchandler", before)
	ok(status == "patched" and again == patched.handler, "an earlier install gets the name: " .. status)
	local odd = before:gsub("if message == nil then", "if not message then")
	local kept, status2 = runPython("patch_npchandler", odd)
	ok(status2:find("unexpected", 1, true) ~= nil and kept == odd, "another opening is reported and left alone: " .. status2)

	-- the costs
	eq(StdModule.chaosBlessCost(8, false), 2000, "blessing, level 8")
	eq(StdModule.chaosBlessCost(50, false), 6000, "blessing, level 50")
	eq(StdModule.chaosBlessCost(300, false), 20000, "blessing, level 300")
	eq(StdModule.chaosBlessCost(50, true), 6000, "twist of fate, level 50")
	eq(StdModule.chaosBlessCost(1000, true), 50000, "twist of fate, level 1000")
	eq(StdModule.chaosCost(player, 10000), 10000, "a number cost stays")

	-- "yes": StdModule.bless with the cost tag charges the level's cost (stock: compare string with number)
	said = {}
	local okBless, blessErr = pcall(StdModule.bless, 100, "yes", {"yes"},
		{npcHandler = handler, cost = "|PVPBLESSCOST|", bless = 6})
	ok(okBless, "bless with a cost tag: " .. tostring(blessErr))
	eq(player.money, 100000 - 26000, "26000 gold taken")
	eq(player.blessings[6], true, "twist of fate given")
	local poor = makePlayer(101, 150, 100)
	StdModule.bless(101, "yes", {"yes"}, {npcHandler = handler, cost = "|BLESSCOST|", bless = 1})
	eq(poor.blessings[1], nil, "not enough money: no blessing")
	eq(said[#said], "You don't have enough money for blessing.", "not enough money: said so")

	-- ------------------------------------------------------------ rename_spells.py: NPC spellName with an apostrophe
	local SCRIPT = "keywordHandler:addSpellKeyword({'intense', 'wound', 'cleansing'}, {npcHandler = npcHandler, "
		.. "spellName = 'Intense Wound Cleansing', price = 6000})\n"
		.. "keywordHandler:addSpellKeyword({'berserk'}, {npcHandler = npcHandler, spellName = 'Reaver's Spin', price = 2500})\n"
		.. "keywordHandler:addSpellKeyword({'strike'}, {npcHandler = npcHandler, spellName = 'Apprentice\\'s Strike'})\n"
		.. "keywordHandler:addSpellKeyword({'x'}, {npcHandler = npcHandler, spellName = \"Divine Healing\"})\n"
	local path = os.tmpname()
	local f = assert(io.open(path, "wb"))
	f:write(SCRIPT)
	f:close()
	local cmd = "python3 -I -c \"import sys; sys.path.insert(0, 'tools'); import rename_spells as r; "
		.. "rows, names, runes = r.load(); t = open(sys.argv[1]).read(); n, c = r.rename_npc_lua(t, names); "
		.. "m, c2 = r.rename_npc_lua(n, names); open(sys.argv[1], 'w').write(n); print(c, c2, m == n)\" " .. path
	local hp = assert(io.popen(cmd))
	local counts = (hp:read("*a") or ""):gsub("%s+$", "")
	hp:close()
	f = assert(io.open(path, "rb"))
	local renamed = f:read("*a")
	f:close()
	os.remove(path)
	eq(counts, "4 0 True", "rename: three renamed + one broken line repaired, second run changes nothing")
	ok(load(renamed) ~= nil, "renamed script is valid Lua")
	ok(renamed:find("spellName = 'Warlord\\'s Resolve'", 1, true) ~= nil, "apostrophe escaped in single quotes")
	ok(renamed:find("spellName = 'Reaver\\'s Spin'", 1, true) ~= nil, "broken line of an older run repaired")
	ok(renamed:find("spellName = 'Kindling Spark'", 1, true) ~= nil, "escaped stock name found and renamed")
	ok(renamed:find("spellName = \"Dawn's Mending\"", 1, true) ~= nil, "double quotes: apostrophe as it is")
end

if fails > 0 then
	print(("npc_lib_test: %d of %d checks failed"):format(fails, checks))
	os.exit(1)
end
print(("npc_lib_test: all %d checks passed"):format(checks))
