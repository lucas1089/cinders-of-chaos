-- Run from the repo root: luajit client/overlay/modules/game_statusfx/statusfx_engine_test.lua (and lua5.3)
-- The module on a fake engine that places a creature widget as creature.cpp does (O1212, owner 2026-12-28): its centre on
-- the creature's place, its own margins never read, a child outside its parent not drawn. Shield and burn lie round the
-- body, half behind and half in front of it, follow a turn, and leave nothing when they end.
local dir = arg[0]:match('^(.*)/[^/]*$') or '.'
local fails, checks = 0, 0
local function eq(a, b, msg)
  checks = checks + 1
  if a ~= b then
    fails = fails + 1
    print('FAIL ' .. msg .. ': got ' .. tostring(a) .. ', want ' .. tostring(b))
  end
end

-- ---------------------------------------------------------------- the fake engine
AnchorLeft, AnchorTop = 'left', 'top'
ThingCategoryCreature, ThingCategoryEffect = 1, 2
local clock, cycle = 0, nil
local Widget = {}
Widget.__index = Widget
local function newWidget(class, parent)
  local w = setmetatable({ class = class, children = {}, w = 0, h = 0, ml = 0, mt = 0, visible = true, opacity = 1 }, Widget)
  if parent then table.insert(parent.children, w); w.parent = parent end
  return w
end
function Widget:resize(w, h) self.w, self.h = w, h end
function Widget:setSize(s) self.w, self.h = s.width, s.height end
function Widget:setMarginLeft(v) self.ml = v end
function Widget:setMarginTop(v) self.mt = v end
function Widget:setPhantom() end
function Widget:addAnchor() end
function Widget:setVisible(v) self.visible = v end
function Widget:setOpacity(v) self.opacity = v end
function Widget:setImageSource(v) self.image = v end
function Widget:setImageClip(v) self.clip = v end
function Widget:setSpriteId(v) self.sprite = v end
function Widget:isDestroyed() return self.destroyed == true end
function Widget:destroyChildren() self.children = {} end
function Widget:destroy()
  self.destroyed = true
  if self.parent then
    for i, c in ipairs(self.parent.children) do
      if c == self then table.remove(self.parent.children, i) break end
    end
  end
end
g_ui = { createWidget = newWidget }
g_clock = { millis = function() return clock end }
g_sprites = { spriteSize = function() return 32 end }
g_logger = { warning = function(t) fails = fails + 1; print('FAIL warning: ' .. t) end }
g_app = { isMobile = function() return false end }
g_settings = { exists = function() return false end }
g_things = { getThingType = function(id, cat)
  if cat == ThingCategoryEffect then
    local l = {}
    for i = 1, 64 do l[i] = id * 100 + i end
    return { getSprites = function() return l end }
  end
  local d = ({ [2061] = { 7, 7 }, [3748] = { -32, -4 } })[id] or { 0, 0 }
  return { getDisplacementX = function() return d[1] end, getDisplacementY = function() return d[2] end }
end }
cycleEvent = function(fn) cycle = fn; return 1 end
removeEvent = function() cycle = nil end
connect, disconnect = function() end, function() end
json = { encode = function(v) return v end }
local opcode
ProtocolGame = { registerExtendedJSONOpcode = function(_, fn) opcode = fn end, unregisterExtendedJSONOpcode = function() end }

local function creature(id, look)
  local c = { id = id, outfit = { type = look, mount = 0 }, dir = 2, top = {}, bottom = {} }
  function c:isRemoved() return false end
  function c:getPosition() return { x = 1, y = 1, z = 7 } end
  function c:getOutfit() return self.outfit end
  function c:getDirection() return self.dir end
  function c:getExactSize() return 45 end
  function c:addTopWidget(w) table.insert(self.top, w) end
  function c:addBottomWidget(w) table.insert(self.bottom, w) end
  function c:getTopWidgets() return self.top end
  function c:getBottomWidgets() return self.bottom end
  function c:clearTopWidgets() for _, w in ipairs(self.top) do w.destroyed = true end self.top = {} end
  function c:clearBottomWidgets() for _, w in ipairs(self.bottom) do w.destroyed = true end self.bottom = {} end
  return c
end
local creatures = { [7] = creature(7, 2061), [8] = creature(8, 3748) }
g_map = { getCreatureById = function(id) return creatures[id] end }
g_game = { isOnline = function() return true end, getLocalPlayer = function() return creatures[7] end,
  getProtocolGame = function() return { sendExtendedOpcode = function() end } end }
