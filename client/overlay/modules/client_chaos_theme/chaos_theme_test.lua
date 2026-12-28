-- luajit chaos_theme_test.lua (CI runs every client *_test.lua from the repo root, under LuaJIT and Lua 5.3)
-- Popup menu separators (chaos_theme.lua wrapPopupMenu): live test winpkg-35, the item menu showed three empty lines in
-- a row, and a right-click on bare grass showed "Look", empty lines and "Where to find".
local here = (arg and arg[0] and arg[0]:match('^(.*[/\\])') or '')
local n = 0
local function eq(a, b, m) n = n + 1 if a ~= b then error((m or '') .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b), 2) end end

-- a popup menu as the engine's corelib builds it: children in order, a separator is a child too
UIPopupMenu = {}
UIPopupMenu.__index = UIPopupMenu
local function widget(menu, kind, text)
  local w = { kind = kind, text = text, menu = menu }
  function w:getHeight() return kind == 'sep' and 2 or 18 end
  function w:destroy()
    for i, c in ipairs(menu.children) do if c == self then table.remove(menu.children, i) break end end
  end
  menu.children[#menu.children + 1] = w
  return w
end
function UIPopupMenu.new() return setmetatable({ children = {}, height = 0 }, UIPopupMenu) end
function UIPopupMenu:getChildCount() return #self.children end
function UIPopupMenu:getChildByIndex(i) return self.children[i] end
function UIPopupMenu:getHeight() return self.height end
function UIPopupMenu:setHeight(h) self.height = h end
function UIPopupMenu:addOption(text) widget(self, 'option', text) self.height = self.height + 18 end
function UIPopupMenu:addSeparator() widget(self, 'sep') self.height = self.height + 6 end
function UIPopupMenu:display() self.shown = true end

ChaosSkinCore = dofile(here .. 'skin_core.lua') -- the module loads it by its client path
dofile(here .. 'chaos_theme.lua')
ChaosTheme.wrapPopupMenu()

local function layout(menu)
  local out = {}
  for _, c in ipairs(menu.children) do out[#out + 1] = c.kind == 'sep' and '-' or c.text end
  return table.concat(out, '|')
end

-- the item menu of the live test: the hook categories each add a separator; Report Player, Talk and Inspect Player
-- have no entry for an item
local m = UIPopupMenu.new()
m:addOption('Look') m:addOption('Open')
m:addSeparator() m:addOption('Trade with ...')
m:addSeparator() m:addOption('Add to Quick Sell BlackList')
m:addSeparator() m:addSeparator() m:addSeparator() -- three empty hook categories
m:addSeparator() m:addOption('Pouch settings')
m:addSeparator() m:addOption('Where to find')
m:display()
eq(layout(m), 'Look|Open|-|Trade with ...|-|Add to Quick Sell BlackList|-|Pouch settings|-|Where to find',
  'one separator between groups')
eq(m.shown, true, 'shown')

-- the Lock item / Unlock item hooks (game_crafting): one of the two shows, the other adds only a separator
local lk = UIPopupMenu.new()
lk:addOption('Look')
lk:addSeparator() -- Lock item hidden
lk:addSeparator() lk:addOption('Unlock item')
lk:addSeparator() lk:addOption('Where to find')
lk:display()
eq(layout(lk), 'Look|-|Unlock item|-|Where to find', 'a hidden Lock item entry leaves no empty line')
local lk2 = UIPopupMenu.new()
lk2:addOption('Look')
lk2:addSeparator() lk2:addOption('Lock item')
lk2:addSeparator() -- Unlock item hidden
lk2:display()
eq(layout(lk2), 'Look|-|Lock item', 'a hidden Unlock item entry as the last one: no trailing line')

-- bare grass: "Look", then every hook category empty ("Where to find" is hidden on ground: itemfinderlogic menuThing)
local g = UIPopupMenu.new()
g:addSeparator() -- a leading one
g:addOption('Look')
for _ = 1, 6 do g:addSeparator() end
local h = g:getHeight()
g:display()
eq(layout(g), 'Look', 'bare grass: Look only, no empty lines')
eq(g:getHeight(), h - 6, 'the trailing separator is taken out of the height')

-- unwrap restores the engine's own
ChaosTheme.unwrapPopupMenu()
local u = UIPopupMenu.new()
u:addSeparator() u:addSeparator()
eq(#u.children, 2, 'unwrapped: as the engine does')

-- interface skin: palette of the skin on screen, the saved choice, restart note
local store, infos = {}, {}
g_settings = { getString = function(k) return store[k] or '' end, set = function(k, v) store[k] = v end }
tr = function(s, ...) return (select('#', ...) > 0) and s:format(...) or s end
displayInfoBox = function(title, text) infos[#infos + 1] = text end
eq(ChaosTheme.skin, 'classic', 'no boot: classic on screen')
eq(ChaosTheme.palette.title, '#e8c477', 'classic title colour')
eq(ChaosTheme.selectedSkin(), 'classic', 'nothing saved: classic')
eq(ChaosTheme.skinName('forge'), 'Forge and Embers', 'name')
eq(ChaosTheme.setSkin('abyss'), 'abyss', 'set')
eq(store['chaos-skin'], 'abyss', 'saved')
eq(#infos, 1, 'the restart note is shown')
eq(ChaosTheme.skinPending(), true, 'saved choice is not on screen yet')
eq(ChaosTheme.setSkin('bone', true), 'classic', 'unknown value saved as classic')
eq(store['chaos-skin'], 'classic', 'classic saved')
eq(ChaosTheme.skinPending(), false, 'nothing pending')

-- the skin button hid itself when client_settings loaded first (live check of O281): init shows it with the choice
local button = { hidden = true }
function button:setText(t) self.text = t end
function button:show() self.hidden = false end
local root = { recursiveGetChildById = function(_, id) return id == 'chaosSkinButton' and button or nil end }
store['chaos-skin'] = 'forge'
eq(ChaosTheme.fixSkinButton(root), true, 'skin button found')
eq(button.hidden, false, 'skin button shown')
eq(button.text, 'Forge and Embers', 'skin button names the choice')
eq(ChaosTheme.fixSkinButton({ recursiveGetChildById = function() return nil end }), false, 'no options window yet')

-- text cut to its widget (UI tour: the Transmog rail cut "Shields and Spellbooks" with no sign): 6 px a byte
local px = function(t) return #t * 6 end
eq(ChaosTheme.elide('Wands and Rods', 200, px), 'Wands and Rods', 'fits: whole')
eq(ChaosTheme.elide('Shields and Spellbooks', 120, px), 'Shields and Spell...', 'cut with dots')
eq(px(ChaosTheme.elide('Shields and Spellbooks', 120, px)) <= 120, true, 'the cut fits')
eq(ChaosTheme.elide('Wands and Rods, own look', 108, px), 'Wands and Rods...', 'no comma before the dots')
eq(ChaosTheme.elide('abc', 12, px), '', 'no room for the dots')
eq(ChaosTheme.elide('Escudos e Livros de Feitiço', 162, px):find('\195...', 1, true), nil, 'never inside a UTF-8 letter')
-- fitText on a fake label of a fixed width: the tooltip has the whole text only while it is cut, a wider label shows it all
local label = { w = 120, text = '' }
function label:getWidth() return self.w end
function label:getPaddingLeft() return 0 end
function label:getPaddingRight() return 0 end
function label:setText(t) self.text = t end
function label:getTextSize() return { width = #self.text * 6 } end
local row = { tip = 'old' }
function row:setTooltip(t) self.tip = t end
eq(ChaosTheme.fitText(label, 'Shields and Spellbooks', row), 'Shields and Spell...', 'fitText cuts')
eq(row.tip, 'Shields and Spellbooks', 'the row tooltip has the whole text')
label.w = 300
label.onGeometryChange(label, { width = 120 }, { width = 300 })
eq(label.text, 'Shields and Spellbooks', 'wider: the whole text')
eq(row.tip, '', 'no tooltip when nothing is cut')

-- corner ornaments stay on the screen: DAT Offset Studio (560 wide, inset 11) placed flush with the right edge of a
-- 960 x 540 screen had its right corner gems cut (UI tour 2026-12-10)
local screen = { x = 0, y = 0, width = 960, height = 540 }
local o = ChaosTheme.ornamentOverhang({ x = 400, y = 55, width = 560, height = 480 }, screen, 11)
eq(o.right, 0, 'flush right: no overhang on the right')
eq(o.left, 11, 'room on the left: full overhang')
eq(o.top, 11, 'room above: full overhang')
eq(o.bottom, 5, 'five pixels to the bottom edge: five of overhang')
o = ChaosTheme.ornamentOverhang({ x = 200, y = 100, width = 300, height = 200 }, screen, 8)
eq(o.left + o.right + o.top + o.bottom, 32, 'in the middle: the full inset on every side')
o = ChaosTheme.ornamentOverhang({ x = -5, y = 0, width = 300, height = 200 }, screen, 8)
eq(o.left, 0, 'past the edge: none') eq(o.top, 0, 'on the top edge: none')
o = ChaosTheme.ornamentOverhang(nil, screen, 8)
eq(o.right, 8, 'no rect: the style inset')

-- the room a window has before client_chaos_screenfit makes it lower (its WindowFitLogic.targets, held equal here)
eq(ChaosTheme.windowRoom(540, 56, 470), 476, '960 x 540: menu bar to the bottom (the hotbar room is under 460)')
eq(ChaosTheme.windowRoom(720, 56, 620), 556, '1280 x 720: menu bar to the hotbar')
eq(ChaosTheme.windowRoom(720, 56, nil), 656, 'no hotbar: menu bar to the bottom')
eq(ChaosTheme.windowRoom(540, nil, nil), 532, 'no menu bar: the whole screen less the margins')
eq(ChaosTheme.windowRoom(nil, 56, 470), nil, 'no screen')
do
  dofile(here .. "../client_chaos_screenfit/fit_logic.lua")
  eq(ChaosTheme.ROOM_MARGIN, WindowFitLogic.MARGIN, 'margin held to the screen fit')
  eq(ChaosTheme.ROOM_CLEAR_MIN, WindowFitLogic.CLEAR_MIN, 'hotbar room held to the screen fit')
  for _, s in ipairs({ { 540, 56, 470 }, { 720, 56, 620 }, { 720, 56, nil }, { 600, 56, 560 } }) do
    local room = ChaosTheme.windowRoom(s[1], s[2], s[3])
    eq(#WindowFitLogic.targets(room, s[1], s[2], s[3]), 0, 'a window of the room is not made lower ' .. s[1])
    eq(WindowFitLogic.targets(room + 1, s[1], s[2], s[3])[1], room, 'one more row is made lower to the room ' .. s[1])
  end
end

-- every drop-down list of our combo boxes is opaque (owner 2026-12-18: Options > Atmosphere and Build > Auto build opened
-- see-through over the rows under them). The base ComboBoxPopupMenu / ScrollMenu clip 0 60 98 20 of combobox_square: a
-- list style with another picture must set its own clip, and a background so the plate never shows what lies under it.
do
  for _, file in ipairs({ 'chaos_kit.otui', 'styles.otui' }) do
    local f = assert(io.open(here .. file, 'r')); local text = f:read('*a'); f:close()
    local found = 0
    for name, body in text:gmatch('\n(%w+Popup%w*Menu) < ComboBoxPopup%w*Menu\n(.-)\n\n') do
      found = found + 1
      eq(body:find('image%-clip:') ~= nil, true, name .. ' clips its own picture')
      eq(body:find('background%-color: #%x%x%x%x%x%x\n') ~= nil or body:find('background%-color: #%x%x%x%x%x%x$') ~= nil, true,
        name .. ' has an opaque background')
    end
    eq(found, 2, file .. ': both list styles checked')
  end
end

-- every combo box style has the list a click opens (O1230, owner 2026-12-28: a click on "Glow on gear from" did nothing).
-- UIComboBox.onMousePress creates "<style name>PopupMenu" ("PopupScrollMenu" with menu-scroll) and the list
-- "<that style>Button". A style made from ChaosKitComboBox does not inherit those names: without its own two the click
-- fails with "is not a defined style" and no list opens.
if package.config:sub(1, 1) == '\\' then
  dofile(here .. '../../../../tools/ci/testskip.lua').part('chaos_theme_test.lua', 'find', 'the combo box styles, no POSIX shell here')
else
  local base = { UIComboBox = '', ComboBox = 'UIComboBox', ComboBoxRounded = 'ComboBox' } -- the base client's combos
  local parent, scroll, usedScroll, files = {}, {}, {}, 0
  for k, v in pairs(base) do parent[k] = v end
  for _, k in ipairs({ 'ComboBox', 'ComboBoxRounded' }) do
    for _, e in ipairs({ 'PopupMenu', 'PopupMenuButton', 'PopupScrollMenu', 'PopupScrollMenuButton' }) do parent[k .. e] = '' end
  end
  local list = assert(io.popen('find "' .. here .. '.." -name "*.otui"'))
  local uses = {}
  for path in list:lines() do
    files = files + 1
    local stack = {} -- the open style or widget of each indentation
    for line in io.lines(path) do
      local code = line:gsub('\r$', '')
      local indent, name, from = code:match('^(%s*)([%w_]+) < ([%w_]+)%s*$')
      if not name then indent, name = code:match('^(%s*)([%w_]+)%s*$') end
      if name then
        for i in pairs(stack) do if i >= #indent then stack[i] = nil end end
        stack[#indent] = name
        if from then parent[name] = from else uses[name] = true end
      elseif code:match('^%s*menu%-scroll: true%s*$') then
        local at = #code:match('^%s*')
        for i = at - 1, 0, -1 do
          if stack[i] then
            if i == 0 then scroll[stack[i]] = true else usedScroll[stack[i]] = true end
            break
          end
        end
      end
    end
  end
  list:close()
  eq(files > 50, true, 'the otui files of the client were read')
  local function isCombo(name)
    for _ = 1, 20 do
      if name == 'UIComboBox' then return true end
      name = parent[name]
      if not name then return false end
    end
  end
  local function scrolls(name)
    while name do
      if scroll[name] then return true end
      name = parent[name]
    end
    return false
  end
  local checked = 0
  eq(uses.UIComboBox, nil, 'a bare UIComboBox has no list style')
  for name in pairs(parent) do
    if name ~= 'UIComboBox' and isCombo(name) then
      checked = checked + 1
      local need = scrolls(name) and { 'PopupScrollMenu' } or { 'PopupMenu' }
      if usedScroll[name] and need[1] ~= 'PopupScrollMenu' then need[2] = 'PopupScrollMenu' end
      for _, e in ipairs(need) do
        eq(parent[name .. e] ~= nil, true, name .. e .. ' is a style (the list of the combo box)')
        eq(parent[name .. e .. 'Button'] ~= nil, true, name .. e .. 'Button is a style (a row of the list)')
      end
    end
  end
  eq(checked >= 12, true, 'the combo box styles were found')
end

print('chaos_theme_test: ' .. n .. ' checks ok')
