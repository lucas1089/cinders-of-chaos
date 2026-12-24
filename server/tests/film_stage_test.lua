-- The stage of the teaser films (O1114, TEST ONLY): server/tools/film_stage.lua on a mocked engine. Run from server/: luajit tests/film_stage_test.lua
local checks, fails = 0, 0
local function eq(a, b, what)
	checks = checks + 1
	if a ~= b then
		fails = fails + 1
		print("FAIL " .. what .. ": got " .. tostring(a) .. ", wanted " .. tostring(b))
	end
end
local real = print
local lines = {}
print = function(...) lines[#lines + 1] = table.concat({...}, " ") end

local talk
function TalkAction() return {separator = function() end, register = function(self) talk = self end} end
local login
function CreatureEvent() return {type = function() end, register = function(self) login = self end} end
local P = {}
P.__index = P
function Position(x, y, z) return setmetatable({x = x, y = y, z = z}, P) end
local on, events = {}, {}
local clock = 0
function addEvent(f, ms, ...) events[#events + 1] = {f, {...}, clock + ms} end
local function tick(ms) -- everything due in the next ms
	local to = clock + ms
	while true do
		local n
		for i, e in ipairs(events) do if e[3] <= to and (not n or e[3] < events[n][3]) then n = i end end
		if not n then break end
		local e = table.remove(events, n)
		clock = e[3]
		e[1]((unpack or table.unpack)(e[2]))
	end
	clock = to
end
function Tile(p)
	return {getGround = function() return {} end, hasFlag = function() return false end, getItems = function() return {} end,
		getTopCreature = function() return on[p.x .. "," .. p.y] end}
end
Game = {getSpectators = function() local out = {} for _, m in pairs(on) do out[#out + 1] = m end return out end}
function Game.createMonster(name, p)
	local key = p.x .. "," .. p.y
	on[key] = {isMonster = function() return true end, getMaster = function() end, setTarget = function() end, getName = function() return name end, remove = function() on[key] = nil end}
	return on[key]
end
local rows = {{100, 0.18}}
Chaos = {classes = {guard = {byVocation = {[3] = rows}}}}
ChaosCampaign = {idx = {zones = {{id = "bosque_afundado", start = {x = 100, y = 100, z = 7}}}}}

local function character(name, storage, staff)
	local c = {hp = 1000, said = {}}
	function c:getStorageValue() return storage end
	function c:getName() return name end
	function c:getGroup() return {getAccess = function() return staff end} end
	function c:sendTextMessage(_, t) self.said[#self.said + 1] = t end
	function c:teleportTo(p) self.at = p end
	function c:getHealth() return self.hp end
	function c:getMaxHealth() return 1000 end
	function c:getMaxMana() return 500 end
	function c:addHealth() self.hp = 1000 end
	function c:addMana() end
	c.xp = 9000
	function c:getExperience() return self.xp end
	function c:addExperience(n) self.xp = self.xp + n end
	function c:getOutfit() return {lookType = 128} end
	function c:setOutfit(o) self.look = o.lookType end
	function c:getPosition() return self.at end
	function c:getLevel() return 500 end
	function c:getSlotItem(slot) return slot < 4 and {} or nil end
	c.dist, c.ml, c.tries, c.spent = 130, 25, 0, 0
	function c:getSkillLevel() return self.dist end
	function c:getEffectiveSkillLevel() return self.dist + 5 end
	function c:getMagicLevel() return self.ml end
	function c:getBaseMagicLevel() return self.ml end
	function c:getVocation() return {getRequiredSkillTries = function() return 1000 end, getRequiredManaSpent = function() return 1000 end} end
	-- the server's rate multiplies what is added
	function c:addSkillTries(_, n) self.tries = self.tries + n * 5 if self.tries >= 1000 then self.dist, self.tries = self.dist + 1, 0 end end
	function c:addManaSpent(n) self.spent = self.spent + n * 5 if self.spent >= 1000 then self.ml, self.spent = self.ml + 1, 0 end end
	function c:remove() self.gone = true end
	return c
end
dofile("tools/film_stage.lua")
local function say(c, t) return talk.onSay(c, "!film", t) end

local other = character("Somebody", -1, false)
eq(say(other, "ranger before"), true, "a player's line is a normal line")
eq(Chaos.classes.guard.byVocation[3], rows, "a player changes nothing")
eq(say(character("Aka", 1, false), "ranger before"), true, "the storage alone is not a tester")

local t = character("Tester Aka", 1, false)
function Player() return t end
t.getTown = function() return {getTemplePosition = function() return "temple" end} end
login.onLogin(t)
eq(t.at, "temple", "the tester waits in its temple, not at a hunt")
other.at = nil
login.onLogin(other)
eq(other.at, nil, "a player stays where they were")
eq(say(t, "ranger before"), false, "the tester's line is heard")
eq(Chaos.classes.guard.byVocation[3][1][2], 0, "the before take has no guard")
local first = t.at
say(t, "fight")
local function pack() local k = {} for key in pairs(on) do k[#k + 1] = key end table.sort(k) return table.concat(k, " ") end
local before = pack()
eq(#before > 0, true, "the pack is there")
t.hp = 400
tick(250)
t.hp = 0
tick(6000)
eq(#events, 0, "the samples end with the death")
local last, n = "", 0
for _, l in ipairs(lines) do if l:find("report:", 1, true) then last, n = l, n + 1 end end
eq(n, 1, "one report, at the death")
say(t, "report")
eq(last:find("lost 1000", 1, true) ~= nil and last:find("died at 0.5 s", 1, true) ~= nil, true, "the report has the damage and the death: " .. last)
eq(pack(), "", "the pack is gone after the report")

t.xp, t.dist, t.ml = 8000, 128, 24
say(t, "ranger after")
eq(t.xp, 9000, "a death costs the next take nothing")
eq(t.dist .. " " .. t.ml, "130 25", "nor a skill or magic level")
eq(lines[#lines]:find("distance 135 (own 130), magic 25 (own 25), 3 pieces worn", 1, true) ~= nil, true, "the log names the strength: " .. lines[#lines])
eq(Chaos.classes.guard.byVocation[3], rows, "the after take has the value of the commit")
eq(t.at.x == first.x and t.at.y == first.y, true, "the same place in both takes")
eq(t.hp, 1000, "full health")
say(t, "fight")
eq(pack(), before, "the same pack on the same tiles in both takes")
say(t, "report")
say(t, "fight 2")
eq(select(2, pack():gsub("%S+", "")), 2, "a pack of the asked size")
say(t, "report")

local function lives(side) -- a take that ends alive; the size of its pack
	say(t, "ranger " .. side)
	say(t, "fight")
	local n = select(2, pack():gsub("%S+", ""))
	say(t, "report")
	return n
end
eq(lives("after") .. lives("before") .. lives("before") .. lives("before"), "3333", "three before takes meet the first pack")
eq(lives("before") .. lives("after"), "44", "then it is one bigger, for the after take too")
for _ = 1, 20 do lives("before") end
eq(lives("before"), 6, "six at most")

say(t, "leave")
eq(t.gone, nil, "the character leaves after the client")
tick(3000)
eq(t.gone, true, "and is out of the world")

print = real
print(("film_stage_test: %d checks, %d failures"):format(checks, fails))
os.exit(fails == 0 and 0 or 1)
