-- Pure helpers of the Ashen Rite (O920, game_ashrite; no client API), tested by ashritelogic_test.lua.
-- Server: server/data/scripts/chaos/ashrite.lua (ChaosOpcodes.ashRite). The offer keys are ashrite_config.lua
-- `pedlar.offers` (server/tests/ashrite_test.lua holds the NAMES below to them).
AshRiteLogic = {}
local L = AshRiteLogic

local function tr(s, ...) local g = (rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr) if g then return g(s, ...) end if select('#', ...) > 0 then return string.format(s, ...) end return s end -- i18n (client_chaos_locale)
local function lnum(text) local c = rawget(_G, 'ChaosLocale') if c and c.localize then return c.localize(text) end return text end

L.OPCODE = 132

-- Vesk's offers by key (pt-BR in client_chaos_locale/pt_br.lua)
L.NAMES = {
  essence = function() return tr('Ember Essence') end,
  essences = function() return tr('Bundle of Essences') end,
  upheaval = function() return tr('Upheaval Orbs') end,
  gilding = function() return tr('Gilding Orbs') end,
  awakening = function() return tr('Awakening Orbs') end,
  fate = function() return tr('Orb of Fate') end,
  rune = function() return tr('Socket Rune') end
}

-- 1234567 -> "1,234,567" in English, "1.234.567" in pt-BR (ChaosLocale.localize)
function L.group(n)
  n = math.floor(tonumber(n) or 0)
  local s = tostring(n)
  local out = s:reverse():gsub('(%d%d%d)', '%1,'):reverse()
  out = out:gsub('^,', ''):gsub('^%-,', '-')
  return lnum(out)
end

-- 95 -> "1:35"
function L.clock(seconds)
  seconds = math.max(0, math.floor(tonumber(seconds) or 0))
  return string.format('%d:%02d', math.floor(seconds / 60), seconds % 60)
end

-- ---------------------------------------------------------------- the HUD
function L.title(h)
  if type(h) ~= 'table' then return tr('Ashen Rite') end
  if h.st == 'boss' then return tr('The Ashborn') end
  if h.st == 'idle' then return tr('Ashen Rite') end
  return tr('Ring %d of %d', tonumber(h.d) or 0, tonumber(h.m) or 0)
end

function L.progress(h)
  if type(h) ~= 'table' then return 0 end
  local need = tonumber(h.n) or 0
  if h.st == 'boss' or h.st == 'choice' then return 100 end
  if need <= 0 then return 0 end
  return math.max(0, math.min(100, math.floor((tonumber(h.k) or 0) * 100 / need)))
end

function L.status(h)
  if type(h) ~= 'table' then return '' end
  if h.st == 'idle' then return tr('Light the brazier to begin') end
  if h.st == 'choice' then return tr('Ring cleared') end
  if h.st == 'boss' then return tr('Slay the Ashborn before the embers die') end
  return tr('%d / %d slain', tonumber(h.k) or 0, tonumber(h.n) or 0)
end

function L.timer(h)
  if type(h) ~= 'table' then return '' end
  return L.clock(h.t)
end

-- the clock turns red under 20 s
function L.urgent(h)
  return type(h) == 'table' and h.st ~= 'idle' and (tonumber(h.t) or 0) <= 20
end

-- ---------------------------------------------------------------- the choice
-- the lines of what the next ring adds
function L.nextLines(c)
  local nx = type(c) == 'table' and c.nx or nil
  if type(nx) ~= 'table' then return {} end
  local out = {
    tr('%d monsters to slay in %s', tonumber(nx.k) or 0, L.clock(nx.s)),
    tr('Up to %d at once, %d%% faster', tonumber(nx.a) or 0, tonumber(nx.sp) or 0),
    tr('%d%% Magic and %s%% Rare (more affixes)', tonumber(nx.mg) or 0, lnum(tostring(tonumber(nx.rr) or 0))),
    tr('Burst: %s gold', L.group(nx.g))
  }
  local extra = {}
  if (tonumber(nx.e) or 0) > 0 then extra[#extra + 1] = tr('%d essences', tonumber(nx.e)) end
  if (tonumber(nx.o) or 0) > 0 then extra[#extra + 1] = tr('%d orbs', tonumber(nx.o)) end
  if #extra > 0 then out[#out + 1] = table.concat(extra, ', ') end
  if nx.boss then out[#out + 1] = tr('Then the Ashborn rises') end
  return out
end

function L.deepenLabel(c)
  local d = type(c) == 'table' and type(c.nx) == 'table' and tonumber(c.nx.d) or 0
  return tr('Stoke: Ring %d', d)
end

function L.sealLabel(c)
  return tr('Seal: %s gold', L.group(type(c) == 'table' and c.seal or 0))
end

function L.choiceIntro(c)
  local d = type(c) == 'table' and tonumber(c.d) or 0
  return tr('Ring %d cleared. Stoke the fire for a harder ring and a richer burst, or seal the rite and keep what you have.', d)
end

-- ---------------------------------------------------------------- the summary
function L.summary(s)
  if type(s) ~= 'table' then return '' end
  local head
  if s.ok then
    head = tr('Rite sealed: %d rings', tonumber(s.d) or 0)
  elseif s.why == 'faded' then
    return tr('The circle faded')
  else
    head = tr('Rite failed after %d rings', tonumber(s.d) or 0)
  end
  return tr('%s. %s gold, %d essences, %d orbs in %d bursts', head, L.group(s.g), tonumber(s.e) or 0, tonumber(s.o) or 0,
    tonumber(s.b) or 0)
end

-- ---------------------------------------------------------------- Vesk
function L.offerName(it)
  local f = type(it) == 'table' and L.NAMES[it.k]
  return f and f() or tr('Wares')
end

function L.offerCount(it)
  local c = type(it) == 'table' and tonumber(it.c) or 0
  return c > 1 and ('x' .. c) or ''
end

function L.price(it)
  return tr('%s gold', L.group(type(it) == 'table' and it.p or 0))
end

-- 'sold', 'gold' (too poor) or 'ok' for the card's button
function L.cardState(it, gold)
  if type(it) ~= 'table' then return 'sold' end
  if it.sold then return 'sold' end
  if (tonumber(gold) or 0) < (tonumber(it.p) or 0) then return 'gold' end
  return 'ok'
end

function L.items(data)
  local out = {}
  if type(data) ~= 'table' or type(data.items) ~= 'table' then return out end
  for _, it in ipairs(data.items) do
    if type(it) == 'table' and type(it.k) == 'string' and it.k ~= '' then
      out[#out + 1] = it
      if #out == 6 then break end
    end
  end
  return out
end

function L.goldLeft(data)
  return tr('Your gold: %s', L.group(type(data) == 'table' and data.gold or 0))
end

function L.leaves(data)
  return tr('Vesk leaves in %s', L.clock(type(data) == 'table' and data.t or 0))
end

-- ---------------------------------------------------------------- messages
function L.deepenMessage() return { action = 'deepen', data = {} } end
function L.claimMessage() return { action = 'claim', data = {} } end
function L.pedlarMessage() return { action = 'pedlar', data = {} } end
function L.buyMessage(key)
  if type(key) ~= 'string' or key == '' then return nil end
  return { action = 'buy', data = { k = key } }
end
