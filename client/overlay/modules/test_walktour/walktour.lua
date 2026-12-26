-- walktour.lua: TEST ONLY, the walk tour of tools/ci/walk_tour.py (O1133, server/README.md "Walk tour (O1133)").
-- Armed only by the environment variable CHAOS_WALKTOUR=1 (walktourlogic.lua parseEnv): then it logs in, enters the game
-- through the port of the script's delay line, asks server/tools/walk_stage.lua for the test field and walks it round by
-- round. "walktour: net NAME" asks the script for a connection, "walktour: keys Up Right" for the keys it holds down on the
-- virtual screen ("walktour: keys" lets go of all). After each walk everything stands still and the client's places are
-- compared with the server's: "walktour: check ok" or "walktour: check FAULT". Without the variable init() returns at
-- once: no window, no hotkey, no hub card. The password is never logged.
ChaosWalkTour = {}
local T = ChaosWalkTour
local L = ChaosWalkTourLogic

local cfg, rand, arena
local events = {}
local finished = false
local waiting            -- {n, done}: the check that waits for its answer
local checkNo = 0
local walked = nil       -- L.walkStart: what the walk since the last check did
local clicks = false     -- the leg walks by clicks: a key down is no proof of it
local held = nil         -- {since, stoodAt, stops, longest, ms}: a key held on an open lane
local loginWorld, listening

local function log(text)
  g_logger.info('walktour: ' .. text)
end

local function later(ms, fn)
  events[#events + 1] = scheduleEvent(function()
    if finished then return end
    local ok, err = pcall(fn)
    if not ok then
      log('fail error ' .. tostring(err))
      T.finish('error')
    end
  end, ms)
end

local function waitFor(cond, ms, yes, no)
  local start = g_clock.millis()
  local function poll()
    local ok, v = pcall(cond)
    if ok and v then return yes() end
    if g_clock.millis() - start >= ms then return no() end
    later(200, poll)
  end
  poll()
end

local function me()
  return g_game.isOnline() and g_game.getLocalPlayer() or nil
end

local function say(text)
  g_game.talk('!walk ' .. text)
end

-- counts the steps from now on, or stops counting
local function count(on)
  local p = me()
  if not p then return end
  if on and not walked then walked = L.walkStart(p:getPosition()) end
  if walked then L.walkSwitch(walked, p:getPosition(), on) end
end

