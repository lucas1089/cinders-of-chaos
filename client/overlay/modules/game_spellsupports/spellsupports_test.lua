-- Run from the repo root: luajit client/overlay/modules/game_spellsupports/spellsupports_test.lua (also lua5.3)
-- The window's code (spellsupports.lua) on fake widgets, loaded in a sandbox as the engine loads the module: the free support line
-- (O451) reads the mastery's own words from the passive tree's module table.
local dir = (arg and arg[0] or ''):match('^(.*/)') or './'
local Sandbox = dofile(dir .. '../../../tools/sandbox_load.lua')
local fails, n = 0, 0
local function eq(a, b, name)
  n = n + 1
  if a ~= b then fails = fails + 1; print('FAIL ' .. name .. ': got ' .. tostring(a) .. ', want ' .. tostring(b)) end
end

-- a widget: a child by any id, sizes with room for every text
local VALUES = { getWidth = 4000, getHeight = 100, getPaddingLeft = 0, getPaddingRight = 0, getPaddingTop = 0, getPaddingBottom = 0,
  getTextWrap = true, isDestroyed = false, getId = 'w' }
local FIELDS = { fitText = true, fitTip = true, fitCuts = true, fitBaseTip = true, fitTipText = true, fitHooked = true, baseHeight = true,
  spellId = true }
local function widget()
  local w = { _list = {}, _shown = true, _text = '' }
  function w:setText(t) self._text = t end
  function w:setVisible(v) self._shown = v end
  function w:isVisible() return self._shown end
  function w:hide() self._shown = false end
  function w:show() self._shown = true end
  function w:getChildren() return self._list end
  function w:getFirstChild() return self._list[1] end
  function w:destroyChildren() self._list = {} end
  function w:getTextSize() return { width = #self._text, height = 12 } end
  function w:getTextOffset() return { x = 0, y = 0 } end
  return setmetatable(w, { __index = function(t, k)
    if FIELDS[k] then return nil end
    if VALUES[k] ~= nil then return function() return VALUES[k] end end
    if k:match('^%l+%u') and k:match('^set') or k == 'raise' or k == 'focus' or k == 'focusChild' or k == 'removeTooltip' or k == 'destroy' then
      return function() end
    end
    local c = widget()
    rawset(t, k, c)
    return c
  end })
end

tr = function(s, ...) if select('#', ...) > 0 then return string.format(s, ...) end return s end
json = { encode = function(t) return t end, decode = function(t) return t end }
local window = widget()
g_ui = { displayUI = function() return window end, createWidget = function(_, parent)
  local w = widget()
  parent._list[#parent._list + 1] = w
  return w
end }
g_clock = { millis = function() return 1000 end }
g_game = { isOnline = function() return true end, getProtocolGame = function() return nil end }
local answer
ProtocolGame = { registerExtendedOpcode = function(_, fn) answer = fn end, unregisterExtendedOpcode = function() end }
connect, disconnect, scheduleEvent = function() end, function() end, function() end
modules = {}

local env = Sandbox.load(dir, 'game_spellsupports')
Sandbox.load(dir, 'game_passivetree', { 'treespellmods' })
eq(rawget(_G, 'TreeSpellMods'), nil, 'the tree module keeps its table to itself')
env.init()
local spell = { id = 5, name = 'Gorehook', words = 'gor', level = 10, count = 1, max = 1,
  free = { choice = 1, name = 'Hooked', supportName = 'Fork', active = true } }
answer(nil, 243, { action = 'state', data = { level = 100, spells = { spell }, runes = {} } })
eq(window.details.free._shown, true, 'the free support has its line')
eq(window.details.free._text, 'Tree mastery Hooked: ' .. modules.game_passivetree.TreeSpellMods.text(1), 'with the words of the mastery')
-- no passive tree module: the plain words
modules.game_passivetree = nil
answer(nil, 243, { action = 'state', data = { level = 100, spells = { spell }, runes = {} } })
eq(window.details.free._text, 'Tree mastery Hooked: Gorehook: a reduced Fork rune, free.', 'without the tree module: the short words')
-- a spell with no free support: no line
spell.free = nil
answer(nil, 243, { action = 'state', data = { level = 100, spells = { spell }, runes = {} } })
eq(window.details.free._shown, false, 'no free support: no line')

print(string.format('spellsupports_test: %d checks, %d failed', n, fails))
if fails > 0 then os.exit(1) end
