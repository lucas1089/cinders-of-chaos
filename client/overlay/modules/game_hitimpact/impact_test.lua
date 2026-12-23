-- luajit impact_test.lua && lua5.3 impact_test.lua (from any folder; CI runs it in the client loop). Weight of a hit (O1093): the
-- rules, then the module on a fake engine (every spark gone in the end, no timer while nothing plays, nothing touches the game).
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end
dofile(dir .. 'impact_logic.lua')
local I = HitImpactLogic
local DEALT, TAKEN, OTHERS = 21, 22, 25

-- ---------------------------------------------------------------- the rules
eq(I.knock(DEALT, 0, 10, 60), 2, 'a scratch still moves the body')
eq(I.knock(DEALT, 0, 2000, 60), 6, 'a fifth of its health: the full throw')
eq(I.knock(DEALT, 0, 9000, 60), 6, 'never more for a plain hit')
eq((I.knock(DEALT, 1, 2000, 60)), 9, 'a critical hit throws further') eq(select(2, I.knock(DEALT, 1, 2000, 60)), 60, 'and holds')
eq(select(2, I.knock(DEALT, 0, 2000, 60)), 0, 'a plain hit does not hold')
eq((I.knock(DEALT, 1, 9000, 100)), I.KNOCK.cap, 'the cap')
eq((I.knock(OTHERS, 0, 2000, 60)), 4, 'the hits of others are smaller') eq((I.knock(TAKEN, 0, 2000, 60)), 4, 'so are the ones you take')
eq((I.knock(DEALT, 0, 2000, 0)), 0, 'the slider at 0: nothing') eq((I.knock(DEALT, 0, nil, 60)), 2, 'no share known')
for _, t in ipairs({ 2, 3, 4, 9 }) do eq((I.knock(DEALT, t, 2000, 60)), 0, 'no blow, no knock: type ' .. t) end
eq((I.knock(23, 0, 2000, 60)), 0, 'a heal does not knock')
local last = 0
for p = 0, 3000, 50 do
  local px = I.knock(DEALT, 0, p, 60)
  eq(px >= last, true, 'a bigger hit never throws less') last = px
end
eq(I.lunge(0, 60), 4, 'the lunge') eq(I.lunge(1, 60), 7, 'a critical lunge') eq(I.lunge(0, 0), 0, 'no lunge at 0')

local names = { { 0, -1 }, { 1, -1 }, { 1, 0 }, { 1, 1 }, { 0, 1 }, { -1, 1 }, { -1, 0 }, { -1, -1 } }
for i, v in ipairs(names) do eq(I.heading(v[1], v[2]), i - 1, 'heading ' .. i) end
eq(I.heading(5, -1), 2, 'five east, one north: east')
eq(I.vector({ x = 1, y = 1, z = 7 }, { x = 1, y = 1, z = 7 }), nil, 'one tile: no direction')
eq(I.vector({ x = 1, y = 1, z = 7 }, { x = 2, y = 1, z = 6 }), nil, 'two floors: no direction')
eq(I.vector(nil, { x = 2, y = 1, z = 6 }), nil, 'unknown')
eq(I.adjacent(1, -1), true, 'next to you') eq(I.adjacent(2, 0), false, 'a tile between')

eq(I.sparkFor(DEALT, 0), 'hit', 'your hit') eq(I.sparkFor(DEALT, 1), 'crit', 'your critical hit')
eq(I.sparkFor(OTHERS, 1), nil, 'not the ones of others') eq(I.sparkFor(TAKEN, 0), nil, 'not on you') eq(I.sparkFor(DEALT, 2), nil, 'no burn tick')

local steel = I.tint(nil)
eq(steel, '#ffd6a0', 'no colour: warm steel') eq(I.tint('#cc0000'), steel, 'a red number too') eq(I.tint('#c0c0c0'), steel, 'and a grey one')
eq(I.tint({ r = 255, g = 153, b = 0 }), '#ffbb54', 'fire stays orange, its core hot')
eq(I.tint({ 255, 153, 0 }), I.tint('#ff9900'), 'every shape of a colour')
eq(I.tint('#0a0a0a'), steel, 'near black says nothing')
eq(I.tint('#0000ff'):sub(6, 7), 'ff', 'energy keeps its blue')

local gate = I.newGate()
eq(I.pass(gate, 100, 1, 90), true, 'first') eq(I.pass(gate, 150, 1, 90), false, 'too soon') eq(I.pass(gate, 150, 2, 90), true, 'another one')
eq(I.pass(gate, 151, 1, 0), true, 'a critical hit does not wait')
for n = 1, 500 do I.pass(gate, 3000 + n * 10, n, 90) end
local kept = 0
for _ in pairs(gate.at) do kept = kept + 1 end
eq(kept < 320, true, 'the memory does not grow for ever (' .. kept .. ')')

