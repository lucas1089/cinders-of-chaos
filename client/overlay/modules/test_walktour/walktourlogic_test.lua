-- run from the repository root: luajit client/overlay/modules/test_walktour/walktourlogic_test.lua
dofile('client/overlay/modules/test_walktour/walktourlogic.lua')
local L = ChaosWalkTourLogic
local n, bad = 0, 0
local function check(c, what) n = n + 1; if not c then bad = bad + 1; print('FAIL ' .. what) end end
local function env(t) return function(k) return t[k] end end

local full = {CHAOS_WALKTOUR = '1', CHAOS_LIVE_ACCOUNT = 'a1', CHAOS_LIVE_PASSWORD = 'p', CHAOS_WALKTOUR_PORT = '4000'}
local cfg = L.parseEnv(env(full))
check(cfg and cfg.port == 4000 and #cfg.nets == #L.NETS and #cfg.speeds == #L.SPEEDS and cfg.seed == 1, 'armed, everything by default')
local _, why = L.parseEnv(env({CHAOS_LIVE_ACCOUNT = 'a1', CHAOS_LIVE_PASSWORD = 'p', CHAOS_WALKTOUR_PORT = '1'}))
check(why == 'off', 'no switch: off, whatever else is set')
full.CHAOS_WALKTOUR_PORT = nil
check(L.parseEnv(env(full)) == nil, 'no delay line, no tour')
check(L.parseEnv(nil) == nil, 'no getenv: off')

local plan = L.plan({nets = {'br'}, speeds = {220, 900}, legs = 'lane,pack'})
check(#plan == 4 and plan[1].leg.name == 'lane' and plan[4].speed == 900 and plan[4].leg.name == 'pack', 'the plan: nets, speeds, named legs')
check(#L.plan({nets = L.NETS, speeds = L.SPEEDS}) == #L.NETS * #L.SPEEDS * #L.LEGS, 'the whole plan')

local a, b, seen = L.random(5), L.random(5), {}
for i = 1, 200 do
  local x = a(8)
  check(x == b(8) and x >= 1 and x <= 8, 'the same walk for a seed, inside 1..n')
  seen[x] = true
end
check(#L.KEYS == 8 and seen[1] and seen[8], 'all eight directions come up')

local s = L.parseCheck('[walk] check 7 903,902,7 268435457=904,905,7 268435458=901,900,7')
check(s and s.n == 7 and s.pos.y == 902 and s.others[268435458].x == 901, 'the answer of the server')
check(L.parseCheck('[walk] pack 3') == nil and L.parseCheck(nil) == nil, 'another text is no answer')
local function here() return {pos = {x = 903, y = 902, z = 7}, centre = {x = 903, y = 902, z = 7}, onTile = true, copies = 1, walking = false,
  others = {[268435457] = {x = 904, y = 905, z = 7}, [268435458] = {x = 901, y = 900, z = 7}}} end
check(#L.compare(s, here()) == 0, 'the same places: no fault')
local c = here(); c.pos = {x = 903, y = 903, z = 7}
check(#L.compare(s, c) == 1, 'a character one tile off is a fault')
c = here(); c.pos.z = 8
check(#L.compare(s, c) == 1, 'a character on another floor is a fault')
c = here(); c.centre.x = 900
check(#L.compare(s, c) == 1, 'a map centre behind is a fault')
c = here(); c.copies = 2
check(#L.compare(s, c) == 1, 'a character left behind on a second tile is a fault')
c = here(); c.onTile = false; c.walking = true
check(#L.compare(s, c) == 2, 'off its tile, still walking')
c = here(); c.others[268435457] = nil; c.others[268435458].x = 902
check(#L.compare(s, c) == 2, 'a lost monster and a misplaced one')

-- outside tour lines, the module of a player's client stays silent
local lines = {}
g_logger = {info = function(t) lines[#lines + 1] = t end}
local getenv = os.getenv
os.getenv = function() return nil end
dofile('client/overlay/modules/test_walktour/walktour.lua')
ChaosWalkTour.init()
ChaosWalkTour.terminate()
os.getenv = getenv
check(#lines == 0, 'without the variable the module does nothing')

print(('walktourlogic_test: %d checks, %d failed'):format(n, bad))
if bad > 0 then os.exit(1) end
