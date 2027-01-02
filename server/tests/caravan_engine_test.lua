-- Run from the server/ folder: luajit tests/caravan_engine_test.lua (or lua5.3; CI runs both)
-- Caravans (O1353) on a mocked engine: the talk with the broker in both languages (data/lib/chaos_caravan.lua, material_broker.lua), a run on
-- foot with the watch of caravan.lua, its pay once and its telemetry, the slower walk given and taken back, every way a cargo ends, the
-- relog and the restart, the ambush (room, protection zone, city, cap, clean-up), the one check of the fast ways, the switch off.
local n = 5000
setmetatable(_G, {__index = function(_, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(_G, k, n); return n end
end})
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

-- ---------------------------------------------------------------- the mocked engine
local clock = 1800000000
os.time = function(t) return t and 0 or clock end
local P = {}
P.__index = P
P.__eq = function(a, b) return a.x == b.x and a.y == b.y and a.z == b.z end
function P.isSightClear() return true end
function P.sendMagicEffect() end
function P.getDistance(a, b) return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y)) end
function Position(x, y, z)
	if type(x) == "table" then x, y, z = x.x, x.y, x.z end
	return setmetatable({x = x, y = y, z = z}, P)
end
local events, globals, players, monsters, later = {}, {}, {}, {}, {}
local function event(store) return function(name)
	local o = {}
	function o:type() end
	function o:interval() end
	function o:register() store[name] = o end
	return o
