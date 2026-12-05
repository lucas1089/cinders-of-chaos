-- luajit realmwarlogic_test.lua (CI runs every client *_test.lua from the repo root, under LuaJIT and Lua 5.3)
local dir = (arg and arg[0] and arg[0]:match('^(.*[/\\])') or '')
dofile(dir .. 'realmwarlogic.lua')
local L = RealmWarLogic
local n = 0
local function eq(a, b, m) n = n + 1 if a ~= b then error((m or '') .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b), 2) end end
local function ok(v, m) n = n + 1 if not v then error((m or '') .. ': expected true', 2) end end
local function has(text, part, m) n = n + 1 if not tostring(text):find(part, 1, true) then error((m or '') .. ': ' .. tostring(text), 2) end end

-- the state of protocol.md (realmwar_core.lua K.payload)
local function state()
  return {
    now = 1796000000, week = 20261207, freezeAt = 1796500000, weekEndAt = 1796529600, frozen = false,
    minLevel = 1500, level = 1720, canJoin = true, season = false, side = 'sky',
    change = { cost = 300, tokens = 512, used = false, pending = '', ok = true, why = '' },
    score = { sky = { points = 182340, active = 41, avg = 4447.3, bonus = 0 },
      hell = { points = 150020, active = 30, avg = 5000.7, bonus = 10 }, leader = 'hell' },
    last = { week = 20261130, winner = 'sky' },
    zones = {
      { id = 5, name = 'Sundered Heart', bar = 64, owner = 'sky', lvl = { 1940, 2060 },
        boss = { name = 'Lord of the Pit', alive = false, respawnAt = 1796021600 } },
      { id = 1, name = 'Broken Bridge', bar = -23, owner = '', lvl = { 1500, 1610 } },
      { id = 3, name = 'Pale Gate', bar = 55, owner = '', lvl = { 1600, 1720 } },
      { id = 12, name = 'Nowhere', bar = 5 },
      'junk',
    },
    support = 3,
    me = { points = 2310, cap = 6000, today = 410, dayMult = 1.0, qualify = 800, zonePoints = { ['3'] = 1900, ['5'] = 410 },
      multiClient = false },
    contracts = { { slot = 1, zone = 3, kind = 'kill', label = 'Slay 300 monsters in Pale Gate', need = 300, have = 120,
      done = false, points = 120 }, { slot = 2, zone = 5, kind = 'boss', label = 'Boss', need = 1, have = 4, done = true, points = 120 } },
    rewards = {
      buff = { active = true, ['until'] = 1796529600, xp = 5, loot = 5 },
      pending = { { week = 20261130, kind = 'victory', tokens = 60, gold = 250000, orbs = { { id = 30001, n = 3 }, { id = 2, n = 2 } } } },
      season = { won = { sky = 3, hell = 2 }, joined = 4, weeks = 5, frame = 'silver', title = '' },
    },
    unknownField = { 1, 2, 3 },
  }
end

-- numbers and times
eq(L.fmtNum(182340), '182,340', 'thousands')
eq(L.fmtNum(-1234567), '-1,234,567', 'negative')
eq(L.fmtNum('x'), '0', 'not a number')
eq(L.fmtAvg(4447.34), '4,447.3', 'average')
eq(L.fmtAvg(0.06), '0.1', 'rounds')
eq(L.duration(0), 'now', 'past')
eq(L.duration(30), '<1m', 'seconds')
eq(L.duration(45 * 60 + 10), '45m', 'minutes')
eq(L.duration(3 * 3600 + 12 * 60), '3h 12m', 'hours')
eq(L.duration(2 * 86400 + 4 * 3600 + 99), '2d 4h', 'days')
eq(L.bar(140), 100, 'clamped high')
eq(L.bar(-250), -100, 'clamped low')
eq(L.bar('nan'), 0, 'not a number')
eq(L.side('sky'), 'sky') eq(L.side('angels'), '', 'unknown side') eq(L.other('hell'), 'sky')

