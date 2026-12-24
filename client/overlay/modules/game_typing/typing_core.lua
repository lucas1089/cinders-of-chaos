-- Pure rules of the typing sign (O1117; no client API), tested by typing_core_test.lua. Only the fact that somebody writes in
-- the local chat goes out, never a word of it: a command (/ or !) and any other channel say nothing.
TypingCore = {}
local C = TypingCore
C.POLL_MS = 250
C.REPEAT_MS = 3000   -- "still writing" is told again this often
C.IDLE_MS = 5000     -- no key for this long: no longer writing
C.SHOW_MS = 6500     -- a sign without news goes away after this long
C.STEP_MS = 280      -- one dot of the balloon
C.IMAGES = '/images/chaos/mapmarkers/' -- a folder, as the client pack's check wants (client/tools/slim_client.py)
C.WIDTH, C.HEIGHT = 24, 16

-- one look at the chat line -> true (say "writing"), false (say "stopped") or nil. st = {text, changed, told}; text nil: no
-- local chat line now
function C.look(st, text, now)
  text = type(text) == 'string' and text:gsub('^%s+', '') or ''
  if text ~= st.text then st.text, st.changed = text, now end
  local first = text:sub(1, 1)
  local writing = text ~= '' and first ~= '/' and first ~= '!' and now - (st.changed or now) < C.IDLE_MS
  if writing then
    if st.told and now - st.told < C.REPEAT_MS then return nil end
    st.told = now
    return true
  end
  if st.told then
    st.told = nil
    return false
  end
  return nil
end

-- the signs: list = {creature id -> ms until}
function C.apply(list, data, now)
  if type(data) ~= 'table' or type(data.i) ~= 'number' then return end
  list[data.i] = data.on == true and now + C.SHOW_MS or nil
end

function C.prune(list, now)
  local n = 0
  for i, t in pairs(list) do
    if now >= t then list[i] = nil else n = n + 1 end
  end
  return n
end

function C.image(now)
  return C.IMAGES .. 'typing_' .. (math.floor(now / C.STEP_MS) % 3 + 1)
end

-- the size on the screen, for a map drawn at `stretch`
function C.size(stretch)
  local s = math.max(0.75, math.min(1.5, stretch or 1))
  return math.floor(C.WIDTH * s + 0.5), math.floor(C.HEIGHT * s + 0.5)
end
