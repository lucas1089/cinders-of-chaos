-- Controller test: reuse of slot 1, manual dismissal, priority and stale timers.
local dir = arg[0]:match('^(.*/)') or ''
local now, pending, shown, titles = 0, {}, nil, {}
local function noop() end
function connect() end
function disconnect() end
function scheduleEvent(cb, delay)
  pending[#pending + 1] = {cb, now + delay}
end
local function advance(dt)
  now = now + dt
  local events = pending
  pending = {}
  for _, e in ipairs(events) do
    if e[2] <= now then e[1]() else pending[#pending + 1] = e end
  end
end
local W = {}
local function widget(style)
  return setmetatable({style = style}, {__index = function(_, key) return W[key] or noop end})
end
function W:hide() self.visible = false end
function W:show() self.visible = true end
function W:getId() return self.style end
function W:getWidth() return 100 end
-- the message wraps at 34 characters: 14 px the first line, 13 each next one (verdana-11px-rounded)
function W:getTextSize()
  local text = rawget(self, 'text')
  if self.style ~= 'ChaosNotifyText' or not text then return {width = 120, height = 20} end
  return {width = 230, height = 14 + 13 * (math.max(1, math.ceil(#text / 34)) - 1)}
end
function W:getRect() return {y = 0, height = 48} end
function W:addAnchor(a, target, b) if a == 4 and b == 4 and target == 'parent' then self.right = true end end
function W:setMarginRight(x) self.marginRight = x end
function W:setMarginTop(y) self.top = y end
local message -- the label of the last toast's text
function W:setText(text)
  if self.style == 'ChaosNotifyTitle' then titles[#titles + 1] = text end
  if self.style == 'ChaosNotifyText' then self.text, message = text, self end
end
function W:destroy() if shown == self then shown = nil end end
function W:isDestroyed() return false end
-- the engine's focus (Discord bug 4): a new focusable child takes its parent's focus, and setFocusable(false) on the
-- focused child hands the focus to another child (here the menu bar), not back to the game panel
function W:getFocusedChild() return self.focused end
function W:focusChild(c) self.focused = c end
function W:setFocusable(on)
  local p = self.parent
  if not on and p and p.focused == self then p.focused = p.other end
end
local root = widget('root')
local gamePanel, menuBar = widget('gameRootPanel'), widget('chaosMenuBar')
root.focused, root.other = gamePanel, menuBar
g_app = {isMobile = function() return false end}
modules = {game_interface = {getRootPanel = function() return root end}}
g_ui = {getRootWidget = function() return root end, createWidget = function(style, parent)
  local w = widget(style)
  if parent then w.parent = parent; parent.focused = w end
  if style == 'ChaosNotifyToast' then
    assert(not shown, 'two visible notifications')
    shown = w
  end
  return w
end}
AnchorHorizontalCenter, AnchorTop, AnchorRight = 6, 1, 4
g_clock = {millis = function() return now end}
g_game = {}
dofile(dir .. 'notifyview.lua')
dofile(dir .. 'notifications.lua')
init()
addNotification('INVASION', 'a')
addNotification('WORLD_EVENT', 'b')
addNotification('INVASION', 'c')
assert(shown and shown.right == true and shown.top == 6 and shown.marginRight == 8, 'top right in the toast strip (UI audit 2026-12-16)')
assert(#titles == 1 and titles[1] == 'INVASION')
assert(root.focused == gamePanel, 'a toast leaves the keyboard focus on the game panel (Discord bug 4: walk keys)')
advance(1000)
closeNotification()
assert(#titles == 2 and titles[2] == 'WORLD EVENT')
local second = shown
advance(8100)
assert(shown == second, 'timer of first message closed the second')
showDanger('warning')
assert(titles[3] == 'DANGER')
assert(root.focused == gamePanel, 'the server save warning leaves the walk keys to the game panel (Discord bug 4)')
advance(7100)
assert(titles[4] == 'WORLD EVENT')
closeNotification()
assert(titles[5] == 'INVASION')
advance(9100)
assert(not shown)
local covered = true
ChaosRightPanel = {isCovered = function() return covered end}
addNotification('WORLD_EVENT', 'hidden')
local pendingToast = shown
assert(shown.visible == false)
advance(20000)
covered = false
advance(100)
assert(shown == pendingToast and shown.visible == true)
advance(12000)
assert(not shown)
covered = true
addNotification('WORLD_EVENT','paused')
addNotification('GM_BROADCAST','urgent')
advance(100)
assert(shown.visible ~= false)
closeNotification()
assert(shown.visible == false)
closeNotification()
addNotification('INVASION', 'd')
assert(shown.visible ~= false)
closeNotification()
-- the level band of a campaign zone (server campaign.lua "levelhint"): informative, it waits under an open window and
-- shows when the last one closes; a danger warning in the same state would show at once
covered = true
json = json or {decode = function() return {action = 'levelhint', message = 'Fortaleza do Dizimo: recommended level 55 to 80'} end}
onExtendedOpcode(nil, 79, '{"action":"levelhint","message":"Fortaleza do Dizimo: recommended level 55 to 80"}')
assert(shown and shown.visible == false, 'the level hint waits under an open window')
assert(titles[#titles] == 'CAUTION', 'the level hint title')
local hint = shown
advance(5000)
assert(shown == hint and shown.visible == false, 'still waiting while the window is open')
covered = false
advance(100)
assert(shown == hint and shown.visible == true, 'shown when the last window closes')
closeNotification()
-- the title follows the language at the show, not at the load (pt-BR set after the module loaded)
tr = function(s) return s == 'CAUTION' and 'CUIDADO' or s end
addNotification('LEVEL_HINT', 'Campos de Varn: nivel recomendado 15 a 35')
assert(titles[#titles] == 'CUIDADO', 'the title in the language of the show: ' .. tostring(titles[#titles]))
tr = nil
onGameEnd()
addNotification('GM_BROADCAST', 'e')
local fresh = shown
advance(9050)
assert(fresh and fresh == shown)
closeNotification()
-- a compact toast (two lines) cuts its text at a word, not through a line (UI tour 2026-12-22), again after each measure
addNotification('ACHIEVEMENT', 'Welcome to the realm. Speak with Warden Ysolde in the camp to begin the main quest of the campaign.')
local cutText = rawget(message, 'text')
assert(#cutText <= 68 and cutText:sub(-2) == '..' and cutText:find('^Welcome to the realm'), 'cut to two lines: ' .. cutText)
advance(150)
assert(rawget(message, 'text') == cutText, 'the same after the later measure: ' .. tostring(rawget(message, 'text')))
closeNotification()
addNotification('ACHIEVEMENT', 'Two short words')
assert(rawget(message, 'text') == 'Two short words', 'a short text stays whole')
closeNotification()
terminate()
assert(not shown)
print('Notification queue OK')
