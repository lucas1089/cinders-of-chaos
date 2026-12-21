-- Login waiting list (S4): the stock waiting window of client_entergame keeps its progress bar, its retry and its
-- Abort button; this module only puts the place and the length of the queue into its text, in the player's language.
-- The stock handler runs first (client_entergame loads before this module), so the window already exists here, and
-- CharacterList.message is the text the stock code shows again when it makes the window anew.
local state = {}

local function onLoginWait(message, time)
  local text = LoginQueueCore.step(state, message, g_clock.seconds(), tr)
  if not text then return end
  if CharacterList then CharacterList.message = text end
  local window = rootWidget and rootWidget:recursiveGetChildById('waitingWindow')
  local panel = window and window:getChildById('contentPanel')
  local label = panel and panel:getChildById('infoLabel')
  if label then label:setText(text) end
end

-- in the game, or refused: the next wait starts with no earlier place
local function reset()
  LoginQueueCore.reset(state)
end

function init()
  connect(g_game, { onLoginWait = onLoginWait, onGameStart = reset, onLoginError = reset })
end

function terminate()
  disconnect(g_game, { onLoginWait = onLoginWait, onGameStart = reset, onLoginError = reset })
end
