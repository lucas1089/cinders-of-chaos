-- Login waiting list (S4): the stock waiting window of client_entergame keeps its progress bar, its retry and its
-- Abort button; this module only puts the place and the length of the queue into its text, in the player's language.
-- The stock handler runs first (client_entergame loads before this module, connect appends, and the stock handler
-- returns nothing, so signalcall goes on to this one): the window already exists here. CharacterList.message is the
-- text the stock code shows again when it makes the window anew; its 1 s tick (updateWait) sets only the progress bar
-- and timeLabel, never infoLabel.
local state = {}
local stock = {}

local function waitingWindow()
  return rootWidget and rootWidget:recursiveGetChildById('waitingWindow')
end

local function onLoginWait(message, time)
  local text = LoginQueueCore.step(state, message, g_clock.seconds(), tr)
  if not text then return end
  if CharacterList then CharacterList.message = text end
  local window = waitingWindow()
  local panel = window and window:getChildById('contentPanel')
  local label = panel and panel:getChildById('infoLabel')
  if not label then return end
  label:setText(text)
  -- a fresh stock window each answer: grow it past its 3 lines so the move line never runs under the progress bar
  window:setHeight(LoginQueueCore.windowHeight(window:getHeight(), text))
  window:setWidth(window:getWidth() + LoginQueueCore.EXTRA_WIDTH)
end

-- no earlier place for the next wait: in the game, refused, aborted, back on the list, or a retry that did not connect
local function reset()
  LoginQueueCore.reset(state)
end

-- the EOF that follows every 0x16 arrives with the window still open: that is the queue going on, not a reset
local function onConnectionError()
  if not waitingWindow() then reset() end
end

local function wrap(name)
  local original = CharacterList and CharacterList[name]
  if type(original) ~= 'function' then return end
  local wrapped = function(...)
    reset()
    return original(...)
  end
  stock[name] = { original = original, wrapped = wrapped }
  CharacterList[name] = wrapped
end

local signals = { onLoginWait = onLoginWait, onGameStart = reset, onLoginError = reset,
  onConnectionError = onConnectionError }

function init()
  connect(g_game, signals)
  wrap('cancelWait') -- Abort and Escape of waitinglist.otui
  wrap('showAgain')  -- every way back to the character list
end

function terminate()
  disconnect(g_game, signals)
  for name, w in pairs(stock) do
    if CharacterList and CharacterList[name] == w.wrapped then CharacterList[name] = w.original end
  end
  stock = {}
  reset()
end
