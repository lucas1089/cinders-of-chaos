-- Run from the server/ folder: luajit tests/cutscene_when_test.lua (and lua5.3; CI runs both)
-- Scenes that play by themselves (O1151, cutscene_when.lua): the moments, the campaign's hooks on a mock, the wait in a
-- fight, the give-up, once a character; and the config: every zone, act and boss a scene names is of the campaign world.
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

dofile("data/scripts/chaos/cutscene_core.lua")
local C = ChaosCutsceneCore
local cfg = dofile("data/scripts/chaos/cutscene_config.lua")

-- ------------------------------------------------------------------ the config against the world
local f = io.open("tools/areaplan/world/examples/campaign_world.json", "r")
local world = f:read("*a")
f:close()
for _, s in ipairs(cfg.scenes) do
	local w = s.when
	if w and w.on ~= "login" and w.on ~= "level" then
		local key = w.on == "boss" and "boss" or "id"
		check(world:find('"' .. key .. '"%s*:%s*"' .. w.of:gsub("%p", "%%%0") .. '"') ~= nil, s.id .. ": the world has " .. w.of)
	end
end

-- ------------------------------------------------------------------ the checks
local function scene(id, index, when, once)
	return {id = id, index = index, once = once ~= false, when = when, steps = {{t = 0, k = "follow"}}}
end
local base = {enabled = true, maxScenes = 30, nextIndex = 9, maxLengthMs = 60000, maxSteps = 80, maxOffset = {x = 7, y = 5}}
local function bad(s, word)
	return table.concat(C.checkScene(base, s), "; "):find(word, 1, true) ~= nil
end
eq(#C.checkScene(base, scene("a", 1, {on = "login"})), 0, "login")
eq(#C.checkScene(base, scene("a", 1, {on = "level", of = 50})), 0, "level")
eq(#C.checkScene(base, scene("a", 1, {on = "zone", of = "z1"})), 0, "zone")
check(bad(scene("a", 1, {on = "noon"}), "not a moment"), "unknown moment")
check(bad(scene("a", 1, "login"), "not a moment"), "a word is no moment")
check(bad(scene("a", 1, {on = "level", of = "50"}), "does not fit"), "level wants a number")
check(bad(scene("a", 1, {on = "zone"}), "does not fit"), "zone wants a name")
check(bad(scene("a", 1, {on = "login", of = 3}), "does not fit"), "login wants nothing")
check(bad(scene("a", 1, {on = "login"}, false), "once = true"), "only once scenes")
check(bad(scene("a", 9), "nextIndex"), "an index of the future")

-- ------------------------------------------------------------------ the engine file on a mock
SKILL_LEVEL = 8
local clock, events, registered = 0, {}, {}
addEvent = function(fn, ms, ...)
	events[#events + 1] = {at = clock + ms, fn = fn, args = {...}}
end
local function run(ms)
	local to = clock + ms
	while true do
		local best
		for i, e in ipairs(events) do
			if e.at <= to and (not best or e.at < events[best].at) then
				best = i
			end
		end
		if not best then
			break
		end
		local e = table.remove(events, best)
		clock = e.at
		e.fn((table.unpack or unpack)(e.args))
	end
	clock = to
end
CreatureEvent = function(name)
	return {type = function() end, register = function(self) registered[name] = self end}
end
local players, played = {}, {}
Player = function(id) return players[id] end
local function hero(id, lastLogin)
	local p = {id = id, fight = false, seen = {}, events = {}}
	function p:getId() return self.id end
	function p:isPlayer() return true end
	function p:getLastLoginSaved() return lastLogin end
	function p:registerEvent(n) self.events[n] = true end
	players[id] = p
	return p
end
base.whenWaitMs, base.whenForMs = 3000, 30000
base.scenes = {scene("birth", 0, {on = "login"}), scene("fifty", 1, {on = "level", of = 50}), scene("ruin", 2, {on = "zone", of = "ruin"}),
	scene("fall", 3, {on = "boss", of = "Old King"}), scene("ending", 4, {on = "act", of = "act1"}), scene("plain", 5)}
ChaosCutscene = {config = base, play = function(p, id)
	if p.seen[id] then
		return false, "seen"
	elseif p.fight then
		return false, "fight"
	end
	p.seen[id] = true
	played[#played + 1] = p.id .. ":" .. id
	return true
end}
local first = true
ChaosCampaign = {unlock = function() local r = first first = false return r end, completeAct = function() end,
	onBossDeath = function(creature) return creature.list end}
Chaos = {}
dofile("data/scripts/chaos/wrapchain_core.lua")
dofile("data/scripts/chaos/cutscene_when.lua")
local function took(label, ...)
	eq(table.concat(played, " "), table.concat({...}, " "), label)
	played = {}
end

local new, old = hero(1, 0), hero(2, 1700000000)
registered.ChaosCutsceneWhenLogin.onLogin(new)
registered.ChaosCutsceneWhenLogin.onLogin(old)
check(old.events.ChaosCutsceneWhenAdvance, "levels are watched")
run(2999)
took("it waits a moment")
run(1)
took("a new character only", "1:birth")
registered.ChaosCutsceneWhenAdvance.onAdvance(old, SKILL_LEVEL, 48, 52)
registered.ChaosCutsceneWhenAdvance.onAdvance(new, SKILL_LEVEL, 50, 51)
registered.ChaosCutsceneWhenAdvance.onAdvance(new, 1, 49, 50)
run(5000)
took("a level jumped over counts, a later one and a skill do not", "2:fifty")
ChaosCampaign.unlock(old, {id = "ruin"})
ChaosCampaign.unlock(new, {id = "ruin"})
run(5000)
took("a zone found, not one already open", "2:ruin")
ChaosCampaign.completeAct(old, {id = "act1"})
ChaosCampaign.completeAct(new, {id = "act2"})
run(5000)
took("the act", "2:ending")
new.fight = true
ChaosCampaign.onBossDeath({getName = function() return "old king" end, list = {new, old}})
ChaosCampaign.onBossDeath({getName = function() return "old king" end})
run(10000)
took("the boss's credited players, not one in a fight", "2:fall")
new.fight = false
run(3000)
took("after the fight", "1:fall")
local third = hero(3, 5)
third.fight = true
ChaosCampaign.onBossDeath({getName = function() return "Old King" end, list = {third}})
run(31000)
third.fight = false
run(60000)
took("given up in a long fight")
ChaosCampaign.completeAct(third, {id = "act1"})
players[3] = nil
run(5000)
took("a player who left")
check(ChaosCutsceneWhen.hook(), "hooked again")
ChaosCampaign.completeAct(hero(4, 5), {id = "act1"})
run(5000)
took("and only once", "4:ending")
base.enabled = false
eq(ChaosCutsceneWhen.moment(old, "level", 50), 0, "off")

io.write(string.format("cutscene_when_test: %d checks, %d failures\n", checks, failures))
if failures > 0 then
	os.exit(1)
end
