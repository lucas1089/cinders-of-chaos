-- luajit guildstashview_test.lua && lua5.3 guildstashview_test.lua (CI runs every client/overlay/modules/*/*_test.lua)
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'guildstashview.lua')
local V = GuildStashView
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

local view = {
  guild = 'Ashen Wolves', active = true, owned = true, maxTabs = 8, freeTabs = 1, ownedTabs = 3, pinMax = 2, newLeft = 0,
  role = { rank = 3, edit = true, settings = true, buy = true, pin = true },
  items = {
    { id = 1, i = 2160, c = 3043, n = 'crystal coin', k = 100, t = 1, p = 1, g = 'other', w = 1 },
    { id = 2, i = 7618, c = 266, n = 'Poção de vida', k = 20, t = 1, p = 0, g = 'supplies', w = 1 },
    { id = 3, i = 7620, c = 268, n = 'mana potion', k = 50, t = 2, p = 1, g = 'supplies', w = 0 },
    { id = 4, i = 2400, c = 3280, n = 'Magic Sword', k = 1, t = 3, p = 1, g = 'weapons', w = 1 },
    { id = 5, i = 7618, c = 266, n = 'Poção de vida', k = 5, t = 2, p = 0, g = 'supplies', w = 1 },
    'junk', { id = 'x', k = -3 },
  },
  slots = { used = 94, total = 200 },
  tabs = { { n = 1, name = 'Supplies', count = 2, dep = 1 }, { n = 2, name = '', count = 2, dep = 0 }, { n = 3, name = 'Gear', count = 1, dep = 1 } },
  remaining = -1,
  settings = { viceEdit = false, newDays = 3 },
  defaults = { { rank = 1, view = true, deposit = true, withdraw = true, limit = 20 }, { rank = 2, view = true, deposit = true, withdraw = true, limit = -1 } },
  rules = { { who = 'rank', whoId = 1, scope = 'category', scopeId = 'weapons', tab = 0, view = true, deposit = true, withdraw = false, limit = -1 },
    { who = 'player', whoId = 77, scope = 'item', scopeId = 2400, tab = 3, view = true, deposit = false, withdraw = true, limit = 2 } },
  members = { { guid = 10, name = 'Leader', rank = 3 }, { guid = 55, name = 'Vice', rank = 2 }, { guid = 77, name = 'Nia', rank = 1 } },
  categories = { 'supplies', 'weapons', 'armor', 'other' },
}

local items = V.items(view)
eq(#items, 6, 'bad rows dropped, a table without fields kept as a cleaned row')
eq(items[6].k, 1, 'count at least 1')
eq(items[6].n, '?', 'no name')
eq(items[1].p, true, 'pinned flag')
eq(items[3].w, false, 'withdraw flag')
table.remove(items, 6)

-- category filter
local cats = V.categoryOptions(items, view.categories, 0)
eq(cats[1].text, 'All (5)', 'All count')
eq(cats[2].text, 'Supplies (3)', 'supplies count')
eq(cats[4].text, 'Armor (0)', 'empty category shows')
eq(cats[5].text, 'Other (1)', 'other')
local cats1 = V.categoryOptions(items, view.categories, 1)
eq(cats1[1].count, 2, 'All of tab 1')
local catsX = V.categoryOptions({ { g = 'gems', t = 1 } }, { 'supplies' }, 0)
eq(catsX[3].key, 'gems', 'a category the config list lacks is added')

-- search, filter, sort
local v = V.visible(items, { tab = 0, sort = 'name' })
eq(v[1].n, 'crystal coin', 'name A-Z first')
eq(v[#v].n, 'Poção de vida', 'name A-Z last (accent folded)')
v = V.visible(items, { text = 'pocao' })
eq(#v, 2, 'search without accents')
v = V.visible(items, { text = '  POÇÃO ' })
eq(#v, 2, 'search with accents, case and spaces')
v = V.visible(items, { tab = 2 })
eq(#v, 2, 'tab filter')
v = V.visible(items, { cat = 'supplies', show = 'take' })
eq(#v, 2, 'category and takeable')
v = V.visible(items, { show = 'pinned', sort = 'most' })
eq(#v, 3, 'pinned only')
eq(v[1].k, 100, 'most first')
v = V.visible(items, { sort = 'fewest' })
eq(v[1].k, 1, 'fewest first')
v = V.visible(items, { sort = 'newest' })
eq(v[1].id, 5, 'newest first')
v = V.visible(items, { sort = 'namedesc' })
eq(v[1].n, 'Poção de vida', 'name Z-A')
v = V.visible(items, { text = 'nothing like it' })
eq(#v, 0, 'no match')

-- pinned row
local p = V.pinned(items, view.pinMax)
eq(#p, 2, 'pinned capped')
eq(p[1].n, 'crystal coin', 'pinned by name')

-- texts
eq(V.title(view), 'Guild Stash - Ashen Wolves', 'title')
eq(V.title({}), 'Guild Stash', 'title no guild')
eq(V.tabTitle(view, 1, items), 'Tab 1: Supplies (2)', 'tab title named')
eq(V.tabTitle(view, 2, items), 'Tab 2 (2)', 'tab title unnamed')
eq(V.tabTitle(view, 0, items), 'All tabs (5)', 'all tabs title')
eq(V.slotsText(view.slots), 'Slots: 94 / 200', 'slots')
eq(V.slotsText(nil), 'Slots: 0 / 0', 'slots nil')
eq(V.remainingText(-1), 'Remaining daily withdrawals: Unlimited', 'unlimited')
eq(V.remainingText(7), 'Remaining daily withdrawals: 7', 'remaining')
eq(V.roleText(view.role), 'Guild leader: full access', 'leader')
eq(V.roleText({ rank = 2, edit = true }), 'Vice-leader: edits member rules', 'vice edit')
eq(V.roleText({ rank = 2 }), 'Vice-leader', 'vice')
eq(V.roleText(nil), 'Member', 'member')
eq(V.newText({ newLeft = 2 }), 'New member: you can take items in 2 day(s).', 'new member')
eq(V.newText(view), '', 'no wait')

-- tab buttons
local b = V.tabButtons(view)
eq(b[1].kind, 'all', 'All first')
eq(b[2].name, 'Supplies', 'named tab')
eq(b[3].name, 'Tab 2', 'unnamed tab')
eq(b[5].kind, 'buy', 'buy after the tabs')
eq(b[6].kind, 'locked', 'locked places')
eq(b[6].n, 5, 'first locked place is the tab after the one to buy')
eq(#b, 9, 'all, 3 tabs, buy, 4 locked (tabs 5 to 8)')
local closed = V.tabButtons({ tabs = { { n = 1 } }, ownedTabs = 2, maxTabs = 2, freeTabs = 1 })
eq(#closed, 2, 'a closed tab is not a button and no buy at the cap')
local full = V.tabButtons({ tabs = {}, ownedTabs = 8, maxTabs = 8 })
eq(#full, 1, 'all tabs bought: no buy, no locked')

-- item menu
local acts = V.itemActions(view, items[1])
eq(acts[1].key, 'take', 'take first')
eq(acts[2].key, 'unpin', 'unpin a pinned item')
eq(acts[3].key, 'move', 'move')
eq(acts[3].tab, 3, 'move only to a tab with deposit (tab 2 has none)')
eq(#acts, 3, 'menu size')
acts = V.itemActions({ active = true, role = { pin = false }, tabs = view.tabs }, items[3])
eq(#acts, 0, 'not takeable, no pin rights: no menu')
acts = V.itemActions({ active = false, role = { pin = true }, tabs = view.tabs }, items[1])
eq(#acts, 0, 'a locked stash: nothing')

-- the drop payload
local d = V.putData({ x = 65535, y = 64, z = 3 }, 3, 266, 2)
eq(d.pos.x, 65535, 'pos x')
eq(d.pos.stackpos, 3, 'stackpos')
eq(d.itemId, 266, 'client id')
eq(d.tab, 2, 'tab')
eq(V.putData(nil, nil, nil, 0).tab, 1, 'tab at least 1')

-- permissions
local rules = V.rules(view)
eq(#rules, 2, 'rules')
eq(V.whoText(rules[1], view.members), 'Rank: Member', 'who rank')
eq(V.whoText(rules[2], view.members), 'Player: Nia', 'who player')
eq(V.whoText({ who = 'player', whoId = 999 }, view.members), 'Player: #999', 'who unknown player')
eq(V.appliesText(rules[1], items), 'Category: Weapons', 'applies category')
eq(V.appliesText(rules[2], items), 'Item: Magic Sword', 'applies item')
eq(V.appliesText({ scope = 'item', scopeId = 9 }, items), 'Item: item 9', 'applies unknown item')
eq(V.appliesText({ scope = 'all' }, items), 'All items', 'applies all')
eq(V.accessText(rules[1], view), 'All tabs', 'access all')
eq(V.accessText(rules[2], view), 'Gear', 'access tab name')
eq(V.accessText({ tab = 2 }, view), 'Tab 2', 'access unnamed tab')
eq(V.limitText(-1), 'Unlimited', 'limit unlimited')
eq(V.limitText(20), '20', 'limit')
eq(V.parseLimit('', 1000), -1, 'empty is unlimited')
eq(V.parseLimit('Ilimitado', 1000), -1, 'pt-BR unlimited')
eq(V.parseLimit(' 15 ', 1000), 15, 'number')
eq(V.parseLimit('5000', 1000), 1000, 'capped')
eq(V.parseLimit('1.5', 1000), nil, 'not a whole number')
eq(V.parseLimit('-3', 1000), nil, 'negative')
eq(V.parseDays('', 30), 0, 'empty newDays is 0')
eq(V.parseDays(' 7 ', 30), 7, 'newDays whole number')
eq(V.parseDays('90', 30), 30, 'newDays capped')
eq(V.parseDays('-2', 30), nil, 'newDays negative')
eq(V.parseDays('abc', 30), nil, 'newDays non-number')
local rows = V.permRows(view, rules)
eq(#rows, 4, 'defaults then rules')
eq(rows[1].default, true, 'default row')
eq(V.whoText(rows[2], view.members), 'Default: Vice-leader', 'default who')
eq(rows[3].index, 1, 'rule index')
local wo = V.whoOptions('player', view.members)
eq(#wo, 2, 'no leader among the player choices')
eq(wo[2].text, 'Player: Nia', 'player choice')
eq(#V.whoOptions('rank'), 2, 'two ranks')
local vwo = V.whoOptions('player', view.members, 2)
eq(#vwo, 1, 'vice-leader sees only rank 1 members')
eq(vwo[1].whoId, 77, 'vice-leader player target is member')
local vrk = V.whoOptions('rank', view.members, 2)
eq(#vrk, 1, 'vice-leader sees only rank 1 choice')
eq(vrk[1].whoId, 1, 'vice-leader rank target is rank 1')
local so = V.scopeOptions(view.categories, items)
eq(so[1].scope, 'all', 'scope all first')
eq(so[2].text, 'Category: Supplies', 'scope category')
eq(#so, 1 + 4 + 4, 'all, 4 categories, 4 item kinds (the potion once)')
eq(so[6].text, 'Item: crystal coin', 'items by name')
local ao = V.accessOptions(view)
eq(#ao, 4, 'all tabs and 3 tabs')
eq(ao[3].text, 'Tab 2', 'access choice')
local nr = V.newRule('player', 77)
eq(nr.who .. nr.whoId .. nr.scope .. nr.tab .. tostring(nr.withdraw), 'player77all0false', 'new rule')

-- who may edit which rule
eq(V.canEditRule(view, rules[2]), true, 'leader edits a rule')
local vice = { role = { rank = 2, edit = true }, members = view.members }
eq(V.canEditRule(vice, rules[1]), true, 'vice edits a member rank rule')
eq(V.canEditRule(vice, { who = 'rank', whoId = 2 }), false, 'vice not the vice rank rule')
eq(V.canEditRule(vice, rules[2]), true, 'vice edits a member player rule')
eq(V.canEditRule(vice, { who = 'player', whoId = 55 }), false, 'vice not a vice player rule')
eq(V.canEditRule({ role = { rank = 2 } }, rules[1]), false, 'no edit right')

-- the save payload
local pay, err = V.permsPayload(rules, { viceEdit = true, newDays = '4' }, 60)
eq(err, nil, 'payload ok')
eq(#pay.rules, 2, 'payload rules')
eq(pay.settings.newDays, 4, 'new days')
eq(pay.settings.viceEdit, true, 'vice edit')
local dup = { rules[1], rules[1] }
pay, err = V.permsPayload(dup, {}, 60)
eq(pay, nil, 'duplicate refused')
eq(err, 'Two rules name the same who, items and tab.', 'duplicate reason')
pay, err = V.permsPayload(rules, {}, 1)
eq(err, 'At most 1 stash rules.', 'too many')

-- misc
eq(V.fold('ÁÇÃO Ü'), 'acao u', 'fold')
eq(V.catName('nope'), 'Other', 'unknown category')
eq(#V.list('x'), 0, 'list of a string')

if fails > 0 then
  print('guildstashview_test: ' .. fails .. ' of ' .. checks .. ' checks failed')
  os.exit(1)
end
print('guildstashview_test: ' .. checks .. ' checks passed')
