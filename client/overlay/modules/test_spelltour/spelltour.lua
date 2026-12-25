-- spelltour.lua: TEST ONLY, the spell showcase tour of .github/workflows/spells-video.yml (O692, server/README.md "Spell showcase video (O692)").
-- Armed only by the environment variable CHAOS_SPELLTOUR=1 (spelltourlogic.lua parseEnv): then it logs in with the staff account of
-- CHAOS_LIVE_ACCOUNT / CHAOS_LIVE_PASSWORD (a group 6 character of one showcase class, made in the CI database; the class is
-- CHAOS_SPELLTOUR_CLASS), enters, sets the ranks with `/spellrank ID 20`, writes "spelltour: ready" (the script starts the recording on that
-- line) and plays the timeline of the class: every shown spell cast with no Form, Form I A / B, Form II A / B (the Form picked by opcode 168
-- `pick`), then the combos, each with a caption (pt-BR) naming the spell and the Form. It ends with "spelltour: done ok" and exits.
-- Without the variable init() returns at once: no window, no hotkey, no hub card. The password is never logged.
ChaosSpellTour = {}
local T = ChaosSpellTour
local L = ChaosSpellTourLogic

local cfg
local events = {}
local finished = false
local caption
local frames, badFrame = 0, false

local function log(text)
  g_logger.info('spelltour: ' .. text)
end

local function later(ms, fn)
  events[#events + 1] = scheduleEvent(function()
    local ok, err = pcall(fn)
    if not ok then
      log('fail error ' .. tostring(err))
      T.finish('error', false)
    end
  end, math.max(0, ms))
end

-- polls cond every 500 ms until it holds (then yes()) or ms ran out (then no())
local function waitFor(cond, ms, yes, no)
  local t0 = g_clock.millis()
  local function poll()
    local ok, v = pcall(cond)
    if ok and v then return yes() end
    if g_clock.millis() - t0 >= ms then return no() end
    later(500, poll)
  end
  poll()
end

local function me()
  return g_game.isOnline() and g_game.getLocalPlayer() or nil
end

