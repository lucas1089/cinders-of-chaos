-- Run from the server/ folder: luajit tests/freestep_test.lua (or lua5.3; CI runs both)
-- Freestep (O1004, freestep_core.lua, freestep_config.lua, freestep.lua, src-patch 0101): the config against the engine
-- header's constants, the flags of a player by place, Frontier box and PvP switch, the rival guilds of the wars of ours,
-- the Lua mirror of the engine's rule; then freestep.lua on a mocked engine: a player in the arena gets flag 1, one with
-- PvP on flag 2, a member of a warring guild the other guild as rival, setFreestep only on a change, nothing without
-- the engine method. Walk rules (O1005): opcode 112 against the other systems, the README and the client module; the
-- engine key read (false without src-patch 0101), the payload; the message at login, on hello, and to everyone when the
-- key changes.
local POSIX = dofile("tests/lib/posix.lua")
POSIX.need("freestep_test", "grep")
local nconst = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then
		nconst = nconst + 1
		rawset(t, k, 9000 + nconst)
		return 9000 + nconst
	end
end})
dofile("data/scripts/chaos/chaos_constants.lua")
local cfg = dofile("data/scripts/chaos/freestep_config.lua")
dofile("data/scripts/chaos/freestep_core.lua")
local F = ChaosFreestepCore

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

-- ---------------------------------------------------------------- config against the engine patch
local f = io.open("src-patches/0101-freestep.patch")
check(f ~= nil, "src-patch 0101 present")
local patch = f and f:read("*a") or ""
if f then f:close() end
check(patch:find("constexpr uint8_t FLAG_SOLID = " .. F.SOLID .. ";", 1, true) ~= nil, "FLAG_SOLID agrees")
check(patch:find("constexpr uint8_t FLAG_PVP_OPEN = " .. F.PVP_OPEN .. ";", 1, true) ~= nil, "FLAG_PVP_OPEN agrees")
check(patch:find("constexpr size_t MAX_RIVALS = " .. cfg.maxRivals .. ";", 1, true) ~= nil, "MAX_RIVALS agrees")
check(patch:find('getGlobalBoolean(L, "chaosFreestep", true)', 1, true) ~= nil, "engine key chaosFreestep, default on")
check(patch:find('getGlobalBoolean(L, "playerDiagonalSameStep", true)', 1, true) ~= nil, "engine key playerDiagonalSameStep, default on")
eq(cfg.enabled, true, "freestep is on")
for _, name in ipairs({"battleground", "arena", "siege", "pvp zone"}) do
	eq(cfg.places[name], true, "PvP place " .. name)
end
eq(cfg.frontier, true, "the Frontier is a PvP place")
-- every place name the shared list gives (blessings.lua pvpPlace) is one of ours
local bl = io.open("data/scripts/chaos/blessings.lua"):read("*a")
local body = bl:match("function X%.pvpPlace%(player%)(.-)\nend\n") or ""
local seen = 0
for name in body:gmatch('return "([%w ]+)"') do
	seen = seen + 1
	eq(cfg.places[name], true, "pvpPlace name '" .. name .. "' is in freestep_config.lua places")
end
check(seen >= 4, "pvpPlace names read: " .. seen)

-- ---------------------------------------------------------------- walk rules (O1005): opcode, engine key, payload
eq(ChaosOpcodes.walkRules, 112, "walk rules opcode in chaos_constants.lua")
for name, op in pairs(ChaosOpcodes) do
	if name ~= "walkRules" then
		check(op ~= 112, "opcode 112 also used by " .. name)
	end
end
for _, op in ipairs({1, 67, 73, 89, 91, 92, 99, 106, 107, 136, 181, 201, 202, 144, 145, 146, 210, 212, 213, 230, 246, 140}) do
	check(op ~= 112, "112 is a reserved opcode " .. op)
end
do
	local readme = io.open("README.md"):read("*a")
	check(readme:find("| 112 | `walkRules`", 1, true) ~= nil, "README opcode row 112")
	local mf = io.open("../client/overlay/modules/game_walkrules/walkrules.lua")
	check(mf ~= nil and mf:read("*a"):find("OPCODE = 112", 1, true) ~= nil, "the client module game_walkrules names 112")
	if mf then mf:close() end
	local scanned = 0
	local pipe = io.popen("grep -rlE 'OPCODE[A-Z_]* = 112\\b' ../client/overlay/modules 2>/dev/null")
	local others = pipe and pipe:read("*a") or ""
	if pipe then pipe:close() end
	for line in others:gmatch("[^\n]+") do
		scanned = scanned + 1
		check(line:find("game_walkrules", 1, true) ~= nil, "112 also named by " .. line)
	end
	POSIX.found(scanned, "the client modules naming 112 (game_walkrules at least)")
	local cp = io.open("../client/base-patches/0251-diagonal-same-step.patch")
	check(cp ~= nil and cp:read("*a"):find("opcode 112", 1, true) ~= nil, "client base patch 0251 names opcode 112")
	if cp then cp:close() end
