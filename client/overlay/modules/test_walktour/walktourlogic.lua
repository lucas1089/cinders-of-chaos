-- walktourlogic.lua: the pure part of the test-only walk tour (test_walktour, tools/ci/walk_tour.py, O1133): which
-- environment arms it, the plan of walks, a seeded random, the reading of the server's answer and the comparison.
-- No engine calls.
ChaosWalkTourLogic = {}
local L = ChaosWalkTourLogic

L.ENV_ON = 'CHAOS_WALKTOUR'
L.WINDOW = {width = 1280, height = 720}
L.NETS = {'none', 'br', 'far', 'bad'}  -- the connections of tools/ci/walk_tour.py NETS, same names
L.SPEEDS = {220, 450, 900}             -- a new character, a middle one, a fast one with haste
L.SETTLE_MS = 1700                     -- from the last key to the check, over the longest delay of NETS there and back
L.ANSWER_MS = 8000                     -- a check with no answer in this time is a failure
L.STEP_SLACK = 1.5                     -- a held key that stands longer than this many steps counts as a stop

-- the legs of one round: how the character is moved, for how long between two checks, how many checks
L.LEGS = {
  {name = 'lane', kind = 'lane', checks = 4, ms = 3000, from = {2, 2, 0}},
  {name = 'diagonal', kind = 'diagonal', checks = 4, ms = 1500, from = {10, 10, 0}},
  {name = 'zigzag', kind = 'keys', checks = 8, ms = 4500, from = {20, 10, 0}},
  {name = 'path', kind = 'path', checks = 6, ms = 4500, from = {20, 14, 0}},
  {name = 'stairs', kind = 'stairs', checks = 6, ms = 4500, from = {40, 11, 0}},
  {name = 'pack', kind = 'keys', checks = 8, ms = 4500, from = {20, 14, 0}, pack = 16},
  {name = 'shove', kind = 'keys', checks = 8, ms = 4500, from = {22, 12, 0}, pack = 6, shove = true},
}

function L.parseEnv(getenv)
  if type(getenv) ~= 'function' then return nil, 'no environment' end
  local function get(name)
    local ok, v = pcall(getenv, name)
    if ok and type(v) == 'string' and v ~= '' then return v end
    return nil
  end
  if get(L.ENV_ON) ~= '1' then return nil, 'off' end
  local account, password = get('CHAOS_LIVE_ACCOUNT'), get('CHAOS_LIVE_PASSWORD')
  if not account or not password then return nil, 'the environment names no account and password' end
  local port = tonumber(get('CHAOS_WALKTOUR_PORT'))
  if not port then return nil, 'the environment names no CHAOS_WALKTOUR_PORT' end
  return {account = account, password = password, character = get('CHAOS_LIVE_CHARACTER'), port = port,
    nets = L.pick(get('CHAOS_WALKTOUR_NETS'), L.NETS), legs = get('CHAOS_WALKTOUR_LEGS'),
    speeds = L.pick(get('CHAOS_WALKTOUR_SPEEDS'), L.SPEEDS), seed = tonumber(get('CHAOS_WALKTOUR_SEED')) or 1}
end

