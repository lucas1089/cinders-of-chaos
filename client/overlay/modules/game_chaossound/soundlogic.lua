-- game_chaossound logic (O238; client/MANIFEST.md "Game sound"): which sound an event plays, how loud, and whether it plays
-- at all. No engine calls, so soundlogic_test.lua can run it. Every function that needs the time takes it (ms), and
-- every function that needs luck takes a random function, so the tests are exact.
--
-- The rules, in the order request() applies them:
--   1. the event has a sound set, the master switch and the event's group are on, the volume is above 0
--   2. distance: an event farther than MAX_DIST tiles from the player is skipped; nearer ones fade out with the distance
--   3. gap: one event key does not play again inside its gap (a spray of hits is one sound)
--   4. burst: at most BURST_MAX sounds start inside BURST_MS (a few more for important events), so an area spell on
--      20 monsters plays a few sounds, not 20
--   5. cap: at most MAX_ACTIVE sounds sound at once (by the length of each file); important events may use the
--      HARD_CAP above it
--   6. the variant: one of the set's files, never the one played last (no machine-gun repeat)
ChaosSoundLogic = {}
local S = ChaosSoundLogic

S.DIR = '/modules/game_chaossound/sounds/'

-- the groups the window switches
S.GROUPS = { 'combat', 'spells', 'events', 'world', 'monsters', 'ui' }

