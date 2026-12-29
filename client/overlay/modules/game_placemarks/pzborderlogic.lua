-- The edge of the protection zone near waypoints and teleports (O1256), the pure part of pzborder.lua
-- (pzborder_test.lua). The server (data/scripts/chaos/pz_border.lua, extended opcode 129, action `pz`) answers squares
-- of 16 x 16 tiles with the tiles where the zone ends. No engine calls. Lua 5.1 / LuaJIT and Lua 5.3.
PzBorderLogic = {}
local L = PzBorderLogic

L.SIZE = 16          -- tiles of a square's side (server ChaosPzBorderCore.SIZE)
L.TICK_MS = 250
L.AHEAD = 6          -- squares are asked for this many tiles before they come into view
L.MAX_ASK = 6        -- squares in one message (server config maxChunks)
L.RETRY_MS = 2500    -- a question with no answer is asked again
L.FRESH_MS = 120000  -- an answer is asked for again after this (a teleport made while the server runs)
L.MAX_SQUARES = 400  -- squares kept in memory
L.LINE = '#c0ffe0ff' -- the line: a pale green, no telegraph's colour (those are danger)
L.FILL = '#8ff0c830' -- a faint band on the zone's side of the line
L.LINE_PX = 4        -- the line's width in screen pixels

local floor = math.floor

local function int(v)
  v = tonumber(v)
  if not v or v ~= v or v ~= floor(v) then return nil end
  return v
end

function L.key(cx, cy, z)
  return cx .. ',' .. cy .. ',' .. z
end

function L.newState()
  return { squares = {}, asked = {}, count = 0 }
end

-- the squares to ask for now: those of the view (range = {left, right, top, bottom}) and a little more, the player's own
-- first; notes the question. nil when nothing is missing
function L.ask(st, pos, range, now)
  local a = L.AHEAD
  local x1, x2 = floor((pos.x - range.left - a) / L.SIZE), floor((pos.x + range.right + a) / L.SIZE)
  local y1, y2 = floor((pos.y - range.top - a) / L.SIZE), floor((pos.y + range.bottom + a) / L.SIZE)
  local mx, my = floor(pos.x / L.SIZE), floor(pos.y / L.SIZE)
  local list = {}
  for cy = y1, y2 do
    for cx = x1, x2 do
      local key = L.key(cx, cy, pos.z)
      local s, t = st.squares[key], st.asked[key]
      if (not s or now - s.at >= L.FRESH_MS) and (not t or now - t >= L.RETRY_MS) then
        list[#list + 1] = { cx, cy, math.abs(cx - mx) + math.abs(cy - my) }
      end
    end
  end
  if #list == 0 then return nil end
  table.sort(list, function(p, q)
    if p[3] ~= q[3] then return p[3] < q[3] end
    if p[2] ~= q[2] then return p[2] < q[2] end
    return p[1] < q[1]
  end)
  local k = {}
  for i = 1, math.min(#list, L.MAX_ASK) do
    k[i] = { list[i][1], list[i][2] }
    st.asked[L.key(list[i][1], list[i][2], pos.z)] = now
  end
  return { action = 'pz', data = { z = pos.z, k = k } }
end

-- the server's answer into the state; a row that does not read is left out
function L.answer(st, data, now)
  if type(data) ~= 'table' or type(data.k) ~= 'table' then return 0 end
  local z, n = int(data.z), 0
  if not z then return 0 end
  for _, r in ipairs(data.k) do
    local cx, cy = type(r) == 'table' and int(r[1]), type(r) == 'table' and int(r[2])
    if cx and cy and type(r[3]) == 'table' then
      local tiles = {}
      for j = 1, #r[3] - 1, 2 do
        local i, mask = int(r[3][j]), int(r[3][j + 1])
        if i and mask and i >= 0 and i < L.SIZE * L.SIZE and mask > 0 and mask < 16 then
          tiles[#tiles + 1] = { x = cx * L.SIZE + i % L.SIZE, y = cy * L.SIZE + floor(i / L.SIZE), mask = mask }
        end
      end
      local key = L.key(cx, cy, z)
      if not st.squares[key] then
        if st.count >= L.MAX_SQUARES then st.squares, st.asked, st.count = {}, {}, 0 end
        st.count = st.count + 1
      end
      st.squares[key] = { at = now, tiles = tiles }
      st.asked[key] = nil
      n = n + 1
    end
  end
  return n
end

-- the edge tiles in view on the player's floor
function L.visible(st, pos, range)
  local out = {}
  local x1, x2, y1, y2 = pos.x - range.left, pos.x + range.right, pos.y - range.top, pos.y + range.bottom
  for cy = floor(y1 / L.SIZE), floor(y2 / L.SIZE) do
    for cx = floor(x1 / L.SIZE), floor(x2 / L.SIZE) do
      local s = st.squares[L.key(cx, cy, pos.z)]
      for _, t in ipairs(s and s.tiles or {}) do
        if t.x >= x1 and t.x <= x2 and t.y >= y1 and t.y <= y2 then out[#out + 1] = t end
      end
    end
  end
  return out
end

-- a mask -> up, right, down, left
function L.sides(mask)
  return mask % 2 >= 1, floor(mask / 2) % 2 >= 1, floor(mask / 4) % 2 >= 1, floor(mask / 8) % 2 >= 1
end

-- a floor widget one tile big and the margins that lay it over its tile (game_telegraph TelegraphLogic.box)
function L.box(spriteSize)
  local spr = spriteSize or 32
  local m = floor(spr * -0.5 + 0.5)
  return spr, m, m
end

-- the line's width in map pixels, so that it measures about LINE_PX on the screen
function L.lineWidth(tilePx, spriteSize)
  if type(tilePx) ~= 'number' or tilePx ~= tilePx or tilePx <= 0 then return 2 end
  return math.max(1, math.min(3, floor(L.LINE_PX * (spriteSize or 32) / tilePx + 0.5)))
end

return L
