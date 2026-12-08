-- Pure helpers of Ember Easter (O924, game_easter; no client API), tested by easterlogic_test.lua.
-- Server: server/data/scripts/chaos/easter_event.lua (ChaosOpcodes.easter). The offer keys are easter_event_config.lua
-- `shop` (server/tests/easter_event_test.lua holds the NAMES below to them).
EasterLogic = {}
local L = EasterLogic

local function tr(s, ...) local g = (rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr) if g then return g(s, ...) end if select('#', ...) > 0 then return string.format(s, ...) end return s end -- i18n (client_chaos_locale)

L.OPCODE = 143

-- Ovidia's offers by key (pt-BR in client_chaos_locale/pt_br.lua)
L.NAMES = {
  ears = function() return tr('Swift Ears (head piece)') end,
  flowers = function() return tr('Flower Crown (head piece)') end,
  petals = function() return tr('Petal Cape') end,
  dove = function() return tr('Dove Wing Capelet') end,
  footpetal = function() return tr('Petal Trail (footprints)') end,
  basket = function() return tr('Ember Basket') end,
  awakening = function() return tr('3 Orbs of Awakening') end,
  upheaval = function() return tr('Orb of Upheaval') end,
  whetstones = function() return tr('2 Whetstones') end
}

local function num(v) return tonumber(v) or 0 end

-- ---------------------------------------------------------------- the head
function L.windowLine(s)
  local w = type(s) == 'table' and type(s.w) == 'table' and s.w or nil
  if not w then return '' end
  local text = tr('%02d/%02d to %02d/%02d', num(w[1]), num(w[2]), num(w[3]), num(w[4]))
  if num(s.o) == 1 then return tr('Open: %s', text) end
  return tr('Next: %s of %d', text, num(w[5]))
end

function L.eggsLine(s)
  return tr('Ember eggs: %d', type(s) == 'table' and num(s.e) or 0)
end

function L.dropsLine(s)
  if type(s) ~= 'table' then return '' end
  return tr('Eggs from hunts today: %d / %d', num(s.d), num(s.dm))
end

function L.findsLine(s)
  if type(s) ~= 'table' then return '' end
  return tr('Hidden eggs found today: %d / %d', num(s.f), num(s.fm))
end

-- the boss line: hatched, announced or the daily hour
function L.bossLine(s)
  if type(s) ~= 'table' then return '' end
  local b = s.b
  if type(b) == 'table' and b.st == 'up' then
    return tr('Ancestral Egg: hatched at %s (levels %d-%d)', tostring(b.n or '?'), num(b.l1), num(b.l2))
  end
  if type(b) == 'table' and b.st == 'soon' then
    return tr('Ancestral Egg: %s (levels %d-%d) at %02d:%02d', tostring(b.n or '?'), num(b.l1), num(b.l2), num(s.h), num(s.mi))
  end
  return tr('Ancestral Egg: every day at %02d:%02d in a random hunt', num(s.h), num(s.mi))
end

-- ---------------------------------------------------------------- the exchange
function L.offerName(it)
  local f = type(it) == 'table' and L.NAMES[it.k]
  return f and f() or tr('Gift')
end

function L.price(it)
  return tr('%d eggs', type(it) == 'table' and num(it.p) or 0)
end

-- 'owned', 'eggs' (too few), 'shut' (the event is closed) or 'ok' for the card's button
function L.cardState(it, s)
  if type(it) ~= 'table' then return 'shut' end
  if num(it.o) == 1 then return 'owned' end
  if type(s) ~= 'table' or num(s.o) ~= 1 then return 'shut' end
  if num(s.e) < num(it.p) then return 'eggs' end
  return 'ok'
end

function L.offers(s)
  local out = {}
  if type(s) ~= 'table' or type(s.of) ~= 'table' then return out end
  for _, it in ipairs(s.of) do
    if type(it) == 'table' and type(it.k) == 'string' and it.k ~= '' then
      out[#out + 1] = it
      if #out == 9 then break end
    end
  end
  return out
end

-- ---------------------------------------------------------------- messages
function L.refreshMessage() return { action = 'refresh', data = {} } end
function L.buyMessage(key)
  if type(key) ~= 'string' or key == '' then return nil end
  return { action = 'buy', data = { k = key } }
end