-- score
local s = state()
has(L.freezeText(s), 'Score freezes in 5d 18h', 'freeze countdown')
s.frozen = true
has(L.freezeText(s), 'new week starts in 6d 3h', 'frozen: the turn')
s.frozen = false
eq(L.freezeText(nil), 'Loading...')
has(L.scoreLine(s, 'sky'), '182,340 points, 41 active, 4,447.3 per player', 'sky line')
has(L.scoreLine(s, 'hell'), '(+10% catch-up)', 'bonus of last week\'s loser')
ok(not L.scoreLine(s, 'sky'):find('catch-up', 1, true), 'no bonus')
eq(L.scoreLine({}, 'sky'), '0 points, 0 active, 0.0 per player', 'empty score')
local lt, lc = L.leaderText(s)
eq(lt, 'Hell leads the week') eq(lc, L.SIDES.hell.color)
eq(L.leaderText({ score = { leader = '' } }), 'Even so far')
eq(L.lastText(s), 'Last week: Heaven won.')
eq(L.lastText({ last = { week = 20261130, winner = '' } }), 'Last week ended in a draw.')
eq(L.lastText({}), '', 'first week')
has(L.youText(s), 'You fight for Heaven. This week: 2,310 / 6,000 points, a chest at 800.', 'own points')
local low = state() low.canJoin = false low.level = 900
has(L.youText(low), 'opens at level 1500', 'below the level: watch')
local none = state() none.side = ''
eq(L.youText(none), 'Choose a side to take part.')
eq(L.noteText(s), '', 'no falloff, one client')
s.me.dayMult = 0.5 s.me.multiClient = true
has(L.noteText(s), 'count 50% now', 'falloff') has(L.noteText(s), 'second client', 'multi-client')
s = state()

