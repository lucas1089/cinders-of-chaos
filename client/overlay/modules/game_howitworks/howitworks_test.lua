-- luajit howitworks_test.lua && lua5.3 howitworks_test.lua (CI runs every client module test from the repo root)
-- howitworks.lua on mocked widgets: init makes the hidden card window, attach puts a ? button in a window (once), the
-- button and show() fill the card with a heading and a text per row in the client's language, attachGoal only for goals
-- with a card, showForUnlock / hasUnlock / hasGoal, and a destroyed window is left alone.
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
local fails, count = 0, 0
local function eq(a, b, what)
  count = count + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

-- mocked widgets
local function widget(style, parent)
  local w = { style = style, parent = parent, children = {}, anchors = {}, visible = true, text = '', destroyed = false, ids = {} }
  function w:setText(t) self.text = t end
  function w:setTooltip(t) self.tooltip = t end
  function w:addAnchor(a, to, b) self.anchors[#self.anchors + 1] = { a, to, b } end
  function w:setMarginTop(v) self.mt = v end
  function w:setMarginRight(v) self.mr = v end
  function w:setMarginBottom(v) self.mb = v end
  function w:hide() self.visible = false end
  function w:show() self.visible = true end
  function w:raise() end
  function w:setOpacity(v) self.opacity = v end
  function w:focus() end
  function w:isDestroyed() return self.destroyed end
  function w:isExplicitlyVisible() return self.visible end
  function w:isVisible() return self.visible and (not self.parent or self.parent:isVisible()) end
  function w:destroy() self.destroyed = true end
  function w:destroyChildren() self.children = {} end
  function w:getChildById(id) return self.ids[id] end
  function w:getParent() return self.parentWidget end
  function w:getRect() return { x = self.x or 0, y = self.y or 0, width = self.width or 0, height = self.height or 0 } end
  function w:getWidth() return self.width or 0 end
  function w:getTextSize() return { width = 7 * #(self.text or ''), height = 14 } end
  function w:setWidth(v) self.width = v end
  function w:setHeight(v) self.height = v end
  function w:setVisible(v) self.visible = v end
  function w:setChecked(v) self.checked = v end
  function w:isChecked() return self.checked end
  function w:getHeight() return self.height or 0 end
  function w:breakAnchors() self.anchorsBroken = true end
  function w:setPosition(p) self.x, self.y = p.x, p.y end
  function w:destroy() self.destroyed = true end
  if parent then parent.children[#parent.children + 1] = w end
  return w
end
local root
g_ui = {
  displayUI = function(name)
    root = widget(name)
    root.ids.list = widget('UIScrollArea', root)
    root.ids.autoBox = widget('ChaosKitCheckBox', root)
    root.children = {}
    return root
  end,
  createWidget = function(style, parent) return widget(style, parent) end,
}
g_logger = { warning = function(m) print('WARN ' .. m) end }
AnchorTop, AnchorRight, AnchorBottom, AnchorLeft, AnchorVerticalCenter = 1, 2, 3, 4, 5
function tr(s) return s end
ChaosLocale = { lang = 'en', get = function() return ChaosLocale.lang end }

dofile(dir .. 'howitworks_data.lua')
dofile(dir .. 'howcore.lua')
dofile(dir .. '../client_chaos_locale/locale_core.lua')
dofile(dir .. 'howitworks.lua')

init()
eq(root.visible, false, 'card window starts hidden')

-- attach
local win = widget('ArenaWindow')
function win:getPaddingTop() return 38 end
function win:getPaddingRight() return 16 end
local b = attach(win, 'arena')
eq(b.mt, -31, 'button margin top: the title bar, padding taken out')
eq(b.mr, 6, 'button margin right: padding taken out')
eq(b.text, '?', 'button text')
eq(b.parent, win, 'button in the window')
eq(#b.anchors, 2, 'top and right anchors')
eq(win.howButton, b, 'remembered')
local b2 = attach(win, 'arena')
eq(b.destroyed, true, 'a second attach replaces the first')
eq(win.howButton, b2, 'the new one is kept')
eq(attach(win, 'no-such-card'), nil, 'unknown card: no button')
eq(attach(win, nil, 'game_siege').parent, win, 'by module name')
-- a kit window: the ? stands left of its X, on the X's line, never against it
local kitWin = widget('RewardsWindow')
kitWin.ids.closeX = widget('ChaosKitCloseButton', kitWin)
local kb = attach(kitWin, 'arena')
eq(kb.anchors[1][1] == AnchorVerticalCenter and kb.anchors[1][2] == 'closeX', true, 'kit window: on the X line')
eq(kb.anchors[2][1] == AnchorRight and kb.anchors[2][2] == 'closeX' and kb.anchors[2][3] == AnchorLeft, true,
  'kit window: left of the X')
eq(kb.mr, HowCore.CLOSE_GAP, 'kit window: a gap to the X')
eq(kb.mt, nil, 'kit window: no corner margin')
-- a window attaches while it is still hidden (Rewards: selectPage before show): its X counts as shown
kitWin.visible = false
eq(attach(kitWin, 'arena').anchors[1][2], 'closeX', 'a hidden window: still left of its X')
kitWin.visible = true
kitWin.ids.closeX.visible = false
eq(attach(kitWin, 'arena').anchors[1][2], 'parent', 'a hidden X: the corner')
local dead = widget('Gone'); dead.destroyed = true
eq(attach(dead, 'arena'), nil, 'destroyed window left alone')

-- the card
b2.onClick()
eq(root.visible, true, 'click opens the card')
eq(root.text, 'How it works: Arena', 'title')
local list = root.ids.list
eq(#list.children, 10, 'heading + text for 5 rows')
eq(list.children[1].text, 'Who is it for', 'first heading')
eq(list.children[2].text:sub(1, 8), 'Level 50', 'first text from the data')
eq(list.children[7].text, 'If you die', 'death heading')
hide()
eq(root.visible, false, 'hide')

-- pt-BR, converted to the client font
ChaosLocale.lang = 'pt-BR'
eq(show('arena'), true, 'show returns true')
eq(list.children[2].text:sub(1, 8), 'N\237vel 50', 'pt text in cp1252')
ChaosLocale.lang = 'en'
eq(show('nope'), false, 'unknown card')

-- unlock and goal lookups
eq(hasUnlock('tower'), true, 'hasUnlock tower')
eq(hasUnlock('zzz'), false, 'hasUnlock unknown')
eq(hasGoal('rift6'), true, 'hasGoal rift6')
eq(hasGoal('lvl300'), false, 'hasGoal level goal')
eq(showForUnlock('rifts'), true, 'showForUnlock')
eq(root.text, 'How it works: Rifts', 'rift card title')

-- the card keeps left of the side dock (O732 follow-up): a 330 px dock leaves the centred card clear, a dock widened for
-- Character Info (714 px) would be under it
local screen = widget('Root')
screen.width, screen.height = 1280, 720
root.parentWidget, root.width, root.height = screen, 520, 440
modules = { game_chaosdock = { ChaosDock = { coverRight = function() return 330 end } } }
show('arena')
eq(root.x, 380, 'a narrow dock: centred is clear of it'); eq(root.y, 140, 'centred in height')
modules = { game_chaosdock = { ChaosDock = { coverRight = function() return 714 end } } }
show('arena')
eq(root.x, 1280 - 714 - 8 - 520, 'a wide dock: left of it, 8 px clear')
modules = { game_chaosdock = { ChaosDock = { coverRight = function() return 330 end } } }
show('arena')
eq(root.x, 380, 'narrow again')
modules = { game_chaosdock = { ChaosDock = { coverRight = function() return 714 end } } }
reposition()
eq(root.x, 38, 'the dock widened after the card opened: the dock module (sandboxed) is read, the card moves')
modules = { game_chaosdock = { ChaosDock = { coverRight = function() return 940 end } } }
reposition()
eq(root.x, 0, 'a Market dock: the card at the left edge'); eq(root.width, 332, 'narrowed to the room left of it')
modules = { game_chaosdock = { ChaosDock = { coverRight = function() return 0 end } } }
reposition()
eq(root.width, 520, 'dock closed: its own width again'); eq(root.x, 380, 'centred')
modules = nil
-- a window too wide for the card on either side (the Rewards window at 960 x 540): no card half behind it or over the
-- HUD at the screen's edge (UI tour 2026-12-10: the cards covered the minimap, Next Goals and the chat): a small card
-- over the window's own bottom right corner, in front of it, its short title, no check box
screen.width, screen.height = 960, 540
root.x, root.y = 380, 100
local wide = widget('RewardsWindow')
wide.parentWidget, wide.x, wide.y, wide.width, wide.height = screen, 83, 3, 795, 535
show('arena', wide)
eq(root.x >= 83 + 395 and root.x + root.width <= 83 + 795, true, 'a wide window: the card inside its right part (' .. tostring(root.x) .. ')')
eq(root.y >= 3 + 200 and root.y + root.height <= 3 + 535, true, 'a wide window: its bottom part')
eq(root.width < 520 and root.height < 440, true, 'a small card (' .. root.width .. 'x' .. root.height .. ')')
eq(root.text, 'How it works: Arena', 'a small card: the full title when it fits (audit 25: never the card title alone)')
eq(root.ids.autoBox.visible, false, 'a small card: no check box')
eq(root.chaosMoved, true, 'its place is chosen: client_chaos_screenfit does not centre it over the window')
-- the "?" of a row names a widget inside the window: the card is placed by the window, not by the row
local row2 = widget('Row', wide)
row2.parentWidget, row2.x, row2.y, row2.width, row2.height = wide, 100, 50, 200, 30
show('arena', row2)
eq(root.x >= 83 + 395 and root.y >= 3 + 200, true, 'a row of the window: placed by the window (' .. root.x .. ',' .. root.y .. ')')
-- room beside it: the card at its own size, beside, clear of the HUD that client_chaos_screenfit lists (sandboxed
-- module global: modules.client_chaos_screenfit.hudRects)
screen.width, screen.height = 1280, 720
local hudAsked
modules = { client_chaos_screenfit = { hudRects = function(extra)
  hudAsked = extra
  return { { x = 925, y = 0, width = 355, height = 195, weight = 2, id = 'minimapWindow' },
           { x = 12, y = 12, width = 248, height = 84, weight = 3, id = 'chaosHud' } }
end } }
local arena = widget('ArenaWindow')
arena.parentWidget, arena.x, arena.y, arena.width, arena.height = screen, 240, 57, 500, 540
show('arena', arena)
eq(hudAsked and hudAsked[1].id, 'goalsTracker', 'the Next Goals tracker is HUD for the card')
eq(hudAsked and hudAsked[2].id, 'gameBottomPanel', 'the chat is HUD for the card')
eq(root.x >= 240 + 500, true, 'room on the right: beside the window (' .. root.x .. ')')
eq(root.y >= 195, true, 'under the minimap (' .. root.y .. ')')
eq(root.x + root.width <= 1280 and root.y + root.height <= 720, true, 'on the screen')
eq(root.width, 520, 'its own width'); eq(root.text, 'How it works: Arena', 'the full title')
eq(root.ids.autoBox.visible, true, 'the check box back')
eq(root.chaosNoFade, true, 'the card never fades (client_chaos_uifade left it see-through, third review 2026-12-10)')
eq(root.opacity, 1, 'the card shows whole at once')
-- no free side (Dungeons 938 wide, third review 2026-12-10): the window moves sideways the least, the card beside it
local function overlap(a, b)
  return math.min(a.x + a.width, b.x + b.width) > math.max(a.x, b.x) and math.min(a.y + a.height, b.y + b.height) > math.max(a.y, b.y)
end
local dung = widget('DungeonsWindow')
dung.parentWidget, dung.x, dung.y, dung.width, dung.height = screen, 171, 60, 938, 540
show('arena', dung)
eq(dung.x ~= 171, true, 'a window with no free side moved (' .. dung.x .. ')')
eq(dung.x >= 0 and dung.x + 938 <= 1280, true, 'and whole on the screen')
eq(overlap(root, dung), false, 'the card beside it, not over it')
eq(hudAsked, nil, 'the move is weighed against the core HUD only')
local placedBy = widget('DungeonsWindow')
placedBy.parentWidget, placedBy.x, placedBy.y, placedBy.width, placedBy.height = screen, 171, 60, 938, 540
placedBy.chaosMoved = true
show('arena', placedBy)
eq(placedBy.x, 171, 'a window the player placed never moves')
root.width, root.height = 520, 440
modules = nil
root.x, root.y = 380, 140
root.width, root.height = 520, 440
show('arena')
eq(root.x, 380, 'dock closed: centred again')
root.x = nil
show('arena')
eq(root.x, nil, 'never moved while no dock covers the screen')
eq(showForGoal('wb1'), true, 'showForGoal')
eq(root.text, 'How it works: Boss Spawns', 'boss card title')
local row = widget('GoalRow')
eq(attachGoal(row, 'tower10').parent, row, 'goal row button')
local gb = attachGoal(row, 'tower10')
eq(gb.anchors[1][1], AnchorBottom, 'a row without a go button: the bottom corner')
row.ids.goButton = widget('ChaosKitButton', row)
gb = attachGoal(row, 'tower10')
eq(gb.anchors[2][2] == 'goButton' and gb.anchors[2][3] == AnchorLeft, true, 'left of the go button')
eq(gb.anchors[1][1], AnchorVerticalCenter, 'on the go button line')
row.ids.goButton.visible = false
eq(attachGoal(row, 'tower10').anchors[1][1], AnchorBottom, 'a hidden go button: the bottom corner')
eq(attachGoal(row, 'lvl300'), nil, 'no button for a level goal')

terminate()
eq(root.destroyed, true, 'terminate destroys the window')
eq(showForUnlock('tower'), false, 'after terminate nothing shows')

-- first open: the card opens by itself once per character and window, never with the setting off
local store = {}
saves = 0
g_settings = {
  exists = function(k) return store[k] ~= nil end,
  getBoolean = function(k) return store[k] == true end,
  set = function(k, v) store[k] = v end,
  getNode = function(k) return store[k] end,
  setNode = function(k, v) store[k] = v end,
  save = function() saves = saves + 1 end,
}
local handlers = {}
function connect(w, t) handlers[w] = t end
g_game = { getCharacterName = function() return 'Ash' end }
init()
eq(autoOn(), true, 'auto on by default')
hide()
local tower = widget('TowerWindow')
attach(tower, 'tower')
eq(root.visible, true, 'a visible window opens its card the first time')
eq(saves, 1, 'the seen mark is on disk at once (V41: a killed client brought the card back)')
hide()
tower:hide(); tower:show(); handlers[tower].onVisibilityChange(tower, true)
eq(root.visible, false, 'not the second time')
attach(tower, 'tower')
eq(root.visible, false, 'nor on a new attach')
local siege = widget('SiegeWindow')
siege.visible = false
attach(siege, 'siege')
eq(root.visible, false, 'a hidden window waits')
siege:show(); handlers[siege].onVisibilityChange(siege, true)
eq(root.visible, true, 'and opens its card when shown')
hide()
g_game = { getCharacterName = function() return 'Bo' end }
local before = saves
setAuto(false)
eq(autoOn(), false, 'setting off')
eq(saves, before + 1, 'the check box is on disk at once')
attach(widget('TowerWindow'), 'tower')
eq(root.visible, false, 'no card with the setting off')
setAuto(true)
attach(widget('TowerWindow'), 'tower')
eq(root.visible, true, 'another character gets its own first time')
hide()

-- a window of many pages (game_chaosinfo, O732 follow-up): the card of the page shown, none on a page without one
g_game = { getCharacterName = function() return 'Cy' end }
local info = widget('InfoWindow')
detach(info)
eq(info.howButton, nil, 'detach on a bare window: nothing')
attach(info, 'invasion')
eq(root.text, 'How it works: Invasions', 'the Events page opens its card the first time')
hide()
detach(info)
eq(info.howKey, nil, 'another page: no card key'); eq(info.howButton == nil, true, 'and no button')
info:hide(); info:show(); handlers[info].onVisibilityChange(info, true)
eq(root.visible, false, 'shown on a page with no card: no card')

-- O761: a window opened by itself (the Daily Reward at a first login, howQuiet) brings no card; the player's own opening does
g_game = { getCharacterName = function() return 'Di' end }
hide()
local daily = widget('DailyWindow')
daily.visible = false
attach(daily, 'tower')
daily.howQuiet = true
daily:show(); handlers[daily].onVisibilityChange(daily, true)
eq(root.visible, false, 'a window opened by itself: no card')
daily.howQuiet = nil
daily:hide(); daily:show(); handlers[daily].onVisibilityChange(daily, true)
eq(root.visible, true, 'the player opens it: the card, the first time')
hide()

-- V34: a window loaded visible and hidden by its module in the same call (the passive tree at login) brings no card;
-- the look at attach time runs one event later, the card stays due for the player's own opening
g_game = { getCharacterName = function() return 'Ev' end }
local queue = {}
scheduleEvent = function(fn) queue[#queue + 1] = fn end
local function run() local q = queue queue = {} for _, fn in ipairs(q) do fn() end end
hide()
local tree = widget('PassiveTreeWindow')
attach(tree, 'passive')
tree:hide()
run()
run()
eq(root.visible, false, 'built at login and hidden at once: no card')
tree:show(); handlers[tree].onVisibilityChange(tree, true)
run()
eq(root.visible, true, 'the player opens it: the card, the first time')
hide()
local open = widget('TowerWindow')
attach(open, 'tower')
run()
run()
eq(root.visible, true, 'a window still shown after the event: the card')
hide()
scheduleEvent = nil

-- the window the card explains moves or resizes: the card placed again (third review 2026-12-10)
g_game = { getCharacterName = function() return 'Fy' end }
hide()
local scr = widget('Root')
scr.width, scr.height = 1280, 720
root.parentWidget, root.width, root.height = scr, 520, 440
local mover = widget('ArenaWindow')
mover.parentWidget, mover.x, mover.y, mover.width, mover.height = scr, 240, 57, 500, 540
show('arena', mover)
local firstX = root.x
eq(firstX >= 740, true, 'beside the window (' .. tostring(firstX) .. ')')
eq(type(handlers[mover]) == 'table' and type(handlers[mover].onGeometryChange) == 'function', true, 'the window is watched')
mover.x = 700
handlers[mover].onGeometryChange(mover)
eq(root.x ~= firstX, true, 'moved: the card follows (' .. tostring(root.x) .. ')')
eq(overlap(root, mover), false, 'and stays off it')
hide()
handlers[mover].onGeometryChange(mover)
eq(root.visible, false, 'a hidden card stays hidden')
-- the card goes with the window it explains: left alone it held the focus and the character did not walk
show('arena', mover)
handlers[mover].onVisibilityChange(mover, true)
eq(root.visible, true, 'the window shown: the card stays')
handlers[mover].onVisibilityChange(mover, false)
eq(root.visible, false, 'the window closed: its card too')
show('arena')
handlers[mover].onVisibilityChange(mover, false)
eq(root.visible, true, 'a card of its own stays')
hide()

-- audit regression: onGameEnd connected to hide; terminate disconnects and clears howWatched so re-init re-hooks cleanly
do
  local fh = assert(io.open(dir .. 'howitworks.lua', 'r'))
  local src = fh:read('*a'); fh:close()
  eq(src:find('connect(g_game, { onGameEnd = hide })', 1, true) ~= nil, true, 'init connects g_game.onGameEnd to hide')
  eq(src:find('pcall(disconnect, g_game, { onGameEnd = hide })', 1, true) ~= nil, true, 'terminate disconnects g_game.onGameEnd')
  eq(src:find('entry.target.howWatched = nil', 1, true) ~= nil, true, 'terminate clears howWatched on watched targets')
  -- behavioral check: watch -> terminate -> init -> watch re-creates target handler
  local savedDisc = _G.disconnect
  _G.disconnect = function(w) handlers[w] = nil end
  g_game.getCharacterName = function() return 'Fy' end
  init()
  local target = widget('RewatchWin')
  target.howKey = 'arena'
  target.parentWidget, target.x, target.y, target.width, target.height = scr, 240, 57, 500, 540
  attach(target, 'arena')
  eq(target.howWatched, true, 'target marked watched')
  terminate()
  eq(target.howWatched, nil, 'terminate cleared target.howWatched')
  init()
  attach(target, 'arena')
  eq(target.howWatched, true, 're-init re-hooks target cleanly')
  hide()
  _G.disconnect = savedDisc
end

print(string.format('howitworks: %d checks, %d failed', count, fails))
if fails > 0 then os.exit(1) end
