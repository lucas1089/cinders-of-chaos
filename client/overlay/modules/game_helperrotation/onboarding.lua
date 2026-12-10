-- The first steps of a new character (owner design 2026-10-16: no tutorial island; client/MANIFEST.md "Helper
-- onboarding"). The server's welcome toast (game_chaosnotify, action "newplayer") carries openHelper = true and a hint
-- at a character's first login: the Helper window opens (modules.game_helper.toggle, as the top menu's Helper entry)
-- and its Auto setup button (autosetup_ui.lua) blinks with the hint under it, until it is clicked or for blinkMs.
-- Nothing is set up by itself: the player presses the button. Pure helpers (O.plan, O.blinkFrames) are tested by
-- onboarding_test.lua.
ChaosHelperOnboarding = ChaosHelperOnboarding or {}
local O = ChaosHelperOnboarding

O.HINT_ID = 'chaosOnboardingHint'
O.blinkMs = 12000
O.stepMs = 400
O.GOLD = '#ffd040'

-- what to do for a message: nil (not ours) or {toggle = bool (the window is hidden), hint = text}
function O.plan(data, windowVisible, fallbackHint)
  if type(data) ~= 'table' or not data.openHelper then return nil end
  local hint = type(data.hint) == 'string' and data.hint ~= '' and data.hint or fallbackHint
  return { toggle = not windowVisible, hint = hint }
end

-- the blink: one frame per stepMs over blinkMs, alternating gold and the button's own colour, ending on its own
function O.blinkFrames(blinkMs, stepMs)
  local n = math.max(0, math.floor((blinkMs or 0) / math.max(1, stepMs or 1)))
  if n % 2 == 1 then n = n + 1 end
  local frames = {}
  for i = 1, n do frames[i] = (i % 2 == 1) end
  return frames
end

-- Where the hint sits (V41 / V42, seen in a client: the hint grew right from the button's left edge, out of the Helper
-- window and over the minimap). Its right edge is the button's right edge, so it grows left over the window's own header;
-- a hint wider than the room from the window's inner left edge to there wraps to that width. All numbers are screen x:
-- textW the hint's one-line width, innerLeft the window's content left edge, buttonRight the button's right edge.
-- Returns {width, wrap}: the label's width and whether it wraps (one line when it fits).
function O.hintFit(textW, innerLeft, buttonRight)
  textW, innerLeft, buttonRight = tonumber(textW) or 0, tonumber(innerLeft) or 0, tonumber(buttonRight) or 0
  local room = math.max(40, buttonRight - innerLeft)
  if textW <= room then return { width = textW, wrap = false } end
  return { width = room, wrap = true }
end

-- F49 (O775, seen in a client): inside the window the hint grew up from the button over the window's title bar and touched
-- its top border. The hint now lies on the screen ABOVE the window it points at, HINT_GAP px clear of its top border,
-- right edge on the button's right edge, on a dark plate; with no room above it goes HINT_GAP below the window, and it
-- never leaves the screen (HINT_MARGIN from each edge). All numbers are screen pixels:
--   winTop, winBottom  the window's outer top and bottom     right  the button's right edge
--   w, h               the hint's size                        screenW, screenH  the root widget's size
--   avoid              optional {x, y, width, height}: the hub menu bar; above the window the hint must not touch it
--                      (UI tour review 2026-12-08: a window high on the screen put the hint over the menu's icons)
-- Returns {x, y, above}: the hint's top left corner and whether it sits above the window.
O.HINT_GAP = 6
O.HINT_MARGIN = 4

local function overlaps(x, y, w, h, r)
  return type(r) == 'table' and x < r.x + r.width and r.x < x + w and y < r.y + r.height and r.y < y + h
end

-- UI tour 2026-12-10: screenfit puts the Helper right under the menu bar, so the hint went below the window: over the
-- hotbar on 1280 x 720, on the window's bottom frame on 960 x 540. With no room above, the hint now sits inside the
-- window's own footer when it fits there: `foot` = {x, y, width, height, textRight}, the footer row in screen pixels and
-- the right edge of the status text in it. The hint lies right-aligned in the row, HINT_GAP clear of the text and of the
-- row's right end, centred on the row; it fits only when it is no taller than the row. Then {x, y, above = false,
-- inFoot = true}; else below the window as before.
function O.footPlace(foot, w, h)
  if type(foot) ~= 'table' then return nil end
  local fx, fy = tonumber(foot.x), tonumber(foot.y)
  local fw, fh = tonumber(foot.width), tonumber(foot.height)
  if not (fx and fy and fw and fh) then return nil end
  local gap = O.HINT_GAP
  if h > fh or w <= 0 then return nil end
  local x = fx + fw - gap - w
  local textRight = tonumber(foot.textRight) or fx
  if x < textRight + gap or x < fx then return nil end
  return { x = x, y = fy + math.floor((fh - h) / 2), above = false, inFoot = true }
end

