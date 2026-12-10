-- Self test of craftcubeview.lua (no client needed). Run from the repository root (CI runs it with luajit and lua5.3):
--   luajit client/overlay/modules/game_craftcube/craftcubeview_test.lua
local here = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(here .. 'craftcubeview.lua')
local V = CraftCubeView

local failures, checks = 0, 0
local function eq(got, want, what)
  checks = checks + 1
  if got ~= want then
    failures = failures + 1
    print(string.format('FAIL %s: got %q, want %q', what, tostring(got), tostring(want)))
  end
end
local P = V.plain

-- recipes: the window's order, unknown keys dropped, slots clamped, only known elements
local info = {
  recipes = { { key = 'element', slots = 3, gold = 10000, elements = { 'flame', 'frost', 'void' } },
    { key = 'imbue', slots = 2 }, { key = 'weird', slots = 3 }, { key = 'packset', slots = 9 }, 'bad' },
  tiers = { { name = 'Faint', rarity = 3, tier = 3, gold = 1000, lo = 100, hi = 449 },
    { name = 'Searing', rarity = 4, tier = 7, gold = 20000, lo = 1550, hi = 99999 } },
  runeCost = 25000,
}
local rs = V.recipes(info)
eq(#rs, 3, 'three known recipes'); eq(rs[1].key, 'imbue', 'imbue first'); eq(rs[2].key, 'element', 'then element')
eq(rs[3].key, 'packset', 'packset last'); eq(rs[3].slots, 3, 'slots at most 3'); eq(rs[1].slots, 2, 'imbue two slots')
eq(#rs[2].elements, 2, 'the unknown element dropped'); eq(rs[2].elements[2], 'frost', 'frost kept')
eq(V.recipeOf(rs, 'element').key, 'element', 'recipeOf'); eq(V.recipeOf(rs, 'nope'), nil, 'recipeOf unknown')
eq(#V.recipes(nil), 0, 'no info: no recipes')
-- every recipe has a name and a line, and its texts are short enough for one key
for _, key in ipairs(V.ORDER) do
  eq(type(V.RECIPES[key][1]), 'string', key .. ' name'); eq(#V.RECIPES[key][2] < 140, true, key .. ' line length')
end

-- items: fit by recipe, essences first, bad rows out
local state = { items = {
  { path = '3', id = 2400, cid = 3264, name = 'magic sword', count = 1, rarity = 4, kind = 'weapon' },
  { path = '0', id = 60002, cid = 7760, name = 'Lucid Essence of Flame', count = 3, essence = 1 },
  { path = '1', id = 2342, cid = 2342, name = 'helmet of the ancients', count = 1, rarity = 4, unique = true },
  { path = '2', id = 50016, cid = 46016, name = 'Apothecary Boots', count = 1, pack = 'hunt', set = 'apothecary' },
  { path = '4', id = 2400, cid = 3264, name = 'locked sword', count = 1, rarity = 4, locked = true },
  { id = 1 }, 'junk',
} }
local all = V.items(state, 'imbue')
eq(#all, 4, 'imbue lists everything but the locked and bad rows'); eq(all[1].id, 60002, 'essences first')
eq(#V.items(state, 'essence'), 1, 'essence: only essences')
eq(#V.items(state, 'element'), 1, 'element: Rare non-unique gear'); eq(V.items(state, 'element')[1].path, '3', 'the sword')
eq(#V.items(state, 'unique'), 1, 'unique: uniques only')
eq(#V.items(state, 'packtier'), 1, 'packtier: pack items'); eq(#V.items(state, 'packset'), 1, 'packset: set pieces')
eq(#V.items(nil, 'imbue'), 0, 'no state: nothing')
eq(P(V.itemLine(state.items[2])), '3x Lucid Essence of Flame', 'a stack line')
eq(P(V.itemLine(state.items[1])), 'magic sword', 'a single line')
eq(P(V.itemLine({ name = string.rep('x', 80) })), string.rep('x', 48), 'a long name cut')

-- slots: add, not twice, at most max, remove, prune, payload
local slots = {}
local _, added = V.add(slots, state.items[1], 2); eq(added, true, 'added')
_, added = V.add(slots, state.items[1], 2); eq(added, false, 'not twice')
V.add(slots, state.items[2], 2)
_, added = V.add(slots, state.items[3], 2); eq(added, false, 'not over the max'); eq(#slots, 2, 'two slots')
local pl = V.payload(slots, 'imbue', nil)
eq(#pl.slots, 2, 'payload slots'); eq(pl.slots[1].path, '3', 'payload path'); eq(pl.slots[2].id, 60002, 'payload id')
eq(pl.recipe, 'imbue', 'payload recipe')
local pruned = V.prune(slots, { items = { state.items[2] } })
eq(#pruned, 1, 'a slot whose item is gone is pruned'); eq(pruned[1].id, 60002, 'the essence stays')
V.remove(slots, 1); eq(#slots, 1, 'removed'); V.remove(slots, 5); eq(#slots, 1, 'remove out of range is nothing')

-- preview lines
local line, color = V.preview({ ok = true, recipe = 'element', gold = 10000 })
eq(P(line), 'Ready: Elemental rare for 10000 gold.', 'ready with gold'); eq(color, V.OK, 'ok colour')
eq(P(V.preview({ ok = true, recipe = 'essence', gold = 0 })), 'Ready: Refine essences.', 'ready free')
line, color = V.preview({ ok = false, text = 'These items fit no recipe.' })
eq(P(line), 'These items fit no recipe.', 'the server text'); eq(color, V.BAD, 'bad colour')
eq(P(V.preview(nil)), 'Put items in the cube.', 'empty')

-- the Combine button: items in the cube and a ready preview of them
eq(V.canCombine({}, nil), false, 'empty cube: Combine off')
eq(V.canCombine({}, { ok = true }), false, 'empty cube with an old ready preview: off')
eq(V.canCombine({ { path = 1, id = 2 } }, nil), false, 'items, no preview yet: off')
eq(V.canCombine({ { path = 1, id = 2 } }, { ok = false, text = 'no' }), false, 'items the server refused: off')
eq(V.canCombine({ { path = 1, id = 2 } }, { ok = true, recipe = 'imbue' }), true, 'items ready: on')
eq(V.canCombine(nil, { ok = true }), false, 'no slot table: off')

-- tier lines
local tl = V.tierLines(info)
eq(#tl, 2, 'two tier lines')
eq(P(tl[1]), 'Faint: Magic, modifier tier 3, monsters of level 100+, 1000 gold', 'tier line')
eq(P(tl[2]), 'Searing: Rare, modifier tier 7, monsters of level 1550+, 20000 gold', 'tier line rare')

print(string.format('craftcubeview_test: %d checks, %d failures', checks, failures))
if failures > 0 then os.exit(1) end
