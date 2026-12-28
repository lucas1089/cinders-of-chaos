-- Run from the repository root: luajit client/overlay/modules/game_chestshow/chestshow_test.lua (and lua5.3)
-- The chest presence (O1032): chestshow_logic.lua without a client, the strips of gen_chestshow_art.py against its counts, and
-- the module file on a fake engine (lights for the unopened chests only, the cap, the floor aura muted, the opening).
local checks, fails = 0, 0
local function ok(v, msg)
  checks = checks + 1
  if not v then
    fails = fails + 1
    print('FAIL ' .. tostring(msg))
  end
end
local function eq(a, b, msg) ok(a == b, tostring(msg) .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)) end

local DIR = 'client/overlay/modules/game_chestshow/'
dofile(DIR .. 'chestshow_logic.lua')
local L = ChestShowLogic

-- ---------------------------------------------------------------- option and frames
eq(L.optionOn(nil), true, 'default on')
eq(L.optionOn(false), false, 'off kept')
eq(L.optionOn('junk'), true, 'junk is the default')
eq(L.idleFrame(0), 0, 'frame 0')
eq(L.idleFrame(L.ART.idleMs * 25), 1, 'the loop wraps')
eq(L.ART.idle, 24, 'a 24 frame loop, the 12 x 200 ms of the floor smoke')
eq(L.burstFrame(0), 0, 'burst starts')
eq(L.burstFrame(L.ART.burstMs * 11), 11, 'last burst frame')
eq(L.burstFrame(L.ART.burstMs * 12), nil, 'over')
eq(L.clip(2), '128 0 64 128', 'clip')
eq(L.idlePath('quest'), '/modules/game_chestshow/images/idle_quest.png', 'idle path')
eq(L.burstPath('box'), nil, 'unknown kind')

-- ---------------------------------------------------------------- the box: the same rule as the loot beams
local w, h, ml, mt = L.box(32, 32, 32, false)
eq(w, 64, 'width at 1x'); eq(h, 128, 'height at 1x'); eq(ml, -16, 'centred on the tile'); eq(mt, -60, 'foot under the centre')
local w2, h2, ml2, mt2 = L.box(64, 64, 32, false)
eq(w2, 128, 'zoom 2'); eq(ml2, 0, 'margin at zoom 2'); eq(mt2, -88, 'top margin at zoom 2')
local wb, hb, mlb, mtb = L.box(32, 32, 32, true)
eq(wb, 80, 'a 2 x 2 chest: 1.25x'); eq(mlb, -32, 'on the corner of the tile'); ok(mtb < mt, 'and higher')
local _, _, mlh = L.box(64, 64, 64, false)
eq(mlh, -32, 'HD sprites (spriteSize 64)')
-- the name just over the chest at every zoom (O1231, owner 2026-12-28: it stood two tiles above the Cursed Chest). The engine puts
-- the widget's centre at the tile's top left + spriteSize + margins (base patch 0041); the label's bottom edge from that.
for _, t in ipairs({ 32, 48, 64, 96, 135 }) do
  for _, spr in ipairs({ 32, 64 }) do
    local function nameBottom(big)
      local _, bh, _, top, sy = L.box(t, t, spr, big)
      return spr + top + bh / 2 - L.labelBottom(bh, sy, big)
    end
    -- a one-tile chest starts at the top of its tile, the elemental chests 11 to 14 of 64 rows into the tile above it
    local one, two = nameBottom(false), nameBottom(true)
    ok(one <= -2 and one >= -8, 'the name on a one-tile chest, tile ' .. t .. ': ' .. one)
    local chestTop = -t + 11 / 32 * t
    ok(two <= chestTop - 2 and two >= chestTop - 8, 'the name on a 2 x 2 chest, tile ' .. t .. ': ' .. two - chestTop)
  end
end

