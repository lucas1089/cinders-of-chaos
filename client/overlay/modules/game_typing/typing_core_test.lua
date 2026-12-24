-- luajit typing_core_test.lua && lua5.3 typing_core_test.lua (CI runs it from the repo root)
-- The typing sign (O1117): when the client says "writing" and "stopped", what it never tells, how long a sign lasts; then
-- typing.lua on a fake engine: only the local chat counts, a sign is drawn over the name and goes, the switch.
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'typing_core.lua')
local C = TypingCore
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

local st = {}
eq(C.look(st, '', 0), nil, 'an empty line')
eq(C.look(st, 'h', 100), true, 'the first letter')
eq(C.look(st, 'he', 400), nil, 'not again at once')
eq(C.look(st, 'hey', 100 + C.REPEAT_MS), true, 'again while it goes on')
eq(C.look(st, '', 3500), false, 'sent or wiped')
eq(C.look(st, '', 3600), nil, 'told once')
st = {}
C.look(st, 'hello', 0)
eq(C.look(st, 'hello', C.REPEAT_MS), true, 'thinking a moment is still writing')
eq(C.look(st, 'hello', C.IDLE_MS), false, 'a line left alone is not')
eq(C.look(st, 'hello!', C.IDLE_MS + 100), true, 'and it wakes with the next key')
st = {}
eq(C.look(st, '/goto x', 0), nil, 'a staff command') eq(C.look(st, ' !bless', 10), nil, 'a command') eq(C.look(st, '   ', 20), nil, 'spaces')
eq(C.look(st, nil, 30), nil, 'no local line')
C.look(st, 'a', 40)
eq(C.look(st, nil, 50), false, 'another channel picked')

local list = {}
C.apply(list, { i = 5, on = true }, 1000) C.apply(list, { i = 6, on = true }, 1000) C.apply(list, { i = 6, on = false }, 1100)
C.apply(list, 'x', 0) C.apply(list, { on = true }, 0)
eq(C.prune(list, 1200), 1, 'one writes') eq(C.prune(list, 1000 + C.SHOW_MS), 0, 'no news: gone')
eq(C.image(0), C.IMAGES .. 'typing_1', 'first dot') eq(C.image(C.STEP_MS * 2), C.IMAGES .. 'typing_3', 'third dot') eq(C.image(C.STEP_MS * 3), C.IMAGES .. 'typing_1', 'round')
eq((C.size(9)), 36, 'no bigger than 1.5')

-- ---------------------------------------------------------------- typing.lua
local clock, queue, made, said, settings, hooks = 0, {}, {}, {}, {}, nil
g_clock = { millis = function() return clock end }
scheduleEvent = function(fn, ms) local e = { fn = fn, at = clock + ms } queue[#queue + 1] = e return e end
removeEvent = function(e) e.fn = nil end
local function run(ms)
  local stop = clock + ms
  while true do
    table.sort(queue, function(a, b) return a.at < b.at end)
    local e = queue[1]
    if not e or e.at > stop then break end
    table.remove(queue, 1) clock = math.max(clock, e.at)
    if e.fn then e.fn() end
  end
  clock = stop
end
g_settings = { exists = function(k) return settings[k] ~= nil end, getBoolean = function(k) return settings[k] end, set = function(k, v) settings[k] = v end }
g_game = { isOnline = function() return true end }
connect = function(_, h) hooks = h end
disconnect = function() end
g_ui = { importStyle = function() end, createWidget = function()
  local w = {}
  function w:isDestroyed() return self.gone == true end
  function w:destroy() self.gone = true end
  function w:setSize() end
  function w:setImageSource(s) self.image = s end
  function w:setPosition(p) self.pos = p end
  function w:show() self.visible = true end
  function w:hide() self.visible = false end
  function w:raise() end
  made[#made + 1] = w
  return w
end }
local text, localTab, z = '', true, 7
local edit = { isDestroyed = function() return false end, isEnabled = function() return true end, getText = function() return text end }
local tab = { isLocalChat = function() return localTab end }
local writer = { isRemoved = function() return false end, getPosition = function() return { x = 1, y = 1, z = z } end }
g_map = { getCreatureById = function(i) return i == 9 and writer or nil end }
modules = { game_console = { g_chat = { textEdit = edit, getCurrentTab = function() return tab end } },
  game_mapmarkers = { sendSignal = function(a, d) said[#said + 1] = a .. tostring(d.on) end,
    MapSpot = { frame = function() return { me = { getPosition = function() return { x = 1, y = 1, z = 7 } end }, stretch = 1 } end,
      name = function() return { x = 100, y = 50 } end, shown = function() return true end } } }
dofile(dir .. 'typing.lua')
init()
text = 'oi' run(500)
eq(table.concat(said, ' '), 'typingtrue', 'writing is told once')
text = '' run(500)
eq(table.concat(said, ' '), 'typingtrue typingfalse', 'and the end')
localTab, text, said = false, 'segredo', {}
run(500)
eq(#said, 0, 'a private chat says nothing')
localTab, text = true, ''
onTyping({ i = 9, on = true }) onTyping({ i = 77, on = true }) run(100)
eq(#made, 1, 'one balloon: the other creature is not known here')
eq(made[1].visible, true, 'shown') eq(made[1].pos.x .. ',' .. made[1].pos.y, '88,34', 'centred over the name')
z = 6 run(100)
eq(made[1].visible, false, 'another floor: hidden')
z = 7 run(100)
eq(made[1].visible, true, 'back')
onTyping({ i = 9, on = false }) run(100)
eq(made[1].gone, true, 'the end takes it away')
onTyping({ i = 9, on = true }) run(100) run(C.SHOW_MS)
eq(made[2].gone, true, 'no news: it goes on its own')
text = 'x' run(300) said = {}
setEnabled(false)
eq(said[1], 'typingfalse', 'switched off while writing: the end is told') eq(settings.chaosTypingSign, false, 'saved')
onTyping({ i = 9, on = true }) text = 'xy' said = {} run(1000)
eq(#made, 2, 'off: no sign') eq(#said, 0, 'off: nothing told')
setEnabled(true) onTyping({ i = 9, on = true }) run(50) hooks.onGameEnd() run(50)
eq(made[3].gone, true, 'the end of the game clears it')
terminate()

print(('typing_core_test: %d checks, %d failures'):format(checks, fails))
if fails > 0 then os.exit(1) end
