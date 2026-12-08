-- Pure helpers of the Rift Bargains (O921, game_bargain; no client API), tested by bargainlogic_test.lua.
-- Server: server/data/scripts/chaos/bargain.lua (ChaosOpcodes.bargain). The bargain keys are bargain_config.lua
-- `bargains` (server/tests/bargain_test.lua holds the NAMES below to them).
-- A card {k, g, b, bk, el, r, rk, fam, ck, n} (+ h, st on the panel): key, grade 1-3, buff value and kind, element,
-- reward value and kind, essence family, condition kind and count, kills so far, status open / won / paid / lost.
BargainLogic = {}
local L = BargainLogic

local function tr(s, ...) local g = (rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr) if g then return g(s, ...) end if select('#', ...) > 0 then return string.format(s, ...) end return s end -- i18n (client_chaos_locale)

L.OPCODE = 139

-- the name of a bargain by its key (pt-BR in client_chaos_locale/pt_br.lua)
L.NAMES = {
  vigor = function() return tr('Bargain of Vigor') end,
  haste = function() return tr('Bargain of Haste') end,
  brutality = function() return tr('Bargain of Brutality') end,
  emberbrand = function() return tr('Bargain of Embers') end,
  frostbrand = function() return tr('Bargain of Frost') end,
  stormbrand = function() return tr('Bargain of Storms') end,
  festering = function() return tr('Bargain of Rot') end,
  gathering = function() return tr('Bargain of the Gathering') end,
  warding = function() return tr('Bargain of Warding') end
}

local GRADES = { 'I', 'II', 'III' }

local function num(x)
  return math.floor(tonumber(x) or 0)
end

function L.name(c)
  local f = type(c) == 'table' and L.NAMES[c.k]
  return f and f() or tr('A rift bargain')
end

function L.grade(c)
  return GRADES[num(type(c) == 'table' and c.g)] or 'I'
end

function L.title(c)
  return L.name(c) .. ' ' .. L.grade(c)
end

local ELEMENTS = {
  fire = function() return tr('fire') end,
  ice = function() return tr('ice') end,
  energy = function() return tr('energy') end
}

-- what the monsters get (red on the card)
function L.buff(c)
  local b = num(c.b)
  if c.bk == 'health' then
    return tr('Monsters: +%d%% health', b)
  elseif c.bk == 'speed' then
    return tr('Monsters: +%d speed', b)
  elseif c.bk == 'damage' then
    return tr('Monsters: +%d%% damage', b)
  elseif c.bk == 'brand' then
    local e = ELEMENTS[c.el]
    return tr('Monsters: +%d%% of their damage as %s', b, e and e() or tr('magic'))
  elseif c.bk == 'fester' then
    return tr('Monsters: %d%% chance to inflict a festering wound', b)
  elseif c.bk == 'rares' then
    return tr('Monsters: %d of them turn Rare at once', b)
  elseif c.bk == 'resist' then
    return tr('Monsters: +%d%% elemental resistance', b)
  end
  return ''
end

local FAMILIES = {
  flame = function() return tr('Flame') end,
  frost = function() return tr('Frost') end,
  storm = function() return tr('Storm') end,
  venom = function() return tr('Venom') end,
  vigor = function() return tr('Vigor') end,
  fury = function() return tr('Fury') end
}

-- what the player gets (gold on the card)
function L.reward(c)
  local r = num(c.r)
  if c.rk == 'rolls' then
    return tr('Rift chest: +%d item rolls', r)
  elseif c.rk == 'gold' then
    return tr('Rift chest: +%d%% gold', r)
  elseif c.rk == 'xp' then
    return tr('%d minutes of hunting experience', r)
  elseif c.rk == 'essence' then
    local f = FAMILIES[c.fam]
    return tr('%d x %s essence', r, f and f() or '')
  elseif c.rk == 'rarity' then
    return tr('Rift chest: +%d%% item rarity', r)
  elseif c.rk == 'chaos' then
    return tr('Rift chest: +%d Orbs of Upheaval', r)
  end
  return ''
end

-- what the bargain asks before it pays
function L.condition(c)
  local need = num(c.n)
  if c.ck == 'affixed' then
    return tr('Pays after %d kills of Magic, Rare or Legendary monsters', need)
  elseif c.ck == 'rares' then
    return tr('Pays after the %d Rare monsters it made are slain', need)
  elseif c.ck == 'checkpoint' then
    return tr('Pays at the next checkpoint')
  elseif c.ck == 'guardian' then
    return tr('Pays when the rift guardian falls')
  end
  return ''
end

-- the cards of an offer the window can show: at most three, each with a key
function L.choices(data)
  local out = {}
  if type(data) ~= 'table' or type(data.c) ~= 'table' then return out end
  for _, c in ipairs(data.c) do
    if type(c) == 'table' and type(c.k) == 'string' and c.k ~= '' then
      out[#out + 1] = c
      if #out == 3 then break end
    end
  end
  return out
end

-- "Bargains: 1 / 3"
function L.slots(data)
  return tr('Bargains in force: %d / %d', num(data and data.t), num(data and data.cap))
end

function L.timeLeft(seconds)
  return tr('%d s to choose', math.max(0, num(seconds)))
end

-- "12:05" from seconds
function L.clock(seconds)
  local s = math.max(0, num(seconds))
  return string.format('%d:%02d', math.floor(s / 60), s % 60)
end

-- a panel row: progress 0..1 and its text
function L.progress(c)
  local st = c.st
  if st == 'won' then
    return 1, tr('Fulfilled: waits in the chest')
  elseif st == 'paid' then
    return 1, tr('Fulfilled')
  elseif st == 'lost' then
    return 0, tr('Lost')
  end
  if c.ck == 'affixed' or c.ck == 'rares' then
    local need = math.max(1, num(c.n))
    local have = math.min(need, num(c.h))
    return have / need, string.format('%d / %d', have, need)
  elseif c.ck == 'checkpoint' then
    return 0, tr('Next checkpoint')
  elseif c.ck == 'guardian' then
    return 0, tr('Guardian')
  end
  return 0, ''
end

-- the bar colour of a row: ember while open, gold when fulfilled, grey when lost
function L.barColor(c)
  if c.st == 'won' or c.st == 'paid' then return '#e3c04f' end
  if c.st == 'lost' then return '#5e5348' end
  return '#ec8233'
end

-- the rows of the panel: {title, buff, reward, value, text, color}
function L.rows(data)
  local out = {}
  if type(data) ~= 'table' or type(data.p) ~= 'table' then return out end
  for _, c in ipairs(data.p) do
    if type(c) == 'table' and type(c.k) == 'string' then
      local v, text = L.progress(c)
      out[#out + 1] = { title = L.title(c), buff = L.buff(c), reward = L.reward(c), value = v, text = text,
        color = L.barColor(c) }
    end
  end
  return out
end

-- the panel's foot lines
function L.checkpoints(data)
  return tr('Checkpoints: %d / %d', num(data and data.cp), num(data and data.cps))
end

function L.raresLeft(data)
  return tr('Rares left: %d', num(data and data.rares))
end

-- the messages the client sends
function L.pickMessage(key)
  if type(key) ~= 'string' or key == '' then return nil end
  return { action = 'pick', data = { k = key } }
end

function L.skipMessage()
  return { action = 'skip', data = {} }
end

function L.queryMessage()
  return { action = 'query', data = {} }
end

return L
