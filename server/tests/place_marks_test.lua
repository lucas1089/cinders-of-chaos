-- Run from the server/ folder: luajit tests/place_marks_test.lua (and lua5.3; CI runs both)
-- Place labels and interaction marks (O889; place_marks_core.lua, place_marks.lua, place_marks_config.lua): the config,
-- labels (one per tile, both languages, capped, stable order), NPC kinds by name and by word, object ids from the depot and
-- season configs as client ids, fixed points, the hello and the engine glue (who draws the labels, the list sent once,
-- the old orange texts skipped for those players, the hunt teleport labels in both languages).
local failures, checks = 0, 0
local function check(cond, label)
	checks = checks + 1
	if not cond then
		failures = failures + 1
		io.write("FAIL " .. label .. "\n")
	end
end
local function eq(a, b, label)
	check(a == b, tostring(label) .. " (" .. tostring(a) .. " ~= " .. tostring(b) .. ")")
end

dofile("data/scripts/chaos/place_marks_core.lua")
local K = ChaosPlaceMarksCore
local cfg = dofile("data/scripts/chaos/place_marks_config.lua")

-- ---------------------------------------------------------------- config
local problems = K.validate(cfg)
for _, p in ipairs(problems) do
	io.write("config: " .. p .. "\n")
end
eq(#problems, 0, "the shipped config is valid")
check(#K.validate({opcode = 0, kinds = {"shop"}, npcs = {A = "nope"}, npcWords = {{"Up", "shop"}}, objects = {x = {1}},
	points = {{kind = "shop"}}, maxLabels = 0}) >= 6, "a bad config names every problem")
-- every NPC the config names exists in data/npc
for name in pairs(cfg.npcs) do
	local f = io.open("data/npc/" .. name .. ".xml", "r")
	check(f ~= nil, "npc file of " .. name)
	if f then
		f:close()
	end
end

