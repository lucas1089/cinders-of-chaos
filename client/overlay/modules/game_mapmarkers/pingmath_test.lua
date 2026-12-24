-- luajit pingmath_test.lua && lua5.3 pingmath_test.lua (CI runs it from the repo root)
-- The party marks (O1117): the messages, one mark a player, how long it lasts, the ring; then pings.lua on a fake engine: the
-- clicks that mark, no party, a mark in view, off the view and on the minimap, the sound, the setting.
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
tr = function(s) return s end
dofile(dir .. 'markermath.lua')
dofile(dir .. 'npcmarkmath.lua')
dofile(dir .. 'pingmath.lua')
local P = PingMath
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

local function msg(i, x, y, z, k) return { i = i, n = 'P' .. i, x = x, y = y, z = z, k = k or 'go' } end
eq(P.parse(msg(1, 2, 3, 7)).n, 'P1', 'a mark') eq(P.parse(msg(1, 2, 3, 16)), nil, 'no such floor') eq(P.parse(msg(1, 2, 3, 7, 'x')), nil, 'no such kind')
eq(P.parse(nil), nil, 'nothing') eq(P.parse({ i = 1, x = 'a', y = 1, z = 7, k = 'go' }), nil, 'junk')
local list = {}
P.add(list, msg(1, 1, 1, 7), 0) P.add(list, msg(2, 2, 2, 7), 10) P.add(list, msg(1, 9, 9, 7), 20)
eq(#list, 2, 'a new mark takes the old one\'s place') eq(list[2].x, 9, 'and it is the last')
eq(P.prune(list, 10 + P.TTL_MS), 1, 'the older one ends first') eq(P.prune(list, 20 + P.TTL_MS), 0, 'then the other')
for i = 1, P.MAX + 5 do P.add(list, msg(i, 1, 1, 7), 0) end
eq(#list, P.MAX, 'never more than the cap')
local m = { at = 0 }
eq(P.opacity(m, 100), 1, 'whole') eq(P.opacity(m, P.TTL_MS - P.FADE_MS / 2), 0.5, 'half gone') eq(P.opacity(m, P.TTL_MS + 5), 0, 'gone')
local s0, a0 = P.ring(m, 0) local s1, a1 = P.ring(m, P.RING_MS - 1)
eq(s0 < 0.21 and s1 > 0.99 and a0 == 1 and a1 < 0.01, true, 'the ring grows and fades')
eq(P.drop(m, 0) > 20 and P.drop(m, 220) == 0, true, 'the icon drops in')
eq(P.kindOf(false, false) .. P.kindOf(true, false) .. P.kindOf(false, true), 'godangerhelp', 'the keys')
local f = P.onFloor({ x = 10, y = 10, z = 6 }, 7)
eq(f.x .. ',' .. f.y .. ',' .. f.z, '9,9,7', 'the tile of a floor above is the one under it on the screen')

-- ---------------------------------------------------------------- pings.lua
MouseLeftButton, MouseRightButton, MouseMidButton = 1, 2, 3
ThingCategoryCreature = 1
local clock, queue, made, sent, sounds, told = 0, {}, {}, {}, {}, {}
local ctrl, shift, alt, member = false, false, false, true
g_clock = { millis = function() return clock end }
scheduleEvent = function(fn, ms) local e = { fn = fn, at = clock + ms } queue[#queue + 1] = e return e end
removeEvent = function(e) e.fn = nil end
local function run(ms)
  local stop = clock + ms
  while true do
    table.sort(queue, function(a, b) return a.at < b.at end)
    local e = queue[1]
    if not e or e.at > stop then break end
    table.remove(queue, 1) clock = math.max(clock, e.at)
    if e.fn then e.fn() end
  end
  clock = stop
end
local function widget(style)
  local w = { style = style, visible = true, width = style == 'MapPingIcon' and 18 or 40 }
  function w:isDestroyed() return self.gone == true end
  function w:destroy() self.gone = true end
  function w:fill() end
  function w:setImageSource(v) self.image = v end
  function w:setImageColor(v) self.color = v end
  function w:setColor(v) self.color = v end
  function w:setOpacity(v) self.opacity = v end
  function w:setText(v) self.text = v end
  function w:setSize(v) self.width = v.width end
  function w:getWidth() return self.width end
  function w:getHeight() return 18 end
  function w:setPosition(p) self.pos = p end
  function w:getRect() return { x = self.pos.x, y = self.pos.y, width = 18, height = 18 } end
  function w:show() self.visible = true end
  function w:hide() self.visible = false end
  function w:raise() end
  made[#made + 1] = w
  return w
end
g_ui = { createWidget = widget }
g_keyboard = { isCtrlPressed = function() return ctrl end, isShiftPressed = function() return shift end, isAltPressed = function() return alt end }
local me = { getPosition = function() return { x = 100, y = 100, z = 7 } end, isPartyMember = function() return member end, isWalking = function() return false end }
g_game = { getLocalPlayer = function() return me end }
local map = widget('map')
function map:getVisibleDimension() return { width = 15, height = 11 } end
function map:getRect() return { x = 0, y = 0, width = 480, height = 352 } end
function map:getCameraPosition() return { x = 100, y = 100, z = 7 } end
function map:getPosition() return { x = 102, y = 101, z = 7 } end
local hook
connect = function(o, h, front) eq(o == map and front, true, 'asked before the map view itself') hook = h.onMouseRelease end
disconnect = function() hook = nil end
modules = { game_interface = { getMapPanel = function() return map end }, game_chaossound = { playEvent = function(k) sounds[#sounds + 1] = k end },
  game_textmessage = { displayFailureMessage = function(t) told[#told + 1] = t end } }
dofile(dir .. 'mapspot.lua')
dofile(dir .. 'pings.lua')
local redraws = 0
Pings.init(true, function(a, d) sent[#sent + 1] = a .. ' ' .. d.x .. ',' .. d.y .. ',' .. d.z .. ' ' .. d.k end, function() redraws = redraws + 1 end)
Pings.attach(map)
eq(hook(map, {}, MouseLeftButton), false, 'a left click stays the game\'s')
eq(hook(map, {}, MouseMidButton), true, 'a middle click is ours') eq(sent[1], 'ping 102,101,7 go', 'the tile under the mouse')
ctrl = true hook(map, {}, MouseMidButton) ctrl, shift = false, true hook(map, {}, MouseMidButton) shift = false
eq(sent[2]:match('%a+$') .. sent[3]:match('%a+$'), 'dangerhelp', 'Ctrl and Shift')
local mini = { getTilePosition = function() return { x = 500, y = 600, z = 7 } end, getTilePoint = function(_, p) return { x = (p.x - 100) * 2 + 50, y = (p.y - 100) * 2 + 50 } end }
eq(Pings.pick(mini, {}, MouseLeftButton), false, 'the minimap: a plain click is its own')
alt = true eq(Pings.pick(mini, {}, MouseLeftButton), true, 'Alt and a click') alt = false
eq(sent[4], 'ping 500,600,7 go', 'the tile of the minimap')
member = false
eq(Pings.send({ x = 1, y = 1, z = 7 }), false, 'no party') eq(#sent, 4, 'nothing sent') eq(#told, 1, 'and the player is told') member = true

made = {}
Pings.onMessage(msg(5, 102, 101, 7, 'danger')) run(300)
local by = {} for _, w in ipairs(made) do by[w.style] = w end
eq(sounds[1], 'warn', 'danger warns') eq(redraws, 1, 'the minimap is drawn again')
eq(by.MapPingRing.visible and by.MapPingIcon.visible and by.MapMarkerGameLabel.visible, true, 'in view: ring, icon and name') eq(by.MapMarkerGameArrow.visible, false, 'no arrow')
eq(by.MapPingRing.pos.x + by.MapPingRing.width / 2 > 303 and by.MapPingRing.pos.x + by.MapPingRing.width / 2 < 305, true, 'the ring round the middle of the tile')
eq(by.MapPingIcon.image, '/images/chaos/mapmarkers/ping_danger', 'its icon')
Pings.onMessage(msg(5, 160, 100, 7, 'go')) run(100)
eq(#made, 4, 'the same player: the same widgets') eq(by.MapMarkerGameArrow.visible, true, 'off the view: an arrow') eq(by.MapMarkerGameArrow.image, '/images/chaos/mapmarkers/party_arrow_e', 'to the east')
eq(by.MapMarkerGameLabel.text, 'P5 60', 'the name and the distance') eq(by.MapPingRing.visible, false, 'no ring')
Pings.onMessage(msg(5, 160, 100, 8, 'help')) run(100)
eq(by.MapMarkerGameLabel.text, 'P5 60 -1', 'a floor below: the floors in the text')
local hits = {}
local ctx = { minimap = mini, layer = map, cam = { x = 100, y = 100, z = 7 }, clamp = { x = 0, y = 0, width = 100, height = 100 }, hits = hits }
Pings.draw(ctx)
eq(#hits, 1, 'on the minimap') eq(hits[1].text, 'P5', 'with the name') eq(hits[1].rect.x + 9 <= 100, true, 'held on its edge')
run(P.TTL_MS) Pings.draw(ctx)
eq(Pings.count(), 0, 'over') eq(by.MapPingIcon.gone, true, 'the widgets go') eq(made[5].visible, false, 'the minimap icon too')
Pings.onMessage(msg(6, 101, 100, 7)) run(50) Pings.setEnabled(false)
eq(Pings.count(), 0, 'switched off') eq(made[#made].gone, true, 'cleared')
Pings.onMessage(msg(6, 101, 100, 7)) eq(Pings.count(), 0, 'off: nothing comes in') eq(hook(map, {}, MouseMidButton), false, 'off: the click is the game\'s')
Pings.detach() eq(hook, nil, 'let go')

print(('pingmath_test: %d checks, %d failures'):format(checks, fails))
if fails > 0 then os.exit(1) end
