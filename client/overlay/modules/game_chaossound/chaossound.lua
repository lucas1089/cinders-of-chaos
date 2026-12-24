-- Game sound (O238; client/MANIFEST.md "Game sound"): short sounds for the fight, spells and rewards. Lua only, no base
-- patch beyond 0032 (the sound framework, g_sounds). The rules (which sound, how loud, the rate limits) are in
-- soundlogic.lua; this file connects them to the client.
--
-- Where each event comes from:
--   your hit, critical hit    g_map.onImpactText (base patch 0100): a damage number of mode "dealt"; a hit you take is mode "received"
--   a kill                    Creature.onHealthPercentChange to 0 on a monster that a number of yours hit in the last 2.5 s
--   heavy layer (O872)        a low thump (synth/, client/tools/gen_heavy_hit_sounds.py) under your crit and your kill
--   spell casts               a magic effect added to a tile (Tile.onAddThing; the engine switch is
--                             g_game.enableTileThingLuaCallback, shared with game_tileoverlays); the effect id is mapped
--                             to an element with game_visualfx's VisualFxLogic.EFFECT_THEME
--   dodge, block              the dodge whoosh (416) / the stock block hit (3) on the player's own tile
--   level up                  LocalPlayer.onLevelChange to a higher level
--   rare loot                 game_lootfilter forwards each kill's drops (onLootKill); silent when the loot filter's own
--                             rule sound already played for that kill
--   goals                     game_goals forwards "done" (onGoalDone)
--   windows, buttons          UIWindow.onVisibilityChange and UIButton.onMouseRelease (off by default)
--   boss warning (O1036)      game_telegraph calls onTelegraph(area) when a danger area is drawn on the floor
--   potion (O1036)            a creature says the potion words ("Aaaah...", server potions_config.lua) in reach (g_game.onTalk)
--   your death (O1036)        LocalPlayer.onHealthChange to 0
--   quest step / done (O1036) game_chaosnotify calls onJourney(text) for a `journey` toast (a main quest step "3/12",
--                             the last of a count is the quest done; the Seasonal Journey's objectives)
--   NPC buy / sell (O1036)    g_game.onPlayerGoods while an NPC trade is open: the money went down (buy) or up (sale)
--   other modules' sounds     playOther(path, gain, opts): the combo chimes (game_spellranks) and the loot filter's rule
--                             sounds (game_lootfilter) play through the engine like these, at the game volume
--   monster voices (O891)     the family of each monster by name (the server's `families` on opcode 124): a creature
--                             you hit yelps (hurt), the nearest one when you are hit snarls (attack), any monster that
--                             dies in reach cries (death), idle families call now and then; at most 3 voices at once
--
-- Volume: the engine plays every sound with g_sounds.play (not the Effect channel's play, which cuts the sound before it:
-- one sound at a time); the gain is the module's volume x the Effect channel's gain (the client's own sound options,
-- SoundChannels.Effect; the Interface sounds use the UI channel when the client has one) x the distance fade. The client's
-- audio switch (g_sounds.isAudioEnabled) and a disabled channel mute everything. A client without g_sounds logs once and
-- plays nothing. Every engine call is guarded.

local S = ChaosSoundLogic

local SETTLE_MS = 2500      -- after the game starts: no window and button sounds (the windows come up)
local KEEPALIVE_MS = 2000   -- the engine's tile callback switch is re-asserted this often while spell sounds are on
local ANIMAL_TICK_MS = 1000 -- the creatures in view are looked at this often for an animal call (O888)

local settings = S.normalize(nil)
local mixer = S.newMixer()
local myHits = S.newHits()
local window       -- the Sound page of Settings (ChaosSoundPage)
local pageHooks
local updatingUi = false
local noSoundLogged = false
local reported = {}
local events, handlers = {}, {}
local gameStartedAt = 0
local lastLevel
local themesCache
local lastPlayed          -- {key, file, gain, at}: the last sound (for the in-game check)
local preloaded = false
local live = {}           -- sources started and not yet ended (S.track / S.reap)
local missing = {}        -- files reported missing (logged once each)
local WORLD_OPCODE = 124  -- ChaosOpcodes.worldSound (server worldsound.lua, O888): the doors, levers and containers by id
local worldIndex = {}     -- S.worldIndex of the server's message
local worldWatch = S.newWatch()
local animals = S.newAnimals()
local familyIndex = {}    -- S.familyIndex of the server's `families` message (O891): monster name -> family
local barks = S.newBarks()

local function safe(name, fn)
  return function(...)
    local ok, res = pcall(fn, ...)
    if not ok then
      if not reported[name] then
        reported[name] = true
        g_logger.warning('[chaossound] ' .. name .. ': ' .. tostring(res))
      end
      return nil
    end
    return res
  end
end

local function nowMs()
  return g_clock.millis()
end

-- ---------------------------------------------------------------- engine
local function hasSounds()
  if g_sounds then return true end
  if not noSoundLogged then
    noSoundLogged = true
    g_logger.warning('[chaossound] this client has no sound support (g_sounds, base patch 0032): game sounds are not played')
  end
  return false
end

-- the channel a group plays on: the Effect channel, and for the interface sounds the UI channel when the client has one
local function channelOf(group)
  if not g_sounds.getChannel then return nil end
  local id
  if group == 'ui' and type(ENumericSoundType) == 'table' then id = ENumericSoundType.UI end
  id = id or (type(SoundChannels) == 'table' and SoundChannels.Effect) or nil
  if not id then return nil end
  local ok, ch = pcall(g_sounds.getChannel, id)
  return ok and ch or nil
end

-- 0..1: the client's own volume for this group (0 when the audio is off or the channel is disabled); 1 when unknown
local function clientVolume(group)
  if g_sounds.isAudioEnabled then
    local ok, on = pcall(g_sounds.isAudioEnabled)
    if ok and on == false then return 0 end
  end
  local ch = channelOf(group)
  if not ch then return 1 end
  if ch.isEnabled then
    local ok, on = pcall(ch.isEnabled, ch)
    if ok and on == false then return 0 end
  end
  if ch.getGain then
    local ok, gain = pcall(ch.getGain, ch)
    if ok and type(gain) == 'number' then return math.max(0, math.min(1, gain)) end
  end
  return 1
end

-- false when the file is not in the client (a sound that is not shipped must not reach the engine: it logs an error for it)
local function fileThere(path)
  if not (g_resources and g_resources.fileExists) then return true end
  local ok, there = pcall(g_resources.fileExists, path)
  if not ok or there then return true end
  if not missing[path] then
    missing[path] = true
    g_logger.warning('[chaossound] sound file missing: ' .. path)
  end
  return false
end

local function playFile(path, gain, ms, pitch)
  if not fileThere(path) then return false end
  local ok, src = pcall(g_sounds.play, path, 0, gain)
  if not ok then
    if not reported[path] then
      reported[path] = true
      g_logger.warning('[chaossound] ' .. path .. ': ' .. tostring(src))
    end
    return false
  end
  if src ~= nil and pitch and pitch ~= 1 and src.setPitch then pcall(src.setPitch, src, pitch) end -- O1036: the spread
  if src ~= nil then S.track(live, src, nowMs(), ms) end
  return src ~= nil
end

-- stop the sources that ran past their length, let the ended ones go
function reapSources()
  if #live == 0 then return end
  local function alive(src) return src.isPlaying == nil or src:isPlaying() end
  for _, src in ipairs(S.reap(live, nowMs(), alive)) do pcall(src.stop, src) end
end

local function preload()
  if preloaded or not hasSounds() or not g_sounds.preload then return end
  preloaded = true
  -- the engine keeps only a file that decodes to 100000 bytes or less (gen_sfx.py checks it); anything longer is streamed
  for _, name in ipairs(S.allFiles()) do
    local path = S.DIR .. name .. '.ogg'
    if fileThere(path) then pcall(g_sounds.preload, path) end
  end
  for _, path in ipairs(S.synthFiles()) do -- O872: the synthesised heavy layer
    if fileThere(path) then pcall(g_sounds.preload, path) end
  end
end

-- one event: the mixer decides, the engine plays. opts.dist: tiles from the player
local function fire(key, dist)
  if not settings.enabled then return false end
  local set = S.SETS[key]
  if not set or not settings[set.group] then return false end
  if not hasSounds() then return false end
  local volume = clientVolume(set.group)
  if volume <= 0 then return false end
  local path, gain, pitch = S.request(mixer, key, nowMs(), { dist = dist, settings = settings, volume = volume })
  if not path then return false end
  lastPlayed = { key = key, file = path, gain = gain, pitch = pitch, at = nowMs() }
  local played = playFile(path, gain, set.ms, pitch)
  -- O872: the heavy thump under a crit or a kill of yours (its own gap and burst rules, so a spray is one thump)
  local layer = S.layerOf(key)
  if played and layer then fire(layer, dist) end
  return played
end

-- ---------------------------------------------------------------- the player
local function playerPos()
  if not g_game.isOnline() then return nil end
  local p = g_game.getLocalPlayer()
  return p and p:getPosition() or nil
end

local function distanceTo(pos)
  return S.distance(playerPos(), pos)
end

-- ---------------------------------------------------------------- monsters (O891): family sounds
local function monstersOn()
  return settings.enabled and settings.monsters and next(familyIndex) ~= nil
end

local function familyOfCreature(c)
  if not c or not c.isMonster or not c:isMonster() then return nil end
  return S.familyOf(familyIndex, c:getName())
end

-- the monsters in view that have a family: { id, family, dist }
local function monstersInView(me)
  local list = {}
  if not g_map.getSpectators or not me then return list end
  for _, c in ipairs(g_map.getSpectators(me, false) or {}) do
    local fam = familyOfCreature(c)
    if fam then list[#list + 1] = { id = c:getId(), family = fam, dist = S.distance(me, c:getPosition()) } end
  end
  return list
end

local function monsterHurt(creatureId, pos)
  if not monstersOn() or not g_map.getCreatureById then return end
  local fam = familyOfCreature(g_map.getCreatureById(tonumber(creatureId) or 0))
  local key = S.monsterKey(fam, 'hurt')
  if key then fire(key, distanceTo(pos)) end
end

local function monsterAttack()
  if not monstersOn() then return end
  local me = playerPos()
  local who = S.attackerPick(monstersInView(me))
  local key = who and S.monsterKey(who.family, 'attack')
  if key then fire(key, who.dist) end
end

-- ---------------------------------------------------------------- combat: damage numbers and kills
local function onImpactText(thing, text, mode, typeId, value, percent, creatureId, pos)
  if not settings.enabled then return false end
  local key = S.impactEvent(mode, typeId, value)
  if not key then return false end
  if mode == S.MODE.DAMAGE_DEALT then S.noteHit(myHits, creatureId, nowMs()) end
  if settings.combat then
    fire(key, mode == S.MODE.DAMAGE_DEALT and distanceTo(pos) or 0)
  end
  -- the creature's own voice (O891): the one you hit yelps, the one that hit you snarls
  if mode == S.MODE.DAMAGE_DEALT then
    monsterHurt(creatureId, pos)
  elseif mode == S.MODE.DAMAGE_RECEIVED then
    monsterAttack()
  end
  return false -- never drops the number
end

local function onHealthPercentChange(creature, percent)
  if not settings.enabled or percent == nil or percent > 0 then return end
  if not creature or creature:isLocalPlayer() or not creature:isMonster() then return end
  local dist = distanceTo(creature:getPosition())
  -- the death cry of its family (O891): any monster in reach, whoever killed it
  if monstersOn() then
    local key = S.monsterKey(familyOfCreature(creature), 'death')
    if key then fire(key, dist) end
  end
  if not settings.combat or not S.isMyKill(myHits, creature:getId(), nowMs()) then return end
  fire('kill', dist)
end

-- ---------------------------------------------------------------- spells: magic effects
local function themes()
  if themesCache == nil then
    local vfx = modules.game_visualfx
    local logic = vfx and vfx.VisualFxLogic
    themesCache = logic and logic.EFFECT_THEME or false
    if not themesCache then
      g_logger.warning('[chaossound] game_visualfx is not loaded: spell sounds are not played')
    end
  end
  return themesCache or nil
end

-- ---------------------------------------------------------------- world: doors, levers, containers, animals (O888)
local function worldOn()
  return settings.enabled and settings.world and g_game.isOnline()
end

local function onWorldItems(protocol, opcode, msg)
  if type(msg) ~= 'table' then return end
  if msg.action == 'items' then
    worldIndex = S.worldIndex(msg.data)
  elseif msg.action == 'families' then
    familyIndex = S.familyIndex(msg.data)
  end
end

local function itemId(thing)
  if not thing or not thing.isItem or not thing:isItem() then return nil end
  return thing:getId()
end

local function onRemoveThing(tile, thing)
  if not worldOn() or not next(worldIndex) then return end
  local id = itemId(thing)
  if id then S.noteRemoved(worldWatch, worldIndex, S.posKey(tile:getPosition()), id, nowMs()) end
end

local function onWorldAdd(tile, thing)
  if not worldOn() or not next(worldIndex) then return end
  local id = itemId(thing)
  if not id then return end
  local pos = tile:getPosition()
  local key = S.noteAdded(worldWatch, worldIndex, S.posKey(pos), id, nowMs())
  if key then fire(key, distanceTo(pos)) end
end

local function onContainerOpen(container, previous)
  if not worldOn() or previous or not container or not container.getContainerItem then return end
  local item = container:getContainerItem()
  local key = item and S.containerKey(worldIndex, item:getId())
  if key then fire(key, 1) end
end

-- monsters of an idle family growl, moan or chitter now and then (O891)
local function barkTick(me)
  if not monstersOn() or not g_game.isOnline() then return end
  local key, dist = S.barkPick(barks, monstersInView(me), nowMs())
  if key then fire(key, dist) end
end

local function animalTick()
  local me = playerPos()
  if me then barkTick(me) end
  if not worldOn() or not g_map.getSpectators then return end
  if not me then return end
  local list = {}
  for _, c in ipairs(g_map.getSpectators(me, false) or {}) do
    if c ~= nil and not c:isPlayer() and not c:isNpc() then
      list[#list + 1] = { id = c:getId(), name = c:getName(), dist = S.distance(me, c:getPosition()) }
    end
  end
  local key, dist = S.animalPick(animals, list, nowMs())
  if key then fire(key, dist) end
end

local function onAddThing(tile, thing)
  if not thing then return end
  if not thing:isEffect() then
    onWorldAdd(tile, thing)
    return
  end
  if not (settings.enabled and (settings.spells or settings.combat)) then return end
  local key, own = S.effectEvent(thing:getId(), themes())
  if not key then return end
  local pos = tile:getPosition()
  local dist = distanceTo(pos)
  if own and dist > 0 then return end
  fire(key, dist)
end

-- the tile callback switch is shared with game_tileoverlays (it turns it off with its option): keep it on while we need it
local function wantTileCallback()
  return settings.enabled and (settings.spells or settings.combat or settings.world) and g_game.isOnline()
end

local function keepTileCallback()
  if not g_game.enableTileThingLuaCallback then return end
  if wantTileCallback() then
    if not (g_game.isTileThingLuaCallbackEnabled and g_game.isTileThingLuaCallbackEnabled()) then
      g_game.enableTileThingLuaCallback(true)
    end
  end
end

-- ---------------------------------------------------------------- O1036: potion, death, NPC trade
local function onTalk(name, level, mode, text, channelId, pos)
  if not S.isPotionTalk(text) or type(pos) ~= 'table' then return end
  fire('potion', distanceTo(pos))
end

local lastHealth
local function onHealthChange(player, health, maxHealth)
  health = tonumber(health)
  if not health then return end
  local was = lastHealth
  lastHealth = health
  if health <= 0 and was and was > 0 then fire('player_death', 0) end
end

local trade = { open = false, money = nil }
local function onOpenNpcTrade() trade.open, trade.money = true, nil end
local function onCloseNpcTrade() trade.open, trade.money = false, nil end
local function onPlayerGoods(money)
  if not trade.open then return end
  local key = S.goodsEvent(trade.money, money)
  trade.money = tonumber(money)
  if key then fire(key, 0) end
end

-- ---------------------------------------------------------------- level up
local function onLevelChange(player, level, percent, oldLevel)
  level = tonumber(level)
  if not level then return end
  local was = tonumber(oldLevel)
  if not was or was < 1 then was = lastLevel end
  lastLevel = level
  -- the first level the client is told about at login is not a level up
  if nowMs() - gameStartedAt < SETTLE_MS then return end
  if was and level > was then fire('levelup', 0) end
end

-- ---------------------------------------------------------------- interface
local function onVisibilityChange(widget, visible)
  if not (settings.enabled and settings.ui) or not g_game.isOnline() then return end
  if nowMs() - gameStartedAt < SETTLE_MS or not widget or widget == window then return end
  if not widget:getParent() then return end
  fire(visible and 'ui_open' or 'ui_close', 0)
end

local function onMouseRelease(button, mousePos, mouseButton)
  if not (settings.enabled and settings.ui) or not g_game.isOnline() then return false end
  if nowMs() - gameStartedAt < SETTLE_MS then return false end
  if mouseButton ~= MouseLeftButton or not button:isEnabled() then return false end
  if mousePos and button.containsPoint and not button:containsPoint(mousePos) then return false end
  fire('ui_click', 0)
  return false -- never takes the click
end

-- ---------------------------------------------------------------- hooks other modules call
-- game_lootfilter: a kill's drops (the server's rare-drop lines) and whether its own rule sound played for the kill
function onLootKill(data, alerted)
  if type(data) ~= 'table' then return end
  local key = S.lootEvent(data.drops, alerted)
  if key then fire(key, 0) end
end

-- game_goals: a goal was completed
function onGoalDone()
  fire('goal', 0)
end

-- game_telegraph: a danger area was drawn on the floor (its parsed area: z, tiles); warns when it is in reach
function onTelegraph(area)
  return fire('warn', S.areaDist(playerPos(), area))
end

-- game_chaosnotify: a `journey` toast (a main quest step or the Seasonal Journey)
function onJourney(text)
  local key = S.journeyEvent(text)
  return key and fire(key, 0) or false
end

-- any module: a file of its own played the way the game sounds are (O1036). g_sounds.play, so two of them sound together
-- (the Effect channel's play cut the one before); the client's audio switch and channel gain; opts.volume: also the
-- game sound volume of the Sound page; opts.group: that switch and the master switch must be on. Returns true when it played.
function playOther(path, gain, opts)
  opts = type(opts) == 'table' and opts or {}
  if type(path) ~= 'string' or not hasSounds() then return false end
  if opts.group and not (settings.enabled and settings[opts.group]) then return false end
  local g = (tonumber(gain) or 1) * clientVolume(opts.group or 'events')
  if opts.volume then g = g * (S.VOLUMES[settings.volume] or 0) end
  g = math.max(0, math.min(1, g))
  if g <= 0 then return false end
  lastPlayed = { key = opts.key or 'other', file = path, gain = g, at = nowMs() }
  return playFile(path, g, tonumber(opts.ms) or 2000)
end

-- any module: play an event of the sets by name (a sound for a feature that has its own hook), dist in tiles
function playEvent(key, dist)
  return fire(key, tonumber(dist) or 0)
end

function getLastSound()
  return lastPlayed
end

-- the family of a creature name (the server's table), for the terminal and other modules
function getFamily(name)
  return S.familyOf(familyIndex, name)
end

-- ---------------------------------------------------------------- settings
local function loadSettings()
  settings = S.normalize(g_settings.getNode('chaosSound'))
end

local function saveSettings()
  g_settings.setNode('chaosSound', settings)
end

local function volumeNames()
  return { quiet = tr('Quiet'), normal = tr('Normal'), loud = tr('Loud') }
end

-- a control of the Sound page (inside its cards)
local function W(id)
  if not window then return nil end
  local ok, w = pcall(window.recursiveGetChildById, window, id)
  return ok and w or nil
end

-- ---------------------------------------------------------------- region music (game_chaosmusic, O408): its settings live there
local MUSIC_IDS = { 'musicEnabled', 'musicVolumeLabel', 'musicVolume', 'musicVolumeValue', 'musicBackground' }

local function music()
  local mu = modules.game_chaosmusic
  return mu and type(mu.getSettings) == 'function' and type(mu.setSettings) == 'function' and mu or nil
end

local function refreshMusic()
  if not W('musicEnabled') then return end
  local mu = music()
  local ms = mu and mu.getSettings() or nil
  if not ms then
    for _, id in ipairs(MUSIC_IDS) do W(id):setEnabled(false) end
    return
  end
  W('musicEnabled'):setEnabled(true)
  W('musicEnabled'):setChecked(ms.enabled)
  W('musicVolume'):setValue(ms.volume)
  W('musicVolumeValue'):setText(tostring(ms.volume) .. '%')
  for _, id in ipairs({ 'musicVolumeLabel', 'musicVolume', 'musicVolumeValue', 'musicBackground' }) do
    W(id):setEnabled(ms.enabled)
  end
  W('musicBackground'):setChecked(ms.background)
end

local function onMusicChange()
  if updatingUi or not window then return end
  local mu = music()
  if not mu then return end
  mu.setSettings({ enabled = W('musicEnabled'):isChecked(), volume = W('musicVolume'):getValue(),
    background = W('musicBackground'):isChecked() })
  updatingUi = true
  refreshMusic()
  updatingUi = false
end

-- ---------------------------------------------------------------- biome ambience (game_chaosambience, O891): its settings live there
local AMBIENCE_IDS = { 'ambienceEnabled', 'ambienceVolume', 'ambienceVolumeValue' }

local function ambience()
  local am = modules.game_chaosambience
  return am and type(am.getSettings) == 'function' and type(am.setSettings) == 'function' and am or nil
end

local function refreshAmbience()
  if not W('ambienceEnabled') then return end
  local am = ambience()
  local as = am and am.getSettings() or nil
  if not as then
    for _, id in ipairs(AMBIENCE_IDS) do W(id):setEnabled(false) end
    return
  end
  W('ambienceEnabled'):setEnabled(true)
  W('ambienceEnabled'):setChecked(as.enabled)
  W('ambienceVolume'):setValue(as.volume)
  W('ambienceVolumeValue'):setText(tostring(as.volume) .. '%')
  for _, id in ipairs({ 'ambienceVolume', 'ambienceVolumeValue' }) do
    W(id):setEnabled(as.enabled)
  end
end

local function onAmbienceChange()
  if updatingUi or not window then return end
  local am = ambience()
  if not am then return end
  am.setSettings({ enabled = W('ambienceEnabled'):isChecked(), volume = W('ambienceVolume'):getValue() })
  updatingUi = true
  refreshAmbience()
  updatingUi = false
end

-- ---------------------------------------------------------------- footsteps (game_chaosfootsteps, O892): its settings live there
local FOOTSTEP_IDS = { 'footstepsEnabled', 'footstepsVolume', 'footstepsVolumeValue' }

local function footsteps()
  local fs = modules.game_chaosfootsteps
  return fs and type(fs.getSettings) == 'function' and type(fs.setSettings) == 'function' and fs or nil
end

local function refreshFootsteps()
  if not W('footstepsEnabled') then return end
  local fs = footsteps()
  local st = fs and fs.getSettings() or nil
  if not st then
    for _, id in ipairs(FOOTSTEP_IDS) do W(id):setEnabled(false) end
    return
  end
  W('footstepsEnabled'):setEnabled(true)
  W('footstepsEnabled'):setChecked(st.enabled)
  W('footstepsVolume'):setValue(st.volume)
  W('footstepsVolumeValue'):setText(tostring(st.volume) .. '%')
  for _, id in ipairs({ 'footstepsVolume', 'footstepsVolumeValue' }) do
    W(id):setEnabled(st.enabled)
  end
end

local function onFootstepsChange()
  if updatingUi or not window then return end
  local fs = footsteps()
  if not fs then return end
  fs.setSettings({ enabled = W('footstepsEnabled'):isChecked(), volume = W('footstepsVolume'):getValue() })
  updatingUi = true
  refreshFootsteps()
  updatingUi = false
end

local function refreshWindow()
  if not window then return end
  updatingUi = true
  for _, id in ipairs({ 'enabled', 'combat', 'spells', 'events', 'world', 'monsters', 'ui' }) do W(id):setChecked(settings[id]) end
  local combo = W('volumeCombo')
  local names = volumeNames()
  combo:clearOptions()
  for _, k in ipairs(S.VOLUME_ORDER) do combo:addOption(names[k], k) end
  for i, k in ipairs(S.VOLUME_ORDER) do
    if k == settings.volume then combo:setCurrentIndex(i) end
  end
  for _, id in ipairs({ 'combat', 'spells', 'events', 'world', 'monsters', 'ui' }) do W(id):setEnabled(settings.enabled) end
  combo:setEnabled(settings.enabled)
  refreshMusic()
  refreshAmbience()
  refreshFootsteps()
  updatingUi = false
end

local function onUiChange()
  if updatingUi or not window then return end
  local t = {}
  for _, id in ipairs({ 'enabled', 'combat', 'spells', 'events', 'world', 'monsters', 'ui' }) do t[id] = W(id):isChecked() end
  local v = W('volumeCombo'):getCurrentOption()
  t.volume = v and S.VOLUMES[v.data] and v.data or settings.volume
  settings = S.normalize(t)
  saveSettings()
  refreshWindow()
  keepTileCallback()
end

local function host() return modules and modules.client_chaos_options end

-- the Sound page of Settings (client_chaos_options, UI revamp batch 13)
function show()
  local h = host()
  if h and h.openSettings then h.openSettings('sound') end
end

function hide()
  local h = host()
  if h and h.isSettingsOpen and h.isSettingsOpen('sound') then h.closeSettings() end
end

-- the hub menu's Sound card
function toggle()
  local h = host()
  if h and h.isSettingsOpen and h.isSettingsOpen('sound') then hide() else show() end
end

-- ---------------------------------------------------------------- game start and end
local function reset()
  mixer = S.newMixer()
  myHits = S.newHits()
  lastLevel = nil
  lastHealth = nil
  trade = { open = false, money = nil }
  gameStartedAt = nowMs()
  worldWatch = S.newWatch()
  animals = S.newAnimals()
  barks = S.newBarks()
end

-- the server sends the item list 1.5 s after the login; a module that came up later asks once with `hello`
local function askWorldItems()
  local protocol = g_game.getProtocolGame and g_game.getProtocolGame()
  if protocol and protocol.sendExtendedOpcode then
    protocol:sendExtendedOpcode(WORLD_OPCODE, json.encode({ action = 'hello' }))
  end
end

local function onGameStart()
  reset()
  preload()
  local p = g_game.getLocalPlayer()
  lastLevel = p and p:getLevel() or nil
  lastHealth = p and p.getHealth and p:getHealth() or nil
  keepTileCallback()
  if not next(worldIndex) or not next(familyIndex) then
    events.ask = scheduleEvent(safe('ask', function()
      events.ask = nil
      if g_game.isOnline() and (not next(worldIndex) or not next(familyIndex)) then askWorldItems() end
    end), 4000)
  end
end

local function onGameEnd()
  reset()
  worldIndex = {}
  familyIndex = {}
  reapSources()
end

local function tick()
  reapSources()
  if not g_game.isOnline() then return end
  keepTileCallback()
  S.prune(myHits, nowMs())
  S.pruneWatch(worldWatch, nowMs())
end

-- ---------------------------------------------------------------- init
function init()
  g_ui.importStyle('chaossound')
  loadSettings()
  handlers.map = { onImpactText = safe('impact', onImpactText) }
  handlers.creature = { onHealthPercentChange = safe('health', onHealthPercentChange) }
  handlers.tile = { onAddThing = safe('effect', onAddThing), onRemoveThing = safe('remove', onRemoveThing) }
  handlers.container = { onOpen = safe('container', onContainerOpen) }
  handlers.player = { onLevelChange = safe('level', onLevelChange), onHealthChange = safe('health', onHealthChange) }
  handlers.game = { onGameStart = safe('start', onGameStart), onGameEnd = safe('end', onGameEnd),
    onTalk = safe('talk', onTalk), onOpenNpcTrade = safe('trade', onOpenNpcTrade),
    onCloseNpcTrade = safe('trade', onCloseNpcTrade), onPlayerGoods = safe('goods', onPlayerGoods) }
  handlers.window = { onVisibilityChange = safe('window', onVisibilityChange) }
  handlers.button = { onMouseRelease = safe('click', onMouseRelease) }
  local h = host()
  local slot = h and h.settingsPage and h.settingsPage('sound')
  local ok, ui = false, 'no Settings page'
  if slot then ok, ui = pcall(g_ui.createWidget, 'ChaosSoundPage', slot) end
  if ok and ui then
    window = ui
    for _, id in ipairs({ 'enabled', 'combat', 'spells', 'events', 'world', 'monsters', 'ui' }) do W(id).onCheckChange = safe('ui', onUiChange) end
    W('volumeCombo').onOptionChange = safe('ui', onUiChange)
    if W('musicEnabled') then
      W('musicEnabled').onCheckChange = safe('music', onMusicChange)
      W('musicBackground').onCheckChange = safe('music', onMusicChange)
      W('musicVolume').onValueChange = safe('music', onMusicChange)
    end
    if W('ambienceEnabled') then
      W('ambienceEnabled').onCheckChange = safe('ambience', onAmbienceChange)
      W('ambienceVolume').onValueChange = safe('ambience', onAmbienceChange)
    end
    if W('footstepsEnabled') then
      W('footstepsEnabled').onCheckChange = safe('footsteps', onFootstepsChange)
      W('footstepsVolume').onValueChange = safe('footsteps', onFootstepsChange)
    end
    pageHooks = { onShow = safe('show', refreshWindow) }
    h.registerPage('sound', pageHooks)
  else
    g_logger.warning('[chaossound] settings page not loaded: ' .. tostring(ui))
  end
  connect(g_map, handlers.map)
  connect(Creature, handlers.creature)
  connect(Tile, handlers.tile)
  connect(LocalPlayer, handlers.player)
  connect(g_game, handlers.game)
  connect(UIWindow, handlers.window)
  connect(UIButton, handlers.button, true) -- before the base's own handler: it answers true for a pressed button, which ends the signal
  connect(Container, handlers.container)
  if ProtocolGame and ProtocolGame.registerExtendedJSONOpcode then
    pcall(ProtocolGame.registerExtendedJSONOpcode, WORLD_OPCODE, safe('world', onWorldItems))
  end
  events.tick = cycleEvent(safe('tick', tick), KEEPALIVE_MS)
  events.animals = cycleEvent(safe('animals', animalTick), ANIMAL_TICK_MS)
  if g_game.isOnline() then onGameStart() end
end

function terminate()
  for _, e in pairs(events) do removeEvent(e) end
  events = {}
  disconnect(Container, handlers.container)
  if ProtocolGame and ProtocolGame.unregisterExtendedJSONOpcode then
    pcall(ProtocolGame.unregisterExtendedJSONOpcode, WORLD_OPCODE)
  end
  disconnect(g_map, handlers.map)
  disconnect(Creature, handlers.creature)
  disconnect(Tile, handlers.tile)
  disconnect(LocalPlayer, handlers.player)
  disconnect(g_game, handlers.game)
  disconnect(UIWindow, handlers.window)
  disconnect(UIButton, handlers.button)
  -- the tile callback switch belongs to game_tileoverlays when it is loaded; without it nothing else needs the switch
  if not modules.game_tileoverlays and g_game.enableTileThingLuaCallback then g_game.enableTileThingLuaCallback(false) end
  for _, src in ipairs(S.reap(live, math.huge)) do pcall(src.stop, src) end
  local h = host()
  if pageHooks and h and h.unregisterPage then pcall(h.unregisterPage, 'sound', pageHooks) end
  pageHooks = nil
  if window then window:destroy() window = nil end
  handlers = {}
end
