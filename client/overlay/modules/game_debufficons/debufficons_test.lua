-- Run from the repo root: luajit client/overlay/modules/game_debufficons/debufficons_test.lua (and lua5.3)
-- Covers the pure rules (debufficons_logic.lua): the opcode and the option, the kinds against the server's config and the
-- icon strip, the tints (ChaosKit token values), the server's messages, own first and the cap, expiry, the row layout, the
-- time line, the margins on creatures 1 to 3 tiles wide; then debufficons.lua on a fake engine: hello on start, icons only
-- on a message, a row reused, own bright and others dim, the time line moved by the tick, the tick stops, the monster bar
-- row, the option off clears and says stop.
local dir = arg[0]:match('^(.*)/[^/]*$') or '.'
dofile(dir .. '/debufficons_logic.lua')
local L = DebuffIconsLogic

local fails, checks = 0, 0
local function eq(a, b, msg)
  checks = checks + 1
  if a ~= b then
    fails = fails + 1
    print('FAIL ' .. msg .. ': got ' .. tostring(a) .. ', want ' .. tostring(b))
  end
end
local function readFile(p)
  local f = io.open(p, 'r')
  if not f then return nil end
  local s = f:read('*a')
  f:close()
  return s
end

-- ---------------------------------------------------------------- opcode, option, kinds
eq(L.OPCODE, 185, 'opcode 185 (server ChaosOpcodes.debuffIcons)')
eq(L.optionOn(nil), true, 'option default on'); eq(L.optionOn(false), false, 'option off')
local root = dir .. '/../../../..'
local cfgText = readFile(root .. '/server/data/scripts/chaos/debuff_icons_config.lua')
eq(cfgText ~= nil, true, 'server config readable')
if cfgText then
  local names = {}
  for n in cfgText:match('kinds%s*=%s*(%b{})'):gmatch('"(%w+)"') do names[#names + 1] = n end
  eq(#names, #L.KINDS, 'kinds count = server')
  for i, n in ipairs(L.KINDS) do eq(names[i], n, 'kind ' .. i .. ' = server') end
end
eq(#L.PRIORITY, #L.KINDS, 'every kind has a rank')
for _, k in ipairs(L.KINDS) do
  eq(L.RANK[k] ~= nil, true, 'rank of ' .. k)
  eq(type(L.TINTS[k]) == 'string' and L.TINTS[k]:match('^#%x%x%x%x%x%x$') ~= nil, true, 'tint of ' .. k)
  eq(type(L.NAMES[k]), 'string', 'name of ' .. k)
end
-- the tints are ChaosKit token values
local kit = readFile(root .. '/client/tools/gen_ui_kit.py')
if kit then
  for k, hex in pairs(L.TINTS) do
    eq(kit:find("'" .. hex .. "'", 1, true) ~= nil, true, 'tint of ' .. k .. ' is a token value')
  end
end
-- the strip has a cell per kind (PNG width in the IHDR)
local png = readFile(root .. '/client/overlay/data/images/chaos/debuffs/debuff_icons.png')
eq(png ~= nil, true, 'icon strip exists')
if png then
  local b1, b2, b3, b4 = png:byte(17, 20)
  local w = ((b1 * 256 + b2) * 256 + b3) * 256 + b4
  eq(w, #L.KINDS * L.CELL, 'strip width')
end
-- every icon name has its pt-BR
local pt = readFile(root .. '/client/overlay/modules/client_chaos_locale/pt_br.lua')
if pt then
  for k, n in pairs(L.NAMES) do eq(pt:find('["' .. n .. '"]', 1, true) ~= nil, true, 'pt-BR of ' .. n .. ' (' .. k .. ')') end
end

-- ---------------------------------------------------------------- messages
eq(L.parseCfg({ action = 'cfg', data = { on = 1 } }).on, true, 'cfg on')
eq(L.parseCfg({ action = 'cfg', data = { on = 0 } }).on, false, 'cfg off')
eq(L.parseCfg({ action = 'd', data = {} }), nil, 'not cfg')
eq(L.parseList({ action = 'cfg' }), nil, 'not a list')
local p = L.parseList({ action = 'd', data = { l = { 500, { 1, 3000, 0, 1, 99, 1, 1, 1, 10, -5, 2, 0 }, 'x', {}, 501, {} } } })
eq(#p, 2, 'two monsters (a bad id skipped)')
eq(p[1].id, 500, 'id')
eq(#p[1].rows, 2, 'unknown kind skipped')
eq(p[1].rows[1].kind, 'burn', 'kind 1 burn')
eq(p[1].rows[1].ms, 3000, 'ms')
eq(p[1].rows[1].own, true, 'own')
eq(p[1].rows[2].kind, 'stun', 'kind 10 stun')
eq(p[1].rows[2].ms, 0, 'a bad time is no known end')
eq(p[1].rows[2].stacks, 2, 'stacks')
eq(#p[2].rows, 0, 'cleared monster')

-- ---------------------------------------------------------------- model
local m = L.newModel()
local rows = {}
for i, k in ipairs(L.KINDS) do rows[i] = { kind = k, ms = 1000 * i, stacks = 0, own = (k == 'soak') } end
local list = L.set(m, 7, rows, 0)
eq(#list, L.MAX, 'capped at MAX')
eq(list[1].kind, 'soak', 'own first')
eq(list[2].kind, 'stun', 'then by rank: stun')
eq(list[3].kind, 'freeze', 'freeze')
eq(L.anyTimed(m), true, 'timed')
eq(list[6].kind, 'burn', 'burn sixth (shock and the rest cut by the cap)')
eq(L.expire(m, 7, 500), false, 'nothing ended at 0.5 s')
eq(L.expire(m, 7, 1500), true, 'burn (1 s) ended')
eq(L.expire(m, 7, 2500), true, 'freeze (2 s) ended')
eq(#m.lists[7], L.MAX - 2, 'two fewer')
L.expire(m, 7, 100000)
eq(m.lists[7], nil, 'all ended: forgotten')
L.set(m, 8, { { kind = 'curse', ms = 0, stacks = 0, own = false } }, 0)
eq(L.anyTimed(m), false, 'no known end: no tick')
eq(L.expire(m, 8, 1e9), false, 'no known end never ends here')
eq(L.set(m, 8, {}, 0), nil, 'empty list forgets')
eq(m.lists[8], nil, 'forgotten')

-- ---------------------------------------------------------------- layout
eq(L.rowWidth(12), 77, 'row of 6 x 12 + 5')
eq(L.slotX(1, 1, 12, 77), 33, 'one icon centred')
eq(L.slotX(1, 6, 12, 77), 0, 'six from the left edge')
eq(L.slotX(6, 6, 12, 77), 65, 'sixth')
eq(L.slotX(2, 2, 12, 77) - L.slotX(1, 2, 12, 77), 13, 'step size + gap')
local row = { endAt = 10000, total = 8000, own = true }
eq(L.timeWidth(row, 2000, 12), 12, 'full line at the start')
eq(L.timeWidth(row, 6000, 12), 6, 'half way')
eq(L.timeWidth(row, 9999, 12), 1, 'at least 1 px')
eq(L.timeWidth(row, 10000, 12), 0, 'ended')
eq(L.timeWidth({ endAt = 0, total = 0 }, 0, 12), 12, 'no known end: full')
eq(L.seconds(row, 6000), 4, 'seconds left')
eq(L.seconds({ endAt = 0 }, 0), nil, 'no seconds')
eq(L.clip('freeze').x, 12, 'clip of the second cell')
eq(L.opacity({ own = true }), L.OWN_OPACITY, 'own bright')
eq(L.opacity({ own = false }), L.OTHER_OPACITY, 'other dim')
local ml1, mt1 = L.rowMargins(32, 1, 0)
eq(ml1, 0, '1 tile: centred')
eq(mt1, L.ROW_DY, '1 tile: row above the head')
local ml2, mt2 = L.rowMargins(32, 2, 0)
eq(ml2, -16, '2 tiles: the visual centre')
eq(mt2, L.ROW_DY - 32, '2 tiles: higher by a tile')
local _, mtl = L.rowMargins(32, 1, 10)
eq(mtl, L.ROW_DY - 10, 'the information lift raises it')
local _, mt64 = L.rowMargins(64, 1, 0)
eq(mt64, 2 * L.ROW_DY, 'scales with the sprite size')

-- ---------------------------------------------------------------- the module on a fake engine
local t = 1000
local sent, events = {}, {}
local function widget(style)
  local w = { style = style, children = {}, visible = true, w = 12, h = 12, destroyed = false }
  function w:setImageSource(s) self.src = s end
  function w:setImageClip(c) self.clip = c end
  function w:setImageColor(c) self.color = c end
  function w:setOpacity(o) self.opacity = o end
  function w:setVisible(v) self.visible = v end
  function w:isVisible() return self.visible end
  function w:setWidth(x) self.w = x end
  function w:getWidth() return self.w end
  function w:resize(a, b) self.w, self.h = a, b end
  function w:setMarginLeft(x) self.ml = x end
  function w:setMarginTop(x) self.mt = x end
  function w:setTooltip(s) self.tip = s end
  function w:isDestroyed() return self.destroyed end
  function w:destroyChildren() self.children = {} end
  function w:getChildById(id) return self.children[id] end
  return w
end
local created = 0
g_ui = {
  importStyle = function() end,
  createWidget = function(style, parent)
    created = created + 1
    local w = widget(style)
    if style == 'DebuffIcon' or style == 'DebuffIconBar' then
      w.children.line = widget('line')
      w.w = style == 'DebuffIconBar' and 16 or 12
    end
    return w
  end,
}
g_clock = { millis = function() return t end }
g_sprites = { spriteSize = function() return 32 end }
g_logger = { warning = function(s) print('WARN ' .. s) end }
g_settings = { exists = function() return false end }
local cycles = {}
function cycleEvent(fn, ms) cycles[#cycles + 1] = fn; return #cycles end
function removeEvent(id) cycles[id] = false end
function tr(s) return s end
json = { encode = function(v) return v end }
local creatures = {}
local function creature(id, monster)
  local c = { id = id, top = {} }
  function c:getId() return self.id end
  function c:isMonster() return monster end
  function c:isRemoved() return false end
  function c:getExactSize() return 32 end
  function c:getInformationLift() return 0 end
  function c:addTopWidget(w) self.top[#self.top + 1] = w end
  function c:getTopWidgets() return self.top end
  function c:clearTopWidgets() self.top = {} end
  creatures[id] = c
  return c
end
g_map = { getCreatureById = function(id) return creatures[id] end }
local online = true
g_game = { isOnline = function() return online end,
  getProtocolGame = function() return { sendExtendedOpcode = function(_, op, msg) sent[#sent + 1] = { op = op, msg = msg } end } end }
ProtocolGame = { registerExtendedJSONOpcode = function(op, fn) events.opcode = fn end, unregisterExtendedJSONOpcode = function() end }
function connect(_, h) events.game = h end
function disconnect() end
modules = { client_settings = { getOption = function() return nil end } }
local barBox = widget('box'); barBox.w = 77
local mb = widget('monsterBar'); mb.children.debuffs = barBox
local barIcons = {}
local createWidget = g_ui.createWidget
g_ui.createWidget = function(style, parent)
  local w = createWidget(style, parent)
  if parent == barBox then barIcons[#barIcons + 1] = w end
  return w
end
rootWidget = { recursiveGetChildById = function(_, id) return id == 'monsterBar' and mb or nil end }

dofile(dir .. '/debufficons.lua')
init()
eq(#sent, 1, 'hello at start')
eq(sent[1].op, 185, 'on opcode 185')
eq(sent[1].msg.data.on, 1, 'hello on')
eq(created, 0, 'nothing made before a message')

local rat = creature(500, true)
events.opcode(nil, 185, { action = 'cfg', data = { on = 1 } })
events.game.onAttackingCreatureChange(rat)
events.opcode(nil, 185, { action = 'd', data = { l = { 500, { 1, 4000, 0, 1, 4, 0, 0, 0 } } } })
eq(#rat.top, 1, 'one row on the rat')
local rowW = rat.top[1]
eq(rowW.w, 77, 'row width')
eq(rowW.mt, L.ROW_DY, 'row margin')
local made = created
local function countShown(list)
  local n = 0
  for _, w in ipairs(list) do if w.visible then n = n + 1 end end
  return n
end
eq(#barIcons, L.MAX, 'bar row icons made once')
eq(countShown(barIcons), 2, 'two icons under the monster bar')
eq(barIcons[1].color, L.TINTS.burn, 'own burn first, tinted')
eq(barIcons[1].opacity, L.OWN_OPACITY, 'own bright')
eq(barIcons[2].opacity, L.OTHER_OPACITY, 'other dim')
eq(barIcons[2].children.line.visible, false, 'no time line without an end')
eq(barIcons[1].tip, 'Burning (4s)', 'tooltip')
eq(#cycles, 1, 'tick runs for a timed debuff')
t = t + 2000
cycles[1]()
eq(barIcons[1].children.line.w, 8, 'the line shrank (16 px icon, half the time)')
eq(created, made, 'the tick makes no widget')
-- the same monster again with another list: the row is reused
events.opcode(nil, 185, { action = 'd', data = { l = { 500, { 7, 0, 0, 0 } } } })
eq(#rat.top, 1, 'row reused')
eq(created, made, 'no new widget for a new list')
eq(countShown(barIcons), 1, 'one icon now')
eq(barIcons[1].color, L.TINTS.slow, 'slow')
t = t + 1000
cycles[1]()
eq(cycles[1], false, 'tick stopped: nothing timed')
-- cleared
events.opcode(nil, 185, { action = 'd', data = { l = { 500, {} } } })
eq(countShown(barIcons), 0, 'cleared under the bar')
eq(#rat.top, 1, 'the hidden row stays for the next debuff')
-- option off
sent = {}
onOption('debuffIcons', false)
eq(#sent, 1, 'stop sent')
eq(sent[1].msg.data.on, 0, 'hello off')
eq(#rat.top, 0, 'the only top widget is cleared')
events.opcode(nil, 185, { action = 'd', data = { l = { 500, { 1, 4000, 0, 1 } } } })
eq(#rat.top, 0, 'off: messages ignored')
onOption('debuffIcons', true)
eq(sent[#sent].msg.data.on, 1, 'on again')
terminate()

print(string.format('debufficons_test: %d checks, %d failures', checks, fails))
if fails > 0 then os.exit(1) end