-- ---------------------------------------------------------------- messages
local list = L.parseChests({ action = 'chests', data = { c = {
  { p = { 100, 100, 7 }, k = 'quest', o = 0 },
  { p = { 101, 100, 7 }, k = 'cursed', o = 0 },
  { p = { 102, 100, 7 }, k = 'event', o = 1 },
  { p = { 103, 100, 7 }, k = 'box', o = 0 },
  { p = { 'x', 100, 7 }, k = 'quest', o = 0 },
} } })
local n = 0
for _ in pairs(list) do n = n + 1 end
eq(n, 3, 'unknown kinds and bad positions are left out')
eq(list['102,100,7'].opened, true, 'opened flag')
eq(L.parseChests({ action = 'cursed' }), nil, 'another action')
local empty = L.parseChests({ action = 'chests' })
eq(next(empty), nil, 'no list: empty')

local open = L.parseOpen({ action = 'chestopen', data = { p = { 100, 100, 7 }, k = 'quest', g = 500,
  r = { { i = 3031, n = 'gold coin', c = 50, q = 'common' }, { i = 9, n = 'Soulreaper', c = 1, q = 'unique' },
    { i = 1, n = '', c = 1 }, { i = 2, n = 'thing', q = 'weird' } } } })
eq(#open.rows, 3, 'a nameless row is left out')
eq(open.rows[3].rarity, 'common', 'an unknown rarity is common')
eq(open.gold, 500, 'gold')
eq(L.parseOpen({ action = 'chestopen', data = { p = { 1, 2, 7 }, k = 'box' } }), nil, 'unknown kind')

local fl = L.flights(open, { x = 102, y = 101, z = 7 })
eq(#fl.f, 3, 'one flight per item with a client id')
eq(fl.f[2].g, 'unique', 'a unique flies green')
eq(fl.f[1].g, nil, 'a plain item flies plain')
eq(fl.f[1].to[1], 102, 'to the player')
ok(fl.f[2].d > fl.f[1].d, 'one after another')
eq(L.flights(open, { x = 1, y = 1, z = 6 }), nil, 'another floor: no flights')

-- ---------------------------------------------------------------- the pick and the cap
local many = {}
for i = 1, 12 do many['k' .. string.format('%02d', i)] = { pos = { x = 100 + i, y = 100, z = 7 }, kind = 'quest', opened = false } end
many.op = { pos = { x = 100, y = 100, z = 7 }, kind = 'quest', opened = true }
many.up = { pos = { x = 100, y = 100, z = 6 }, kind = 'quest', opened = false }
local pick = L.pick(many, { x = 100, y = 100, z = 7 })
eq(#pick, L.MAX_DRAW, 'at most MAX_DRAW lights')
eq(pick[1].key, 'k01', 'the nearest first')
eq(pick[L.RICH_CAP].rich, true, 'the nearest animate'); eq(pick[L.RICH_CAP + 1].rich, false, 'the rest hold a frame')
eq(pick[L.LABEL_CAP].label, true, 'names over the nearest'); eq(pick[L.LABEL_CAP + 1].label, false, 'not over the rest')
for _, e in ipairs(pick) do ok(e.key ~= 'op' and e.key ~= 'up', 'no opened chest and no other floor: ' .. e.key) end
eq(L.muteAura({ kind = 'quest', opened = false }), false, 'the gold sigil stays under a quest chest')
eq(L.muteAura({ kind = 'quest', opened = false }, 'quest_smoke'), false, 'the gold smoke stays under the gilded quest chest')
eq(L.muteAura({ kind = 'event', opened = false }), true, 'an event chest on an old look wears this module\'s smoke only')
eq(L.muteAura({ kind = 'event', opened = false }, 'coffer_smoke'), true, 'the big gold chest: no gold smoke under an event chest')
eq(L.muteAura({ kind = 'event', opened = false }, 'event_smoke'), false, 'the cyan smoke stays under the rune-bound event chest')
eq(L.muteAura({ kind = 'cursed', opened = false }, 'cursed_smoke'), false, 'the Cursed Chest keeps its smoke')
eq(L.muteAura({ kind = 'event', opened = true }, 'event_smoke'), true, 'an opened event chest: no aura')
eq(L.muteAura({ kind = 'quest', opened = true }), true, 'an opened chest: no aura')

local rv = L.reveal(open)
eq(rv.rows[2].color, '#e07b24', 'unique in the kit colour')
eq(rv.title, 'Quest Chest', 'title')
ChaosKit = { color = function(name) if name == 'rarity.unique' then return '#00ff00' end end }
eq(L.reveal(open).rows[2].color, '#00ff00', 'the kit (colour-blind palettes) wins')
ChaosKit = nil
ok(L.revealHeight(3, true) > L.revealHeight(1, false), 'the card grows with the rows')

-- ---------------------------------------------------------------- the strips
local function pngSize(path)
  local f = io.open(path, 'rb')
  if not f then return nil end
  local d = f:read(24)
  f:close()
  local function u32(s, i) local a, b, c, e = s:byte(i, i + 3) return ((a * 256 + b) * 256 + c) * 256 + e end
  return u32(d, 17), u32(d, 21)
end
for kind in pairs(L.KINDS) do
  local iw, ih = pngSize(DIR .. 'images/idle_' .. kind .. '.png')
  eq(iw, L.ART.w * L.ART.idle, 'idle strip width ' .. kind); eq(ih, L.ART.h, 'idle strip height ' .. kind)
  local bw, bh = pngSize(DIR .. 'images/burst_' .. kind .. '.png')
  eq(bw, L.ART.w * L.ART.burst, 'burst strip width ' .. kind); eq(bh, L.ART.h, 'burst strip height ' .. kind)
end


-- the elemental chests of pair 122: ids, strips, frames, the box half a tile left
eq(L.elementalKey(48487), 'verdant', 'the quest chest look is the verdant chest')
eq(L.elementalKey(48488), 'shadow', 'the Cursed Chest look is the shadow chest')
eq(L.elementalKey(38758), nil, 'an older look is no elemental chest')
eq(L.openFrame(0), 0, 'the opening starts at frame 0')
eq(L.openFrame(L.OPEN.ms * L.OPEN.frames - 1), L.OPEN.frames - 1, 'the last frame')
eq(L.openFrame(L.OPEN.ms * L.OPEN.frames), nil, 'then it is over')
for _, k in pairs(L.ELEMENTAL) do
  local ow, oh = pngSize(DIR .. 'images/open_' .. k .. '.png')
  eq(ow, L.ART.w * L.OPEN.frames, 'open strip width ' .. k); eq(oh, L.ART.h, 'open strip height ' .. k)
end
do
  local w1, h1, ml1, mt1 = L.box(64, 64, 32, false)
  local w2, h2, ml2, mt2 = L.openBox(64, 64, 32)
  ok(w1 == w2 and h1 == h2 and mt1 == mt2 and ml2 == ml1 - 32, 'the opening box: the light box half a tile left')
end

-- ---------------------------------------------------------------- the module on a fake engine
local function widget()
  local wd = { destroyed = false, children = {}, visible = true }
  function wd:isDestroyed() return self.destroyed end
  function wd:destroy() self.destroyed = true end
  for _, m in ipairs({ 'setImageSource', 'setImageClip', 'resize', 'setMarginLeft', 'setMarginTop', 'setMarginBottom', 'setText', 'setColor',
    'setItemId', 'setItemCount', 'setImageColor', 'setHeight' }) do
    wd[m] = function(self, v) self['_' .. m] = v end
  end
  function wd:hide() self.visible = false end
  function wd:getChildById(id)
    self.children[id] = self.children[id] or widget()
    return self.children[id]
  end
  return wd
end
local created = {}
g_ui = { createWidget = function(style, parent) local wd = widget() wd.style = style created[#created + 1] = wd return wd end,
  importStyle = function() end }
local overlays = {}
local tiles = {}
local function tileAt(p)
  local key = p.x .. ',' .. p.y .. ',' .. p.z
  tiles[key] = tiles[key] or {
    getItems = function() return {} end,
    addOverlayWidget = function(self, wd) overlays[wd] = key end,
    removeOverlayWidget = function(self, wd) overlays[wd] = nil end,
    hasOverlayWidget = function(self, wd) return overlays[wd] == key end,
  }
  return tiles[key]
end
Tile = { addOverlayWidget = true, removeOverlayWidget = true, hasOverlayWidget = true }
g_map = { getTile = tileAt }
local clock = 0
g_clock = { millis = function() return clock end }
g_sprites = { spriteSize = function() return 32 end }
g_logger = { warning = function(m) print('warning ' .. m) end }
local events = {}
cycleEvent = function(fn) events[#events + 1] = fn return #events end
scheduleEvent = function(fn) return 0 end
removeEvent = function(id) events[id] = false end
tr = function(s, ...) return string.format(s, ...) end
local me = { x = 100, y = 100, z = 7 }
local online = true
g_game = { isOnline = function() return online end, getLocalPlayer = function() return { getPosition = function() return me end } end }
connect = function() end
disconnect = function() end
rootWidget = widget()
local mutes, sounds, bursts = {}, {}, {}
modules = {
  game_interface = { getMapPanel = function() return nil end, getRootPanel = function() return rootWidget end },
  client_settings = { getOption = function() return nil end },
  game_chestaura = { setChestMuted = function(p, on) mutes[p.x .. ',' .. p.y .. ',' .. p.z] = on end },
  game_chaossound = { playEvent = function(k, d) sounds[#sounds + 1] = k end },
  game_lootburst = { onExplode = function(d) bursts[#bursts + 1] = d end },
}
dofile(DIR .. 'chestshow.lua')
init()
onServer({ action = 'chests', data = { c = {
  { p = { 101, 100, 7 }, k = 'quest', o = 0 }, { p = { 102, 100, 7 }, k = 'event', o = 0 }, { p = { 103, 100, 7 }, k = 'quest', o = 1 },
} } })
local st = getStats()
eq(st.enabled, true, 'started')
eq(st.chests, 3, 'three chests known')
eq(st.lights, 2, 'lights over the two unopened ones')
eq(mutes['102,100,7'], true, 'the event chest has no floor aura')
eq(mutes['103,100,7'], true, 'nor the opened one')
eq(mutes['101,100,7'], nil, 'the quest chest keeps its sigil')
local labels = 0
for _, wd in ipairs(created) do if wd.style == 'ChestShowLabel' then labels = labels + 1 end end
eq(labels, 2, 'a name over each')
for _, wd in ipairs(created) do
  if wd.style == 'ChestShowLabel' then ok((wd._setMarginBottom or 0) > 0, 'the name is placed by its bottom edge') end
end
onServer({ action = 'chestopen', data = { p = { 101, 100, 7 }, k = 'quest', g = 100, r = { { i = 3031, n = 'gold coin', c = 5, q = 'common' } } } })
eq(getStats().bursts, 1, 'the opening plays its burst')
eq(sounds[1], 'chest', 'the chest sound')
eq(#bursts, 1, 'the loot flies out')
eq(getStats().reveal, true, 'the reveal card is up')
eq(mutes['101,100,7'], true, 'opened: no aura')
clock = clock + L.ART.burstMs * 13
for _, fn in ipairs(events) do if fn then fn() end end
eq(getStats().bursts, 0, 'the burst is over')
eq(getStats().lights, 1, 'only the event chest still shines')
onOption('chestShow', false)
eq(getStats().lights, 0, 'off: nothing drawn')
eq(mutes['102,100,7'], false, 'and the auras are given back')
onOption('chestShow', true)
eq(getStats().lights, 1, 'on again')

-- an elemental chest plays its own opening over it, then the widget goes
tileAt({ x = 103, y = 100, z = 7 }).getItems = function() return { { getId = function() return 48487 end } } end
local before = #created
onServer({ action = 'chestopen', data = { p = { 103, 100, 7 }, k = 'quest', g = 0, r = {} } })
local opening
for i = before + 1, #created do
  if created[i]._setImageSource == '/modules/game_chestshow/images/open_verdant.png' then opening = created[i] end
end
ok(opening ~= nil and overlays[opening] == '103,100,7', 'the verdant chest opens on its tile')
clock = clock + L.OPEN.ms * 5
for _, fn in ipairs(events) do if fn then fn() end end
eq(opening and opening._setImageClip, L.clip(5), 'frame 5 after 500 ms')
clock = clock + L.OPEN.ms * L.OPEN.frames
for _, fn in ipairs(events) do if fn then fn() end end
ok(opening and opening.destroyed and overlays[opening] == nil, 'the opening is over: its widget is gone')
terminate()

if fails > 0 then
  print(string.format('chestshow_test: %d of %d checks failed', fails, checks))
  os.exit(1)
end
print(string.format('chestshow_test: all %d checks passed', checks))
