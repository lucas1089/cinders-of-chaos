-- luajit groundlabels_test.lua && lua5.3 groundlabels_test.lua (from any folder)
-- Ground label rules with the real loot filter rules (game_lootfilter/lootfilterlogic.lua): settings, candidates,
-- which rows get a label (filter highlight / dim, Rare+, Alt, corpses), text, timer, colour, priority and the cap, and
-- the layout: labels of the same and neighbouring tiles never overlap and stay near their tile.
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. '../game_lootfilter/lootfilterlogic.lua')
dofile(dir .. 'labelplates.lua')
dofile(dir .. 'groundlabelslogic.lua')
local L, GL = LootFilterLogic, GroundLabelsLogic
GL.setFilterLogic(L)
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

-- ---------------------------------------------------------------- settings
local d = GL.defaults()
eq(d.enabled and d.rarePlus and d.altAll and d.corpses and d.timers, true, 'all on by default')
eq(d.size, 'normal', 'normal size')
local s = GL.normalize({ enabled = 'false', rarePlus = 'true', size = 'huge', timers = false })
eq(s.enabled, false, 'g_settings strings: false')
eq(s.rarePlus, true, 'g_settings strings: true')
eq(s.altAll, true, 'missing = default')
eq(s.timers, false, 'boolean false')
eq(s.size, 'normal', 'unknown size')
eq(GL.normalize(nil).corpses, true, 'nil = defaults')
eq(GL.normalize({ size = 'large' }).size, 'large', 'large')

-- ---------------------------------------------------------------- candidates
eq(GL.isCandidate({ pickupable = true }), true, 'a sword')
eq(GL.isCandidate({ ground = true, pickupable = true }), false, 'ground')
eq(GL.isCandidate({ border = true }), false, 'border')
eq(GL.isCandidate({ bottom = true, pickupable = true }), false, 'wall-like')
eq(GL.isCandidate({ top = true, pickupable = true }), false, 'on top (doors, arches)')
eq(GL.isCandidate({ container = true, corpse = true }), true, 'a corpse')
eq(GL.isCandidate({ container = true, pickupable = false }), false, 'a chest on the floor')
eq(GL.isCorpseThing(false, false, 6068), true, 'the loot bag has no corpse flag in the dat but is a corpse')
eq(GL.isCorpseThing(false, false, 19202), true, 'the loot bag is the plain pouch (client 19202, O565) and is a corpse')
eq(GL.isCorpseThing(false, false, GL.LOOT_BAG_LOOK), true, 'the loot bag look of the server config')
eq(GL.isCorpseThing(false, true, 6069), true, 'a lying corpse')
eq(GL.isCorpseThing(true, false, 6069), true, 'a corpse')
eq(GL.isCorpseThing(false, false, 1740), false, 'a chest is none')
eq(GL.isCandidate({ container = true, corpse = GL.isCorpseThing(false, false, GL.CORPSE_BAG_ID) }), true, 'a loot bag gets a label')
eq(GL.isCandidate({ pickupable = false }), false, 'furniture')
eq(GL.signature({ { id = 3264, c = 1 }, { id = 3031, c = 40 } }), '3264x1;3031x40', 'signature')
eq(GL.signature({}), '', 'empty signature')
eq(GL.posKey({ x = 1, y = 2, z = 7 }), '1,2,7', 'key')

-- ---------------------------------------------------------------- decisions
local filter = L.normalize({ highlight = 4, dim = 2, show = { supplies = false } }) -- Rare+ glows, Common dimmed
local on = GL.defaults()
local function decide(row, alt, st) return GL.decide(row, st or on, filter, alt) end
local epic = { id = 1, nm = 'fire sword', r = 4, g = 'equipment', c = 1 }
local rare = { id = 1, nm = 'fire sword', r = 3, g = 'equipment', c = 1 }
local unc = { id = 1, nm = 'sword', r = 2, g = 'equipment', c = 1 }
local common = { id = 1, nm = 'sword', r = 1, g = 'equipment', c = 1 }
local potion = { id = 2, nm = 'mana potion', g = 'supplies', c = 5 }
local junk = { id = 3, nm = 'bone', g = 'other', c = 1 }
local unique = { id = 4, nm = 'soulreaper', u = 1, g = 'equipment', c = 1 }
local orb = { id = 5, nm = 'chaos orb', o = 1, g = 'currency', c = 3 }
local power = { id = 6, nm = 'axe', r = 1, pw = 1, g = 'equipment', c = 1 }