-- a window that popped up on its own (daily reward, outfit) would hide the casts
local function closeWindows()
  local parents = {rootWidget}
  if modules.game_interface and modules.game_interface.getRootPanel then
    parents[#parents + 1] = modules.game_interface.getRootPanel()
  end
  for _, parent in ipairs(parents) do
    for _, w in ipairs(parent and parent:getChildren() or {}) do
      if w:isVisible() and w.getClassName and w:getClassName() == 'UIWindow' then
        log('window left open, closed: ' .. tostring(w:getId()))
        pcall(w.hide, w)
      end
    end
  end
end

-- a window that opens later (the patch notes open by themselves some seconds after the login, a daily reward, a level up) would
-- cover the film too: look again every 2 s until the tour ends
local function keepClear()
  if finished then return end
  closeWindows()
  scheduleEvent(keepClear, 2000)
end

-- One in-flight cast. The film also checks the independent server post-cast trace.
local pending, ready, groups, confirmed = nil, {}, {}, 0
local function beastFilm()
  return cfg.mode == 'new' and cfg.class == 'beastmaster'
end

local function castCooldown(id, delay)
  if id == pending and delay > 0 then
    local s, now = L.spell(id), g_clock.millis()
    ready[id] = now + math.max(delay, s.cooldown) + L.SLACK_MS
    groups[s.group] = now + s.groupCooldown + L.SLACK_MS
    if id ~= 248 then confirmed = confirmed + 1 end
    pending = nil
    log(('confirmed %d cooldown %d'):format(id, delay))
  end
end

function T.finish(state, ok)
  if ok and beastFilm() and (pending or confirmed ~= 4) then
    ok, state = false, pending and ('no cooldown for ' .. pending) or 'incomplete Beastmaster film'
  end
  if finished then return end
  finished = true
  log('done ' .. (ok and 'ok ' or 'fail ') .. tostring(state))
  -- Keep drawing and checking the final take until the recorder has stopped.
  if cfg.mode ~= 'new' and caption then pcall(function() caption:destroy() end) caption = nil end
  scheduleEvent(function() g_app.exit() end, cfg.mode == 'new' and 5000 or 1000)
end

local function characterNames()
  local out = {}
  for _, c in ipairs(type(G) == 'table' and G.characters or {}) do out[#out + 1] = c.name end
  return out
end

local function login(nextFn)
  if g_game.isOnline() then return nextFn() end
  local fs = ChaosFirstStart
  waitFor(function() return not (fs and fs.blocking and fs.blocking()) end, 60000, function()
    EnterGame.doLogin(cfg.account, cfg.password)
    waitFor(function()
      return (CharSelect and CharSelect.isVisible and CharSelect.isVisible()) or
        (CharacterList and CharacterList.isVisible and CharacterList.isVisible()) or g_game.isOnline()
    end, 120000, function()
      log('character list shown')
      nextFn()
    end, function()
      log('fail no character list in 120 s')
      T.finish('login failed', false)
    end)
  end, function()
    log('fail the first-start check holds the login')
    T.finish('login failed', false)
  end)
end

local function enter(nextFn)
  if not g_game.isOnline() then
    local i = L.pickCharacter(characterNames(), cfg.character) or 1
    if CharSelect and CharSelect.select then pcall(CharSelect.select, i, true) end
    if CharSelect and CharSelect.play then CharSelect.play() else CharacterList.doLogin() end
  end
  waitFor(function() return me() ~= nil end, 120000, function()
    later(6000, function()
      if not me() then
        log('fail in the game, then out again within 6 s')
        return T.finish('entry failed', false)
      end
      keepClear()
      local p = me():getPosition()
      log(('entered at %d,%d,%d'):format(p.x, p.y, p.z))
      nextFn()
    end)
  end, function()
    log('fail not in the game after 120 s')
    T.finish('entry failed', false)
  end)
end

-- the window fills the virtual screen of the recording (best effort: the log says what the window ended up as)
local function fitWindow()
  pcall(function() g_window.move({x = 0, y = 0}) end)
  pcall(function() g_window.resize({width = L.WINDOW.width, height = L.WINDOW.height}) end)
  local ok, w, h = pcall(function() return g_window.getWidth(), g_window.getHeight() end)
  if ok then log(('window %dx%d'):format(w, h)) end
end

-- ---------------------------------------------------------------- the caption over the game
local function showCaption(text)
  if not caption then
    caption = g_ui.createWidget('Label', rootWidget)
    pcall(function()
      caption:setId(cfg.mode == 'new' and 'spellTourFilm' or 'spellTourCaption')
      caption:setTextAlign(AlignCenter)
      caption:setColor('#ffe9a8')
      caption:setBackgroundColor('#000000b0')
      caption:setHeight(34)
      caption:setMarginTop(14)
      caption:addAnchor(AnchorTop, 'parent', AnchorTop)
      caption:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
      caption:setWidth(960)
      caption:setFocusable(false)
      caption:setPhantom(true)
    end)
  end
  pcall(function()
    caption:setText(text)
    caption:raise()
  end)
end

-- ---------------------------------------------------------------- the actions
local function distance(a, b)
  return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y))
end

-- Called by the video build before EVERY map draw, even in cooldown
-- gaps, at scene changes and after done. Never sample on a timer.
local chainSize = {[268]=4,[284]=3,[304]=4,[365]=3}
local axes = {{1,-1,"NE"},{-1,-1,"NO"},{-1,1,"SO"},{1,1,"SE"}}
local function layout(id, take)
  local axis = axes[take]
  local x, y = axis[1], axis[2]
  local d = id == 256 and 3 or 2
  local points = {{d*x,d*y}}
  if chainSize[id] then
    points[2], points[3] = {4*x,0}, {2*x,-2*y}
    if chainSize[id] == 4 then points[4] = {-x,-3*y} end
  end
  return points