-- the pictures have the size the table says
for _, kind in ipairs(I.KINDS) do
  local a, f = I.ART[kind], io.open(dir .. 'images/' .. I.ART[kind].file .. '.png', 'rb')
  eq(f ~= nil, true, 'the picture ' .. kind)
  if f then
    local b = f:read(24); f:close()
    local function u32(i) local w, x, y, z = b:byte(i, i + 3); return ((w * 256 + x) * 256 + y) * 256 + z end
    eq(u32(17), a.w * a.frames, kind .. ' width') eq(u32(21), a.h * a.rows, kind .. ' height')
  end
  eq(I.frame(kind, 0), 0, 'the first frame') eq(I.frame(kind, I.duration(kind) - 1), a.frames - 1, 'the last frame')
  eq(I.frame(kind, I.duration(kind)), nil, 'then over') eq(I.duration(kind) <= 320, true, 'short')
end
eq(I.clip('hit', 2, 3), '128 192 64 64', 'a clip') eq(I.clip('kill', 1, 5), '96 0 96 96', 'the kill has one row')
local ox, oy = I.bodyOffset(1)
eq(ox, 0, 'a small body: over its tile') eq(oy < 0, true, 'at the chest')
ox = I.bodyOffset(3)
eq(ox, -0.6, 'a 3 x 3 look stands to the upper left') eq(I.sparkTiles('hit', 3) > I.sparkTiles('hit', 1), true, 'and takes a bigger burst')
eq(I.optionOn(nil), true, 'on by default') eq(I.optionOn(false), false, 'off') eq(I.optionOn('x'), true, 'junk')

