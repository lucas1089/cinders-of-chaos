-- Self test of rarityforgeview.lua (no client needed). Run from the repository root (CI runs it with luajit and lua5.3):
--   luajit client/overlay/modules/game_rarityforge/rarityforgeview_test.lua
local here = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(here .. 'rarityforgeview.lua')
local V = RarityForgeView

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
    { s = 6, n = 'Ashen Blade', c = 3300, r = 3, rn = 'Rare', to = 'Epic', g = 100000, et = 'Lucid', ec = 2, eh = 5, ch = 1,
      ok = 1, tk = 180 },
    { s = 4, n = 'Cinder Mail', c = 3301, r = 10, rn = 'Legendary', to = 'Divine', g = 612000, fl = 1, et = 'Searing',
      ec = 1, eh = 0, ch = 0.1374, left = 19, dv = 1, why = 'Not enough Searing essences (1 needed).' },
    { s = 1, n = 'Crown', c = 3302, r = 5, rn = 'Divine' },
    { s = 99, n = 'bad slot' }, 'junk', { s = 2, ch = 7, n = string.rep('x', 300) },
  },
  gold = 2000000, made = 7, divine = 1, chance = 0.10, n = 27,
}
local rows = V.rows(state)
eq(#rows, 4, 'bad slot and junk dropped')
eq(rows[4].chance, 1, 'chance clamped to 1')
eq(#rows[4].name, V.MAX_TEXT, 'long name cut')
eq(#V.rows(nil), 0, 'no state: no rows')
local blade, mail, crown = rows[1], rows[2], rows[3]
eq(V.rowOf(rows, 4), mail, 'rowOf'); eq(V.rowOf(rows, 8), nil, 'rowOf missing')

eq(P(V.rowLine(blade)), 'Ashen Blade: Rare -> Epic', 'row line')
eq(P(V.rowLine(crown)), 'Crown: Divine (top rarity)', 'top rarity row')
eq(P(V.stepLine(crown)), 'This item is already Divine.', 'top rarity step')
eq(P(V.stepLine(mail)), 'Legendary -> Divine', 'step line')
eq(P(V.goldLine(blade)), 'Gold: 100000', 'gold line')
eq(P(V.goldLine(mail)), 'Gold: 612000 (raised to what an NPC pays more for the result)', 'gold floor line')

local l, c = V.essenceLine(blade)
eq(P(l), 'Essences: 2 / 2 Lucid', 'held capped at need'); eq(c, V.OK, 'enough: green')
l, c = V.essenceLine(mail)
eq(P(l), 'Essences: 0 / 1 Searing', 'missing'); eq(c, V.BAD, 'missing: red')

l, c = V.chanceLine(blade)
eq(P(l), 'Success: certain', 'plain step certain'); eq(c, V.OK, 'certain green')
l, c = V.chanceLine(mail)
eq(P(l), 'Success: 14%', 'divine chance as the server sends it'); eq(c, V.GOLD, 'chance gold')
eq(V.percent(0.004), 1, 'a chance under 1% shows 1'); eq(V.percent(0), 0, 'zero'); eq(V.percent('x'), 0, 'not a number')

eq(P(V.pityLine(mail)), 'A failed try keeps the item and raises the next chance. Certain in at most 19 tries.', 'pity')
eq(P(V.pityLine(blade)), '', 'no pity line off the Divine step')
eq(P(V.pityLine({ divine = true, certain = true })), 'This try is certain: the pity is full.', 'certain try')
l = V.chanceLine({ to = 'Divine', divine = true, certain = true, chance = 1 })
eq(P(l), 'Success: certain', 'the forced try reads certain')

eq(P(V.tokenLine(blade)), 'Or 180 Conquest Tokens at the Conquest refinement.', 'token road')
eq(P(V.tokenLine(mail)), '', 'no token road to Divine')

l, c = V.statusLine(blade)
eq(P(l), 'Ready to forge.', 'ready'); eq(c, V.OK, 'ready green')
l, c = V.statusLine(mail)
eq(P(l), 'Not enough Searing essences (1 needed).', 'the server reason'); eq(c, V.BAD, 'reason red')
eq(P(V.statusLine(nil)), 'Wear a piece of rolled gear to forge it.', 'nothing worn')
eq(V.canForge(blade), true, 'blade can'); eq(V.canForge(mail), false, 'mail cannot'); eq(V.canForge(crown), false, 'top cannot')
eq(V.canForge(nil), false, 'nil cannot')

eq(P(V.totals(state)), 'Steps forged: 7 - Divine steps won: 1', 'totals')
eq(P(V.divineRule(state)), 'Divine: 10% a try, higher after each miss, certain by try 27 at the latest.', 'rule')
eq(P(V.divineRule({ chance = 0.1 })), 'Divine: 10% a try.', 'rule without pity')
local sent = V.payload(blade)
eq(sent.slot, 6, 'payload slot')
eq(sent.c, blade.cid, 'payload: the client id shown') eq(sent.r, blade.rarity, 'payload: the rarity shown')
eq(sent.g, blade.gold, 'payload: the price shown') eq(blade.cid > 0 and blade.gold > 0, true, 'and none of them is empty')
l, c = V.result({ ok = true, text = 'done' })
eq(P(l), 'done', 'result text'); eq(c, V.OK, 'result ok')
l, c = V.result({ ok = false })
eq(P(l), '', 'empty result'); eq(c, V.BAD, 'result bad')

-- S2: the Rarity tab stays hidden until the server sends hello (rarityforge_config.lua enabled)
local fh = io.open(here .. 'rarityforge.lua', 'r')
if fh then
  local src = fh:read('*a'); fh:close()
  eq(src:find("msg.action == 'hello'", 1, true) ~= nil, true, 'rarityforge enables on hello')
  eq(src:find("setPageVisible, 'rarity', enabled", 1, true) ~= nil, true, 'rarityforge toggles crafting rarity tab')
  local initFn = src:match('function init%(%)(.-)\nend')
  eq(initFn ~= nil and initFn:find('setEnabled(false)', 1, true) ~= nil, true, 'rarityforge starts hidden on init')
  local endFn = src:match('local function onGameEnd%(%)(.-)\nend')
  eq(endFn ~= nil and endFn:find('setEnabled(false)', 1, true) ~= nil, true, 'rarityforge hides again on logout')
end

print(string.format('rarityforgeview_test: %d checks, %d failures', checks, failures))
if failures > 0 then error('rarityforgeview_test failed') end
