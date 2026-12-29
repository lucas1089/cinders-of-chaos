-- The toast logic of game_chaosnotify without client API (tested by notifyview_test.lua): which toast type a server
-- message kind shows (server data/scripts/chaos/notifications.lua ChaosNotify.send), the height of a toast, and the
-- single-slot waiting queue, message priorities and burst merging.

ChaosNotifyView = ChaosNotifyView or {}
local V = ChaosNotifyView

-- message kinds ({"action": kind, "message": "title: text"}) -> the toast type of notifications.lua NOTIFICATION_TYPES
V.MESSAGE_TYPES = {
  bounty = 'BOUNTY',
  newplayer = 'NEW_PLAYER',
  bestiary = 'BESTIARY',
  achievement = 'ACHIEVEMENT',
  bosspoints = 'BOSS_POINT',
  ascension = 'ASCENSION',
  market = 'MARKET',
  sale = 'SALE', -- a listing of the player sold (market.lua, orbexchange.lua): at once or "While you were away"
  seasonpass = 'SEASON_PASS',
  pact = 'PACT', -- the Chaos Pact (or the Pacto Completo) ends soon (pact.lua, O317)
  journey = 'JOURNEY',
  levelhint = 'LEVEL_HINT', -- the level band of a campaign zone (server campaign.lua): an ordinary toast, not "danger"
  invasion = 'INVASION',
  -- the world events (server worldevents.lua: the Wandering Merchant's shop, Chaos Storm, Golden Hour); they came as
  -- 'invasion' and showed INVASION with crossed axes (V35, seen in a client 2026-11-27)
  worldevent = 'WORLD_EVENT',
  cursedchest = 'CURSED_CHEST', -- a Cursed Chest rises, its hordes, its loot (server cursedchest.lua, O244)
  weeklychest = 'WEEKLY_CHEST', -- the Weekly Chest opens, the bonus roll (server weeklychest.lua, O261)
  milestone = 'MILESTONE', -- a level milestone every 100 levels from 800 (server milestones.lua, O378)
  newcard = 'NEW_CARD', -- a card new to the Deck of Cards (server cards.lua, O570)
  -- server instance_limits.lua: the warnings before an instance's time runs out (the Infinity Tower's two clocks, O484) and the
  -- waiting line's turn; before 2026-11-25 they came as 'achievement' and showed ACHIEVEMENT UNLOCKED
  timeleft = 'TIME_LEFT',
  yourturn = 'YOUR_TURN',
  spellquest = 'SPELL_QUEST',
  loothint = 'LOOT_HINT' -- once a character: loot stayed on the corpse, where the loot filter is (server lootfilter.lua, O1309)
}

function V.typeOfAction(action)
  return V.MESSAGE_TYPES[action]
end

V.BUTTON_TYPES = { PARTY_INVITE = true, CATACOMB_FREE = true }
V.HEIGHT = 110        -- a toast with up to four lines of text
V.BUTTON_HEIGHT = 140 -- a toast with Accept / Start buttons

function V.hasButtons(notificationType)
  return V.BUTTON_TYPES[notificationType] == true
end

function V.heightOf(notificationType)
  return V.hasButtons(notificationType) and V.BUTTON_HEIGHT or V.HEIGHT
end

-- The message starts TEXT_TOP below the top; under it there is room for the timer bar (or for the Accept / Start
-- buttons). A long message used to run under the bar in a fixed 110 px toast. The toast grows to fit the wrapped
-- text, up to MAX_HEIGHT; past that the text is cut and its full form goes in a tooltip.
V.TEXT_TOP = 28
-- the timer bar and its count (8 px margin, the 6 px well) and 10 px of air: with 18 the last line of a long
-- achievement toast sat on the bar (UI tour 2026-12-10); the label clips its text (notifications.otui `clipping`)
V.TEXT_BOTTOM = 24
V.BUTTON_TEXT_BOTTOM = 77 -- the answer buttons and the timer bar
V.MAX_HEIGHT = 260

