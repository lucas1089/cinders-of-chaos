-- luajit gamepad_core_test.lua && lua5.3 gamepad_core_test.lua (CI runs it from the repo root)
-- The game controller (O1118): the eight ways of the stick, the presses with and without LT, the target of the right stick, the
-- settings, the pt-BR of every name; then gamepad.lua on a fake engine: walk, stop, slots pressed / held / let go, a window with
-- the keys, unplugged in mid-step, the actions, use and talk, the target guard.
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'gamepad_core.lua')
local C = GamepadCore
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

-- the stick
local ways = { [0] = { 0, -1000 }, { 1000, 0 }, { 0, 1000 }, { -1000, 0 }, { 700, -700 }, { 700, 700 }, { -700, 700 }, { -700, -700 } }
for d = 0, 7 do eq(C.direction(ways[d][1], ways[d][2], 35), d, 'way ' .. d) end
eq(C.direction(200, 200, 35), nil, 'inside the dead zone') eq(C.direction(300, 0, 35), nil, 'not far enough to start') eq(C.direction(300, 0, 35, 1), 1, 'far enough to go on')
local function at(deg, last) return C.direction(1000 * math.cos(math.rad(deg)), 1000 * math.sin(math.rad(deg)), 35, last) end
eq(at(25), 5, 'just past the line: the next eighth') eq(at(25, 1), 1, 'the running way holds a little longer') eq(at(35, 1), 5, 'then it turns') eq(at(-170, 3), 3, 'also across the west')

