-- run from server/: luajit tests/forge_fx_test.lua (O1078: the door of the Forge's effects and projectiles)
local n, bad = 0, 0
local function ok(c, what) n = n + 1 if not c then bad = bad + 1 print("FAIL " .. what) end end
local real = dofile
local sent = {}
local P = {}
P.__index = P
function Position(x, y, z) return setmetatable({x = x, y = y, z = z}, P) end
function P:sendMagicEffect(id, who) sent[#sent + 1] = {self.x, self.y, self.z, id, who} end
function P:sendDistanceEffect(to, id) sent[#sent + 1] = {self.x, self.y, to.x, to.y, id} end

local I = real("data/lib/chaos_forge_fx_ids.lua") or ChaosForgeFxIds
ok(type(ChaosForgeFxIds.effects) == "table" and type(ChaosForgeFxIds.missiles) == "table", "the generated table")
for key, r in pairs(ChaosForgeFxIds.effects) do ok(r.pair >= 123 and (r.dirs == 1 or r.dirs == 4 or r.dirs == 8), key) end

dofile = function() error("no file is read in this test") end
local C = real("data/lib/chaos_forge_fx.lua")
ok(C.parsePair("a = 1\nchaosClientPair = 124 -- x") == 124 and C.parsePair("-- chaosClientPair = 9") == nil and C.parsePair(nil) == nil, "the recorded pair")
ChaosForgeFxIds = {effects = {ring = {id = 500, dirs = 1, dx = 1, dy = 1, ms = 300, el = "fire", pair = 123}, wave = {id = 510, dirs = 8, dx = 0, dy = 0, ms = 300, el = "ice", pair = 124}, cut = {id = 520, dirs = 4, dx = 0, dy = 0, ms = 1, el = "any", pair = 123}},
	missiles = {bolt = {id = 447, dx = 1, dy = 0, el = "fire", pair = 123}}}
C.pair = 122
ok(C.effect("ring") == nil and C.at({x = 1, y = 1, z = 7}, "ring") == false and C.shoot({x = 1, y = 1, z = 7}, {x = 2, y = 1, z = 7}, "bolt") == false and #sent == 0, "an older client gets nothing")
C.pair = 123
ok(C.effect("wave") == nil, "each row waits for its own pair")
ok(C.at({x = 10, y = 20, z = 7}, "ring") and sent[1][1] == 11 and sent[1][2] == 21 and sent[1][4] == 500, "at its send offset")
C.at({x = 10, y = 20, z = 7}, "ring", nil, "me")
ok(sent[2][5] == "me", "to one player")
C.pair = 124
ok(C.effect("wave", "n") == 510 and C.effect("wave", "nw") == 517 and C.effect("wave") == 514, "eight headings, south without one")
ok(C.effect("cut", "ne") == 521 and C.effect("cut", "w") == 523 and C.effect("cut") == 522, "four headings take the diagonals")
ok(C.effect("none") == nil and C.effect(nil) == nil, "unknown")
local o = {x = 0, y = 0}
for _, t in ipairs({{0, 0, "s"}, {0, -3, "n"}, {5, 1, "e"}, {3, 3, "se"}, {-3, 2, "sw"}, {-1, 0, "w"}, {2, -3, "ne"}, {-2, -2, "nw"}, {1, 5, "s"}}) do ok(C.dir(o, {x = t[1], y = t[2]}) == t[3], t[1] .. "," .. t[2]) end
ChaosWideMissiles = {id = function(id) return id end}
C.shoot({x = 1, y = 1, z = 7}, {x = 5, y = 1, z = 7}, "bolt")
ok(sent[3][1] == 2 and sent[3][3] == 6 and sent[3][5] == 447, "the projectile at its offset")
ChaosWideMissiles = {id = function() return 4 end}
C.shoot({x = 1, y = 1, z = 7}, {x = 5, y = 1, z = 7}, "bolt")
ok(sent[4][1] == 1 and sent[4][5] == 4, "the fallback between the plain squares")
print(("forge_fx_test: %d checks, %d failures"):format(n, bad))
os.exit(bad == 0 and 0 or 1)
