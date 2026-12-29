-- luajit client/overlay/modules/client_chaos_theme/emptystate_test.lua (also lua5.3), from the repo root
dofile('client/overlay/modules/client_chaos_theme/emptystate.lua')
local E = ChaosEmptyState
local fails = 0
local function eq(a, b, what)
  if a ~= b then fails = fails + 1; print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)) end
end

eq(E.model(nil), nil, 'no options')
eq(E.model({ hint = 'x' }), nil, 'no title: nothing to show')
eq(E.model({ title = '   ' }), nil, 'a blank title')
local m = E.model({ title = ' Nothing here yet. ', hint = 'Items you pick up\nshow here.' })
eq(m.title, 'Nothing here yet.', 'the title trimmed')
eq(m.hint, 'Items you pick up show here.', 'one line: no line breaks')
eq(m.hasAction, false, 'no action without a function')
eq(m.icon, E.DEFAULT_ICON, 'default icon')
eq(E.model({ title = 'No offers', icon = '/images/chaos/kit/empty_market.png' }).icon,
  '/images/chaos/kit/empty_market.png', 'custom icon')
m = E.model({ title = 'No offers', action = 'Refresh' })
eq(m.action, nil, 'an action text alone is no button')
m = E.model({ title = 'No offers', action = 'Refresh', onAction = function() end })
eq(m.hasAction, true, 'one action'); eq(m.action, 'Refresh', 'its text')
m = E.model({ title = string.rep('word ', 60) })
eq(#m.title <= E.MAX, true, 'a long line is cut'); eq(m.title:sub(-3), '...', 'with an ellipsis')

if fails > 0 then print(fails .. ' failure(s)') os.exit(1) end
print('emptystate_test: OK')
