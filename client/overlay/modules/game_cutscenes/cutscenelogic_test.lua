-- luajit cutscenelogic_test.lua && lua5.3 cutscenelogic_test.lua (from anywhere; CI runs it from the repo root)
-- Cutscenes: the server's scene read safely (unknown kinds and bad steps dropped, offsets kept in reach, steps in time
-- order, the length), the due steps by cursor, the camera glide on whole tiles, the fade, the shake that dies down, the
-- facing of a walk, the messages; the opcode held to the server constant and every scene of the server config parsed
-- whole.
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'cutscenelogic.lua')
local L = CutsceneLogic
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end
local function ok(c, what) eq(c and true or false, true, what) end

eq(L.OPCODE, 133, 'opcode')
local root = dir .. '../../../../server/'
local f = io.open(root .. 'data/scripts/chaos/chaos_constants.lua', 'r')
if f then
  local text = f:read('*a'); f:close()
  ok(text:find('ChaosOpcodes.cutscene = 133', 1, true), 'server constant matches')
end

-- the read
eq(L.parse(nil), nil, 'nothing')
eq(L.parse({ steps = 'x' }), nil, 'no steps')
local s = L.parse({ id = 'x', len = 10, skip = 1, steps = {
  { t = 500, k = 'text', text = 'Hi', ms = 1000 },
  { t = 100, k = 'bars', on = 1 },
  { t = 200, k = 'dance' },
  { t = 300, k = 'camera', dx = 40, dy = -40, ms = 400 },
  { t = 300, k = 'say', id = 'a' },
  { t = 400, k = 'actor', id = 'a', look = { type = 35 }, dx = 1, dy = 1, dir = 9 },
  { t = 450, k = 'actor', id = 'b', look = { type = 0 } },
  { t = 460, k = 'effect', fx = 0 },
  'junk',
} })
ok(s ~= nil, 'parsed')
eq(#s.steps, 4, 'bad steps dropped')
eq(s.steps[1].k, 'bars', 'time order 1')
eq(s.steps[2].k, 'camera', 'time order 2')
eq(s.steps[3].k, 'actor', 'time order 3')
eq(s.steps[4].k, 'text', 'time order 4')
eq(s.steps[1].on, true, 'bars on')
eq(s.steps[2].dx, L.MAX_DX, 'dx kept in reach')
eq(s.steps[2].dy, -L.MAX_DY, 'dy kept in reach')
eq(s.steps[3].dir, 3, 'dir kept 0..3')
eq(s.len, 1500, 'length from the steps')
eq(s.skip, true, 'skip')
local long = { steps = {} }
for i = 1, 200 do long.steps[i] = { t = i, k = 'follow' } end
eq(#L.parse(long).steps, L.MAX_STEPS, 'at most MAX_STEPS')
eq(L.parse({ steps = { { t = 999999, k = 'follow' } } }).len, L.MAX_LEN, 'length capped')
local eqT = L.parse({ steps = { { t = 5, k = 'bars', on = 1 }, { t = 5, k = 'follow' }, { t = 5, k = 'bars', on = 0 } } })
eq(eqT.steps[1].on, true, 'equal times keep their order 1')
eq(eqT.steps[3].on, false, 'equal times keep their order 3')

-- the due steps
local due, cur = L.due(s.steps, 1, 50)
eq(#due, 0, 'nothing due yet')
due, cur = L.due(s.steps, cur, 300)
eq(#due, 2, 'two due by 300')
due, cur = L.due(s.steps, cur, 300)
eq(#due, 0, 'not twice')
due, cur = L.due(s.steps, cur, 10000)
eq(#due, 2, 'the rest')
eq(cur, 5, 'cursor at the end')

-- the glide, the fade, the shake
local g = { fx = 0, fy = 0, tx = 4, ty = -2, t0 = 1000, ms = 1000 }
local x, y, done = L.glideAt(g, 1000)
eq(x, 0, 'glide start x'); eq(y, 0, 'glide start y'); eq(done, false, 'not done')
x, y, done = L.glideAt(g, 2000)
eq(x, 4, 'glide end x'); eq(y, -2, 'glide end y'); eq(done, true, 'done')
x = L.glideAt(g, 1500)
eq(x, 2, 'half way')
eq(math.floor(x) == x, true, 'whole tiles')
x, y, done = L.glideAt({ fx = 0, fy = 0, tx = 3, ty = 0, t0 = 0, ms = 0 }, 0)
eq(x, 3, 'a glide of 0 ms jumps')
eq(L.fadeAt(nil, 5), 0, 'no fade: clear')
eq(L.fadeAt({ from = 0, to = 1, t0 = 0, ms = 100 }, 50), 0.5, 'half black')
eq(L.fadeAt({ from = 1, to = 0, t0 = 0, ms = 100 }, 500), 0, 'faded back')
eq(L.fadeAt({ from = 0, to = 1, t0 = 0, ms = 0 }, 0), 1, 'a cut to black')
local sx = L.shakeAt({ t0 = 0, ms = 400, px = 4 }, 0)
eq(math.abs(sx), 4, 'the shake starts at full size')
eq(select(1, L.shakeAt({ t0 = 0, ms = 400, px = 4 }, 400)), 0, 'the shake ends')
ok(math.abs(L.shakeAt({ t0 = 0, ms = 400, px = 4 }, 300)) <= 1, 'the shake dies down')
eq(L.shakeAt({ t0 = 0, ms = 400, px = 4 }, 120), L.shakeAt({ t0 = 0, ms = 400, px = 4 }, 120), 'the same moment, the same shake')

-- facing and positions
eq(L.facing(0, 0, 1, 0), 1, 'east'); eq(L.facing(0, 0, -1, 0), 3, 'west')
eq(L.facing(0, 0, 0, 1), 2, 'south'); eq(L.facing(0, 0, 0, -1), 0, 'north')
eq(L.facing(0, 0, 0, 0, 1), 1, 'standing keeps its facing')
local p = L.posAt({ x = 100, y = 200, z = 7 }, 3, -2)
eq(p.x, 103, 'pos x'); eq(p.y, 198, 'pos y'); eq(p.z, 7, 'pos z')
eq(L.skipMsg().action, 'skip', 'skip message')
eq(L.doneMsg().action, 'done', 'done message')
ok(L.over({ len = 100 }, 100) and not L.over({ len = 100 }, 99), 'over')

-- every scene of the server config parses whole (the server's wire, in both languages)
local okCore = pcall(dofile, root .. 'data/scripts/chaos/cutscene_core.lua')
local okCfg, cfg = pcall(dofile, root .. 'data/scripts/chaos/cutscene_config.lua')
if okCore and okCfg and ChaosCutsceneCore then
  for _, sc in ipairs(cfg.scenes) do
    for _, lang in ipairs({ 'en', 'pt-BR' }) do
      local w = ChaosCutsceneCore.wire(sc, lang)
      local r = L.parse(w)
      eq(#r.steps, #sc.steps, sc.id .. ' ' .. lang .. ': every step read')
      eq(r.len, ChaosCutsceneCore.length(sc), sc.id .. ' ' .. lang .. ': the same length')
    end
  end
  for k in pairs(ChaosCutsceneCore.KINDS) do
    ok(L.KINDS[k], 'the client knows ' .. k)
  end
end

print(string.format('cutscenelogic_test: %d checks, %d failures', checks, fails))
if fails > 0 then os.exit(1) end
