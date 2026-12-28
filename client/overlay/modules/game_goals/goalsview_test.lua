-- luajit goalsview_test.lua && lua5.3 goalsview_test.lua (CI runs it from the repo root)
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'goalsview.lua')
local V = GoalsView
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

-- a panel as goals.lua sends it (server goals_core.lua K.view)
local st = V.new()
V.onGoals(st, {
  header = { level = 305, done = 14, total = 30, more = 2, next = 500, nextName = 'Hardened',
    band = { key = 'bosses', name = 'World bosses', from = 300, to = 499, index = 6, count = 13 } },
  goals = {
    { key = 'wb1', level = 300, state = 'open', title = 'Defeat a world boss', why = 'Set pieces.', effort = 'Every 6 hours.',
      where = { k = 'info', page = 'events' }, progress = 0, target = 1, reward = '1,000 XP, 7,625 gold' },
    { key = 'rift6', level = 300, state = 'open', title = 'Seal a tier 6 rift', progress = 4, target = 6,
      where = { k = 'npc', name = 'Keeper', pos = { x = 100, y = 200, z = 7 }, label = 'Keeper of Trials' } },
    { key = 'lvl300', level = 200, state = 'done', title = 'Reach level 300', progress = 300, target = 300, reward = 'x' },
    'junk' },
  upcoming = { { key = 'lvl500', level = 300, state = 'locked', title = 'Reach level 500', target = 500 } },
  gear = { { text = 'World bosses roll a piece of their set.', where = { k = 'info', page = 'events' } } },
  hunts = { { id = 'widowmere', name = 'Widowmere', lo = 480, hi = 640, where = { k = 'plan', id = 'widowmere' } } },
  hereWhere = { k = 'hunts' } })