-- the buttons
local function raw(bits, lt, rt, x, y, rx, ry) return { bits, x or 0, y or 0, rx or 0, ry or 0, lt or 0, rt or 0 } end
local s = C.sanitize(nil)
local held = C.held(raw(0x1000 + 0x0200), nil)
eq(held.a and held.rb and not held.b and not held.lt, true, 'A and RB')
eq(C.held(raw(0, 0, 500)).rt, true, 'a trigger is a button') eq(C.held(raw(0, 0, 300)).rt, nil, 'half way is not') eq(C.held(raw(0, 0, 300), { rt = true }).rt, true, 'let go only near the start')
local run = {}
local down, up = C.edges(run, C.held(raw(0x1000)), s)
eq(down[1], 'slot1', 'A: slot 1') eq(#C.edges(run, C.held(raw(0x1000)), s), 0, 'held: no second press')
down, up = C.edges(run, C.held(raw(0x1000, 900)), s)
eq(#down + #up, 0, 'LT while A is held changes nothing') down, up = C.edges(run, C.held(raw(0, 900)), s)
eq(up[1], 'slot1', 'the end of the action that began') down = C.edges(run, C.held(raw(0x1000, 900)), s)
eq(down[1], 'slot7', 'with LT: slot 7')

-- the right stick
local list = { { dx = 3, dy = 0, id = 1 }, { dx = 1, dy = 1, id = 2 }, { dx = -2, dy = 0, id = 3 }, { dx = 7, dy = 0, id = 4 }, { dx = 0, dy = 0, id = 5 } }
eq(C.pick(list, 1000, 0).id, 1, 'the near one on the line') eq(C.pick(list, 700, 700).id, 2, 'the corner') eq(C.pick(list, -1000, 0).id, 3, 'behind')
eq(C.pick(list, 0, -1000), nil, 'nobody up there') eq(C.pick({}, 1, 0), nil, 'nobody at all')

-- the settings
eq(s.on, true, 'on by default') eq(s.zone, 35, 'the dead zone') eq(C.sanitize({ zone = 999 }).zone, C.ZONE_MAX, 'held in its range')
local t = C.sanitize({ on = 'false', base = { a = 'potion', b = 'junk' }, lt = 5 })
eq(t.on, false, 'off, as stored') eq(t.base.a, 'potion', 'a choice is kept') eq(t.base.b, 'slot4', 'junk: the default') eq(t.lt.a, 'slot7', 'the other layer')
for _, layer in pairs(C.DEFAULTS) do for _, b in ipairs(C.BUTTONS) do eq(C.KNOWN[layer[b.key]] ~= nil, true, 'a default for ' .. b.key) end end
local file = io.open(dir .. '../client_chaos_locale/pt_br.lua')
local pt = file:read('*a') file:close()
for _, l in ipairs({ C.BUTTONS, C.ACTIONS }) do
  for _, e in ipairs(l) do if #e.name > 2 then eq(pt:find('["' .. e.name .. '"] = ', 1, true) ~= nil, true, 'pt-BR of ' .. e.name) end end
end

-- ---------------------------------------------------------------- gamepad.lua
tr = function(x) return x end
local pad, log, tickFn, blocked, online, member = {}, {}, nil, false, true, nil
local function note(name) return function(...)
  local out = { name }
  for i = 1, select('#', ...) do local v = select(i, ...) out[#out + 1] = type(v) == 'table' and (v.id or 'thing') or tostring(v) end
  log[#log + 1] = table.concat(out, ' ')
end end
local function did() local r = table.concat(log, ', ') log = {} return r end
g_settings = { getNode = function() end, setNode = function() end }
g_app = { isMobile = function() return false end }
g_ui = { importStyle = function() end }
g_logger = { warning = function(m) print(m) fails = fails + 1 end }
g_client = { gamepadState = function() return pad end }
scheduleEvent = function(fn, ms) tickFn = { fn = fn, ms = ms } return tickFn end
removeEvent = function() tickFn = nil end
local target
local function creature(id, x, y, npc) return { id = id, getId = function() return id end, isMonster = function() return not npc end, isNpc = function() return npc end,
  getPosition = function() return { x = x, y = y, z = 7 } end } end
local me = { getPosition = function() return { x = 100, y = 100, z = 7 } end, getDirection = function() return 1 end }
g_game = { isOnline = function() return online end, getLocalPlayer = function() return me end, getAttackingCreature = function() return target end,
  attack = function(c) target = c note('attack')(c) end, cancelAttackAndFollow = note('stop'), use = note('use') }
local near, tiles = {}, {}
g_map = { getSpectators = function() return near end, getTile = function(p) return tiles[p.x .. ',' .. p.y] end }
ChaosHotbar = { slotButton = function(n) return n ~= 12 and { id = 'B' .. n } or nil end }
local esc = false
modules = {
  game_walking = { isBlockWalk = function() return blocked end, changeWalkDir = note('dir'), smartWalk = note('walk') },
  game_actionbar = { onExecuteAction = note('cast'), onCheckKeyUp = note('up') },
  game_battle = { chooseNextCreature = note('next'), choosePrevCreature = note('prev'), getAttackableCreatures = function() return { creature(11, 103, 100), creature(12, 97, 100) } end },
  game_mapmarkers = { pingAt = function(p, k) note('ping')(p.x, k) end }, game_mapoverlay = { toggle = note('map') }, game_cinderspanels = { toggle = note('bag') },
  game_interface = { talkToNpc = note('talk') }, game_escclose = { pressEscape = function() return esc end }, game_helper = { helperConfig = {} },
  client_chaos_topbar = { ChaosTopBarHub = { isOpen = function() return false end, close = note('hubclose'), openFavourites = note('hub') } },
}
dofile(dir .. 'gamepad.lua')
local function go(p) pad = p tickFn.fn() end
init()
eq(tickFn.ms, C.LOOK_MS, 'no controller: a look a second') eq(did(), '', 'and nothing done')
go(raw(0, 0, 0, 1000, 0)) eq(did(), 'dir 1, walk 1 0', 'the stick to the east') eq(tickFn.ms, C.TICK_MS, 'now every frame')
go(raw(0, 0, 0, 1000, 0)) eq(did(), 'walk 1 0', 'goes on')
go(raw(0, 0, 0, 0, 1000)) eq(did(), 'dir 1 true, dir 2, walk 2 0', 'turns south')
go(raw(0)) eq(did(), 'dir 2 true', 'stands')
go(raw(0x1000)) eq(did(), 'cast B1 false, cast B1 true', 'A casts and is held') go(raw(0x1000)) eq(did(), 'cast B1 true', 'held') go(raw(0)) eq(did(), 'up B1', 'let go')
go(raw(0, 900, 900)) eq(did(), '', 'a slot the bar does not have') go(raw(0))
did() blocked = true
go(raw(0x1000, 0, 0, 1000, 0)) eq(did(), '', 'a window has the keys: no step, no cast') blocked = false go(raw(0)) did()
go(raw(0x0100)) go(raw(0)) go(raw(0x0004)) go(raw(0)) go(raw(0x0080)) go(raw(0)) eq(did(), 'next, prev, stop', 'targets')
go(raw(0, 0, 0, 0, 0, 1000, 0)) eq(did(), 'attack 11', 'the right stick to the east') go(raw(0, 0, 0, 0, 0, -1000, 0)) eq(did(), '', 'one flick, one pick') go(raw(0))
go(raw(0, 0, 0, 0, 0, -1000, 0)) eq(did(), 'attack 12', 'another flick') eq(modules.game_helper.helperConfig.currentLockedTargetId, 12, 'the helper keeps it') go(raw(0))
ChaosTargetGuard = { attackCycle = function() return {} end } go(raw(0, 0, 0, 0, 0, 1000, 0)) eq(did(), '', 'an own summon is never picked') ChaosTargetGuard = nil go(raw(0))
go(raw(0x0002)) go(raw(0)) eq(did(), 'ping 97 go', 'the mark goes on the target') target = nil
go(raw(0x0002, 900)) go(raw(0)) eq(did(), 'ping 100 danger', 'or on the own tile')
local door = { id = 'door', isItem = function() return true end, isUsable = function() return true end, isContainer = function() return false end, isForceUse = function() return false end, isMultiUse = function() return false end }
tiles['101,100'] = { getTopUseThing = function() return door end }
go(raw(0x0001)) go(raw(0)) eq(did(), 'use door', 'the thing in front')
near = { creature(20, 102, 100, true), creature(21, 100, 101, true) } go(raw(0x0001)) go(raw(0)) eq(did(), 'talk 21', 'the nearest NPC first')
go(raw(0x0010)) go(raw(0)) eq(did(), 'hub', 'Start: the menu') esc = true go(raw(0x0010)) go(raw(0)) eq(did(), '', 'or closes the window')
go(raw(0x0020)) go(raw(0)) go(raw(0x0020, 900)) go(raw(0)) eq(did(), 'map, bag I', 'Back')
go(raw(0x1000, 0, 0, 1000, 0)) did() go({}) eq(did(), 'dir 1 true, up B1', 'unplugged in mid-step: nothing stays pressed') eq(tickFn.ms, C.LOOK_MS, 'looked for again')
online = false go(raw(0x1000, 0, 0, 1000, 0)) eq(did(), '', 'not in the game')
terminate()

print(('gamepad_core_test: %d checks, %d failures'):format(checks, fails))
if fails > 0 then os.exit(1) end