-- textHeight: the wrapped message's height in pixels. Returns the toast height, the message label height and
-- whether the text had to be cut
function V.heightFor(notificationType, textHeight)
  local bottom = V.hasButtons(notificationType) and V.BUTTON_TEXT_BOTTOM or V.TEXT_BOTTOM
  local needed = V.TEXT_TOP + math.max(0, math.ceil(tonumber(textHeight) or 0)) + bottom
  local height = math.min(V.MAX_HEIGHT, math.max(V.heightOf(notificationType), needed))
  return height, height - V.TEXT_TOP - bottom, needed > V.MAX_HEIGHT
end

-- UI audit 2026-12-16: an achievement toast of four or five lines stayed 8 s top centre over the title rows and close
-- buttons of the windows. Every toast now stands top right in the strip under the minimap (V.toastPlace); a routine
-- one (an achievement, a task, a pass step: V.ROUTINE_TYPES, defined below) and the welcome toast are compact: at most
-- COMPACT_LINES lines of text (the rest in its tooltip), gone after COMPACT_MS. Invitations, events, invasions and
-- staff messages keep their length and time.
V.COMPACT_LINES = 2
V.COMPACT_MS = 4000
V.COMPACT_EXTRA = { NEW_PLAYER = true }

function V.isCompact(notificationType)
  if V.hasButtons(notificationType) then return false end
  return V.COMPACT_EXTRA[notificationType] == true or (V.ROUTINE_TYPES or {})[notificationType] == true
end

-- the time a toast shows: a compact one at most COMPACT_MS
function V.durationOf(notificationType, duration)
  duration = tonumber(duration) or V.COMPACT_MS
  if V.isCompact(notificationType) then return math.min(duration, V.COMPACT_MS) end
  return duration
end

-- a compact toast's height for the wrapped text (lineHeight a line): the toast, the label and whether it was cut
function V.compactHeightFor(textHeight, lineHeight)
  lineHeight = math.max(1, math.ceil(tonumber(lineHeight) or 13))
  local text = math.max(lineHeight, math.ceil(tonumber(textHeight) or 0))
  local most = lineHeight * V.COMPACT_LINES
  local label = math.min(text, most)
  return V.TEXT_TOP + label + V.TEXT_BOTTOM, label, text > most
end

