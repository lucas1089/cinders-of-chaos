-- Escape closes the top window (O889; client/MANIFEST.md "game_escclose"). One Escape binding, first in the list of
-- the root widget and of the game root panel, closes the topmost visible hub window that has a close control (the list
-- of escwindows.lua, written by tools/ci/check_window_close.py). It closes the window the way its module does: the
-- window's own onEscape, else a click on its X / Close / Cancel, else a hide. With no such window open the binding lets
-- the press go on and the stock Escape runs (stop all actions, the chat's own Escape). A window that answers Escape
-- itself while focused (UIWindow onEscape, the NPC talk, the trade window) keeps doing so: that press is not taken a
-- second time. On Android the client sends the back button as Escape, so back closes the top window the same way.
-- Rules: esccloselogic.lua (esccloselogic_test.lua). Not run in a client.
local L = EscCloseLogic
local LIST = EscCloseWindows

local bound = {}
local before = nil          -- the focused window before the press, when g_ui.onKeyDown told us
local prevOnKeyDown = nil
local reported = {}

local function warn(name, err)
  if not reported[name] then
    reported[name] = true
    g_logger.warning('[escclose] ' .. name .. ': ' .. tostring(err))
  end
end

local function styleOf(w)
  local ok, s = pcall(function() return w:getStyleName() end)
  if ok and s and s ~= '' then return s end
  return nil
end

local api = {
  children = function(w) return w:getChildren() end,
  id = function(w) return w:getId() end,
  style = styleOf,
  visible = function(w) return w:isVisible() and not w:isDestroyed() end,
  onEscape = function(w) return w.onEscape end,
  escape = function(w) signalcall(w.onEscape, w) end,
  click = function(w, window)
    if w.onClick then signalcall(w.onClick, w) else window:hide() end
  end,
  hide = function(w) w:hide() end,
}

local function gameRoot()
  local gi = modules.game_interface
  return gi and gi.getRootPanel and gi.getRootPanel() or nil
end

local function onEscape()
  if not g_game.isOnline() then return false end
  local used = g_ui.isUsedCallEscapeKey and g_ui.isUsedCallEscapeKey() or false
  local ok, taken = pcall(L.press, api, LIST, rootWidget, gameRoot(), used, before)
  before = nil
  if not ok then
    warn('press', taken)
    return false
  end
  if taken and g_ui.setCallEscapeKey then g_ui.setCallEscapeKey(true) end -- Stop All Actions skips this press
  return taken
end

-- first in the widget's Escape list, so a closed window stops the stock bindings that come after it
local function bindFirst(widget)
  if not widget or bound[widget] then return end
  g_keyboard.bindKeyDown('Escape', onEscape, widget)
  bound[widget] = true
  local combos = widget.boundKeyDownCombos
  for key, slots in pairs(combos or {}) do
    if type(slots) == 'table' then
      for i = #slots, 2, -1 do
        if slots[i] == onEscape then
          table.remove(slots, i)
          table.insert(slots, 1, onEscape)
        end
      end
    end
  end
end

-- the focused window before the press reaches the focus chain (g_ui.onKeyDown runs first, corelib globals.lua)
local function snapshot(...)
  local f = rootWidget and rootWidget:getFocusedChild()
  if f and L.closable(LIST, f:getId(), styleOf(f)) then
    before = { window = f, hasOnEscape = f.onEscape ~= nil }
  else
    before = nil
  end
  if prevOnKeyDown then return prevOnKeyDown(...) end
end

local function onGameStart()
  bindFirst(rootWidget)
  bindFirst(gameRoot())
end

function init()
  if type(g_ui.onKeyDown) == 'function' then
    prevOnKeyDown = g_ui.onKeyDown
    g_ui.onKeyDown = function(...)
      local ok, res = pcall(snapshot, ...)
      if not ok then warn('snapshot', res) end
      return res
    end
  end
  connect(g_game, { onGameStart = onGameStart })
  onGameStart()
end

function terminate()
  disconnect(g_game, { onGameStart = onGameStart })
  for widget in pairs(bound) do
    pcall(g_keyboard.unbindKeyDown, 'Escape', onEscape, widget)
  end
  bound = {}
  if prevOnKeyDown then
    g_ui.onKeyDown = prevOnKeyDown
    prevOnKeyDown = nil
  end
end

-- the press itself, for another input than the keyboard (game_gamepad, O1118): -> true when a window was closed
function pressEscape()
  before = nil
  return onEscape() == true
end

-- a window closed as Escape would close it (client_chaos_screenfit: another one opens on its side)
function closeWindow(w)
  local how = L.closeHow(api, w)
  if how == 'escape' then api.escape(w)
  elseif how == 'click' then api.click(L.closeControl(api, w), w)
  else api.hide(w) end
  return not w:isDestroyed() and not w:isVisible() or w:isDestroyed()
end

-- for the terminal: the window Escape would close now
function topWindow()
  local w = L.top(api, LIST, rootWidget, gameRoot())
  return w and w:getId() or nil
end
