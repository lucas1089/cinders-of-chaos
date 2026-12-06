-- Accessibility, the pure part (O876): colour palettes for colour blind players, the UI text size step and the reduced
-- flash rules. No engine calls: accesslogic_test.lua runs it under luajit and lua5.3.
--   palettes   rarity (common .. divine) and element colours for deuteranopia, protanopia and tritanopia. Each palette
--              keeps its colours apart when seen through the simulation of its own colour vision (Machado, Oliveira and
--              Fernandes 2009, severity 1, in linear RGB): the test holds the smallest pair distance (sRGB 0-255) at
--              RARITY_MIN for rarity and ELEMENT_MIN for elements, where the default palette falls under it.
--   text size  steps -1 / 0 / 1: the small body font, the stock fonts, the large body font (client_chaos_theme body role).
--   reduced    hit flashes at half length, no screen shake, loot beams stand still, no loot burst flash, plain kill deaths.
AccessLogic = {}
local L = AccessLogic

L.MODES = { 'none', 'deuteranopia', 'protanopia', 'tritanopia' }
L.MODE_NAMES = { none = 'Normal colours', deuteranopia = 'Deuteranopia (green)', protanopia = 'Protanopia (red)',
  tritanopia = 'Tritanopia (blue)' }
L.RARITY_MIN, L.ELEMENT_MIN = 60, 40

-- rarity ids of the item tooltip: 1 Common, 2 Uncommon, 3 Magic, 4 Rare, 5 Legendary (6 .. 9 old ids of Legendary),
-- 10 Divine (11 .. 15 old ids of Divine)
L.RARITY_KEYS = { 'common', 'uncommon', 'magic', 'rare', 'legendary' }
function L.rarityKey(id)
  id = tonumber(id) or 0
  if id >= 1 and id <= 5 then return L.RARITY_KEYS[id] end
  if id >= 6 and id <= 9 then return 'legendary' end
  if id >= 10 and id <= 15 then return 'divine' end
  return nil
end

L.RARITY = {
  none = { common = '#c8c8c8', uncommon = '#5ccf5c', magic = '#4a90ff', rare = '#a35cf0', legendary = '#ffd040', divine = '#c8e8ff' },
  deuteranopia = { common = '#c8c8c8', uncommon = '#56b4e9', magic = '#0060ff', rare = '#a05000', legendary = '#ffd040', divine = '#ffffff' },
  protanopia = { common = '#c8c8c8', uncommon = '#56b4e9', magic = '#0060ff', rare = '#a05000', legendary = '#ffd040', divine = '#ffffff' },
  tritanopia = { common = '#c8c8c8', uncommon = '#00a080', magic = '#ff4060', rare = '#a03000', legendary = '#ffb0c0', divine = '#ffffff' },
}

L.ELEMENT_KEYS = { 'physical', 'fire', 'ice', 'energy', 'earth', 'holy', 'death', 'healing', 'lifedrain', 'manadrain', 'drown', 'arcane' }
L.ELEMENT = {
  none = { physical = '#b0a090', fire = '#e8582a', ice = '#7fd3f0', energy = '#b070ff', earth = '#5fbf3a', holy = '#f6e27a',
    death = '#8a3b9e', healing = '#4fd07f', lifedrain = '#c0304a', manadrain = '#3f6fd0', drown = '#3a8fc0', arcane = '#d070e0' },
  deuteranopia = { physical = '#7e9772', fire = '#ee5415', ice = '#80e7ff', energy = '#aa6aff', earth = '#70d534', holy = '#ffeb71',
    death = '#671f81', healing = '#40e0a4', lifedrain = '#b02337', manadrain = '#3966cd', drown = '#1d7fa7', arcane = '#ff41e0' },
  protanopia = { physical = '#b18369', fire = '#ef5717', ice = '#80d7f4', energy = '#b079ff', earth = '#5fbf3a', holy = '#ffff67',
    death = '#89589c', healing = '#4acf8f', lifedrain = '#b52343', manadrain = '#3d5ecf', drown = '#29347f', arcane = '#db8cc2' },
  tritanopia = { physical = '#a8a698', fire = '#e8582a', ice = '#77eeff', energy = '#8051ff', earth = '#abfe5b', holy = '#efd870',
    death = '#8e3b9f', healing = '#67e06b', lifedrain = '#a12747', manadrain = '#4146b7', drown = '#49a1d5', arcane = '#f36dd6' },
}
-- other names the modules use for an element
L.ELEMENT_ALIAS = { heal = 'healing', poison = 'earth', cold = 'ice', lightning = 'energy', drowning = 'drown', mana = 'manadrain',
  life = 'lifedrain' }

function L.validMode(mode)
  return L.RARITY[mode] ~= nil and mode or 'none'
end

