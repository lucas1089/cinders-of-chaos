-- Run from the server/ folder: luajit tests/questguide_test.lua (or lua5.3; CI runs both)
-- Quest guide wisp (O890; questguide.lua, questguide_core.lua, questguide_config.lua; client game_questguide; server/README.md
-- "Quest guide wisp (O890)"). Checks: the opcode (123: free, unique, named by no other script or client module, the client
-- module listens on it); the core (name cut, clean, the main quest row, the quest goals, the source order, payload, signature,
-- the switch); and questguide.lua on a mocked engine: nothing before an `on` hello, the target after it, only changes after
-- that, `off` stops, staff get nothing, the main quest wins over the goals, a goal when the step names no place, logout clears.
local POSIX = dofile("tests/lib/posix.lua")
POSIX.need("questguide_test", "ls")
local fails, checks = 0, 0
local function ok(cond, what)
	checks = checks + 1
	if not cond then
		fails = fails + 1
		print("FAIL " .. what)
	end
end
local function eq(a, b, what)
	ok(a == b, what .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end
local function readFile(path)
	local f = io.open(path, "r")
	if not f then return nil end
	local s = f:read("*a")
	f:close()
	return s
end

-- ---------------------------------------------------------------- mocked engine
local registry, sent, online = {}, {}, {}
local NEXT
json = {encode = function() return "{}" end, decode = function() return NEXT end}
local function event()
	return function(name)
		local e = {name = name}
		function e:type() end
		function e:register() registry[name] = self end
		function e:interval(ms) self.ms = ms end
		return e
	end
end
CreatureEvent = event()
GlobalEvent = event()
Player = function(id) return online[id] end

dofile("data/scripts/chaos/chaos_constants.lua")
function Chaos.send(player, opcode, action, data)
	sent[#sent + 1] = {who = player:getId(), opcode = opcode, action = action, data = data}
	return true
end
function Chaos.decode() return NEXT end

-- ---------------------------------------------------------------- the opcode
eq(ChaosOpcodes.questGuide, 123, "opcode 123")
local seen = {}
for name, v in pairs(ChaosOpcodes) do
	ok(seen[v] == nil, "opcode " .. tostring(v) .. " used twice (" .. name .. ", " .. tostring(seen[v]) .. ")")
	seen[v] = name
end
for _, v in ipairs({1, 67, 73, 89, 91, 92, 99, 106, 107, 120, 136, 181, 201, 202, 126, 127,
		140, 144, 145, 146, 210, 212, 213, 230, 246}) do
	ok(ChaosOpcodes.questGuide ~= v, "not an opcode of the reference server, the admin app or the client: " .. v)
end
local consts = readFile("data/scripts/chaos/chaos_constants.lua")
local _, named = consts:gsub("ChaosOpcodes[%.%w_]*%s*=%s*123%f[%D]", "")
eq(named, 1, "the constants file names opcode 123 once")
local scanned = 0
local ls = io.popen("ls ../client/overlay/modules 2>/dev/null")
local others = 0
for dir in ls:lines() do
	if dir ~= "game_questguide" then
		local ph = io.popen("ls ../client/overlay/modules/" .. dir .. "/*.lua 2>/dev/null")
		for file in ph:lines() do
			scanned = scanned + 1
			local s = readFile(file)
			if s and not file:find("_test.lua", 1, true) and (s:find("[Oo][Pp][Cc][Oo][Dd][Ee][%w_]*%s*=%s*123%f[%D]") or s:find("xtended[%w]*Opcode%(%s*123%f[%D]")) then
				others = others + 1
				print("opcode 123 in " .. file)
			end
		end
		ph:close()
	end
end
POSIX.found(scanned, "the client module scripts")
ls:close()
eq(others, 0, "no other client module on 123")
local clientCore = readFile("../client/overlay/modules/game_questguide/questguide_core.lua")
ok(clientCore and clientCore:find("OPCODE = 123", 1, true) ~= nil, "the client module listens on 123")

-- ---------------------------------------------------------------- the core
dofile("data/scripts/chaos/questguide_core.lua")
local G = ChaosQuestGuideCore
eq(G.name("  Warden\nYsolde  ", 60), "Warden Ysolde", "name cleaned")
eq(G.name("abcdef", 3), "abc", "name cut")
eq(G.name("Ação longa", 3), "Açã", "name cut by whole characters")
local t = G.clean({x = 100.7, y = 200, z = 7, n = "Troll"}, "quests")
ok(t and t.x == 100 and t.y == 200 and t.z == 7 and t.n == "Troll" and t.s == "quests", "clean")
eq(G.clean({x = 1, y = 2, z = 16}), nil, "z out of range")
eq(G.clean({x = -1, y = 2, z = 7}), nil, "x out of range")
eq(G.clean({x = "a", y = 2, z = 7}), nil, "x not a number")
eq(G.clean({x = 0 / 0, y = 2, z = 7}), nil, "x NaN")
eq(G.clean(nil), nil, "no table")
t = G.clean({pos = {x = 5, y = 6, z = 8}, label = "the Troll ground"}, "mainquest")
ok(t and t.x == 5 and t.n == "the Troll ground", "clean takes pos and label")

local view = {rows = {{title = "Slay 10 trolls", state = "open", where = {k = "pos", pos = {x = 32354, y = 32129, z = 8}, label = "Troll"}}}}
t = G.fromMainQuest(view)
ok(t and t.x == 32354 and t.z == 8 and t.n == "Troll" and t.s == "mainquest", "main quest place")
view.rows[1].where.label = ""
eq(G.fromMainQuest(view).n, "Slay 10 trolls", "no label: the step title")
view.rows[1].state = "done"
eq(G.fromMainQuest(view), nil, "a done step (the NPC turn-in comes next) names no place")
eq(G.fromMainQuest({rows = {}}), nil, "hidden quest")
eq(G.fromMainQuest({rows = {{title = "x", state = "open", where = {k = "npc", name = "Warden Ysolde"}}}}), nil, "unresolved NPC")
eq(G.fromMainQuest({rows = {{title = "x", state = "open"}}}), nil, "no where")

t = G.fromGoals({{k = "questgoal", x = "bad"}, {k = "questgoal", x = 10, y = 11, z = 7, n = "Tale"}})
ok(t and t.x == 10 and t.s == "quests" and t.n == "Tale", "first clean goal")
eq(G.fromGoals({}), nil, "no goals")

local calls = {}
t = G.pick({"a", "b", "c"}, {
	a = function() calls[#calls + 1] = "a" return nil end,
	b = function() calls[#calls + 1] = "b" error("boom") end,
	c = function() calls[#calls + 1] = "c" return {x = 1, y = 1, z = 7} end,
})
eq(table.concat(calls, ","), "a,b,c", "sources asked in order, an error skipped")
ok(t and t.x == 1, "the first with a place wins")
eq(G.pick({"a"}, {}), nil, "no source")

local p = G.payload({x = 1, y = 2, z = 3, n = "n", s = "quests", extra = true})
ok(p.x == 1 and p.s == "quests" and p.extra == nil, "payload fields")
eq(next(G.payload(nil)), nil, "no target: an empty payload")
eq(G.sig(nil), "none", "sig of none")
ok(G.sig({x = 1, y = 2, z = 3, n = "a", s = "b"}) ~= G.sig({x = 1, y = 2, z = 3, n = "a", s = "c"}), "sig sees the source")

eq(G.parseSwitch({action = "hello", data = {on = true}}), true, "hello on")
eq(G.parseSwitch({action = "set", data = {on = false}}), false, "set off")
eq(G.parseSwitch({action = "set", data = {on = 1}}), nil, "on must be a boolean")
eq(G.parseSwitch({action = "other", data = {on = true}}), nil, "other action")
eq(G.parseSwitch("x"), nil, "not a table")

-- ---------------------------------------------------------------- the engine file on a mocked engine
local function newPlayer(id, group)
	local pl = {id = id, group = group or 1, events = {}}
	function pl:getId() return self.id end
	function pl:getGroup() local g = self.group return {getId = function() return g end} end
	function pl:registerEvent(n) self.events[n] = true end
	online[id] = pl
	return pl
end

local mqWhere = {k = "npc", name = "Warden Ysolde"}
local mqState = "open"
ChaosMainQuest = {
	view = function(player)
		return {rows = {{title = "Talk to Warden Ysolde", state = mqState, where = mqWhere}}}, "pt"
	end,
	resolveWhere = function(player, where, lang)
		if where and where.k == "npc" then
			return {k = "npc", name = where.name, pos = {x = 32000, y = 32100, z = 7}, label = where.name .. "/" .. lang}
		end
		return where
	end,
}
local goals = {{k = "questgoal", x = 33000, y = 31000, z = 9, n = "A tale"}}
ChaosPoi = {goalsOf = function() return goals end}

dofile("data/scripts/chaos/questguide.lua")
local Q = ChaosQuestGuide
ok(registry.ChaosQuestGuideLogin and registry.ChaosQuestGuideExtended and registry.ChaosQuestGuideLogout and registry.ChaosQuestGuideThink,
	"events registered")
eq(registry.ChaosQuestGuideThink.ms, Q.cfg.checkMs, "think interval")

local a = newPlayer(1)
registry.ChaosQuestGuideLogin.onLogin(a)
ok(a.events.ChaosQuestGuideExtended and a.events.ChaosQuestGuideLogout, "player events")
registry.ChaosQuestGuideThink.onThink(2000)
eq(#sent, 0, "nothing before a hello")

NEXT = {action = "hello", data = {on = true}}
registry.ChaosQuestGuideExtended.onExtendedOpcode(a, 999, "x")
eq(#sent, 0, "another opcode is ignored")
registry.ChaosQuestGuideExtended.onExtendedOpcode(a, 123, "x")
eq(#sent, 1, "the target after the hello")
local m = sent[1]
ok(m.opcode == 123 and m.action == "target" and m.data.x == 32000 and m.data.s == "mainquest", "the main quest NPC")
eq(m.data.n, "Warden Ysolde/pt", "resolved in the character's language")

registry.ChaosQuestGuideThink.onThink(2000)
eq(#sent, 1, "unchanged: nothing sent")

mqWhere = {k = "pos", pos = {x = 32354, y = 32129, z = 8}, label = "Troll"}
registry.ChaosQuestGuideThink.onThink(2000)
eq(#sent, 2, "a new step: sent again")
eq(sent[2].data.n, "Troll", "the hunting place")

mqWhere = nil
registry.ChaosQuestGuideThink.onThink(2000)
eq(sent[3].data.s, "quests", "a step with no place: the first quest goal")
eq(sent[3].data.z, 9, "the goal's floor")

goals = {}
registry.ChaosQuestGuideThink.onThink(2000)
eq(next(sent[4].data), nil, "no target: an empty one")

NEXT = {action = "set", data = {on = false}}
Chaos.decode = function() return NEXT end
registry.ChaosQuestGuideExtended.onExtendedOpcode(a, 123, "x")
mqWhere = {k = "pos", pos = {x = 1, y = 1, z = 7}, label = "X"}
registry.ChaosQuestGuideThink.onThink(2000)
eq(#sent, 4, "off: nothing more")
ok(Q.watch[1] == nil, "off clears the watch")

local s = newPlayer(2, 5)
NEXT = {action = "hello", data = {on = true}}
registry.ChaosQuestGuideExtended.onExtendedOpcode(s, 123, "x")
eq(next(sent[#sent].data), nil, "staff: no target")

NEXT = {action = "hello", data = {on = true}}
registry.ChaosQuestGuideExtended.onExtendedOpcode(a, 123, "x")
ok(Q.watch[1], "watching again")
registry.ChaosQuestGuideLogout.onLogout(a)
ok(Q.watch[1] == nil and Q.sent[1] == nil, "logout clears")
online[2] = nil
registry.ChaosQuestGuideThink.onThink(2000)
ok(Q.watch[2] == nil, "a character gone is dropped")

-- a cargo on the road first (O1353), then the campaign act quest (phase 2)
eq(Q.cfg.order[1], "caravan", "the caravan source first")
eq(Q.cfg.order[2], "campaign", "then the campaign source")
ChaosCaravan = {guideTarget = function() return {pos = {x = 40200, y = 40030, z = 7}, n = "Caravan"} end}
eq(Q.targetOf(newPlayer(9)).s, "caravan", "a cargo is the target while it is on the road")
ChaosCaravan = nil
ChaosCampaign = {guideTarget = function() return {pos = {x = 40145, y = 40030, z = 7}, n = "Ato I"} end}
local tc = Q.targetOf(newPlayer(9))
ok(tc and tc.s == "campaign" and tc.x == 40145 and tc.n == "Ato I", "the campaign target wins")
ChaosCampaign = {guideTarget = function() return nil end}
tc = Q.targetOf(newPlayer(10))
ok(tc == nil or tc.s ~= "campaign", "no campaign target: the next source")
ChaosCampaign = nil
ok((readFile("data/scripts/chaos/campaign.lua") or ""):find("function X.guideTarget", 1, true) ~= nil, "campaign exports guideTarget")

-- the exports the guide reads
ok((readFile("data/scripts/chaos/mainquest.lua") or ""):find("W.resolveWhere = resolveWhere", 1, true) ~= nil, "main quest exports resolveWhere")
ok((readFile("data/scripts/chaos/poi.lua") or ""):find("I.goalsOf = goalsOf", 1, true) ~= nil, "poi exports goalsOf")

print(string.format("questguide_test: %d checks, %d failures", checks, fails))
if fails > 0 then os.exit(1) end
