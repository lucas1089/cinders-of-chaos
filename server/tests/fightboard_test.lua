-- Run from the server/ folder: luajit tests/fightboard_test.lua (or lua5.3; CI runs both)
-- Fight board (O928, fightboard_core.lua, fightboard_config.lua, fightboard.lua): the opcode and storage of
-- chaos_constants.lua, the rows, shares, the viewer's line, the send rule; then fightboard.lua on a mocked engine: the world
-- boss board from its own tally, a guild boss run, a raid boss tallied through the combat log hooks, testers kept apart,
-- one board a second, nothing to a player who turned it off, "end" when the fight is over.
dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/fightboard_core.lua")
local F = ChaosFightBoardCore
local cfg = dofile("data/scripts/chaos/fightboard_config.lua")

local failures, count = 0, 0
local function check(cond, label)
	count = count + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. label)
	end
end
local function eq(a, b, label)
	check(a == b, label .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end

-- ---------------------------------------------------------------- constants
eq(ChaosOpcodes.fightBoard, 150, "opcode in chaos_constants.lua")
for name, op in pairs(ChaosOpcodes) do
	if name ~= "fightBoard" then
		check(op ~= 150, "opcode 150 also used by " .. name)
	end
end
for _, op in ipairs({1, 67, 73, 89, 91, 92, 99, 106, 107, 136, 181, 201, 202, 144, 145, 146, 210, 212, 213, 230, 246}) do
	check(op ~= 150, "150 is a reserved opcode " .. op)
end
eq(Chaos.storage.fightBoard, 7103320, "storage")
for name, v in pairs(Chaos.storage) do
	if name ~= "fightBoard" and type(v) == "number" then
		check(v < 7103320 or v > 7103329, "storage block 7103320-7103329 also used by " .. name)
	end
end
local cf = io.open("../client/overlay/modules/game_fightboard/fightboard.lua")
local ctext = cf and cf:read("*a") or ""
if cf then cf:close() end
check(ctext:find("local OPCODE = 150", 1, true) ~= nil, "client opcode 150")
eq(cfg.intervalMs, 1000, "at most one board a second")

-- ---------------------------------------------------------------- rows and boards
local tally = {
	[1] = {name = "Ann", damage = 600, healing = 50},
	[2] = {name = "Bob", damage = 300, healing = 0},
	[3] = {name = "Cid", damage = 100, healing = 900},
	[4] = {name = "Dee", damage = 0, healing = 0},
	[5] = {name = "Bot", damage = 5000, healing = 0},
}
local rows = F.rows(tally, function(guid) return guid == 5 end)
eq(#rows, 3, "a row with nothing and the skipped tester are left out")
eq(rows[1].n, "Ann", "most damage first") eq(rows[3].n, "Cid", "least damage last")
local tie = F.rows({[1] = {name = "Zed", damage = 5}, [2] = {name = "Amy", damage = 5}})
eq(tie[1].n, "Amy", "a tie by name")
local healer = F.rows({[1] = {name = "Med", damage = 0, healing = 40}})
eq(#healer, 1, "a healer with no damage is on the board")
local b = F.board(rows, 2, {key = "wb:1", title = "Boss", top = 2, healing = true})
eq(b.total, 1000, "total damage") eq(#b.top, 2, "the top 2") eq(b.top[1].s, 600, "share in tenths of a percent")
eq(b.top[1].h, 50, "healing when the fight counts it") eq(b.me.r, 2, "the viewer's rank") eq(b.me.s, 300, "its share")
eq(b.of, 3, "fighters") eq(b.heal, 1, "heal flag") eq(b.k, "wb:1", "key") eq(b.t, "Boss", "title")
local b3 = F.board(rows, 3, {top = 2})
eq(b3.me.r, 3, "a viewer below the top keeps its line") eq(b3.top[1].h, nil, "no healing when not counted")
eq(F.board(rows, 99, {}).me, nil, "a viewer that did not hit yet")
eq(F.board({}, 1, {}).total, 0, "an empty fight")
eq(F.share(1, 3), 333, "a third") eq(F.share(5, 0), 0, "no total") eq(F.share(9, 9), 1000, "all")
-- the send rule
local sig = F.signature(b)
check(F.due(nil, 0, sig, 1000, 10000), "the first board at once")
check(not F.due({at = 0, sig = "x"}, 999, sig, 1000, 10000), "never twice in a second")
check(F.due({at = 0, sig = "x"}, 1000, sig, 1000, 10000), "a changed board after a second")
check(not F.due({at = 0, sig = sig}, 5000, sig, 1000, 10000), "an unchanged board is not sent")
check(F.due({at = 0, sig = sig}, 10000, sig, 1000, 10000), "a quiet board again after 10 s")
check(F.signature(b) ~= F.signature(b3), "another viewer, another signature")
local t2 = {}
F.add(t2, 7, "Eve", "damage", 10) F.add(t2, 7, "Eve", "damage", 5.7) F.add(t2, 7, "Eve", "healing", 3) F.add(t2, 7, "Eve", "damage", -4)
eq(t2[7].damage, 15, "damage adds (whole numbers)") eq(t2[7].healing, 3, "healing adds") eq(F.add(t2, nil, "x", "damage", 1), nil, "no guid")

-- ---------------------------------------------------------------- fightboard.lua on a mocked engine
local sent = {}
local stor = {}
local function newPlayer(id, guid, name, tester)
	local p = {id = id, guid = guid, name = name, tester = tester}
	function p:getId() return self.id end
	function p:getGuid() return self.guid end
	function p:getName() return self.name end
	function p:isPlayer() return true end
	function p:getStorageValue(k) return (stor[self.id] or {})[k] or -1 end
	function p:setStorageValue(k, v) stor[self.id] = stor[self.id] or {}; stor[self.id][k] = v end
	return p
end
local players = {
	newPlayer(101, 1, "Ann"), newPlayer(102, 2, "Bob"), newPlayer(103, 3, "Cid"), newPlayer(105, 5, "Bot", true),
}
local byId = {}
for _, p in ipairs(players) do byId[p.id] = p end
local monsters = {}
local function newMonster(id, name)
	local m = {id = id, name = name}
	function m:getId() return self.id end
	function m:getName() return self.name end
	function m:isPlayer() return false end
	monsters[id] = m
	return m
end
local events = {}
local function event(name)
	local e = {name = name}
	function e:type() end
	function e:register() events[name] = self end
	function e:interval() end
	return e
end
CreatureEvent, GlobalEvent = event, event
Game = {getPlayers = function() return players end}
Player = function(id) return byId[id] end
Monster = function(id) return monsters[id] end
Chaos.isTester = function(p) return p.tester == true end
Chaos.testerGuids = {[5] = "Bot"}
Chaos.send = function(p, op, action, data) sent[#sent + 1] = {pid = p:getId(), op = op, action = action, data = data} end
Chaos.decode = function(b) return b end
local clock = 0
os.mtime = function() return clock end
ChaosCombatLog = {}
dofile("data/scripts/chaos/fightboard.lua")
local FB = ChaosFightBoard
eq(ChaosCombatLog.fightHook, FB.onDealt, "the damage hook is set")
eq(ChaosCombatLog.fightHealHook, FB.onHealed, "the heal hook is set")
local function boardsTo(pid, action)
	local out = {}
	for _, s in ipairs(sent) do
		if s.pid == pid and s.action == (action or "board") then out[#out + 1] = s end
	end
	return out
end

-- the world boss: its own tally, every fighter online that is in it
newMonster(900, "The Ashen King")
ChaosWorldBoss = {state = {phase = "fight", token = 4, bossId = 900, stats = {
	[1] = {name = "Ann", damage = 800, healing = 0}, [2] = {name = "Bob", damage = 200, healing = 70},
	[5] = {name = "Bot", damage = 99999, healing = 0}}}}
events.ChaosFightBoardThink.onThink(1000)
local ann = boardsTo(101)
eq(#ann, 1, "a world boss fighter gets a board") eq(ann[1].op, 150, "on opcode 150")
eq(ann[1].data.t, "The Ashen King", "the boss name") eq(ann[1].data.top[1].n, "Ann", "the top dealer")
eq(ann[1].data.of, 2, "the tester is not on a players' board") eq(ann[1].data.top[2].h, 70, "healing")
eq(#boardsTo(103), 0, "a player not in the fight gets nothing")
local bot = boardsTo(105)
eq(#bot, 1, "a tester fighting gets a board") eq(bot[1].data.of, 1, "of testers only") eq(bot[1].data.top[1].n, "Bot", "its row")
clock = 500
events.ChaosFightBoardThink.onThink(1000)
eq(#boardsTo(101), 1, "not twice in a second")
clock = 1000
ChaosWorldBoss.state.stats[2].damage = 900
events.ChaosFightBoardThink.onThink(1000)
eq(#boardsTo(101), 2, "a changed board a second later")
eq(boardsTo(101)[2].data.me.r, 2, "Ann fell to second")
-- turned off: nothing
events.ChaosFightBoardExtended.onExtendedOpcode(byId[102], 150, {action = "set", data = {on = false}})
eq(byId[102]:getStorageValue(Chaos.storage.fightBoard), 1, "the choice is kept")
local before = #boardsTo(102)
clock = 5000
ChaosWorldBoss.state.stats[1].damage = 2000
events.ChaosFightBoardThink.onThink(1000)
eq(#boardsTo(102), before, "no board to a player who turned it off")
events.ChaosFightBoardExtended.onExtendedOpcode(byId[102], 150, {action = "set", data = {on = true}})
eq(byId[102]:getStorageValue(Chaos.storage.fightBoard), 0, "on again")
-- the fight is over: end
ChaosWorldBoss.state = {phase = "idle", token = 5}
clock = 7000
events.ChaosFightBoardThink.onThink(1000)
eq(#boardsTo(101, "end"), 1, "end when the fight is over")
eq(#boardsTo(105, "end"), 1, "end to the tester too")

-- a guild boss run
newMonster(901, "Gorvath")
ChaosGuildBoss = {runs = {[1] = {id = 77, state = "running", bossId = 901,
	players = {[101] = {guid = 1, name = "Ann"}, [103] = {guid = 3, name = "Cid"}},
	damage = {[1] = 400, [3] = 100}, healing = {[3] = 250}}}}
sent = {}
clock = 20000
events.ChaosFightBoardThink.onThink(1000)
local gb = boardsTo(103)
eq(#gb, 1, "a guild boss fighter gets a board") eq(gb[1].data.t, "Gorvath", "the guild boss")
eq(gb[1].data.me.r, 2, "Cid second") eq(gb[1].data.me.h, 250, "its healing")
eq(#boardsTo(102), 0, "not in the run: nothing")
ChaosGuildBoss.runs[1].state = "won"
clock = 21000
events.ChaosFightBoardThink.onThink(1000)
eq(#boardsTo(103, "end"), 1, "end when the run is over")

-- a raid boss: tallied through the combat log hooks, only by the run's players and only on its bosses
local trash = newMonster(902, "Bone Rat")
local boss = newMonster(903, "The Hollow Bishop")
ChaosRaid = {runs = {[2] = {players = {[101] = {guid = 1}, [102] = {guid = 2}}, bossId = {[1] = 903}}}}
FB.onDealt(byId[101], trash, 500)
eq(next(FB.raid), nil, "trash is not a fight")
FB.onDealt(byId[103], boss, 500)
eq(next(FB.raid), nil, "a player outside the run is not counted")
FB.onDealt(byId[101], boss, 300)
FB.onDealt(byId[102], boss, 100)
FB.onHealed(byId[102], 60)
FB.onHealed(byId[103], 999)
eq(FB.raid[903].tally[1].damage, 300, "the raid tally") eq(FB.raid[903].tally[2].healing, 60, "healing in the pull")
local hurt = 0
for _, e in pairs(FB.raid[903].tally) do hurt = hurt + e.healing end
eq(hurt, 60, "a heal from outside the run is not counted")
sent = {}
clock = 30000
events.ChaosFightBoardThink.onThink(1000)
local rd = boardsTo(102)
eq(#rd, 1, "a raid fighter gets a board") eq(rd[1].data.t, "The Hollow Bishop", "the raid boss") eq(rd[1].data.me.r, 2, "second")
monsters[903] = nil
clock = 31000
events.ChaosFightBoardThink.onThink(1000)
eq(next(FB.raid), nil, "the pull is gone with the boss") eq(#boardsTo(101, "end"), 1, "end when the boss died")

-- the config turns a fight off
ChaosFightBoardConfig.fights.raid = false
FB.onDealt(byId[101], newMonster(904, "Another"), 10)
eq(next(FB.raid), nil, "raid boards off")

print(string.format("fightboard_test: %d checks, %d failures", count, failures))
if failures > 0 then
	os.exit(1)
end