-- the entries of all named in the comma list text, in the order of all; every entry without a list
function L.pick(text, all)
  if not text then return all end
  local want, out = {}, {}
  for w in text:gmatch('[^,]+') do want[w] = true end
  for _, v in ipairs(all) do
    if want[tostring(v)] then out[#out + 1] = v end
  end
  return out
end

-- every round of the tour: {net, speed, leg}
function L.plan(cfg)
  local names = {}
  for i, leg in ipairs(L.LEGS) do names[i] = leg.name end
  local wanted = {}
  for _, n in ipairs(L.pick(cfg.legs, names)) do wanted[n] = true end
  local out = {}
  for _, net in ipairs(cfg.nets) do
    for _, speed in ipairs(cfg.speeds) do
      for _, leg in ipairs(L.LEGS) do
        if wanted[leg.name] then out[#out + 1] = {net = net, speed = speed, leg = leg} end
      end
    end
  end
  return out
end

-- a small random of its own, so a seed walks the same way in every Lua: next(n) gives 1..n
function L.random(seed)
  local s = (math.floor(seed) * 7919 + 17) % 2147483647
  return function(n)
    s = (s * 48271) % 2147483647
    return s % n + 1
  end
end

-- the direction keys of one move: one key, or two for a diagonal
L.KEYS = {{'Up'}, {'Right'}, {'Down'}, {'Left'}, {'Up', 'Right'}, {'Down', 'Right'}, {'Down', 'Left'}, {'Up', 'Left'}}

-- "[walk] check 7 903,902,7 268435457=904,905,7": the number, the character's place, the monsters by id; nil for another text
function L.parseCheck(text)
  local n, x, y, z, rest = tostring(text):match('^%[walk%] check (%d+) (%d+),(%d+),(%d+)(.*)$')
  if not n then return nil end
  local others = {}
  for id, a, b, c in rest:gmatch(' (%d+)=(%d+),(%d+),(%d+)') do
    others[tonumber(id)] = {x = tonumber(a), y = tonumber(b), z = tonumber(c)}
  end
  return {n = tonumber(n), pos = {x = tonumber(x), y = tonumber(y), z = tonumber(z)}, others = others}
end

function L.same(a, b)
  return a ~= nil and b ~= nil and a.x == b.x and a.y == b.y and a.z == b.z
end

function L.str(p)
  return p and ('%d,%d,%d'):format(p.x, p.y, p.z) or 'nowhere'
end

-- what a walk did: single steps and floor changes seen while a key was down (a clicked walk: after the click, no key down).
-- A jump of more than one tile is the stage's teleport and no step.
function L.walkStart(pos)
  return {start = pos, last = pos, steps = 0, floors = 0, on = false}
end

function L.walkSwitch(w, pos, on)
  w.on, w.last = on, pos
end

function L.walkSee(w, pos)
  if not w.on or L.same(w.last, pos) then return end
  local dz = math.abs(pos.z - w.last.z)
  if math.max(math.abs(pos.x - w.last.x), math.abs(pos.y - w.last.y)) <= 1 + dz and dz <= 1 then
    w.steps, w.floors = w.steps + 1, w.floors + dz
  end
  w.last = pos
end

-- the log line of a walk; `at` is the server's place at the check, so a step only the client drew does not count
function L.walkLine(label, w, at)
  return ('walked %s steps %d floors %d server %s'):format(label, w and w.steps or 0, w and w.floors or 0,
    w and not L.same(w.start, at) and 'moved' or 'still')
end

-- the faults of one check. server = parseCheck's table; client = {pos, centre, onTile, copies, walking, others = {id -> pos}}
function L.compare(server, client)
  local out = {}
  if not L.same(server.pos, client.pos) then
    out[#out + 1] = ('own character at %s, the server has %s'):format(L.str(client.pos), L.str(server.pos))
  end
  if not L.same(server.pos, client.centre) then
    out[#out + 1] = ('map centre at %s, the server has %s'):format(L.str(client.centre), L.str(server.pos))
  end
  if not client.onTile then out[#out + 1] = 'own character is not on its tile' end
  if client.copies ~= 1 then out[#out + 1] = ('own character is on %d tiles'):format(client.copies) end
  if client.walking then out[#out + 1] = 'own character still walks' end
  local ids = {}
  for id in pairs(server.others) do ids[#ids + 1] = id end
  table.sort(ids)
  for _, id in ipairs(ids) do
    if not L.same(server.others[id], client.others[id]) then
      out[#out + 1] = ('monster %d at %s, the server has %s'):format(id, L.str(client.others[id]), L.str(server.others[id]))
    end
  end
  return out
end
