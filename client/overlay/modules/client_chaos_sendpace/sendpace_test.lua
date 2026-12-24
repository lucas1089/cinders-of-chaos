-- luajit client/overlay/modules/client_chaos_sendpace/sendpace_test.lua (from the repo root; also lua5.3)
local DIR = 'client/overlay/modules/client_chaos_sendpace/'
local now, events, wire, handlers = 1000, {}, {}, {}
g_clock = { millis = function() return now end }
g_game = {}
function connect(_, t) for k, f in pairs(t) do handlers[k] = f end end
function disconnect(_, t) for k in pairs(t) do handlers[k] = nil end end
function scheduleEvent(f, ms) local e = { f = f, at = now + ms }; events[#events + 1] = e; return e end
function removeEvent(e) e.off = true end
ProtocolGame = { sendExtendedOpcode = function(p, op, text) wire[#wire + 1] = { now, p, op, text } end }
local stock = ProtocolGame.sendExtendedOpcode
dofile(DIR .. 'sendpace_core.lua')
dofile(DIR .. 'sendpace.lua')
init()
local function run(ms)
  for _ = 1, ms do
    now = now + 1
    local due = {}
    for i = #events, 1, -1 do
      if events[i].off then table.remove(events, i)
      elseif events[i].at <= now then due[#due + 1] = table.remove(events, i) end
    end
    for _, e in ipairs(due) do e.f() end
  end
end
local function most() -- packets in the worst second, wherever it starts
  local m = 0
  for i = 1, #wire do
    local n = 0
    for j = i, #wire do if wire[j][1] < wire[i][1] + 1000 then n = n + 1 end end
    m = math.max(m, n)
  end
  return m
end

local a = setmetatable({}, { __index = ProtocolGame })
for i = 1, 90 do a:sendExtendedOpcode(i, 't' .. i) end
assert(#wire == SendPace.BURST, 'the burst goes out at once')
assert(getStats().most == 90 - SendPace.BURST)
run(500)
a:sendExtendedOpcode(91, 't91') -- asked while others wait: behind them
run(4000)
assert(#wire == 91, 'every request arrives: ' .. #wire)
for i, w in ipairs(wire) do assert(w[2] == a and w[3] == i and w[4] == 't' .. i, 'in the order they were asked') end
assert(most() <= SendPace.BURST + SendPace.RATE and most() <= 40, 'under the server limit of 50: ' .. most())
assert(#events == 0, 'no timer runs with nothing to send')

run(2000)
wire = {}
a:sendExtendedOpcode(1, 'play')
assert(#wire == 1, 'in play a request leaves at once')

-- a logout drops what waits; the next session starts with its own burst and never gets an old request
for i = 1, 60 do a:sendExtendedOpcode(i, 'old') end
handlers.onGameEnd()
wire = {}
run(1000)
assert(#wire == 0, 'nothing is sent after the logout')
local b = setmetatable({}, { __index = ProtocolGame })
for i = 1, 30 do b:sendExtendedOpcode(i, 'new') end
run(2000)
assert(#wire == 30)
for _, w in ipairs(wire) do assert(w[2] == b and w[4] == 'new') end

terminate()
assert(ProtocolGame.sendExtendedOpcode == stock and handlers.onGameEnd == nil, 'the stock method is back')
print('sendpace_test: OK')
