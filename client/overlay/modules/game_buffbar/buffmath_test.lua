-- luajit buffmath_test.lua && lua5.3 buffmath_test.lua
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'buffmath.lua')
local M = BuffMath
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

-- settings: only show and countdown are left; an old saved position, size, icons per row or lock is dropped
local s = M.sanitize(nil)
eq(s.shown, true, 'shown by default'); eq(s.timers, true, 'countdown by default')
s = M.sanitize({ scale = 133, locked = true, shown = false, timers = false, hideEmpty = false, perRow = 99, x = 12.7, y = 40 })
eq(s.shown, false, 'hidden'); eq(s.timers, false, 'no timers')
eq(s.x, nil, 'old x dropped'); eq(s.y, nil, 'old y dropped'); eq(s.scale, nil, 'old scale dropped'); eq(s.perRow, nil, 'old per row dropped')
eq(s.locked, nil, 'old lock dropped'); eq(s.hideEmpty, nil, 'old hide-when-empty dropped')
eq(M.sanitize({ shown = 'yes' }).shown, true, 'bad flag'); eq(M.sanitize('junk').timers, true, 'bad node')

-- full / diff
local st = {}
local now = 1000
local list = { { k = 'haste', n = 'Haste', d = 'Faster.', i = 'spell:utani hur', t = 0, l = 12000 },
  { k = 'poison', n = 'Poisoned', d = 'Hurts.', i = 'cond:00', t = 1, l = 6500 },
  { k = 'rage', n = 'Rage +20%', d = 'Hit harder.', i = 'buff:rage', t = 0, s = 20 } }