end
local direction, expected, settle = 1, 1, 0
local function filmFrame()
  frames = frames + 1
  if badFrame then return false end
  local player = me()
  local pos = player and player:getPosition()
  local targets = 0
  if pos then
    for _, c in ipairs(g_map.getSpectators(pos, true)) do
      local summon = ChaosTargetGuard.isSummon(c)
      if c:isMonster() or summon then
        local name = c:getName():lower():gsub(' %[%d+%]$', '')
        local wolf = beastFilm() and ChaosTargetGuard.isOwnSummon(c)
          and (name == 'wolf' or name == 'war wolf')
        if not wolf then
          targets = targets + 1
          local at = c:getPosition()
          if summon or name ~= 'rat' or c:getHealthPercent() <= 0 or not at
              or at.z ~= pos.z or distance(pos, at) > 4 or distance(pos, at) == 0 then
            badFrame = true
          end
        end
      end
    end
  end
  if targets < 1 or targets > 4 or (g_clock.millis() > settle and targets ~= expected) or badFrame then
    badFrame = true
    log(('invalid frame %d targets %d'):format(frames, targets))
    later(0, function() T.finish('invalid frame', false) end)
    return false
  end
  return true
end

-- the nearest monster in view becomes the target (a spell that needs one); false when there is none
local function targetNearest(range, sceneId, selectTarget)
  local player = me()
  if not player then return false end
  local pos = player:getPosition()
  local ok, list = pcall(function() return g_map.getSpectators(pos, false) end)
  if not ok or type(list) ~= 'table' then return false end
  local best, bestD, count = nil, nil, 0
  local points = sceneId and layout(sceneId,direction)
  local seen = {}
  for _, c in ipairs(list) do
    if c:isMonster() and not (ChaosTargetGuard and ChaosTargetGuard.isSummon(c)) then
      local cp = c:getPosition()
      if cp and cp.z == pos.z and c:getHealthPercent() > 0 then
        count = count + 1
        local d = distance(pos, cp)
        if sceneId then
          for n, o in ipairs(points) do
            if cp.x == pos.x+o[1] and cp.y == pos.y+o[2] then
              seen[n] = true
              if n == 1 then best,bestD = c,d end
            end
          end
        elseif not bestD or d < bestD then best,bestD = c,d end
      end
    end
  end
  if not best or (range and bestD > range) then return false end
  if sceneId then
    if count ~= #points then return false end
    for n=1,#points do if not seen[n] then return false end end
    log(('F2 scene %d %s targets %d'):format(sceneId,axes[direction][3],count))
    if not selectTarget then return true end
  end
  -- Game.attack toggles the current target off when sent twice.
  local keep = g_game.getAttackingCreature() == best
  if not keep then g_game.attack(best) end
  if range then log(('target distance %d keep %s'):format(bestD, tostring(keep))) end
  return g_game.getAttackingCreature() == best
end

local function sendPick(spell, tier, pick)
  local protocol = g_game.getProtocolGame()
  if not protocol then return false end
  protocol:sendExtendedOpcode(L.OPCODE, json.encode({action = 'pick', data = {spell = spell, tier = tier, pick = pick}}))
  return true
end