end
local mgrOn = {getBoolean = function(k) return k == 77 end}
eq(F.sameStepOf({PLAYER_DIAGONAL_SAME_STEP = 77}, mgrOn), true, "the key on")
eq(F.sameStepOf({PLAYER_DIAGONAL_SAME_STEP = 78}, mgrOn), false, "the key off")
eq(F.sameStepOf({}, mgrOn), false, "an engine without src-patch 0101: 7/5, so off")
eq(F.sameStepOf(nil, nil), false, "no config API: off")
eq(F.sameStepOf({PLAYER_DIAGONAL_SAME_STEP = 77}, {getBoolean = function() error("boom") end}), false, "a failing read: off")
eq(F.walkRules(true).d, 1, "payload on")
eq(F.walkRules(false).d, 0, "payload off")

-- ---------------------------------------------------------------- flags
eq(F.flags(cfg, {}), 0, "open world: no flag")
eq(F.flags(cfg, {place = "arena"}), F.SOLID, "the arena: solid")
eq(F.flags(cfg, {place = "battleground"}), F.SOLID, "the battleground")
eq(F.flags(cfg, {place = "pvp zone"}), F.SOLID, "a PvP zone / the Marches")
eq(F.flags(cfg, {place = "nowhere"}), 0, "an unknown name is no place")
eq(F.flags(cfg, {frontier = true}), F.SOLID, "the Frontier")
eq(F.flags(cfg, {pvpOn = true}), F.PVP_OPEN, "the PvP switch")
eq(F.flags(cfg, {place = "siege", pvpOn = true}), F.SOLID + F.PVP_OPEN, "both")
eq(F.flags({enabled = false}, {}), F.SOLID, "enabled = false: everyone solid")
eq(F.flags({places = {}, frontier = false, pvpSwitch = false}, {frontier = true, pvpOn = true}), 0, "switches off")

