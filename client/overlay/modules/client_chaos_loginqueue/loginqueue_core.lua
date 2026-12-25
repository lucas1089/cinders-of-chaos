-- Login waiting list (S4 of docs/BETA_READINESS.md): the server's 0x16 text (src-patch 0105) read and told again in
-- the player's language. "Too many players online.\nYou are at place N of M on the waiting list." gives place and
-- length; a server without 0105 sends only the place. Pure logic, tested by loginqueue_core_test.lua.
LoginQueueCore = {}
local C = LoginQueueCore

-- the engine drops a waiting entry 15 s after its retry time (at most 120 s): older than this, the place is a new one
C.FORGET_AFTER = 140

function C.parse(message)
  if type(message) ~= 'string' then return nil end
  local place, total = message:match('place (%d+) of (%d+) on the waiting list')
  if not place then place = message:match('place (%d+) on the waiting list') end
  place, total = tonumber(place), tonumber(total)
  if not place or place < 1 then return nil end
  if total and total < place then total = place end
  return place, total
end

-- state: { place, at } of the last answer. Returns the text to show, or nil when the message is no waiting list text
-- (another 0x16 text: the earlier place is dropped, so a later queue shows no move it did not make).
function C.step(state, message, now, tr)
  local place, total = C.parse(message)
  if not place then C.reset(state); return nil end
  local before = state.place
  if before and (not state.at or now - state.at > C.FORGET_AFTER) then before = nil end
  state.place, state.at = place, now
  local lines = { tr('The server is full.') }
  if total then
    lines[#lines + 1] = tr('You are at place %d of %d in the queue.', place, total)
  else
    lines[#lines + 1] = tr('You are at place %d in the queue.', place)
  end
  if before and place < before then
    if before - place == 1 then
      lines[#lines + 1] = tr('You moved up 1 place.')
    else
      lines[#lines + 1] = tr('You moved up %d places.', before - place)
    end
  end
  return table.concat(lines, '\n')
end

-- The stock waitinglist.otui (250 x 170) holds 3 lines of infoLabel above its progress bar, as the stock 0x16 text
-- wraps to. Lines the text takes at about PER_LINE characters a line (UTF-8 characters, not bytes).
C.PER_LINE = 34
C.STOCK_LINES = 3
C.LINE_PX = 14
function C.lineCount(text)
  local n = 0
  for line in (text .. '\n'):gmatch('(.-)\n') do
    local chars = select(2, line:gsub('[^\128-\191]', ''))
    n = n + math.max(1, math.ceil(chars / C.PER_LINE))
  end
  return n
end

-- the window height that shows every line: the stock height, grown by a line height for each line past 3
function C.windowHeight(stockHeight, text)
  return stockHeight + C.LINE_PX * math.max(0, C.lineCount(text) - C.STOCK_LINES)
end

-- the English "Trying to reconnect in 10 seconds." is wider than the stock panel, which cut its end (seen in a client, 2026-12-25)
C.EXTRA_WIDTH = 28

function C.reset(state)
  state.place, state.at = nil, nil
end
