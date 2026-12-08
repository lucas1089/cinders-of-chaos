-- Pure helpers of the Ember Carnival (O923, game_carnaval; no client API), tested by carnavallogic_test.lua.
-- Server: server/data/scripts/chaos/carnaval.lua (ChaosOpcodes.carnaval). The offer keys are carnaval_config.lua `shop`
-- (server/tests/carnaval_test.lua holds the NAMES below to them). Times arrive as unix seconds; the carnival's clock is
-- Brasilia time, a fixed UTC-3 (L.UTC_OFFSET), so every date shown is the same for every player.
CarnavalLogic = {}
local L = CarnavalLogic

local function tr(s, ...) local g = (rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr) if g then return g(s, ...) end if select('#', ...) > 0 then return string.format(s, ...) end return s end -- i18n (client_chaos_locale)
local function lnum(text) local c = rawget(_G, 'ChaosLocale') if c and c.localize then return c.localize(text) end return text end

L.OPCODE = 134
L.UTC_OFFSET = -3 * 3600

-- King Momo's offers by key (pt-BR in client_chaos_locale/pt_br.lua)
L.NAMES = {
  mask = function() return tr('Crow Skull Mask (head piece)') end,
  crest = function() return tr('Feather Crest (head piece)') end,
  crown = function() return tr('Flower Crown (head piece)') end,
  cape = function() return tr('Petal Cape') end,
  fireworks = function() return tr('Fireworks') end,
  awakening = function() return tr('Orbs of Awakening') end,
  upheaval = function() return tr('Orb of Upheaval') end,
  whetstones = function() return tr('Whetstones') end
}

-- a finite number inside +-1e12, else nil (a bad payload never reaches os.date or %d)
local function finite(n)
  n = tonumber(n)
  if not n or n ~= n or n > 1e12 or n < -1e12 then return nil end
  return n
end
L.finite = finite

-- 1234567 -> "1,234,567" in English, "1.234.567" in pt-BR (ChaosLocale.localize)
function L.group(n)
  n = math.floor(finite(n) or 0)
  local s = tostring(n)
  local out = s:reverse():gsub('(%d%d%d)', '%1,'):reverse()
  out = out:gsub('^,', ''):gsub('^%-,', '-')
  return lnum(out)
end

-- 3725 -> "1:02:05", 95 -> "1:35"
function L.clock(seconds)
  seconds = math.max(0, math.floor(finite(seconds) or 0))
  local h, m, s = math.floor(seconds / 3600), math.floor(seconds % 3600 / 60), seconds % 60
  if h > 0 then return string.format('%d:%02d:%02d', h, m, s) end
  return string.format('%d:%02d', m, s)
end

-- a unix time as "05/02 00:00" in Brasilia time
function L.stamp(t)
  t = finite(t)
  if not t or t < 0 then return '' end
  return os.date('!%d/%m %H:%M', math.floor(t + L.UTC_OFFSET))
end

-- the server's clock now: the state's `now` moved by the seconds since it arrived
function L.serverNow(state, elapsed)
  return (type(state) == 'table' and finite(state.now) or 0) + math.max(0, finite(elapsed) or 0)
end

function L.windowLine(state)
  if type(state) ~= 'table' or not state.from then return '' end
  if state.open then
    return tr('Open until %s (Brasilia)', L.stamp(state.to))
  end
  return tr('Next carnival: %s to %s (Brasilia)', L.stamp(state.from), L.stamp(state.to))
end

function L.confeteLine(state)
  return tr('Confete: %s', L.group(type(state) == 'table' and state.c or 0))
end

function L.fireworksLine(state)
  return tr('Fireworks: %d', math.floor(math.max(0, finite(type(state) == 'table' and state.f or 0) or 0)))
end

function L.paradeLine(state, now)
  if type(state) ~= 'table' or not state.open then return '' end
  local nxt = finite(state.next)
  if not nxt then return tr('No more parades this carnival') end
  local left = nxt - (finite(now) or nxt)
  if left <= 0 then return tr('The parade is on: follow it to the end!') end
  return tr('Next parade in %s', L.clock(left))
end

function L.giftLine(state)
  if type(state) ~= 'table' or not state.open then return '' end
  return state.gift and tr("Today's parade gift: taken") or tr("Today's parade gift: waiting")
end

-- the HUD chip: "42 confete - parade 1:02:05"
function L.chip(state, now)
  if type(state) ~= 'table' or not state.open then return '' end
  local nxt = finite(state.next)
  local c = L.group(state.c or 0)
  if not nxt then return tr('%s confete', c) end
  local left = nxt - (finite(now) or nxt)
  if left <= 0 then return tr('%s confete - parade now!', c) end
  return tr('%s confete - parade %s', c, L.clock(left))
end

-- ---------------------------------------------------------------- the shop
function L.offerName(it)
  local f = type(it) == 'table' and L.NAMES[it.k]
  return f and f() or tr('Wares')
end

function L.offerCount(it)
  local c = type(it) == 'table' and finite(it.c) or 0
  return c > 1 and ('x' .. math.floor(c)) or ''
end

function L.price(it)
  return tr('%s confete', L.group(type(it) == 'table' and it.p or 0))
end

function L.icon(it)
  if type(it) ~= 'table' then return 0 end
  return math.max(0, math.floor(finite(it.id) or 0))
end

-- 'owned', 'confete' (too little), 'far' (not beside King Momo), 'shut' or 'ok' for the card's button
function L.cardState(it, state)
  if type(it) ~= 'table' or type(state) ~= 'table' then return 'shut' end
  if not state.open then return 'shut' end
  if it.own then return 'owned' end
  if (finite(state.c) or 0) < (finite(it.p) or 0) then return 'confete' end
  if not state.near then return 'far' end
  return 'ok'
end

function L.items(state)
  local out = {}
  if type(state) ~= 'table' or type(state.shop) ~= 'table' then return out end
  for _, it in ipairs(state.shop) do
    if type(it) == 'table' and type(it.k) == 'string' and it.k ~= '' then
      out[#out + 1] = it
      if #out == 12 then break end
    end
  end
  return out
end

-- ---------------------------------------------------------------- messages
function L.stateMessage() return { action = 'state', data = {} } end
function L.fireMessage() return { action = 'fire', data = {} } end
function L.buyMessage(key)
  if type(key) ~= 'string' or key == '' then return nil end
  return { action = 'buy', data = { k = key } }
end
