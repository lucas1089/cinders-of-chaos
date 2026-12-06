-- Escape closes the top window (O889), the pure part of game_escclose (escclose.lua binds the key; esccloselogic_test.lua).
-- The windows are the hub menu windows that have a close control (escwindows.lua, written by
-- tools/ci/check_window_close.py --write). The widget calls go through a small table `api` so the test runs on fakes:
--   api.children(w) -> list in draw order (the last is on top), api.id(w), api.style(w), api.visible(w),
--   api.onEscape(w) -> function or nil, api.click(control, window), api.hide(w), api.escape(w).
-- No engine calls here. Lua 5.1 / LuaJIT and Lua 5.3.
EscCloseLogic = {}
local L = EscCloseLogic

L.CLOSE_STYLES = { ChaosCloseX = true, WindowCloseButton = true, CloseButton = true }
L.MAX_DEPTH = 6        -- a close control lies at most this deep in the window

function L.closable(list, id, style)
  if type(list) ~= 'table' then return false end
  return (id ~= nil and (list.ids or {})[id] == true) or (style ~= nil and (list.styles or {})[style] == true)
end

-- the top window Escape closes: the children of the root from the top down; the game root panel is walked into in its
-- place (its children lie under the windows on the root above it). nil = none open.
function L.top(api, list, root, gameRoot)
  local function walk(parent, depth)
    local kids = api.children(parent) or {}
    for i = #kids, 1, -1 do
      local w = kids[i]
      if api.visible(w) then
        if L.closable(list, api.id(w), api.style(w)) then return w end
        if w == gameRoot and depth == 0 then
          local found = walk(w, 1)
          if found then return found end
        end
      end
    end
    return nil
  end
  return walk(root, 0)
end

local function isCloseControl(api, w)
  if L.CLOSE_STYLES[api.style(w) or ''] then return true end
  local id = (api.id(w) or ''):lower()
  return id:find('close', 1, true) ~= nil or id:find('cancel', 1, true) ~= nil
end

-- the window's own close control (ChaosCloseX, a close or cancel button), breadth first; nil = none
function L.closeControl(api, window)
  local level = api.children(window) or {}
  for _ = 1, L.MAX_DEPTH do
    local nextLevel = {}
    for _, w in ipairs(level) do
      if api.visible(w) and isCloseControl(api, w) then return w end
      for _, c in ipairs(api.children(w) or {}) do nextLevel[#nextLevel + 1] = c end
    end
    if #nextLevel == 0 then break end
    level = nextLevel
  end
  return nil
end

-- how the window closes: its own onEscape, else a click on its close control (the module's own close function runs),
-- else it is hidden
function L.closeHow(api, window)
  if api.onEscape(window) then return 'escape' end
  if L.closeControl(api, window) then return 'click' end
  return 'hide'
end

-- what to do with one Escape press:
--   used    = a focused window saw the press already (g_ui.isUsedCallEscapeKey)
--   before  = {window, hasOnEscape} of the focused window before the press, when the engine told us (nil = unknown)
--   top     = the top closable window now (nil = none)
-- -> 'close' (close `top`), 'consume' (the press was handled: stop the other bindings), 'none' (the stock Escape runs)
function L.decide(used, before, top, topHasOnEscape)
  if used then
    if before and before.hasOnEscape then return 'consume' end
    if top and not topHasOnEscape then return 'close' end
    return 'consume'
  end
  if top then return 'close' end
  return 'none'
end

-- one press, start to end: returns true when the press is taken (a window closed or already handled)
function L.press(api, list, root, gameRoot, used, before)
  local top = L.top(api, list, root, gameRoot)
  local what = L.decide(used, before, top, top and api.onEscape(top) ~= nil)
  if what == 'none' then return false, nil end
  if what == 'consume' then return true, nil end
  local how = L.closeHow(api, top)
  if how == 'escape' then
    api.escape(top)
  elseif how == 'click' then
    api.click(L.closeControl(api, top), top)
  else
    api.hide(top)
  end
  return true, how
end

return L
