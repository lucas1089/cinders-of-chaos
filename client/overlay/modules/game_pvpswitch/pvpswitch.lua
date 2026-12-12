-- PvP by choice (O986, owner 2026-12-11): the PvP button at the bottom left of the game screen. In the beta a player
-- attacks or is attacked by a player only when both turned their PvP on; the arena, the battleground, the siege, the
-- Scorched Marches and guild wars keep their own rules. The chat fallback is "!pvp on" / "!pvp off".
-- Server: server/data/scripts/chaos/pvp_optin.lua, extended opcode 105 (JSON {action, data}).
--   client -> server  hello | set {on = true / false}
--   server -> client  state {e, on, p?, left?, cd?}
-- Pure helpers: pvpswitchview.lua (pvpswitchview_test.lua). Players with PvP on show a red name and [PvP] (game_nameplate).

local OPCODE = 105
local V = PvpSwitchView

local button
local state
local tickEvent

local function now() return g_clock.seconds() end

local function send(action, data)
  local protocol = g_game.getProtocolGame()
  if protocol then
    protocol:sendExtendedOpcode(OPCODE, json.encode({ action = action, data = data or {} }))
  end
end

local function stopTick()
  if tickEvent then removeEvent(tickEvent) tickEvent = nil end
end

local function render()
  if not button then return end
  if not V.visible(state) then
    stopTick()
    button:hide()
    return
  end
  local key, arg, color = V.label(state, now())
  button:setText(arg and tr(key, arg) or tr(key))
  button:setColor(color)
  button:setTooltip(tr(V.tooltip(state)))
  button:show()
  if V.ticking(state) and not tickEvent then
    tickEvent = cycleEvent(function()
      if not V.ticking(state) then stopTick() return end
      render()
    end, 1000)
  elseif not V.ticking(state) then
    stopTick()
  end
end

local function onMessage(protocol, opcode, buffer)
  local ok, msg = pcall(json.decode, buffer)
  if not ok or type(msg) ~= 'table' or msg.action ~= 'state' then return end
  state = V.parse(msg.data, now())
  render()
end

local function onClick()
  if not state then return end
  send('set', { on = V.clickWant(state) })
end

local function onGameStart()
  state = nil
  render()
  send('hello')
end

local function onGameEnd()
  state = nil
  stopTick()
  if button then button:hide() end
end

function init()
  button = g_ui.loadUI('pvpswitch', modules.game_interface.getMapPanel())
  button:hide()
  button.onClick = onClick
  ProtocolGame.registerExtendedOpcode(OPCODE, onMessage)
  connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  if g_game.isOnline() then onGameStart() end
end

function terminate()
  disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  pcall(ProtocolGame.unregisterExtendedOpcode, OPCODE)
  stopTick()
  if button then
    button:destroy()
    button = nil
  end
end