eq(#st.goals, 3, 'junk dropped')
eq(V.headerLine(st.header), 'Level 300-499: World bosses', 'header')
eq(V.headerLine({ band = { from = 2000, name = 'The apex' } }), 'Level 2000+: The apex', 'last band')
eq(V.headerLine(nil), 'Next Goals', 'no header yet')
eq(V.summaryLine(st.header), 'Goals done: 14 / 30   Next band at level 500: Hardened', 'summary')
eq(V.summaryLine({ done = 1, total = 2 }), 'Goals done: 1 / 2', 'summary at the last band')
eq(V.bandPercent(st.header), 46, 'band percent')
eq(V.moreLine(st.header), 'and 2 more from earlier levels', 'more line')
eq(V.moreLine({ more = 0 }), '', 'no more line')

local r1 = V.goalRow(st.goals[1])
eq(r1.label, 'Not yet', 'a single step goal')
eq(r1.percent, 0, 'percent 0')
eq(r1.button, 'Open', 'a window button')
eq(r1.reward, 'Reward: 1,000 XP, 7,625 gold', 'reward')
local r2 = V.goalRow(st.goals[2])
eq(r2.label, '4 / 6', 'progress label')
eq(r2.percent, 66, 'progress percent')
eq(r2.button, 'Show on map', 'map button')
local r3 = V.goalRow(st.goals[3])
eq(r3.label, 'Done', 'done')
eq(r3.percent, 100, 'done percent')
eq(r3.reward, '', 'no reward line once done')
eq(r3.button, nil, 'no button once done')
local up = V.goalRow(st.upcoming[1])
eq(up.label, 'Unlocks at level 300', 'locked label')
eq(up.button, nil, 'no button when locked')
eq(V.upcomingLine(st.upcoming[1]), 'Level 300: Reach level 500', 'upcoming line')
eq(V.goalRow({ title = 'x', target = 5, progress = 99 }).label, '5 / 5', 'progress capped')
eq(V.goalRow({ title = 'x', target = 0, progress = -1 }).label, 'Not yet', 'bad numbers')

-- actions
local a = V.action({ k = 'window', m = 'game_bounty', f = 'toggle' })
eq(a.call, 'game_bounty.toggle', 'window action')
eq(V.action({ k = 'info', page = 'rift' }).args[1], 'rift', 'info page')
eq(V.action({ k = 'tasks' }).call, 'game_bestiary.showTasks', 'tasks')
-- O761: the main quest's first step opens the Helper on Auto setup
eq(V.isHelper({ k = 'window', m = 'game_helper', f = 'toggle' }), true, 'the Helper step')
eq(V.isHelper({ k = 'window', m = 'game_bounty', f = 'toggle' }), false, 'another window')
eq(V.isHelper({ k = 'npc', name = 'Warden Ysolde' }), false, 'an NPC'); eq(V.isHelper(nil), false, 'nothing')
eq(V.action({ k = 'finder', id = 2160 }).args[1], 2160, 'item finder')
local m = V.action(st.goals[2].where)
eq(m.map.x, 100, 'map x')
eq(m.label, 'Keeper of Trials', 'map label')
eq(V.action({ k = 'npc', name = 'x' }), nil, 'an NPC without a position does nothing')
eq(V.action({ k = 'hunts' }).call, 'game_bestiary.show', 'hunts without a position: the bestiary')
eq(V.action({ k = 'window', m = 'game_x' }), nil, 'a window without a function')
eq(V.action(nil), nil, 'nothing')
eq(V.whereButton({ k = 'plan', id = 'x' }), nil, 'an unresolved plan has no button')
eq(V.whereButton({ k = 'hunts' }), 'Bestiary', 'hunts button')
eq(V.huntLine(st.hunts[1]), 'Widowmere (levels 480-640)', 'hunt line')

-- tracker
V.onTracker(st, { rows = { { key = 'wb1', title = 'Defeat a world boss', progress = 0, target = 1 },
  { key = 'rift6', title = 'Seal a tier 6 rift', progress = 4, target = 6 }, 7 } })
eq(#st.tracker, 2, 'tracker rows')
local text, pct = V.trackerLine(st.tracker[2])
eq(text, 'Seal a tier 6 rift  4/6', 'tracker text')
eq(pct, 66, 'tracker percent')
eq((V.trackerLine(st.tracker[1])), 'Defeat a world boss', 'single step: no count')
V.onTracker(st, nil)
eq(#st.tracker, 0, 'empty tracker')
eq(V.doneText({ text = 'Seal a tier 6 rift' }), 'Goal done: Seal a tier 6 rift', 'done banner')
eq(V.doneText(nil), '', 'no banner')
V.onGoals(st, nil)
eq(st.header, nil, 'reset')

-- the tracker wraps long goals instead of cutting them
local w, n = V.wrapLine('Defeat a boss of the Ashen Sepulchre  1/3', 28)
eq(w, 'Defeat a boss of the Ashen\nSepulchre 1/3', 'wrapped at a space')
eq(n, 2, 'two lines')
eq(select(2, V.wrapLine('Slay an Omen guardian', 28)), 1, 'short goal: one line')
eq((V.wrapLine('', 28)), '', 'empty text')
eq(select(2, V.wrapLine('', 28)), 1, 'empty text still one line')
eq((V.wrapLine('Averyveryverylongwordwithoutspaces x', 10)), 'Averyveryverylongwordwithoutspaces\nx', 'a long word on its own line')

-- the ascension section (server ascension_tracker.lua)
V.onAscension(st, { rows = {
  { key = 'calling', title = 'Hear the Calling', progress = 1, target = 1, state = 'done' },
  { key = 'proof', title = 'Slay rare beasts', progress = 4, target = 10, state = 'open' },
  { key = 'trial', title = 'Win the Trial', progress = 0, target = 1, state = 'open' }, 'junk' } })
eq(#st.ascension, 3, 'ascension rows')
local at, ap, ac = V.ascensionLine(st.ascension[1])
eq(at, 'Hear the Calling  Done', 'done row'); eq(ap, 100, 'done percent'); eq(ac, V.STATE_COLOR.done, 'done colour')
at, ap, ac = V.ascensionLine(st.ascension[2])
eq(at, 'Slay rare beasts  4/10', 'count'); eq(ap, 40, 'percent'); eq(ac, V.STATE_COLOR.open, 'open colour')
eq((V.ascensionLine(st.ascension[3])), 'Win the Trial', 'single step: no count')
eq((V.ascensionLine({ title = 'x', target = 5, progress = 99 })), 'x  Done', 'full is done')
V.onAscension(st, { rows = {} })
eq(#st.ascension, 0, 'no rows hides')
V.onAscension(st, nil)
eq(#st.ascension, 0, 'nil payload')
eq(#V.new().ascension, 0, 'new state')

-- the spell quest section (server spellquest_tracker.lua): same rows as the ascension section
V.onSpellQuest(st, { rows = {
  { key = 'kills', title = 'Slay monsters of level 500 or higher', progress = 100, target = 400, state = 'open' }, 'junk' } })
eq(#st.spellquest, 1, 'spellquest rows')
local qt, qp = V.ascensionLine(st.spellquest[1])
eq(qt, 'Slay monsters of level 500 or higher  100/400', 'spellquest count'); eq(qp, 25, 'spellquest percent')
V.onSpellQuest(st, { rows = {} })
eq(#st.spellquest, 0, 'spellquest: no rows hides')
V.onSpellQuest(st, nil)
eq(#st.spellquest, 0, 'spellquest: nil payload')
eq(#V.new().spellquest, 0, 'new state has the section')

-- the first head's colour is the one of its section
eq(V.headColor({ welcome = { 1 }, tracker = { 1 }, ascension = {}, spellquest = {} })[1], 'accent', 'main quest head')
eq(V.headColor({ welcome = {}, tracker = { 1 }, ascension = { 1 }, spellquest = {} })[1], 'warning', 'goals head')
eq(V.headColor({ welcome = {}, tracker = {}, ascension = { 1 }, spellquest = { 1 } })[1], 'success', 'ascension head')
eq(V.headColor({ welcome = {}, tracker = {}, ascension = {}, spellquest = { 1 } })[1], 'info', 'spell quest head')

-- tracker anchors: same result for the same panels, with and without left side panels
local a = V.trackerAnchors(true)
eq(a[1][2], 'gameLeftPanels', 'anchored to the left panels'); eq(a[1][3], 'right', 'their right edge')
eq(a[2][2], 'gameMapPanel', 'centred on the map')
a = V.trackerAnchors(false)
eq(a[1][2], 'gameMapPanel', 'no left panels: map'); eq(a[1][3], 'left', 'map left edge')

-- UI audit 2026-12-16: docked under the minimap when it floats over the map and there is room
do
  local map = { x = 0, y = 0, width = 1280, height = 720 }
  local x, y = V.trackerDock(map, { x = 1100, y = 0, width = 180, height = 137 }, 220, 120, 8, 600)
  eq(x, 1060, 'right aligned with the minimap'); eq(y, 145, 'under it with the gap')
  eq(V.trackerDock(map, { x = 1290, y = 0, width = 180, height = 137 }, 220, 120, 8, 600), nil, 'minimap in a side panel: not docked')
  eq(V.trackerDock(map, { x = 1100, y = 0, width = 180, height = 137 }, 220, 500, 8, 600), nil, 'too tall for the room under it')
  eq(V.trackerDock(map, nil, 220, 120, 8, 600), nil, 'no minimap')
  eq(V.trackerDock(map, { x = 1100, y = 0, width = 0, height = 0 }, 220, 120, 8, 600), nil, 'a closed minimap')
  -- UI tour 2026-12-22: Party List stood on the tracker (1280 x 720: minimap to 229, party 233 to 289; 960 x 540 too)
  local mm = { x = 1012, y = 8, width = 260, height = 221 }
  local party = { x = 1102, y = 233, width = 174, height = 56 }
  local vip = { x = 1102, y = 293, width = 174, height = 100 }
  local _, y3 = V.trackerDock(map, mm, 220, 200, 8, 600, {})
  eq(y3, 237, 'nothing open: under the minimap')
  _, y3 = V.trackerDock(map, mm, 220, 200, 8, 600, { party })
  eq(y3, 297, 'under the party list')
  _, y3 = V.trackerDock(map, mm, 220, 190, 8, 600, { vip, party })
  eq(y3, 401, 'under both, whatever their order')
  eq(V.trackerDock(map, mm, 220, 250, 8, 600, { party, vip }), nil, 'no room under them: the left edge')
  _, y3 = V.trackerDock(map, mm, 220, 200, 8, 600, { { x = 700, y = 233, width = 174, height = 300 } })
  eq(y3, 237, 'a window beside the column is not in the way')
  _, y3 = V.trackerDock(map, mm, 220, 200, 8, 600, { { x = 1102, y = 233, width = 0, height = 0 } })
  eq(y3, 237, 'a window with no size is not in the way')
  local small = { x = 0, y = 0, width = 960, height = 540 }
  local sm = { x = 692, y = 8, width = 260, height = 221 }
  _, y3 = V.trackerDock(small, sm, 220, 110, 8, 420, { { x = 782, y = 233, width = 174, height = 56 } })
  eq(y3, 297, '960 x 540: under the party list, above the hotbar')
  local x2 = V.trackerDock(map, { x = 10, y = 0, width = 100, height = 100 }, 220, 120, 8, 600)
  eq(x2, 0, 'never left of the map')
  eq(V.hideForChat(true, true), true, 'phone with the chat open: hidden')
  eq(V.hideForChat(true, false), false, 'phone, chat closed: shown')
  eq(V.hideForChat(false, true), false, 'desktop: shown')
end

-- V38: a tall tracker stays under the character plate and buff bar
eq(V.trackerTopMargin(-80, 720, 200, 150), nil, 'short tracker: centred')
eq(V.trackerTopMargin(-80, 720, 440, 150), 230, 'tall tracker: top under the plate')
eq(V.trackerTopMargin(0, 600, 600, nil), nil, 'no plate: centred')
eq(V.trackerTopMargin(0, 600, 300, 150), nil, 'top exactly on the line: centred')

-- F46: the tracker's bottom stays above the chat; between the plate and the chat it gets what fits
do
  local top, over = V.trackerPlace(-80, 720, 200, 150, 600)
  eq(top, nil, 'short tracker: centred'); eq(over, 0, 'fits')
  top, over = V.trackerPlace(0, 720, 440, 150, 500)
  eq(top, 150, 'tall tracker: under the plate'); eq(over, 90, 'lacks 90 px above the chat')
  top, over = V.trackerPlace(0, 720, 300, 100, 480)
  eq(top, 180, 'centred bottom over the chat: lifted to end on it'); eq(over, 0, 'then it fits')
  eq(top + 300 <= 480, true, 'bottom above the chat top')
  top, over = V.trackerPlace(0, 720, 452, nil, 500)
  eq(top, 48, 'no plate: lifted above the chat'); eq(over, 0, 'fits without a plate')
  top, over = V.trackerPlace(0, 720, 800, nil, 700)
  eq(top, -100, 'taller than the room without a plate: ends on the chat'); eq(over, 0, 'no plate to keep')
  top, over = V.trackerPlace(0, 720, 440, 150, nil)
  eq(top, 150, 'no chat: the V38 rule'); eq(over, 0, 'nothing under it')
  top, over = V.trackerPlace(-80, 720, 440, 150, nil)
  eq(top, V.trackerTopMargin(-80, 720, 440, 150), 'same as trackerTopMargin without a chat')
  eq(V.fewerRows(8), 7, 'a row fewer'); eq(V.fewerRows(1), nil, 'one row stays'); eq(V.fewerRows(nil), nil, 'nothing shown')
end

-- phone: row budget, clamp, saved position, drag threshold
local sh, hid = V.budget({ 5, 2, 1 }, 3)
eq(sh[1], 3, 'budget: goals first'); eq(sh[2], 0, 'budget: none left'); eq(sh[3], 0, 'budget: none left 2'); eq(hid, 5, 'budget: hidden')
sh, hid = V.budget({ 1, 2, 1 }, 3)
eq(sh[1], 1, 'budget 1'); eq(sh[2], 2, 'budget 2'); eq(sh[3], 0, 'budget 3'); eq(hid, 1, 'budget: one hidden')
sh, hid = V.budget({ 5, 2 }, nil)
eq(sh[1], 5, 'no max: all'); eq(hid, 0, 'no max: nothing hidden')
eq(V.hiddenLine(0), '', 'no +N line'); eq(V.hiddenLine(4), '+4 more', '+N line')
local cx, cy = V.clampPosition(-30, 900, 150, 100, 1000, 461)
eq(cx, 0, 'clamp left'); eq(cy, 361, 'clamp bottom')
cx, cy = V.clampPosition(990, -5, 150, 100, 1000, 461)
eq(cx, 850, 'clamp right'); eq(cy, 0, 'clamp top')
cx, cy = V.clampPosition(10, 10, 2000, 900, 1000, 461)
eq(cx, 0, 'bigger than the screen: x'); eq(cy, 0, 'bigger than the screen: y')
cx, cy = V.clampPosition(120.7, 40, 150, 100, 1000, 461)
eq(cx, 120, 'inside stays'); eq(cy, 40, 'inside stays y')
local px, py = V.savedPosition({ Jokr = { x = 12, y = 34 } }, 'Jokr')
eq(px, 12, 'saved x'); eq(py, 34, 'saved y')
eq(V.savedPosition({ Jokr = { x = 1 } }, 'Jokr'), nil, 'half a position'); eq(V.savedPosition(nil, 'a'), nil, 'no node')
eq(V.savedPosition({}, 'Other'), nil, 'other character')
eq(V.isDrag(2, 3), false, 'small move is a click'); eq(V.isDrag(0, -6), true, 'big move is a drag')

-- the main quest rows (server mainquest.lua, O551; they replaced the welcome path): one row, the step count in the head
local w = V.new()
eq(#w.welcome, 0, 'no welcome rows at first')
V.onWelcome(w, { title = 'Welcome Path', step = 2, count = 7,
  rows = { { key = 'kills', title = 'Slay 20 monsters', progress = 5, target = 20, state = 'open', hint = 'The hunts.',
    where = { k = 'hunts', pos = { x = 1, y = 2, z = 7 }, label = 'Rats' } }, 'junk' } })
eq(#w.welcome, 1, 'one welcome row, junk dropped')
eq(V.welcomeTitle(w), 'Main Quest 2/7', 'main quest head')
eq(V.welcomeTitle(w, true), 'Main Quest (2/7) +', 'folded main quest head')
local wt, wp = V.ascensionLine(w.welcome[1])
eq(wt, 'Slay 20 monsters  5/20', 'welcome row text'); eq(wp, 25, 'welcome row bar')
eq(V.action(w.welcome[1].where).map.x, 1, 'the row marks the hunt on the map')
-- a resistance step shows its weakest group after the line
local rl = V.welcomeLine({ key = 'res1b', title = 'Prepare', progress = 2, target = 4, state = 'open', detail = 'earth 8/30' })
eq(rl, 'Prepare  2/4  (earth 8/30)', 'the resistance row names the weakest group')
eq(V.welcomeLine(w.welcome[1]), 'Slay 20 monsters  5/20', 'no detail: the plain line')
-- the chapter name rides on the welcome message
V.onWelcome(w, { step = 3, count = 103, chapterName = 'Cinder-Born', rows = { { key = 'a', title = 'x', progress = 0, target = 1 } } })
eq(w.welcomeChapter, 'Cinder-Born', 'the chapter name')
eq(w.welcomeNoSkip, false, 'the main quest keeps its skip line')
-- the campaign's act quest (server campaign_core.lua K.trackerView, owner 2026-12-15): no skip line, the band as hint
V.onWelcome(w, { step = 2, count = 27, noSkip = true, rows = { { key = 'campaign_ato1_2', title = 'Slay monsters in Campos de Varn',
  progress = 3, target = 30, state = 'open', hint = 'Campos de Varn: recommended level 15 to 35' } } })
eq(w.welcomeNoSkip, true, 'the campaign act quest has no skip line')
eq(V.welcomeLine(w.welcome[1]), 'Slay monsters in Campos de Varn  3/30', 'the act quest row')
V.onWelcome(w, { rows = {} })
eq(#w.welcome, 0, 'no rows hide the section'); eq(w.welcomeStep, 0, 'step reset')
V.onWelcome(w, nil)
eq(#w.welcome, 0, 'a bad message hides it too')
sh, hid = V.budget({ 1, 3, 0, 0 }, 3)
eq(sh[1], 1, 'budget: the welcome step first'); eq(sh[2], 2, 'budget: then two goals'); eq(hid, 1, 'budget: one goal hidden')

-- the whole quest for the chapter window (server mainquest.lua `mq`)
local mqs = V.new()
V.onMQ(mqs, { state = 0, step = 3, count = 5,
  chapters = { { n = 1, name = 'Cinder-Born', intro = 'a', from = 8, to = 14, done = 2, total = 3 },
    { n = 2, name = 'The Oath of the Forge', intro = 'b', from = 15, to = 29, done = 0, total = 2 },
    { n = 8, name = 'Beyond the Oath', intro = 'c', from = 501, to = 2000, done = 0, total = 0 } },
  steps = { { i = 1, key = 'a', ch = 1, level = 8, title = 'Meet Ysolde', hint = 'h', state = 'done' },
    { i = 2, key = 'b', ch = 1, level = 8, title = 'Cast a spell', hint = 'h', state = 'done' },
    { i = 3, key = 'c', ch = 1, level = 8, title = 'Slay 12 Trolls', hint = 'h', state = 'open' },
    { i = 4, key = 'd', ch = 2, level = 15, title = 'Save a loadout', hint = 'h', state = 'todo' },
    { i = 5, key = 'e', ch = 2, level = 20, title = 'Use an orb', hint = 'h', state = 'todo' } },
  epilogue = { { key = 'raid', level = 800, title = 'Raid', text = 't' } } })
eq(#mqs.mq.chapters, 3, 'three chapters'); eq(#mqs.mq.steps, 5, 'five steps'); eq(#mqs.mq.epilogue, 1, 'one epilogue card')
eq(V.mqChapter(mqs.mq), 1, 'the window opens on the chapter of the open step')
eq(#V.mqSteps(mqs.mq, 2), 2, 'two steps in chapter 2')
eq(V.mqChapterLine(mqs.mq.chapters[1]), 'Cinder-Born  2/3', 'chapter line'); eq(V.mqChapterLine(mqs.mq.chapters[3]), 'Beyond the Oath', 'epilogue has no count')
eq(V.mqStepLine(mqs.mq.steps[1]), '[x] Meet Ysolde', 'a done step'); eq(V.mqStepLine(mqs.mq.steps[3]), '[>] Slay 12 Trolls  (level 8)', 'the open step')
eq(V.mqStepLine(mqs.mq.steps[5]), '[ ] Use an orb  (level 20)', 'a step to come')
-- O750: Chapter 8 has steps: its line counts them and the window opens on it when its step is open
eq(V.mqChapterLine({ n = 8, name = 'Beyond the Oath', done = 3, total = 17 }), 'Beyond the Oath  3/17', 'Chapter 8 with steps counts')
local late = V.new()
V.onMQ(late, { state = 0, step = 2, count = 2,
  chapters = { { n = 7, name = 'The Unsworn Warden', done = 1, total = 1 }, { n = 8, name = 'Beyond the Oath', done = 0, total = 1 } },
  steps = { { i = 1, key = 'boss', ch = 7, level = 500, title = 'Slay Vael', hint = 'h', state = 'done' },
    { i = 2, key = 'b_rank', ch = 8, level = 525, title = 'Raise a spell to rank 7', hint = 'h', state = 'open' } },
  epilogue = { { key = 'raid', level = 800, title = 'Raid', text = 't' } } })
eq(V.mqChapter(late.mq), 8, 'the window opens on Chapter 8'); eq(#V.mqSteps(late.mq, 8), 1, 'its step is listed')
-- the campaign as quest lines of the Quest Log (base patch 0263, owner 2026-12-18 "questline não aparece aqui")
do
  local lines = V.mqQuestLines(mqs.mq)
  eq(#lines, 3, 'one line a chapter with missions: chapter 8 holds the epilogue card')
  eq(#lines[3].missions, 1, 'chapter 8: no step, the epilogue card'); eq(lines[3].completed, false, '0/0 is not done')
  eq(lines[1].id, -1, 'a negative id: never a server quest'); eq(lines[1].name, 'Cinder-Born', 'the chapter name')
  eq(lines[1].completed, false, '2/3: not done'); eq(#lines[1].missions, 3, 'its steps are the missions')
  eq(lines[1].missions[1].completed, true, 'a done step'); eq(lines[1].missions[3].name, 'Slay 12 Trolls', 'the step title')
  eq(lines[1].missions[3].description, '(level 8)\nh', 'the level and the hint')
  eq(lines[1].missions[1].description, 'h', 'a done step: no level')
  local ll = V.mqQuestLines(late.mq)
  eq(ll[1].completed, true, '1/1: the chapter is done')
  eq(#ll[2].missions, 2, 'Chapter 8: its step and the epilogue card')
  eq(ll[2].missions[2].name, 'Raid (from level 800)', 'the epilogue card')
  eq(#V.mqQuestLines(nil), 0, 'no data yet: no line')
  -- a chapter without a number never takes the id of a numbered one (review 2026-12-18)
  local odd = V.mqQuestLines({ chapters = { { n = 1, name = 'A', done = 0, total = 1 }, { name = 'B', done = 0, total = 1 } },
    steps = { { ch = 1, title = 'x', state = 'open' }, { ch = 0, title = 'y', state = 'open' } }, epilogue = {} })
  eq(#odd, 2, 'both lines'); eq(odd[1].id, -1, 'chapter 1: -1'); eq(odd[2].id, -1002, 'no number: past every chapter')
end
-- the quest items of the open step (O553): the held count after the title
V.onMQ(mqs, { state = 0, step = 1, count = 2, chapters = {}, epilogue = {},
  steps = { { i = 1, key = 'tusks', ch = 1, level = 8, title = 'Collect 6 Troll Tusks', hint = 'h', state = 'open',
      item = { name = 'Troll Tusk', held = 4, target = 6 } },
    { i = 2, key = 'tusks_in', ch = 1, level = 8, title = 'Show Ysolde the tusks', hint = 'h', state = 'todo',
      item = { name = 'Troll Tusk', held = 4, target = 6 } } } })
eq(mqs.mq.steps[1].item.held, 4, 'the item reaches the window data')
eq(V.mqStepLine(mqs.mq.steps[1]), '[>] Collect 6 Troll Tusks  (4/6 held)  (level 8)', 'the open step shows what is held')
eq(V.mqStepLine(mqs.mq.steps[2]), '[ ] Show Ysolde the tusks  (level 8)', 'a step to come shows no count')
eq(V.mqItemText({ state = 'open' }), nil, 'a step with no item has no count')
eq(mqs.mq.noGo, false, 'the main quest keeps Go and Skip chapter')
-- the campaign's page (server campaign_core.lua K.questState, owner 2026-12-15): no Go, no Skip; a band line, no level
V.onMQ(mqs, { state = 0, noGo = true, step = 2, count = 2, chapters = { { n = 1, name = 'Cinder-Born', intro = 'Prologue', done = 1, total = 2 } },
  steps = { { i = 1, ch = 1, level = 0, title = 'Speak with Warden Ysolde', hint = 'Prologue: recommended level 1 to 15', state = 'done' },
    { i = 2, ch = 1, level = 0, title = 'Slay monsters in Brenmoor em chamas', hint = 'Brenmoor em chamas: recommended level 1 to 5', state = 'open' } } })
eq(mqs.mq.noGo, true, 'the campaign page has no Go and no Skip chapter')
eq(V.mqStepLine(mqs.mq.steps[2]), '[>] Slay monsters in Brenmoor em chamas', 'the band line replaces the level')
V.onMQ(mqs, nil)
eq(#mqs.mq.chapters, 0, 'a bad message empties it'); eq(V.mqChapter(nil), 1)
eq(mqs.mq.noGo, false, 'a bad message: Go and Skip back')

-- the tracker steps aside for the dungeon kill counter and the invasion HUD (V35)
local rows = { welcome = {}, tracker = { { key = 'a' } }, ascension = {}, spellquest = {} }
eq(V.trackerShown(rows, true, true, {}), true, 'tracker rows: shown')
eq(V.trackerShown(rows, true, true, { dungeon = true }), false, 'aside for the kill counter')
eq(V.trackerShown(rows, true, true, { invasion = true }), false, 'aside for the invasion HUD')
eq(V.trackerShown(rows, true, true, nil), true, 'no HUD asked')
eq(V.trackerShown(rows, false, true, {}), false, 'turned off')
eq(V.trackerShown(rows, true, false, {}), false, 'offline')
eq(V.trackerShown({ welcome = {}, tracker = {}, ascension = {}, spellquest = {} }, true, true, {}), false, 'nothing to show')
eq(V.trackerShown({ spellquest = { {} } }, true, true, {}), true, 'a spell quest row alone')

-- the title and why lines stop short of the ? left of the go button
eq(V.helpMargin(8, 22), 34, 'help margin desktop')
eq(V.helpMargin(8, 32), 44, 'help margin phone')
eq(V.helpMargin(8, 0), 8, 'no button width: the gap')
eq(V.helpMargin(nil, nil), 8, 'nothing known: the gap')

-- the Main Quest page draws kit glyphs instead of the text marks
eq(V.mqStepLine({ state = 'open', title = 'Slay 12 Trolls', level = 8 }, true), 'Slay 12 Trolls  (level 8)', 'no text mark')
eq(V.mqStepMark({ state = 'done' }).clip.y, 64, 'done: the checked box')
eq(V.mqStepMark({ state = 'done' }).source, '/images/chaos/kit/checkbox', 'done: the kit check box sheet')
eq(V.mqStepMark({ state = 'open' }).source, '/images/chaos/kit/chevron_side', 'open: the kit side chevron')
eq(V.mqStepMark({ state = 'open' }).clip.y, 16, 'open: the chevron pointing right')
eq(V.mqStepMark({}).clip.y, 0, 'to come: the empty box')
eq(V.mqStepMark(nil).clip.y, 0, 'nothing: the empty box')
for _, m in pairs(V.MQ_MARKS) do
  local f = io.open(dir .. '../../data' .. m.source .. '.png')
  eq(f ~= nil, true, 'the kit sheet exists: ' .. m.source)
  if f then f:close() end
end

-- the tracker is only text over the map (owner 2026-12-23): no card, bar or link; "Skip main quest" is on the title's menu
do
  local fh = assert(io.open(dir .. 'tracker.otui', 'r'))
  local ui = fh:read('*a'):gsub('//[^\n]*', ''); fh:close()
  for _, word in ipairs({ 'ChaosKit', 'ProgressBar', 'image%-', 'border', 'Skip main quest', 'Chapters and steps' }) do
    eq(ui:find(word), nil, 'tracker.otui has no ' .. word)
  end
  local _, fills = ui:gsub('background%-color', '')
  eq(fills, 1, 'only the bullet is filled')
  eq(ui:match('id: goalsTracker(.-)UILabel'):find('phantom: true', 1, true) ~= nil, true, 'clicks between the lines reach the map')
  fh = assert(io.open(dir .. 'goals.lua', 'r'))
  local src = fh:read('*a'); fh:close()
  eq(src:find("addOption(tr('Skip main quest'), function() send('welcomeSkip') end)", 1, true) ~= nil, true, 'the menu skips')
end

-- O1251, owner 2026-12-28: the side quests (the Archivist's tales in progress) have a section of the tracker
do
  local s = V.new()
  eq(#s.side, 0, 'no side quest at the start')
  V.onSide(s, { rows = { { key = 'a', title = 'Slay 40 monsters', progress = 3, target = 40, state = 'open' } } })
  eq(#s.side, 1, 'the side quests of the server')
  eq(V.trackerShown(s, true, true, {}), true, 'a side quest alone shows the tracker')
  eq(V.headColor(s)[1], 'accent.hover', 'the side quests head')
  eq((V.ascensionLine(s.side[1])):find('3/40', 1, true) ~= nil, true, 'the count of the step')
  s.tracker = { {}, {}, {} }
  s.welcome = { {} }
  eq(V.headColor(s)[1], 'accent', 'the main quest stays first')
  local take, hidden, total = V.sectionRows(s, nil)
  eq(take.welcome + take.side + take.tracker, 5, 'every row with room')
  eq(hidden, 0, 'nothing left out'); eq(total, 5, 'five shown')
  s.side = { {}, {}, {}, {}, {} }
  take, hidden, total = V.sectionRows(s, nil)
  eq(take.side, V.SIDE_MAX, 'many tales: the first ones')
  eq(hidden, 5 - V.SIDE_MAX, 'the rest counted'); eq(take.tracker, 3, 'the goals keep their rows')
  eq(total, 1 + V.SIDE_MAX + 3, 'the rows shown')
  take, hidden = V.sectionRows(s, 3)
  eq(take.welcome, 1, 'little room: the main quest'); eq(take.side >= 1, true, 'and a side quest')
  eq(take.welcome + take.side + take.tracker + hidden, 9, 'no row is lost')
  V.onSide(s, {})
  eq(#s.side, 0, 'no rows: hidden again')
  local function read(name)
    local f = assert(io.open('client/overlay/modules/game_goals/' .. name))
    local src = f:read('*a')
    f:close()
    return src
  end
  local lua, otui = read('goals.lua'), read('tracker.otui')
  eq(lua:find("msg.action == 'tales'", 1, true) ~= nil, true, 'goals.lua takes the message')
  eq(lua:find('addTrackerRow(tracker.sideRows', 1, true) ~= nil, true, 'and draws the rows')
  eq(otui:find('id: sideRows', 1, true) ~= nil and otui:find('id: sideTitle', 1, true) ~= nil, true, 'the section exists')
end

if fails > 0 then print('goalsview_test: ' .. fails .. ' failure(s)'); os.exit(1) end
print('goalsview_test: ' .. checks .. ' checks OK')
