-- Pure helpers of the Altar of Embers window (O874, game_altar; no client API), tested by altarlogic_test.lua.
-- Server: server/data/scripts/chaos/altar.lua (ChaosOpcodes.altar). The deal keys are altar_config.lua `choices`
-- (server/tests/altar_test.lua holds the NAMES below to them).
AltarLogic = {}
local L = AltarLogic

local function tr(s, ...) local g = (rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr) if g then return g(s, ...) end if select('#', ...) > 0 then return string.format(s, ...) end return s end -- i18n (client_chaos_locale)
local function lnum(text) local c = rawget(_G, 'ChaosLocale') if c and c.localize then return c.localize(text) end return text end

L.OPCODE = 161

-- the name of a deal by its key (pt-BR in client_chaos_locale/pt_br.lua)
L.NAMES = {
  tithe = function() return tr('Ember Tithe') end,
  hoard = function() return tr('Smoldering Hoard') end,
  kindle = function() return tr('Kindled Gift') end,
  orbfire = function() return tr('Orbfire') end,
  smolder = function() return tr('Long Smolder') end
}

-- 1234567 -> "1,234,567" in English, "1.234.567" in pt-BR (ChaosLocale.localize)
function L.group(n)
  n = math.floor(tonumber(n) or 0)
  local s = tostring(n)
  local out = s:reverse():gsub('(%d%d%d)', '%1,'):reverse()
  out = out:gsub('^,', ''):gsub('^%-,', '-')
  return lnum(out)
end

function L.name(c)
  local f = type(c) == 'table' and L.NAMES[c.k]
  return f and f() or tr('A deal of the embers')
end

-- the monster side of a deal
function L.upside(c)
  return tr('Monsters near the altar: +%d%% health (up to %d of them)', tonumber(c.hp) or 0, tonumber(c.p) or 0)
end

-- the player side of a deal
function L.reward(c)
  if c.kind == 'gold' then
    return tr('The last of them drops %s gold', L.group(c.n))
  elseif c.kind == 'rare' then
    return tr('The last of them drops a Rare item')
  elseif c.kind == 'orbs' then
    local pct = (tonumber(c.ch) or 0) / 100
    return tr('An orb on your kills for %d minutes (%s%% a kill)', tonumber(c.m) or 0, lnum(string.format('%.1f', pct)))
  end
  return ''
end

-- the deals of an offer the window can show: at most two, each with a key
function L.choices(data)
  local out = {}
  if type(data) ~= 'table' or type(data.c) ~= 'table' then return out end
  for _, c in ipairs(data.c) do
    if type(c) == 'table' and type(c.k) == 'string' and c.k ~= '' then
      out[#out + 1] = c
      if #out == 2 then break end
    end
  end
  return out
end

function L.timeLeft(seconds)
  return tr('%d s left', math.max(0, math.floor(tonumber(seconds) or 0)))
end

-- the messages the client sends
function L.pickMessage(key)
  if type(key) ~= 'string' or key == '' then return nil end
  return { action = 'pick', data = { k = key } }
end

function L.skipMessage()
  return { action = 'skip', data = {} }
end
