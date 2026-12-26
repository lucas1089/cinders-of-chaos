-- luajit referralview_test.lua (CI runs every client *_test.lua)
dofile((arg and arg[0] and arg[0]:match('^(.*[/\\])') or '') .. 'referralview.lua')
local V = ReferralView
local n = 0
local function eq(a, b, m) n = n + 1 if a ~= b then error((m or '') .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b), 2) end end

eq(V.leftText(6 * 86400 + 5), '6 days left', 'days')
eq(V.leftText(86400), '1 day left', 'one day')
eq(V.leftText(7200), '2 hours left', 'hours')
eq(V.leftText(60), '1 hour left', 'under an hour rounds up')
eq(V.leftText(0), '', 'nothing left')

local code, under = V.code(nil)
eq(code, 'Loading...', 'no data yet')
code, under = V.code({ enabled = true, code = 'ABCD-EFGH', shareUrl = '' })
eq(code, 'ABCD-EFGH', 'code') eq(under:find('website', 1, true) ~= nil, true, 'how to share')
code, under = V.code({ enabled = true, code = 'ABCD-EFGH', shareUrl = 'https://x/register.php?ref=ABCDEFGH' })
eq(under:find('ref=ABCDEFGH', 1, true) ~= nil, true, 'share link')
code, under = V.code({ enabled = true, code = '', codeNote = 'Reach level 20 ...' })
eq(code, '-', 'no code') eq(under, 'Reach level 20 ...', 'why')
code = V.code({ enabled = false })
eq(code, '-', 'off')

local s = { enabled = true, gift = '50 health potions, 50 mana potions', giftTitle = 'Kindled',
  milestones = { { level = 50, reward = 'the title Torchbearer and 25 Chaos Coins' }, { level = 150, reward = '50 Chaos Coins' } } }
local r = V.rewardsText(s)
eq(r:find('Kindled', 1, true) ~= nil, true, 'gift title')
eq(r:find('level 50: the title Torchbearer', 1, true) ~= nil, true, 'milestone 50')
eq(r:find('level 150: 50 Chaos Coins', 1, true) ~= nil, true, 'milestone 150')
eq(r:find('friends at level', 1, true), nil, 'no tiers sent: no tier line')
s.tiers = { { count = 3, reward = 'the title Flamecaller and 50 Chaos Coins', reached = true }, { count = 5, reward = 'the title Hearthwarden' } }
s.qualifyLevel, s.qualified = 150, 3
r = V.rewardsText(s)
eq(r:find('friends at level 150 (3 so far)', 1, true) ~= nil, true, 'tier line')
eq(r:find('3 friends: the title Flamecaller and 50 Chaos Coins (yours)', 1, true) ~= nil, true, 'tier 3 reached')
eq(r:find('5 friends: the title Hearthwarden;', 1, true) ~= nil or r:find('5 friends: the title Hearthwarden.', 1, true) ~= nil, true, 'tier 5 open')

local text, box = V.entry({ canEnter = true, enterLeft = 3 * 86400 })
eq(box, true, 'code box') eq(text:find('3 days left', 1, true) ~= nil, true, 'time left')
text, box = V.entry({ canEnter = true, enterLeft = 3600, rejected = 'same connection.' })
eq(text:find('not accepted', 1, true) ~= nil, true, 'rejected shown') eq(box, true, 'may try again')
text, box = V.entry({ referrer = 'Old Friend', linkStatus = 'active', giftGiven = true })
eq(box, false, 'linked: no box') eq(text:find('Old Friend', 1, true) ~= nil, true, 'referrer') eq(text:find('was given', 1, true) ~= nil, true, 'gift')
text, box = V.entry({ canEnter = false, enterNote = 'Referral codes can only be entered in the first 7 days of a new account.' })
eq(box, false, 'old account') eq(text:find('7 days', 1, true) ~= nil, true, 'why')

local rows = V.friendRows({ friends = { { name = 'Ash', level = 77, linkedAt = os.time(), steps = { { level = 50, state = 'paid' }, { level = 150, state = 'open' } } },
  { name = 'Cinder', level = 160, linkedAt = 0, steps = { { level = 50, state = 'void' }, { level = 150, state = 'due' } } } } })