-- ---------------------------------------------------------------- labels
local labels = K.labels({maxLabels = 3}, {
	{{pos = {x = 10, y = 5, z = 7}, en = "Rat Cave, levels 1-20", pt = "Caverna, níveis 1-20"},
		{pos = {x = 2, y = 5, z = 7}, en = "Back to the teleport room"},
		{pos = {x = 1, y = 1, z = 8}, en = "  Deep\nHall  ", pt = ""}},
	{{pos = {x = 10, y = 5, z = 7}, en = "Duplicate"}, {pos = {x = 1, y = 1}, en = "no z"}, {pos = {x = 3, y = 3, z = 6}, en = ""},
		{pos = {x = 1, y = 2, z = 7}, en = "Fourth"}}
})
eq(#labels, 3, "capped at maxLabels, bad rows dropped, one per tile")
eq(labels[1][3], 7, "sorted by floor first"); eq(labels[1][1], 1, "then y, then x"); eq(labels[1][4], "Fourth", "row text")
eq(labels[2][4], "Back to the teleport room", "en"); eq(labels[2][5], "Back to the teleport room", "pt falls back to en")
eq(labels[3][4], "Rat Cave, levels 1-20", "the first source wins a tile")
eq(labels[3][5], "Caverna, níveis 1-20", "pt-BR kept")
local full = K.labels({maxLabels = 10}, {{{pos = {x = 1, y = 1, z = 8}, en = "  Deep\nHall  "}}})
eq(full[1][4], "Deep Hall", "control characters and spaces cleaned")
eq(#K.label({x = 1, y = 1, z = 7}, string.rep("a", 200))[4], 60, "text capped")
eq(K.label({x = 1.5, y = 1, z = 7}, "x"), nil, "a broken position")

-- ---------------------------------------------------------------- NPC kinds
local npcs = K.npcKinds(cfg)
eq(npcs["cassian auric"], "bank", "the banker by name")
eq(K.kindOfName(cfg, "Loot Buyer", npcs), "shop", "a shop by name")
eq(K.kindOfName(cfg, "Keeper of Trials", npcs), "quest", "a quest NPC")
eq(K.kindOfName(cfg, "Warden Ysolde", npcs), "quest", "Warden Ysolde gives the main quest: the scroll, not the stall")
eq(K.kindOfName(cfg, "warden ysolde", npcs), "quest", "any case")
eq(K.kindOfName(cfg, "Forgemaster Brannoc", npcs), "shop", "the other quartermasters stay shops")
eq(K.kindOfName(cfg, "Captain Haba", npcs), "travel", "a base captain by word")
eq(K.kindOfName(cfg, "Old Banker Kael", npcs), "bank", "a banker by word")
eq(K.kindOfName(cfg, "Captainess", npcs), nil, "a word inside another word does not count")
eq(K.kindOfName(cfg, "Rat", npcs), nil, "no kind: no mark")
eq(K.kindOfName(cfg, nil, npcs), nil, "no name")

-- ---------------------------------------------------------------- objects and points
local ids = K.objectIds({kinds = {"depot", "mailbox", "forge"}, objects = {forge = {9000, 9001}, nope = {5}, mailbox = {2593, 7000}}},
	{lockerIds = {2590, 2589}}, {isolation = {mailboxIds = {2593, 3981}}})
eq(table.concat(ids.depot, ","), "2589,2590", "depot lockers from depot_config, sorted")
eq(table.concat(ids.mailbox, ","), "2593,3981,7000", "mailboxes from season_config plus the config, once each")
eq(table.concat(ids.forge, ","), "9000,9001", "the config's own kind"); eq(ids.nope, nil, "an unknown kind is left out")
local real = K.objectIds(cfg, dofile("data/scripts/chaos/depot_config.lua"), dofile("data/scripts/chaos/season_config.lua"))
check(#real.depot >= 4 and #real.mailbox >= 2, "the real depot and season configs give lockers and mailboxes")
local objs = K.clientObjects({depot = {2589, 2590}, mailbox = {2593}}, function(id) return id == 2590 and 0 or id + 1 end)
eq(objs["2590"], "depot", "client id as a string key"); eq(objs["2591"], nil, "no client id: left out"); eq(objs["2594"], "mailbox", "mailbox")
local pts = K.points({kinds = {"roulette"}, points = {{kind = "roulette", pos = {x = 5, y = 5, z = 7}}, {kind = "x", pos = {x = 1, y = 1, z = 7}}}},
	{{kind = "roulette", pos = {x = 5, y = 5, z = 7}}, {kind = "roulette", pos = {x = 6, y = 5, z = 7}}})
eq(#pts, 2, "points: one per tile, unknown kinds dropped"); eq(pts[2][4], "roulette", "point kind")
local pay = K.payload(cfg, labels, objs, pts)
check(type(pay.l) == "table" and type(pay.n) == "table" and type(pay.w) == "table" and pay.o == objs and pay.p == pts, "payload fields")
eq(pay.w[1][1], "captain", "words go along")

-- hello
eq(K.helloOn({on = 1}), true, "on"); eq(K.helloOn({on = 0}), false, "off"); eq(K.helloOn({on = false}), false, "off (bool)")
eq(K.helloOn(nil), true, "an old hello without a field counts as on")

-- ---------------------------------------------------------------- found on the map by action id (install step placemarks)
eq(#K.validate({opcode = 129, maxLabels = 1, kinds = {"forge"}, find = {forge = {38820, 38820}, nope = {1}}, findMax = 0}), 3,
	"find: an id twice, an unknown kind, findMax")
local byAid = K.findKinds(cfg)
for _, aid in ipairs(cfg.find.roulette) do -- O1197: a bare lever reads as decoration
	local l = cfg.foundLabels[aid]
	check(l and l.en ~= "" and l.pt ~= "" and l.en ~= l.pt, "roulette " .. aid .. " has a text in both languages")
end
eq(byAid[18562], "roulette", "the boss roulette lever is a roulette"); eq(byAid[38826], "forge", "the weaponsmith table is a forge")
local fcfg = {kinds = {"roulette", "forge"}, find = {roulette = {18562, 18565}, forge = {38820}}, findMax = 2}
local fp, flog = K.foundPoints(fcfg, {points = {
	{kind = "roulette", aid = 18562, x = 10, y = 10, z = 7},
	{kind = "forge", aid = 18562, x = 11, y = 10, z = 7},   -- the config's kind wins over the file's
	{kind = "roulette", aid = 18562, x = 12, y = 10, z = 7}, -- a third of one action id: over findMax
	{kind = "forge", aid = 38820, x = 20, y = 20, z = 99},  -- not a map tile
	{kind = "forge", aid = 99999, x = 20, y = 20, z = 7},   -- no longer in find
	{kind = "forge", aid = 38820, x = 21, y = 20, z = 7}
}})
eq(#fp, 3, "kept rows"); eq(fp[2].kind, "roulette", "kind from the config"); eq(fp[3].pos.x, 21, "forge row")
eq(#flog, 1, "one id with no mark"); check(flog[1]:find("18565", 1, true), "it is named")
local np, nlog = K.foundPoints(fcfg, nil)
eq(#np, 0, "no file: no points"); check(nlog[1] and nlog[1]:find("placemarks", 1, true), "no file: says which step makes it")
eq(#select(2, K.foundPoints({kinds = {}}, nil)), 0, "no find: nothing to say")

-- ---------------------------------------------------------------- the hunt teleports' labels in both languages
do
	dofile("data/scripts/chaos/hunt_teleports_core.lua")
	local H = ChaosHuntTeleportsCore
	local hcfg = {enabled = true, texts = {["pt-BR"] = {["%s, levels %d-%d"] = "%s, níveis %d-%d",
		["Back to the teleport room"] = "Voltar à sala de teleportes"}}}
	local idx = {list = {{teleport = {x = 1, y = 2, z = 7}, name = "Rat Cave", level = {1, 20}}},
		base = {{teleport = {x = 3, y = 2, z = 7}, name = "Old Mine", level = {30, 60}}},
		returns = {{pos = {x = 9, y = 9, z = 8}}, {}}}
	local hl = H.placeLabels(hcfg, idx)
	eq(#hl, 3, "two teleports and one way back")
	eq(hl[1].en, "Rat Cave, levels 1-20", "en label"); eq(hl[1].pt, "Rat Cave, níveis 1-20", "pt label")
	eq(hl[3].pt, "Voltar à sala de teleportes", "way back in pt-BR")
	eq(#H.placeLabels({enabled = false}, idx), 0, "hunt teleports off: no labels")
end

-- ---------------------------------------------------------------- engine glue
local registry, sent = {}, {}
CreatureEvent = function(name)
	local e = {name = name}
	function e:type() end
	function e:register() registry[name] = self end
	return e
end
GlobalEvent = function(name) return CreatureEvent(name) end
ChaosOpcodes = {placeMarks = 129}
Chaos = {
	send = function(p, op, action, data) sent[#sent + 1] = {p = p, op = op, action = action, data = data} return true end,
	decode = function(b) return (b == "hello1" and {action = "hello", data = {on = 1}}) or (b == "hello0" and {action = "hello", data = {on = 0}}) or nil end
}
ItemType = function(id) return {getClientId = function() return id + 10000 end} end
ChaosHuntTeleports = {placeLabels = function() return {{pos = {x = 1, y = 2, z = 7}, en = "Rat Cave, levels 1-20", pt = "Rat Cave, níveis 1-20"}} end}
ChaosCityPortals = {placeLabels = function() return {{pos = {x = 5, y = 5, z = 7}, en = "Your Hideout", pt = "Seu Esconderijo"}} end}
ChaosTileLabels = {list = function() return {{text = "Loot Buyer", x = 7, y = 7, z = 7}} end}
dofile("data/scripts/chaos/place_marks.lua")
local X = ChaosPlaceMarks
local function player(id)
	local p = {id = id, events = {}}
	function p:getId() return self.id end
	function p:registerEvent(n) self.events[n] = true end
	return p
end
local a, b = player(1), player(2)
registry.ChaosPlaceMarksLogin.onLogin(a)
check(a.events.ChaosPlaceMarksExtended, "the opcode event is registered at login")
eq(X.drawsLabels(a), false, "no hello yet: the orange labels stay")
registry.ChaosPlaceMarksExtended.onExtendedOpcode(a, 129, "hello1")
eq(X.drawsLabels(a), true, "hello on: the client draws them")
eq(#sent, 1, "one list"); eq(sent[1].action, "marks", "action marks"); eq(sent[1].op, 129, "on 129")
eq(#sent[1].data.l, 3, "labels of the three sources")
eq(sent[1].data.o[tostring(2589 + 10000)], "depot", "a depot locker as its client id")
registry.ChaosPlaceMarksExtended.onExtendedOpcode(b, 129, "hello0")
eq(X.drawsLabels(b), false, "hello off: orange labels"); eq(#sent, 1, "nothing sent for off")
registry.ChaosPlaceMarksExtended.onExtendedOpcode(a, 160, "hello1")
eq(#sent, 1, "another opcode is ignored")
registry.ChaosPlaceMarksLogout.onLogout(a)
eq(X.drawsLabels(a), false, "logout forgets")
X.point("roulette", {x = 1, y = 1, z = 7})
eq(#X.build().p, 1, "a registered point is in the next list (no scan file in the repository)")
-- the scan file of the install step: its rows join the points
do
	local path = os.tmpname()
	local f = io.open(path, "w")
	f:write('return {map = "t.otbm", points = {{kind = "roulette", aid = 18562, x = 40, y = 41, z = 7},\n' ..
		'{kind = "forge", aid = 38826, x = 50, y = 51, z = 6}}, missing = {}}\n')
	f:close()
	X.config.foundFile, X.foundList = path, nil
	local printed, realPrint = {}, print
	print = function(l) printed[#printed + 1] = l end
	local p = X.build().p
	print = realPrint
	os.remove(path)
	eq(#p, 3, "two found points and the registered one")
	eq(p[1][4], "roulette", "the found lever"); eq(p[2][4], "forge", "the found table"); eq(p[2][3], 6, "its floor")
	local lever
	for _, l in ipairs(X.build().l) do
		lever = lever or (l[1] == 40 and l[2] == 41 and l) or nil
	end
	check(lever and lever[4] == "Boss Roulette" and lever[5] == "Roleta dos Chefes", "O1197: a roulette's lever says what it is")
	eq(#printed, 10, "every other action id of find named once in the log")
	print = function(l) printed[#printed + 1] = l end
	X.build()
	print = realPrint
	eq(#printed, 10, "read once, logged once")
end
X.config.enabled = false
registry.ChaosPlaceMarksExtended.onExtendedOpcode(a, 129, "hello1")
eq(X.drawsLabels(a), false, "switched off: nobody draws them")

print(string.format("place_marks_test: %d checks, %d failures", checks, failures))
if failures > 0 then
	os.exit(1)
end