modules = {
  game_cosmeticfx = { CosmeticFootMarks = { [2061] = { 17, 20, 14, 20, 17, 17, 16, 20 }, [3748] = { 23, 17, 3, 26, 29, 16, 10, 25 } } },
  client_chaos_wingfit = { ChaosHeadCentres = { bodies = { [2061] = { -5, -8, -5, -8, -4, -8, -4, -7 }, [3748] = { -3, -22, 1, -24, 16, -19, 0, -23 } } } },
}

-- the rectangles a list of creature widgets draws, from the creature's place: {x, y, side, image, clip}
local function drawn(list)
  local out = {}
  for _, w in ipairs(list) do
    local x0, y0 = -math.floor(w.w / 2), -math.floor(w.h / 2)
    for _, c in ipairs(w.children) do
      if c.visible and w.opacity > 0 then
        local x, y = x0 + c.ml, y0 + c.mt
        eq(x >= x0 and y >= y0 and x + c.w <= x0 + w.w and y + c.h <= y0 + w.h, true, 'the canvas is inside its widget')
        out[#out + 1] = { x = x, y = y, side = c.w, image = c.image, clip = c.clip, widget = c }
      end
    end
  end
  return out
end

dofile(dir .. '/statusfx_logic.lua')
local L = StatusFxLogic
dofile(dir .. '/statusfx.lua')
local ids = dofile(dir .. '/../../../../server/data/lib/chaos_status_vfx_ids.lua')
local e, ms = {}, {}
for _, name in ipairs(ids.order) do
  local s = ids.status[name]
  for _, p in ipairs({ 'start', 'loop', 'stop' }) do e[#e + 1] = s[p]; ms[#ms + 1] = s[p .. 'Ms'] end
end
init()
opcode(nil, L.OPCODE, { action = 'cfg', data = { on = 1, e = e, ms = ms } })
local function mask(id, m) opcode(nil, L.OPCODE, { action = 's', data = { l = { id, m } } }) end
local function at(t) clock = t; if cycle then cycle() end end

-- ---------------------------------------------------------------- the shield round a class look
local c = creatures[7]
mask(7, L.BITS.shield)
at(0)
local back, front = drawn(c.bottom), drawn(c.top)
eq(#back, 1, 'one half behind the body'); eq(#front, 1, 'one half in front')
eq(back[1].image, '/modules/game_statusfx/images/shield_64_back', 'the back sheet')
eq(front[1].image, '/modules/game_statusfx/images/shield_64_front', 'the front sheet')
-- feet at 17, 17 and head at -4, -8 of its tile: the middle 6.5, 4.5; the place is the tile's middle less 7, 7
eq(front[1].x + 32, -2, 'centred on the body: x'); eq(front[1].y + 32, -4, 'centred on the body: y')
eq(back[1].x, front[1].x, 'both halves on one place'); eq(back[1].y, front[1].y, 'both halves on one line')
eq(front[1].clip, '0 0 64 64', 'the first frame')
at(66 * 9)
eq(drawn(c.top)[1].clip, L.artClip(9, 1), 'the loop follows the start')
c.dir = 1
at(66 * 10)
eq(drawn(c.top)[1].x + 32, -4, 'it follows a turn')
c.dir = 2

-- ---------------------------------------------------------------- burn joins it, another status stands on the feet
mask(7, L.BITS.shield + L.BITS.burn)
at(66 * 11)
eq(#drawn(c.top), 2, 'two in front'); eq(#c.top, 1, 'in one widget'); eq(#drawn(c.bottom), 2, 'two behind')
mask(7, L.BITS.poison)
at(66 * 12)
at(66 * 30)
front = drawn(c.top)
eq(#front, 1, 'only the poison is left'); eq(#drawn(c.bottom), 0, 'nothing behind')
eq(front[1].y + 56, 17 - 16 + 7, 'its ground line on the feet')
eq(#front[1].widget.children, 4, 'four sprites'); eq(front[1].widget.children[1].visible, true, 'drawn')

-- ---------------------------------------------------------------- a big monster with a negative displacement
mask(8, L.BITS.burn)
at(66 * 31)
front = drawn(creatures[8].top)
eq(front[1].x + 32, math.floor((29 + 16) / 2 - 16 + 0.5), 'the place of a negative displacement is the tile'); eq(front[1].side, 64, 'its canvas')
creatures[8].outfit = { type = 1, mount = 0 }
at(66 * 32)
eq(drawn(creatures[8].top)[1].x + 32, -10 + 0, 'it follows a new look')

-- ---------------------------------------------------------------- the end
mask(7, 0); mask(8, 0)
at(66 * 33)
at(66 * 80)
eq(#c.top + #c.bottom + #creatures[8].top + #creatures[8].bottom, 0, 'no widget is left')
terminate()

print(string.format('statusfx_engine_test: %d checks, %d failed', checks, fails))
os.exit(fails == 0 and 0 or 1)