eq(decide(epic).highlight, true, 'Rare glows: label, highlighted')
eq(decide(rare).highlight, false, 'Magic: label (Magic+), not highlighted')
local plainOff = GL.normalize({ plainLoot = false })
eq(decide(unc, false, plainOff), nil, 'quiet labels off: Uncommon: no label without Alt')
eq(decide(unc).quiet, true, 'Uncommon: a quiet label (F49, plainLoot on by default)')
eq(decide(unc).highlight or decide(unc).dim, false, 'the quiet label is neither highlighted nor faded')
eq(GL.defaults().plainLoot, true, 'quiet labels for plain gear on by default')
eq(GL.normalize({ plainLoot = 'false' }).plainLoot, false, 'quiet labels: the saved setting is read')
eq(decide(common, false, plainOff), nil, 'quiet labels off: Common: no label')
-- Discord bug 5: plain gear on show in a temple (a protection zone tile, z = 1) gets no quiet label; Alt still shows it,
-- and a Rare+ item there keeps its label
local shown = { id = 1, nm = 'steel shield', g = 'equipment', c = 1, z = 1 }
eq(decide(shown), nil, 'plain gear in a protection zone: no label (the temple showcases)')
local stockFilter = L.normalize(nil) -- the game's default filter: nothing dimmed, so gear without a rarity is plain loot
eq(GL.decide({ id = 1, nm = 'steel shield', g = 'equipment', c = 1 }, on, stockFilter, false).quiet, true,
  'default filter: gear without a rarity outside a protection zone gets a quiet label')
eq(GL.decide(shown, on, stockFilter, false), nil, 'default filter: the same gear on show in a temple gets no label')
eq(decide({ id = 1, nm = 'sword', r = 2, g = 'equipment', c = 1, z = 1 }), nil, 'Uncommon in a protection zone: no label')
eq(decide(shown, true) ~= nil, true, 'Alt held still shows plain gear in a protection zone')
eq(decide({ id = 1, nm = 'fire sword', r = 3, g = 'equipment', c = 1, z = 1 }) ~= nil, true, 'Magic+ in a protection zone keeps its label')
eq(decide(common), nil, 'Common is dimmed: no label')
eq(decide(potion), nil, 'supplies switched off: hidden')
-- plain loot: Common and Uncommon gear only, never what the filter dims, never a unique, orb, set piece or power
local plainFilter = L.normalize({ highlight = 4, dim = 0 })
eq(GL.decide(common, on, plainFilter, false).quiet, true, 'Common gear the filter keeps: a quiet label')
eq(GL.decide({ id = 7, nm = 'old blade', r = 2, g = 'equipment', c = 1, st = 1 }, on, plainFilter, false).highlight, true,
  'an Uncommon set piece glows (O715), it is not quiet')
eq(GL.isPlainLoot(power), false, 'a legendary power is not plain')
eq(GL.isPlainLoot(rare), false, 'Magic is not plain')
eq(GL.isPlainLoot(junk), false, 'an item of another category is not gear')
eq(GL.isPlainLoot({ nm = 'steel shield', g = 'equipment' }), true, 'gear without a rarity is plain gear')
eq(GL.isPlainLoot({ nm = 'steel shield', g = 'equipment', u = 1 }), false, 'a unique has no rarity and is no plain gear')
eq(GL.decide({ id = 8, nm = 'steel shield', g = 'equipment', c = 1 }, on, plainFilter, false).quiet, true, 'plain gear: quiet label')
eq(GL.isPlainLoot({ r = 1, o = 1 }), false, 'an orb is not plain')
eq(GL.decide(junk, on, plainFilter, false), nil, 'junk stays an Alt label')
local qs = GL.style({ kind = 'item', quiet = true }, '#c8c8c8')
eq(qs.background .. '/' .. qs.border .. '/' .. qs.opacity, GL.QUIET_BACKGROUND .. '/' .. GL.QUIET_BORDER .. '/' .. GL.QUIET_OPACITY,
  'quiet style: faded plate')
