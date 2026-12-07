-- luajit partymath_test.lua && lua5.3 partymath_test.lua
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'partymath.lua')
local M = PartyMath
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

-- settings
local s = M.sanitize(nil)
eq(s.scale, 100, 'scale'); eq(s.showSelf, false, 'own frame off by default'); eq(s.showBuffs, true, 'buffs'); eq(s.follow, true, 'follow'); eq(s.shown, true, 'shown'); eq(s.x, nil, 'no position')
s = M.sanitize({ scale = 61, showSelf = true, locked = true, showNumbers = false, x = 5, y = 9.9 })
eq(s.scale, 70, 'floor'); eq(s.showSelf, true, 'own frame on'); eq(s.locked, true, 'locked'); eq(s.showNumbers, false, 'no numbers'); eq(s.x, 5, 'x'); eq(s.y, 9, 'y')
eq(M.sanitize({ scale = 400 }).scale, 150, 'cap'); eq(M.sanitize({ showSelf = 'yes' }).showSelf, false, 'bad flag'); eq(M.sanitize({ x = 'a', y = 2 }).x, nil, 'bad position')
eq(M.stepScale(100, 1), 110, 'step'); eq(M.stepScale(150, 1), 150, 'step cap'); eq(M.stepScale(70, -1), 70, 'step floor')

local x, y = M.clampPosition(-500, -50, 100, 30, 800, 600)
eq(x, -76, 'clamped left'); eq(y, 0, 'clamped top')
x, y = M.clampPosition(5000, 5000, 100, 30, 800, 600)
eq(x, 776, 'clamped right'); eq(y, 576, 'clamped bottom')
x, y = M.clampPosition(100, 100, 100, 30, 800, 600)
eq(x, 100, 'inside stays'); eq(y, 100, 'inside stays y')

-- state
local state = {}
local data = { leader = 7, members = {
  { i = 7, n = 'Aria', lv = 312, vc = 8, h = 4200, H = 5000, m = 900, M = 1200, p = 84, dz = 0, d = 0, f = 17, o = { t = 128, h = 1, b = 2, l = 3, f = 4, a = 3 },
    b = { { i = 'cond:00', t = 1, l = 4000 }, { i = 'spell:utani hur', t = 0, l = 9000 } } },
  { i = 9, n = 'Boran', lv = 301, vc = 21, h = 120, H = 3000, m = 2900, M = 3000, p = 4, dz = -1, d = 14, f = 2 },
  { i = 11, n = 'Cael', lv = 150, vc = 3, p = 50, dz = 2, far = 1, f = 0 },
  { i = 12, n = '', lv = 1 }, 'junk', { n = 'x' } } }