eq(M.apply(st, 'full', { list = list }, now), true, 'full changes')
eq(M.count(st), 3, 'three entries')
eq(M.activeNames({}, now), nil, 'no list yet: nil, not an empty set')
local names = M.activeNames(st, now)
eq(names.haste, true, 'active names: a buff by its lowercase name'); eq(names['rage +20%'], true, 'active names: stacks text stays in the name')
eq(names.poisoned, nil, 'active names: a debuff is not a buff'); eq(M.activeNames(st, now + 100).haste, nil, 'active names: a buff past its time is gone')
eq(st.buffs.haste.endAt, 1012, 'end time from ms'); eq(st.buffs.poison.debuff, true, 'debuff'); eq(st.buffs.rage.endAt, nil, 'no timer'); eq(st.buffs.rage.stacks, 20, 'stacks')
eq(M.remaining(st.buffs.haste, 1004), 8, 'time left'); eq(M.remaining(st.buffs.haste, 1100), 0, 'never negative'); eq(M.remaining(st.buffs.rage, 1004), nil, 'no time')
-- update: recast and stacks; the order stays
eq(M.apply(st, 'diff', { upd = { { k = 'haste', l = 20000 }, { k = 'rage', s = 33 }, { k = 'nothing', l = 1 } } }, 1004), true, 'update changes')
eq(st.buffs.haste.endAt, 1024, 'recast end'); eq(st.buffs.rage.stacks, 33, 'new stacks'); eq(st.buffs.rage.endAt, nil, 'still no timer'); eq(M.count(st), 3, 'unknown update ignored')
-- add and delete
eq(M.apply(st, 'diff', { add = { { k = 'burning', n = 'Burning', d = '', i = 'cond:01', t = 1, l = 3000 } }, del = { 'poison' } }, 1005), true, 'add and delete')
eq(st.buffs.poison, nil, 'poison gone'); eq(st.buffs.burning.endAt, 1008, 'burning added'); eq(M.count(st), 3, 'still three')
eq(M.apply(st, 'diff', { del = { 'poison' } }, 1005), false, 'deleting nothing changes nothing')
eq(M.apply(st, 'diff', {}, 1005), false, 'empty diff'); eq(M.apply(st, 'hello', {}, 1005), false, 'unknown action')
-- an add that replaces keeps its place in the row
local seqBefore = st.buffs.haste.seq
M.apply(st, 'diff', { add = { { k = 'haste', n = 'Haste II', d = 'x', i = 'buff:haste', t = 0, l = 5000 } } }, 1006)
eq(st.buffs.haste.seq, seqBefore, 'replaced entry keeps its place'); eq(st.buffs.haste.name, 'Haste II', 'replaced')
-- bad input never breaks it
eq(M.apply(st, 'diff', { add = { 5, 'x', {}, { k = '' }, { k = 7 } }, upd = { 'z', 3 }, del = { 1, {} } }, 1007), false, 'garbage is ignored')
eq(M.apply(st, 'full', 'nope', 1007), true, 'a full with garbage empties the bar'); eq(M.count(st), 0, 'empty')
-- order: buffs first, then debuffs, each in the server's order
M.apply(st, 'full', { list = list }, 2000)
local order, nBuffs = M.ordered(st)
eq(#order, 3, 'three drawn'); eq(nBuffs, 2, 'two buffs'); eq(order[1].key, 'haste', 'server order'); eq(order[2].key, 'rage', 'server order 2')
eq(order[3].key, 'poison', 'debuff after the buffs'); eq(M.orderKey(order), 'haste,rage,poison', 'order key')
M.apply(st, 'diff', { add = { { k = 'slow', n = 'Slowed', t = 1, l = 9000 }, { k = 'regen', n = 'Regeneration', t = 0, l = 9000 } } }, 2000)
order = M.ordered(st)
eq(M.orderKey(order), 'haste,rage,regen,poison,slow', 'a new buff goes before the debuffs, a new debuff at the end')
M.apply(st, 'diff', { del = { 'slow', 'regen' } }, 2000)
eq(M.orderKey(M.ordered({})), '', 'nothing to draw')
-- pruning
eq(M.expired(st.buffs.haste, 2013), false, 'inside the grace'); eq(M.expired(st.buffs.haste, 2014), true, 'past the grace'); eq(M.expired(st.buffs.rage, 99999), false, 'no timer never expires')
eq(M.prune(st, 2020), 2, 'prunes the timed ones'); eq(M.count(st), 1, 'the timer-less stays')
M.clear(st); eq(M.count(st), 0, 'clear')

-- time text
eq(M.format(nil), '', 'no time'); eq(M.format(0), '0s', 'zero'); eq(M.format(0.2), '1s', 'rounds up'); eq(M.format(45), '45s', '45s'); eq(M.format(59.2), '1:00', 'just under a minute')
eq(M.format(60), '1:00', 'a minute'); eq(M.format(65), '1:05', '1:05'); eq(M.format(599), '9:59', '9:59'); eq(M.format(600), '10m', '10m'); eq(M.format(3599), '59m', 'just under an hour')
eq(M.format(3600), '1h', 'an hour'); eq(M.format(7300), '2h', 'hours'); eq(M.format(90000), '1d', 'a day')
eq(M.formatLong(45), '45s', 'long 45'); eq(M.formatLong(303), '5m 03s', 'long 303'); eq(M.formatLong(3909), '1h 05m 09s', 'long 3909'); eq(M.formatLong(-5), '0s', 'long negative')

-- flow: rows as wide as the plate (a 248 px kit card), 28 px cells 4 px apart (32 px pitch) -> 7 per row
eq(M.perRow(248, 28, 4), 7, 'seven per row on the plate'); eq(M.perRow(10, 28, 4), 1, 'at least one per row')
eq(M.perRow(220, 28, 4), 7, 'seven fit exactly'); eq(M.perRow(219, 28, 4), 6, 'one pixel short')
local cells, rows, h = M.flow(0, 248)
eq(#cells, 0, 'no cells'); eq(rows, 0, 'no rows'); eq(h, 0, 'empty bar takes no space')
cells, rows, h = M.flow(3, 248)
eq(rows, 1, 'one row'); eq(h, 28, 'one row high'); eq(cells[1].x, 0, 'first at the left'); eq(cells[1].y, 0, 'first at the top'); eq(cells[3].x, 64, 'third x')
cells, rows, h = M.flow(7, 248)
eq(rows, 1, 'a full row is still one'); eq(cells[7].x, 192, 'last of a row'); eq(cells[7].x + 28 <= 248, true, 'inside the plate width')
cells, rows, h = M.flow(8, 248)
eq(rows, 2, 'the 8th starts a new row'); eq(cells[8].x, 0, 'new row at the left'); eq(cells[8].y, 32, 'new row below'); eq(h, 60, 'two rows high')
cells, rows, h = M.flow(23, 248)
eq(rows, 4, '23 icons: four rows'); eq(cells[15].y, 64, 'third row'); eq(cells[23].x, 32, '23rd x'); eq(cells[23].y, 96, '23rd y'); eq(h, 124, 'four rows high')
for i, c in ipairs(cells) do
  if c.x < 0 or c.x + 28 > 248 then eq(c.x, 'inside', 'cell ' .. i .. ' inside the row') end
  if c.x % 4 ~= 0 or c.y % 4 ~= 0 then eq(c.x, 'on the grid', 'cell ' .. i .. ' on the 4 px grid') end
end
-- the phone cell: 32 px (no touch target under 32), 36 px pitch on a 296 px plate -> 8 per row
local ms, mg = M.cell(true); eq(ms, 32, 'phone cell'); eq(mg, 4, 'phone gap')
local ds, dg = M.cell(false); eq(ds, 28, 'desktop cell'); eq(dg, 4, 'desktop gap')
eq(M.perRow(296, ms, mg), 8, 'eight per row on the phone plate')
cells, rows, h = M.flow(9, 296, ms, mg)
eq(rows, 2, 'phone: the 9th starts a row'); eq(cells[9].y, 36, 'phone row pitch'); eq(h, 68, 'phone two rows')

-- attach: under the plate (4 px below it), left-aligned with it, as wide as it; hidden with it
local spot = M.attach({ x = 12, y = 12, width = 248, height = 84, visible = true })
eq(spot.x, 12, 'plate left edge'); eq(spot.y, 100, 'one grid step under the plate'); eq(spot.width, 248, 'as wide as the plate'); eq(spot.shown, true, 'shown')
spot = M.attach({ x = 500, y = 300, width = 248, height = 84 })
eq(spot.x, 500, 'follows a moved plate x'); eq(spot.y, 388, 'follows a moved plate y'); eq(spot.shown, true, 'visible unless told')
eq(M.attach({ x = 0, y = 0, width = 248, height = 84, visible = false }).shown, false, 'hidden with the plate')
eq(M.attach({ x = 0, y = 0, width = 5, height = 84 }).width, 28, 'never narrower than an icon')
spot = M.attach(nil, { x = 0, y = 0 })
eq(spot.x, 12, 'no plate: its spot x'); eq(spot.y, 100, 'no plate: its spot y'); eq(spot.width, 248, 'no plate: its width'); eq(spot.shown, true, 'no plate: shown')
spot = M.attach(nil, { x = 200, y = -80 })
eq(spot.x, 212, 'no plate: relative to the view x'); eq(spot.y, 20, 'no plate: relative to the view y')

-- tooltip
local tip = M.tooltip({ name = 'Haste', desc = 'Faster.', debuff = false, endAt = 1065, stacks = nil }, 1000)
eq(tip, 'Haste\nTime left: 1m 05s\nHold Alt for what it does.', 'tooltip: short, hint')
tip = M.tooltip({ name = 'Haste', desc = 'Faster.', debuff = false, endAt = 1065, stacks = nil }, 1000, true)
eq(tip, 'Haste\nFaster.\nTime left: 1m 05s', 'tooltip with Alt: the description')
tip = M.tooltip({ name = 'Rage +20%', desc = '', debuff = true, endAt = nil, stacks = 20 }, 1000)
eq(tip, 'Rage +20%  (debuff)\nStacks: 20\nNo time limit', 'tooltip debuff, stacks, no timer')
tip = M.tooltip({ name = 'Rage +20%', desc = '', debuff = true, endAt = nil, stacks = 20 }, 1000, true)
eq(tip, 'Rage +20%  (debuff)\nStacks: 20\nNo time limit', 'no description: Alt changes nothing')

-- icons
local k, a = M.parseIcon('spell:utani hur'); eq(k, 'spell', 'spell kind'); eq(a, 'utani hur', 'spell words')
k, a = M.parseIcon('cond:05'); eq(k, 'cond', 'cond'); eq(a, '05', 'cond number')
k, a = M.parseIcon('buff:world_xp'); eq(k, 'buff', 'own'); eq(a, 'world_xp', 'own name')
eq(M.parseIcon('http:evil'), nil, 'unknown scheme'); eq(M.parseIcon(nil), nil, 'nil icon'); eq(M.parseIcon(''), nil, 'empty icon')
eq(M.ownName('buff:world_xp', 'x'), 'world_xp', 'own icon'); eq(M.ownName('cond:00', 'poison'), 'poison', 'cond: the key')
eq(M.ownName('spell:utani hur', 'haste'), 'haste', 'spell: the key'); eq(M.ownName('buff:../x', 'regen'), 'regen', 'bad name: the key')
eq(M.ownName('junk', '../x'), 'spellbuff', 'nothing valid'); eq(M.ownName(nil, nil), 'spellbuff', 'no spec, no key')
eq(M.OWN_CLIP, '0 0 ' .. M.ART .. ' ' .. M.ART, 'own icons are drawn 1:1 at their art size')
eq(M.ownPath('world_xp'), '/images/game/buffs/world_xp', 'own path'); eq(M.ownPath('../../x'), nil, 'own path is checked')
eq(M.iconPath('regen', false), '/images/game/buffs/regen', 'painted off: the own icon')
eq(M.iconPath('regen', true), '/images/game/buffs_painted/regen', 'painted on')
eq(M.iconPath('regen', true, function(f) return f == '/images/game/buffs_painted/regen.png' end),
  '/images/game/buffs_painted/regen', 'painted on, the file is there')
eq(M.iconPath('new_one', true, function() return false end), '/images/game/buffs/new_one', 'no painted icon: the own one')
eq(M.iconPath('../x', true), nil, 'painted path is checked too')

do local c = {}; M.apply(c, 'full', {}, 1); eq(M.activeNames(c, 1) ~= nil, true, 'an empty full list is still a list'); M.clear(c); eq(M.activeNames(c, 1), nil, 'cleared: unknown again') end

if fails > 0 then os.exit(1) end
-- V34: a long description wraps with the shared Alt help (client_chaos_theme althelp.lua)
dofile(dir .. '../client_chaos_theme/althelp.lua')
local longDesc = '+48% experience from monsters for new adventurers. It shrinks with every level and ends at level 50.'
tip = M.tooltip({ name = 'Newcomer', desc = longDesc, debuff = false, endAt = nil, stacks = 48 }, 1000, true)
local n, widest = 0, 0
for line in (tip .. '\n'):gmatch('(.-)\n') do n = n + 1 widest = math.max(widest, #line) end
eq(n, 5, 'long description: name, two description lines, stacks, time')
eq(widest <= ChaosAltHelp.WRAP, true, 'long description: no line wider than the wrap')
print('buff bar tests OK (' .. checks .. ' checks)')