-- ---------------------------------------------------------------- boxes
local box = {100, 200, 110, 210, 7, 8}
check(F.inBox(box, {x = 100, y = 200, z = 7}), "corner in")
check(F.inBox(box, {x = 110, y = 210, z = 8}), "far corner in")
check(not F.inBox(box, {x = 111, y = 205, z = 7}), "east of it")
check(not F.inBox(box, {x = 105, y = 205, z = 9}), "below it")
check(F.inBox({1, 1, 5, 5, 7}, {x = 2, y = 2, z = 7}) and not F.inBox({1, 1, 5, 5, 7}, {x = 2, y = 2, z = 8}), "one floor")
check(not F.inBox(nil, {x = 1, y = 1, z = 7}), "no box")
local rc = dofile("data/scripts/chaos/realmwar_config.lua")
for _, z in ipairs(rc.zones) do
	check(type(z.box) == "table" and #z.box == 6, "Frontier zone " .. tostring(z.key) .. " has a box")
end

-- ---------------------------------------------------------------- rivals
local wars = {
	[1] = {status = "active", guild1 = 5, guild2 = 9},
	[2] = {status = "pending", guild1 = 5, guild2 = 11},
	[3] = {status = "active", guild1 = 3, guild2 = 5},
	[4] = {status = "active", guild1 = 9, guild2 = 3},
	[5] = {status = "active", guild1 = 5, guild2 = 9},
}
local r = F.rivals(cfg, wars, 5)
eq(#r, 2, "two active rivals (the pending war does not count, a double row once)")
eq(r[1], 3, "sorted 1") eq(r[2], 9, "sorted 2")
eq(#F.rivals(cfg, wars, 0), 0, "no guild")
eq(#F.rivals(cfg, wars, 42), 0, "a guild without a war")
eq(#F.rivals({wars = false}, wars, 5), 0, "wars off")
local many = {}
for i = 1, 40 do many[i] = {status = "active", guild1 = 1, guild2 = 100 + i} end
eq(#F.rivals(cfg, many, 1), cfg.maxRivals, "at most maxRivals")

-- ---------------------------------------------------------------- same
check(F.same({flags = 1, rivals = {3, 9}}, {flags = 1, rivals = {3, 9}}), "same state")
check(not F.same({flags = 1, rivals = {3}}, {flags = 0, rivals = {3}}), "flags differ")
check(not F.same({flags = 0, rivals = {3}}, {flags = 0, rivals = {3, 9}}), "rivals differ")
check(not F.same(nil, {flags = 0}), "nothing sent yet")

-- ---------------------------------------------------------------- the engine's rule (mirror of chaosfreestep.h)
local T = {ground = true, walkStack = true}
local function P(t) return t or {} end
check(F.playerPasses(P(), P(), {}, T), "open world passes")
check(not F.playerPasses(P(), P(), {}, {ground = true}), "no walk stack")
check(not F.playerPasses(P(), P(), {}, {ground = true, walkStack = true, depot = true}), "depot")
check(not F.playerPasses(P(), P(), {}, {ground = true, walkStack = true, houseDoor = true}), "house door")
check(not F.playerPasses(P(), P(), {}, {ground = true, walkStack = true, pvpZone = true}), "PvP-zone tile")
check(not F.playerPasses({flags = 1}, P(), {}, T), "mover solid")
check(not F.playerPasses(P(), {flags = 1}, {}, T), "other solid")
check(F.playerPasses({flags = 2}, P(), {}, T), "one PvP switch")
check(not F.playerPasses({flags = 2}, {flags = 2}, {}, T), "two PvP switches")
check(F.playerPasses({flags = 2}, {flags = 2}, {sameGuild = true}, T), "two switches, one guild")
check(not F.playerPasses(P(), P(), {fighting = true}, T), "a skull fight")
check(not F.playerPasses(P(), P(), {war = true}, T), "the engine's war")
check(not F.playerPasses({guild = 5, rivals = {9}}, {guild = 9}, {}, T), "a war of ours")
check(not F.playerPasses({guild = 9}, {guild = 5, rivals = {9}}, {}, T), "a war of ours, the other's list")
check(F.playerPasses({guild = 5, rivals = {9}}, {guild = 7}, {}, T), "another guild")
check(not F.playerPasses({pvpTile = true}, P(), {}, T), "the mover on a PvP-zone tile")
local PZ = {ground = true, walkStack = true, protectionZone = true}
check(F.playerPasses({flags = 1}, P(), {}, PZ), "PZ: mover solid still passes")
check(F.playerPasses({flags = 2}, {flags = 2}, {}, PZ), "PZ: two PvP switches still pass")
check(F.playerPasses(P(), P(), {fighting = true}, PZ), "PZ: skull fight still passes")
check(F.playerPasses({guild = 5, rivals = {9}}, {guild = 9}, {}, PZ), "PZ: rival guilds still pass")
check(not F.playerPasses(P(), P(), {}, {ground = true, walkStack = true, protectionZone = true, depot = true}), "PZ + depot stays single")
check(not F.playerPasses(P(), P(), {}, {ground = true, walkStack = true, protectionZone = true, houseDoor = true}), "PZ + house door stays single")
-- the header holds the same order of checks (a change of one should change the other)
for _, piece in ipairs({"if (!tileAllows(tile))", "if (tile.protectionZone)", "FLAG_SOLID) || (other.flags & FLAG_SOLID)",
		"mover.pvpZoneTile || other.pvpZoneTile", "FLAG_PVP_OPEN) && (other.flags & FLAG_PVP_OPEN) && !pair.sameGuild",
		"pair.fighting || pair.engineWar", "rivalOf(mover, other.guildId) || rivalOf(other, mover.guildId)"}) do
	check(patch:find(piece, 1, true) ~= nil, "the header has: " .. piece)
end

-- ---------------------------------------------------------------- freestep.lua on a mocked engine
local events, globals = {}, {}
CreatureEvent = function(name)
	local e = {name = name}
	function e:register() events[name] = e end
	function e:type(t) e.kind = t end
	return e
end
GlobalEvent = function(name)
	local e = {name = name}
	function e:interval(ms) e.ms = ms end
	function e:register() globals[name] = e end
	return e
end
local tiles = {}
Tile = function(pos)
	return {hasFlag = function(_, flag) return flag == TILESTATE_PVPZONE and tiles[pos.x] == "pvp" end}
end
local sent = {}
local function mkPlayer(id, x, guild)
	local p = {id = id, pos = {x = x, y = 10, z = 7}, guild = guild, events = {}}
	function p:getId() return self.id end
	function p:getPosition() return self.pos end
	function p:registerEvent(n) self.events[n] = true end
	function p:getGuild()
		if not self.guild then return nil end
		local gid = self.guild
		return {getId = function() return gid end}
	end
	function p:setFreestep(flags, rivals)
		sent[#sent + 1] = {id = self.id, flags = flags, rivals = rivals}
	end
	p.ext = {}
	function p:sendExtendedOpcode(op, buffer)
		self.ext[#self.ext + 1] = {op = op, msg = buffer}
	end
	return p
end
local players = {}
Game = {getPlayers = function() return players end}
Player = {setFreestep = true}
ChaosBlessings = {pvpPlace = function(player) return player.inArena and "arena" or nil end}
ChaosPvpOptIn = {enabled = function() return true end, isOn = function(player) return player.pvp == true end}
ChaosGuildWar = {wars = {[1] = {status = "active", guild1 = 5, guild2 = 9}}}
Chaos.realmWarConfig = {enabled = false, zones = {{box = {500, 0, 600, 100, 7, 7}}}}
dofile("data/scripts/chaos/freestep.lua")
local X = ChaosFreestep
check(events.ChaosFreestepLogin and events.ChaosFreestepLogout, "login and logout events")
eq(globals.ChaosFreestepThink and globals.ChaosFreestepThink.ms, 1000, "tick every second")

local a, b, c = mkPlayer(1, 10, nil), mkPlayer(2, 20, 5), mkPlayer(3, 520, nil)
players = {a, b, c}
events.ChaosFreestepLogin.onLogin(a)
check(a.events.ChaosFreestepLogout, "logout registered at login")
eq(#sent, 1, "login sends the state")
eq(sent[1].flags, 0, "open world: 0")
globals.ChaosFreestepThink.onThink(1000)
eq(#sent, 3, "the tick sends b and c, not a again")
eq(sent[2].rivals[1], 9, "b's guild is at war with guild 9")
eq(sent[3].flags, 0, "c in a Frontier box while the war is off: open")
globals.ChaosFreestepThink.onThink(1000)
eq(#sent, 3, "no change, nothing sent")
a.inArena = true
b.pvp = true
Chaos.realmWarConfig.enabled = true
globals.ChaosFreestepThink.onThink(1000)
eq(#sent, 6, "three changes")
eq(sent[4].flags, F.SOLID, "a in the arena")
eq(sent[5].flags, F.PVP_OPEN, "b with PvP on")
eq(sent[6].flags, F.SOLID, "c in the Frontier with the war on")
tiles[10] = "pvp"
a.inArena = false
X.refresh(a)
eq(#sent, 6, "a on a PvP-zone tile is still solid: no change")
tiles[10] = nil
X.refresh(a)
eq(sent[7].flags, 0, "a back in the open world")
events.ChaosFreestepLogout.onLogout(a)
check(X.cache[1] == nil, "logout drops the cache")
-- ---------------------------------------------------------------- walk rules on the mocked engine (O1005)
json = {encode = function(x) return x end, decode = function(x) return {action = x} end} -- the buffer names the action
configKeys = {PLAYER_DIAGONAL_SAME_STEP = 77}
local sameOn = true
configManager = {getBoolean = function(k) return k == 77 and sameOn end}
globals.ChaosFreestepThink.onThink(1000) -- the tick sees the engine key appear (it was missing above): a, b, c hear it
eq(a.ext[#a.ext].msg.data.d, 1, "the key appeared: everyone hears d = 1")
local na = #a.ext
check(events.ChaosWalkRulesExtended and events.ChaosWalkRulesExtended.kind == "extendedopcode", "walk rules handler registered")
local w = mkPlayer(9, 30, nil)
players = {a, b, c, w}
events.ChaosFreestepLogin.onLogin(w)
check(w.events.ChaosWalkRulesExtended, "the walk rules handler registered at login")
eq(#w.ext, 1, "login sends the walk rules")
eq(w.ext[1].op, 112, "on opcode 112")
eq(w.ext[1].msg.action, "state", "action state")
eq(w.ext[1].msg.data.d, 1, "the engine key on: d = 1")
globals.ChaosFreestepThink.onThink(1000)
globals.ChaosFreestepThink.onThink(1000)
eq(#w.ext, 1, "no change of the key: nothing more")
sameOn = false
globals.ChaosFreestepThink.onThink(1000)
eq(#w.ext, 2, "the key changed: sent again")
eq(w.ext[2].msg.data.d, 0, "d = 0")
eq(#a.ext, na + 1, "every online player hears it")
globals.ChaosFreestepThink.onThink(1000)
eq(#w.ext, 2, "once per change")
events.ChaosWalkRulesExtended.onExtendedOpcode(w, 111, "hello")
eq(#w.ext, 2, "another opcode: no answer")
events.ChaosWalkRulesExtended.onExtendedOpcode(w, 112, "nope")
eq(#w.ext, 2, "an unknown action: no answer")
events.ChaosWalkRulesExtended.onExtendedOpcode(w, 112, "hello")
eq(#w.ext, 3, "hello answers")
eq(w.ext[3].msg.data.d, 0, "with the current rule")
configKeys = {}
events.ChaosFreestepLogin.onLogin(c)
eq(c.ext[#c.ext].msg.data.d, 0, "an engine without src-patch 0101: d = 0")
configKeys, configManager = nil, nil
Player = {}
check(X.sendWalkRules(w) == true, "the walk rules go without Player.setFreestep too")
local before = #sent
X.refreshAll()
eq(#sent, before, "without the engine method nothing is sent")
check(X.refresh(a) == nil, "refresh answers nil without the engine")

print(string.format("freestep: %d checks, %d failures", count, failures))
if failures > 0 then
	os.exit(1)
end
