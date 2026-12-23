-- Run from the server/ folder: luajit tests/forge_npcs_test.lua (and lua5.3; CI runs both)
-- NPCs made in the Forge (O1082; forge_npcs_config.lua, forge_npcs_core.lua, forge_npcs.lua, data/npc/scripts/forge_npc.lua): the real list
-- (rules, files, pt-BR of every line), what a line means, costs and refusals, the real shared script on a small NPC library
-- (tools/forge/npctalk.lua), the startup placement on a mocked engine.
local checks, failures = 0, 0
local function check(cond, label)
	checks = checks + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. label)
	end
end
local function eq(a, b, label)
	check(a == b, label .. " (" .. tostring(a) .. " ~= " .. tostring(b) .. ")")
end

dofile("data/scripts/chaos/forge_npcs_core.lua")
local K = ChaosForgeNpcsCore
local cfg = dofile("data/scripts/chaos/forge_npcs_config.lua")
local service = dofile("data/scripts/chaos/service_npcs_config.lua")
local windows = {}
for key, n in pairs(service.npcs) do
	windows[key] = n.window and true or nil
end

-- ---------------------------------------------------------------- the real list
for _, p in ipairs(K.validate(cfg, windows)) do
	check(false, p)
end
dofile("data/scripts/chaos/i18n_core.lua")
local pt = ChaosI18n.strings["pt-BR"]
check(pt["Not while you are in a fight."] ~= nil and pt["That cannot be done now."] ~= nil, "the shared refusals have a pt-BR entry")
for _, npc in ipairs(cfg.npcs) do
	for _, t in ipairs(K.texts(npc)) do
		check(pt[t] ~= nil, npc.name .. ": a line with no pt-BR entry: " .. t)
	end
	local f = io.open("data/npc/" .. npc.name .. ".xml")
	check(f ~= nil, npc.name .. ": has its XML")
	if f then
		check(f:read("*a"):find('script="forge_' .. npc.key .. '.lua"', 1, true) ~= nil, npc.name .. ": the XML names forge_" .. npc.key .. ".lua")
		f:close()
	end
	f = io.open("data/npc/scripts/forge_" .. npc.key .. ".lua")
	check(f ~= nil and f:read("*a"):find('FORGE_NPC = "' .. npc.key .. '"', 1, true) ~= nil, npc.name .. ": its script names its key")
end