-- sound sets. files: the names in sounds/ (without .ogg); db: how loud the set sounds in the game at the normal volume
-- (the loudest 50 ms window, dBFS, after the gain; O1036); gap: ms between two of this event; ms: how long the longest file
-- sounds (the cap counts it); prio: 0 quiet fluff .. 5 never missed; pitch: each play at 1 +- this (default: the group's).
-- The level of every file (its loudest 50 ms as it decodes) is in soundlevels.lua (client/tools/gen_sound_levels.py, from
-- the csv files of the generators); S.fileGain turns the set's db and the file's level into the gain, so two files of a set
-- and two sets of one kind sound alike whatever the recording. The mix, quiet to loud (O1036): the ambience and the
-- UI clicks, footsteps (game_chaosfootsteps, own -26.5, others under), the hits, spells and world sounds, the monster
-- voices, then the rewards and the warnings.
S.SETS = {
  hit      = { group = 'combat', files = { 'hit_1', 'hit_2', 'hit_3' }, db = -21, gap = 90,  ms = 140,  prio = 1 },
  crit     = { group = 'combat', files = { 'crit_1', 'crit_2' },        db = -19, gap = 150, ms = 500,  prio = 3 },
  hurt     = { group = 'combat', files = { 'hurt_1', 'hurt_2' },        db = -20, gap = 350, ms = 400,  prio = 2 },
  dodge    = { group = 'combat', files = { 'dodge_1', 'dodge_2' },      db = -22, gap = 300, ms = 450,  prio = 2 },
  block    = { group = 'combat', files = { 'block_1', 'block_2' },      db = -21, gap = 300, ms = 350,  prio = 2 },
  kill     = { group = 'combat', files = { 'kill_1', 'kill_2' },        db = -19, gap = 250, ms = 500,  prio = 3 },
  -- O872: the low thump under a crit or a kill of yours (synth/, drawn by client/tools/gen_heavy_hit_sounds.py, not a pick)
  heavy    = { group = 'combat', dir = '/modules/game_chaossound/synth/', files = { 'heavy_1', 'heavy_2', 'heavy_3' },
               db = -20, gap = 180, ms = 500, prio = 3 },
  fire     = { group = 'spells', files = { 'fire_1', 'fire_2', 'fire_3' },             db = -22, gap = 160, ms = 950, prio = 1 },
  ice      = { group = 'spells', files = { 'ice_1', 'ice_2', 'ice_3' },                db = -22, gap = 160, ms = 210, prio = 1 },
  energy   = { group = 'spells', files = { 'energy_1', 'energy_2', 'energy_3' },       db = -22, gap = 160, ms = 600, prio = 1 },
  holy     = { group = 'spells', files = { 'holy_1', 'holy_2', 'holy_3' },             db = -22, gap = 160, ms = 800, prio = 1 },
  death    = { group = 'spells', files = { 'death_1', 'death_2', 'death_3' },          db = -22, gap = 160, ms = 800, prio = 1 },
  earth    = { group = 'spells', files = { 'earth_1', 'earth_2', 'earth_3' },          db = -22, gap = 160, ms = 600, prio = 1 },
  physical = { group = 'spells', files = { 'physical_1', 'physical_2', 'physical_3' }, db = -23, gap = 160, ms = 480, prio = 1 },
  heal     = { group = 'spells', files = { 'heal_1', 'heal_2', 'heal_3' },             db = -23, gap = 300, ms = 540, prio = 1 },
  levelup     = { group = 'events', files = { 'levelup' },     db = -16, gap = 3000, ms = 1000, prio = 5 },
  loot_rare   = { group = 'events', files = { 'loot_rare' },   db = -21, gap = 400,  ms = 850,  prio = 4 },
  loot_great  = { group = 'events', files = { 'loot_great' },  db = -23, gap = 400,  ms = 850,  prio = 4 },
  loot_unique = { group = 'events', files = { 'loot_unique' }, db = -17, gap = 400,  ms = 900,  prio = 4 },
  goal        = { group = 'events', files = { 'goal' },        db = -18, gap = 800,  ms = 500,  prio = 4 },
  ui_open  = { group = 'ui', files = { 'ui_open' },  db = -27, gap = 120, ms = 150, prio = 0 },
  ui_close = { group = 'ui', files = { 'ui_close' }, db = -27, gap = 120, ms = 150, prio = 0 },
  ui_click = { group = 'ui', files = { 'ui_click' }, db = -27, gap = 60,  ms = 100, prio = 0 },
  -- moments that had no sound (O1036): synthesised by client/tools/gen_event_sounds.py into events/
  warn        = { group = 'combat', dir = '/modules/game_chaossound/events/', files = { 'warn_1', 'warn_2' },
                  db = -17, gap = 700, ms = 600, prio = 4 },
  potion      = { group = 'combat', dir = '/modules/game_chaossound/events/', files = { 'potion_1', 'potion_2' },
                  db = -25, gap = 500, ms = 700, prio = 1 },
  player_death = { group = 'events', dir = '/modules/game_chaossound/events/', files = { 'death' },
                  db = -16, gap = 5000, ms = 1400, prio = 5 },
  quest_step  = { group = 'events', dir = '/modules/game_chaossound/events/', files = { 'quest_step' },
                  db = -20, gap = 600, ms = 600, prio = 4 },
  quest_done  = { group = 'events', dir = '/modules/game_chaossound/events/', files = { 'quest_done' },
                  db = -17, gap = 1500, ms = 1100, prio = 4 },
  npc_buy     = { group = 'events', dir = '/modules/game_chaossound/events/', files = { 'npc_buy' },
                  db = -23, gap = 250, ms = 500, prio = 2 },
  npc_sell    = { group = 'events', dir = '/modules/game_chaossound/events/', files = { 'npc_sell' },
                  db = -23, gap = 250, ms = 600, prio = 2 },
  -- world sounds (O888): doors by material, containers, levers, farm animals. Files in sounds/world/, cut from CC0
  -- Freesound recordings by client/tools/gen_world_sfx.py (world_sfx_sources.csv, docs/CREDITS.md "World sounds (O888)").
  door_wood_open   = { group = 'world', files = { 'world/door_wood_open_1', 'world/door_wood_open_2' },   db = -21, gap = 250, ms = 1100, prio = 2 },
  door_wood_close  = { group = 'world', files = { 'world/door_wood_close_1', 'world/door_wood_close_2' }, db = -21, gap = 250, ms = 1100, prio = 2 },
  door_iron_open   = { group = 'world', files = { 'world/door_iron_open' },   db = -21, gap = 250, ms = 2000, prio = 2 },
  door_iron_close  = { group = 'world', files = { 'world/door_iron_close' },  db = -21, gap = 250, ms = 2000, prio = 2 },
  door_stone_open  = { group = 'world', files = { 'world/door_stone_open' },  db = -21, gap = 400, ms = 2200, prio = 2 },
  door_stone_close = { group = 'world', files = { 'world/door_stone_close' }, db = -21, gap = 400, ms = 1400, prio = 2 },
  door_fence_open  = { group = 'world', files = { 'world/door_fence_open' },  db = -21, gap = 250, ms = 2200, prio = 2 },
  door_fence_close = { group = 'world', files = { 'world/door_fence_close' }, db = -21, gap = 250, ms = 1400, prio = 2 },
  door_curtain     = { group = 'world', files = { 'world/door_curtain' },     db = -23, gap = 250, ms = 1750, prio = 2 },
  chest  = { group = 'world', files = { 'world/chest_1', 'world/chest_2' },   db = -21, gap = 300, ms = 2000, prio = 2 },
  crate  = { group = 'world', files = { 'world/crate_1', 'world/crate_2' },   db = -21, gap = 300, ms = 1300, prio = 2 },
  drawer = { group = 'world', files = { 'world/drawer_1', 'world/drawer_2' }, db = -22, gap = 300, ms = 1600, prio = 2 },
  coffin = { group = 'world', files = { 'world/coffin_1', 'world/coffin_2' }, db = -21, gap = 400, ms = 2200, prio = 2 },
  lever  = { group = 'world', files = { 'world/lever_1', 'world/lever_2' },   db = -22, gap = 250, ms = 740,  prio = 2 },
  animal_cow     = { group = 'world', files = { 'world/animal_cow' },     db = -25, gap = 4000, ms = 1430, prio = 0 },
  animal_pig     = { group = 'world', files = { 'world/animal_pig' },     db = -25, gap = 3000, ms = 740,  prio = 0 },
  animal_sheep   = { group = 'world', files = { 'world/animal_sheep' },   db = -25, gap = 4000, ms = 1830, prio = 0 },
  animal_chicken = { group = 'world', files = { 'world/animal_chicken' }, db = -26, gap = 3000, ms = 1450, prio = 0 },
  animal_turkey  = { group = 'world', files = { 'world/animal_turkey' },  db = -25, gap = 4000, ms = 990,  prio = 0 },
  animal_bison   = { group = 'world', files = { 'world/animal_bison' },   db = -24, gap = 5000, ms = 2200, prio = 0 },
  animal_bees    = { group = 'world', files = { 'world/animal_bees' },    db = -27, gap = 5000, ms = 2200, prio = 0 },
}

-- the pitch spread of each group (a play at 1 +- this, picked at random each time; O1036): the same hit ten times in a
-- row reads as one sound played again, a small spread reads as ten blows. Events and the interface keep their pitch.
S.PITCH = { combat = 0.04, spells = 0.04, monsters = 0.06, world = 0.03, events = 0, ui = 0 }

-- monster sounds (O891): one set per family and event, files sounds/monsters/<family>_<event>.ogg, cut from CC0
-- Freesound recordings by client/tools/gen_monster_sfx.py (monster_sfx_sources.csv, docs/CREDITS.md "Monster sounds
-- (O891)"). The families are the server's (worldsound_core.lua W.FAMILIES, gen_monster_families.py FAMILIES); the
-- server names every monster's family at login (opcode 124, action `families`). `voice`: the monster sets share the
-- MAX_VOICES cap, so a pack of ten sounds like a few creatures, not a choir.
S.FAMILIES = { 'undead', 'ghost', 'beast', 'insect', 'demon', 'dragon', 'fire', 'ice', 'earth', 'energy', 'humanoid',
  'golem', 'slime' }
-- the families that also call now and then while they stand in view (growls, moans, chitter); the rest are silent idle
S.IDLE_FAMILIES = { 'undead', 'ghost', 'beast', 'insect', 'demon', 'dragon', 'slime' }
S.MONSTER_EVENTS = {
  attack = { db = -18, gap = 450,  ms = 2000, prio = 1 },
  hurt   = { db = -19, gap = 700,  ms = 1200, prio = 1 },
  death  = { db = -17, gap = 300,  ms = 2200, prio = 2 },
  idle   = { db = -23, gap = 3000, ms = 2200, prio = 0 },
}
-- more cuts of one family and event (O1036): monsters/<family>_<event>_2.ogg .. _N; a pack that hits ten times does not
-- say the same grunt ten times. The humanoids, who say the most, also bend their pitch the most (HUMANOID_PITCH).
S.MONSTER_CUTS = { humanoid_attack = 3, humanoid_hurt = 3, humanoid_death = 3, undead_attack = 2, undead_hurt = 2,
  undead_death = 2, beast_idle = 3, demon_hurt = 2, dragon_hurt = 2, insect_hurt = 2 }
S.HUMANOID_PITCH = 0.08
S.MAX_VOICES = 3      -- monster sounds sounding at once
do
  local idle = {}
  for _, f in ipairs(S.IDLE_FAMILIES) do idle[f] = true end
  for _, fam in ipairs(S.FAMILIES) do
    for _, ev in ipairs({ 'attack', 'hurt', 'death', 'idle' }) do
      if ev ~= 'idle' or idle[fam] then
        local e = S.MONSTER_EVENTS[ev]
        local name = fam .. '_' .. ev
        local files = { 'monsters/' .. name }
        for i = 2, S.MONSTER_CUTS[name] or 1 do files[#files + 1] = 'monsters/' .. name .. '_' .. i end
        S.SETS['m_' .. name] = { group = 'monsters', files = files, db = e.db, gap = e.gap, ms = e.ms, prio = e.prio,
          voice = true, pitch = fam == 'humanoid' and S.HUMANOID_PITCH or nil }
      end
    end
  end
end

-- ---------------------------------------------------------------- levels (O1036)
-- the level of each file (dBFS of its loudest 50 ms as it decodes), by its path under the module: soundlevels.lua
S.LEVELS = ChaosSoundLevels or {}
S.REF_DB = 20 * math.log(0.7) / math.log(10)   -- S.VOLUMES.normal (0.7): a set's db is what it sounds at this volume
S.UNKNOWN_LEVEL = -12   -- a file with no level row (the tests' made-up files): the generators' target

local MODULE_DIR = '/modules/game_chaossound/'
-- the key of a file in S.LEVELS: 'sounds/hit_1', 'synth/heavy_1', 'sounds/monsters/undead_attack'
function S.levelKey(set, file)
  local dir = set.dir or S.DIR
  if dir:sub(1, #MODULE_DIR) == MODULE_DIR then dir = dir:sub(#MODULE_DIR + 1) end
  return dir .. file
end

-- the gain 0..1 of one file of a set, before the volume and the distance: the set's db against the file's level
function S.fileGain(set, file)
  local level = S.LEVELS[S.levelKey(set, file)] or S.UNKNOWN_LEVEL
  local g = 10 ^ (((set.db or -20) - S.REF_DB - level) / 20)
  return math.max(0, math.min(1, g))
end

-- every set gets gains[i] (the gain of files[i]) and gain (the loudest of them, the tests read it)
function S.prepare()
  for _, set in pairs(S.SETS) do
    set.gains, set.gain = {}, 0
    for i, f in ipairs(set.files) do
      set.gains[i] = S.fileGain(set, f)
      if set.gains[i] > set.gain then set.gain = set.gains[i] end
    end
  end
end

-- the pitch spread of a set
function S.pitchOf(set)
  return set.pitch or S.PITCH[set.group] or 0
end

-- the limits
S.MAX_DIST = 9       -- tiles (the biggest of the x and y distance); farther events are skipped
S.NEAR = 1            -- tiles: no fade up to here
S.MIN_FADE = 0.35     -- share of the gain left at MAX_DIST
S.BURST_MS = 400
S.BURST_MAX = 3       -- sounds that start inside BURST_MS
S.BURST_BONUS = 2     -- more for an event of prio IMPORTANT or higher
S.IMPORTANT = 3
S.MAX_ACTIVE = 6      -- sounds sounding at once
S.HARD_CAP = 8        -- an important event may go up to here
S.SECOND_MAX = 10     -- sounds that start inside one second (events below IMPORTANT)

-- ---------------------------------------------------------------- spell themes
-- game_visualfx's VisualFxLogic.EFFECT_THEME (effect id -> theme) is the one table of what an effect is made of; a theme
-- plays the sound set here. Blood, water and the rest play nothing: a stock hit puff or a splash on every blow would be noise.
S.THEME_SOUND = {
  fire = 'fire', frost = 'ice', energy = 'energy', arcane = 'energy', holy = 'holy', death = 'death', shadow = 'death',
  earth = 'earth', poison = 'earth', physical = 'physical', healing = 'heal',
}
-- effects of the player's own tile that are combat feedback, not spells: the stock block hit (3) and the dodge whoosh (416,
-- server/data/spells/effects_catalog.csv). `own`: only on the player's tile (a monster that blocks is not our block).
S.FEEDBACK_EFFECTS = {
  [3]   = { key = 'block', own = true },
  [416] = { key = 'dodge', own = true },
}

-- the effects after id 854 (the packs and spell sets) by their element: effectsounds.lua (client/tools/gen_effect_sounds.py
-- from server/data/spells/spell_fx_elements.csv, O1036), sound only. The visual table wins where both name an id.
S.EFFECT_SOUND = {}
for theme, list in pairs(ChaosEffectSounds or {}) do
  for _, e in ipairs(list) do
    if type(e) == 'table' then
      for id = e[1], e[2] do S.EFFECT_SOUND[id] = theme end
    else
      S.EFFECT_SOUND[e] = theme
    end
  end
end

-- the event key of a magic effect id, and whether it counts only on the player's own tile; nil when it is silent.
-- themes: the table effect id -> theme (VisualFxLogic.EFFECT_THEME); S.EFFECT_SOUND after it
function S.effectEvent(effectId, themes)
  local id = tonumber(effectId)
  if not id then return nil end
  local fb = S.FEEDBACK_EFFECTS[id]
  if fb then return fb.key, fb.own end
  local theme = (themes and themes[id]) or S.EFFECT_SOUND[id]
  local key = theme and S.THEME_SOUND[theme]
  if key then return key, false end
  return nil
end

-- ---------------------------------------------------------------- damage numbers
-- Otc::MessageMode as g_map.onImpactText gets it, and the number types of the server (the same as game_visualfx and
-- game_damagescatter; base patch 0100)
S.MODE = { DAMAGE_DEALT = 21, DAMAGE_RECEIVED = 22, DAMAGE_OTHERS = 25 }
S.TYPE = { NORMAL = 0, CRITICAL = 1, CONDITION = 2 }

-- the event of a damage number: your hit landing ('hit', 'crit') or a hit you take ('hurt'); nothing for a burn or poison
-- tick, mana, energy shield, healing, experience or other players' numbers
function S.impactEvent(mode, typeId, value)
  typeId = tonumber(typeId) or 0
  if (tonumber(value) or 0) <= 0 then return nil end
  if typeId ~= S.TYPE.NORMAL and typeId ~= S.TYPE.CRITICAL then return nil end
  if mode == S.MODE.DAMAGE_DEALT then
    return typeId == S.TYPE.CRITICAL and 'crit' or 'hit'
  elseif mode == S.MODE.DAMAGE_RECEIVED then
    return 'hurt'
  end
  return nil
end

-- ---------------------------------------------------------------- kills
-- A kill is a monster that reaches 0 health while you hit it: the creature was hit by you inside KILL_WINDOW ms (a
-- damage-over-time kill a moment after your last hit counts too). Tables of id -> ms are cleaned by prune().
S.KILL_WINDOW = 2500
function S.newHits() return {} end
function S.noteHit(hits, creatureId, now)
  creatureId = tonumber(creatureId) or 0
  if creatureId > 0 then hits[creatureId] = now end
end
function S.isMyKill(hits, creatureId, now)
  local at = hits[tonumber(creatureId) or 0]
  if not at then return false end
  hits[creatureId] = nil
  return now - at <= S.KILL_WINDOW
end
function S.prune(hits, now)
  for id, at in pairs(hits) do
    if now - at > S.KILL_WINDOW then hits[id] = nil end
  end
end

-- ---------------------------------------------------------------- loot
-- rank of a rare-drop line (game_lootfilter drops[].rank: the rarity id, 100 for a unique). Rare (4) and up sound; the
-- loot filter's own rule sound (Hunt > Loot Filter) is the alert for what the player chose, so a drop it already played
-- a sound for stays silent here.
S.LOOT_RARE, S.LOOT_GREAT, S.LOOT_UNIQUE = 4, 5, 100
function S.lootEvent(drops, alerted)
  if alerted or type(drops) ~= 'table' then return nil end
  local best = 0
  for _, d in ipairs(drops) do
    local r = type(d) == 'table' and tonumber(d.rank) or 0
    if r > best then best = r end
  end
  if best >= S.LOOT_UNIQUE then return 'loot_unique' end
  if best >= S.LOOT_GREAT then return 'loot_great' end
  if best >= S.LOOT_RARE then return 'loot_rare' end
  return nil
end

-- ---------------------------------------------------------------- settings
-- saved on this computer (g_settings node chaosSound). The volume is the sound level of the game sounds; the channel gain
-- and the audio switch of the client's own sound options come on top (the engine and chaossound.lua apply them).
S.VOLUMES = { quiet = 0.35, normal = 0.7, loud = 1.0 }
S.VOLUME_ORDER = { 'quiet', 'normal', 'loud' }
S.DEFAULTS = { enabled = true, volume = 'normal', combat = true, spells = true, events = true, world = true, monsters = true,
  ui = false }

local function flag(v, default)
  if type(v) == 'boolean' then return v end
  return default
end

function S.normalize(t)
  local d = S.DEFAULTS
  t = type(t) == 'table' and t or {}
  local volume = S.VOLUMES[t.volume] and t.volume or d.volume
  return { enabled = flag(t.enabled, d.enabled), volume = volume, combat = flag(t.combat, d.combat),
    spells = flag(t.spells, d.spells), events = flag(t.events, d.events), world = flag(t.world, d.world),
    monsters = flag(t.monsters, d.monsters), ui = flag(t.ui, d.ui) }
end

-- ---------------------------------------------------------------- mixer
function S.newMixer()
  return { last = {}, active = {}, started = {}, variant = {} }
end

local function prune(m, now)
  local keep = {}
  for _, a in ipairs(m.active) do
    if a.at > now then keep[#keep + 1] = a end
  end
  m.active = keep
  local s = {}
  for _, t in ipairs(m.started) do
    if now - t < 1000 then s[#s + 1] = t end
  end
  m.started = s
end

-- the distance gain 0..1 for a distance in tiles, or nil when the event is too far
function S.distanceGain(dist)
  dist = tonumber(dist) or 0
  if dist > S.MAX_DIST then return nil end
  if dist <= S.NEAR then return 1 end
  local f = (dist - S.NEAR) / (S.MAX_DIST - S.NEAR)
  return 1 - (1 - S.MIN_FADE) * f
end

-- Ask the mixer for an event. now: ms. opts: dist (tiles from the player, default 0), settings (S.normalize), rand
-- (function(n) -> 1..n), volume (0..1 more, default 1: the client's channel gain), pitchRand (function() -> 0..1, for
-- the pitch). Returns path, gain, pitch; or nil, reason.
function S.request(m, key, now, opts)
  opts = opts or {}
  local set = S.SETS[key]
  if not set then return nil, 'unknown' end
  local st = opts.settings or S.normalize(nil)
  if not st.enabled or not st[set.group] then return nil, 'off' end
  local level = (S.VOLUMES[st.volume] or 0) * (tonumber(opts.volume) or 1)
  if level <= 0 then return nil, 'mute' end
  local fade = S.distanceGain(opts.dist)
  if not fade then return nil, 'far' end
  if m.last[key] and now - m.last[key] < set.gap then return nil, 'gap' end
  prune(m, now)
  local important = set.prio >= S.IMPORTANT
  local burst = 0
  for _, t in ipairs(m.started) do
    if now - t < S.BURST_MS then burst = burst + 1 end
  end
  if burst >= S.BURST_MAX + (important and S.BURST_BONUS or 0) then return nil, 'burst' end
  if not important and #m.started >= S.SECOND_MAX then return nil, 'second' end
  local cap = important and S.HARD_CAP or S.MAX_ACTIVE
  if #m.active >= cap then return nil, 'cap' end
  if set.voice then
    local voices = 0
    for _, a in ipairs(m.active) do
      if a.voice then voices = voices + 1 end
    end
    if voices >= S.MAX_VOICES then return nil, 'voices' end
  end
  -- the variant: never the one before
  local n = #set.files
  local rand = opts.rand or function(k) return math.random(k) end
  local pick = 1
  if n > 1 then
    pick = rand(n - 1)
    if m.variant[key] and pick >= m.variant[key] then pick = pick + 1 end
    if pick > n then pick = n end
  end
  m.variant[key] = pick
  m.last[key] = now
  m.started[#m.started + 1] = now
  m.active[#m.active + 1] = { at = now + set.ms, voice = set.voice or nil }
  local gain = math.max(0, math.min(1, (set.gains and set.gains[pick] or set.gain or 1) * level * fade))
  local spread = S.pitchOf(set)
  local pitch = 1
  if spread > 0 then
    local u = (opts.pitchRand or math.random)()
    pitch = 1 + spread * (2 * (tonumber(u) or 0.5) - 1)
  end
  return (set.dir or S.DIR) .. set.files[pick] .. '.ogg', gain, pitch
end

-- ---------------------------------------------------------------- live sources
-- The engine ends a sound when its file ends. One that does not (a streamed source whose buffers failed keeps
-- re-asking for data every 100 ms and logs an error each time) would sound and log until the client closes, so every
-- source we start is tracked with a latest end (its length + REAP_SLACK) and stopped when that passes; an ended one is let go.
S.REAP_SLACK = 1500   -- ms past the length of the file
S.MAX_TRACKED = 24    -- sources held; more than the mixer allows at once, so only a stuck run reaches it

function S.track(list, src, now, ms)
  if src == nil then return end
  list[#list + 1] = { src = src, stop = now + (tonumber(ms) or 0) + S.REAP_SLACK }
  while #list > S.MAX_TRACKED do table.remove(list, 1) end
end

-- One pass over the list. A source that ended (alive(src) is false) is dropped, so the engine can free its OpenAL source
-- and buffers; one past its time is dropped and returned for the caller to stop. alive: function(src) -> boolean
-- (default: every source is alive).
function S.reap(list, now, alive)
  local out, keep = {}, {}
  for _, t in ipairs(list) do
    local live = true
    if alive then
      local ok, res = pcall(alive, t.src)
      live = not ok or res ~= false
    end
    if live then
      if now >= t.stop then out[#out + 1] = t.src else keep[#keep + 1] = t end
    end
  end
  for i = #list, 1, -1 do list[i] = nil end
  for _, t in ipairs(keep) do list[#list + 1] = t end
  return out
end

-- tiles between two positions (the biggest of the x and y distance); a different floor is out of reach
function S.distance(a, b)
  if type(a) ~= 'table' or type(b) ~= 'table' then return 0 end
  if a.z ~= b.z then return S.MAX_DIST + 1 end
  return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y))
end

-- all the file names of the sets (the tests and gen_sfx.py's csv check them)
function S.allFiles()
  local out, seen = {}, {}
  for _, set in pairs(S.SETS) do
    if not set.dir then -- the recorded picks of sounds/ (sfx_sources.csv); a set with its own folder is listed by synthFiles
      for _, f in ipairs(set.files) do
        if not seen[f] then seen[f] = true; out[#out + 1] = f end
      end
    end
  end
  table.sort(out)
  return out
end

-- O872: the files of the sets with their own folder (the synthesised ones): full paths, sorted
function S.synthFiles()
  local out, seen = {}, {}
  for _, set in pairs(S.SETS) do
    if set.dir then
      for _, f in ipairs(set.files) do
        local path = set.dir .. f .. '.ogg'
        if not seen[path] then seen[path] = true; out[#out + 1] = path end
      end
    end
  end
  table.sort(out)
  return out
end

-- O872: the extra layer a combat event plays under it: the heavy thump under your crit and your kill
S.LAYER = { crit = 'heavy', kill = 'heavy' }
function S.layerOf(key)
  return S.LAYER[key]
end

-- ---------------------------------------------------------------- world sounds (O888)
-- The server names the items once at login (opcode 124, ChaosOpcodes.worldSound, action `items`; worldsound_core.lua):
--   { v = 1, door = { wood = { o = {ids open}, c = {ids closed} }, iron = ..., stone = ..., fence = ..., curtain = ... },
--     lever = {ids}, chest = {ids}, crate = {ids}, drawer = {ids}, coffin = {ids} }
-- A door or a lever that is used turns into its other item on the same tile: the client sees the old item leave the
-- tile and the new one come (Tile.onRemoveThing, Tile.onAddThing) inside a few ms. A container opened from the map is
-- Container.onOpen. Nothing else is sent: a door another player opens sounds by its distance like any other event.
S.WORLD_VERSION = 1
S.DOOR_MATERIALS = { 'wood', 'iron', 'stone', 'fence', 'curtain' }
S.CONTAINER_KINDS = { 'chest', 'crate', 'drawer', 'coffin' }
S.TRANSFORM_MS = 150      -- the old item left the tile at most this long before the new one came
S.MAX_WORLD_IDS = 20000   -- a bound on what one list of a message may name

local function idList(t, fn)
  if type(t) ~= 'table' then return 0 end
  local n = 0
  for _, v in ipairs(t) do
    local id = tonumber(v)
    if id and id > 0 and id < 65536 and id == math.floor(id) then
      n = n + 1
      if n > S.MAX_WORLD_IDS then break end
      fn(id)
    end
  end
  return n
end

-- the index item id -> { kind = 'door', mat = 'wood', open = true } | { kind = 'lever' } | { kind = 'container', key = 'chest' };
-- an empty index for a message of another version or shape
function S.worldIndex(data)
  local index = {}
  if type(data) ~= 'table' or tonumber(data.v) ~= S.WORLD_VERSION then return index end
  if type(data.door) == 'table' then
    for _, mat in ipairs(S.DOOR_MATERIALS) do
      local d = data.door[mat]
      if type(d) == 'table' then
        idList(d.o, function(id) index[id] = { kind = 'door', mat = mat, open = true } end)
        idList(d.c, function(id) index[id] = { kind = 'door', mat = mat, open = false } end)
      end
    end
  end
  idList(data.lever, function(id) index[id] = { kind = 'lever' } end)
  for _, k in ipairs(S.CONTAINER_KINDS) do
    idList(data[k], function(id) if not index[id] then index[id] = { kind = 'container', key = k } end end)
  end
  return index
end

-- the event of a door or a lever that turned from oldId into newId; nil when it is no such pair
function S.transformKey(index, oldId, newId)
  oldId, newId = tonumber(oldId) or 0, tonumber(newId) or 0
  local a, b = index[oldId], index[newId]
  if not a or not b or oldId == newId then return nil end
  if a.kind == 'lever' and b.kind == 'lever' then return 'lever' end
  if a.kind == 'door' and b.kind == 'door' then
    if a.open == b.open then return nil end -- locked to unlocked of the same state is no opening
    if b.mat == 'curtain' or a.mat == 'curtain' then return 'door_curtain' end
    return 'door_' .. b.mat .. (b.open and '_open' or '_close')
  end
  return nil
end

-- tile watch: the items of the index that left a tile a moment ago. key: 'x,y,z'
function S.newWatch() return { gone = {} } end
function S.posKey(pos)
  if type(pos) ~= 'table' or pos.x == nil then return nil end
  return tostring(pos.x) .. ',' .. tostring(pos.y) .. ',' .. tostring(pos.z)
end
-- an item left a tile (only items of the index are kept)
function S.noteRemoved(w, index, key, id, now)
  id = tonumber(id)
  if not key or not id or not index[id] then return end
  w.gone[key] = { id = id, at = now }
end
-- an item came to a tile: the event key when it is the other half of a door or lever that just left the same tile
function S.noteAdded(w, index, key, id, now)
  local g = key and w.gone[key]
  if not g then return nil end
  w.gone[key] = nil
  if now - g.at > S.TRANSFORM_MS then return nil end
  return S.transformKey(index, g.id, id)
end
function S.pruneWatch(w, now)
  for k, g in pairs(w.gone) do
    if now - g.at > S.TRANSFORM_MS then w.gone[k] = nil end
  end
end

-- the event of a container opened from the map (its item id); nil for a bag, a backpack or anything not named
function S.containerKey(index, itemId)
  local e = index[tonumber(itemId) or 0]
  return e and e.kind == 'container' and e.key or nil
end

-- ---------------------------------------------------------------- animals (O888)
-- creatures by name (lower case) -> sound set; each one in view calls now and then at its own random time. The
-- hideouts have no farm animals (game_hideout builds tiles only): the stock farm creatures of the towns and fields call.
S.ANIMALS = {
  ['cow'] = 'animal_cow', ['bull'] = 'animal_cow', ['calf'] = 'animal_cow',
  ['pig'] = 'animal_pig', ['boar'] = 'animal_pig',
  ['sheep'] = 'animal_sheep', ['black sheep'] = 'animal_sheep', ['lamb'] = 'animal_sheep',
  ['chicken'] = 'animal_chicken', ['hen'] = 'animal_chicken', ['rooster'] = 'animal_chicken',
  ['turkey'] = 'animal_turkey',
  ['bison'] = 'animal_bison', ['buffalo'] = 'animal_bison',
  ['wasp'] = 'animal_bees', ['bee'] = 'animal_bees', ['bee swarm'] = 'animal_bees', ['killer bee'] = 'animal_bees',
}
S.ANIMAL_DIST = 7          -- tiles: farther animals stay quiet
S.ANIMAL_MIN_MS = 6000     -- one creature calls again after 6..16 s
S.ANIMAL_MAX_MS = 16000
S.ANIMAL_GAP = 2500        -- any two animal calls at least this far apart

function S.animalKey(name)
  if type(name) ~= 'string' then return nil end
  return S.ANIMALS[name:lower()]
end

function S.newAnimals() return { next = {}, last = -math.huge } end

-- One pass over the creatures in view: list of { id, name, dist }. Returns key, dist of the one that calls now, or nil.
-- A creature first seen gets its first call at a random time; ones out of reach or gone are forgotten.
-- rand(a, b): an integer a..b
function S.animalPick(st, list, now, rand)
  rand = rand or function(a, b) return math.random(a, b) end
  local seen, best = {}, nil
  for _, c in ipairs(list or {}) do
    local key = S.animalKey(c.name)
    local id = tonumber(c.id)
    local dist = tonumber(c.dist) or 99
    if key and id and dist <= S.ANIMAL_DIST then
      seen[id] = true
      local at = st.next[id]
      if not at then
        st.next[id] = now + rand(math.floor(S.ANIMAL_MIN_MS / 2), S.ANIMAL_MAX_MS)
      elseif now >= at and (not best or dist < best.dist) then
        best = { id = id, key = key, dist = dist }
      end
    end
  end
  for id in pairs(st.next) do
    if not seen[id] then st.next[id] = nil end
  end
  if not best or now - st.last < S.ANIMAL_GAP then return nil end
  st.last = now
  st.next[best.id] = now + rand(S.ANIMAL_MIN_MS, S.ANIMAL_MAX_MS)
  return best.key, best.dist
end

-- ---------------------------------------------------------------- monster families (O891)
-- The server names the families once at login (opcode 124, action `families`; worldsound_core.lua W.familiesMessage):
--   { v = 1, f = { undead = { 'skeleton', 'ghoul', ... }, ghost = { ... }, ... } }   (names in lower case)
-- Where each sound comes from (chaossound.lua):
--   hurt    a damage number of yours on a creature (g_map.onImpactText, mode dealt, its creature id)
--   attack  a hit you take: the nearest monster with a family within ATTACK_DIST (an adjacent one first)
--   death   a monster in view whose health reaches 0 (Creature.onHealthPercentChange), anyone's kill
--   idle    a monster of an idle family in view, now and then (S.barkPick)
S.FAMILY_VERSION = 1
S.MAX_FAMILY_NAMES = 5000
S.ATTACK_DIST = 7

-- name (lower case) -> family; an empty index for a message of another version or shape
function S.familyIndex(data)
  local index = {}
  if type(data) ~= 'table' or tonumber(data.v) ~= S.FAMILY_VERSION or type(data.f) ~= 'table' then return index end
  local n = 0
  for _, fam in ipairs(S.FAMILIES) do
    local list = data.f[fam]
    if type(list) == 'table' then
      for _, name in ipairs(list) do
        if type(name) == 'string' and name ~= '' then
          n = n + 1
          if n > S.MAX_FAMILY_NAMES then return index end
          index[name:lower()] = fam
        end
      end
    end
  end
  return index
end

function S.familyOf(index, name)
  if type(index) ~= 'table' or type(name) ~= 'string' then return nil end
  return index[name:lower()]
end

-- the set key of a family's event, or nil (a family with no idle sound, an unknown family)
function S.monsterKey(family, event)
  if type(family) ~= 'string' or type(event) ~= 'string' then return nil end
  local key = 'm_' .. family .. '_' .. event
  return S.SETS[key] and key or nil
end

-- the monster that hit you: list of { id, family, dist } (monsters in view with a family). The nearest within
-- ATTACK_DIST; the lower id on a tie, so the same pack keeps one voice. Returns the entry or nil.
function S.attackerPick(list)
  local best
  for _, c in ipairs(list or {}) do
    local d = tonumber(c.dist) or 99
    if c.family and d <= S.ATTACK_DIST then
      if not best or d < best.dist or (d == best.dist and (tonumber(c.id) or 0) < (tonumber(best.id) or 0)) then
        best = { id = c.id, family = c.family, dist = d }
      end
    end
  end
  return best
end

-- idle calls: like the farm animals, each creature in view calls at its own random time
S.BARK_DIST = 7
S.BARK_MIN_MS = 9000
S.BARK_MAX_MS = 22000
S.BARK_GAP = 3500

function S.newBarks() return { next = {}, last = -math.huge } end

-- One pass over the monsters in view: list of { id, family, dist }. Returns key, dist of the one that calls now, or nil.
-- rand(a, b): an integer a..b
function S.barkPick(st, list, now, rand)
  rand = rand or function(a, b) return math.random(a, b) end
  local seen, best = {}, nil
  for _, c in ipairs(list or {}) do
    local key = S.monsterKey(c.family, 'idle')
    local id = tonumber(c.id)
    local dist = tonumber(c.dist) or 99
    if key and id and dist <= S.BARK_DIST then
      seen[id] = true
      local at = st.next[id]
      if not at then
        st.next[id] = now + rand(math.floor(S.BARK_MIN_MS / 2), S.BARK_MAX_MS)
      elseif now >= at and (not best or dist < best.dist) then
        best = { id = id, key = key, dist = dist }
      end
    end
  end
  for id in pairs(st.next) do
    if not seen[id] then st.next[id] = nil end
  end
  if not best or now - st.last < S.BARK_GAP then return nil end
  st.last = now
  st.next[best.id] = now + rand(S.BARK_MIN_MS, S.BARK_MAX_MS)
  return best.key, best.dist
end

-- ---------------------------------------------------------------- the moments of O1036
-- a boss telegraph (game_telegraph, the parsed area { z, tiles = { {x, y}, ... } }): tiles from the player to its nearest
-- tile; another floor is out of reach
function S.areaDist(pos, area)
  if type(pos) ~= 'table' or type(area) ~= 'table' or type(area.tiles) ~= 'table' then return S.MAX_DIST + 1 end
  if tonumber(area.z) ~= tonumber(pos.z) then return S.MAX_DIST + 1 end
  local best = math.huge
  for _, t in ipairs(area.tiles) do
    local d = math.max(math.abs((tonumber(t.x) or 0) - pos.x), math.abs((tonumber(t.y) or 0) - pos.y))
    if d < best then best = d end
  end
  return best == math.huge and S.MAX_DIST + 1 or best
end

-- a toast of the notifications opcode action `journey` (game_chaosnotify): a main quest step "Title 3/12: step", a
-- Seasonal Journey objective or chapter. The last step of a count (12/12) is the quest done, the rest a step.
function S.journeyEvent(text)
  if type(text) ~= 'string' or text == '' then return nil end
  local i, n = text:match('(%d+)%s*/%s*(%d+)')
  if i and tonumber(i) == tonumber(n) and tonumber(n) > 0 then return 'quest_done' end
  return 'quest_step'
end

-- the player's money after an NPC trade (g_game.onPlayerGoods while a trade window is open): less is a buy, more a
-- sale; nil when it did not change or there is nothing to compare with
function S.goodsEvent(before, after)
  before, after = tonumber(before), tonumber(after)
  if not before or not after or before == after then return nil end
  return after < before and 'npc_buy' or 'npc_sell'
end

-- the words a creature says when it drinks a potion (server potions_config.lua `sound`)
S.POTION_WORDS = { ['aaaah...'] = true }
function S.isPotionTalk(text)
  return type(text) == 'string' and S.POTION_WORDS[text:lower()] == true
end

-- the gains of every set from the levels (soundlevels.lua is loaded before this file; game_chaossound.otmod)
S.prepare()