local function act(a)
  local what = a['do']
  if what == 'seal' then
    log('seal ' .. a.seals)
    g_game.talk(L.SEAL_SAY .. a.seals)
  elseif what == 'awaken' then
    local protocol = g_game.getProtocolGame()
    if protocol then
      protocol:sendExtendedOpcode(L.OPCODE, json.encode({action = 'awaken', data = {spell = a.spell, slot = a.slot}}))
    end
    log(('awaken spell %d slot %d%s'):format(a.spell, a.slot, protocol and '' or ' (not connected)'))
  elseif what == 'rank' then
    log('rank ' .. a.spell)
    g_game.talk(L.RANK_SAY .. a.spell .. ' ' .. L.RANK)
  elseif what == 'caption' then
    if cfg.mode == 'new' then
      settle = g_clock.millis()+2500
      direction = a.caption.take or 1
      expected = chainSize[a.caption.spell] or 1
      g_game.talk('!film ' .. a.caption.spell .. ' ' .. direction)
    end
    local text = L.captionText(a.caption, rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr)
    if cfg.mode == 'new' then text = text .. '  /  ' .. axes[direction][3] .. '  /  ' .. expected .. (expected == 1 and ' alvo' or ' alvos') end
    log('caption ' .. text)
    showCaption(text)
  elseif what == 'pick' then
    log(('pick spell %d tier %d pick %d%s'):format(a.spell, a.tier, a.pick, sendPick(a.spell, a.tier, a.pick) and '' or ' (not connected)'))
  elseif what == 'cast' then
    local s = L.spell(a.spell)
    if not s then return log('fail no spell ' .. tostring(a.spell)) end
    if cfg.mode ~= 'new' and s.needTarget and not targetNearest() then
      log('no monster to target for ' .. s.name)
    end
    if cfg.mode == 'new' then
      pending = a.spell
      log(('attempt %d at %d ms'):format(a.spell, g_clock.millis()))
    end
    log(('cast %d %s%s'):format(a.spell, s.name, a.combo and (' (combo ' .. a.combo .. ' part ' .. a.part .. ')') or ''))
    g_game.talk(s.words)
  elseif what == 'phase' then
    log('phase ' .. a.name)
  elseif what == 'finish' then
    T.finish('script played', true)
  end
end

-- Advance serially so a slow frame or a late cooldown cannot compress the next gap.
local function playNew(list, startAt)
  local index, shift, waiting = 1, 0, nil
  local function step()
    if finished then return end
    if not me() then return T.finish('left the game', false) end
    local now = g_clock.millis()
    while list[index].at < 0 do index = index + 1 end
    local a = list[index]
    local due = startAt + shift + a.at
    if now < due then return later(due - now, step) end
    if pending then return T.finish('no cooldown for ' .. pending, false) end
    if a['do'] == 'cast' then
      local s = L.spell(a.spell)
      local free = math.max(ready[s.id] or 0, groups[s.group] or 0)
      if free > now then return later(free - now, step) end
      if s.id == 301 or s.id == 303 then
        local pos, alive = me():getPosition(), false
        for _, c in ipairs(g_map.getSpectators(pos, false)) do
          if ChaosTargetGuard.isOwnSummon(c) and c:getHealthPercent() > 0 then alive = true end
        end
        if not alive then
          if waiting == 'bond' then return T.finish('no live companion after Wild Bond', false) end
          local bond = L.spell(248)
          free = math.max(ready[248] or 0, groups[bond.group] or 0)
          if free > now then return later(free - now, step) end
          waiting = 'bond'
          act({['do']='cast', spell=248})
          return later(2700, step)
        end
      end
      if s.id ~= 248 and not targetNearest(s.needTarget and s.range or 3, s.id, s.needTarget) then
        if now - due > 20000 then return T.finish('no target for ' .. s.id, false) end
        return later(250, step)
      end
    end
    shift, index, waiting = now - startAt - a.at, index + 1, nil
    act(a)
    if not finished then later(list[index].at - a.at, step) end
  end
  later(cfg.seconds * 1000, function() T.finish('time limit', false) end)
  step()
end