eq(M.apply(state, data, 100), true, 'apply')
eq(#state.members, 3, 'garbage dropped'); eq(state.leader, 7, 'leader'); eq(state.at, 100, 'time')
local a, b, c = state.members[1], state.members[2], state.members[3]
eq(a.hp, 4200, 'hp'); eq(a.outfit.addons, 3, 'outfit'); eq(#a.buffs, 2, 'buffs'); eq(a.buffs[1].debuff, true, 'debuff'); eq(a.buffs[1].endAt, 104, 'buff end'); eq(a.buffs[2].debuff, false, 'buff')
eq(c.far, true, 'far'); eq(c.hp, nil, 'no exact health far'); eq(c.pct, 50, 'rough health'); eq(c.dz, 2, 'floors')
eq(M.inParty(state), true, 'in party')
eq(M.apply(state, { members = {} }, 101), true, 'empty state'); eq(M.inParty(state), false, 'left the party'); eq(state.leader, nil, 'no leader')
M.apply(state, data, 102); M.clear(state); eq(#state.members, 0, 'cleared'); eq(state.at, nil, 'cleared time')
M.apply(state, 'junk', 5); eq(#state.members, 0, 'garbage state')
M.apply(state, data, 100)
a, b, c = state.members[1], state.members[2], state.members[3]

-- flags
eq(M.flag(a, 'leader'), true, 'leader'); eq(M.flag(a, 'self'), true, 'self'); eq(M.flag(a, 'fight'), false, 'no fight')
eq(M.flag(b, 'fight'), true, 'fight'); eq(M.flag(b, 'leader'), false, 'not leader'); eq(M.flag(c, 'dead'), false, 'not dead')
eq(M.flag({ flags = 4 }, 'dead'), true, 'dead'); eq(M.flag({ flags = 8 }, 'offline'), true, 'offline'); eq(M.flag({ flags = 31 }, 'self'), true, 'all flags'); eq(M.flag(a, 'bogus'), false, 'unknown flag')
eq(#M.visible(state, false), 2, 'own frame hidden'); eq(#M.visible(state, true), 3, 'own frame shown'); eq(M.visible(state, false)[1].name, 'Boran', 'order kept')
eq(M.viewerIsLeader(state), true, 'viewer is leader'); state.members[1].flags = 1; eq(M.viewerIsLeader(state), false, 'no self flag: not leader'); state.members[1].flags = 17
eq(M.stale(state, 104), false, 'fresh'); eq(M.stale(state, 105), true, 'stale'); eq(M.stale({}, 999), false, 'never had one')

-- texts
eq(M.hpText(a), '4200 / 5000', 'hp text'); eq(M.hpText(c), '~50%', 'far hp text'); eq(M.mpText(a), '900 / 1200', 'mp text'); eq(M.mpText(c), '', 'far mp text')
eq(M.short(120000), '120k', 'short k'); eq(M.short(12500000), '12.5m', 'short m'); eq(M.short(99999), '99999', 'short below')
eq(M.mpPct(a), 75, 'mp pct'); eq(M.mpPct(c), 0, 'far mp pct'); eq(M.mpPct({ mp = 1, mpMax = 0 }), 0, 'no max')
eq(M.hpColor(100), '#5fb35a', 'success'); eq(M.hpColor(60), '#e3c04f', 'warning at 60'); eq(M.hpColor(30), '#b3261e', 'health red at 30'); eq(M.hpColor(0), '#b3261e', 'red')
local d1, n1 = M.floorMark(-2); eq(d1, 'up', 'above'); eq(n1, 2, 'two floors')
d1, n1 = M.floorMark(1); eq(d1, 'down', 'below'); eq(n1, 1, 'one floor'); eq(M.floorMark(0), nil, 'same floor'); eq(M.floorMark(nil), nil, 'no floor')
eq(M.distanceText(a), '', 'own distance'); eq(M.distanceText(b), '14 sq', 'distance'); eq(M.distanceText(c), 'far', 'far')
eq(M.stateWord(b, false), 'fight', 'fight word'); eq(M.stateWord({ flags = 6 }, false), 'dead', 'dead beats fight'); eq(M.stateWord({ flags = 14 }, false), 'offline', 'offline beats all')
eq(M.stateWord(b, true), 'offline', 'stale is offline'); eq(M.stateWord(c, false), nil, 'no word')
local name, col = M.vocation(8); eq(name, 'Juggernaut', 'vocation'); eq(col, '#d9743a', 'warrior colour')
eq(M.vocation(14), 'Berserker', 'berserker'); eq((select(2, M.vocation(14))), col, 'line colour is shared'); eq(M.vocation(25), 'Sentinel', 'sentinel'); eq(M.vocation(99), 'Adventurer', 'unknown vocation')

-- layout
eq(M.scaled(44, 100), 44, 'scaled 100'); eq(M.scaled(44, 150), 66, 'scaled 150'); eq(M.scaled(44, 10), 31, 'scaled floor')
local set = M.sanitize({})
eq(M.frameHeight(a, set), 44 + 20, 'with buffs'); eq(M.frameHeight(b, set), 44, 'without buffs'); eq(M.frameHeight(c, set), 44, 'far: no buffs')
set.showBuffs = false; eq(M.frameHeight(a, set), 44, 'buffs off'); set.showBuffs = true
local ys, total = M.column({ a, b, c }, set, 12, 2)
eq(ys[1], 14, 'first y'); eq(ys[2], 14 + 64 + 2, 'second y'); eq(ys[3], 14 + 64 + 2 + 44 + 2, 'third y'); eq(total, 14 + 64 + 2 + 44 + 2 + 44 + 2, 'total')
local ys0, total0 = M.column({}, set, 12, 2); eq(#ys0, 0, 'no frames'); eq(total0, 14, 'only the header')

-- tooltip
eq(M.tooltip(b, 100), 'Boran  Lv 301  Lich\nHealth 120 / 3000\nMana 2900 / 3000\n1 floor above you\nIn a fight', 'tooltip')
eq(M.tooltip(c, 100), 'Cael  Lv 150  Ranger\nFar away: about 50% health\n2 floors below you', 'far tooltip')
-- buff names (a Templar's aura) go into the frame tooltip; a name-less buff adds nothing
local st2 = {}
M.apply(st2, { leader = 7, members = { { i = 7, n = 'Aria', lv = 312, vc = 8, h = 1, H = 2, m = 1, M = 2, p = 50, dz = 0, d = 0, f = 0,
  b = { { i = 'buff:templar_aura', t = 0, n = "Brann's Aura" }, { i = 'buff:stunned', t = 1, l = 800, n = 'Stunned' }, { i = 'cond:00', t = 1 } } } } }, 100)
eq(st2.members[1].buffs[1].name, "Brann's Aura", 'buff name kept')
eq(st2.members[1].buffs[3].name, nil, 'no name')
eq(M.tooltip(st2.members[1], 100), "Aria  Lv 312  Juggernaut\nHealth 1 / 2\nMana 1 / 2\nBrann's Aura, Stunned", 'tooltip lists buff names')

-- default position: the layouts measured in the client (map panel, side panel, action bar; invasion HUD, the map
-- overlay's strip and corner box as drawn there). Four frames with buffs + header = 262 px.
local function overlaps(a, b)
  return a.x < b.x + b.w and b.x < a.x + a.w and a.y < b.y + b.h and b.y < a.y + a.h
end
for _, L in ipairs({
  { win = { width = 1280, height = 720 }, map = { x = 0, y = -80, width = 1280, height = 800 }, right = 1102, bar = 520,
    inv = { x = 40, y = 112, w = 270, h = 240 }, strip = { x = 758, y = 468, w = 336, h = 44 }, box = { x = 742, y = 48, w = 352, h = 172 }, boxOk = false },
  { win = { width = 1366, height = 768 }, map = { x = 0, y = -85, width = 1366, height = 853 }, right = 1188, bar = 568,
    inv = { x = 40, y = 107, w = 270, h = 240 }, strip = { x = 844, y = 516, w = 336, h = 44 }, box = { x = 801, y = 48, w = 379, h = 190 }, boxOk = true },
  { win = { width = 1920, height = 1080 }, map = { x = 0, y = -120, width = 1920, height = 1200 }, right = 1742, bar = 880,
    inv = { x = 40, y = 72, w = 270, h = 240 }, strip = { x = 1398, y = 828, w = 336, h = 44 }, box = { x = 1314, y = 48, w = 420, h = 302 }, boxOk = true },
}) do
  local free = M.freeArea(L.map, L.win, { { x = L.right, y = -1, width = 178, height = L.win.height + 1 } },
    { { x = 178, y = L.bar, width = 900, height = 36 } })
  local tag = L.win.width .. 'x' .. L.win.height
  eq(free.x + free.width, L.right, tag .. ' free right'); eq(free.y, 40, tag .. ' free top'); eq(free.y + free.height, L.bar, tag .. ' free bottom')
  for _, h in ipairs({ 24 + 62, 24 + 2 * 62, 262 }) do
    local mx, my = M.defaultPosition(free, 200, h, L.map.x, L.map.y)
    local r = { x = mx + L.map.x, y = my + L.map.y, w = 200, h = h }
    eq(overlaps(r, L.inv), false, tag .. ' clear of the invasion HUD (' .. h .. ')')
    eq(overlaps(r, L.strip), false, tag .. ' clear of the overlay strip (' .. h .. ')')
    eq(r.x + r.w <= L.right and r.y >= free.y and r.y + r.h <= L.bar, true, tag .. ' inside the free view (' .. h .. ')')
    if h < 262 or L.boxOk then eq(overlaps(r, L.box), false, tag .. ' clear of the corner box (' .. h .. ')') end
  end
end
-- a big party slides up to stay above the strip
local free = { x = 0, y = 40, width = 1102, height = 480 }
local _, y = M.defaultPosition(free, 200, 400, 0, 0)
eq(y + 400 <= 520 - 44 - 8, true, 'big party above the strip')
eq(select(2, M.defaultPosition({ x = 0, y = 40, width = 300, height = 100 }, 200, 400, 0, 0)), 48, 'never above the free area')

-- a raid of 15: the frames wrap into columns inside the height left for the panel; a party keeps one column
do
  local list = {}
  for i = 1, 14 do list[i] = { id = i, buffs = {}, far = false } end
  local st = M.sanitize(nil)
  local xs, ys, w, h = M.grid(list, st, 14, 2, 400)
  eq(xs[1], 0, 'grid: first column'); eq(ys[1], 16, 'grid: under the header')
  local cols, maxBottom = 0, 0
  for i = 1, #list do
    if ys[i] == 16 then cols = cols + 1 end
    maxBottom = math.max(maxBottom, ys[i] + M.frameHeight(list[i], st))
  end
  eq(cols, 2, 'grid: 14 frames in two columns of 400 px')
  eq(maxBottom <= 400, true, 'grid: every frame inside the height')
  eq(w, 2 * (M.FRAME_W + 2) - 2, 'grid: two columns wide')
  eq(h <= 400, true, 'grid: panel height')
  local cx, cy, cw = M.grid({ list[1], list[2], list[3] }, st, 14, 2, 400)
  local oy = M.column({ list[1], list[2], list[3] }, st, 14, 2)
  eq(cx[3], 0, 'grid: a party stays one column'); eq(cy[3], oy[3], 'grid: same rows as the column'); eq(cw, M.FRAME_W, 'grid: one frame wide')
  local nx = M.grid(list, st, 14, 2, nil)
  eq(nx[14], 0, 'grid: no height limit, one column')
end

if fails > 0 then os.exit(1) end
-- the invitation window
eq(M.inviterOf('Aria has invited you to join her party.'), 'Aria', 'inviter, her')
eq(M.inviterOf('Sir Odo has invited you to join his party.'), 'Sir Odo', 'inviter, two words')
eq(M.inviterOf('Aria has been invited.'), nil, 'the leader\'s own line is not an invitation')
eq(M.inviterOf('You have joined Aria\'s party.'), nil, 'a join line')
eq(M.inviterOf(nil), nil, 'no text')
eq(M.inviterOf(' has invited you to x'), nil, 'no name')
eq(M.revokerOf('Aria has revoked her invitation.'), 'Aria', 'revoker')
eq(M.revokerOf('Aria has invited you to join her party.'), nil, 'not a revoke')
eq(M.findLeader({ { id = 3, name = 'Bob' }, { id = 9, name = 'Aria' } }, 'aria'), 9, 'leader by name, any case')
eq(M.findLeader({ { id = 3, name = 'Bob' } }, 'Aria'), nil, 'leader out of view')
eq(M.findLeader(nil, 'Aria'), nil, 'no creatures')

-- the shared experience bonus (O261)
do
  local st = {}
  M.apply(st, { leader = 1, members = { { i = 1, n = 'Aria', lv = 10, f = 17 }, { i = 2, n = 'Bob', lv = 10, f = 0 } }, xp = { p = 30, on = 1 } }, 1)
  eq(st.xp.p, 30, 'xp bonus kept'); eq(st.xp.on, 1, 'xp working')
  local v = M.xpView(st)
  eq(v.text, '+30% XP', 'the bonus text'); eq(v.color, '#5fb35a', 'success when working')
  st.xp.on = 2
  eq(M.xpView(st).text, 'XP share broken', 'switched on, not working')
  st.xp.on = 0
  eq(M.xpView(st).text, 'XP share off', 'not switched on')
  eq(M.xpView({ members = {}, xp = { p = 20, on = 1 } }), nil, 'no party: nothing')
  eq(M.xpView({ members = { { id = 1 } } }), nil, 'a server without the field: nothing')
  M.apply(st, { leader = 1, members = { { i = 1, n = 'Aria', lv = 10 } }, xp = 'junk' }, 2)
  eq(st.xp, nil, 'junk xp ignored')
  M.apply(st, { leader = 1, members = { { i = 1, n = 'Aria', lv = 10 } }, xp = { p = 0 / 0, on = 'x' } }, 3)
  eq(st.xp.p, 0, 'NaN bonus is 0'); eq(st.xp.on, 0, 'junk state is off')
  M.clear(st); eq(st.xp, nil, 'cleared')
end

-- the default spot keeps clear of the central hotbar (O414)
do
  local map, win = { x = 0, y = 0, width = 1280, height = 720 }, { width = 1280, height = 720 }
  local sides = { { x = 1090, y = 0, width = 190, height = 720 } }
  local bar = { x = 173, y = 606, width = 744, height = 110 }
  local x0, y0 = M.defaultPosition(M.freeArea(map, win, sides, {}), 200, 400, 0, 0)
  local x1, y1 = M.defaultAvoiding(map, win, sides, {}, 200, 400, nil, 0, 0)
  eq(x1 == x0 and y1 == y0, true, 'no bar: the plain default')
  local x2, y2 = M.defaultAvoiding(map, win, sides, {}, 200, 400, bar, 0, 0)
  eq(y2 + 400 <= bar.y, true, 'a tall party sits above the bar')
  local x3, y3 = M.defaultAvoiding(map, win, sides, {}, 200, 150, bar, 0, 0)
  local px, py = M.defaultPosition(M.freeArea(map, win, sides, {}), 200, 150, 0, 0)
  eq(x3 == px and y3 == py, true, 'a short party that is clear of the bar stays where it was')
end

print('party frames tests OK (' .. checks .. ' checks)')