-- ---------------------------------------------------------------- the module on a fake engine
local now, queue, live, knocks, opts, warned = 100000, {}, 0, {}, { hitImpact = true }, 0
function cycleEvent(fn, ms) local e = { fn = fn, ms = ms, at = now + ms }; queue[e] = true; return e end
function removeEvent(e) queue[e] = nil end
local function pending() local n = 0 for _ in pairs(queue) do n = n + 1 end return n end
local function run(ms)
  for _ = 1, ms do
    now = now + 1
    local due = {}
    for e in pairs(queue) do if e.at <= now then due[#due + 1] = e end end
    for _, e in ipairs(due) do if queue[e] then e.at = now + e.ms; e.fn() end end
  end
end
g_clock = { millis = function() return now end }
g_logger = { warning = function(t) warned = warned + 1; print('WARN ' .. t) end }
g_sprites = { spriteSize = function() return 32 end }
g_things = { getThingType = function(id) return { getWidth = function() return id == 9 and 3 or 1 end } end }
g_client = { knockCreature = function(id, dx, dy, px, hold) knocks[#knocks + 1] = { id, dx, dy, px, hold }; return true end,
  clearCreatureKnocks = function() knocks = {} end }
local made = {}
g_ui = { createWidget = function()
  live = live + 1
  local w = { set = {} }
  function w:isDestroyed() return self.gone == true end
  function w:destroy() if not self.gone then self.gone = true; live = live - 1 end end
  for _, m in ipairs({ 'Phantom', 'ImageSource', 'ImageSmooth', 'ImageColor', 'ImageClip', 'MarginLeft', 'MarginTop' }) do
    w['set' .. m] = function(self, v) self.set[m] = v end
  end
  function w:resize(a, b) self.set.w, self.set.h = a, b end
  made[#made + 1] = w
  return w
end }
local overlays = {}
Tile = { addOverlayWidget = function(_, w) overlays[w] = true end, hasOverlayWidget = function(_, w) return overlays[w] == true end,
  removeOverlayWidget = function(_, w) overlays[w] = nil end }
local function creature(id, x, y, look)
  return { getId = function() return id end, getPosition = function() return { x = x, y = y, z = 7 } end,
    getOutfit = function() return { type = look or 1 } end, isWalking = function(self) return self.walking == true end }
end
local me, foe, far = creature(1, 10, 10), creature(2, 11, 10), creature(3, 10, 4, 9)
local all = { me, foe, far }
g_map = { getCreatureById = function(id) return all[id] end, getTile = function() return Tile end }
g_game = { getLocalPlayer = function() return me end, getAttackingCreature = function() return foe end }
local damage = {}
modules = {
  client_settings = { getOption = function(n) return opts[n] end },
  game_visualfx = { impactIntensity = function() return opts.power or 60 end },
  game_damagescatter = { impactColour = function(t) return damage[t] end },
  game_interface = { getMapPanel = function() return {
    getVisibleDimension = function() return { width = 15, height = 11 } end, getRect = function() return { width = 960, height = 704 } end,
    isKeepAspectRatioEnabled = function() return false end } end },
}
local hooks = {}
function connect(obj, h) hooks[obj] = h end
function disconnect(obj) hooks[obj] = nil end
dofile(dir .. 'hitimpact.lua')
init()
local function hit(mode, typeId, id, percent, colour)
  local text = { getColor = function() return '#ffffff' end }
  damage[text] = colour
  return hooks[g_map].onImpactText(text, '100', mode, typeId, 100, percent or 2000, id, { x = 0, y = 0, z = 7 })
end

eq(hit(DEALT, 0, 2, 2000, { r = 255, g = 153, b = 0 }), false, 'the number is never cancelled')
eq(#knocks, 2, 'the monster is thrown and you lean in')
eq(knocks[1][1], 2, 'the monster first') eq(knocks[1][2], 1, 'away from you') eq(knocks[1][4], 6, 'by the full throw')
eq(knocks[2][1], 1, 'you') eq(knocks[2][2], 1, 'toward it') eq(knocks[2][4], 4, 'by the lunge')
eq(live, 1, 'one spark') eq(made[1].set.ImageColor, '#ffbb54', 'in the colour the number had before the pixel font turned it white')
eq(made[1].set.ImageClip, '0 128 64 64', 'thrown to the east') eq(made[1].set.Phantom, true, 'it takes no click')
eq(pending(), 1, 'one timer')
hit(DEALT, 0, 2)
eq(live, 1, 'a second hit at once: no second spark') eq(#knocks, 2, 'nor a second throw')
run(I.duration('hit') + 40)
eq(live, 0, 'the spark is over') eq(next(overlays), nil, 'and off its tile') eq(pending(), 0, 'no timer while nothing plays')

knocks = {}
hit(DEALT, 1, 3, 500)
eq(#knocks, 1, 'a monster far away: you do not lean') eq(knocks[1][3], -6, 'thrown north') eq(knocks[1][5], 60, 'and held')
eq(made[#made].set.ImageSource:match('crit$'), 'crit', 'the bigger burst') eq(made[#made].set.w, math.floor(64 * I.sparkTiles('crit', 3) + 0.5), 'as big as the body asks')
onKill(3, { x = 10, y = 4, z = 7 })
eq(live, 2, 'the killing blow bursts too')
run(400) eq(live, 0, 'all gone')

knocks = {}
hit(TAKEN, 0, 1) eq(#knocks, 1, 'a hit on you') eq(knocks[1][2], -1, 'throws you away from the one you fight') eq(live, 0, 'without sparks')
knocks = {} hit(OTHERS, 0, 2) eq(#knocks, 0, 'a fight of others: no direction, no throw')
run(300) knocks = {} me.walking = true hit(DEALT, 0, 2) eq(#knocks, 1, 'no lunge while you walk') me.walking = nil
run(400) knocks = {} hit(DEALT, 2, 2) eq(#knocks + live, 0, 'a burn tick does nothing')

for n = 1, 40 do all[100 + n] = creature(100 + n, 20 + n, 10); hit(DEALT, 0, 100 + n) end
eq(live, I.MAX_ALIVE, 'an area spell on forty monsters: a bounded number of sparks')
hit(DEALT, 1, 2) eq(live, I.MAX_ALIVE, 'a critical hit takes the oldest one\'s place')
onOption('hitImpact', false) eq(live, 0, 'switched off: gone at once') eq(pending(), 0, 'with the timer')
hit(DEALT, 1, 2) onKill(2, { x = 11, y = 10, z = 7 }) eq(live + #knocks, 0, 'and nothing after')
onOption('hitImpact', true)
run(400) opts.power = 0 hit(DEALT, 1, 2) onKill(2, { x = 11, y = 10, z = 7 }) eq(live + #knocks, 0, 'the slider at 0 is off too') opts.power = nil
ChaosAccess = { flashMs = function(ms) return ms / 2 end }
hit(DEALT, 1, 2) eq(live, 0, 'reduced flash: no sparks') eq(#knocks, 2, 'the bodies still move') ChaosAccess = nil
run(400) knocks = {} g_client.knockCreature = nil hit(DEALT, 1, 2) eq(live, 1, 'a client without the patch: the sparks alone')
terminate() eq(live, 0, 'unloaded: nothing left') eq(pending(), 0, 'no timer left') eq(warned, 0, 'no warning')

local f = io.open(dir .. 'hitimpact.lua') local src = f:read('*a') f:close()
for _, bad in ipairs({ 'g_game.walk', 'g_game.attack(', 'sendExtendedOpcode', 'g_game.talk', 'g_game.move' }) do
  eq(src:find(bad, 1, true), nil, 'it never calls ' .. bad)
end
print(string.format('impact_test: %d checks, %d failed', checks, fails))
if fails > 0 then os.exit(1) end
