-- run from the repository root: luajit client/overlay/modules/test_forgeplay/forgeplaylogic_test.lua
dofile('client/overlay/modules/test_forgeplay/forgeplaylogic.lua')
local L = ChaosForgePlayLogic
local n, bad = 0, 0
local function check(c, what) n = n + 1; if not c then bad = bad + 1; print('FAIL ' .. what) end end
local function env(t) return function(k) return t[k] end end
local full = {CHAOS_FORGE_PLAY = '1', CHAOS_LIVE_ACCOUNT = 'forja', CHAOS_LIVE_PASSWORD = 'p', CHAOS_LIVE_CHARACTER = 'Forja Teste'}
local c = L.parseEnv(env(full))
check(c and c.account == 'forja' and c.character == 'Forja Teste', 'armed')
for _, k in ipairs({'CHAOS_LIVE_ACCOUNT', 'CHAOS_LIVE_PASSWORD', 'CHAOS_LIVE_CHARACTER'}) do
  local t = {}
  for a, b in pairs(full) do t[a] = b end
  t[k] = nil
  local r, why = L.parseEnv(env(t))
  check(r == nil and why ~= 'off', 'incomplete without ' .. k)
end
for _, v in ipairs({'0', 'yes', ''}) do
  local r, why = L.parseEnv(env({CHAOS_FORGE_PLAY = v, CHAOS_LIVE_ACCOUNT = 'a', CHAOS_LIVE_PASSWORD = 'b', CHAOS_LIVE_CHARACTER = 'c'}))
  check(r == nil and why == 'off', 'only 1 arms it')
end
check(L.parseEnv(nil) == nil and L.parseEnv(function() error('x') end) == nil, 'no getenv or one that throws')
check(L.localHost('127.0.0.1') and L.localHost('localhost') and L.localHost('127.0.5.9'), 'this computer')
check(not L.localHost('play.example.org') and not L.localHost('127.0.0.1.example.org') and not L.localHost('10.0.0.1') and not L.localHost(nil), 'never another machine')
check(L.pickCharacter({'A', 'forja teste'}, 'Forja Teste') == 2, 'by name, any case')
check(L.pickCharacter({'A'}, 'Forja Teste') == nil and L.pickCharacter(nil, 'x') == nil, 'never another character')
print(('forgeplaylogic_test: %d checks, %d failures'):format(n, bad))
os.exit(bad == 0 and 0 or 1)
