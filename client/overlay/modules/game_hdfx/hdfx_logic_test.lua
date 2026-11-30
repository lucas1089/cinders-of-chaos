-- run from the repo root: luajit client/overlay/modules/game_hdfx/hdfx_logic_test.lua (and lua5.3)
dofile('client/overlay/modules/game_hdfx/hdfx_logic.lua')
local L = HdFxLogic

assert(L.DIR == '/data/hdfx', 'the folder the sheets ship in')
assert(L.OPTION == 'hdEffects', 'the option the settings dataset names')

-- off unless true
assert(L.isOn(true) == true, 'true is on')
assert(L.isOn(nil) == false, 'no value is off (the default)')
assert(L.isOn(false) == false, 'false is off')
assert(L.isOn(1) == false, 'only true turns it on')

-- index
local keys = assert(L.parseIndex('chaos-hdfx 1\r\n# a comment\nkey fire_burst fire_burst.png 8 4 32 15 64 0\nkey orb orb.png 8 4 32 15 128 1\n'))
assert(keys.fire_burst.file == '/data/hdfx/fire_burst.png' and keys.fire_burst.cell == 64 and keys.fire_burst.loop == false, 'a key')
assert(keys.orb.loop == true and keys.orb.cell == 128, 'a loop key')
assert(L.parseIndex('chaos-hdfx 2\n') == nil, 'another version')
assert(L.parseIndex(nil) == nil, 'no file')
assert(L.parseIndex('chaos-hdfx 1\nkey x ../x.png 8 4 32 15 64 0\n') == nil, 'a file outside the folder')
assert(L.parseIndex('chaos-hdfx 1\nkey x x.png 8 4 32 15 64 2\n') == nil, 'loop 0 or 1')

-- map
local rows = assert(L.parseMap('chaos-hdfx-map 1\ne 5 fire_burst 2.5 747 -6 -6 1\nm 3 orb 1 0 0 0 1\n', keys))
assert(#rows == 2, 'two rows')
assert(rows[1].kind == 0 and rows[1].id == 5 and rows[1].scale == 2.5 and rows[1].offX == -6 and rows[1].add == true, 'an effect row')
assert(rows[2].kind == 1 and rows[2].duration == 0, 'a missile row')
assert(L.parseMap('chaos-hdfx-map 1\ne 5 nope 2 747 0 0 1\n', keys) == nil, 'a key the index lacks')
assert(L.parseMap('chaos-hdfx-map 1\nx 5 orb 2 747 0 0 1\n', keys) == nil, 'an unknown kind')
assert(L.parseMap('chaos-hdfx-map 1\ne 5 orb 2.5.1 747 0 0 1\n', keys) == nil, 'a bad scale')

-- register on a fake engine: keys first (sorted), then the rows; a refused row is not counted
local calls = {}
local api = {
  clearHdEffects = function() calls[#calls + 1] = 'clear' end,
  setHdEffectKey = function(name, file, cols, rows_, frames, fps, cell, loop)
    calls[#calls + 1] = 'key ' .. name .. ' ' .. file .. ' ' .. cell .. ' ' .. tostring(loop)
    return true
  end,
  setHdEffect = function(kind, id, key, scale, offX, offY, add, dur)
    calls[#calls + 1] = 'row ' .. kind .. ' ' .. id .. ' ' .. key
    return id ~= 3
  end,
}
local nk, nr = L.register(api, keys, rows)
assert(nk == 2 and nr == 1, 'counts ' .. nk .. ' ' .. nr)
assert(calls[1] == 'clear', 'clears first')
assert(calls[2] == 'key fire_burst /data/hdfx/fire_burst.png 64 false' and calls[3] == 'key orb /data/hdfx/orb.png 128 true', 'keys sorted')
assert(calls[4] == 'row 0 5 fire_burst' and calls[5] == 'row 1 3 orb', 'rows after the keys')

assert(L.summary(0, 0, true) == 'no HD effects found', 'none')
assert(L.summary(2, 12, false) == 'HD effects: 12 effects and missiles, 2 sheets, off', 'summary')

-- the committed files parse, every row names a key of the index, and every sheet is there
local function slurp(p)
  local f = assert(io.open(p, 'rb'))
  local t = f:read('*a')
  f:close()
  return t
end
local ck = assert(L.parseIndex(slurp('client/overlay/data/hdfx/index.txt')))
local cr = assert(L.parseMap(slurp('client/overlay/data/hdfx/map.txt'), ck))
assert(#cr > 4000, 'the committed map covers the pair: ' .. #cr)
local n = 0
for _, k in pairs(ck) do
  n = n + 1
  local f = io.open('client/overlay' .. k.file, 'rb')
  assert(f, 'sheet ' .. k.file)
  f:close()
end
assert(n > 10, 'keys ' .. n)

print('hdfx_logic_test: ok')
