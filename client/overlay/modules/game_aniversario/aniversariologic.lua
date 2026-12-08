-- Pure helpers of the Cinders Anniversary window (O925, game_aniversario; no client API), tested by aniversariologic_test.lua.
-- Server: server/data/scripts/chaos/aniversario.lua (ChaosOpcodes.aniversario), aniversario_core.lua A.payload:
--   state {on, y, left, wait, gift, big, tok, cos, own, price, offers [{k, p, n}], near, mem {first, lvl, lv, guild}, bossAt,
--          show}
-- The offer keys are aniversario_config.lua `shop` (server/tests/aniversario_test.lua holds NAMES below to them).
AniversarioLogic = {}
local L = AniversarioLogic

local function tr(s, ...) local g = (rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr) if g then return g(s, ...) end if select('#', ...) > 0 then return string.format(s, ...) end return s end -- i18n (client_chaos_locale)

L.OPCODE = 148

-- the offers of the candle tokens by key (pt-BR in client_chaos_locale/pt_br.lua)
L.NAMES = {
  awakening = function() return tr('3 Orbs of Awakening') end,
  upheaval = function() return tr('Orb of Upheaval') end,
  whetstones = function() return tr('2 Whetstones') end
}

function L.lang()
  local c = rawget(_G, 'ChaosLocale')
  return c and c.lang or 'en'
end

-- 1 -> "1st" (English), "1º" (pt-BR)
function L.ordinal(n, lang)
  n = math.floor(tonumber(n) or 0)
  if (lang or L.lang()) == 'pt-BR' then
    return n .. 'º'
  end
  local h = n % 100
  local suffix = 'th'
  if h < 11 or h > 13 then
    local d = n % 10
    suffix = d == 1 and 'st' or (d == 2 and 'nd' or (d == 3 and 'rd' or 'th'))
  end
  return n .. suffix
end

-- "1st Anniversary" / "1º Aniversário"
function L.yearTitle(d)
  local y = type(d) == 'table' and tonumber(d.y) or 0
  if not y or y < 1 then return tr('Cinders Anniversary') end
  return tr('%s Anniversary', L.ordinal(y))
end

function L.candleName(y)
  return tr('%s Year Candle', L.ordinal(y))
end

-- 600000 -> "6d 22h", 7500 -> "2h 05m", 95 -> "1m 35s"
function L.span(seconds)
  seconds = math.max(0, math.floor(tonumber(seconds) or 0))
  local d, h = math.floor(seconds / 86400), math.floor(seconds % 86400 / 3600)
  local m, s = math.floor(seconds % 3600 / 60), seconds % 60
  if d > 0 then return string.format('%dd %02dh', d, h) end
  if h > 0 then return string.format('%dh %02dm', h, m) end
  return string.format('%dm %02ds', m, s)
end

-- the countdown line; `elapsed` seconds since the state came
function L.countdown(d, elapsed)
  if type(d) ~= 'table' then return '' end
  elapsed = tonumber(elapsed) or 0
  if d.on then
    if not d.left then return '' end
    return tr('Ends in %s', L.span(d.left - elapsed))
  end
  if d.wait then return tr('Opens in %s', L.span(d.wait - elapsed)) end
  return tr('The anniversary is not open now')
end

-- 'take', 'taken', 'far' or 'shut'
function L.giftState(d)
  if type(d) ~= 'table' or not d.on then return 'shut' end
  if not d.gift then return 'taken' end
  if not d.near then return 'far' end
  return 'take'
end

function L.giftLabel(d)
  local s = L.giftState(d)
  if s == 'taken' then return tr('Gift taken today') end
  if s == 'shut' then return tr('No gift now') end
  if d.big then return tr('Take the anniversary day gift') end
  return tr("Take today's gift")
end

function L.giftHint(d)
  local s = L.giftState(d)
  if s == 'far' then return tr("The Celebrant waits beside Cinderhold's temple") end
  if s == 'taken' then return tr('A new gift waits tomorrow') end
  if s == 'take' and d.big then return tr('The anniversary day: a bigger gift') end
  if s == 'take' then return tr('Once a day, up to two characters of an account') end
  return ''
end

function L.tokens(d)
  return tr('Candle tokens: %d', math.floor(tonumber(type(d) == 'table' and d.tok) or 0))
end

function L.offerName(o, d)
  if type(o) ~= 'table' then return tr('Offer') end
  if o.k == 'cosmetic' then return L.candleName(type(d) == 'table' and d.y or 0) end
  local f = L.NAMES[o.k]
  return f and f() or tr('Offer')
end

function L.price(o)
  return tr('%d tokens', math.floor(tonumber(type(o) == 'table' and o.p) or 0))
end

-- 'owned', 'far', 'tokens' or 'buy'
function L.offerState(o, d)
  if type(o) ~= 'table' or type(d) ~= 'table' then return 'tokens' end
  if o.k == 'cosmetic' and d.own then return 'owned' end
  if (tonumber(d.tok) or 0) < (tonumber(o.p) or 0) then return 'tokens' end
  if not d.near then return 'far' end
  return 'buy'
end

function L.offers(d)
  if type(d) ~= 'table' or type(d.offers) ~= 'table' then return {} end
  return d.offers
end

-- the Memória board: three rows {label, value}
function L.memoria(d)
  local m = type(d) == 'table' and type(d.mem) == 'table' and d.mem or {}
  local nobody = tr('Nobody yet')
  local level = nobody
  if m.lvl then
    level = m.lv and tr('%s, level %d', m.lvl, math.floor(tonumber(m.lv) or 0)) or m.lvl
  end
  return {
    { label = tr('First Ember'), value = m.first or nobody },
    { label = tr('Flame of the Year'), value = level },
    { label = tr('Guild of the Year'), value = m.guild or nobody }
  }
end

function L.bossLine(d)
  if type(d) ~= 'table' or not d.on then return '' end
  local at = d.bossAt or '20:00'
  if d.big then return tr('The anniversary boss comes today at %s', at) end
  return tr('The anniversary boss came on the first day at %s', at)
end

function L.buffLine()
  return tr('Experience +25%, loot +15% for everybody')
end

function L.stateMessage() return { action = 'state', data = {} } end
function L.giftMessage() return { action = 'gift', data = {} } end
function L.buyMessage(k) return { action = 'buy', data = { k = tostring(k or '') } } end