-- ---------------------------------------------------------------- a made up NPC
local npc = {
	key = "ferryman", name = "Old Ferryman", place = {x = 100, y = 100, z = 7},
	nodes = {
		{words = {"passage", "passagem"}, say = "To the isle, |PLAYERNAME|? {yes} or {no}.", nodes = {
			{words = {"yes", "sim"}, level = 50, gold = 100, items = {{2148, 5}}, refuse = "Come back stronger, with 100 gold.", say = "Hold on.",
				does = {act = "travel", x = 200, y = 200, z = 7}},
			{words = {"no", "não"}, say = "Another day."}
		}},
		{words = {"isle"}, say = "A cold place.", nodes = {{words = {"cold"}, say = "Wear wool."}}},
		{words = {"isle passage"}, say = "The long way."},
		{words = {"rest"}, say = "Sleep.", does = {act = "heal"}},
		{words = {"badge"}, gold = 10, refuse = "Ten gold.", say = "Here.", does = {act = "give", items = {{2160, 2}}}},
		{words = {"bank"}, say = "Look.", does = {act = "window", window = "banker"}}
	}
}
eq(#K.faults(npc, windows), 0, "a sound NPC has no fault")
local function heard(path, line)
	local n, p = K.hear(npc, path, line)
	return n and n.say, p and table.concat(p, ".")
end
eq(select(2, heard({}, "a PASSAGE, please!")), "1", "a word inside a line, any case; the talk goes on below it")
eq(heard({}, "passages"), nil, "part of a word is not the word")
eq(heard({}, "yes"), nil, "an answer below is not heard on top")
eq(heard({1}, "Sim."), "Hold on.", "below, in Portuguese")
eq(select(2, heard({1}, "yes")), "", "yes ends the question")
eq(select(2, heard({1}, "não")), "", "no ends it too")
eq(heard({1}, "isle"), "A cold place.", "another subject from below")
eq(select(2, heard({2}, "cold")), "2", "an answer with nothing below stays where it was")
eq(heard({}, "the isle passage"), "The long way.", "the longest word wins")
eq(heard({9}, "rest"), "Sleep.", "a place that is gone counts as the top")

local function fault(change, want)
	local copy = {key = "x1", name = "Some One", place = {town = 2}, nodes = {{words = {"job"}, say = "Work."}}}
	change(copy, copy.nodes[1])
	local got = {}
	for _, f in ipairs(K.faults(copy, windows)) do
		got[#got + 1] = f[2]
	end
	eq(table.concat(got, " "), want, "fault " .. want)
end
fault(function(n) n.key = "X" end, "key")
fault(function(n) n.name = "bob" end, "name")
fault(function(n) n.place = {x = 1} end, "place")
fault(function(_, a) a.words = {} end, "words")
fault(function(_, a) a.words = {"a"} end, "word")
fault(function(_, a) a.words = {"trade goods"} end, "taken")
fault(function(n) n.nodes[2] = {words = {"Job"}, say = "Again."} end, "twice")
fault(function(_, a) a.say = "" end, "say")
fault(function(_, a) a.say = "100% sure." end, "percent")
fault(function(_, a) a.gold = 5 end, "refuse")
fault(function(_, a) a.level, a.refuse = 0, "No." end, "level")
fault(function(_, a) a.does = {act = "dance"} end, "act")
fault(function(_, a) a.does = {act = "travel", x = 1} end, "travel")
fault(function(_, a) a.does = {act = "give", items = {{2160, 1}}} end, "free")
fault(function(_, a) a.does = {act = "window", window = "rumours"} end, "window")
fault(function(_, a) a.say = "Ask about {gold}." end, "promise")
eq(#K.validate({npcs = {npc, npc}}, windows), 1, "one key twice")

-- ---------------------------------------------------------------- the real script
local talk = dofile("../tools/forge/npctalk.lua")
local params = {message_greet = "Ahoy, |PLAYERNAME|. A {passage}?", message_farewell = "Bye, |PLAYERNAME|.", message_walkaway = "Hm.", module_shop = "1"}
local function say(who, ...)
	local r = talk({npc = npc, params = params, pt = {["Hold on."] = "Segure firme.", ["Ahoy, |PLAYERNAME|. A {passage}?"] = "Olá, |PLAYERNAME|. Uma {passagem}?"},
		windows = windows, who = who, lines = {...}})
	check(r.error == nil, "the script runs: " .. tostring(r.error))
	local rows = {}
	for _, row in ipairs(r.talk or {}) do
		if row.kind ~= "player" then
			rows[#rows + 1] = row.kind .. (row.text and "=" .. row.text or "") .. (row.more and "x" .. row.more or "")
		end
	end
	return table.concat(rows, " | "), r.who
end
eq(say({}, "passage"), "", "no greeting, no answer")
eq(say({}, "hi", "bye"), "npc=Ahoy, Aelin. A {passage}? | npc=Bye, Aelin.", "greeting and farewell")
local got, who = say({level = 60, gold = 150, items = {[2148] = 7}}, "hi", "passage", "yes", "yes")
eq(got, "npc=Ahoy, Aelin. A {passage}? | npc=To the isle, Aelin? {yes} or {no}. | took=2148x5 | paid=100 | npc=Hold on. | travel=200,200,7 | silent",
	"pays, says, travels, and the question is over")
eq(who.gold, 50, "the gold left")
eq(say({level = 10, gold = 150, items = {[2148] = 7}}, "hi", "passage", "yes"):match("| ([^|]+)$"), "npc=Come back stronger, with 100 gold.", "too low")
got, who = say({level = 60, gold = 99, items = {[2148] = 7}}, "hi", "passage", "yes")
eq(got:match("| ([^|]+)$"), "npc=Come back stronger, with 100 gold.", "too poor")
eq(who.items[2148], 7, "nothing taken")
got, who = say({level = 60, gold = 150, items = {[2148] = 7}, broke = true}, "hi", "passage", "yes")
eq(who.items[2148], 7, "the gold fails: the items go back")
check(not got:find("travel", 1, true), "and nobody travels")
eq(say({level = 60, gold = 150, items = {[2148] = 7}, fight = true}, "hi", "passage", "yes"):match("| ([^|]+)$"), "npc=Not while you are in a fight.",
	"no travel in a fight")
eq(say({lang = "pt-BR", level = 60, gold = 100, items = {[2148] = 5}}, "oi", "passagem", "sim"):match("npc=([^|]+) | travel"), "Segure firme.", "in Portuguese")
eq(say({lang = "pt-BR"}, "oi"), "npc=Olá, Aelin. Uma {passagem}?", "the greeting in Portuguese")
eq(say({}, "hi", "troca"):match("| (.+)$"), "shop", "the shop opens on the pt-BR word")
eq(say({gold = 10}, "hi", "rest", "badge", "bank"):match("| (npc=Sleep.+)$"),
	"npc=Sleep. | heal | paid=10 | npc=Here. | gave=2160x2 | npc=Look. | window=" .. service.npcs.banker.window.opcode, "heal, give, window")
got = talk({npc = npc, params = params, single = {[2148] = true}, who = {level = 60, gold = 150, items = {[2148] = 7}}, lines = {"hi", "passage", "yes"}})
eq(got.who.items[2148], 7, "a piece that does not stack is never taken")

-- ---------------------------------------------------------------- the placement
do
	local printed, made, events, standing = {}, {}, {}, {}
	local realPrint = print
	print = function(t) printed[#printed + 1] = t end
	Chaos, ChaosNpcPlace = {}, {
		place = function(name, temple) made[#made + 1] = name .. "@" .. temple.x return {} end,
		create = function(name, pos) made[#made + 1] = name .. "@" .. pos.x return {} end
	}
	Position = function(x, y, z) return {x = x, y = y, z = z} end
	Tile = function(pos) return pos.x < 500 and {getGround = function() return {} end} or nil end
	Town = function(id) return id == 2 and {getTemplePosition = function() return {x = 777} end} or nil end
	Game = {getSpectators = function() return standing end}
	configKeys = {MAP_NAME = 1}
	configManager = {getString = function() return "world" end}
	addEvent = function(f) events[#events + 1] = f end
	GlobalEvent = function() return {register = function(e) ChaosTestStartup = e end} end
	dofile("data/scripts/chaos/forge_npcs.lua")
	local M = ChaosForgeNpcs
	M.cfg = {enabled = true, delayMs = 1, offsets = {}, npcs = {}}
	ChaosTestStartup.onStartup()
	local none = #events
	M.cfg.npcs = {npc, {key = "a1", name = "Ann", place = {town = 2}, nodes = {}}, {key = "b1", name = "Ben", place = {town = 9}, nodes = {}},
		{key = "c1", name = "Cid", place = {x = 900, y = 1, z = 7}, nodes = {}}, {key = "d1", name = "Dan", place = {x = 1, y = 1, z = 7, map = "other"}, nodes = {}}}
	ChaosTestStartup.onStartup()
	events[1]()
	print = realPrint
	eq(none, 0, "an empty list starts nothing")
	eq(table.concat(made, " "), "Old Ferryman@100 Ann@777", "a tile and a temple")
	local all = table.concat(printed, "\n")
	check(all:find("Ben not placed: no town 9", 1, true) and all:find("Cid not placed: no ground", 1, true) and all:find("Dan not placed: another map", 1, true),
		"the others say why: " .. all)
	made, standing = {}, {{isNpc = function() return true end, getName = function() return "Old Ferryman" end}}
	M.place(npc)
	eq(#made, 0, "a reload places nobody twice")
end

print(string.format("forge_npcs_test: %d checks, %d failures", checks, failures))
os.exit(failures == 0 and 0 or 1)
