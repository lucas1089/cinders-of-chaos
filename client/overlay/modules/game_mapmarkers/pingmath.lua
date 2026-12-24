-- Pure rules of the party marks (O1117; no client API), tested by pingmath_test.lua. A mark is {i, n, x, y, z, k} of the server
-- (signals.lua): who, their name, the place, the kind. It stays for P.TTL_MS; a new mark of the same player takes the old
-- one's place, so a party never has more marks than members.
PingMath = {}
local P = PingMath
P.TTL_MS = 7000
P.FADE_MS = 1000          -- the last part of its life it fades
P.RING_MS = 1100          -- one ring runs out from the tile in this time
P.MAX = 30
P.KINDS = { go = { icon = 'ping_go', color = '#ffd84a', sound = 'quest_step' },
            danger = { icon = 'ping_danger', color = '#ff5a4a', sound = 'warn' },
            help = { icon = 'ping_help', color = '#6fc8ff', sound = 'quest_step' } }

local function int(v) return type(v) == 'number' and v == v and v == math.floor(v) and v >= 0 end

-- a server message -> a clean mark, or nil
function P.parse(d)
  if type(d) ~= 'table' or not P.KINDS[d.k] or not int(d.i) or not int(d.x) or not int(d.y) or not int(d.z) or d.z > 15 then return nil end
  return { i = d.i, n = type(d.n) == 'string' and d.n or '?', x = d.x, y = d.y, z = d.z, k = d.k }
end

-- list: the live marks, oldest first
function P.add(list, mark, now)
  for n = #list, 1, -1 do if list[n].i == mark.i then table.remove(list, n) end end
  while #list >= P.MAX do table.remove(list, 1) end
  mark.at = now
  list[#list + 1] = mark
end

function P.prune(list, now)
  for n = #list, 1, -1 do if now - list[n].at >= P.TTL_MS or now < list[n].at then table.remove(list, n) end end
  return #list
end

-- 1 for most of its life, down to 0 at the end
function P.opacity(mark, now)
  return math.max(0, math.min(1, (P.TTL_MS - (now - mark.at)) / P.FADE_MS))
end

-- the ring at `now` -> its size as a share of the full one (0.2 .. 1), its opacity (1 .. 0)
function P.ring(mark, now)
  local u = ((now - mark.at) % P.RING_MS) / P.RING_MS
  return 0.2 + 0.8 * (1 - (1 - u) * (1 - u)), 1 - u
end

-- the icon drops onto its tile in the first moments: pixels above its place
function P.drop(mark, now)
  local u = math.min(1, math.max(0, (now - mark.at) / 220))
  return math.floor(26 * (1 - u) * (1 - u) + 0.5)
end

-- the kind a click asks for: plain go, Ctrl danger, Shift help
function P.kindOf(ctrl, shift)
  return ctrl and 'danger' or shift and 'help' or 'go'
end

-- the tile under the mouse as the character's floor sees it (the map view answers with the floor it shows there)
function P.onFloor(pos, z)
  if not pos or not z then return nil end
  local d = pos.z - z
  return { x = pos.x + d, y = pos.y + d, z = z }
end
