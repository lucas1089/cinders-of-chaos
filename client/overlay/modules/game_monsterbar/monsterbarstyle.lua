-- Pure part of game_monsterbar (monsterbarstyle_test.lua): which look a monster gets, the text on the bar, the modifier
-- chips and the damage trail. The bar itself is kit (monsterbar.otui); the chips are client/tools/gen_monsterbar_art.py
-- (images/chaos/monsterbar/mods/).
MonsterBarStyle = {}
local S = MonsterBarStyle

S.IMAGES = '/images/chaos/monsterbar/'

-- a kit token (client_chaos_theme kit_tokens.lua, ChaosKit); the fallback is the token's own hex (tests, no kit)
local function kit(name, fallback)
  local K = rawget(_G, 'ChaosKit')
  return K and K.color(name, fallback) or fallback
end

-- name: the colour of the name (and of the in-world name and bar, `world`); line: the tier line on top of the bar;
-- label: the tier word before the name when the server sends none. Server tiers: monster_tiers.lua ChaosTiers; roles:
-- guardian (a rift guardian), omen (an Omen guardian). Colours are kit tokens: rarity.magic, warning (rare), accent
-- (legendary), danger.text (boss), tint.veiled (omen); a normal monster keeps the engine colour in the world.
local MAGIC, RARE, LEGEND = kit('rarity.magic', '#4a90ff'), kit('warning', '#e3c04f'), kit('accent', '#ec8233')
local BOSS, OMEN = kit('danger.text', '#f07a66'), kit('tint.veiled', '#b48cff')
S.STYLES = {
  normal    = { name = kit('text.primary', '#f0e4d0'), line = kit('border.strong', '#4d4237'), label = '' },
  magic     = { name = MAGIC, line = MAGIC, label = 'Magic', world = MAGIC },
  rare      = { name = RARE, line = RARE, label = 'Rare', world = RARE },
  legendary = { name = LEGEND, line = LEGEND, label = 'Legendary', world = LEGEND },
  boss      = { name = BOSS, line = kit('danger', '#a8321f'), label = '', world = BOSS },
  guardian  = { name = BOSS, line = kit('danger', '#a8321f'), label = 'Rift Guardian', world = BOSS, role = true },
  omen      = { name = OMEN, line = OMEN, label = 'Omen Guardian', world = OMEN, role = true },
}

-- The boss colour is the light danger text: the in-world name sits on dark ground and often on the boss's own red
-- body, where the UI red #e03a1e was hard to read. S.GROUND is the darkest ground a name is checked against
-- (monsterbarstyle_test.lua: every tier colour at least S.MIN_CONTRAST on it).
S.GROUND = '#2a0c0a'
S.MIN_CONTRAST = 4.5

local function channel(c)
  c = c / 255
  if c <= 0.03928 then return c / 12.92 end
  return ((c + 0.055) / 1.055) ^ 2.4
end

-- relative luminance of '#rrggbb' (WCAG)
function S.luminance(hex)
  local r, g, b = tostring(hex):match('^#(%x%x)(%x%x)(%x%x)$')
  if not r then return 0 end
  return 0.2126 * channel(tonumber(r, 16)) + 0.7152 * channel(tonumber(g, 16)) + 0.0722 * channel(tonumber(b, 16))
end

-- contrast ratio of two colours, 1 .. 21
function S.contrast(a, b)
  local la, lb = S.luminance(a), S.luminance(b)
  if la < lb then la, lb = lb, la end
  return (la + 0.05) / (lb + 0.05)
end

-- the look of a monster: its role (guardian, omen) wins over its tier; anything unknown looks normal
function S.key(tier, role)
  if role and S.STYLES[role] then return role end
  if tier and S.STYLES[tier] then return tier end
  return 'normal'
end

-- the colours of the bar for a look: { name, line }
function S.colors(key)
  local st = S.STYLES[key] or S.STYLES.normal
  return { name = st.name, line = st.line }
end

-- the name line: the server's label (Magic, Rare, Legendary) or the style's, then the name; a role's tag wins over
-- the tier's (a rift guardian is a legendary monster)
function S.title(key, label, name)
  local st = S.STYLES[key] or S.STYLES.normal
  local tag = (not st.role and type(label) == 'string' and label ~= '') and label or st.label
  name = tostring(name or '')
  if tag == '' then return name end
  return tag .. ' ' .. name
end

-- the text of the name plate: the title (tag and name) when it fits in `maxWidth` pixels, else the name alone (the
-- frame still tells the tier), else the name cut with '...'. `width(text)` measures a text in the plate's font.
function S.fitTitle(key, label, name, width, maxWidth)
  local full = S.title(key, label, name)
  if width(full) <= maxWidth then return full end
  name = tostring(name or '')
  if width(name) <= maxWidth then return name end
  -- the level the server puts after the name ("Rat [2]", src-patch 0040) is the bar's only level (the level label is
  -- hidden): a cut keeps it and shortens the words before it (UI revamp batch 2)
  local base, level = name:match('^(.-)(%s%[%d+%])$')
  if not base or width('...' .. level) > maxWidth then base, level = name, '' end
  local n = #base
  while n > 1 do
    n = n - 1
    local cut = base:sub(1, n):gsub('[%s%p]+$', '') .. '...' .. level
    if width(cut) <= maxWidth then return cut end
  end
  if level ~= '' and width('...' .. level) <= maxWidth then return '...' .. level end
  return '...'
