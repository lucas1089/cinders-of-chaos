-- luajit client/overlay/modules/game_passivetree/treelayout_test.lua (also lua5.3), from the repo root.
-- Two layout rules of the tree window seen in a real client by the UI tour (2026-12-10):
--  * the Info & Bonuses lines (InfoLabel) wrap at the panel's edge and grow to their lines, never cut at one line;
--  * the tree covers the game: it tells game_rightpaneltoggle (ChaosRightPanel.setCover) on show, hide, destroy and its
--    own visibility change, so the floating minimap and the edge button do not draw over its toolbar.
local DIR = 'client/overlay/modules/game_passivetree/'

local fails, count = 0, 0
local function ok(cond, msg)
  count = count + 1
  if not cond then
    fails = fails + 1
    print('FAIL ' .. msg)
  end
end

local function read(path)
  local f = assert(io.open(path, 'r'))
  local s = f:read('*a')
  f:close()
  return s
end

-- the style block of InfoLabel: its lines up to the next top-level line
local otui = read(DIR .. 'passivetree.otui')
local block = otui:match('\nInfoLabel < [^\n]*\n(.-)\n%S')
ok(block ~= nil, 'InfoLabel style found')
block = block or ''
ok(block:find('text%-wrap: true') ~= nil, 'InfoLabel wraps')
ok(block:find('text%-vertical%-auto%-resize: true') ~= nil, 'InfoLabel grows to its wrapped lines')
ok(block:find('text%-auto%-resize: true') == nil, 'InfoLabel keeps the panel width (no horizontal auto resize)')

-- the scroll list the labels live in keeps its scrollbar
ok(otui:find('id: labels.-vertical%-scrollbar: statsScrollBar') ~= nil, 'the labels scroll with statsScrollBar')

-- the cover calls of passivetree.lua
local lua = read(DIR .. 'passivetree.lua')
local function body(name)
  return lua:match('\nfunction ' .. name .. '%(%)\n(.-)\nend\n') or ''
end
ok(lua:find("rpt%.setCover, 'game_passivetree'") ~= nil, 'the cover key is game_passivetree')
ok(body('show'):find('setTreeCover%(true%)') ~= nil, 'show covers the game')
ok(body('hide'):find('setTreeCover%(false%)') ~= nil, 'hide uncovers it')
ok(body('destroy'):find('setTreeCover%(false%)') ~= nil, 'destroy (logout) uncovers it')
ok(lua:find('onVisibilityChange = function%(_, visible%) setTreeCover%(visible%) end') ~= nil,
  'any other hide or show of the window follows too')

-- the cover rule itself (game_rightpaneltoggle core)
dofile('client/overlay/modules/game_rightpaneltoggle/rightpaneltoggle_core.lua')
local C = ChaosRightPanelCore
ok(C.covered({ game_passivetree = true }) == true, 'the tree covers')
ok(C.coverStep(true, true, false) == 'hide', 'a shown minimap hides under the tree')

print(('treelayout_test: %d checks, %d failed'):format(count, fails))
if fails > 0 then os.exit(1) end
