-- Run from the server/ folder: luajit tests/area_hooks_test.lua (and lua5.3; CI runs both)
-- O1171: a monster hit by doTargetCombat gets the onTargetCombat callbacks before the hit, as one the player aims at: once per
-- attacker and monster within the time, for a player and its summon, never for a heal, a player, an ORIGIN_NONE hit or a monster's
-- own hit; the arguments reach the engine untouched, a reload stacks no wrapper; with combatlog.lua on top the meter's event is
-- registered after the bonuses; the bot review does not count these calls.
Chaos = {}
local checks = 0
local function eq(a, b, m)
	checks = checks + 1
	if a ~= b then error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2) end
end

COMBAT_HEALING, COMBAT_FIREDAMAGE, ORIGIN_NONE, ORIGIN_SPELL, EVENT_CALLBACK_ONTARGETCOMBAT = 128, 8, 0, 2, 4
local clock, creatures = 1000, {}
os.mtime = function() return clock end
function Creature(id) return creatures[id] end
local function creature(id, kind, master)
	local c = {id = id, events = {}}
	function c:getId() return self.id end
	function c:isPlayer() return kind == "player" end
	function c:isMonster() return kind == "monster" end
	function c:getMaster() return master end
	function c:registerEvent(n) self.events[#self.events + 1] = n end
	creatures[id] = c
	return c
end
local asked, hits = {}, {}
local answer = function(p, m) asked[#asked + 1] = p:getId() .. ">" .. m:getId(); m:registerEvent("Bonus") return 1 end
EventCallback = setmetatable({}, {__call = function(_, kind, ...) eq(kind, EVENT_CALLBACK_ONTARGETCOMBAT, "the aim event") return answer(...) end})
local function raw(...) hits[#hits + 1] = {n = select("#", ...), ...} return true end
doTargetCombat = raw

dofile("data/scripts/chaos/area_hooks.lua")
local AH = ChaosAreaHooks
local p, rat, bat = creature(1, "player"), creature(2, "monster"), creature(3, "monster")
local wolf, foe = creature(4, "monster", p), creature(5, "player")

eq(doTargetCombat(1, rat, COMBAT_FIREDAMAGE, -5, -9, 7), true, "the engine's answer comes back")
eq(asked[1], "1>2", "asked before the hit")
eq(hits[1].n, 6, "no argument is added: an explicit nil origin would drop the health events")
eq(#rat.events, 1, "the bonus is on the monster")
doTargetCombat(p, 2, COMBAT_FIREDAMAGE, -5, -9, 7, ORIGIN_SPELL, true)
eq(#asked, 1, "not again at once")
eq(hits[2].n, 8, "the optional arguments go on")
doTargetCombat(1, bat, COMBAT_FIREDAMAGE, -5, -9, 7)
eq(#asked, 2, "another monster is asked")
clock = clock + AH.againMs
doTargetCombat(1, rat, COMBAT_FIREDAMAGE, -5, -9, 7)
eq(#asked, 3, "asked again later, for a new piece of gear")
doTargetCombat(wolf, bat, COMBAT_FIREDAMAGE, -5, -9, 7)
eq(asked[4], "4>3", "a summon's hit")

local n = #asked
clock = clock + 10 * AH.againMs
doTargetCombat(1, rat, COMBAT_HEALING, 5, 9, 7)
doTargetCombat(1, rat, COMBAT_FIREDAMAGE, 5, 9, 7)
doTargetCombat(1, foe, COMBAT_FIREDAMAGE, -5, -9, 7)
doTargetCombat(1, rat, COMBAT_FIREDAMAGE, -5, -9, 7, ORIGIN_NONE)
doTargetCombat(0, rat, COMBAT_FIREDAMAGE, -5, -9, 7)
doTargetCombat(rat, bat, COMBAT_FIREDAMAGE, -5, -9, 7)
doTargetCombat(1, 99, COMBAT_FIREDAMAGE, -5, -9, 7)
eq(#asked, n, "a heal, a player, no origin, no attacker, a monster's own hit, a dead target: never asked")

-- a callback that fails is a line in the log, never a lost hit
local real, print_ = answer, print
local lines = 0
print = function() lines = lines + 1 end
answer = function() error("broken") end
local before = #hits
doTargetCombat(1, rat, COMBAT_FIREDAMAGE, -5, -9, 7)
print = print_
eq(#hits, before + 1, "the hit lands") eq(lines, 1, "one line") eq(AH.asking, nil, "the mark is taken off")
-- a callback that hits the monster itself does not ask in a circle
clock = clock + AH.againMs
local deep = 0
answer = function(a, m) deep = deep + 1 eq(AH.asking, true, "marked while it asks") doTargetCombat(a, m, COMBAT_FIREDAMAGE, -1, -1, 0) end
doTargetCombat(1, bat, COMBAT_FIREDAMAGE, -5, -9, 7)
eq(deep, 1, "once") answer = real

-- a reload keeps one wrapper
local wrapped = doTargetCombat
dofile("data/scripts/chaos/area_hooks.lua")
eq(doTargetCombat, wrapped, "no second wrapper") eq(AH.raw, raw, "the engine's own function")
-- the memo stays bounded
AH.memoMax = 10
for i = 100, 160 do creature(i, "monster") doTargetCombat(1, i, COMBAT_FIREDAMAGE, -5, -9, 7) end
eq(AH.memoSize <= 10, true, "the memo starts over")

-- the two files that read the mark or the order
local function text(f) local h = assert(io.open("data/scripts/chaos/" .. f)) local t = h:read("*a") h:close() return t end
local log = text("combatlog.lua")
eq(log:find("ChaosAreaHooks.before(", 1, true) < log:find("\n\t\t\t\twatchMonster(victim)", 1, true), true, "the meter's event goes on after the bonuses")
eq(text("botreview.lua"):find("ChaosAreaHooks.asking", 1, true) ~= nil, true, "the bot review leaves these calls out")
print(string.format("area hooks: %d checks, ok", checks))
