-- luajit panel_logic_test.lua && lua5.3 panel_logic_test.lua (from anywhere; CI runs it from the repo root)
-- The side a window opens on and what it closes (owner 2026-12-23). The real windows are walked by
-- screenfit_centre_test.lua (section "windows by side").
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'panel_logic.lua')
dofile(dir .. '../game_escclose/escwindows.lua')
local P = WindowPanelLogic
local fails = 0
local function eq(a, b, what)
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

-- every hub window has a side or a reason to keep the middle, never both
for id in pairs(EscCloseWindows.ids) do
  eq((P.SLOTS[id] ~= nil) ~= (P.CENTRE[id] ~= nil), true, id .. ': one of P.SLOTS and P.CENTRE names it')
end
for id, side in pairs(P.SLOTS) do
  eq(side == 'left' or side == 'full', true, id .. ': a known side')
  eq(id == 'cindersSheet' or EscCloseWindows.ids[id] == true, true, id .. ': a hub window with a close control')
end
for id in pairs(P.CENTRE) do eq(EscCloseWindows.ids[id], true, id .. ': still a hub window') end

eq(P.closes('left', 'left'), true, 'a left window closes the left one')
eq(P.closes('left', 'right'), false, 'the inventory stays beside it')
eq(P.closes('right', 'left'), false, 'the inventory closes no left window')
eq(P.closes('full', 'left') and P.closes('left', 'full') and P.closes('right', 'full'), true, 'full and a side never together')
eq(P.closes('left', nil), false, 'a dialog stays')
eq(P.closes(nil, 'left'), false, 'a dialog closes nothing')

local root = { x = 0, y = 0, width = 1280, height = 720 }
local p = P.leftPlace({ width = 640, height = 500 }, root, 52)
eq(p.x, 4, 'left edge'); eq(p.y, 56, 'under the menu bar')
p = P.leftPlace({ width = 640, height = 700 }, root, 52)
eq(p.y, 16, 'too tall for the room under the bar: whole on the screen')
p = P.leftPlace({ width = 640, height = 800 }, root, 52)
eq(p.y, 0, 'taller than the screen: its title in view')
eq(P.leftPlace({ width = 1280, height = 500 }, root, 52).x, 0, 'as wide as the screen')

eq(P.overDock(4, 860, root, 384), false, '860 fits beside the dock at 1280')
eq(P.overDock(4, 960, root, 384), false, '960 runs over less than a quarter of it')
eq(P.overDock(4, 1000, root, 384), true, '1000 closes it')
eq(P.overDock(4, 640, { x = 0, y = 0, width = 960, height = 540 }, 384), false, '640 stays beside it at 960')
eq(P.overDock(4, 800, { x = 0, y = 0, width = 960, height = 540 }, 384), true, '800 closes it at 960')
eq(P.overDock(4, 800, root, 0), false, 'no dock')

if fails > 0 then error(fails .. ' failure(s)') end
print('panel_logic_test: OK')