-- zones
local side, px = L.barFill(64, 180)
eq(side, 'sky') eq(px, 58, '64 of 100 of half the track')
side, px = L.barFill(-100, 180)
eq(side, 'hell') eq(px, 90, 'full half')
side, px = L.barFill(0, 180)
eq(side, '') eq(px, 0)
eq(L.markAt(60, 180), 144) eq(L.markAt(-60, 180), 36)
eq(L.barText(64), 'Heaven 64') eq(L.barText(-23), 'Hell 23') eq(L.barText(0), 'Even')
eq(L.ownerText(''), 'Contested') eq(L.ownerText('hell'), 'Held by Hell')
eq(L.nearFlip(55, ''), 'sky', 'near the flip') eq(L.nearFlip(55, 'sky'), '', 'owner already')
eq(L.nearFlip(-52, 'sky'), 'hell') eq(L.nearFlip(-60, ''), '', 'at the flip it is no longer near')
eq(L.bossText({ name = 'Fallen Seraph', alive = true }, 0), 'Fallen Seraph is up')
eq(L.bossText({ name = 'Lord of the Pit', alive = false, respawnAt = 1796021600 }, 1796000000), 'Lord of the Pit returns in 6h 0m')
eq(L.bossText({ name = 'X', respawnAt = 1 }, 5), 'X returns soon')
eq(L.bossText(nil, 0), '') eq(L.bossText({ alive = true }, 0), '', 'no name')
local rows = L.zones(s)
eq(#rows, 3, 'only the ids 1..9 the server sent, junk left out')
eq(rows[1].id, 1, 'sorted by id') eq(rows[2].id, 3) eq(rows[3].id, 5)
eq(rows[2].supported, true, 'supported zone') eq(rows[2].mine, 1900, 'own points in the zone') eq(rows[2].near, 'sky')
eq(rows[3].boss, 'Lord of the Pit returns in 6h 0m') eq(rows[1].lvl, 'Level 1500-1610')
has(rows[2].tip, 'Near the flip to Heaven', 'tooltip') has(rows[2].tip, 'go here', 'tooltip support')
eq(L.zoneName(s, 5), 'Sundered Heart') eq(L.zoneName(s, 7), '')
local shown, en = L.supportButton(s, 3)
eq(shown, true) eq(en, false, 'already supported')
shown, en = L.supportButton(s, 1)
eq(en, true, 'another zone')
shown = L.supportButton(none, 1)
eq(shown, false, 'no side: no support button')
shown = L.supportButton(low, 1)
eq(shown, false, 'below the level')

-- contracts
local cs = L.contracts(s)
eq(#cs, 2) eq(cs[1].percent, 40) eq(cs[1].progress, '120 / 300') eq(cs[1].points, '+120 points') eq(cs[1].zone, 'Pale Gate')
eq(cs[2].percent, 100, 'have over need held at 100') eq(cs[2].done, true)
eq(L.contractsEmpty(none), 'Choose a side to get the contracts of the week.')
has(L.contractsEmpty(low), 'level 1500')
eq(L.contractsEmpty(s), 'No contracts this week.')
eq(L.supportText(s), 'Supported zone: Pale Gate')
eq(L.supportText({}), 'Supported zone: none. Pick one on the map.')

-- rewards
eq(L.chestText(s.rewards.pending[1]), 'Victory chest: 60 Conquest Tokens, 250,000 gold, 5 orbs')
eq(L.chestText({ kind = 'loss' }), 'Chest', 'an empty chest')
local lines = L.rewardLines(s)
has(lines[1][1], '+5% experience and +5% loot, 6d 3h left', 'blessing')
has(lines[2][1], 'Earn 800 points for a chest this week (2,310 so far)', 'qualify') eq(lines[2][2], L.COLORS.good)
has(lines[3][1], 'Victory chest', 'pending chest')
has(lines[4][1], 'Heaven won 3 weeks, Hell 2. You took part in 4 of 5.', 'season')
eq(lines[5][1], 'Portrait frame: Silver')
eq(#lines, 5, 'no title line')
local noRewards = L.rewardLines({})
eq(noRewards[1][1], 'No victory blessing this week.') eq(noRewards[2][1], 'No chest waiting.', 'no qualify line without a side')
local cOn, cText = L.claimButton(s)
eq(cOn, true) eq(cText, 'Claim (1)')
cOn = L.claimButton({})
eq(cOn, false)

-- side buttons
local b = L.sideButtons(s)
eq(b.sky.text, 'Your side') eq(b.sky.enabled, false)
eq(b.hell.text, 'Change to Hell') eq(b.hell.enabled, true) has(b.hell.tip, '300 Conquest Tokens (you have 512)')
eq(b.cancel, false)
b = L.sideButtons(s, 'hell')
eq(b.hell.text, 'Click again to confirm', 'armed')
local poor = state() poor.change.ok = false poor.change.why = 'You change sides once a season.'
b = L.sideButtons(poor, 'hell')
eq(b.hell.enabled, false) eq(b.hell.tip, 'You change sides once a season.') eq(b.hell.text, 'Change to Hell', 'never armed while off')
local queued = state() queued.change.pending = 'hell'
b = L.sideButtons(queued)
eq(b.hell.text, 'Joining at the week turn') eq(b.cancel, true) has(b.info, 'still counts for Heaven')
b = L.sideButtons(none)
eq(b.sky.enabled, true) eq(b.hell.enabled, true) eq(b.sky.text, 'Fight for Heaven')
b = L.sideButtons(low)
eq(b.sky.enabled, false) eq(b.hell.enabled, false, 'locked below the level') has(b.info, 'level 1500')
b = L.sideButtons({})
eq(b.sky.shown, true) eq(b.sky.enabled, false, 'an empty state locks')

-- board
local br = L.boardRows({ zone = 3, rows = { { rank = 1, name = 'Aldric', side = 'sky', points = 5210 }, 'junk' } })
eq(#br, 1) eq(br[1].text, '1. Aldric') eq(br[1].side, 'Heaven') eq(br[1].points, '5,210')
local many = { rows = {} }
for i = 1, 14 do many.rows[i] = { rank = i, name = 'P' .. i, side = 'hell', points = 1 } end
eq(#L.boardRows(many), 10, 'at most 10 rows')
eq(L.boardTitle(s, 0), 'Top 10 of the whole war this week')
eq(L.boardTitle(s, 5), 'Top 10 of Sundered Heart this week')
eq(L.boardTitle(s, 8), 'Top 10 of Zone 8 this week')

-- toasts
eq(L.toastText({ kind = 'flip', zone = 5, side = 'hell', text = 'Sundered Heart now belongs to Hell.' }), 'Sundered Heart now belongs to Hell.')
eq(L.toastText({ kind = 'party', text = 'x' }), nil, 'unknown kind')
eq(L.toastText({ kind = 'boss', text = '' }), nil, 'no text')
eq(#L.toastText({ kind = 'result', text = string.rep('a', 500) }), 200, 'long text cut')
eq(L.toastText(nil), nil)

-- particles
eq(L.tier(0), 0) eq(L.tier(14), 0) eq(L.tier(-15), 1) eq(L.tier(44), 1) eq(L.tier(45), 2) eq(L.tier(-80), 3) eq(L.tier(100), 3)
eq(L.fxKind(-3), 'embers', 'Hell leans: embers rise') eq(L.fxKind(3), 'feathers', 'Heaven leans: feathers fall') eq(L.fxKind(0), nil)
local fx = L.parseBars({ zones = { { id = 1, bar = -80 }, { id = 2, bar = 30 }, { id = 11, bar = 99 }, 'x' }, here = 1 })
eq(fx.bars[1], -80) eq(fx.bars[2], 30) eq(fx.bars[11], nil, 'unknown zone dropped') eq(fx.here, 1)
eq(L.parseBars({ here = 40 }).here, 0, 'a zone id out of range is no zone')
eq(L.parseBars(nil).here, 0)
fx.at = 1000
local on = L.fxLayers(fx, true, true, 1100)
ok(on.ember_far and on.ember_near and on.ember_dense, 'bar -80: three ember layers')
ok(not on.feather_far, 'no feathers in a Hell zone')
fx.here = 2
on = L.fxLayers(fx, true, true, 1100)
ok(on.feather_far and not on.feather_near, 'bar 30: one feather layer')
ok(not L.anyOn(L.fxLayers(fx, false, true, 1100)), 'option off')
ok(not L.anyOn(L.fxLayers(fx, true, false, 1100)), 'window hidden')
ok(not L.anyOn(L.fxLayers(fx, true, true, 1000 + L.BARS_FRESH_S + 1)), 'stale bars')
fx.here = 0
ok(not L.anyOn(L.fxLayers(fx, true, true, 1100)), 'outside the Frontier')
fx.here = 3
ok(not L.anyOn(L.fxLayers(fx, true, true, 1100)), 'a zone with no bar')
ok(not L.anyOn(L.fxLayers(nil, true, true, 1)), 'no bars yet')
eq(L.optionOn(nil), true) eq(L.optionOn(false), false) eq(L.optionOn(true), true)
for _, layer in ipairs(L.LAYERS) do
  for _, t in ipairs({ 0, 49, 1234, 98765, 3600000 }) do
    local x, y = L.offset(layer, t)
    ok(x >= 0 and x < L.TILE and y >= 0 and y < L.TILE and x == math.floor(x) and y == math.floor(y), 'whole pixels in the tile')
  end
  ok(L.ART[layer.name], 'every layer has an art count')
  if layer.kind == 'embers' then ok(layer.vy < 0, 'embers rise') else ok(layer.vy > 0, 'feathers fall') end
end
local _, y0 = L.offset(L.LAYERS[1], 0)
local _, y1 = L.offset(L.LAYERS[1], 10000)
ok(y0 ~= y1, 'the layer moves')
local r = L.imageRect(10, 20, 800, 600)
eq(r.x, 10 - L.TILE) eq(r.width, 800 + L.TILE)
ok(L.maxSpecks('embers', 1280, 720) <= 600, 'the cap of the effect on a large window')

-- the art counts match the generator (client/tools/gen_realmwar_art.py COUNTS)
local gen = io.open(dir .. '../../../tools/gen_realmwar_art.py', 'r')
if gen then
  local text = gen:read('*a')
  gen:close()
  for name, count in pairs(L.ART) do
    has(text, "('" .. name .. "', ", 'generator layer ' .. name)
    ok(text:find("%('" .. name .. "', '%a+', " .. count .. ","), 'count of ' .. name .. ' is ' .. count .. ' in the generator')
  end
end

print('realmwarlogic_test: ' .. n .. ' checks OK')