end end
CreatureEvent, GlobalEvent = event(events), event(globals)
function addEvent(fn, ms, ...) later[#later + 1] = {fn = fn, ms = ms, args = {...}} end
local blocked, zone, inHouse -- blocked(pos) -> no room; zone: a protection zone everywhere
function Tile(pos)
	return {getGround = function() return not (blocked and blocked(pos)) and {} or nil end, getHouse = function() return inHouse end,
		getTopCreature = function() end, hasFlag = function(_, f) return f == TILESTATE_PROTECTIONZONE and zone == true end}
end
Game = {getPlayers = function() return players end, createMonster = function(name, pos)
	local id = 900 + #monsters + 1
	monsters[#monsters + 1] = {id = id, name = name, pos = pos}
	return {getId = function() return id end}
end}
function Monster(id)
	for _, m in ipairs(monsters) do
		if m.id == id and not m.gone then return {remove = function() m.gone = true end} end
	end
end
local function newPlayer(id, level)
	local p = {st = {}, pos = Position(1008, 1005, 7), level = level or 100, bank = 0, speed = 0, said = {}, events = {}}
	function p:getId() return id end
	function p:getGuid() return id + 1000 end
	function p:getName() return "P" .. id end
	function p:getLevel() return self.level end
	function p:getPosition() return self.pos end
	function p:getStorageValue(k) return self.st[k] or -1 end
	function p:setStorageValue(k, v) self.st[k] = v end
	function p:getBankBalance() return self.bank end
	function p:setBankBalance(v) self.bank = v end
	function p:getBaseSpeed() return 1000 end
	function p:changeSpeed(d) self.speed = self.speed + d end
	function p:sendTextMessage(_, text) self.said[#self.said + 1] = text end
	function p:sendCancelMessage(text) self.said[#self.said + 1] = text end
	function p:registerEvent(name) self.events[name] = true end
	function p:isPzLocked() return false end
	function p:hasCondition() return self.fight == true end
	function p:teleportTo(pos) self.pos = Position(pos) return true end
	function p:getGroup() return {getId = function() return 1 end, getAccess = function() return false end} end
	return p
end
function Player(x)
	for _, p in ipairs(players) do
		if p == x or p:getId() == x then return p end
	end
end

dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/i18n_core.lua")
local idx = dofile("tests/lib/caravan_world.lua")
ChaosCampaign = {idx = idx}
local faucets, rep = {}, {}
ChaosTelemetry = {economy = function(_, kind, source, gold) faucets[#faucets + 1] = kind .. ":" .. source .. ":" .. gold end}
ChaosFactions = {gain = function(_, key, amount) rep[#rep + 1] = key .. ":" .. amount end}
dofile("data/scripts/chaos/caravan.lua")
local X, K = ChaosCaravan, ChaosCaravanCore
local cfg = X.config
local M = cfg.messages
check(globals.ChaosCaravanWatch ~= nil and events.ChaosCaravanLogin and events.ChaosCaravanDeath, "the events are registered")

local function last(p) return p.said[#p.said] or "" end
local function tick(p, seconds, pos)
	clock = clock + (seconds or 1)
	if pos then p.pos = Position(pos) end
	globals.ChaosCaravanWatch.onThink()
end
-- walks over the stops of the road, ten tiles a second
local function walk(p, to)
	while p.pos.x ~= to.x or p.pos.y ~= to.y do
		local dx, dy = to.x - p.pos.x, to.y - p.pos.y
		tick(p, 2, Position(p.pos.x + math.max(-10, math.min(10, dx)), p.pos.y + math.max(-10, math.min(10, dy)), 7))
	end
end
local function numberTo(to)
	for i, o in ipairs(K.offers(cfg, idx, 1, X.dayKey())) do
		if o.to == to then return tostring(i), o end
	end
end
local function login(p)
	players = {p}
	events.ChaosCaravanLogin.onLogin(p)
end
local function take(p)
	p.pos = Position(1008, 1005, 7)
	players = {p}
	return X.talk(p, "cargo " .. numberTo(2), false)
end

-- ---------------------------------------------------------------- the talk
local a = newPlayer(1)
login(a)
eq(X.talk(a, "sell me ore", false), nil, "another topic is not ours")
eq(X.talk(a, "1", false), nil, "nor is a number out of nowhere")
local list = X.talk(a, "cargo", false)
eq(#list, 3, "the head line and both offers")
check(list[2]:find("^{1}: a %a+ cargo to Two, [%d,]+ gold, from level 90%.$") ~= nil, "an offer: " .. list[2])
a.st[ChaosI18n.STORAGE] = 1
list = X.talk(a, "carga", false)
check(list[2]:find("^{1}: uma carga .+ para Two, [%d%.]+ de ouro, a partir do nível 90%.$") ~= nil, "in pt-BR: " .. list[2])
a.st[ChaosI18n.STORAGE] = nil
eq(X.talk(a, "9", true)[1], M.number, "no such number")
a.level = 89
eq(take(a)[1], "That road asks for level 90.", "under the level")
a.level = 500
check(X.talk(a, "cargo " .. numberTo(3), true)[1]:find("still closed to you: Doorward", 1, true) ~= nil, "the sealed act on the road")
eq(X.cargo(a), nil, "nothing taken so far")
a.level = 100
a.pos = Position(1500, 1100, 7)
eq(X.talk(a, "cargo", false)[1], M.closed, "a broker outside the cities has none")

-- ---------------------------------------------------------------- a run on foot
local said = take(a)[1]
check(said:find("^The cargo is yours: a %a+ one to Two") ~= nil, "taken: " .. said)
local cargo = X.cargo(a)
check(cargo and cargo.dest == 2 and cargo.pay > 0, "the cargo is on the road")
check(X.talk(a, "cargo 1", true)[1]:find("You already carry", 1, true) ~= nil, "one at a time")
math.randomseed(7)
tick(a)
eq(a.speed, -10 * cargo.size.slow, "the carrier walks slower")
tick(a)
eq(a.speed, -10 * cargo.size.slow, "once, not every second")
eq(X.guideTarget(a).pos.x, 1500, "the guide shows the first passage")
eq(X.guideTarget(a).n, "Caravan: Two", "and the city")
walk(a, {x = 1500, y = 1100})
eq(X.guideTarget(a).pos.x, 1800, "then the next one")
walk(a, {x = 1800, y = 1000})
walk(a, {x = 2008, y = 1005})
check(X.cargo(a) ~= nil, "still carried at the other city")
check(#monsters > 0 and #monsters <= cfg.ambush.most * cfg.ambush.monsters[2], "ambushes came, at most the cap: " .. #monsters)
for _, m in ipairs(monsters) do
	check(K.cityAt(cfg, idx, m.pos) == nil or K.cityAt(cfg, idx, m.pos) ~= nil and m.pos:getDistance(Position(1000, 1000, 7)) > cfg.cityRange - 6,
		"never in a city")
end
said = X.talk(a, "cargo", false)[1]
check(said:find("^Well carried! [%d,]+ gold") ~= nil, "delivered: " .. said)
eq(a.bank, cargo.pay, "the pay is in the bank")
check(X.talk(a, "cargo", false)[1]:find("^Cargo for the road") ~= nil, "a second word pays nothing, it lists")
eq(a.bank, cargo.pay, "paid once")
tick(a)
eq(a.speed, 0, "the speed is back")
eq(#faucets, 1, "counted once")
eq(faucets[1], "faucet:caravan:" .. cargo.pay, "as the faucet caravan")
eq(rep[1], cfg.rep.faction .. ":" .. cfg.rep.amount, "a little reputation")
tick(a)
eq(#faucets, 1, "never again")

-- ---------------------------------------------------------------- the day's limits
a.st[cfg.storage.base + cfg.storage.paid] = cfg.paidPerDay
check(take(a)[1]:find("deliveries of today", 1, true) ~= nil, "the deliveries of a day")
clock = clock + 86400 * 2
check(take(a)[1]:find("^The cargo is yours") ~= nil, "a new day")
eq(X.talk(a, "drop", true)[1], M.dropped, "given up at the broker")
eq(X.cargo(a), nil, "and gone")
eq(X.talk(a, "drop", true)[1], M.none, "nothing left to give up")
for _ = 2, cfg.takenPerDay do take(a) X.talk(a, "drop", true) end
check(take(a)[1]:find("You took %d+ cargos today") ~= nil, "taking and dropping ends too")

-- ---------------------------------------------------------------- what is no walk
local function carrier(id)
	local p = newPlayer(id)
	login(p)
	take(p)
	check(X.cargo(p) ~= nil, "carrier " .. id)
	tick(p)
	return p
end
local b = carrier(2)
tick(b, 1, Position(2008, 1005, 7))
eq(X.cargo(b), nil, "a teleport nobody asked for sends the cargo back")
eq(last(b), M.moved, "and says why")
eq(b.speed, 0, "the speed is back at once")
b = carrier(3)
b.pos = Position(2008, 1005, 7)
eq(X.talk(b, "cargo", false)[1], M.moved, "the broker sees a jump of this very second")
eq(b.bank, 0, "no pay")
b = carrier(4)
X.put(b, "x", 2000) -- as if walked, but far too soon
b.pos = Position(2008, 1005, 7)
eq(X.talk(b, "cargo", false)[1], M.early, "an arrival no walk makes")
check(b.bank == 0 and X.cargo(b) == nil, "sent back without pay")
b = carrier(5)
Chaos.registerInstance("caravantest", {label = "a test", inside = function(p) return p.inside == true end})
b.inside = true
tick(b)
eq(X.cargo(b), nil, "pulled into an instance")

-- ---------------------------------------------------------------- death, relog, restart
b = carrier(6)
events.ChaosCaravanDeath.onDeath(b)
check(X.cargo(b) == nil and b.bank == 0 and last(b) == M.died, "death loses it, no debt")
b = carrier(7)
events.ChaosCaravanLogout.onLogout(b)
players = {}
clock = clock + cfg.graceSec
b.speed = 0 -- a new creature
login(b)
check(X.cargo(b) ~= nil and last(b):find("^You carry a %a+ cargo to Two") ~= nil, "back in time: " .. last(b))
tick(b)
check(b.speed < 0, "slow again after the relog")
events.ChaosCaravanLogout.onLogout(b)
clock = clock + cfg.graceSec + 1
login(b)
check(X.cargo(b) == nil and last(b) == M.away, "away for too long")
b = carrier(8)
events.ChaosCaravanLogout.onLogout(b)
clock = clock + 7200
X.startedAt = clock - 20
login(b)
check(X.cargo(b) ~= nil, "two hours of a server that was down are no absence")
events.ChaosCaravanLogout.onLogout(b)
b.pos = Position(1900, 1000, 7)
login(b)
check(X.cargo(b) == nil and last(b) == M.moved, "woke up somewhere else")

-- ---------------------------------------------------------------- the ambush
b = carrier(9)
b.pos = Position(1300, 1000, 7)
local before = #monsters
zone = true
check(not X.ambush(b, idx) and #monsters == before, "never in a protection zone")
zone = nil
blocked = function(pos) return pos.x ~= 1300 or pos.y > 1000 end -- three tiles only
check(not X.ambush(b, idx) and #monsters == before, "never without room")
blocked = nil
inHouse = {}
check(not X.ambush(b, idx) and #monsters == before, "never in a house")
inHouse = nil
b.pos = Position(1050, 1000, 7)
check(not X.ambush(b, idx) and #monsters == before, "never in a city")
b.pos = Position(1300, 1000, 7)
later = {}
check(X.ambush(b, idx) and last(b) == M.ambush, "on the road it comes")
local came = #monsters - before
check(came >= cfg.ambush.monsters[1] and came <= cfg.ambush.monsters[2], "two or three")
eq(later[1].ms, cfg.ambush.life * 1000, "cleaned up later")
later[1].fn(later[1].args[1])
for i = before + 1, #monsters do check(monsters[i].gone, "monster " .. i .. " is gone") end

-- ---------------------------------------------------------------- the one check of the fast ways
b = newPlayer(10)
login(b)
check(not Chaos.carriesCargo(b) and Chaos.cargoBlock(b) == nil and not Chaos.cargoStep(b, b.pos), "without a cargo every way is open")
take(b)
check(Chaos.carriesCargo(b), "a carrier")
local from = Position(1008, 1006, 7)
check(Chaos.cargoStep(b, from) and b.pos == from and last(b) == M.block, "a tile sends the carrier back")
clock = clock + 1
eq(Chaos.cargoBlock(b), M.block, "a double click is no answer")
clock = clock + cfg.again[2] + 1
eq(Chaos.cargoBlock(b), M.block, "much later it asks again")
b.st[ChaosI18n.STORAGE] = 1
clock = clock + cfg.again[2] + 1
check(Chaos.cargoBlock(b):find("só vai a pé", 1, true) ~= nil, "in pt-BR")
b.st[ChaosI18n.STORAGE] = nil
clock = clock + cfg.again[1]
eq(Chaos.cargoBlock(b), nil, "the second try passes")
check(X.cargo(b) == nil and last(b) == M.dropped, "and leaves the cargo behind")

-- every door of ours asks it: a file that moves players far and is not here needs the check or a reason
local doors = {"areagen", "arena", "ascension_quest", "battleground", "bosslair", "campaign", "chronicle", "descent", "dungeons", "guild_hall",
	"guildboss", "harvest_event", "hideout", "hunt_teleports", "infinitytower_run", "map_mechs", "memorial", "npc_travel", "pinnacle",
	"pocketboss", "pvpzone", "raid", "rift", "shop_services", "siege", "slaughter", "townportal", "trials", "uber", "wandering_paths", "worldboss"}
for _, name in ipairs(doors) do
	local f = io.open("data/scripts/chaos/" .. name .. ".lua", "r")
	local src = f:read("*a")
	f:close()
	check(src:find("Chaos.cargoBlock(", 1, true) or src:find("Chaos.cargoStep(", 1, true) or name == "guildboss"
		and src:find("Chaos.carriesCargo(", 1, true), name .. ".lua asks the caravan check")
end

-- ---------------------------------------------------------------- the switch and a map without the campaign
b = carrier(11)
cfg.enabled = false
eq(X.talk(b, "cargo", false)[1], M.closed, "off: no cargo")
tick(b)
check(X.cargo(b) == nil and last(b) == M.back and b.speed == 0, "off: the cargo goes back, nothing is lost")
cfg.enabled = true
ChaosCampaign.idx, X.idx = nil, false
eq(X.talk(b, "cargo", false)[1], M.closed, "a map without the campaign: no cargo")

print(string.format("caravan_engine_test: %d checks, %d failures", checks, failures))
os.exit(failures == 0 and 0 or 1)
