-- client_chaos_sendpace: the pace (O1128). Pure logic, tested by sendpace_test.lua.
-- The server closes a connection above maxPacketsPerSecond (50, every packet type, counted per clock second). About 130
-- modules send extended opcodes and dozens ask for their state when the game starts: 60 and more packets in one second.
-- BURST go out at once, the rest at RATE a second in the order they were asked. BURST + RATE is the most one second can
-- hold, which leaves 10 packets for the walk, the ping and the rest of the engine.
SendPace = {}
local P = SendPace
P.BURST = 20
P.RATE = 20
P.TICK_MS = 50

function P.new(now)
  return { tokens = P.BURST, at = now, first = 1, last = 0, items = {}, sent = 0, waited = 0, most = 0 }
end

local function refill(s, now)
  if now > s.at then s.tokens = math.min(P.BURST, s.tokens + (now - s.at) * P.RATE / 1000) end
  s.at = now
end

function P.waiting(s) return s.last - s.first + 1 end

-- true: send it now. false: it is kept and comes out of P.due later
function P.offer(s, now, item)
  refill(s, now)
  if P.waiting(s) == 0 and s.tokens >= 1 then
    s.tokens = s.tokens - 1
    s.sent = s.sent + 1
    return true
  end
  s.last = s.last + 1
  s.items[s.last] = item
  s.waited = s.waited + 1
  s.most = math.max(s.most, P.waiting(s))
  return false
end

-- the kept items that may go now, oldest first
function P.due(s, now)
  refill(s, now)
  local out = {}
  while P.waiting(s) > 0 and s.tokens >= 1 do
    out[#out + 1] = s.items[s.first]
    s.items[s.first] = nil
    s.first = s.first + 1
    s.tokens = s.tokens - 1
    s.sent = s.sent + 1
  end
  return out
end
