-- Run from the server/ folder: luajit tests/pvp_optin_test.lua (or lua5.3; CI runs both)
-- PvP by choice (O986, pvp_optin_core.lua, pvp_optin_config.lua, pvp_optin.lua): the config, opcode and storages against
-- the other systems and the README; the core (the gate, the places and the wars, the request rules, the delay, the fight
-- that cancels, the cooldown, the payload, the command words, the mirror); then pvp_optin.lua on a mocked engine: two
-- players with PvP off cannot hit each other, one on is not enough, both on can; an arena match, a PvP-zone tile and a
-- guild war pass whatever the switch says; the switch through the opcode and through the Info & Services command "pvp" waits 10 s, a fight cancels it,
-- off is refused with a white skull; the name plate carries the mark; ChaosSpell.canAttack of the spell scripts holds the
-- same rule with and without the ChaosPvpOptIn global (the mirror); enabled = false lets every hit through.
local POSIX = dofile("tests/lib/posix.lua")
POSIX.need("pvp_optin_test", "grep")
local nconst = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then
		nconst = nconst + 1
		rawset(t, k, 9000 + nconst)
		return 9000 + nconst
	end
end})
dofile("data/scripts/chaos/chaos_constants.lua")
local cfg = dofile("data/scripts/chaos/pvp_optin_config.lua")
dofile("data/scripts/chaos/pvp_optin_core.lua")
local K = ChaosPvpOptInCore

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

-- ---------------------------------------------------------------- config, constants, docs
eq(cfg.enabled, true, "the beta rule is on")
eq(ChaosOpcodes.pvpOptIn, 105, "opcode in chaos_constants.lua")
eq(cfg.opcode, 105, "config opcode")
for name, op in pairs(ChaosOpcodes) do
	if name ~= "pvpOptIn" then
		check(op ~= 105, "opcode 105 also used by " .. name)
	end
end
for _, op in ipairs({1, 67, 73, 89, 91, 92, 99, 106, 107, 136, 181, 201, 202, 144, 145, 146, 210, 212, 213, 230, 246, 140}) do
	check(op ~= 105, "105 is a reserved opcode " .. op)
end
eq(Chaos.storage.pvpOptIn, cfg.storage.base, "storage block")
eq(cfg.storage.last - cfg.storage.base, 9, "ten storages")
for _, k in ipairs({"flag", "changedAt", "mirror"}) do
	check(cfg.storage[k] >= cfg.storage.base and cfg.storage[k] <= cfg.storage.last, k .. " inside the block")