eq(#rows, 2, 'two friends')
eq(rows[1].steps[1].text, 'Lv 50: rewarded', 'paid step') eq(rows[1].steps[2].text, 'Lv 150: -', 'open step')
eq(rows[2].steps[1].text, 'Lv 50: no reward', 'void step') eq(rows[2].steps[2].text, 'Lv 150: waiting', 'due step')
eq(rows[1].sub:find('Level 77', 1, true) ~= nil, true, 'level')
eq(V.friendsHeader({ friends = { {}, {} } }), 'Referred friends (2)', 'header count')
eq(V.emptyText({ friends = {} }), 'Nobody has joined with your code yet.', 'empty')
eq(V.monthText({ linksThisMonth = 2, monthlyLinks = 10, paidThisMonth = 1, monthlyRewards = 10, coinsEarned = 25 }):find('2 / 10 new friends', 1, true) ~= nil, true, 'month')

-- ---------------------------------------------------------------- the module on a permissive fake engine: a long answer comes in
-- parts, so the window must listen with the base client's joining listener, whose handler gets the decoded table
do
  local widget
  local methods = {
    setText = function(w, t) w.text = tostring(t) end, getText = function(w) return w.text end,
    show = function(w) w.shown = true end, hide = function(w) w.shown = false end, setVisible = function(w, v) w.shown = v and true or false end,
    isVisible = function(w) return w.shown end, getChildren = function(w) return w.kids end, getChildCount = function(w) return #w.kids end,
    destroyChildren = function(w) w.kids = {} end, getChildById = function(w, id) return w[id] end,
    recursiveGetChildById = function(w, id) return w[id] end, getWidth = function() return 400 end, getHeight = function() return 300 end,
    getTextSize = function() return { width = 100, height = 14 } end, isDestroyed = function() return false end,
  }
  local mt = { __index = function(w, k)
    if methods[k] then return methods[k] end
    if k:find('^on%u') then return nil end
    if k:find('^get') then return function() return 0 end end
    for _, verb in ipairs({ 'set', 'is', 'add', 'remove', 'clear', 'raise', 'focus', 'destroy', 'fill', 'update', 'break' }) do
      if k:find('^' .. verb) then return function() return nil end end
    end
    local c = widget(w)
    rawset(w, k, c)
    return c
  end }
  function widget() return setmetatable({ text = '', shown = true, kids = {} }, mt) end
  local plain, joined, window = {}, {}, nil
  rootWidget = widget()
  g_ui = { importStyle = function() end, displayUI = function() window = widget() return window end,
    createWidget = function(style, parent)
      local w = widget()
      if style == 'ReferralWindow' then window = w end
      if parent then parent.kids[#parent.kids + 1] = w end
      return w
    end }
  g_logger = { warning = function(t) print('FAIL logged: ' .. t) end, error = function(t) print('FAIL logged: ' .. t) end }
  g_settings = { getNode = function() return {} end, setNode = function() end, getString = function() return '' end, set = function() end }
  g_clock = { seconds = function() return 100 end, millis = function() return 100000 end }
  g_game = { isOnline = function() return false end, getProtocolGame = function() return nil end, getLocalPlayer = function() return nil end,
    getCharacterName = function() return 'Ann' end }
  function connect() end
  function disconnect() end
  function scheduleEvent() return {} end
  function addEvent() return {} end
  function removeEvent() end
  function tr(s, ...) return select('#', ...) > 0 and string.format(s, ...) or s end
  modules = {}
  ProtocolGame = {
    registerExtendedOpcode = function(op, fn) plain[op] = fn end, unregisterExtendedOpcode = function(op) plain[op] = nil end,
    registerExtendedJSONOpcode = function(op, fn) joined[op] = fn end, unregisterExtendedJSONOpcode = function(op) joined[op] = nil end,
  }
  local here = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
  local env = dofile(here .. '../../../tools/sandbox_load.lua').load(here, 'game_referral')
  env.init()
  eq(plain[220], nil, 'not the listener that gets the raw parts')
  eq(type(joined[220]), 'function', 'the joining listener')
  local friends = {}
  for i = 1, 60 do friends[i] = { name = 'Friend ' .. i, level = i, linkedAt = 0, steps = {} } end
  joined[220](nil, 220, { action = 'status', data = { open = true, code = 'ABCDEFGH', friends = friends } })
  eq(window:isVisible(), true, 'sixty friends: the window opens')
  eq(#window.friends.kids, 60, 'and lists them all')
  env.terminate()
  eq(joined[220], nil, 'released')
end

print('referralview_test: ' .. n .. ' checks passed')
