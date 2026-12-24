-- client_chaos_sendpace: every protocol:sendExtendedOpcode of a Lua module goes through the pace of sendpace_core.lua (O1128,
-- client/MANIFEST.md). The engine looks the method up in the class table, so one replacement there reaches all modules.
-- The answer to the client guard's challenge is sent by the engine itself and never waits.
local real, owner, state, event

local function forget()
  if event then removeEvent(event) end
  event, owner, state = nil, nil, nil
end

local function tick()
  event = nil
  if not state then return end
  for _, item in ipairs(SendPace.due(state, g_clock.millis())) do
    real(owner, item[1], item[2])
  end
  if SendPace.waiting(state) > 0 then event = scheduleEvent(tick, SendPace.TICK_MS) end
end

local function send(protocol, opcode, buffer)
  if owner ~= protocol then -- a new session: what an old one still held is dropped with it
    forget()
    owner, state = protocol, SendPace.new(g_clock.millis())
  end
  if SendPace.offer(state, g_clock.millis(), { opcode, buffer }) then return real(protocol, opcode, buffer) end
  if not event then event = scheduleEvent(tick, SendPace.TICK_MS) end
end

-- for the live tests: sent, waited and the longest queue of this session
function getStats()
  return state and { sent = state.sent, waited = state.waited, most = state.most } or nil
end

function init()
  real = ProtocolGame.sendExtendedOpcode
  ProtocolGame.sendExtendedOpcode = send
  connect(g_game, { onGameEnd = forget })
end

function terminate()
  disconnect(g_game, { onGameEnd = forget })
  if ProtocolGame.sendExtendedOpcode == send then ProtocolGame.sendExtendedOpcode = real end
  forget()
end
