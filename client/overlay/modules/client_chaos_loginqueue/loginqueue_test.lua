-- luajit loginqueue_test.lua && lua5.3 loginqueue_test.lua (from the repository root or this folder)
-- loginqueue.lua on a fake engine. The fake stock handlers copy what client_entergame/characterlist.lua of the base
-- client does on a wait (stock waitinglist.otui: window 250 x 170, contentPanel > infoLabel, progressBar, timeLabel):
-- onLoginWait makes a fresh window with the server text, the 1 s tick sets the bar and timeLabel only and makes the
-- window again from CharacterList.message when it is gone, cancelWait (Abort, Escape) closes it and calls showAgain,
-- and the EOF after 0x16 comes as a connection error while the window is open.
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
local fails = 0
local function eq(a, b, what)
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

local function widget(id)
  local w = { id = id, children = {}, text = '', height = 0 }
  function w:getChildById(cid) return self.children[cid] end
  function w:setText(t) self.text = t end
  function w:getHeight() return self.height end
  function w:setHeight(h) self.height = h end
  function w:getWidth() return self.width end
  function w:setWidth(v) self.width = v end
  return w
end

local window
rootWidget = { recursiveGetChildById = function(_, id) return id == 'waitingWindow' and window or nil end }
local function stockWindow(text)
  window = widget('waitingWindow')
  window.height, window.width = 170, 250
  local panel = widget('contentPanel')
  window.children.contentPanel = panel
  for _, id in ipairs({ 'infoLabel', 'progressBar', 'timeLabel' }) do panel.children[id] = widget(id) end
  panel.children.infoLabel:setText(text)
end

local now = 1000
g_clock = { seconds = function() return now end }
function tr(key, ...) return select('#', ...) > 0 and string.format(key, ...) or key end

g_game = {}
local slots = {}
function connect(_, map) for k, f in pairs(map) do slots[k] = slots[k] or {}; table.insert(slots[k], f) end end
function disconnect(_, map)
  for k, f in pairs(map) do
    for i, g in ipairs(slots[k] or {}) do if g == f then table.remove(slots[k], i) break end end
  end
end
local function fire(name, ...)
  for _, f in ipairs(slots[name] or {}) do if f(...) then return end end
end

local listShown = 0
CharacterList = { message = '' }
function CharacterList.showAgain() listShown = listShown + 1 end
function CharacterList.cancelWait() window = nil; CharacterList.showAgain() end
local stockCancel, stockShow = CharacterList.cancelWait, CharacterList.showAgain

-- the stock handlers connect first (client_entergame loads before this module) and return nothing
connect(g_game, {
  onLoginWait = function(message) window = nil; stockWindow(message); CharacterList.message = message end,
  onConnectionError = function() if not window then CharacterList.showAgain() end end,
})
local function tick()
  if not window then stockWindow(CharacterList.message) end
  window.children.contentPanel.children.timeLabel:setText(tr('Trying to reconnect in %s seconds.', '3'))
end
local function info() return window and window.children.contentPanel.children.infoLabel.text end

dofile(dir .. 'loginqueue_core.lua')
dofile(dir .. 'loginqueue.lua')
init()

local function wait(place, total)
  fire('onLoginWait', 'Too many players online.\nYou are at place ' .. place .. ' of ' .. total ..
    ' on the waiting list.', 10)
  fire('onConnectionError', 'eof', 2) -- the EOF after 0x16: the queue goes on
end

wait(3, 12)
eq(info(), 'The server is full.\nYou are at place 3 of 12 in the queue.', 'the window shows place and length')
eq(CharacterList.message, info(), 'the stock text to show again is ours')
eq(window.height, 170, 'two lines: the stock height')
eq(window.width, 278, 'room for the English reconnect line')
tick()
eq(info(), 'The server is full.\nYou are at place 3 of 12 in the queue.', 'the 1 s tick leaves infoLabel alone')
window = nil
tick()
eq(info(), 'The server is full.\nYou are at place 3 of 12 in the queue.', 'a window made again by the tick is ours')

now = now + 10
wait(2, 12)
eq(info(), 'The server is full.\nYou are at place 2 of 12 in the queue.\nYou moved up 1 place.', 'moved up a place')
eq(window.height, 170 + LoginQueueCore.LINE_PX, 'the move line grows the window past the progress bar')

-- Abort or Escape: the next queue starts with no earlier place
CharacterList.cancelWait()
eq(window, nil, 'Abort closes the window')
eq(listShown > 0, true, 'Abort goes back to the list')
now = now + 5
wait(1, 12)
eq(info(), 'The server is full.\nYou are at place 1 of 12 in the queue.', 'no false move after Abort')

-- a retry that did not connect (no window open): the earlier place goes
now = now + 10
window = nil
fire('onConnectionError', 'refused', 10061)
wait(1, 9)
eq(info(), 'The server is full.\nYou are at place 1 of 9 in the queue.', 'no move line after a failed retry')

-- back on the character list any other way
wait(5, 9)
CharacterList.showAgain()
now = now + 5
wait(2, 9)
eq(info(), 'The server is full.\nYou are at place 2 of 9 in the queue.', 'no move line after showAgain')

-- a refusal and the game start
fire('onLoginError', 'refused')
wait(1, 9)
eq(info(), 'The server is full.\nYou are at place 1 of 9 in the queue.', 'no move line after a refusal')
fire('onGameStart')
wait(1, 9)
eq(info(), 'The server is full.\nYou are at place 1 of 9 in the queue.', 'no move line after the game start')

-- another 0x16 text: the stock text stays
fire('onLoginWait', 'Your account is being moved.', 10)
eq(info(), 'Your account is being moved.', 'a text that is no wait is left as the server sent it')

terminate()
eq(CharacterList.cancelWait, stockCancel, 'terminate puts cancelWait back')
eq(CharacterList.showAgain, stockShow, 'terminate puts showAgain back')
eq(#slots.onLoginWait, 1, 'terminate disconnects')

if fails > 0 then error(fails .. ' failure(s)') end
print('loginqueue_test: OK')
