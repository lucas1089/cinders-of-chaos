-- luajit pvpswitchview_test.lua && lua5.3 pvpswitchview_test.lua (CI runs every client/overlay/modules/*/*_test.lua)
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'pvpswitchview.lua')
local V = PvpSwitchView
local fails = 0
local function eq(a, b, what)
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

eq(V.parse(nil, 0), nil, 'no data')
local off = V.parse({ e = 1, on = 0 }, 100)
eq(V.visible(off), true, 'the rule on: shown')
eq(V.visible(V.parse({ e = 0, on = 0 }, 100)), false, 'the rule off: hidden')
eq(V.visible(nil), false, 'no state: hidden')
local k, a, c = V.label(off, 100)
eq(k, 'PvP: OFF', 'off text'); eq(a, nil, 'no argument'); eq(c, V.OFF_COLOR, 'off colour')
eq(V.clickWant(off), true, 'off: a click asks on')
eq(V.ticking(off), false, 'no countdown')
local on = V.parse({ e = 1, on = 1, cd = 40 }, 100)
k, a, c = V.label(on, 100)
eq(k, 'PvP: ON', 'on text'); eq(c, V.ON_COLOR, 'on colour')
eq(on.cd, 40, 'cooldown kept')
eq(V.clickWant(on), false, 'on: a click asks off')
local wait = V.parse({ e = 1, on = 0, p = 1, left = 10 }, 100)
k, a, c = V.label(wait, 103)
eq(k, 'PvP: ON in %ds', 'pending on text'); eq(a, 7, 'seconds left'); eq(c, V.WAIT_COLOR, 'pending colour')
eq(V.leftAt(wait, 200), 0, 'never negative')
eq(V.clickWant(wait), false, 'a click takes the change back (asks the current state)')
eq(V.ticking(wait), true, 'the countdown ticks')
local waitOff = V.parse({ e = 1, on = 1, p = 0, left = 5 }, 0)
k = V.label(waitOff, 0)
eq(k, 'PvP: OFF in %ds', 'pending off text')
eq(V.clickWant(waitOff), true, 'take back the off')
eq(V.parse({ e = 1, on = 1, p = 0, left = 'x', cd = -3 }, 0).left, 0, 'bad numbers are 0')
local check = V.tooltip(nil):find('arena', 1, true) ~= nil
eq(check, true, 'the off tooltip names the PvP places')
eq(V.tooltip(wait):find('cancel', 1, true) ~= nil, true, 'pending tooltip')
eq(V.tooltip(on):find('skull', 1, true) ~= nil, true, 'on tooltip')
eq(V.label(nil, 0), 'PvP: OFF', 'no state')

if fails > 0 then error(fails .. ' failure(s)') end
print('pvpswitchview_test: OK')