end
-- the rival slots (+3..): inside the block, none shared with another key, one for every war guildwar_config.lua allows
do
	local used = {[cfg.storage.flag] = "flag", [cfg.storage.changedAt] = "changedAt", [cfg.storage.mirror] = "mirror"}
	for i, v in ipairs(cfg.storage.rivals) do
		check(v >= cfg.storage.base and v <= cfg.storage.last, "rival slot " .. i .. " inside the block")
		check(used[v] == nil, "rival slot " .. i .. " also used by " .. tostring(used[v]))
		used[v] = "rival " .. i
	end
	local gw = dofile("data/scripts/chaos/guildwar_config.lua")
	check(#cfg.storage.rivals >= (gw.maxWars or 3), "a rival slot for each of the maxWars wars")
end
for name, v in pairs(Chaos.storage) do
	if name ~= "pvpOptIn" and type(v) == "number" then
		check(v < 7103330 or v > 7103339, "storage block 7103330-7103339 also used by " .. name)
	end
end
local readme = io.open("README.md"):read("*a")
check(readme:find("| 7103330 - 7103339 | PvP by choice", 1, true) ~= nil, "README storage row")
-- no other row of the README "Storage keys" table overlaps the block (O982 took 7103400 - 7103409 in parallel)
for line in readme:gmatch("[^\n]+") do
	local a, b = line:match("^| (71%d%d%d%d%d) %- (71%d%d%d%d%d) |")
	if not a then a = line:match("^| (71%d%d%d%d%d) |"); b = a end
	if a and not line:find("PvP by choice", 1, true) then
		a, b = tonumber(a), tonumber(b)
		check(b < cfg.storage.base or a > cfg.storage.last, "README storage row " .. a .. "-" .. b .. " overlaps the PvP block")
	end
end
-- no other Lua file of the server names a key of the block
local scanned = 0
for _, f in ipairs({"data/scripts/chaos", "data/lib", "data/spells/chaos"}) do
	local pipe = io.popen('grep -rlE "71033[3][0-9]" ' .. f .. ' 2>/dev/null')
	if pipe then
		for path in pipe:lines() do
			scanned = scanned + 1
			check(path:find("pvp_optin", 1, true) ~= nil or path:find("chaos_constants", 1, true) ~= nil, path .. " names a key of the PvP block")
		end
		pipe:close()
	end
end
POSIX.found(scanned, "the files naming the PvP block (pvp_optin at least)")
check(readme:find("## PvP by choice (O986)", 1, true) ~= nil, "README section")
check(readme:find("| 105 | `pvpOptIn`", 1, true) ~= nil, "README opcode row")
do
	local f = io.open("../client/overlay/modules/game_pvpswitch/pvpswitch.lua")
	check(f ~= nil and f:read("*a"):find("OPCODE = 105", 1, true) ~= nil, "the client module names 105")
	-- no other client module names 105 as its opcode
	local scanned = 0
	local p = io.popen("grep -rlE 'OPCODE[A-Z_]* = 105\\b' ../client/overlay/modules 2>/dev/null")
	local others = p and p:read("*a") or ""
	if p then p:close() end
	for line in others:gmatch("[^\n]+") do
		scanned = scanned + 1
		check(line:find("game_pvpswitch", 1, true) ~= nil, "105 also named by " .. line)
	end
	POSIX.found(scanned, "the client modules naming 105 (game_pvpswitch at least)")
end
local pt = dofile("data/scripts/chaos/i18n_strings.lua")["pt-BR"]
for k, v in pairs(cfg.messages) do
	check(pt[v] ~= nil, "message " .. k .. " without pt-BR")
end

-- ---------------------------------------------------------------- core: the gate
eq(K.isOn(1), true, "1 is on")
eq(K.isOn(-1), false, "the default is off")
eq(K.isOn(0), false, "0 is off")
eq(K.isOn(nil), false, "nil is off")
eq(K.blocks(cfg, {attackerOn = false, targetOn = false}), "self_off", "both off")
eq(K.blocks(cfg, {attackerOn = false, targetOn = true}), "self_off", "the attacker off")
eq(K.blocks(cfg, {attackerOn = true, targetOn = false}), "target_off", "the target off")
eq(K.blocks(cfg, {attackerOn = true, targetOn = true}), nil, "both on")
eq(K.blocks(cfg, {attackerOn = false, targetOn = false, place = "arena"}), nil, "a PvP place keeps its own rules")
eq(K.blocks(cfg, {attackerOn = false, targetOn = false, atWar = true}), nil, "a guild war keeps its own rules")
eq(K.blocks({enabled = false}, {attackerOn = false, targetOn = false}), nil, "switch off: the open world")
eq(K.blocks(cfg, nil), nil, "no context")

-- ---------------------------------------------------------------- core: the request
local C = {enabled = true, delay = 10, cooldown = 60}
local ok = {level = 100, protectionLevel = 50}
local st = {on = false, changedAt = 0}
local good, key, arg = K.request(C, st, true, 1000, ok)
check(good and key == "pending_on" and arg == 10, "on waits 10 s")
eq(st.pending.at, 1010, "the switch time")
good, key, arg = K.request(C, st, true, 1003, ok)
check(not good and key == "pending_on" and arg == 7, "asked again: the seconds left")
eq(K.tick(C, st, 1005, ok), nil, "waiting")
eq(K.tick(C, st, 1010, ok), "applied_on", "applied at the time")
check(st.on == true and st.changedAt == 1010 and st.pending == nil, "the state after")
good, key = K.request(C, st, true, 1011, ok)
check(not good and key == "already_on", "already on")
good, key, arg = K.request(C, st, false, 1020, ok)
check(not good and key == "cooldown" and arg == 50, "one change a minute")
good, key = K.request(C, st, false, 1070, {level = 100, protectionLevel = 50, inFight = true})
check(not good and key == "fight", "not in a fight")
good, key = K.request(C, st, false, 1070, {level = 100, protectionLevel = 50, pvpSkull = true})
check(not good and key == "skull", "off not with a PvP skull")
good, key = K.request(C, st, false, 1070, {level = 100, protectionLevel = 50, pzLocked = true})
check(not good and key == "fight", "off not while pz locked")
good, key = K.request(C, st, false, 1070, ok)
check(good and key == "pending_off", "off waits")
eq(K.tick(C, st, 1075, {level = 100, protectionLevel = 50, inFight = true}), "cancelled", "a fight cancels")
check(st.on == true and st.pending == nil, "still on after the cancel")
good = K.request(C, st, false, 1076, ok)
check(good, "asked again")
eq(K.tick(C, st, 1078, {level = 100, pvpSkull = true}), "cancelled", "a skull cancels off")
good = K.request(C, st, false, 1080, ok)
good, key = K.request(C, st, true, 1082, ok)
check(good and key == "withdrawn" and st.pending == nil and st.on == true, "the other way round takes the request back")
local low = {on = false, changedAt = 0}
good, key, arg = K.request(C, low, true, 1000, {level = 30, protectionLevel = 50})
check(not good and key == "level" and arg == 50, "on not below the protection level")
check(low.pending == nil, "a refusal changes nothing")
good, key = K.request(C, low, false, 1000, {level = 30, protectionLevel = 50})
check(not good and key == "already_off", "off when off")
good, key = K.request({enabled = false}, low, true, 1000, {protectionLevel = 50})
check(not good and key == "disabled", "switch off: no request")
local inst = {on = false, changedAt = 0}
good = K.request({enabled = true, delay = 0, cooldown = 0}, inst, true, 5, ok)
eq(K.tick({enabled = true, delay = 0}, inst, 5, ok), "applied_on", "no delay: at once")
local onFight = {on = false, changedAt = 0}
K.request(C, onFight, true, 0, ok)
eq(K.tick(C, onFight, 3, {inFight = true}), "cancelled", "a fight cancels on too")

-- payload, words, mirror
local pl = K.payload(C, {on = true, changedAt = 990, pending = {want = false, at = 1008}}, 1000)
check(pl.e == 1 and pl.on == 1 and pl.p == 0 and pl.left == 8 and pl.cd == 50, "payload")
pl = K.payload({enabled = false}, {on = false, changedAt = 0}, 1000)
check(pl.e == 0 and pl.on == 0 and pl.p == nil and pl.cd == nil, "payload off")
eq(K.parseCommand("on"), "on", "on")
eq(K.parseCommand(" ligar"), "on", "ligar")
eq(K.parseCommand("OFF"), "off", "OFF")
eq(K.parseCommand("desligar"), "off", "desligar")
eq(K.parseCommand(""), "status", "status")
eq(K.parseCommand(nil), "status", "nil")
eq(K.parseCommand("banana"), "status", "unknown word")
eq(K.mirror(true, false), 1, "mirror place")
eq(K.mirror(false, true), 2, "mirror war")
eq(K.mirror(true, true), 3, "mirror both")
local r = K.rivals({7, 2, 7, -1, 0, "x"}, 3)
check(r[1] == 2 and r[2] == 7 and r[3] == 0 and #r == 3, "rivals: ascending, once, 0 in the empty slots")
eq(#K.rivals(nil, 3), 3, "rivals: none")
local place, war = K.fromMirror(1, 0, 0, 0, {}, {})
check(place == false and war == false, "the audit (c): the attacker in a place, the target outside: no place")
place = K.fromMirror(0, 1, 0, 0, {}, {})
eq(place, false, "the target in a place, the attacker outside: no place")
place = K.fromMirror(1, 1, 0, 0, {}, {})
eq(place, true, "the audit (d): both in a place")
place, war = K.fromMirror(2, 2, 1, 2, {2, 0, 0}, {1, 0, 0})
check(place == false and war == true, "the audit (b): G1 and G2 at war with each other")
place, war = K.fromMirror(2, 2, 1, 3, {2, 0, 0}, {4, 0, 0})
eq(war, false, "the audit (a): G1 x G2 and G3 x G4 is no war between G1 and G3")
place, war = K.fromMirror(2, 2, 1, 3, {2, 3, 0}, {4, 0, 0})
eq(war, false, "a stale list on one side only is no war")
place, war = K.fromMirror(2, 2, 1, 1, {1}, {1})
eq(war, false, "the same guild is no war")
place, war = K.fromMirror(2, -1, 1, 2, {2}, {-1, -1, -1})
check(not place and not war, "one side without a war")
place, war = K.fromMirror(2, 2, 0, 2, {2}, {0})
eq(war, false, "no guild is no war")
eq(K.blocks(cfg, {attackerOn = false, targetOn = false, place = place, atWar = war}), "self_off", "no war, no place: the switch")

-- ====================================================================== pvp_optin.lua on a mocked engine
local events, globals, talks, callbacks = {}, {}, {}, {}
function CreatureEvent(name) local o = {name = name}; function o:type() end; function o:register() events[name] = o end; return o end
function GlobalEvent(name) local o = {}; function o:interval() end; function o:register() globals[name] = o end; return o end
function TalkAction(w) local o = {}; function o:separator() end; function o:register() talks[w] = o end; return o end
EventCallback = setmetatable({register = function() end}, {__newindex = function(_, k, v)
	callbacks[k] = callbacks[k] or {}
	table.insert(callbacks[k], v)
end})
local clock = 100000
os.time = function() return clock end
configManager = {getNumber = function(k) return k == configKeys.PROTECTION_LEVEL and 50 or 0 end}
configKeys = {PROTECTION_LEVEL = 77}
json = {encode = function(x) return x end, decode = function(x) return x end}
Chaos.decode = function(b) return type(b) == "table" and b or nil end
local tiles = {}
local function key(p) return p.x .. "," .. p.y .. "," .. p.z end
function Tile(pos)
	return tiles[key(pos)]
end
function Position(x, y, z) return {x = x, y = y, z = z} end
local players = {}
Game = {getPlayers = function() local l = {}; for _, p in pairs(players) do l[#l + 1] = p end; return l end,
	getWorldType = function() return 1 end, getStorageValue = function() return -1 end}
function Player(id) return players[id] end
local nextId = 0
local function newPlayer(name, level)
	nextId = nextId + 1
	local p = {id = nextId, name = name, level = level, st = {}, msgs = {}, sends = {}, skull = 0, infight = false,
		pos = {x = 100 + nextId, y = 100, z = 7}, events = {}}
	function p:getId() return self.id end
	function p:getGuid() return self.id end
	function p:getName() return self.name end
	function p:getLevel() return self.level end
	function p:isPlayer() return true end
	function p:isMonster() return false end
	function p:getPlayer() return self end
	function p:getMaster() return nil end
	function p:getHealth() return 100 end
	function p:getPosition() return self.pos end
	function p:getParty() return nil end
	function p:hasSecureMode() return false end
	function p:getIp() return self.id end
	function p:getGroup() return {getId = function() return 1 end} end
	function p:getGuild() return self.guild end
	function p:getSkull() return self.skull end
	function p:isPzLocked() return false end
	-- the engine's lookups (TFS 1.4): a fight's in-fight condition is CONDITIONID_DEFAULT (Player::addInFightTicks);
	-- getCondition(type[, id]) asks one id, CONDITIONID_COMBAT when none is given; hasCondition(type) any id (live run O986 b:
	-- the rule read getCondition(CONDITION_INFIGHT) and never saw a fight)
	function p:getCondition(t, id)
		return (t == CONDITION_INFIGHT and self.infight and (id or CONDITIONID_COMBAT) == CONDITIONID_DEFAULT) and {} or nil
	end
	function p:hasCondition(t) return t == CONDITION_INFIGHT and self.infight end
	function p:getStorageValue(k) return self.st[k] or -1 end
	function p:setStorageValue(k, v) self.st[k] = v end
	function p:sendTextMessage(_, text) self.msgs[#self.msgs + 1] = text end
	function p:registerEvent(e) self.events[e] = true end
	players[p.id] = p
	events.ChaosPvpOptInLogin.onLogin(p)
	return p
end
Chaos.send = function(p, op, action, data)
	p.sends[#p.sends + 1] = {op = op, action = action, data = data}
	return true
end
local plates = {}
ChaosNameplate = {refresh = function(p) plates[#plates + 1] = p.name end}

dofile("data/scripts/chaos/pvp_optin.lua")
local X = ChaosPvpOptIn
check(ChaosCommands and ChaosCommands.handlers.pvp ~= nil, "the Info & Services command pvp")
check(next(talks) == nil, "no chat command (owner rule)")
eq(ChaosCommandsCore.PARAM.pvp, 8, "the command keeps its param")
local pvpCmd = {onSay = function(_, p, _, param) return ChaosCommands.handlers.pvp(p, param) end}
check(callbacks.onTargetCombat and #callbacks.onTargetCombat == 1, "the target combat guard")
local guard = callbacks.onTargetCombat[1]
local function lastMsg(p) return p.msgs[#p.msgs] or "" end
local function lastState(p)
	for i = #p.sends, 1, -1 do
		if p.sends[i].action == "state" then return p.sends[i].data end
	end
end

local a, b = newPlayer("Alda", 120), newPlayer("Brom", 140)
eq(guard(a, b), RETURNVALUE_YOUMAYNOTATTACKTHISPLAYER, "both off: refused")
eq(lastMsg(a), cfg.messages.self_off, "the attacker hears why")
local summon = {isPlayer = function() return false end, getMaster = function() return a end}
local defender = {isPlayer = function() return false end, getMaster = function() return b end}
eq(guard(a, defender), RETURNVALUE_YOUMAYNOTATTACKTHISPLAYER, "off against a summon")
eq(guard(summon, defender), RETURNVALUE_YOUMAYNOTATTACKTHISPLAYER, "off against another summon")
eq(guard(summon, b), RETURNVALUE_YOUMAYNOTATTACKTHISPLAYER, "a summon of a player with PvP off: refused")
local monster = {isPlayer = function() return false end, getMaster = function() return nil end}
eq(guard(monster, b), RETURNVALUE_NOERROR, "a monster hits a player")
eq(guard(a, monster), RETURNVALUE_NOERROR, "a player hits a monster")
eq(guard(a, a), RETURNVALUE_NOERROR, "the player itself")
eq(guard(nil, b), RETURNVALUE_NOERROR, "no attacker")

-- the switch through the opcode: 10 s, then on
events.ChaosPvpOptInExtended.onExtendedOpcode(a, 105, {action = "hello"})
eq(lastState(a).on, 0, "hello answers the state")
eq(lastState(a).e, 1, "the rule is on")
events.ChaosPvpOptInExtended.onExtendedOpcode(a, 105, {action = "set", data = {on = true}})
eq(lastMsg(a), string.format(cfg.messages.pending_on, 10), "a waits 10 s")
eq(lastState(a).p, 1, "the pending switch in the state")
events.ChaosPvpOptInExtended.onExtendedOpcode(a, 104, {action = "set", data = {on = false}})
eq(lastState(a).p, 1, "another opcode is not ours")
clock = clock + 5
globals.ChaosPvpOptInThink.onThink(1000)
eq(X.isOn(a), false, "not yet")
clock = clock + 5
globals.ChaosPvpOptInThink.onThink(1000)
eq(X.isOn(a), true, "on after 10 s")
eq(a.st[cfg.storage.flag], 1, "stored")
eq(a.st[cfg.storage.changedAt], clock, "the time stored")
eq(lastMsg(a), cfg.messages.applied_on, "told")
eq(plates[#plates], "Alda", "the name plate refreshed")
eq(lastState(a).on, 1, "the state sent")
eq(guard(a, b), RETURNVALUE_YOUMAYNOTATTACKTHISPLAYER, "one on is not enough")
eq(lastMsg(a), cfg.messages.target_off, "the target is off")
eq(guard(b, a), RETURNVALUE_YOUMAYNOTATTACKTHISPLAYER, "the one off cannot hit the one on")

-- the switch through the command; a fight cancels it, then it goes through
pvpCmd.onSay(nil, b, nil, "ligar")
clock = clock + 3
b.infight = true
globals.ChaosPvpOptInThink.onThink(1000)
eq(lastMsg(b), cfg.messages.cancelled, "a fight cancels")
eq(X.isOn(b), false, "still off")
pvpCmd.onSay(nil, b, nil, "on")
eq(lastMsg(b), cfg.messages.fight, "not during a fight")
b.infight = false
pvpCmd.onSay(nil, b, nil, "on")
clock = clock + 10
globals.ChaosPvpOptInThink.onThink(1000)
eq(X.isOn(b), true, "b on")
eq(guard(a, b), RETURNVALUE_NOERROR, "both on: allowed")
eq(guard(a, defender), RETURNVALUE_NOERROR, "both on against a summon")
eq(guard(summon, defender), RETURNVALUE_NOERROR, "both summons on")
eq(guard(b, a), RETURNVALUE_NOERROR, "both ways")
pvpCmd.onSay(nil, b, nil, "")
eq(lastMsg(b), cfg.messages.status_on, "status")

-- off: refused with a PvP skull, the cooldown, then off
clock = clock + 61
b.skull = SKULL_WHITE
pvpCmd.onSay(nil, b, nil, "off")
eq(lastMsg(b), cfg.messages.skull, "no off with a white skull")
b.skull = 0
pvpCmd.onSay(nil, b, nil, "off")
clock = clock + 10
globals.ChaosPvpOptInThink.onThink(1000)
eq(X.isOn(b), false, "b off")
eq(lastMsg(b), cfg.messages.applied_off, "told off")
pvpCmd.onSay(nil, b, nil, "on")
check(lastMsg(b):find("Wait", 1, true) ~= nil, "the cooldown: " .. lastMsg(b))
-- X.guard (the callback's rule, the tester helper's probe) and X.reset (TEST ONLY: the helper's `optin reset`)
do
	local code, why = X.guard(a, b, true)
	eq(code, RETURNVALUE_YOUMAYNOTATTACKTHISPLAYER, "X.guard: refused, b off")
	eq(why, "target_off", "X.guard names why")
	local before = #a.msgs
	X.guard(a, b, true)
	eq(#a.msgs, before, "X.guard quiet: no notice")
	eq(X.guard(a, monster), RETURNVALUE_NOERROR, "X.guard: a monster is not ours")
	local r = newPlayer("Resa", 200)
	r.st[cfg.storage.flag], r.st[cfg.storage.changedAt] = 1, clock
	X.pending[r.id] = {want = false, at = clock + 9}
	X.reset(r)
	eq(r.st[cfg.storage.flag], 0, "X.reset: off")
	eq(r.st[cfg.storage.changedAt], 0, "X.reset: no cooldown")
	eq(X.pending[r.id], nil, "X.reset: no waiting change")
	eq(lastState(r).on, 0, "X.reset: the state sent")
	pvpCmd.onSay(nil, r, nil, "on")
	eq(lastMsg(r), string.format(cfg.messages.pending_on, 10), "X.reset: a change waits 10 s at once again")
end
local low = newPlayer("Cedric", 20)
pvpCmd.onSay(nil, low, nil, "on")
eq(lastMsg(low), string.format(cfg.messages.level, 50), "below the protection level")

-- a logout drops the pending change
pvpCmd.onSay(nil, a, nil, "off")
check(X.pending[a:getId()] ~= nil, "a pending")
events.ChaosPvpOptInLogout.onLogout(a)
check(X.pending[a:getId()] == nil, "dropped at the logout")

-- the PvP places and the guild wars keep their own rules
ChaosBlessings = {pvpPlace = function(p) return p.place end}
a.place, b.place = "arena", "arena"
eq(guard(a, b), RETURNVALUE_NOERROR, "an arena match whatever the switch")
eq(guard(b, a), RETURNVALUE_NOERROR, "and back")
a.place = nil
eq(guard(a, b), RETURNVALUE_YOUMAYNOTATTACKTHISPLAYER, "the edge of a place: the attacker outside, refused")
eq(guard(b, a), RETURNVALUE_YOUMAYNOTATTACKTHISPLAYER, "the edge of a place: the target outside, refused")
b.place = nil
ChaosBlessings = nil
tiles[key(a.pos)] = {hasFlag = function(_, f) return f == TILESTATE_PVPZONE end}
tiles[key(b.pos)] = {hasFlag = function(_, f) return f == TILESTATE_PVPZONE end}
eq(guard(a, b), RETURNVALUE_NOERROR, "a PvP-zone tile, both on one")
tiles[key(b.pos)] = nil
eq(guard(a, b), RETURNVALUE_YOUMAYNOTATTACKTHISPLAYER, "the attacker on a PvP-zone tile, the target off it")
tiles[key(a.pos)] = nil
eq(guard(b, a), RETURNVALUE_YOUMAYNOTATTACKTHISPLAYER, "off the tile again")
-- two wars: G1 x G2 and G3 x G4 (guildwar.lua W.atWar asks the pair, W.rivalsOf lists it)
local function guild(n) return {getId = function() return n end} end
local g1, g2, g3, g4 = guild(1), guild(2), guild(3), guild(4)
local warsOf = {[1] = {2}, [2] = {1}, [3] = {4}, [4] = {3}}
local function gid(p) return p.guild and p.guild:getId() end
ChaosGuildWar = {
	atWar = function(p, q)
		for _, r in ipairs(warsOf[gid(p)] or {}) do
			if r == gid(q) then return true end
		end
		return false
	end,
	guildAtWar = function(p) return warsOf[gid(p)] ~= nil end,
	rivalsOf = function(p) return warsOf[gid(p)] or {} end,
}
local c3 = newPlayer("Dara", 150)
a.guild, b.guild, c3.guild = g1, g2, g3
eq(guard(b, a), RETURNVALUE_NOERROR, "guild war enemies fight")
eq(guard(a, c3), RETURNVALUE_YOUMAYNOTATTACKTHISPLAYER, "G1 x G3, each at war with another guild: refused")
-- the mirror for the spell scripts
X.mirrorAll()
eq(a.st[cfg.storage.mirror], 2, "a: the guild is at war")
eq(a.st[cfg.storage.rivals[1]], 2, "a: the rival G2 in slot 1")
eq(a.st[cfg.storage.rivals[2]], 0, "a: slot 2 empty")
eq(c3.st[cfg.storage.rivals[1]], 4, "c3: the rival G4")
eq(low.st[cfg.storage.mirror], 0, "low: nothing")
eq(low.st[cfg.storage.rivals[1]], 0, "low: no rival")
local warMock = ChaosGuildWar
ChaosGuildWar = nil
a.guild, b.guild, c3.guild = nil, nil, nil
X.mirrorAll()
eq(a.st[cfg.storage.mirror], 0, "the war is over")
eq(a.st[cfg.storage.rivals[1]], 0, "the rival slot cleared")

-- the name plate's mark
eq(X.shows(a), true, "a shows the mark")
eq(X.shows(b), false, "b does not")

-- ChaosSpell.canAttack (data/spells/chaos/_common.lua): the same rule, with the global and through the mirror
ChaosSpell = nil
dofile("data/spells/chaos/_common.lua")
eq(ChaosSpell.canAttack(a, b), false, "a spell: b is off")
eq(ChaosSpell.canAttack(b, a), false, "a spell: b off cannot hit a")
b.st[cfg.storage.flag] = 1
eq(ChaosSpell.canAttack(a, b), true, "a spell: both on")
b.st[cfg.storage.flag] = 0
local saved = ChaosPvpOptIn
ChaosPvpOptIn = nil -- the spell scripts' own Lua state: the flags and the mirror
eq(ChaosSpell.canAttack(a, b), false, "mirror: b off")
b.st[cfg.storage.mirror] = 2
eq(ChaosSpell.canAttack(a, b), false, "mirror: one side at war is no war")
b.st[cfg.storage.mirror] = 1
eq(ChaosSpell.canAttack(a, b), false, "mirror: the audit (c), the target in a place, the attacker outside")
a.st[cfg.storage.mirror] = 1
eq(ChaosSpell.canAttack(a, b), true, "mirror: the audit (d), both in a PvP place")
b.st[cfg.storage.mirror] = 0
eq(ChaosSpell.canAttack(a, b), false, "mirror: the attacker in a place, the target outside")
ChaosGuildWar, a.guild, b.guild, c3.guild = warMock, g1, g2, g3
X.mirrorAll() -- the think's mirror of the wars G1 x G2 and G3 x G4
eq(ChaosSpell.canAttack(a, b), true, "mirror: the audit (b), G1 and G2 at war with each other")
eq(ChaosSpell.canAttack(b, a), true, "mirror: and back")
eq(ChaosSpell.canAttack(a, c3), false, "mirror: the audit (a), G1 x G2 and G3 x G4, G1 cannot hit G3")
eq(ChaosSpell.canAttack(c3, a), false, "mirror: nor G3 G1")
a.guild, b.guild = g1, g1
eq(ChaosSpell.canAttack(a, b), false, "mirror: one guild")
a.guild, b.guild = g3, g2
eq(ChaosSpell.canAttack(a, b), false, "mirror: a guild changed since the last mirror: no war")
a.guild, b.guild, c3.guild = nil, nil, nil
ChaosGuildWar = nil
X.mirrorAll()
a.st[cfg.storage.mirror], b.st[cfg.storage.mirror] = 0, 0
b.st[cfg.storage.flag] = 1
eq(ChaosSpell.canAttack(a, b), true, "mirror: both on")
do
	local world, arena = Game.getWorldType, ChaosArena
	Game.getWorldType = function() return WORLD_TYPE_NO_PVP end
	local floor = {hasFlag = function(_, f) return f == TILESTATE_PVPZONE end}
	local ordinary = {hasFlag = function() return false end}
	tiles[key(a.pos)], tiles[key(b.pos)] = ordinary, ordinary
	eq(ChaosSpell.canAttack(a, b), false, "no-pvp: both on outside the arena")
	eq(X.enabled(), false, "no-pvp: PvP by choice is off")
	eq(X.shows(a), false, "no-pvp: no mark")
	tiles[key(a.pos)] = floor
	eq(ChaosSpell.canAttack(a, b), false, "no-pvp: target outside")
	eq(ChaosSpell.canAttack(b, a), false, "no-pvp: caster outside")
	tiles[key(b.pos)] = floor
	-- both inside the arena: the mirror needs the two sides in a PvP place (#763)
	b.st[cfg.storage.flag], a.st[cfg.storage.mirror], b.st[cfg.storage.mirror] = 0, 1, 1
	eq(ChaosSpell.canAttack(a, b), true, "no-pvp: mirrored arena on two PvP tiles")
	ChaosArena = {foe = function() return false end}
	eq(ChaosSpell.canAttack(a, b), false, "no-pvp: arena guard refuses")
	ChaosArena.foe = function() return true end
	eq(ChaosSpell.canAttack(a, b), true, "no-pvp: active arena foe")
	tiles[key(a.pos)], tiles[key(b.pos)] = nil, nil
	a.st[cfg.storage.mirror], b.st[cfg.storage.mirror] = 0, 0
	Game.getWorldType, ChaosArena = world, arena
end
b.st[cfg.storage.flag] = 0
ChaosPvpOptIn = saved

-- enabled = false: the open world of before
Chaos.pvpOptInConfig.enabled = false
eq(guard(a, b), RETURNVALUE_NOERROR, "switch off: allowed")
eq(X.shows(a), false, "switch off: no mark")
eq(ChaosSpell.canAttack(a, b), true, "switch off: a spell too")
pvpCmd.onSay(nil, b, nil, "on")
eq(lastMsg(b), string.format(cfg.messages.disabled, 50), "switch off: the command says so")
eq(lastState(b).e, 0, "switch off: the client hides the button")
Chaos.pvpOptInConfig.enabled = true

-- audit regression: ChaosSpell.canAttack resolves player-owned summons to master and checks target tile PZ/no-pvp
do
	local savedWorld = Game.getWorldType
	local savedTiles = {}
	for k, v in pairs(tiles) do savedTiles[k] = v end
	a.st[cfg.storage.flag], b.st[cfg.storage.flag] = 0, 0
	local bSummon = {isPlayer = function() return false end, getPlayer = function() return nil end, getMaster = function() return b end, getPosition = function() return b.pos end, getHealth = function() return 100 end}
	eq(ChaosSpell.canAttack(a, bSummon), false, "canAttack blocks player summon when opt-in is off")
	a.st[cfg.storage.flag], b.st[cfg.storage.flag] = 1, 1
	eq(ChaosSpell.canAttack(a, bSummon), true, "canAttack allows player summon when both opt-in on outside PZ")
	Game.getWorldType = function() return WORLD_TYPE_NO_PVP end
	tiles[key(a.pos)] = nil
	tiles[key(b.pos)] = nil
	eq(ChaosSpell.canAttack(a, bSummon), false, "canAttack blocks player summon in no-pvp outside arena")
	Game.getWorldType = savedWorld
	tiles = savedTiles
	a.st[cfg.storage.flag], b.st[cfg.storage.flag] = 0, 0
end

print(string.format("pvp_optin_test: %d checks, %d failures", count, failures))
if failures > 0 then
	os.exit(1)
end
