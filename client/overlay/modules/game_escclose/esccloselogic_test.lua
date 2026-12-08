-- luajit esccloselogic_test.lua && lua5.3 esccloselogic_test.lua (from anywhere; CI runs it from the repo root)
-- Escape closes the top window (O889): the top window from the root's children (the game root panel walked in its place),
-- hidden and unlisted windows passed over, the close control found, how a window closes (its onEscape, a click on its X,
-- a hide), a press a focused window already answered not taken twice, no window: the stock Escape runs; the generated list.
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'esccloselogic.lua')
local LIST = dofile(dir .. 'escwindows.lua')
local L = EscCloseLogic
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end
local function ok(c, what) eq(c and true or false, true, what) end

-- the generated list
ok(LIST.ids.craftingWindow, 'the Crafting window is in the list'); ok(LIST.ids.helpWindow, 'the Help window (the Codex is a page of it, batch 13) is in the list')
eq(LIST.ids.presenceCheckWindow, nil, 'the anti-bot check is not')
ok(next(LIST.styles) ~= nil, 'window styles too')

-- fake widgets
local log = {}
local function W(id, opts)
  opts = opts or {}
  return { id = id, style = opts.style, visible = opts.visible ~= false, kids = opts.kids or {}, onEscape = opts.onEscape }
end
local api = {
  children = function(w) return w.kids end,
  id = function(w) return w.id end,
  style = function(w) return w.style end,
  visible = function(w) return w.visible end,
  onEscape = function(w) return w.onEscape end,
  escape = function(w) log[#log + 1] = 'escape ' .. w.id; w.visible = false end,
  click = function(c, win) log[#log + 1] = 'click ' .. c.id .. ' of ' .. win.id; win.visible = false end,
  hide = function(w) log[#log + 1] = 'hide ' .. w.id; w.visible = false end,
}
local list = { ids = { forgeWindow = true, codexWindow = true, huntWindow = true }, styles = { GambleWindow = true } }

ok(L.closable(list, 'forgeWindow', nil), 'by id'); ok(L.closable(list, nil, 'GambleWindow'), 'by style')
ok(not L.closable(list, 'chat', 'Panel'), 'not listed'); ok(not L.closable(nil, 'forgeWindow'), 'no list')

local forge = W('forgeWindow', { kids = { W('body', { kids = { W('row', { kids = { W('closeX', { style = 'ChaosCloseX' }) } }) } }) } })
local codex = W('codexWindow', { onEscape = function() end, kids = { W('closeButton') } })
local gamble = W('w12', { style = 'GambleWindow', kids = { W('ok') } })
local hunt = W('huntWindow', { visible = false })
local mapPanel = W('gameMapPanel')
local game = W('gameRootPanel', { kids = { mapPanel, gamble } })
local tooltip = W('tooltip')
local root = W('root', { kids = { game, forge, codex, hunt, tooltip } })

eq(L.top(api, list, root, game), codex, 'the top listed window: codex (last visible listed child)')
eq(L.closeHow(api, codex), 'escape', 'codex has onEscape')
eq(L.closeControl(api, forge).id, 'closeX', 'the X found deep in the forge')
eq(L.closeHow(api, forge), 'click', 'the forge closes by its X')
eq(L.closeHow(api, gamble), 'hide', 'no control: hide')

-- decide
eq(L.decide(false, nil, codex, true), 'close', 'a window open: close')
eq(L.decide(false, nil, nil, false), 'none', 'none open: the stock Escape')
eq(L.decide(true, { hasOnEscape = true }, forge, false), 'consume', 'the focused window answered: not twice')
eq(L.decide(true, { hasOnEscape = false }, forge, false), 'close', 'the focused window had no onEscape: close it')
eq(L.decide(true, nil, codex, true), 'consume', 'the top window answers Escape itself and saw it')
eq(L.decide(true, nil, nil, false), 'consume', 'used and nothing listed: taken')

-- presses, one window after another
local taken, how = L.press(api, list, root, game, false, nil)
ok(taken, 'press 1 taken'); eq(how, 'escape', 'press 1: codex by its onEscape'); eq(log[1], 'escape codexWindow', 'codex closed')
taken, how = L.press(api, list, root, game, false, nil)
eq(how, 'click', 'press 2: forge by its X'); eq(log[2], 'click closeX of forgeWindow', 'forge closed by the X')
taken, how = L.press(api, list, root, game, false, nil)
eq(how, 'hide', 'press 3: the gamble window inside the game root, hidden'); eq(log[3], 'hide w12', 'gamble hidden')
taken, how = L.press(api, list, root, game, false, nil)
eq(taken, false, 'press 4: nothing open, the stock Escape runs'); eq(#log, 3, 'nothing more closed')

-- the game root panel is walked into only at the top level
local nested = W('panel', { kids = { W('forgeWindow') } })
local root2 = W('root', { kids = { nested } })
eq(L.top(api, list, root2, game), nil, 'a listed id inside another panel is not a top window')

print(string.format('esccloselogic_test: %d checks, %d failures', checks, fails))
if fails > 0 then os.exit(1) end
