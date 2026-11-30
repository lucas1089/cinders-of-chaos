-- game_hdfx, the decisions without client API (tested by hdfx_logic_test.lua).
-- The files come from client/tools/sprites/gen_hd_fx.py build (client/overlay/data/hdfx):
--   index.txt  chaos-hdfx 1, then `key NAME FILE COLS ROWS FRAMES FPS CELL LOOP` (LOOP 0 or 1)
--   map.txt    chaos-hdfx-map 1, then `e|m ID KEY SCALE DURATION_MS OFFSET_X OFFSET_Y ADD` (e effect, m missile; ADD 0 or 1)
HdFxLogic = {}
local L = HdFxLogic

L.DIR = '/data/hdfx'
L.OPTION = 'hdEffects'
L.KIND = { e = 0, m = 1 }

-- the settings value as a switch: off unless true (the default is off)
function L.isOn(value)
  return value == true
end

local function words(line)
  local out = {}
  for w in line:gmatch('%S+') do out[#out + 1] = w end
  return out
end

local function lines(text)
  local out = {}
  for line in (text or ''):gmatch('[^\n]+') do
    line = line:gsub('\r$', '')
    if line ~= '' and line:sub(1, 1) ~= '#' then out[#out + 1] = line end
  end
  return out
end

local function int(s)
  if not s or not s:match('^%-?%d+$') then return nil end
  return tonumber(s)
end

-- index.txt -> { [name] = {file, cols, rows, frames, fps, cell, loop} }, or nil and why
function L.parseIndex(text)
  local ls = lines(text)
  if ls[1] ~= 'chaos-hdfx 1' then return nil, 'not a chaos-hdfx 1 index' end
  local keys = {}
  for i = 2, #ls do
    local w = words(ls[i])
    local cols, rows, frames, fps, cell = int(w[4]), int(w[5]), int(w[6]), int(w[7]), int(w[8])
    if #w ~= 9 or w[1] ~= 'key' or not w[2]:match('^[a-z0-9_]+$') or not w[3]:match('^[%w_%-]+%.png$') or not cols or
        not rows or not frames or not fps or not cell or (w[9] ~= '0' and w[9] ~= '1') then
      return nil, 'bad index line ' .. i
    end
    keys[w[2]] = { file = L.DIR .. '/' .. w[3], cols = cols, rows = rows, frames = frames, fps = fps, cell = cell,
                   loop = w[9] == '1' }
  end
  return keys
end

-- map.txt -> list of {kind, id, key, scale, duration, offX, offY, add}, or nil and why; a row of a key the index lacks makes
-- the file bad
function L.parseMap(text, keys)
  local ls = lines(text)
  if ls[1] ~= 'chaos-hdfx-map 1' then return nil, 'not a chaos-hdfx-map 1 file' end
  local rows = {}
  for i = 2, #ls do
    local w = words(ls[i])
    local id, dur, ox, oy = int(w[2]), int(w[5]), int(w[6]), int(w[7])
    local scale = w[4] and w[4]:match('^%d+%.?%d*$') and tonumber(w[4]) or nil
    if #w ~= 8 or not L.KIND[w[1]] or not id or not scale or not dur or not ox or not oy or (w[8] ~= '0' and w[8] ~= '1') then
      return nil, 'bad map line ' .. i
    end
    if keys and not keys[w[3]] then return nil, 'map line ' .. i .. ' names a key the index lacks: ' .. w[3] end
    rows[#rows + 1] = { kind = L.KIND[w[1]], id = id, key = w[3], scale = scale, duration = dur, offX = ox, offY = oy,
                        add = w[8] == '1' }
  end
  return rows
end

-- hands keys and rows to the engine (api: setHdEffectKey, setHdEffect, clearHdEffects); returns the keys and rows it took
function L.register(api, keys, rows)
  api.clearHdEffects()
  local nk, nr = 0, 0
  local names = {}
  for name in pairs(keys) do names[#names + 1] = name end
  table.sort(names)
  for _, name in ipairs(names) do
    local k = keys[name]
    if api.setHdEffectKey(name, k.file, k.cols, k.rows, k.frames, k.fps, k.cell, k.loop) then nk = nk + 1 end
  end
  for _, r in ipairs(rows) do
    if api.setHdEffect(r.kind, r.id, r.key, r.scale, r.offX, r.offY, r.add, r.duration) then nr = nr + 1 end
  end
  return nk, nr
end

-- what to tell the log after the load
function L.summary(nk, nr, enabled)
  if not nr or nr <= 0 then return 'no HD effects found' end
  return 'HD effects: ' .. tostring(nr) .. ' effects and missiles, ' .. tostring(nk) .. ' sheets, ' .. (enabled and 'on' or 'off')
end