local function play(list, startAt)
  if cfg.mode == 'new' then return playNew(list, startAt) end
  local limit = cfg.seconds * 1000
  for _, a in ipairs(list) do
    if a.at >= 0 then
      if a.at > limit and a['do'] ~= 'finish' then
        -- the time limit of the film: the script ends where it is
      else
        later(startAt + a.at - g_clock.millis(), function()
          if finished then return end
          if not me() then
            log('fail out of the game')
            return T.finish('left the game', false)
          end
          act(a)
        end)
      end
    end
  end
  if list[#list].at > limit then
    later(startAt + limit - g_clock.millis(), function() T.finish('time limit', true) end)
  end
end

-- Only this armed client process. Do not write options or mute combat FX.
local function clearBackdrop()
  local weather, fx, notices = modules.game_chaosweather, modules.game_visualfx, modules.game_chaosnotify
  if weather then
    weather.setEnabled(false)
    weather.setAmbientEnabled(false)
  end
  if fx then
    fx.onOption('weather', false)
    fx.onOption('ambientParticles', false)
    fx.onOption('atmosphere', 1) -- AtmosLogic.OFF
    fx.onOption('screenGrade', false)
  end
  if notices then
    notices.hideAllNotifications()
    notices.addNotification = function() end
    notices.showDanger = function() end
  end
end

local function tour()
  if cfg.mode == 'new' then clearBackdrop() end
  pcall(function() g_game.setChaseMode(DontChase) end)
  local list, length = L.timelineFor(cfg)
  if not list then
    log('fail ' .. tostring(length))
    return T.finish('no timeline', false)
  end
  local kinds, combos = L.shows(cfg.class, cfg.mode)
  local names = {}
  for k in pairs(kinds) do names[#names + 1] = k end
  table.sort(names)
  log(('class %s: %d actions, %d s long; Form kinds: %s; combos: %s'):format(cfg.class, #list, math.floor(length / 1000), table.concat(names, ' '), table.concat(combos, ' ')))
  -- the set-up (ranks) runs before the ready line, at its negative times from "now + the length of the set-up"
  local first = 0
  for _, a in ipairs(list) do if a.at < first then first = a.at end end
  local base = g_clock.millis() - first
  for _, a in ipairs(list) do
    if a.at < 0 then
      later(base + a.at - g_clock.millis(), function() act(a) end)
    end
  end
  local readyAt = base
  later(readyAt - g_clock.millis(), function()
    fitWindow()
    pcall(function() g_app.setMaxFps(30) end)
    local function start()
      log('ready')
      play(list, g_clock.millis())
    end
    if cfg.mode ~= 'new' then return start() end
    g_ui.onSpellFilmFrame = filmFrame
    showCaption('')
    -- Let the window resize and the old UI queue drain before x11grab.
    later(1000, function()
      if frames == 0 or badFrame then return T.finish('frame guard unavailable or invalid', false) end
      log('frame guard active')
      start()
    end)
  end)
end

function T.init()
  local err
  cfg, err = L.parseEnv(os.getenv)
  if not cfg then
    if err ~= 'off' then log('not armed: ' .. tostring(err)) end
    return
  end
  connect(g_game, {onSpellCooldown = castCooldown})
  log(('armed: account %s, class %s, at most %d s of film'):format(cfg.account, cfg.class, cfg.seconds))
  -- game_chaosspells and game_spellranks are sandboxed: their data tables live in modules.<name>, not in _G, where the logic reads them
  local mods = rawget(_G, 'modules') or {}
  for name, key in pairs({game_chaosspells = 'ChaosSpellData', game_spellranks = 'ChaosFormsData', client_chaos_locale = 'ChaosLocale'}) do
    local value = mods[name] and mods[name][key]
    if rawget(_G, key) == nil and value ~= nil then rawset(_G, key, value) end
  end
  if rawget(_G, 'ChaosSpellData') == nil then log('no spell data: game_chaosspells not loaded') end
  if rawget(_G, 'ChaosFormsData') == nil then log('no Forms data: game_spellranks not loaded') end
  -- the login, the set-up, the film and the outro: the client leaves by itself when a step never came (the script cuts it first)
  later((cfg.seconds + 900) * 1000, function() T.finish('watchdog', false) end)
  later(8000, function() login(function() enter(tour) end) end)
end

function T.terminate()
  if cfg and cfg.mode == 'new' then g_ui.onSpellFilmFrame = nil end
  if cfg then disconnect(g_game, {onSpellCooldown = castCooldown}) end
  for _, e in ipairs(events) do removeEvent(e) end
  events = {}
  if caption then pcall(function() caption:destroy() end) caption = nil end
end
