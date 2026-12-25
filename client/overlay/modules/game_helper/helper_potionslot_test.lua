-- luajit helper_potionslot_test.lua && lua5.3 helper_potionslot_test.lua (from the repository root or this folder)
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
-- in a sandbox, as the engine loads the module
local env = dofile(dir .. '../../../tools/sandbox_load.lua').load(dir, 'game_helper', { 'helper_potions', 'helper_potionslot',
  'helper_logic', 'helper_runes', 'helper_ally', 'helper_config' })
local S = env.ChaosHelperPotionSlot
local C = env.ChaosHelperCfg
local fails = 0
local function eq(a, b, what)
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

-- what a square takes: potions only
local r, why = S.accept(239, { id = 0, percent = 50, priority = 0 })
eq(r and r.id, 239, 'great health potion goes in') eq(r and r.priority, 0, 'plain potion: priority 0')
r = S.accept(268, nil)
eq(r and r.id, 268, 'mana potion into an empty square')
r = S.accept(38652, {})
eq(r and r.id, 38652, 'an Everfull look goes in')
r, why = S.accept(2160, {})
eq(r, nil, 'gold is refused') eq(why, 'notPotion', 'gold: not a potion')
r, why = S.accept(3155, {}) -- a rune
eq(r, nil, 'a rune is refused') eq(why, 'notPotion', 'rune: not a potion')
r, why = S.accept(nil, {})
eq(r, nil, 'nothing picked') eq(why, 'noItem', 'nothing: no item')
r, why = S.accept(0, {})
eq(why, 'noItem', 'id 0: no item')
r = S.accept('237', {})
eq(r and r.id, 237, 'an id as text')

-- a spirit potion keeps the square's side
eq(S.accept(7642, { id = 0 }).priority, 1, 'spirit into an empty square: health')
eq(S.accept(7642, { id = 239 }).priority, 1, 'spirit over a health potion: health')
eq(S.accept(7642, { id = 268 }).priority, 2, 'spirit over a mana potion: mana')
eq(S.accept(23374, { id = 7642, priority = 2 }).priority, 2, 'spirit over a spirit on mana: mana')
eq(S.accept(38653, { id = 7642, priority = 1 }).priority, 1, 'Everfull spirit over a spirit on health: health')

-- the side button
local row = { id = 7642, priority = 1 }
eq(S.toggleKind(row), 2, 'health -> mana') eq(S.kindOf(row), 'mana', 'the rule heals mana')
eq(S.toggleKind(row), 1, 'mana -> health') eq(S.kindOf(row), 'health', 'the rule heals health')
row = { id = 239, priority = 0 }
eq(S.toggleKind(row), 0, 'a health potion has no side') eq(row.priority, 0, 'unchanged')

-- the old saved forms stay chosen
row = S.migrate({ id = '7642:2', percent = 40 })
eq(row.id, 7642, 'dropdown key: id') eq(row.priority, 2, 'dropdown key: mana side')
row = S.migrate({ id = 0, key = '23374:1', percent = 40 })
eq(row.id, 23374, 'key field: id') eq(row.priority, 1, 'key field: side') eq(row.key, nil, 'key field dropped')
row = S.migrate({ id = '239' })
eq(row.id, 239, 'plain key') eq(row.priority, nil, 'plain key: no priority added')
row = S.migrate({ id = 7642, priority = 0 })
eq(row.priority, 1, 'spirit at priority 0 shows health')
row = S.migrate({ id = 7642, priority = 7 })
eq(row.priority, 1, 'spirit at a bad priority shows health')
row = S.migrate({ id = 266, priority = 2 })
eq(row.priority, 2, 'a priority of another potion is kept')
row = S.migrate({ id = 99999, percent = 30 })
eq(row.id, 99999, 'an unknown id stays (the square shows it)')
eq(S.migrate(nil), nil, 'no row')

-- through the config check (helper_config.lua calls the migration first)
local c = C.sanitize({ potions = { { id = '7642:2', percent = 35 }, { id = 268, percent = 60, priority = 0 }, { id = 7642 } } })
eq(c.potions[1].id, 7642, 'sanitize: key kept as id') eq(c.potions[1].priority, 2, 'sanitize: mana side kept')
eq(c.potions[1].percent, 35, 'sanitize: percent kept')
eq(c.potions[2].id, 268, 'sanitize: mana potion kept') eq(c.potions[2].priority, 0, 'sanitize: priority 0 kept')
eq(c.potions[3].priority, 1, 'sanitize: spirit gets its health side') eq(c.potions[3].percent, 50, 'sanitize: default percent')

-- what the square shows
local v = S.view({ id = 0 }, 5)
eq(v.empty, true, 'empty square')
v = S.view({ id = 238, priority = 0 }, 37)
eq(v.id, 238, 'shown id') eq(v.count, 37, 'shown count') eq(v.kind, 'mana', 'shown kind') eq(v.spirit, false, 'not spirit')
v = S.view({ id = 7642, priority = 2 }, nil)
eq(v.count, 0, 'no count: 0') eq(v.spirit, true, 'spirit') eq(v.kind, 'mana', 'spirit on mana')
eq(S.view(nil).empty, true, 'no row: empty')

-- the pick mode
local p = S.newPicker()
eq(S.isPicking(p), false, 'idle at first')
eq(S.release(p, 239, {}), nil, 'a release while idle does nothing')
eq(S.cancel(p), nil, 'a cancel while idle does nothing')
eq(S.begin(p, 2), true, 'begin from idle')
eq(S.isPicking(p), true, 'picking')
eq(S.begin(p, 3), false, 'a click on another square moves the pick')
eq(p.index, 3, 'on square 3')
local rows = { { id = 0 }, { id = 0 }, { id = 268, priority = 0 } }
local res = S.release(p, 7642, rows)
eq(res.action, 'set', 'picked a spirit potion') eq(res.index, 3, 'for square 3') eq(res.id, 7642, 'its id')
eq(res.priority, 2, 'square 3 healed mana: mana side')
eq(S.isPicking(p), false, 'idle after a pick')
S.begin(p, 1)
res = S.release(p, 2160, rows)
eq(res.action, 'refused', 'gold refused') eq(res.reason, 'notPotion', 'why') eq(S.isPicking(p), false, 'idle after a refusal')
S.begin(p, 1)
res = S.release(p, nil, rows)
eq(res.action, 'cancel', 'nothing under the mouse: cancel') eq(res.index, 1, 'cancel names the square')
S.begin(p, 2)
eq(S.cancel(p), 2, 'Escape names the square') eq(S.isPicking(p), false, 'idle after Escape')

-- every text of the square has its pt-BR
local f = io.open(dir .. '../client_chaos_locale/pt_br.lua', 'r')
local src = f and f:read('*a') or ''
if f then f:close() end
for k, t in pairs(S.TEXT) do
  eq(src:find('["' .. t .. '"]', 1, true) ~= nil, true, 'pt-BR of ' .. k)
end

if fails > 0 then print('helper_potionslot_test: ' .. fails .. ' failure(s)') os.exit(1) end
print('helper_potionslot_test: ok')