end

function S.levelText(level)
  level = tonumber(level)
  if not level or level <= 0 then return nil end
  return 'Lv ' .. math.floor(level)
end

function S.percentText(percent)
  return string.format('%d%%', math.max(0, math.min(100, math.floor(tonumber(percent) or 0))))
end

-- width in pixels of a fill of `width` at `percent` (a sliver stays visible above 0)
function S.fillWidth(percent, width)
  percent = math.max(0, math.min(100, tonumber(percent) or 0))
  local px = math.floor(width * percent / 100 + 0.5)
  if percent > 0 and px < 1 then px = 1 end
  return px
end

-- modifier chips: the name the server sends (ChaosMods[..].name) -> icon key and tooltip. The numbers are those of
-- server monster_tiers.lua.
S.MODS = {
  blazing      = 'Blazing: its hits may set you on fire (30%).',
  chilling     = 'Chilling: its hits may slow you for 3 seconds (25%).',
  venomous     = 'Venomous: its hits may poison you (30%).',
  shocking     = 'Shocking: its hits may electrify you (25%).',
  vampiric     = 'Vampiric: heals 30% of the damage it deals.',
  berserker    = 'Berserker: deals 50% more damage below half health.',
  brutal       = 'Brutal: deals 40% more damage.',
  stoneskin    = 'Stoneskin: takes 30% less damage.',
  reflective   = 'Reflective: returns 15% of the damage it takes.',
  regenerating = 'Regenerating: heals 2% of its health every 2.5 seconds.',
  swift        = 'Swift: moves faster.',
  explosive    = 'Explosive: explodes on death (5% of its health, 2 tiles).',
  juggernaut   = 'Juggernaut: 60% more health.',
  emberforged  = 'Emberforged: adds 50% of its physical hits as fire damage.',
  frostforged  = 'Frostforged: adds 50% of its physical hits as ice damage.',
  stormforged  = 'Stormforged: adds 50% of its physical hits as energy damage.',
  plated       = 'Plated: takes 50% less physical damage.',
  resistant    = 'Resistant: resists one element by 75%.',
  ruthless     = 'Ruthless: 20% of its hits are critical and deal 150% damage.',
  bulwark      = 'Bulwark: 50% of weapon hits against it deal no damage.',
  -- Rift Bargains (O921, server bargain.lua barNames): a bargain in force buffs every monster of the rift
  pactvigor     = 'Bargain of Vigor: the rift\'s monsters have more health.',
  pacthaste     = 'Bargain of Haste: the rift\'s monsters move faster.',
  pactbrutality = 'Bargain of Brutality: the rift\'s monsters deal more damage.',
  pactember     = 'Bargain of Embers: the rift\'s monsters add fire damage to their hits.',
  pactfrost     = 'Bargain of Frost: the rift\'s monsters add ice damage to their hits.',
  pactstorm     = 'Bargain of Storms: the rift\'s monsters add energy damage to their hits.',
  pactfester    = 'Bargain of Rot: the rift\'s monsters\' hits may fester.',
  pactgathering = 'Bargain of the Gathering: more of the rift\'s monsters are Rare.',
  pactwarding   = 'Bargain of Warding: the rift\'s monsters resist the elements.',
}

-- chips that borrow the icon of a modifier with the same effect (the bargains draw no art of their own)
S.MOD_ICONS = {
  pactvigor = 'juggernaut', pacthaste = 'swift', pactbrutality = 'brutal', pactember = 'emberforged',
  pactfrost = 'frostforged', pactstorm = 'stormforged', pactfester = 'venomous', pactgathering = 'ruthless',
  pactwarding = 'resistant',
}

function S.mod(name)
  local key = tostring(name or ''):lower():gsub('[^%a]', '')
  local tip = S.MODS[key]
  if tip then
    return S.IMAGES .. 'mods/' .. (S.MOD_ICONS[key] or key), tip
  end
  return S.IMAGES .. 'mods/unknown', tostring(name or '?')
end

-- damage trail: the part of the bar just lost stays lit, holds a moment, then shrinks to the health.
-- trail = { value = percent shown lit, hold = ms left before it shrinks }
S.TRAIL_HOLD = 350     -- ms
S.TRAIL_SPEED = 60     -- percent per second at least
S.TRAIL_EASE = 0.006   -- and this share of the gap per ms (a big hit shrinks fast, then eases in)

function S.trailHit(trail, before, after)
  trail = trail or { value = after, hold = 0 }
  if after < before then
    trail.value = math.max(trail.value or before, before)
    trail.hold = S.TRAIL_HOLD
  end
  if after >= (trail.value or 0) then
    trail.value = after -- healed past it (or a new target): nothing lit
    trail.hold = 0
  end
  return trail
end

-- one step of `dt` ms toward `health`; returns the trail and whether it still moves
function S.trailStep(trail, health, dt)
  if not trail or trail.value <= health then
    if trail then trail.value, trail.hold = health, 0 end
    return trail, false
  end
  if trail.hold > 0 then
    trail.hold = math.max(0, trail.hold - dt)
    return trail, true
  end
  local gap = trail.value - health
  local step = math.max(S.TRAIL_SPEED * dt / 1000, gap * math.min(1, S.TRAIL_EASE * dt))
  trail.value = math.max(health, trail.value - step)
  return trail, trail.value > health
end
