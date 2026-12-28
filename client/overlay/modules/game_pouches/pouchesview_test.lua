-- luajit pouchesview_test.lua (CI runs every client *_test.lua)
dofile((arg and arg[0] and arg[0]:match('^(.*[/\\])') or '') .. 'pouchesview.lua')
local V = PouchesView
local n = 0
local function eq(a, b, m) n = n + 1 if a ~= b then error((m or '') .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b), 2) end end

local r = V.normalize({ list = true, gold = 1, gear = true, minRarity = 40 })
eq(r.list, true, 'list on') eq(r.gold, false, 'only true counts') eq(r.minRarity, 10, 'rarity clamped to Divine')
eq(V.normalize({ minRarity = 7 }).minRarity, 5, 'an old Mythic is Legendary') eq(V.normalize({ minRarity = 3 }).minRarity, 3, 'Magic')
eq(#V.rarityOptions(nil), 6, 'six rarities') eq(V.rarityOptions(nil)[3], 'Magic', 'names') eq(V.rarityOptions({ 'a', 'b' })[2], 'b', 'names from the server')
eq(V.rarityIndex(10), 6, 'Divine is the sixth') eq(V.rarityIndex(5), 5) eq(V.rarityIndex(12), 6, 'an old Celestial') eq(V.rarityIndex(0), 1)
eq(V.normalize(nil).minRarity, 5, 'default rarity')
eq(V.normalize(nil).overflow, true, 'overflow on when not sent') eq(V.normalize({ overflow = false }).overflow, false, 'overflow off kept')
eq(r.overflow, true, 'overflow default with other rules') eq(V.normalize({ minRarity = 0 }).minRarity, 1, 'at least 1')
eq(V.statusText({ loot = true }):find('You have a Loot Bag') ~= nil, true, 'owned text')
eq(V.statusText({}):find('Store') ~= nil, true, 'not owned: points to the store')
eq(V.statusText({ loot = true }, 'Loot Bag', false):find('your Loot Filter decides', 1, true) ~= nil, true, 'rules never saved: the filter decides')
eq(V.statusText({ loot = true }, 'Loot Bag', true):find('You have a Loot Bag') ~= nil, true, 'saved rules: the plain note')
eq(V.statusText(nil), '', 'no data yet')
local ids = { loot = 3925, orbs = 3926 }
eq(V.isLootPouch(3925, 1, ids), true, 'pouch: look and lock flag')
eq(V.isLootPouch(3925, 0, ids), false, 'a stock bag of the same look')
local titles = { loot = 'Loot Bag', orbs = 'Orbs Pouch', keys = 'Rift Key Pouch' }
local ids2 = { loot = 3925, orbs = 3926, keys = 3927, gems = 0 }
eq(V.pouchTitle(3927, 2, ids2, titles), 'Rift Key Pouch', 'a pouch is named by its kind')
eq(V.pouchTitle(3925, 1, ids2, titles), 'Loot Bag', 'the Loot Bag')
eq(V.pouchTitle(3927, 0, ids2, titles), nil, 'no lock flag: a stock bag of the same look')
eq(V.pouchTitle(0, 1, ids2, titles), nil, 'a kind with no client id names nothing')
eq(V.pouchTitle(3926, 1, ids2, nil), nil, 'no titles yet')
eq(V.isLootPouch(3926, 1, ids), false, 'another pouch')
eq(V.isLootPouch(3925, 1, {}), false, 'ids not known yet')
-- the Rune Bag (O502): a fifth kind in the server's ids and titles; the Loot Bag menu entry ignores it, the window needs nothing else
eq(V.isLootPouch(2869, 1, { loot = 3925, orbs = 3926, keys = 3927, gems = 5802, runes = 2869 }), false, 'the Rune Bag is no Loot Bag')
eq(V.isLootPouch(3925, 1, { loot = 3925, runes = 2869 }), true, 'the Loot Bag is still found with a runes id beside it')
local opts = V.rarityOptions({ 'Common', 'Uncommon' })
eq(#opts, 6, 'six options') eq(opts[2], 'Uncommon', 'names used') eq(opts[3], 'Magic', 'fallback name')
-- the window fits its content (live test winpkg-35: the note was cut off, the saved line ran under the buttons)
eq(V.fitHeight({ top = 100, contentBottom = 480, savedHeight = 14, buttonHeight = 24, paddingBottom = 16, minHeight = 452 }),
  452, 'short content: the minimum height')
-- pt-BR: a three-line note and Open Store under it reach lower; the saved line wraps to two lines
eq(V.fitHeight({ top = 100, contentBottom = 560, savedHeight = 28, buttonHeight = 24, paddingBottom = 16, minHeight = 452 }),
  460 + V.SAVED_GAP + 28 + V.BUTTON_GAP + 24 + 16, 'long content: the window grows')
local noteEn = V.statusText({ loot = false }, 'Loot Bag')
eq(noteEn:find('when you do.', 1, true) ~= nil, true, 'the note ends with its full sentence (no placeholder cut)')
-- O1196: Organize is offered on the worn backpack and on the pouches that take items
do
  local ids = { loot = 38608, orbs = 38609, keys = 38610, gems = 0, runes = 1989 }
  local worn, inBag = { x = 65535, y = 3, z = 0 }, { x = 65535, y = 64, z = 5 }
  eq(PouchesView.canOrganize(1989, true, worn, 0, ids), true, 'the worn backpack')
  eq(PouchesView.canOrganize(1989, true, inBag, 0, ids), false, 'a plain bag of the Rune Bag look')
  eq(PouchesView.canOrganize(1989, true, inBag, 2, ids), true, 'the Rune Bag')
  eq(PouchesView.canOrganize(38609, true, inBag, 2, ids), true, 'the Orbs Pouch')
  eq(PouchesView.canOrganize(38608, true, inBag, 2, ids), false, 'the Loot Bag takes nothing')
  eq(PouchesView.canOrganize(0, true, inBag, 2, ids), false, 'a pouch the server does not have')
  eq(PouchesView.canOrganize(2400, false, worn, 0, ids), false, 'no container')
end
print('pouchesview_test: ' .. n .. ' checks OK')
