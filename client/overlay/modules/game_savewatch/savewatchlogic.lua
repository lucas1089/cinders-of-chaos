-- Server save countdown and walk lock (O889), the pure part of game_savewatch (savewatch.lua draws it;
-- savewatchlogic_test.lua). The server (data/scripts/chaos/server_save.lua, extended opcode 175) sends:
--   save   {in = seconds to the save, lock = seconds of the walk lock, kind = "save" | "stop"}
--   locked {s = seconds left}   the walk lock began
--   clear  {}                   over without a shutdown
-- Times here are client milliseconds (g_clock.millis). No engine calls. Lua 5.1 / LuaJIT and Lua 5.3.
SaveWatchLogic = {}
local L = SaveWatchLogic

L.OPCODE = 175
L.TICK_MS = 250
L.SAVING_MS = 10000     -- the "server is saving" overlay stays at most this long after the save time with no word
                        -- (the server releases at 5 s, server_save_config.lua releaseSeconds; was 20 s, owner 2026-12-18)
L.TOAST_AT = { 300, 60, 30 }   -- a toast when the countdown first reaches one of these seconds (and at the first warning)

local function num(v)
  v = tonumber(v)
  if not v or v ~= v then return nil end
  return v
end

-- a new state from one message at `now` (ms); state nil = no countdown
function L.apply(state, msg, now)
  if type(msg) ~= 'table' then return state end
  local d = type(msg.data) == 'table' and msg.data or {}
  if msg.action == 'save' then
    local secs = num(d['in'])
    if not secs or secs < 0 or secs > 4 * 3600 then return state end
    local lock = math.max(0, math.min(num(d.lock) or 4, secs))
    local s = {
      saveAt = now + secs * 1000,
      lockAt = now + (secs - lock) * 1000,
      kind = d.kind == 'stop' and 'stop' or 'save',
      toasts = state and state.toasts or {},
      started = state and state.started or now,
      locked = state and state.locked or false,
    }
    return s
  elseif msg.action == 'locked' and state then
    local secs = num(d.s)
    state.locked = true
    if secs and secs >= 0 then
      state.saveAt = now + secs * 1000
      state.lockAt = math.min(state.lockAt, now)
    end
    return state
  elseif msg.action == 'clear' then
    return nil
  end
  return state
end

-- {phase = "none" | "count" | "lock" | "saving", left = whole seconds to the save, kind}
function L.view(state, now)
  if not state then return { phase = 'none', left = 0 } end
  local leftMs = state.saveAt - now
  if leftMs <= 0 then
    if -leftMs > L.SAVING_MS then return { phase = 'none', left = 0, expired = true } end
    return { phase = 'saving', left = 0, kind = state.kind }
  end
  local left = math.ceil(leftMs / 1000)
  if now >= state.lockAt or state.locked then return { phase = 'lock', left = left, kind = state.kind } end
  return { phase = 'count', left = left, kind = state.kind }
end

-- m:ss
function L.clock(seconds)
  seconds = math.max(0, math.floor(tonumber(seconds) or 0))
  return string.format('%d:%02d', math.floor(seconds / 60), seconds % 60)
end

-- the toast to show now: 'first' at the first warning, else the mark of L.TOAST_AT just reached, once; nil = none
function L.toast(state, view)
  if not state or view.phase ~= 'count' then return nil end
  local t = state.toasts
  if not t.first then
    t.first = true
    for _, mark in ipairs(L.TOAST_AT) do
      if view.left <= mark then t[mark] = true end
    end
    return 'first'
  end
  for _, mark in ipairs(L.TOAST_AT) do
    if view.left <= mark and not t[mark] then
      for _, m2 in ipairs(L.TOAST_AT) do
        if view.left <= m2 then t[m2] = true end
      end
      return mark
    end
  end
  return nil
end

-- the walk lock the client asks of the local player each tick (LocalPlayer:lockWalk ms), 0 = none
function L.lockMs(view)
  if view.phase == 'lock' or view.phase == 'saving' then return L.TICK_MS * 2 end
  return 0
end

-- the timer's margin-top in the game root panel: `base` (the style's own), or under the menu bar and the PvP zone HUD
-- when they reach lower (rects of the root panel's children; root: the panel's rect). Owner 2026-12-18: the timer lay
-- across the menu bar and the monster bar.
L.TIMER_GAP = 4
function L.timerTop(root, base, rects)
  local top = tonumber(base) or 0
  for _, r in ipairs(rects or {}) do
    if r and r.height and r.height > 0 and r.y < root.y + root.height / 3 then
      top = math.max(top, r.y + r.height - root.y + L.TIMER_GAP)
    end
  end
  return top
end

-- the timer and the overlay never take the keyboard (Discord bug 4, "Mensagem de server save trava o movimento por
-- teclado"): the engine focuses a new focusable child of its parent before the style's `focusable: false` applies, and
-- that setFocusable(false) gave the focus to another child (the chat line ate the walk keys). make() builds the widget;
-- the parent's focused child of before is focused again when it changed. Same rule as ChaosNotifyView.keepFocus.
function L.keepFocus(parent, make, reason)
  local before = parent and parent.getFocusedChild and parent:getFocusedChild() or nil
  local w = make()
  if before ~= nil and parent:getFocusedChild() ~= before and not before:isDestroyed() then
    parent:focusChild(before, reason)
  end
  return w
end

-- the timer's colour: calm, then hot in the last minute
function L.color(view)
  if view.phase ~= 'count' then return '#ff6b5a' end
  if view.left <= 60 then return '#ffb347' end
  return '#f3e7c9'
end

return L