local function keys(list)
  count(#list > 0 and not clicks)
  log('keys' .. (#list > 0 and ' ' .. table.concat(list, ' ') or ''))
end

function T.finish(how)
  if finished then return end
  log('keys')
  log('done ' .. tostring(how))
  finished = true
  scheduleEvent(function() g_app.exit() end, 1000)
end

local function onText(mode, text)
  if type(text) ~= 'string' or text:sub(1, 7) ~= '[walk] ' then return end
  local x, y, z = text:match('^%[walk%] arena (%d+),(%d+),(%d+)')
  if x then arena = {x = tonumber(x), y = tonumber(y), z = tonumber(z)} end
  if text:find('^%[walk%] error') then log('fail ' .. text) end
  local answer = L.parseCheck(text)
  if answer and waiting and answer.n == waiting.n then
    local done = waiting.done
    waiting = nil
    done(answer)
  end
end

-- the windows a login opens by themselves take the keyboard: closed all through the tour
local function keepWindowsClosed()
  if finished then return end
  for _, w in ipairs(rootWidget:getChildren()) do
    if w:isVisible() and w.getClassName and w:getClassName() == 'UIWindow' then pcall(w.hide, w) end
  end
  scheduleEvent(keepWindowsClosed, 500)
end

local function clientState(server)
  local p = me()
  local pos = p:getPosition()
  local tile = g_map.getTile(pos)
  local copies, others = 0, {}
  for dx = -8, 8 do
    for dy = -6, 6 do
      local at = {x = server.pos.x + dx, y = server.pos.y + dy, z = server.pos.z}
      local t = g_map.getTile(at)
      for _, c in ipairs(t and t:getCreatures() or {}) do
        if c:getId() == p:getId() then copies = copies + 1 else others[c:getId()] = at end
      end
    end
  end
  local onTile = false
  for _, c in ipairs(tile and tile:getCreatures() or {}) do
    if c:getId() == p:getId() then onTile = true end
  end
  return {pos = pos, centre = g_map.getCentralPosition(), onTile = onTile, copies = copies, walking = p:isWalking(), others = others}
end

local function check(round, nextFn)
  keys({})
  held = nil
  me():stopAutoWalk() -- else the client's own retry goes on to the clicked tile
  g_game.stop()
  say('hold')
  later(L.SETTLE_MS, function()
    checkNo = checkNo + 1
    local n = checkNo
    local label = ('%s %d %s'):format(round.net, round.speed, round.leg.name)
    waiting = {n = n, done = function(answer)
      local faults = L.compare(answer, clientState(answer))
      local count = 0
      for _ in pairs(answer.others) do count = count + 1 end
      if #faults == 0 then
        log(('check ok %s at %s monsters %d'):format(label, L.str(answer.pos), count))
      else
        log(('check FAULT %s: %s'):format(label, table.concat(faults, '; ')))
      end
      log(L.walkLine(label, walked, answer.pos))
      walked = nil
      say('go')
      later(300, nextFn)
    end}
    say('check ' .. n)
    later(L.ANSWER_MS, function()
      if waiting and waiting.n == n then
        waiting, walked = nil, nil
        log('check FAULT ' .. label .. ': no answer of the server')
        nextFn()
      end
    end)
  end)
end

-- a held key on an open lane: how long the picture of the character stands still between two steps
local function watchHeld()
  if finished then return end
  local p = me()
  if walked and p then L.walkSee(walked, p:getPosition()) end
  if held and p then
    local now = g_clock.millis()
    if p:isWalking() then
      if held.stoodAt and held.moved then
        local gap = now - held.stoodAt
        held.stood = held.stood + gap
        held.longest = math.max(held.longest, gap)
        if gap > L.STEP_SLACK * p:getStepDuration() then held.stops = held.stops + 1 end
      end
      held.stoodAt, held.moved = nil, true
    elseif not held.stoodAt then
      held.stoodAt = now
    end
  end
  scheduleEvent(watchHeld, 10)
end

local function holdKeys(list, ms, label, nextFn)
  keys(list)
  held = {since = g_clock.millis(), stood = 0, longest = 0, stops = 0}
  later(ms, function()
    local h = held
    held = nil
    if h then
      log(('held %s ms %d stood %d longest %d stops %d moved %s'):format(label, g_clock.millis() - h.since, h.stood, h.longest, h.stops,
        tostring(h.moved == true)))
    end
    nextFn()
  end)
end

local function randomTile()
  for _ = 1, 40 do
    local pos = {x = arena.x + rand(33) - 1, y = arena.y + rand(28) - 1, z = arena.z}
    local t = g_map.getTile(pos)
    if t and t:isWalkable() and not L.same(pos, me():getPosition()) then return pos end
  end
end

local moves = {}

-- the longest straight hold the lane of 46 tiles allows at this speed
function moves.lane(round, i, nextFn)
  say(i % 2 == 1 and 'to 1 1 0' or 'to 44 1 0')
  later(1200, function()
    local step = math.max(50, me():getStepDuration())
    local ms = math.min(round.leg.ms, step * 38)
    holdKeys({i % 2 == 1 and 'Right' or 'Left'}, ms, ('%s %d lane'):format(round.net, round.speed), nextFn)
  end)
end

function moves.diagonal(round, i, nextFn)
  local ends = {{7, 7, {'Down', 'Right'}}, {14, 14, {'Up', 'Left'}}, {7, 14, {'Up', 'Right'}}, {14, 7, {'Down', 'Left'}}}
  local e = ends[(i - 1) % 4 + 1]
  say(('to %d %d 0'):format(e[1], e[2]))
  later(1200, function()
    keys(e[3])
    later(round.leg.ms, nextFn)
  end)
end

function moves.keys(round, i, nextFn)
  local stop = g_clock.millis() + round.leg.ms
  local function turn()
    if g_clock.millis() >= stop then return nextFn() end
    if rand(9) == 1 then keys({}) else keys(L.KEYS[rand(#L.KEYS)]) end
    later(60 + rand(600), turn)
  end
  turn()
end

-- clicked paths, some of them broken off by another click or by a key
function moves.path(round, i, nextFn)
  local stop = g_clock.millis() + round.leg.ms
  local function click()
    if g_clock.millis() >= stop then return nextFn() end
    keys({})
    local pos = randomTile()
    if pos then
      count(true)
      me():autoWalk(pos)
    end
    later(500 + rand(1800), function()
      if rand(3) == 1 then
        keys(L.KEYS[rand(#L.KEYS)])
        later(100 + rand(400), click)
      else
        click()
      end
    end)
  end
  click()
end

-- down and up the staircase, with a turn before the end of the way now and then
function moves.stairs(round, i, nextFn)
  local stop = g_clock.millis() + round.leg.ms
  local down = i % 2 == 1
  local function go()
    if g_clock.millis() >= stop then return nextFn() end
    keys({down and 'Down' or 'Up'})
    down = not down
    later(500 + rand(1600), go)
  end
  if i == 1 or i == 4 then say('to 40 11 0') end
  later(1000, function()
    stop = g_clock.millis() + round.leg.ms
    go()
  end)
end

local function playLeg(round, nextFn)
  local leg = round.leg
  log(('leg %s %d %s'):format(round.net, round.speed, leg.name))
  local f = leg.from
  clicks = leg.kind == 'path'
  say(('to %d %d %d'):format(f[1], f[2], f[3]))
  say('speed ' .. round.speed)
  later(1200, function()
    say('pack ' .. (leg.pack or 0))
    local i = 0
    local function one()
      i = i + 1
      if i > leg.checks then return nextFn() end
      if leg.shove then say('shove on') end
      if leg.kind == 'keys' or leg.kind == 'path' then
        -- shoves may leave the character by the stairs or a wall; every other walk starts in the middle again
        if i % 3 == 1 then say(('to %d %d %d'):format(f[1], f[2], f[3])) end
      end
      say('speed ' .. round.speed)
      later(400, function() moves[leg.kind](round, i, function() check(round, one) end) end)
    end
    later(600, one)
  end)
end

local function tour()
  connect(g_game, {onTextMessage = onText})
  listening = true
  keepWindowsClosed()
  watchHeld()
  say('arena')
  waitFor(function() return arena and me() and L.same(me():getPosition(), {x = arena.x + 2, y = arena.y + 2, z = arena.z}) end, 20000, function()
    log('ready')
    local plan, i, net = L.plan(cfg), 0, nil
    local function nextRound()
      i = i + 1
      local round = plan[i]
      if not round then return T.finish('ok') end
      if not me() then
        log('fail out of the game')
        return T.finish('left the game')
      end
      if round.net ~= net then
        net = round.net
        log('net ' .. net)
      end
      later(1500, function() playLeg(round, nextRound) end)
    end
    nextRound()
  end, function()
    log('fail no test field in 20 s')
    T.finish('no field')
  end)
end

local function charSelect()
  return modules.client_chaos_charselect and modules.client_chaos_charselect.CharSelect -- sandboxed: never in _G
end

local function login(nextFn)
  local fs = ChaosFirstStart
  waitFor(function() return not (fs and fs.blocking and fs.blocking()) end, 60000, function()
    EnterGame.doLogin(cfg.account, cfg.password)
    waitFor(function()
      local cs = charSelect()
      return (cs and cs.isVisible and cs.isVisible()) or
        (CharacterList and CharacterList.isVisible and CharacterList.isVisible())
    end, 120000, nextFn, function()
      log('fail no character list in 120 s')
      T.finish('login failed')
    end)
  end, function()
    log('fail the first-start check holds the login')
    T.finish('login failed')
  end)
end

local function enter(nextFn)
  loginWorld = g_game.loginWorld
  g_game.loginWorld = function(account, password, world, host, port, ...)
    log('game port goes through the delay line')
    return loginWorld(account, password, world, host, cfg.port, ...)
  end
  local cs = charSelect()
  if cs and cs.choose and cs.choose(cfg.character) then cs.play() else CharacterList.doLogin() end
  waitFor(function() return me() ~= nil end, 120000, function()
    pcall(function() g_window.move({x = 0, y = 0}) end)
    pcall(function() g_window.resize(L.WINDOW) end)
    later(10000, function()
      if not me() then
        log('fail in the game, then out again within 10 s')
        return T.finish('entry failed')
      end
      log('entered')
      nextFn()
    end)
  end, function()
    log('fail not in the game after 120 s')
    T.finish('entry failed')
  end)
end

function T.init()
  local err
  cfg, err = L.parseEnv(os.getenv)
  if not cfg then
    if err ~= 'off' then log('not armed: ' .. tostring(err)) end
    return
  end
  rand = L.random(cfg.seed)
  log('armed, seed ' .. cfg.seed)
  later(8000, function() login(function() enter(tour) end) end)
end

function T.terminate()
  finished = true
  for _, e in ipairs(events) do removeEvent(e) end
  events = {}
  if loginWorld then g_game.loginWorld = loginWorld end
  if listening then disconnect(g_game, {onTextMessage = onText}) end
end