-- the longest start of a text, whole words and '..', for which fits(text) is true: a label shorter than its text shows a
-- line sliced through its middle (UI tour 2026-12-22), so the text is cut and never the line. The whole text when it
-- fits; the first word when nothing does
function V.cutText(text, fits)
  text = tostring(text or '')
  if fits(text) then return text end
  local ends = {}
  for e in text:gmatch('%S+()') do ends[#ends + 1] = e - 1 end
  local function upTo(i) return (text:sub(1, ends[i]):gsub('[%s%p]+$', '')) .. '..' end
  if #ends == 0 then return text end
  local low, high = 1, #ends - 1
  while low < high do
    local mid = math.ceil((low + high) / 2)
    if fits(upTo(mid)) then low = mid else high = mid - 1 end
  end
  return upTo(low)
end

-- the reserved toast strip, top right: under the minimap when it stands at the top right of the screen (right edges
-- aligned), else under the menu bar at the right edge. Screen rects { x, y, width, height }; returns the toast's margin
-- from the root's right edge and its top margin from the root's top
V.STRIP_GAP = 6
function V.toastPlace(root, minimap, barBottom)
  root = type(root) == 'table' and root or { x = 0, y = 0, width = 0, height = 0 }
  local rx, ry, rw = tonumber(root.x) or 0, tonumber(root.y) or 0, tonumber(root.width) or 0
  local m = type(minimap) == 'table' and minimap or nil
  if m and (tonumber(m.width) or 0) > 0 and (tonumber(m.height) or 0) > 0 and m.x + m.width >= rx + rw - 48
      and m.y <= ry + 60 then
    return math.max(0, rx + rw - (m.x + m.width)), m.y + m.height + V.STRIP_GAP - ry
  end
  local top = tonumber(barBottom) and (barBottom + V.STRIP_GAP - ry) or V.STRIP_GAP
  return 8, math.max(V.STRIP_GAP, top)
end

-- the fixed side panel (game_sidepanel, O1199) fills the place under the minimap: the toast stands left of the panel, from
-- its top. root, panel: screen rects; returns the margins as V.toastPlace
function V.toastBeside(root, panel)
  return math.max(0, root.x + root.width - panel.x + V.STRIP_GAP), math.max(V.STRIP_GAP, panel.y - root.y)
end

-- the waiting queue: at most `max` toasts wait (a login can bring many at once); when it is full the oldest one
-- without buttons gives way (an invitation is kept). Returns the toast dropped, if any
V.QUEUE_MAX = 12

function V.enqueue(queue, item, max)
  max = max or V.QUEUE_MAX
  queue[#queue + 1] = item
  if #queue <= max then return nil end
  local drop = 1
  for i, q in ipairs(queue) do
    if not V.hasButtons(q.notificationType) then drop = i; break end
  end
  return table.remove(queue, drop)
end

-- F49 (O775, seen in a client): a fast hunt piled the toasts up. Per kill the server can send a bestiary stage, a bounty
-- halfway / done, a season pass challenge, a kill task, a battle pass mission, a new card and an achievement; every one
-- was its own toast of 7-10 s, three shown and twelve waiting, so the column never emptied. Now these ROUTINE toasts
-- merge: a new one joins the toast of its own type that waits in the queue (or the one shown, during its first
-- MERGE_SHOWN_MS). All other messages keep their order ahead of routine updates.
-- the parent of a toast: the root widget, so a toast stands above every window on the root (a toast in the game panel
-- stayed behind them: UI tour 2026-12-10, the "New Adventurer" toast half behind the Spellbook); the game panel only
-- when there is no root yet
function V.toastParent(root, gamePanel)
  if root ~= nil then return root end
  return gamePanel
end

-- a toast never takes the keyboard (Discord bug 4, "Mensagem de server save trava o movimento por teclado"): the engine
-- focuses a new focusable child of its parent, so a toast made on the root took the root's focus from the game panel,
-- and its setFocusable(false) gave it to another root child: the walk keys of the game panel went dead until a click on
-- the map. make() builds the widget; the parent's focused child of before is focused again when it changed.
function V.keepFocus(parent, make, reason)
  local before = parent and parent.getFocusedChild and parent:getFocusedChild() or nil
  local w = make()
  if before ~= nil and parent:getFocusedChild() ~= before and not before:isDestroyed() then
    parent:focusChild(before, reason)
  end
  return w
end

V.ROUTINE_TYPES = { BESTIARY = true, BOUNTY = true, SEASON_PASS = true, TASK_COMPLETE = true, BATTLE_PASS = true,
  NEW_CARD = true, ACHIEVEMENT = true }
V.MERGE_LINES = 3
V.MERGE_SHOWN_MS = 3000

function V.isRoutine(notificationType)
  return V.ROUTINE_TYPES[notificationType] == true
end

-- target takes item's message: lines newest first, the count of all merged messages, the newest monster look
function V.merge(target, item)
  target.lines = target.lines or { target.message }
  target.count = (target.count or 1) + 1
  table.insert(target.lines, 1, item.message)
  while #target.lines > V.MERGE_LINES do table.remove(target.lines) end
  if item.monsterLookType then target.monsterLookType = item.monsterLookType end
  return target
end

-- the text of a merged toast; moreFmt: "+%d more" (translated by the caller)
function V.mergedText(target, moreFmt)
  local lines = target.lines or { target.message }
  local text = table.concat(lines, '\n')
  local more = (target.count or #lines) - #lines
  if more > 0 then text = text .. '\n' .. string.format(moreFmt or '+%d more', more) end
  return text
end

-- the queue is full: the oldest routine toast gives way first, then the oldest without buttons (V.enqueue's rule)
local function trim(queue, max)
  max = max or V.QUEUE_MAX
  if #queue <= max then return nil end
  for i, q in ipairs(queue) do
    if V.isRoutine(q.notificationType) then return table.remove(queue, i) end
  end
  for i, q in ipairs(queue) do
    if not V.hasButtons(q.notificationType) then return table.remove(queue, i) end
  end
  return table.remove(queue, 1)
end

-- queue: the waiting toasts; shown: {{data = the shown toast's data, shownAt = ms}, ...}; item: the new toast; now: ms.
-- Returns how it went: 'shown', entry (merged into a shown toast: refresh it), 'queued', data (merged into a waiting
-- one) or 'new', dropped (added to the queue; dropped is the toast that gave way, if any)
function V.admit(queue, shown, item, now, max)
  local kind = item.notificationType
  if not V.isRoutine(kind) then
    local pos = #queue + 1
    for i, q in ipairs(queue) do
      if V.isRoutine(q.notificationType) then pos = i; break end
    end
    table.insert(queue, pos, item)
    return 'new', trim(queue, max)
  end
  now = tonumber(now) or 0
  for _, e in ipairs(shown or {}) do
    if e.data and e.data.notificationType == kind and now - (tonumber(e.shownAt) or 0) < V.MERGE_SHOWN_MS then
      V.merge(e.data, item)
      return 'shown', e
    end
  end
  for i = #queue, 1, -1 do
    if queue[i].notificationType == kind then
      V.merge(queue[i], item)
      return 'queued', queue[i]
    end
  end
  queue[#queue + 1] = item
  return 'new', trim(queue, max)
end


-- O401 (owner 2026-11-04): on a phone the toasts took too much of the small screen. Only the toasts that wait for an
-- answer (a party invite, a free catacomb with its Start button) are shown there; the rest are dropped.
V.PHONE_TYPES = { PARTY_INVITE = true, CATACOMB_FREE = true }

function V.showOnPhone(notificationType)
  return V.PHONE_TYPES[notificationType] == true
end

-- V12 (seen in a client 2026-11-25): the danger window of the hunt warnings sat 40 px under the top of the map panel, but
-- the map panel can reach above the screen (a 1280 x 720 window: map at y -65), so the window began at y -25 and its
-- DANGER header was cut off. Its top is now measured from the visible top of the map (never above the game root) and
-- kept below the menu bar when that is in the way. All values are screen y; the result is the margin from the root's top.
--   rootY     the root panel's top     mapY   the map panel's top     barBottom   the menu bar's bottom (nil: none shown)
V.DANGER_GAP = 40
V.DANGER_BAR_GAP = 6

function V.dangerTop(rootY, mapY, barBottom, gap)
  rootY = tonumber(rootY) or 0
  gap = tonumber(gap) or V.DANGER_GAP
  local top = math.max(rootY, tonumber(mapY) or rootY) + gap
  if tonumber(barBottom) then
    top = math.max(top, barBottom + V.DANGER_BAR_GAP)
  end
  return top - rootY
end

-- UI revamp batch 1: a toast is the kit toast plate (client_chaos_theme chaos_kit.otui ChaosKitToast*, a stripe on its
-- left in the tone) with the title in a kit token. TITLE[type] is the title's token; the plate's row in the kit toast
-- sheet (info, success, warning, danger) follows the title. Types not listed are gold (warning).
V.TITLE = {
  ACHIEVEMENT = 'bar.xp',
  INVASION = 'danger.text',
  CURSED_CHEST = 'tint.veiled',
  TIME_LEFT = 'accent', PACT = 'accent', SEASON_PASS = 'accent', JOURNEY = 'accent',
}
V.PLATE_ROW = { info = 0, success = 24, warning = 48, danger = 72 }
V.PLATE_OF = { ['bar.xp'] = 'success', ['danger.text'] = 'danger', ['tint.veiled'] = 'info', accent = 'warning',
  warning = 'warning' }
-- each token's own hex: the fallback when the kit is not loaded (tests)
V.TOKEN_HEX = { warning = '#e3c04f', ['bar.xp'] = '#3fb8a8', ['danger.text'] = '#f07a66', ['tint.veiled'] = '#b48cff',
  accent = '#ec8233' }

-- the toast's look: title token, its colour (kit, else the token's hex) and the plate's image clip "0 y 24 24"
function V.tone(notificationType)
  local token = V.TITLE[notificationType] or 'warning'
  local K = rawget(_G, 'ChaosKit')
  local color = K and K.color(token, V.TOKEN_HEX[token]) or V.TOKEN_HEX[token]
  local row = V.PLATE_ROW[V.PLATE_OF[token] or 'warning']
  return { token = token, color = color, clip = '0 ' .. row .. ' 24 24' }
end