-- the colour of a rarity id in a mode; `default` (the module's own colour) for normal colours or an unknown id
function L.rarityColor(mode, id, default)
  mode = L.validMode(mode)
  local key = L.rarityKey(id)
  if mode == 'none' or not key then return default end
  return L.RARITY[mode][key] or default
end

function L.elementColor(mode, element, default)
  mode = L.validMode(mode)
  if mode == 'none' or type(element) ~= 'string' then return default end
  local e = element:lower()
  e = L.ELEMENT_ALIAS[e] or e
  return L.ELEMENT[mode][e] or default
end

-- ---------------------------------------------------------------- colour vision simulation (for the test and the preview)
L.SIM = {
  none = { { 1, 0, 0 }, { 0, 1, 0 }, { 0, 0, 1 } },
  deuteranopia = { { 0.367322, 0.860646, -0.227968 }, { 0.280085, 0.672501, 0.047413 }, { -0.011820, 0.042940, 0.968881 } },
  protanopia = { { 0.152286, 1.052583, -0.204868 }, { 0.114503, 0.786281, 0.099216 }, { -0.003882, -0.048116, 1.051998 } },
  tritanopia = { { 1.255528, -0.076749, -0.178779 }, { -0.078411, 0.930809, 0.147602 }, { 0.004733, 0.691367, 0.303900 } },
}

function L.parseHex(hex)
  if type(hex) ~= 'string' then return nil end
  local r, g, b = hex:match('^#(%x%x)(%x%x)(%x%x)$')
  if not r then return nil end
  return { tonumber(r, 16), tonumber(g, 16), tonumber(b, 16) }
end

local function toLinear(c)
  c = c / 255
  if c <= 0.04045 then return c / 12.92 end
  return ((c + 0.055) / 1.055) ^ 2.4
end

local function toSrgb(c)
  c = math.max(0, math.min(1, c))
  if c <= 0.0031308 then c = c * 12.92 else c = 1.055 * c ^ (1 / 2.4) - 0.055 end
  return c * 255
end

-- {r, g, b} 0-255 as the colour vision `mode` sees the colour
function L.simulate(hex, mode)
  local c = L.parseHex(hex)
  if not c then return nil end
  local m = L.SIM[mode] or L.SIM.none
  local lin = { toLinear(c[1]), toLinear(c[2]), toLinear(c[3]) }
  local out = {}
  for i = 1, 3 do
    out[i] = toSrgb(m[i][1] * lin[1] + m[i][2] * lin[2] + m[i][3] * lin[3])
  end
  return out
end

-- the smallest distance between two colours of `palette` (a map of keys to hex) seen by `mode`, and the pair
function L.minDistance(palette, keys, mode)
  local best, pa, pb = math.huge, nil, nil
  for i = 1, #keys do
    for j = i + 1, #keys do
      local a, b = L.simulate(palette[keys[i]], mode), L.simulate(palette[keys[j]], mode)
      if a and b then
        local d = math.sqrt((a[1] - b[1]) ^ 2 + (a[2] - b[2]) ^ 2 + (a[3] - b[3]) ^ 2)
        if d < best then best, pa, pb = d, keys[i], keys[j] end
      end
    end
  end
  return best, pa, pb
end

L.RARITY_ALL = { 'common', 'uncommon', 'magic', 'rare', 'legendary', 'divine' }

-- ---------------------------------------------------------------- text size
L.FONT_STEPS = { -1, 0, 1 }
L.FONT_NAMES = { [-1] = 'Small', [0] = 'Normal', [1] = 'Large' }
L.FONT_OF = { [-1] = 'chaos-body-12px', [0] = false, [1] = 'chaos-body-13px' }

function L.validStep(step)
  step = tonumber(step) or 0
  if step < -1 then return -1 end
  if step > 1 then return 1 end
  return math.floor(step + 0.5)
end

-- the argument of ChaosTheme.setBodyFont for a step (false: the stock fonts)
function L.fontFor(step)
  return L.FONT_OF[L.validStep(step)]
end

-- the next step of the button (Small -> Normal -> Large -> Small)
function L.nextStep(step)
  step = L.validStep(step)
  if step >= 1 then return -1 end
  return step + 1
end

-- ---------------------------------------------------------------- reduced flash
L.FLASH_SCALE = 0.5

function L.flashMs(ms, reduced)
  ms = tonumber(ms) or 0
  if reduced then return math.floor(ms * L.FLASH_SCALE) end
  return ms
end

function L.shakeAmp(amp, reduced)
  if reduced then return 0 end
  return tonumber(amp) or 0
end

-- how many loot beams animate (the rest stand still)
function L.beamCap(cap, reduced)
  if reduced then return 0 end
  return cap
end

-- the loot burst flashes to play
function L.burstFlashes(plan, reduced)
  if reduced then return {} end
  return plan or {}
end

-- the kill dissolve: false turns it off (plain death)
function L.dissolveOn(on, reduced)
  return on and not reduced or false
end

-- ---------------------------------------------------------------- settings
L.DEFAULTS = { colourMode = 'none', fontStep = 0, reducedFlash = false }

function L.clean(s)
  s = type(s) == 'table' and s or {}
  return { colourMode = L.validMode(s.colourMode), fontStep = L.validStep(s.fontStep), reducedFlash = s.reducedFlash == true }
end

return L
