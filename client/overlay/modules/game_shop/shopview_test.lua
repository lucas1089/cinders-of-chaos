-- luajit shopview_test.lua && lua5.3 shopview_test.lua
-- The store's new layout (shopview.lua, O556): the rail, the chips of a group, the home page pick, the card states,
-- the details plan and the filter of the search results.
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'shoptree.lua')
dofile(dir .. 'shopview.lua')
local V = ShopView
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

local cats = {
  { name = 'Starter', size = 3 },
  { name = 'This week', size = 5, endsIn = 3600 },
  { name = 'Bundles', size = 6 },
  { name = 'Premium Time', size = 3, parent = 'Premium & Services' },
  { name = 'Services', size = 5, parent = 'Premium & Services' },
  { name = 'Potions', size = 4, parent = 'Consumables' },
  { name = 'Outfits', size = 56, parent = 'Cosmetics' },
  { name = 'Wings', size = 21, parent = 'Cosmetics' },
  { name = 'Outfit Shaders', size = 14, parent = 'Cosmetics' },
  { name = 'Crafting', size = 3 },
}
local groups = { { name = 'Premium & Services', size = 8 }, { name = 'Consumables', size = 4 } }
local nodes = ShopTree.build(cats, groups)

-- the rail: one entry per top node, Home first
local rail = V.rail(nodes, true)
eq(#rail, 8, 'rail: Home, Starter, This week, Bundles, 3 parents, Crafting')
eq(rail[1].key, 'home', 'Home first')
eq(rail[2].key, 'c:1', 'a top category keeps its index')
eq(rail[3].endsIn, 3600, 'the weekly entry carries its timer')
eq(rail[5].kind .. ':' .. rail[5].name, 'group:Premium & Services', 'a parent is one entry')
eq(rail[7].size, 91, 'a parent without a size: the sum of its subcategories')
eq(#V.rail(nodes, false), 7, 'no Home entry without a home page')
eq(V.entry(rail, 'g:Cosmetics').name, 'Cosmetics', 'entry by key')
eq(V.entry(rail, 'zzz'), nil, 'unknown key')
eq(V.railKeyOf(nodes, 8), 'g:Cosmetics', 'the rail key of a subcategory is its parent')
eq(V.railKeyOf(nodes, 2), 'c:2', 'of a top category itself')
eq(V.railKeyOf(nodes, 99), nil, 'unknown category')
-- what an entry opens
eq(V.indexFor(nodes, V.entry(rail, 'c:10')), 10, 'a leaf opens itself')
eq(V.indexFor(nodes, V.entry(rail, 'g:Cosmetics')), 7, 'a parent opens its first subcategory')
eq(V.indexFor(nodes, V.entry(rail, 'g:Cosmetics'), 8), 8, 'or the one already shown inside it')
eq(V.indexFor(nodes, V.entry(rail, 'g:Cosmetics'), 2), 7, 'a category outside it does not count')
eq(V.indexFor(nodes, nil), nil, 'no entry')
eq(V.indexFor(nodes, V.entry(rail, 'home')), nil, 'Home opens no category')

-- chips: the subcategories of a group, the count in the text when it fits
local chips = V.chips(nodes, 'Cosmetics', 19)
eq(#chips, 3, 'three chips')
eq(chips[2].index, 8, 'a chip keeps the server index')
eq(chips[2].text, 'Wings (21)', 'name and count')
eq(chips[3].text, 'Outfit Shaders (14)', 'fits in 19')
eq(V.chips(nodes, 'Cosmetics', 12)[3].text, 'Outfit Sh...', 'does not fit: the name alone, clipped')
eq(#V.chips(nodes, 'Crafting', 19), 0, 'a top category has no chips')
eq(V.chipText('Wings', nil, 19), 'Wings', 'no count without size')
eq(V.chipText('Wings', 21, nil), 'Wings (21)', 'no limit')

-- clip: never longer than max, never inside a UTF-8 sequence
eq(V.clip('Frostborn Set', 20), 'Frostborn Set', 'fits')
eq(V.clip('Wings of the Eternal Flame', 12), 'Wings of...', 'clipped with dots')
eq(#V.clip('Wings of the Eternal Flame', 12) <= 12, true, 'not longer than max')
eq(V.clip('Po\xC3\xA7\xC3\xB5es de Mana Grandes', 5), 'Po...', 'the cut backs off a half sequence')
eq(V.clip('abcdef', 3), 'abc', 'max 3 or less: no dots')
eq(V.clip(nil, 5), '', 'nil')

-- the home page: weekly first, then the starter packs, then the bundles
local home = V.homeSections(nodes)
eq(#home, 3, 'three sections')
eq(home[1].key .. home[1].index, 'weekly2', 'the weekly strip on top')
eq(home[1].endsIn, 3600, 'with its timer')
eq(home[2].key .. home[2].index, 'starter1', 'starter packs')
eq(home[3].key .. home[3].index, 'bundles3', 'bundles')
eq(home[3].size, 6, 'the count')
-- no starter pack for sale, no rotation: what is there
local home2 = V.homeSections(ShopTree.build({ { name = 'Bundles', size = 2 }, { name = 'Wings', parent = 'Cosmetics', size = 3 } }, nil))
eq(#home2, 1, 'only the bundles')
eq(#V.homeSections(ShopTree.build({ { name = 'Wings' } }, nil)), 0, 'an old server: no home page')
eq(#V.homeSections(nil), 0, 'nil')
-- a subcategory called Bundles is no top category
eq(#V.homeSections(ShopTree.build({ { name = 'Bundles', parent = 'Cosmetics' } }, nil)), 0, 'inside a parent does not count')
-- the limit per section and the pick
eq(V.homeLimit('weekly', 3), 6, 'weekly: two rows')
eq(V.homeLimit('bundles', 3), 3, 'bundles: one row')
eq(V.homeLimit('starter', 0), 1, 'at least one column')
local offers = { { title = 'a' }, { title = 'b' }, { title = 'c' }, { title = 'd' }, { title = 'e' } }
local pick, more = V.homePick(offers, 3, 6)
eq(#pick, 3, 'three shown')
eq(more, 3, 'the rest of the category (size 6)')
pick, more = V.homePick(offers, 6, nil)
eq(#pick .. ':' .. more, '5:0', 'everything shown, no size')
pick, more = V.homePick(nil, 3, 4)
eq(#pick .. ':' .. more, '0:4', 'page not here yet: the whole size is "more"')
eq(V.columns(540, 170, 6), 3, 'three columns in 540 px')
eq(V.columns(212, 170, 6), 1, 'one column on the phone')
eq(V.columns(0, 170, 6), 1, 'width unknown: one')
eq(V.gridHeight(5, 3, 68, 6), 142, 'five cards, three columns: two rows')
-- the cards widen to fill their row (owner 2026-12-18: an empty strip right of them)
do
  -- the offers panel of the 860 Store: 452 less the scroll bar room (14) holds two cards, widened from 168 to 215
  local w, c = V.cellWidth(438, 168, 8, 232); eq(w, 215, '438: two cards of 215'); eq(c, 2, 'in two columns')
  eq(2 * w + 8 <= 438, true, 'the row fits')
  w, c = V.cellWidth(522, 168, 8, 232); eq(w, 168, '522: cards of 168'); eq(c, 3, 'in three columns')
  w, c = V.cellWidth(778, 168, 8, 232); eq(w, 188, '778: four cards of 188'); eq(c, 4, 'four columns')
  eq(4 * w + 3 * 8 <= 778, true, 'the row fits')
  w, c = V.cellWidth(286, 168, 8, 232); eq(w, 232, 'one column: at most 232'); eq(c, 1, 'one')
  w = V.cellWidth(120, 168, 8, 232); eq(w, 168, 'narrower than a card: the card keeps its size')
  eq(V.fitWidth(860, 1920, 4, 760), 860, 'a wide screen: the window as it is')
  eq(V.fitWidth(860, 800, 4, 760), 792, '800 wide: 4 px free each side')
  eq(V.fitWidth(860, 640, 4, 760), 760, 'never under the minimum')
  eq(V.fitWidth(860, nil, 4, 760), 860, 'screen unknown')
end
eq(V.gridHeight(0, 3, 68, 6), 0, 'none: no height')
eq(V.gridHeight(3, 3, 68, 6), 68, 'one row')

-- tags
eq(V.tagKind('New'), 'new', 'new')
eq(V.tagKind('Featured'), 'featured', 'featured')
eq(V.tagKind('Sale -20%'), 'sale', 'sale')
eq(V.tagKind('Launch sale -20%'), 'sale', 'a named sale')
eq(V.tagKind('Limited'), 'other', 'other')
eq(V.salePercent({ 'New', 'Launch sale -20%' }), 20, 'percentage from the tag')
eq(V.salePercent({ 'New' }), nil, 'none')
eq(V.salePercent(nil), nil, 'nil')

-- tag labels through a translator
local up = function(k) return '<' .. k .. '>' end
eq(V.tagLabel('New', up), '<New>', 'new label')
eq(V.tagLabel('Featured', up), '<Featured>', 'featured label')
eq(V.tagLabel('Launch sale -20%', up), '<Launch sale> -20%', 'a named sale keeps its percentage')
eq(V.tagLabel('Sale -5%', up), '<Sale> -5%', 'sale')
eq(V.tagLabel('Limited', up), '<Limited>', 'another tag')
eq(V.tagLabel('Limited'), 'Limited', 'no translator')

-- card states
local st = V.cardState({ cost = 100, tags = { 'New' } }, 500)
eq(st.badge, 'new', 'new badge')
eq(st.priceKind, 'normal', 'normal price')
eq(st.affordable, true, 'affordable')
st = V.cardState({ cost = 100, oldCost = 125, tags = { 'Sale -20%', 'New' } }, 500)
eq(st.badge .. st.badgeText, 'sale-20%', 'sale beats new, with the percentage')
eq(st.priceKind, 'sale', 'sale price')
st = V.cardState({ cost = 90, oldCost = 100 }, 500)
eq(st.badgeText, '-10%', 'percentage from the two prices when no tag says it')
st = V.cardState({ cost = 100, oldCost = 125, tags = { 'Sale -20%' }, owned = true }, 500)
eq(st.badge .. st.priceKind, 'ownedowned', 'owned beats the sale')
st = V.cardState({ cost = 600 }, 500)
eq(st.affordable, false, 'not affordable')
eq(st.missing, 100, 'coins short')
eq(st.priceKind, 'poor', 'poor price')
st = V.cardState({ cost = 600 }, nil)
eq(st.affordable, true, 'balance unknown: the server decides')
st = V.cardState({ cost = 600, tags = { 'Limited' } }, 1000)
eq(st.badge .. ':' .. st.badgeText, 'other:Limited', 'another tag shows as it is')
st = V.cardState({ cost = 5, tags = { 'Featured' } }, 10)
eq(st.badge, 'featured', 'featured')
st = V.cardState(nil, 10)
eq(st.badge, nil, 'nil data')
eq(V.subLine({ type = 'item', count = 100, amount = 100 }), 'x100', 'a pack of 100')
eq(V.subLine({ type = 'item', count = 5, amount = 5 }), 'x5', 'a pack of 5')
eq(V.subLine({ type = 'item', count = 1, amount = 1 }), '', 'a single item')
eq(V.subLine({ type = 'outfit', count = 3, amount = 3 }), '', 'a creature has no pack count')
-- a service (World Experience) is drawn as a pile of 100 but is one purchase: no count under the name
eq(V.subLine({ type = 'item', count = 100 }), '', 'a pile drawn for a service has no count line')
-- the details pane: the note and the text use the room of the buttons that are not shown
local lay = V.detailLayout({ showBuy = true, try = false, gift = false }, '')
eq(lay.anchor, 'buyButton', 'only BUY: the note sits on BUY'); eq(lay.noteHeight, 0, 'no note, no height')
lay = V.detailLayout({ showBuy = true, try = true, gift = true }, 'You already own this.')
eq(lay.anchor, 'tryButton', 'the Try on row is on top'); eq(lay.noteHeight, 28, 'a note is 28 high')
eq(V.detailLayout({ showBuy = true, try = false, gift = true }, '').anchor, 'giftButton', 'gift only')
eq(V.detailLayout({ showBuy = false }, '').anchor, 'parent', 'a history line has no buttons')
eq(V.detailLayout(nil, nil).anchor, 'parent', 'nothing picked')
-- the chip area stays at two rows (22 subcategories were six rows, owner 2026-11-22)
local ca = V.chipsArea(22, 4, 18, 2, 2)
eq(ca.height, 38, 'two rows of 18 with a gap'); eq(ca.overflow, true, 'the rest sits behind the scroll bar')
ca = V.chipsArea(5, 4, 18, 2, 2); eq(ca.height, 38, 'five chips in four columns: two rows'); eq(ca.overflow, false, 'all shown')
ca = V.chipsArea(3, 4, 18, 2, 2); eq(ca.height, 18, 'one row'); eq(V.chipsArea(0, 4, 18, 2, 2).height, 0, 'none')
eq(V.historyDate('Bought on 2026-11-14 12:30 for 40 Chaos Coins.'), '2026-11-14 12:30', 'history date')
eq(V.historyDate('Comprado'), nil, 'no date')

-- the details plan
local sel = { category = 1, page = 1, offer = 1 }
local plan = V.detailPlan({ cost = 100, gift = true }, 500, sel, true, { show = true })
eq(plan.buy and plan.giftEnabled and plan.gift and plan.try, true, 'everything on')
eq(plan.note, nil, 'no note')
eq(plan.hasLook, true, 'look column')
plan = V.detailPlan({ cost = 100, gift = true, owned = true }, 500, sel, false, nil)
eq(plan.buy, false, 'owned: no buy')
eq(plan.note, 'owned', 'owned note')
eq(plan.try, false, 'no try plan, no button')
plan = V.detailPlan({ cost = 900, gift = true }, 500, sel, false, { show = false })
eq(plan.buy, false, 'poor: no buy')
eq(plan.gift, true, 'gift still shown')
eq(plan.giftEnabled, false, 'but off')
eq(plan.note, 'poor', 'poor note')
eq(plan.missing, 400, 'the missing coins')
plan = V.detailPlan({ cost = 900 }, 500, nil, false, nil)
eq(plan.showBuy, false, 'a history line has no buy')
eq(plan.note, 'history', 'history note')

-- the search results: filter chips by top group
local results = {
  { title = 'a', path = { 'Cosmetics', 'Wings' } }, { title = 'b', path = { 'Cosmetics', 'Auras' } },
  { title = 'c', path = { 'Consumables', 'Potions' } }, { title = 'd', path = { 'Bundles' } },
}
local rg = V.resultGroups(results)
eq(#rg, 4, 'All and three groups')
eq(rg[1].name, nil, 'All first')
eq(rg[1].count, 4, 'the total')
eq(rg[2].name .. rg[2].count, 'Cosmetics2', 'in order of appearance')
eq(rg[4].name .. rg[4].count, 'Bundles1', 'a top category is its own group')
eq(#V.resultGroups({ results[1], results[2] }), 0, 'one group: nothing to filter')
eq(#V.resultGroups(nil), 0, 'nil')
eq(#V.filterResults(results, 'Cosmetics'), 2, 'the group')
eq(#V.filterResults(results, nil), 4, 'all')
eq(#V.filterResults(results, 'Nothing'), 0, 'none')
eq(#V.filterResults(nil, nil), 0, 'nil list')

eq(V.pageText(2, 5), '2 / 5', 'page text')
eq(V.pageText(1, 1), '', 'one page: none')
eq(V.pageText(9, 3), '3 / 3', 'clamped')

-- V31: the old price beside the chip only when both fit
eq(V.oldPriceFits('499', '598', true), true, '30 days: 499 598 fits beside -17%')
eq(V.oldPriceFits('1.35k', '1.69k', true), false, '90 days: 1.35k 1.69k would run under the chip')
eq(V.oldPriceFits('2.5k', '3.2k', true), false, '180 days: 2.5k 3.2k would run under the chip')
eq(V.oldPriceFits('1.35k', '1.69k', false), true, 'no chip: always')
eq(V.oldPriceFits('90', '100', true), true, 'short prices fit')
eq(V.oldPriceFitsPx(166, 23, 20, true), false, 'a 166 px card: 270 300 beside the chip does not fit (it showed 270 30)')
eq(V.oldPriceFitsPx(220, 23, 20, true), true, 'a wider card: it fits')
eq(V.oldPriceFitsPx(166, 23, 20, false), true, 'no chip: always')
eq(V.oldPriceFitsPx(0, 0, 0, true, '90', '100'), true, 'not laid out: the text estimate')
eq(V.oldPriceFitsPx(166, 166, 166, true, '90', '100'), true, 'labels as wide as the card: the text estimate')

-- V40: the picked chip stays in sight (four columns, two rows shown, rows of 18 px and 2 px gaps)
eq(V.chipScroll(3, 4, 18, 2, 2), 0, 'first row: no scroll')
eq(V.chipScroll(8, 4, 18, 2, 2), 0, 'second row: no scroll')
eq(V.chipScroll(11, 4, 18, 2, 2), 20, 'third row: one row down')
eq(V.chipScroll(15, 4, 18, 2, 2), 40, 'fourth row (Rare Loot Effects, 15th of the Cosmetics chips): two rows down')
eq(V.chipScroll(24, 4, 18, 2, 2), 80, 'sixth row: four rows down')
eq(V.chipScroll(nil, 4, 18, 2, 2), 0, 'no chip picked')

-- V40: the home pages go out spaced (the server drops a get_page within 100 ms of another) and a missing one again
eq(V.homeDelay(1, 150), 0, 'the first page at once')
eq(V.homeDelay(3, 150), 300, 'the third 300 ms later')
eq(V.HOME_GAP_MS > 100, true, 'the gap is longer than the server limit of 100 ms')
local hs = { { key = 'weekly', index = 2 }, { key = 'starter', index = 1 }, { key = 'bundles', index = 3 } }
eq(table.concat(V.homeMissing(hs, {}), ','), '2,1,3', 'none came: all three, in the order of the sections')
eq(table.concat(V.homeMissing(hs, { [2] = true }), ','), '1,3', 'the weekly page came: the other two')
eq(#V.homeMissing(hs, { [1] = true, [2] = true, [3] = true }), 0, 'all came: nothing to ask')
eq(#V.homeMissing(nil, nil), 0, 'no sections')

-- a long description cut at a word with "..." (V42: Verdant Ascent ran under the buttons)
local short = function(t) return #t <= 20 end
eq(V.fitWords('Leaves bloom round you.', short), 'Leaves bloom...', 'cut at a word')
eq(V.fitWords('Short text.', short), 'Short text.', 'fits: kept')
eq(V.fitWords('Cosmetics > Level-up Effects', function(t) return #t <= 16 end), 'Cosmetics...', 'no trailing ">"')
eq(V.fitWords('Unbreakablewordthatislong', short), '', 'not one word fits')
eq(V.fitWords(nil, short), '', 'nil text')

-- the balance tooltip (O919): bought and earned coins
local fake = function(f, ...) return string.format(f, ...) end
eq(V.coinTooltip({ points = 1200, bought = 1000, earned = 200, carryPct = 25, carryCap = 500 }, fake),
  'Chaos Coins: 1200\nBought: 1000 (never expire)\nEarned: 200 (25% up to 500 carry into the next season)', 'both buckets')
eq(V.coinTooltip({ points = 1200 }, fake), 'Chaos Coins: 1200', 'an old server: the total only')
eq(V.coinTooltip({ points = 1800, bought = 1000, earned = 200, pass = 600, carryPct = 25, carryCap = 500 }, fake),
  'Chaos Coins: 1800\nBought: 1000 (never expire)\nEarned: 200 (25% up to 500 carry into the next season)\n' ..
  'Season pass: 600 (kept whole at the season end)', 'the season pass coins back (owner 2026-12-08)')
eq(V.coinTooltip({ points = 1200, bought = 1000, earned = 200, pass = 0 }, fake):find('Season pass', 1, true), nil,
  'no pass line without pass coins')
eq(V.coinTooltip({ points = 10, bought = 0, earned = 10 }, fake, function(n) return '#' .. n end),
  'Chaos Coins: #10\nBought: #0 (never expire)\nEarned: #10 (25% up to #500 carry into the next season)', 'defaults and the grouping')
local PT = {
  ['Bought: %s (never expire)'] = 'Compradas: %s (não expiram)',
  ['Earned: %s (%s%% up to %s carry into the next season)'] = 'Ganhas: %s (%s%% até %s passam para a próxima temporada)',
}
local pt = function(f, ...) return string.format(PT[f] or f, ...) end
eq(V.coinTooltip({ points = 1200, bought = 1000, earned = 200, carryPct = 25, carryCap = 500 }, pt),
  'Chaos Coins: 1200\nCompradas: 1000 (não expiram)\nGanhas: 200 (25% até 500 passam para a próxima temporada)', 'pt-BR')

if fails > 0 then print(fails .. ' of ' .. checks .. ' checks FAILED') os.exit(1) end
print('shopview_test: ' .. checks .. ' checks OK')