function O.hintPlace(winTop, winBottom, right, w, h, screenW, screenH, avoid, foot)
  local gap, m = O.HINT_GAP, O.HINT_MARGIN
  w, h = math.max(0, tonumber(w) or 0), math.max(0, tonumber(h) or 0)
  screenW, screenH = tonumber(screenW) or 0, tonumber(screenH) or 0
  local x = (tonumber(right) or 0) - w
  x = math.max(m, math.min(x, screenW - m - w))
  local y, above = (tonumber(winTop) or 0) - gap - h, true
  if y < m or overlaps(x, y, w, h, avoid) then
    local inFoot = O.footPlace(foot, w, h)
    if inFoot then return inFoot end
    y, above = (tonumber(winBottom) or 0) + gap, false
    if y + h > screenH - m then y = math.max(m, screenH - m - h) end
  end
  return { x = x, y = y, above = above }
end

local blinkEvent = nil

local function stop()
  if blinkEvent then removeEvent(blinkEvent) blinkEvent = nil end
  local root = g_ui and g_ui.getRootWidget()
  local hint = root and root:recursiveGetChildById(O.HINT_ID)
  if hint then hint:destroy() end
  local b = root and ChaosAutoSetupUI and root:recursiveGetChildById(ChaosAutoSetupUI.BUTTON_ID)
  if b and b.chaosOnboardColor then b:setColor(b.chaosOnboardColor) b.chaosOnboardColor = nil end
end
O.stop = stop

local function helperWindow()
  local root = g_ui.getRootWidget()
  return root and root:recursiveGetChildById('helperWindow')
end

-- open the Helper on its Auto setup button (data: the toast's message)
function O.open(data)
  local win = helperWindow()
  local p = O.plan(data, win ~= nil and win:isVisible(), tr('Set up your helper in one click'))
  if not p then return false end
  if p.toggle then
    local m = modules.game_helper
    if not (m and m.toggle) then return false end
    pcall(m.toggle)
    win = helperWindow()
  end
  if not win then return false end
  if win.raise then win:raise() end
  if win.focus then win:focus() end
  if not (ChaosAutoSetupUI and ChaosAutoSetupUI.addButton and ChaosAutoSetupUI.addButton()) then return false end
  local b = win:recursiveGetChildById(ChaosAutoSetupUI.BUTTON_ID)
  if not b then return false end
  stop()
  -- on the root, above the window (O.hintPlace): a child of the window was drawn over its title bar
  local root = g_ui.getRootWidget()
  local hint = g_ui.createWidget('Label', root)
  hint:setId(O.HINT_ID)
  hint:setText(p.hint)
  hint:setColor(O.GOLD)
  hint:setBackgroundColor('#0c0a0ce0')
  hint:setBorderWidth(1)
  hint:setBorderColor('#6a5632')
  hint:setPadding(3)
  hint:setPhantom(true)
  hint:setTextAutoResize(true)
  -- as wide as the window at most: grows left from the button's right edge, wraps when wider (O.hintFit)
  pcall(function()
    local fit = O.hintFit(hint:getTextSize().width + 8, win:getX() + win:getPaddingLeft(), b:getX() + b:getWidth())
    if fit.wrap then
      hint:setTextAutoResize(false)
      hint:setTextWrap(true)
      hint:setTextAlign(AlignRight)
      hint:setWidth(fit.width)
      if hint.setTextVerticalAutoResize then hint:setTextVerticalAutoResize(true) end
    end
  end)
  local function place()
    if hint:isDestroyed() or win:isDestroyed() or b:isDestroyed() then return end
    hint:setVisible(win:isVisible())
    local r, rs = win:getRect(), root:getSize()
    local okb, bar = pcall(function() return root:recursiveGetChildById('chaosMenuBar') end)
    local avoid = okb and bar and bar:isVisible() and bar:getRect() or nil
    local foot = nil
    pcall(function()
      local row, line = win:recursiveGetChildById('bottomRow'), win:recursiveGetChildById('statusLine')
      if row and row:isVisible() then
        local fr = row:getRect()
        local textRight = fr.x
        if line and line:isVisible() and line:getText() ~= '' then textRight = line:getX() + line:getTextSize().width end
        foot = { x = fr.x, y = fr.y, width = fr.width, height = fr.height, textRight = textRight }
      end
    end)
    local at = O.hintPlace(r.y, r.y + r.height, b:getX() + b:getWidth(), hint:getWidth(), hint:getHeight(), rs.width, rs.height,
      avoid, foot)
    hint:setPosition({ x = at.x, y = at.y })
    hint:raise()
  end
  pcall(place)
  b.chaosOnboardColor = b:getColor()
  local own = b.chaosOnboardColor
  local frames, i = O.blinkFrames(O.blinkMs, O.stepMs), 0
  -- the hint follows the window (moved, hidden) until the button is clicked; the blink ends on its own
  local function step()
    i = i + 1
    if b:isDestroyed() or hint:isDestroyed() then
      if not hint:isDestroyed() then hint:destroy() end
      blinkEvent = nil
      return
    end
    if i <= #frames then b:setColor(frames[i] and O.GOLD or own) end
    pcall(place)
    blinkEvent = scheduleEvent(step, O.stepMs)
  end
  step()
  local click = b.onClick
  b.onClick = function(...)
    stop()
    b.onClick = click
    if click then return click(...) end
  end
  return true
end

local function onGameEnd() stop() end

function O.init()
  connect(g_game, { onGameEnd = onGameEnd })
end

function O.terminate()
  disconnect(g_game, { onGameEnd = onGameEnd })
  stop()
end
