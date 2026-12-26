-- Run from the server/ folder: luajit tests/cutscene_test.lua (and lua5.3; CI runs both)
-- Cutscenes (server/README.md "Cutscenes (O1061)"): the config's scenes are valid, the checks refuse bad scenes, length, the wire
-- in both languages, the seen bits, the start rules, skip and done timing; then cutscene.lua on a mocked engine: play
-- holds the player (speed down, no damage from others), a skip too early is ignored, a skip later ends it, the clock ends
-- it, logout restores; opcode 133 named once, no two ChaosOpcodes share a number, not a reference opcode, no other script
-- or client module on it, and the client module listens on it.
local POSIX = dofile("tests/lib/posix.lua")
POSIX.need("cutscene_test", "ls")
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
local function readFile(path)
	local f = io.open(path, "r")
	if not f then
		return nil
	end
	local s = f:read("*a")
	f:close()
	return s
end

dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/cutscene_core.lua")
local C = ChaosCutsceneCore
local cfg = dofile("data/scripts/chaos/cutscene_config.lua")

-- ------------------------------------------------------------------ the config
local problems = C.validate(cfg)
eq(#problems, 0, "config valid: " .. table.concat(problems, "; "))
eq(cfg.opcode, 133, "config opcode")
eq(cfg.storage, Chaos.storage.cutscene, "config storage")
check(#cfg.scenes >= 2, "two scenes or more")
for _, s in ipairs(cfg.scenes) do
	check(C.length(s) > 1000 and C.length(s) <= cfg.maxLengthMs, s.id .. " length")
	-- the scene ends with the bars off and the camera on the player
	local barsOff, follow = false, false
	for _, st in ipairs(s.steps) do
		if st.k == "bars" then
			barsOff = not st.on
		elseif st.k == "follow" then
			follow = true
		elseif st.k == "camera" then
			follow = false
		end
	end
	check(barsOff, s.id .. " ends with the bars off")
	check(follow, s.id .. " gives the camera back")
end

cfg.nextIndex = 9 -- the made up scenes below use numbers no real scene has yet

-- ------------------------------------------------------------------ the checks
local function scene(steps, extra)
	local s = {id = "t", index = 3, steps = steps}
	for k, v in pairs(extra or {}) do
		s[k] = v
	end
	return s
end
local function has(list, word)
	for _, p in ipairs(list) do
		if p:find(word, 1, true) then
			return true
		end
	end
	return false
end
check(has(C.checkScene(cfg, scene({{t = 0, k = "dance"}})), "unknown kind"), "unknown kind refused")
check(has(C.checkScene(cfg, scene({{t = 100, k = "bars", on = true}, {t = 50, k = "follow"}})), "time order"), "order")
check(has(C.checkScene(cfg, scene({{t = 0, k = "camera", dx = 12, dy = 0, ms = 10}})), "outside"), "far tile refused")
check(has(C.checkScene(cfg, scene({{t = 0, k = "text", text = "Hi", ms = 10}})), "pt-BR"), "pt-BR text needed")
check(has(C.checkScene(cfg, scene({{t = 0, k = "say", id = "a", text = "a", pt = "a"}})), "not on the scene"),
	"say needs an actor")
check(has(C.checkScene(cfg, scene({{t = 0, k = "actor", id = "a", look = {type = 1}, dx = 0, dy = 0},
	{t = 1, k = "clear"}, {t = 2, k = "face", id = "a", dir = 1}})), "not on the scene"), "clear removes every actor")
check(has(C.checkScene(cfg, scene({{t = 0, k = "actor", id = "a", look = {}, dx = 0, dy = 0}})), "look.type"), "look")
check(has(C.checkScene(cfg, scene({{t = 0, k = "fade", to = 0.5, ms = 10}})), "fade to"), "fade 0 or 1")
check(has(C.checkScene(cfg, scene({{t = 70000, k = "follow"}})), "longer"), "too long")
check(has(C.checkScene(cfg, scene({{t = 0, k = "follow"}}, {index = 40})), "index"), "index range")
check(has(C.checkScene(cfg, scene({{t = 0, k = "actor", id = "a", look = {type = 1}, dx = 0, dy = 0, dir = 7}})), "dir"),
	"dir range")
local twice = {enabled = true, scenes = {scene({{t = 0, k = "follow"}}), scene({{t = 0, k = "follow"}})}}
check(has(C.validate(twice), "used twice"), "duplicate id and index")
eq(#C.checkScene(cfg, scene({{t = 0, k = "actor", id = "a", look = {type = 1}, dx = 1, dy = -1, dir = 2},
	{t = 10, k = "move", id = "a", dx = 2, dy = -1, ms = 500}, {t = 600, k = "clear", id = "a"}})), 0, "a good scene")
