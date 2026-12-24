-- Run from the server/ folder: luajit tests/signals_test.lua (no engine needed; CI runs it with luajit and lua5.3)
-- Typing sign and party marks (O1117): the rules (signals_core.lua) and the glue (signals.lua) on a mocked engine: who hears of a
-- typing player, the repeats, a ghost, no text of the player on the wire; a mark reaches the party only, inside its
-- battleground team, junk and floods refused.
dofile("data/scripts/chaos/chaos_constants.lua")
local fails, checks = 0, 0
local function eq(a, b, what)
	checks = checks + 1
	if a ~= b then
		fails = fails + 1
		print("FAIL " .. what .. ": " .. tostring(a) .. " ~= " .. tostring(b))
	end
end

-- ---------------------------------------------------------------- the engine
local clock, sent, events, players = 1000000, {}, {}, {}
os.mtime = function() return clock end
function CreatureEvent(name)
	local e = {name = name}
	function e.type() end
	function e.register(self) events[name] = self end
	return e
end
json = {encode = function(t) return t end, decode = function(t) return t end}
Chaos.decode = function(b) return b end
Chaos.send = function(p, op, action, data)
	local copy = {}
	for k, v in pairs(data) do copy[k] = v end
	sent[#sent + 1] = {to = p:getId(), op = op, action = action, data = copy}
end
local function person(id, x, y)
	local p = {ghost = false, events = {}}
	function p:getId() return id end
	function p:getName() return "P" .. id end
	function p:getPosition() return {x = x, y = y, z = 7} end
	function p:isInGhostMode() return self.ghost end
	function p:getParty() return self.party end
	function p:registerEvent(n) self.events[n] = true end
	players[id] = p
	return p
end
function Player(id) return players[id] end
Game = {getSpectators = function(pos, multi, onlyPlayers, a, b, c, d)
	eq(onlyPlayers, true, "only players are asked for")
	local out = {}
	for id = 1, 9 do
		local p = players[id]
		local q = p and p:getPosition()
		if q and math.abs(q.x - pos.x) <= a and math.abs(q.y - pos.y) <= c then out[#out + 1] = p end
	end
	return out
end}
dofile("data/scripts/chaos/signals.lua")
local S = ChaosSignals
local function say(p, action, data)
	sent = {}
	events.ChaosSignalsExtended.onExtendedOpcode(p, 153, {action = action, data = data})
	return sent
end
local function to(list)
	local out = {}
	for _, m in ipairs(list) do out[#out + 1] = m.to end
	return table.concat(out, ",")
end

-- ---------------------------------------------------------------- typing
local a, b, c = person(1, 100, 100), person(2, 105, 100), person(3, 130, 100)
events.ChaosSignalsLogin.onLogin(a)
eq(a.events.ChaosSignalsExtended and a.events.ChaosSignalsLogout, true, "a login registers both events")
local got = say(a, "typing", {on = true, text = "secret"})
eq(to(got), "2", "the one in view hears it, not the writer nor the one far off")
eq(got[1].op, 153, "the map markers' opcode")
eq(got[1].data.i, 1, "who writes")
eq(got[1].data.on, true, "on")
local n = 0
for _ in pairs(got[1].data) do n = n + 1 end
eq(n, 2, "nothing else goes out, above all no text")
eq(#say(a, "typing", {on = true}), 0, "a repeat too soon is dropped")
clock = clock + S.cfg.typing.onMs
eq(#say(a, "typing", {on = true}), 1, "a later repeat keeps it alive")
eq(say(a, "typing", {on = false})[1].data.on, false, "the end is told")
eq(#say(a, "typing", {on = false}), 0, "an end without a start is not")
eq(#say(a, "typing", {on = "yes"}), 0, "junk")
eq(#say(a, "typing", nil), 0, "no data")
a.ghost = true
eq(#say(a, "typing", {on = true}), 0, "a ghost is not shown")
a.ghost = false
say(a, "typing", {on = true})
a.ghost = true
eq(#say(a, "typing", {on = true}), 1, "a writer who turns ghost: the sign goes")
eq(sent[1].data.on, false, "as an end")
a.ghost = false
say(a, "typing", {on = true})
clock = clock + S.cfg.typing.maxMs + 1
eq(#say(a, "typing", {on = false}), 0, "a forgotten start needs no end")
eq(#say(a, "other", {on = true}), 0, "another action is not ours")
sent = {}
events.ChaosSignalsExtended.onExtendedOpcode(a, 152, {action = "typing", data = {on = true}})
eq(#sent, 0, "another opcode is not ours")

-- ---------------------------------------------------------------- marks
local spot = {x = 120, y = 90, z = 8, k = "danger"}
eq(#say(a, "ping", spot), 0, "no party: nobody to tell")
local party = {getLeader = function() return b end, getMembers = function() return {a, c} end}
a.party, b.party, c.party = party, party, party
got = say(a, "ping", spot)
eq(to(got), "2,1,3", "the whole party, the sender too, near or far")
eq(got[1].data.n, "P1", "the sender's name")
eq(got[1].data.x .. "," .. got[1].data.y .. "," .. got[1].data.z .. got[1].data.k, "120,90,8danger", "the place and the kind")
eq(#say(a, "ping", spot), 0, "two at once: the second is dropped")
for _ = 2, S.cfg.ping.burst do
	clock = clock + S.cfg.ping.gapMs
	eq(#say(a, "ping", spot), 3, "a burst")
end
clock = clock + S.cfg.ping.gapMs
eq(#say(a, "ping", spot), 0, "no more than the burst")
eq(#say(b, "ping", spot), 3, "another member has a count of their own")
clock = clock + S.cfg.ping.burstMs
eq(#say(a, "ping", spot), 3, "and later again")
clock = clock + S.cfg.ping.burstMs
for name, bad in pairs({kind = {x = 1, y = 1, z = 7, k = "boo"}, none = {x = 1, y = 1, z = 7}, floor = {x = 1, y = 1, z = 16, k = "go"},
	far = {x = 70000, y = 1, z = 7, k = "go"}, half = {x = 1.5, y = 1, z = 7, k = "go"}, text = {x = "1", y = 1, z = 7, k = "go"},
	nan = {x = 0 / 0, y = 1, z = 7, k = "go"}}) do
	eq(#say(a, "ping", bad), 0, "refused: " .. name)
end
ChaosBattleground = {matchOf = {[1] = {id = 5, players = {[1] = {team = 1}}}, [2] = {id = 5, players = {[2] = {team = 2}}}}}
eq(to(say(a, "ping", spot)), "1", "in a match only the own team hears it")
clock = clock + S.cfg.ping.burstMs
eq(to(say(c, "ping", spot)), "3", "nor does a mark from outside go in")
ChaosBattleground = nil
clock = clock + S.cfg.ping.burstMs
a.ghost = true
eq(#say(a, "ping", spot), 0, "a ghost marks nothing")
a.ghost = false
say(a, "typing", {on = true})
events.ChaosSignalsLogout.onLogout(a)
eq(S.typingOn[1] == nil and S.marks[1] == nil, true, "a logout leaves nothing behind")

print(string.format("signals_test: %d checks, %d failures", checks, fails))
if fails > 0 then os.exit(1) end
