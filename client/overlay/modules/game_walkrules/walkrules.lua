-- Walk rules of the server (O1005, owner 2026-12-13): a player's diagonal step takes the time of a straight one on the
-- server while its config.lua playerDiagonalSameStep is on (src-patch 0101, the default). The engine (base patch 0251,
-- chaosdiagstep.h) predicts the step time with g_game.setChaosDiagonalSameStep; without the server's word it keeps 7/5
-- (base patch 0029), so an older server is walked as before. Nothing to see: no window, no text.
-- Server: server/data/scripts/chaos/freestep.lua, extended opcode 112 (JSON {action, data}).
--   client -> server  hello
--   server -> client  state {d = 1 | 0}   (at login, on hello, to everyone when the key changes)
-- Pure helpers: walkrules_core.lua (walkrules_core_test.lua).

local OPCODE = 112
local W = WalkRulesCore

local function send(action)
  local protocol = g_game.getProtocolGame()
  if protocol then
    protocol:sendExtendedOpcode(OPCODE, json.encode({ action = action, data = {} }))
  end
end

local function onMessage(protocol, opcode, buffer)
  local ok, msg = pcall(json.decode, buffer)
  if not ok then return end
  local on = W.parse(msg)
  if on ~= nil then
    W.apply(g_game, on)
  end
end

local function onGameStart()
  W.apply(g_game, false) -- 7/5 until this server says otherwise
  send('hello')
end

local function onGameEnd()
  W.apply(g_game, false)
end

function init()
  ProtocolGame.registerExtendedOpcode(OPCODE, onMessage)
  connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  if g_game.isOnline() then onGameStart() end
end

function terminate()
  disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  pcall(ProtocolGame.unregisterExtendedOpcode, OPCODE)
  W.apply(g_game, false)
end
