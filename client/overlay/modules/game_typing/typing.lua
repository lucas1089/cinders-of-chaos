-- The typing sign (O1117, client/MANIFEST.md): a small balloon with three dots over the head of a player who writes in the
-- local chat. The chat line is looked at four times a second; only "writing" and "stopped" go to the server (signals.lua), never
-- the text. One switch for both ways, on the Layout page of Settings: off hides the others' signs and sends nothing.
-- game_mapmarkers owns the opcode: it hands the messages to onTyping and sends ours with sendSignal. Rules: typing_core.lua.
local C = TypingCore
local signs, widgets, mine = {}, {}, {}
local on, pollEvent, tickEvent, handlers = true, nil, nil, {}

local function alive(w) return w and not w:isDestroyed() end
local function now() return g_clock.millis() end

local function clear()
  for _, w in pairs(widgets) do if alive(w) then w:destroy() end end
  signs, widgets = {}, {}
end

-- the text of the chat line while it goes to the local chat, else nil
local function line()
  local console = modules.game_console
  local chat = console and console.g_chat
  local edit = chat and chat.textEdit
  if not alive(edit) or not edit:isEnabled() then return nil end
  local tab = chat:getCurrentTab()
  if not tab or not tab.isLocalChat or not tab:isLocalChat() then return nil end
  return edit:getText()
end

local function tell(state)
  local mm = modules.game_mapmarkers
  if mm and mm.sendSignal then mm.sendSignal('typing', { on = state }) end
end

local function poll()
  pollEvent = scheduleEvent(poll, C.POLL_MS)
  if not on or not g_game.isOnline() then return end
  local ok, text = pcall(line)
  local say = C.look(mine, ok and text or nil, now())
  if say ~= nil then tell(say) end
end

local function tick()
  tickEvent = nil
  local t = now()
  local left = C.prune(signs, t)
  for i, w in pairs(widgets) do
    if not signs[i] then
      if alive(w) then w:destroy() end
      widgets[i] = nil
    end
  end
  if left == 0 or not on then return end
  local S = modules.game_mapmarkers.MapSpot
  local f = S and S.frame()
  local me = f and f.me:getPosition()
  for i in pairs(signs) do
    local c = f and g_map.getCreatureById(i)
    local p = c and not c:isRemoved() and c:getPosition() and c:getPosition().z == me.z and S.name(f, c)
    local w = widgets[i]
    local iw, ih = C.size(f and f.stretch)
    if p and S.shown(f, p.x, p.y - ih, iw, ih) then
      if not alive(w) then
        w = g_ui.createWidget('TypingSign', f.map)
        widgets[i] = w
      end
      w:setSize({ width = iw, height = ih })
      w:setImageSource(C.image(t))
      w:setPosition({ x = p.x - math.floor(iw / 2), y = p.y - ih })
      w:show()
      w:raise()
    elseif alive(w) then
      w:hide()
    end
  end
  tickEvent = scheduleEvent(tick, 33)
end

-- ---------------------------------------------------------------- API
-- game_mapmarkers: a server message {i, on}
function onTyping(data)
  if not on then return end
  C.apply(signs, data, now())
  if not tickEvent then tickEvent = scheduleEvent(tick, 0) end
end

function isEnabled() return on end

function setEnabled(v)
  v = v == true
  if v == on then return end
  on = v
  g_settings.set('chaosTypingSign', on)
  if not on then
    if mine.told then tell(false) end
    mine = {}
    clear()
  end
end

function init()
  if g_settings.exists('chaosTypingSign') then on = g_settings.getBoolean('chaosTypingSign') end
  g_ui.importStyle('typing')
  handlers = { onGameEnd = function() mine = {} clear() end }
  connect(g_game, handlers)
  poll()
end

function terminate()
  disconnect(g_game, handlers)
  if pollEvent then removeEvent(pollEvent) pollEvent = nil end
  if tickEvent then removeEvent(tickEvent) tickEvent = nil end
  clear()
end