eq(qs.text, '#c8c8c8', 'quiet style keeps the rarity colour')
eq(qs.plate, nil, 'quiet style: no set plate')
eq(decide(junk), nil, 'other: only with Alt')
eq(decide(unique).highlight, true, 'unique always')
eq(decide(orb).highlight, true, 'orb always')
eq(decide(power).highlight, true, 'a legendary power always glows')
local noRare = GL.normalize({ rarePlus = false })
eq(decide(rare, false, noRare), nil, 'Magic+ off: Magic is only shown when it glows')
eq(decide(epic, false, noRare).highlight, true, 'Magic+ off: what glows still shows')
local strict = L.normalize({ highlight = 5, dim = 4 })
eq(GL.decide(rare, on, strict, false), nil, 'the filter hides Magic (dim below Rare): no label even with Magic+')
-- Alt
eq(decide(unc, true).dim, false, 'Alt: Uncommon shown')
eq(decide(common, true).dim, true, 'Alt: hidden item shown faded')
eq(decide(potion, true).dim, true, 'Alt: switched-off category shown faded')
eq(decide(junk, true).dim, false, 'Alt: other items')
eq(decide(junk, true, GL.normalize({ altAll = false })), nil, 'Alt switched off in the settings')
eq(GL.decide(epic, GL.normalize({ enabled = false }), filter, true), nil, 'labels off')
eq(GL.decide(nil, on, filter, false), nil, 'no row')

-- corpses
local corpse = { id = 9, k = 1, n = 4, i = { epic, common, potion, { nm = 'gold coin', g = 'currency', c = 30 } }, e = 100 }
local cd = decide(corpse)
eq(cd.kind, 'corpse', 'corpse label')
eq(cd.matches, 1, 'one item glows (the Rare)')
eq(cd.best, epic, 'best item for the colour')
eq(GL.corpseText(corpse, cd), 'Corpse: 1 item', 'singular')
local corpse2 = { id = 9, k = 1, n = 3, i = { epic, rare, unique } }
local cd2 = decide(corpse2)
eq(cd2.matches, 3, 'Rare, Magic (Magic+) and the unique')
eq(cd2.best, unique, 'unique colour wins')
eq(GL.corpseText(corpse2, cd2), 'Corpse: 3 items', 'plural')
local dull = { id = 9, k = 1, n = 2, i = { common, junk } }
eq(decide(dull), nil, 'nothing worth it: no corpse label')
eq(decide(dull, true).dim, true, 'Alt: dull corpse shown faded')
eq(GL.corpseText(dull, decide(dull, true)), 'Corpse: 2 items', 'Alt counts everything')
eq(decide({ id = 9, k = 1, n = 0, i = {} }, true), nil, 'empty corpse: never')
eq(decide(corpse, false, GL.normalize({ corpses = false })), nil, 'corpse labels off')

