-- luajit npcmarkmath_test.lua && lua5.3 npcmarkmath_test.lua (CI runs it from the repo root)
-- The marks over NPC heads (O415): the server message (a full list, then differences), the marks by NPC name, the screen
-- maths (the same as the NPC dialogue's bubble: stretch, walk offsets, the tile centre) and where the mark goes over the
-- name, hidden on another floor and outside the map, and the setting.
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'markermath.lua')
dofile(dir .. 'npcmarkmath.lua')
local M = NpcMarkMath
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end
local function ok(c, what) eq(not not c, true, what) end

-- the setting: on by default, old settings keep it on
eq(MapMarkerMath.sanitize(nil).npcmarks, true, 'NPC marks on by default')
eq(MapMarkerMath.sanitize({ npcmarks = false }).npcmarks, false, 'off when the player turned it off')
eq(MapMarkerMath.sanitize({ party = false }).npcmarks, true, 'old settings: on')
eq(MapMarkerMath.sanitize({ npcmarks = 'false' }).npcmarks, false, 'the stored string')

-- the art
eq(M.image('new'), '/images/chaos/mapmarkers/npcmark_new', 'gold !')
eq(M.image('ready'), '/images/chaos/mapmarkers/npcmark_ready', 'gold ?')
eq(M.image('locked'), '/images/chaos/mapmarkers/npcmark_locked', 'grey !')
eq(M.image('progress'), '/images/chaos/mapmarkers/npcmark_progress', 'grey ? (O1031)')
do
  local m = M.parse({ set = { { n = 'Archivist Maelis', m = 'progress' } } })
  eq(#m.set, 1, 'a progress mark is kept'); eq(m.set[1].m, 'progress', 'as progress')
  -- the bob (O1031): 0 at the start, up a quarter in, back at half, down at three quarters, a whole loop a second
  eq(M.bob(0, 1, 0), 0, 'bob: still at 0')
  eq(M.bob(250, 1, 0), -2, 'bob: up 1.5 px (rounded) a quarter in')
  eq(M.bob(500, 1, 0), 0, 'bob: back at half')
  eq(M.bob(750, 1, 0), 2, 'bob: down at three quarters')
  eq(M.bob(1250, 1, 0), M.bob(250, 1, 0), 'bob: a loop of a second')
  eq(M.bob(250, 2, 0), -3, 'bob: grows with the scale')
  eq(M.bob(250, 9, 0), -3, 'bob: the scale held at 2')
  local lo, hi = 0, 0
  for ms = 0, 999, 10 do
    local v = M.bob(ms, 1, 0)
    lo, hi = math.min(lo, v), math.max(hi, v)
  end
  eq(lo, -2, 'bob: at most 2 px up'); eq(hi, 2, 'bob: at most 2 px down')
  eq(M.bob(250, 1, M.phase(7)), M.bob(250, 1, 0), 'phase: id 7 is in step with id 0')
  ok(M.phase(3) > 0 and M.phase(3) < 1, 'phase: 0..1')
  eq(M.bob(nil, nil, nil), 0, 'bob: junk is still')
end
eq(M.image('sparkly'), nil, 'an unknown mark has no image')
eq(M.image(nil), nil, 'no mark')

-- parse: junk dropped
local p = M.parse({ full = true, set = { { n = 'Archivist Maelis', m = 'new' }, { n = 'X', m = 'sparkly' }, { n = '', m = 'new' }, 'junk',
  { m = 'ready' } }, clear = { 'Gone', '', 5 } })
eq(p.full, true, 'full'); eq(#p.set, 1, 'one valid mark'); eq(p.set[1].n, 'Archivist Maelis', 'its name'); eq(#p.clear, 1, 'one valid clear')
p = M.parse(nil); eq(p.full, false, 'nil message'); eq(#p.set + #p.clear, 0, 'nothing in it')
p = M.parse({ set = 'x', clear = 3 }); eq(#p.set + #p.clear, 0, 'bad fields')

-- apply: a full list starts again, a difference changes what it names, names are case-blind
local state = {}
eq(M.apply(state, M.parse({ full = true, set = { { n = 'Archivist Maelis', m = 'new' }, { n = 'Warden Ysolde', m = 'locked' } } })), 2, 'two marks')
eq(M.markFor(state, 'archivist maelis'), 'new', 'matched by lower case name'); eq(M.markFor(state, 'ARCHIVIST MAELIS'), 'new', 'any case')
eq(M.markFor(state, 'Nobody'), nil, 'an unmarked NPC')
M.apply(state, M.parse({ set = { { n = 'Archivist Maelis', m = 'ready' } }, clear = { 'Warden Ysolde' } }))
eq(M.markFor(state, 'Archivist Maelis'), 'ready', 'a difference changes a mark'); eq(M.markFor(state, 'Warden Ysolde'), nil, 'and clears one')
M.apply(state, M.parse({ full = true, set = { { n = 'Cantor Velith', m = 'new' } } }))
eq(M.markFor(state, 'Archivist Maelis'), nil, 'a full list forgets the old ones'); eq(M.markFor(state, 'Cantor Velith'), 'new', 'and keeps the new')
M.apply(state, M.parse({ full = true, set = {} }))
eq(next(state), nil, 'an empty full list clears everything')
local many = {}
for i = 1, M.MAX + 10 do many[#many + 1] = { n = 'Npc ' .. i, m = 'new' } end
local count = M.apply(state, M.parse({ full = true, set = many }))
eq(count, M.MAX, 'at most MAX marks are kept')

-- which creatures get a widget
state = {}
M.apply(state, M.parse({ full = true, set = { { n = 'Archivist Maelis', m = 'new' }, { n = 'Cantor Velith', m = 'ready' } } }))
local w = M.wanted(state, { [30] = { name = 'Archivist Maelis' }, [10] = { name = 'Cantor Velith' }, [20] = { name = 'Loot Buyer' } })
eq(#w, 2, 'the marked NPCs only'); eq(w[1].id, 10, 'ordered by id'); eq(w[1].mark, 'ready', 'with its mark'); eq(w[2].id, 30, 'the other')
eq(#M.wanted({}, { [1] = { name = 'Archivist Maelis' } }), 0, 'no marks, none wanted')

-- the screen maths
local rect = { x = 100, y = 50, width = 960, height = 704 } -- 15 x 11 tiles of 64 px: stretch 2
local vis = { width = 15, height = 11 }
eq(M.stretch(rect, vis, 32), 2, 'the visible tiles fill the map widget')
eq(M.stretch(rect, { width = 0, height = 0 }, 32), 1, 'no visible dimension')
local keep = M.mapRect({ x = 0, y = 0, width = 1000, height = 500 }, vis, true, 32)
eq(keep.height, 500, 'kept aspect: the height fills'); ok(keep.width < 1000 and keep.x > 0, 'kept aspect: centred, narrower')
eq(M.mapRect(rect, vis, false, 32), rect, 'not kept: the widget')
local ox, oy = M.walkOffset({ x = 5, y = 5, z = 7 }, { x = 6, y = 5, z = 7 }, 0.25, 32)
eq(ox, -24, 'a creature that stepped east is drawn 3/4 of a tile to the west of its tile'); eq(oy, 0, 'no vertical')
ox = M.walkOffset({ x = 5, y = 5, z = 7 }, { x = 6, y = 5, z = 7 }, 1, 32); eq(ox, 0, 'the step is done')
ox, oy = M.walkOffset({ x = 5, y = 5, z = 7 }, { x = 5, y = 5, z = 6 }, 0, 32); eq(ox + oy, 0, 'another floor: no offset')
ox, oy = M.walkOffset({ x = 1, y = 5, z = 7 }, { x = 6, y = 5, z = 7 }, 0, 32); eq(ox + oy, 0, 'a jump (a teleport) is no step')
local cam = { x = 1000, y = 1000, z = 7 }
local c = M.tileCenter(rect, 2, 32, cam, { x = 0, y = 0 }, { x = 1000, y = 1000, z = 7 }, nil)
eq(c.x, 100 + 480, 'the camera tile is the middle'); eq(c.y, 50 + 352, 'of the widget')
c = M.tileCenter(rect, 2, 32, cam, { x = 0, y = 0 }, { x = 1002, y = 999, z = 7 }, nil)
eq(c.x, 580 + 128, '2 tiles east'); eq(c.y, 402 - 64, '1 tile north')
c = M.tileCenter(rect, 2, 32, cam, { x = 16, y = 0 }, { x = 1002, y = 999, z = 7 }, { x = -32, y = 0 })
eq(c.x, 580 + 128 - 32 - 64, 'the camera creature and the NPC both walking')
eq(M.tileCenter(rect, 2, 32, cam, nil, { x = 1000, y = 1000, z = 6 }, nil), nil, 'another floor: nothing')
eq(M.tileCenter(rect, 2, 32, nil, nil, { x = 1000, y = 1000, z = 6 }, nil), nil, 'no camera')

-- the mark's size and place: over the name, which is over the head
local sw, sh = M.size(1); eq(sw, 16, 'width at stretch 1'); eq(sh, 24, 'height at stretch 1')
sw, sh = M.size(2); eq(sw, 32, 'doubled'); eq(sh, 48, 'doubled')
sw, sh = M.size(5); eq(sw, 32, 'capped at twice'); sw, sh = M.size(0.1); eq(sw, 12, 'kept readable below')
local x, y, mw, mh = M.place(rect, 1, 32, { x = 500, y = 400 }, 8, 0, 2)
eq(mw, 16, 'width'); eq(mh, 24, 'height'); eq(x, 500 - 8, 'centred over the NPC')
eq(y, 400 - (16 + 8 + 2) - 16 - 2 - 24, 'the bottom edge 2 px over the name, which is 16 px over the head point')
local _, y2 = M.place(rect, 1, 32, { x = 500, y = 400 }, 8, 12, 2)
eq(y2, y - 12, 'a tall look lifts it with its name')
local _, y3 = M.place(rect, 1, 32, { x = 500, y = 400 }, 20, 0, 2)
eq(y3, y - 12, 'a look with a larger displacement')
eq(M.place(rect, 1, 32, { x = 2000, y = 400 }, 8, 0, 2), nil, 'outside the map to the right: hidden')
eq(M.place(rect, 1, 32, { x = 500, y = 10 }, 8, 0, 2), nil, 'above the map: hidden')
ok(M.place(rect, 1, 32, { x = 108, y = 400 }, 8, 0, 2), 'at the edge: still drawn')
ok(M.TICK_MS <= 50, 'follows every few frames')

-- O1251, owner 2026-12-28: the gold "!" over the monsters the open quest steps ask for
do
  local mobs = M.parseMobs({ list = { 'Ghoul', 'Vael Ashmourn', 7, '' } })
  ok(M.mobMarked(mobs, 'Ghoul') and M.mobMarked(mobs, 'ghoul'), 'a quest monster, without case')
  ok(M.mobMarked(mobs, 'Ghoul [25]'), 'the level suffix is not part of the name')
  ok(not M.mobMarked(mobs, 'Ghoul Shaman') and not M.mobMarked(mobs, 'Rat'), 'whole names only')
  ok(not M.mobMarked(M.parseMobs(nil), 'Ghoul'), 'no list: none')
  local any = M.parseMobs({ list = { '*' } })
  ok(M.mobMarked(any, 'Rat [3]'), 'a step that counts every monster')
  local state = { ['ghoul'] = 'ready' }
  local seen = { [3] = { name = 'Ghoul [25]', mob = true }, [1] = { name = 'Rat', mob = true }, [2] = { name = 'Ghoul' } }
  local list = M.wanted(state, seen, mobs)
  ok(#list == 2 and list[1].id == 2 and list[1].mark == 'ready', 'an NPC takes the mark of the NPC list')
  ok(list[2].id == 3 and list[2].mark == 'new', 'the monster takes the gold !')
  ok(#M.wanted({}, { [1] = { name = 'Vael Ashmourn' } }, any) == 0, 'an NPC is no quest monster')
  ok(M.image(M.MOB_MARK) ~= nil, 'the mark has a picture')
end

-- npcmarks.lua on a fake engine: a monster is marked, a summon is not, the reset forgets
do
  local handlers, widgets, queue = {}, {}, {}
  local function creature(id, name, kind)
    local c = { id = id, name = name, kind = kind }
    function c:getId() return self.id end
    function c:getName() return self.name end
    function c:isNpc() return self.kind == 2 end
    function c:isMonster() return self.kind == 1 or self.kind == 3 or self.kind == 4 end
    function c:getType() return self.kind end
    function c:getPosition() return { x = 100 + self.id, y = 100, z = 7 } end
    function c:isWalking() return false end
    function c:isRemoved() return false end
    function c:getOutfit() return { type = 1 } end
    return c
  end
  local map = {}
  function map:getVisibleDimension() return { width = 15, height = 11 } end
  function map:getRect() return { x = 0, y = 0, width = 480, height = 352 } end
  function map:getCameraPosition() return { x = 100, y = 100, z = 7 } end
  local me = creature(0, 'Me', 0)
  local env = setmetatable({
    NpcMarkMath = M, ThingCategoryCreature = 1, Creature = {},
    modules = { game_interface = { getMapPanel = function() return map end } },
    g_game = { isOnline = function() return true end, getLocalPlayer = function() return me end },
    g_map = { getSpectators = function() return {} end },
    g_things = { getThingType = function() return nil end },
    g_ui = { createWidget = function()
      local w = { dead = false }
      function w:isDestroyed() return self.dead end
      function w:destroy() self.dead = true end
      function w:setImageSource(s) self.image = s end
      function w:setSize() end
      function w:setPosition() end
      function w:show() end
      function w:hide() end
      function w:raise() end
      widgets[#widgets + 1] = w
      return w
    end },
    connect = function(_, h) handlers = h end, disconnect = function() end,
    scheduleEvent = function(f) queue[#queue + 1] = f return f end,
    removeEvent = function(f) for i = #queue, 1, -1 do if queue[i] == f then table.remove(queue, i) end end end,
  }, { __index = _G })
  local path = 'client/overlay/modules/game_mapmarkers/npcmarks.lua'
  local chunk
  if setfenv then
    chunk = setfenv(assert(loadfile(path)), env)
  else
    chunk = assert(loadfile(path, 't', env))
  end
  chunk()
  local N = env.NpcMarks
  local function live()
    local f = table.remove(queue, 1)
    if f then f() end
    local n = 0
    for _, w in ipairs(widgets) do if not w.dead then n = n + 1 end end
    return n
  end
  N.init(true)
  handlers.onAppear(creature(1, 'Ghoul [25]', 1))
  handlers.onAppear(creature(2, 'Ghoul', 3))
  handlers.onAppear(creature(3, 'Rat', 1))
  ok(live() == 0, 'no quest monster yet')
  N.onMobs({ list = { 'Ghoul' } })
  ok(live() == 1, 'one mark: the wild Ghoul, not the summon, not the Rat')
  ok(widgets[#widgets].image == M.image('new'), 'the gold !')
  handlers.onDisappear(creature(1, 'Ghoul [25]', 1))
  ok(live() == 0, 'gone with its monster')
  handlers.onAppear(creature(4, 'Ghoul', 1))
  ok(live() == 1, 'the next one is marked')
  N.reset()
  ok(live() == 0, 'the reset clears')
end

print(string.format('npcmarkmath_test: %d checks, %d failed', checks, fails))
if fails > 0 then os.exit(1) end
