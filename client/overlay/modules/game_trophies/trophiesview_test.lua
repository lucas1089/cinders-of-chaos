-- Self test of trophiesview.lua (no client needed). Run from the repository root (CI runs it with luajit and lua5.3):
--   luajit client/overlay/modules/game_trophies/trophiesview_test.lua
local here = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(here .. 'trophiesview.lua')
local V = TrophiesView

local failures, checks = 0, 0
local function eq(got, want, what)
  checks = checks + 1
  if got ~= want then
    failures = failures + 1
    print(string.format('FAIL %s: got %q, want %q', what, tostring(got), tostring(want)))
  end
end
local P = V.plain

local state = {
  rows = {
    { b = 1, boss = 'Gravewarden Ulthar', kills = 4, shown = 1, counts = { 4, 1, 0 }, ids = { 60301, 60302, 60303 },
      price = { 50000, 250000, 0 }, look = 1000 },
    { b = 2, boss = 'Morwen', kills = 1, shown = 0, counts = { 1, 0, 0 }, ids = { 60304, 60305, 60306 },
      price = { 50000, 250000, 0 } },
    { b = 3, boss = 'Odd', shown = 9, counts = 'x' }, 'junk', { b = 0 },
  },
  copies = 3, won = 6, fused = 1,
}
local rows = V.rows(state)
eq(#rows, 3, 'junk dropped'); eq(rows[3].shown, 3, 'shown clamped'); eq(rows[3].counts[1], 0, 'bad counts')
eq(#V.rows(nil), 0, 'no state')
eq(V.copies(state), 3, 'copies'); eq(V.copies({}), 3, 'copies default')
local u, m = rows[1], rows[2]
eq(P(V.nameLine(u)), 'Gravewarden Ulthar - slain 4 times', 'name line')
eq(P(V.nameLine(m)), 'Morwen - slain once', 'once')
eq(P(V.countsLine(u)), 'Bronze 4 / Silver 1 / Gold 0', 'counts')
local l, c = V.shownLine(u)
eq(P(l), 'Hideout: Bronze', 'shown'); eq(c, V.OK, 'shown green')
l, c = V.shownLine(m)
eq(P(l), 'Hideout: no grade yet', 'none shown'); eq(c, V.DIM, 'dim')
eq(V.fusePick(u, 3), 1, 'fuse the bronzes'); eq(V.fusePick(m, 3), nil, 'one bronze: nothing')
eq(V.fusePick({ counts = { 0, 0, 5 } }, 3), nil, 'gold never fuses')
eq(V.fusePick({ counts = { 1, 3, 0 } }, 3), 2, 'silvers')
eq(P(V.fuseLabel(u, 3)), 'Fuse 3 Bronze (50000 gold)', 'fuse label')
eq(P(V.fuseLabel(m, 3)), 'Fuse 3', 'fuse label off')
eq(V.dedicatePick(u), 2, 'give the silver (bronze shown)')
eq(V.dedicatePick(m), 1, 'give the bronze')
eq(V.dedicatePick({ shown = 2, counts = { 3, 1, 0 } }), nil, 'nothing above the shown grade')
eq(P(V.dedicateLabel(u)), 'Give Silver to hideout', 'give label')
eq(P(V.dedicateLabel(nil)), 'Give to hideout', 'give label off')
eq(V.payload(u, 2).id, 60302, 'payload id'); eq(V.payload(nil, 1).id, 0, 'payload none')
eq(P(V.totals(state)), 'Trophies won: 6 - fusions: 1', 'totals')
eq(P(V.emptyLine(nil, {})), 'Loading...', 'loading')
eq(P(V.emptyLine(state, {})), 'Slay a boss of the hideout trophies: its first kill gives a Bronze trophy.', 'empty')
eq(P(V.emptyLine(state, rows)), '', 'rows')
l, c = V.result({ ok = true, text = 'done' })
eq(P(l), 'done', 'result'); eq(c, V.OK, 'result ok')

-- S2: the Trophies tab stays hidden until the server sends hello (trophies_config.lua enabled)
local fh = io.open(here .. 'trophies.lua', 'r')
if fh then
  local src = fh:read('*a'); fh:close()
  eq(src:find("msg.action == 'hello'", 1, true) ~= nil, true, 'trophies enables on hello')
  eq(src:find('setTrophiesVisible, enabled', 1, true) ~= nil, true, 'trophies toggles hideout tab')
  local initFn = src:match('function init%(%)(.-)\nend')
  eq(initFn ~= nil and initFn:find('setEnabled(false)', 1, true) ~= nil, true, 'trophies starts hidden on init')
  local endFn = src:match('local function onGameEnd%(%)(.-)\nend')
  eq(endFn ~= nil and endFn:find('setEnabled(false)', 1, true) ~= nil, true, 'trophies hides again on logout')
end

print(string.format('trophiesview_test: %d checks, %d failures', checks, failures))
if failures > 0 then error('trophiesview_test failed') end