-- ---------------------------------------------------------------- text, timer, colour
eq(GL.titleCase('fire sword'), 'Fire Sword', 'title case')
eq(GL.titleCase("knight's axe"), "Knight's Axe", 'apostrophe')
eq(GL.titleCase('orb of binding'), 'Orb of Binding', 'small word after the first stays lower case')
eq(GL.titleCase('Orb Of The Void'), 'Orb of the Void', 'small words lowered')
eq(GL.titleCase('the ember crown'), 'The Ember Crown', 'first word always capital')
eq(GL.titleCase('ring of fire and ice'), 'Ring of Fire and Ice', 'and')
eq(GL.itemText(rare), 'Magic Fire Sword', 'rarity prefix')
eq(GL.itemText(unique), 'Soulreaper', 'unique: its own name')
eq(GL.itemText(orb), '3x Chaos Orb', 'stack count')
eq(GL.itemText(junk), 'Bone', 'plain')
eq(GL.timerText(102), '1:42', '1:42')
eq(GL.timerText(7), '0:07', 'seconds')
eq(GL.timerText(3723), '1:02:03', 'hours')
eq(GL.timerText(-5), '0:00', 'never negative')
local timed = { id = 1, nm = 'sword', r = 3, g = 'equipment', c = 1, e = 120, at = 1000 }
eq(GL.secondsLeft(timed, 1018), 102, 'counts down from when it arrived')
eq(GL.secondsLeft(timed, 5000), 0, 'stops at 0')
eq(GL.secondsLeft(rare, 5000), nil, 'no decay')
eq(GL.text(timed, decide(timed), on, 1018), 'Magic Sword  1:42', 'Magic Sword  1:42')
eq(GL.text(timed, decide(timed), GL.normalize({ timers = false }), 1018), 'Magic Sword', 'timers off')
local timedJunk = { id = 3, nm = 'bone', g = 'other', c = 1, e = 50, at = 0 }
eq(GL.showTimer(timedJunk, decide(timedJunk, true), on), false, 'no timer for junk (Alt)')
corpse.at = 0
eq(GL.text(corpse, cd, on, 10), 'Corpse: 1 item  1:30', 'corpse timer')
eq(GL.color(epic, decide(epic)), L.RARITY[4].color, 'Rare colour')
eq(GL.color(unique, decide(unique)), L.UNIQUE_COLOR, 'unique colour')
eq(GL.color(orb, decide(orb)), L.ORB_COLOR, 'orb colour')
eq(GL.color(junk, decide(junk, true)), GL.TEXT_COLOR, 'plain colour')
eq(GL.color(common, decide(common, true)), GL.DIM_COLOR, 'faded colour')
eq(GL.color(corpse2, cd2), L.UNIQUE_COLOR, 'corpse in its best item colour')
local tip = GL.corpseTooltip({ n = 14, i = { unique, orb } })
eq(tip:find('[Unique] Soulreaper', 1, true) ~= nil, true, 'tooltip lists the unique')
eq(tip:find('3x Chaos Orb', 1, true) ~= nil, true, 'tooltip counts')
eq(tip:find('and 12 more', 1, true) ~= nil, true, 'tooltip: the rest')