eq(C.length(scene({{t = 0, k = "fade", to = 1, ms = 300}, {t = 100, k = "follow"}})), 300, "length = the latest end")

-- ------------------------------------------------------------------ the wire
local omen = C.find(cfg, "ember_omen")
check(omen ~= nil, "ember_omen in the config")
local en, pt = C.wire(omen, "en"), C.wire(omen, "pt-BR")
eq(en.id, "ember_omen", "wire id")
eq(en.len, C.length(omen), "wire len")
eq(en.skip, 1, "wire skip")
eq(#en.steps, #omen.steps, "wire steps")
local sawText = false
for i, st in ipairs(omen.steps) do
	if st.k == "text" or st.k == "say" then
		eq(en.steps[i].text, st.text, "english text " .. i)
		eq(pt.steps[i].text, st.pt, "pt-BR text " .. i)
		check(en.steps[i].pt == nil, "only one language on the wire " .. i)
		sawText = true
	end
	if st.k == "bars" then
		eq(en.steps[i].on, st.on and 1 or 0, "bars on as a number " .. i)
	end
	if st.k == "actor" then
		eq(en.steps[i].look.type, st.look.type, "look type " .. i)
	end
end
check(sawText, "the scene has texts")
local enc = json and json.encode and json.encode(en) or nil
if enc then
	check(#enc < 8192, "one scene fits one extended opcode")
end

-- ------------------------------------------------------------------ seen bits and the start rules
eq(C.seen(0, 0), false, "nothing seen")
eq(C.markSeen(-1, 0), 1, "a storage of -1 reads as nothing")
eq(C.markSeen(1, 0), 1, "a bit is set once")
eq(C.markSeen(1, 4), 17, "bit 4")
eq(C.seen(17, 4), true, "bit 4 read")
eq(C.seen(17, 1), false, "bit 1 not set")
local once = scene({{t = 0, k = "follow"}}, {once = true})
check(C.canStart(cfg, once, {seenMask = 0}), "a fresh scene starts")
eq(select(2, C.canStart(cfg, once, {seenMask = C.markSeen(0, 3)})), "seen", "a once scene seen")
check(C.canStart(cfg, once, {seenMask = C.markSeen(0, 3), force = true}), "staff replays it")
eq(select(2, C.canStart(cfg, once, {busy = true})), "busy", "one scene at a time")
eq(select(2, C.canStart(cfg, once, {fight = true})), "fight", "not in a fight")
eq(select(2, C.canStart(cfg, nil, {})), "unknown", "no scene")
eq(select(2, C.canStart({enabled = false}, once, {})), "off", "off")
local sess = C.session(cfg, omen, 1000)
eq(sess.ends, 1000 + C.length(omen) + cfg.graceMs, "session end")
check(not C.skipCounts(cfg, sess, 1000 + cfg.skipAfterMs - 1), "an early skip is ignored")
check(C.skipCounts(cfg, sess, 1000 + cfg.skipAfterMs), "a skip later counts")
check(not C.doneCounts(sess, 1000 + 100, C.length(omen)), "a forged early done is ignored")
check(C.doneCounts(sess, 1000 + C.length(omen), C.length(omen)), "done at the end counts")
check(C.expired(sess, sess.ends) and not C.expired(sess, sess.ends - 1), "the clock")

-- ------------------------------------------------------------------ the engine file on a mock
local registered, events, sent, talks = {}, {}, {}, {}
local clock = 5000
os.mtime = function() return clock end
MESSAGE_INFO_DESCR = 22
CreatureEvent = function(name)
	local ev = {name = name}
	function ev:type(t) self.t = t end
	function ev:register() registered[self.name] = self end
	return ev
end
TalkAction = function(words)
	local t = {words = words}
	function t:separator() end
	function t:register() talks[self.words] = self end
	return t
end
RETURNVALUE_NOERROR, RETURNVALUE_NOTPOSSIBLE = 0, 1
local callbacks = {register = function() end}
EventCallback = callbacks
addEvent = function(fn, ms) events[#events + 1] = {fn = fn, at = clock + ms} end
local players = {}
local function mockPlayer(id, name)
	local p = {id = id, name = name, speed = 220, store = {}, msgs = {}, group = 1}
	function p:getId() return self.id end
	function p:getName() return self.name end
	function p:getSpeed() return self.speed end
	function p:changeSpeed(d) self.speed = self.speed + d end
	function p:getStorageValue(k) return self.store[k] or -1 end
	function p:setStorageValue(k, v) self.store[k] = v end
	function p:isPlayer() return true end
	function p:isPzLocked() return false end
	function p:hasCondition() return false end
	function p:sendExtendedOpcode(op, buf) sent[#sent + 1] = {op = op, buf = buf, p = self} end
	function p:sendTextMessage(_, text) self.msgs[#self.msgs + 1] = text end
	function p:sendCancelMessage(text) self.msgs[#self.msgs + 1] = text end
	function p:getGroup() local me = self return {getId = function() return me.group end, getAccess = function() return me.group >= 4 end} end
	players[id] = p
	players[name] = p
	return p
end
Player = function(key) return players[key] end
json = json or {encode = function(t) return "{\"action\":\"" .. tostring(t.action) .. "\"}" end,
	decode = function(s) return {action = s:match('"action":"(%w+)"')} end}
dofile("data/scripts/chaos/cutscene.lua")
local X = ChaosCutscene
check(registered.ChaosCutsceneExtended and registered.ChaosCutsceneHealth and registered.ChaosCutsceneLogout,
	"events registered")
local hero = mockPlayer(10, "Hero")
local ok, why = X.play(hero, "ember_omen")
check(ok, "play: " .. tostring(why))
eq(hero.speed, 0, "the player cannot walk")
check(#sent == 1 and sent[1].op == 133, "the scene went on 133")
eq(select(2, X.play(hero, "rift_tremor")), "busy", "a second scene waits")
local d = registered.ChaosCutsceneHealth.onHealthChange(hero, {}, 50, 1, 10, 2, 0)
eq(d, 0, "no damage from others")
eq(select(3, registered.ChaosCutsceneHealth.onHealthChange(hero, {}, 50, 1, 10, 2, 0)), 0, "no second damage")
eq(registered.ChaosCutsceneHealth.onHealthChange(hero, hero, 50, 1, 0, 0, 0), 50, "own changes pass")
local foe = {isPlayer = function() return false end, getMaster = function() return nil end}
local pet = {isPlayer = function() return false end, getMaster = function() return hero end}
eq(callbacks.onTargetCombat(hero, foe), RETURNVALUE_NOTPOSSIBLE, "the player cannot attack in a scene")
eq(callbacks.onTargetCombat(pet, foe), RETURNVALUE_NOTPOSSIBLE, "nor a summon of theirs")
eq(callbacks.onTargetCombat(foe, hero), RETURNVALUE_NOERROR, "others are not held by it")
eq(callbacks.onTargetCombat(hero, hero), RETURNVALUE_NOERROR, "own effects pass")
local onExt = registered.ChaosCutsceneExtended.onExtendedOpcode
clock = clock + 200
onExt(hero, 133, '{"action":"skip"}')
check(X.active(hero), "an early skip is ignored")
onExt(hero, 77, '{"action":"done"}')
check(X.active(hero), "another opcode is not ours")
onExt(hero, 133, '{"action":"done"}')
check(X.active(hero), "an early done is ignored")
clock = clock + 2000
onExt(hero, 133, '{"action":"skip"}')
check(not X.active(hero), "a skip ends the scene")
eq(hero.speed, 220, "the speed is back")
check(C.seen(hero.store[cfg.storage], 0), "marked seen")
eq(registered.ChaosCutsceneHealth.onHealthChange(hero, {}, 50, 1, 0, 0, 0), 50, "damage again after it")
eq(callbacks.onTargetCombat(hero, foe), RETURNVALUE_NOERROR, "attacks again after it")
check(sent[#sent].buf:find("stop", 1, true) ~= nil, "the client was told to stop")
-- the clock of the first scene fires later: it must not end a newer one
clock = clock + 100
check(X.play(hero, "rift_tremor"), "a new scene")
events[1].fn()
check(X.active(hero), "an old clock does not end a newer scene")
events[#events].fn()
check(not X.active(hero), "its own clock ends it")
eq(hero.speed, 220, "speed back after the clock")
-- logout
X.play(hero, "ember_omen")
registered.ChaosCutsceneLogout.onLogout(hero)
check(not X.active(hero), "logout ends it")
eq(hero.speed, 220, "speed back after logout")
-- the staff command
local staff = mockPlayer(11, "Staff")
local say = talks["/cutscene"].onSay
eq(say(hero, "/cutscene", "ember_omen"), true, "a player's /cutscene is ordinary chat")
staff.group = 4
eq(say(staff, "/cutscene", "list"), false, "the list")
check(staff.msgs[#staff.msgs]:find("ember_omen", 1, true) ~= nil, "the list names the scenes")
say(staff, "/cutscene", "rift_tremor Hero")
check(X.active(hero), "staff plays a scene for a player")
say(staff, "/cutscene", "nope")
check(staff.msgs[#staff.msgs]:find("no such scene", 1, true) ~= nil, "unknown scene named")

-- ------------------------------------------------------------------ the opcode
local seen = {}
for name, v in pairs(ChaosOpcodes) do
	check(seen[v] == nil, "opcode " .. v .. " used twice (" .. name .. ", " .. tostring(seen[v]) .. ")")
	seen[v] = name
end
eq(ChaosOpcodes.cutscene, 133, "ChaosOpcodes.cutscene")
for _, r in ipairs({1, 67, 73, 89, 91, 92, 99, 106, 107, 136, 181, 201, 202, 125, 126, 127, 144, 145, 146, 140, 172}) do
	check(r ~= 133, "not a reference opcode " .. r)
end
local constants = readFile("data/scripts/chaos/chaos_constants.lua") or ""
local _, n = constants:gsub("ChaosOpcodes%.cutscene = 133%f[%D]", "")
eq(n, 1, "named once in chaos_constants.lua")
local p = io.popen("ls data/scripts/chaos/*.lua data/lib/*.lua ../client/overlay/modules/*/*.lua 2>/dev/null")
local others, files = 0, 0
for file in p:lines() do
	files = files + 1
	if not file:find("cutscene", 1, true) and not file:find("_test.lua", 1, true) and not file:find("chaos_constants", 1, true) then
		local s = readFile(file) or ""
		if s:find("[Oo][Pp][Cc][Oo][Dd][Ee][%w_]*%s*=%s*133%f[%D]") or s:find("xtended[%w]*Opcode%(%s*133%f[%D]") then
			others = others + 1
			io.write("opcode 133 in " .. file .. "\n")
		end
	end
end
p:close()
check(files > 100, "the script and module lists were read")
eq(others, 0, "no other script or module on 133")
local client = readFile("../client/overlay/modules/game_cutscenes/cutscenelogic.lua") or ""
check(client:find("L.OPCODE = 133", 1, true) ~= nil, "the client module listens on 133")
-- the client reads every kind the server sends
for k in pairs(C.KINDS) do
	check(client:find("'" .. k .. "'", 1, true) ~= nil, "the client knows the kind " .. k)
end

io.write(string.format("cutscene_test: %d checks, %d failures\n", checks, failures))
if failures > 0 then
	os.exit(1)
end