-- ---------------------------------------------------------------- priority and cap
eq(GL.priority(unique, decide(unique)) > GL.priority(epic, decide(epic)), true, 'unique first')
eq(GL.priority(epic, decide(epic)) > GL.priority(rare, decide(rare)), true, 'higher rarity first')
eq(GL.priority(rare, decide(rare)) > GL.priority(junk, decide(junk, true)), true, 'Magic before junk')
eq(GL.priority(junk, decide(junk, true)) > GL.priority(common, decide(common, true)), true, 'faded last')
eq(GL.priority(rare, decide(rare)) > GL.priority(unc, decide(unc)), true, 'Magic before a quiet Uncommon label')
eq(GL.priority(unc, decide(unc)) > GL.priority(common, decide(common, true)), true, 'a quiet label before a faded one')
local many = {}
for i = 1, 100 do many[i] = { prio = i % 3, dist = i % 7, order = i } end
local kept = GL.select(many)
eq(#kept, GL.MAX_LABELS, 'capped at 40')
eq(kept[1].prio, 2, 'best first')
eq(kept[1].dist, 0, 'then nearest')
eq(#GL.select({ { prio = 1, dist = 1 } }), 1, 'fewer than the cap')

-- ---------------------------------------------------------------- layout
local function overlap(a, b)
  return a.x < b.x + b.w and b.x < a.x + a.w and a.y < b.y + b.h and b.y < a.y + a.h
end
local function check(groups, o, what)
  local boxes = GL.layout(groups, o)
  local abs = {}
  for _, g in ipairs(groups) do
    local b = boxes[g.key]
    abs[#abs + 1] = { x = g.ax + b.x, y = g.ay + b.y, w = b.w, h = b.h, key = g.key, ax = g.ax, ay = g.ay }
  end
  for i = 1, #abs do
    for j = i + 1, #abs do
      if overlap(abs[i], abs[j]) then
        eq(false, true, what .. ': ' .. abs[i].key .. ' overlaps ' .. abs[j].key)
      end
    end
  end
  return boxes, abs
end
-- one lone label: centred, its bottom `lift` above the tile centre
local boxes = check({ { key = 'a', ax = 100, ay = 100, w = 80, h = 16 } }, { lift = 10 }, 'single')
eq(boxes.a.x, -40, 'centred')
eq(boxes.a.y, -26, 'bottom 10 px above the anchor')
-- a row of five tiles side by side with wide labels (64 px tiles, 150 px labels): all overlap at first
local row = {}
for i = 1, 5 do row[i] = { key = 't' .. i, ax = i * 64, ay = 0, w = 150, h = 16 } end
local _, abs = check(row, { gap = 2, lift = 10, maxShift = 192 }, 'row of five')
for _, a in ipairs(abs) do
  eq(a.y + a.h <= a.ay and a.ay - a.y <= 10 + 16 + 192 + 18, true, a.key .. ' stays near its tile')
end
-- a 4 x 3 cluster of tiles, each with a 3-label block, plus a tall block in the middle
local cluster = { { key = 'mid', ax = 128, ay = 64, w = 120, h = 50 } }
for x = 0, 3 do
  for y = 0, 2 do
    cluster[#cluster + 1] = { key = x .. ':' .. y, ax = x * 64, ay = y * 64, w = 100, h = 3 * 17 }
  end
end
check(cluster, { gap = 2, lift = 10, maxShift = 192 }, 'cluster')
-- the same tile twice (two blocks on one anchor) never share a spot
check({ { key = 'p', ax = 0, ay = 0, w = 60, h = 16 }, { key = 'q', ax = 0, ay = 0, w = 60, h = 16 } }, { gap = 1 }, 'same anchor')
-- when going up would go too far, it goes down
local capped = GL.layout({ { key = 'a', ax = 0, ay = 0, w = 60, h = 100 }, { key = 'b', ax = 0, ay = 0, w = 60, h = 16 } },
  { gap = 0, lift = 0, maxShift = 50 })
eq(capped.b.y >= 0, true, 'moved down below the tall block')
-- widget box: the engine centres the widget, the block keeps its offset inside it
local wb = GL.widgetBox({ x = -40, y = -26, w = 80, h = 16 })
eq(wb.w, 80, 'widget width')
eq(wb.h, 52, 'widget height (symmetric around the centre)')
eq(wb.cx, 0, 'block x in the widget')
eq(wb.cy, 0, 'block y in the widget (top half)')
wb = GL.widgetBox({ x = -30, y = 10, w = 60, h = 16 })
eq(wb.h, 52, 'below the centre')
eq(wb.cy, 36, 'block in the lower half')
eq(GL.filterKey(filter) ~= GL.filterKey(strict), true, 'filter fingerprint changes')
eq(GL.filterKey(nil), '', 'no filter')

-- the loot label accent cosmetic: only the background of highlighted labels, the rarity colour stays
local hl = { kind = 'item', highlight = true, dim = false }
local plain = { kind = 'item', highlight = false, dim = false }
local st = GL.style(hl, '#ffd040')
eq(st.background, GL.HIGHLIGHT_BACKGROUND, 'default highlight background')
eq(GL.setAccent('#0a1632f0'), '#0a1632f0', 'accent set')
st = GL.style(hl, '#ffd040')
eq(st.background, '#0a1632f0', 'accent behind a highlighted label')
eq(st.text, '#ffd040', 'rarity text colour kept') eq(st.border, '#ffd040', 'rarity border kept')
eq(GL.style(plain, '#ffd040').background, GL.PLAIN_BACKGROUND, 'labels that do not glow keep theirs')
eq(GL.setAccent('url(evil)'), nil, 'a bad colour is ignored')
eq(GL.style(hl, '#4a90ff').background, GL.HIGHLIGHT_BACKGROUND, 'back to the default')

-- a press on a label that moved 4 pixels is a drag of the item, not a click
eq(GL.isDrag({ x = 10, y = 10 }, { x = 10, y = 10 }), false, 'no move: a click')
eq(GL.isDrag({ x = 10, y = 10 }, { x = 12, y = 11 }), false, 'a small shake: a click')
eq(GL.isDrag({ x = 10, y = 10 }, { x = 14, y = 10 }), true, '4 pixels: a drag')
eq(GL.isDrag({ x = 10, y = 10 }, { x = 7, y = 14 }), true, 'diagonal 5 pixels: a drag')
eq(GL.isDrag(nil, { x = 1, y = 1 }), false, 'no press position')

-- the scan's cheap tile test: a full look only on a changed thing count or an old look
eq(GL.numKey(1, 2, 7), 7 * 4294967296 + 2 * 65536 + 1, 'numeric key')
eq(GL.numKey(32958, 32081, 7) ~= GL.numKey(32958, 32082, 7), true, 'numeric keys differ by y')
eq(GL.numKey(32958, 32081, 7) ~= GL.numKey(32958, 32081, 6), true, 'numeric keys differ by floor')
eq(GL.needsLook(nil, 3, 0), true, 'a tile never seen is looked at')
local seenTile = { cnt = 3, verifyAt = GL.nextLook(1000, 5) }
eq(GL.needsLook(seenTile, 3, 1500), false, 'same count, look still fresh: skipped')
eq(GL.needsLook(seenTile, 4, 1500), true, 'a changed thing count: looked at')
eq(GL.needsLook(seenTile, 3, seenTile.verifyAt), true, 'an old look is repeated')
eq(GL.nextLook(1000, 0), 1000 + GL.VERIFY_MS, 'verify time')
eq(GL.nextLook(1000, 9) > GL.nextLook(1000, 0), true, 'verify times are staggered by key')
eq(GL.nextLook(1000, 9) - 1000 < 2 * GL.VERIFY_MS, true, 'stagger stays inside one verify period')

-- loot label plates (O562): every loot label set of the server has its own plate picture
local function readAll(path) local f = assert(io.open(path, 'rb')) local t = f:read('*a') f:close() return t end
local cfg = readAll(dir .. '../../../../server/data/scripts/chaos/cosmetics_config.lua')
local seenPlate, sets = {}, 0
for key, accent in cfg:gmatch('key = "loot_([%w_]+)", kind = "lootbeam".-accent = "(#%x%x%x%x%x%x%x%x)"') do
  sets = sets + 1
  GL.setAccent(accent)
  local pl = GL.plateFor(accent)
  eq(pl ~= nil, true, 'a plate for the accent of ' .. key)
  if pl then
    eq(pl.name, key, 'the plate is named after the set ' .. key) eq(seenPlate[pl.name], nil, 'one plate per set ' .. key)
    seenPlate[pl.name] = true
    eq(readAll(dir .. 'images/label_' .. pl.name .. '.png'):sub(2, 4), 'PNG', 'the picture exists: ' .. pl.name)
    eq(GL.plateFor(accent:upper():gsub('^#', '#')) ~= nil, true, 'case does not matter')
    local st = GL.style({ highlight = true }, '#ffd040')
    eq(st.plate and st.plate.name, key, 'a highlighted label takes the plate') eq(st.text, '#ffd040', 'with the rarity colour on the text')
  end
end
eq(sets >= 17, true, 'the 17 loot label sets are read')
GL.setAccent(nil)
eq(GL.style({ highlight = true }, '#ffd040').plate, nil, 'no accent: no plate')
eq(GL.style({ highlight = false }, '#ffd040').plate, nil, 'a label that does not glow has none')
eq(GL.plateFor('#123456f0'), nil, 'an unknown accent') eq(GL.plateFor(nil), nil, 'no accent')

-- ---------------------------------------------------------------- Loot all (O669)
eq(GL.LOOT_ALL_KEY, 'Ctrl+Shift+L', 'the Loot all key')
eq(GL.countLoot(nil), 0, 'no tiles, no loot')
eq(GL.countLoot({}), 0, 'an empty list')
eq(GL.countLoot({ { rows = { { c = 1, nm = 'sword' }, { c = 20, nm = 'gold coin' }, { k = 1, n = 3 } } }, { rows = {} }, { rows = { { c = 2 } } } }), 3,
  'item rows are counted, a corpse row is not')
eq(GL.countLoot({ { rows = 'junk' }, { } }), 0, 'bad rows count nothing')
eq(GL.lootAllReady(nil, 100), true, 'the first request goes out')
eq(GL.lootAllReady(100, 100.2), false, 'not twice within the cooldown')
eq(GL.lootAllReady(100, 100.5), true, 'after the cooldown')
local function readSrc(path)
  local f = assert(io.open(path, 'r'))
  local t = f:read('*a')
  f:close()
  return t
end
local src = readSrc(dir .. 'groundlabels.lua')
eq(src:find("send('lootall'", 1, true) ~= nil, true, 'the module sends lootall')
eq(src:find('GL.LOOT_ALL_KEY, lootAll', 1, true) ~= nil, true, 'the key is bound to it')
eq(readSrc(dir .. 'groundlabels.otui'):find('id: lootAll', 1, true) ~= nil, true, 'the settings window has the button')
-- a scattered item keeps its despawn timer like any ground item (the server sends e for the sweeper's clock)
do
  local row = { s = 1, id = 100, c = 1, nm = 'dagger', r = 4, e = 150, at = 10 }
  eq(GL.secondsLeft(row, 40), 120, 'the timer counts down from what the server said')
end

-- ---------------------------------------------------------------- set pieces and beams (O715)
-- a dropped Common set shield (Mirrored Cinderwrought Aegis, owner report 2026-11-22): the beam showed, the name did not
local setShield = { id = 7, nm = 'mirrored cinderwrought aegis', r = 1, st = 1, g = 'equipment', c = 1 }
local dsh = decide(setShield)
eq(dsh ~= nil and dsh.kind == 'item', true, 'a Common set piece has a name label')
eq(dsh and dsh.highlight, true, 'and it glows')
eq(GL.color(setShield, dsh), GL.SET_COLOR, 'its name is the set green')
eq(GL.color(setShield, dsh), '#58c878', 'the green of the tooltip Set line')
do
  local f = io.open(dir .. '../game_itemtooltip/tooltiplogic.lua', 'r')
  local src = f and f:read('*a') or ''
  if f then f:close() end
  eq(src:find("['rarity.set'] = '" .. GL.SET_COLOR .. "'", 1, true) ~= nil, true, 'the set green is the one of game_itemtooltip COLORS.set (the rarity.set token)')
end
eq(GL.itemText(setShield), 'Common Mirrored Cinderwrought Aegis', 'the text names the item')
eq(decide(setShield, false, GL.normalize({ rarePlus = false })) ~= nil, true, 'also with the Rare+ setting off')
eq(GL.decide(setShield, GL.normalize({ enabled = false }), filter, true), nil, 'labels off stay off')
eq(GL.color(common, decide(common, true)), GL.DIM_COLOR, 'a plain Common item is still dimmed')
eq(GL.color(epic, decide(epic)), L.RARITY[4].color, 'a Rare non-set item keeps its rarity colour')
eq(GL.priority(setShield, dsh) > GL.priority(epic, decide(epic)), true, 'a set piece wins a crowded screen over a Rare')
local setCorpse = { id = 6068, k = 1, n = 2, i = { common, setShield } }
local cds = decide(setCorpse)
eq(cds ~= nil and cds.matches, 1, 'a corpse holding a set piece counts it')
eq(GL.color(setCorpse, cds), GL.SET_COLOR, 'and takes its green')
-- every item that gets a beam has a name label with it, whatever the filter and the settings
dofile(dir .. '../game_lootbeams/lootbeamslogic.lua')
local LB = LootBeamsLogic
LB.setFilterLogic(L)
local rows = { setShield, epic, rare, unc, common, unique, orb, junk,
  { id = 9, nm = 'divine blade', r = 10, g = 'equipment', c = 1 }, { id = 9, nm = 'legendary blade', r = 5, g = 'equipment', c = 1 },
  { id = 9, nm = 'power blade', r = 0, pw = 1, g = 'equipment', c = 1 }, { id = 9, nm = 'set unique', u = 1, st = 1, g = 'equipment', c = 1 } }
local filters = { filter, L.normalize({ highlight = 5, dim = 4 }), L.normalize({ highlight = 10, dim = 6 }) }
for fi, fl in ipairs(filters) do
  for _, st in ipairs({ on, GL.normalize({ rarePlus = false }), GL.normalize({ altAll = false, rarePlus = false }) }) do
    for ri, row in ipairs(rows) do
      if LB.wants(row, fl, {}) then
        eq(GL.decide(row, st, fl, false) ~= nil, true, 'the beam of row ' .. ri .. ' has its name (filter ' .. fi .. ')')
      end
    end
  end
end

print(string.format('groundlabels_test: %d checks, %d failed', checks, fails))
if fails > 0 then os.exit(1) end
