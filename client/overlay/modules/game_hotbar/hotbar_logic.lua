-- Pure rules of the central hotbar (client/MANIFEST.md "Floating chat and central hotbar (O414)"; hotbar_test.lua):
-- the size of the bar from the slot count, the scale and the globes, fitting it into a window, its place and the drag,
-- which slot of the first action bar goes where, the cooldown number, the event line above the slots, the saved
-- settings. Global HotbarLogic. The geometry numbers are the size of the art drawn by tools/gen_hotbar_art.py, which
-- checks them (--check).
HotbarLogic = {}
local L = HotbarLogic

local function tr(s, ...) local g = (rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr) if g then return g(s, ...) end if select('#', ...) > 0 then return string.format(s, ...) end return s end -- i18n (client_chaos_locale)

-- ------------------------------------------------------------------ art geometry (unscaled pixels)
L.SLOT_FRAME = 44      -- frame of one slot (the base button, 36 px, sits inside it)
L.BUTTON = 36
L.SLOT_GAP = 4
L.KEY_W = 30           -- the key label box under a slot
L.KEY_H = 14
L.KEY_BORDER = 4
L.SOCKET = 56          -- standalone circular side pods (covering the 36 px square button with transparent outer corners)
L.SOCKET_WINDOW = 34   -- the round window of the ring over a side slot (smaller than BUTTON: the base button's square frame stays behind the ring)
L.SOCKET_GAP = 16      -- detached pod <-> main 1-8 bar body
L.BODY_H = 84          -- the iron frame
L.BODY_BORDER = 20
L.CAP_CLOSED_W = 26    -- an end without a globe
L.CAP_OPEN_W = 22
L.PAD_X = 12           -- main bar inner edge <-> first/last slot
L.SLOT_TOP = 14        -- body top <-> slot frame top
L.LINE_H = 14          -- the event line above the body
L.ORB_BASE = 110       -- diameter of a globe at 100%
L.ORB_PAD = 6          -- globe <-> bar
L.BOTTOM_GAP = 4       -- bar <-> window's bottom edge
L.CORNER_BUTTON = 22   -- the round chat and gear buttons over the bar's right end (art size)
L.CORNER_GAP = 2       -- their bottom edge <-> the slot frames' top edge
L.CORNER_SPACING = 4   -- chat button <-> gear button

-- ------------------------------------------------------------------ options
L.COUNTS = { 6, 8, 10, 12 }
L.DEFAULT_COUNT = 8
L.SCALE_MIN = 75
L.SCALE_MAX = 125
L.SCALE_STEP = 5
L.DEFAULT_SCALE = 80   -- smaller since owner 2026-12-17: at 1280 px the chat fits beside the bar
L.OLD_DEFAULT_SCALE = 100 -- a bar saved before SIZE_VERSION at this scale was never chosen: it takes the new default
L.SIZE_VERSION = 2
L.FIT_MIN_SCALE = 60   -- a window too small for the wanted bar shrinks it to this, then drops slots
L.FIT_MIN_COUNT = 4
L.SOCKET_SLOTS = { potion = 13, utility = 14 } -- slots of the first action bar, past the 12 that can be shown
L.SOCKET_KEYS = { potion = 'Q', utility = 'E' }  -- shown when the slot has no hotkey of its own
L.NODE = 'chaos_hotbar'
L.SNAP = 10

local function num(v)
  v = tonumber(v)
  if v and v == v and v ~= math.huge and v ~= -math.huge then return v end
  return nil
end

local function round(v) return math.floor(v + 0.5) end

function L.clampScale(v)
  v = num(v) or L.DEFAULT_SCALE
  v = round(v / L.SCALE_STEP) * L.SCALE_STEP
  return math.max(L.SCALE_MIN, math.min(L.SCALE_MAX, v))
end

-- the nearest allowed slot count (6, 8, 10 or 12)
function L.clampCount(v)
  v = num(v)
  if not v then return L.DEFAULT_COUNT end
  local best, bd = L.COUNTS[1], math.huge
  for _, c in ipairs(L.COUNTS) do
    local d = math.abs(c - v)
    if d < bd then best, bd = c, d end
  end
  return best
end

-- ------------------------------------------------------------------ size
-- opts: count, scale (percent), globes (boolean). Every length is rounded to whole pixels at that scale.
function L.metrics(opts)
  opts = opts or {}
  -- raw: no option clamps (what fit may give back is under the option range)
  local count = opts.raw and math.floor(num(opts.count) or L.DEFAULT_COUNT) or L.clampCount(opts.count)
  local pct = opts.raw and (num(opts.scale) or 100) or L.clampScale(opts.scale)
  local s = pct / 100
  local globes = opts.globes ~= false
  local function px(v) return round(v * s) end
  local m = { count = count, scale = pct, globes = globes }
  m.slot, m.gap, m.button = px(L.SLOT_FRAME), px(L.SLOT_GAP), px(L.BUTTON)
  m.pitch = m.slot + m.gap
  m.socket, m.socketGap, m.pad = px(L.SOCKET), px(L.SOCKET_GAP), px(L.PAD_X)
  m.keyW, m.keyH = px(L.KEY_W), px(L.KEY_H)
  m.bodyH, m.lineH, m.slotTop = px(L.BODY_H), px(L.LINE_H), px(L.SLOT_TOP)
  m.orb = globes and round(L.ORB_BASE * s) or 0
  m.capW = globes and (m.orb + px(L.ORB_PAD)) or 0
  m.bodyCap = globes and 0 or px(L.CAP_CLOSED_W)
  m.cellsW = count * m.slot + (count - 1) * m.gap
  m.bodyW = 2 * (m.bodyCap + m.pad) + m.cellsW
  m.innerW = m.bodyW + 2 * (m.socket + m.socketGap)
  m.width = m.innerW + 2 * m.capW
  -- the globes rise over the body when they are taller than it
  m.height = math.max(m.lineH + m.bodyH, m.orb)
  m.bodyTop = m.height - m.bodyH
  -- x of the parts from the bar's left edge
  m.socketLX = m.capW
  m.bodyX = m.socketLX + m.socket + m.socketGap
  m.slotsX = m.bodyX + m.bodyCap + m.pad
  m.socketRX = m.bodyX + m.bodyW + m.socketGap
  m.slotY = m.bodyTop + m.slotTop
  m.socketY = m.slotY + math.floor((m.slot - m.socket) / 2)
  m.window = round(L.SOCKET_WINDOW * s)
  m.keyY = m.slotY + m.slot - round(4 * s)
  m.lineY = m.bodyTop - m.lineH
  return m
end

-- The ring over a side slot (Q, E; art hotbar_ring.png, drawn over the base button, which is a square): its square canvas
-- is the socket, centred on the button, and its round window must be no wider than the button, so the button's own frame
-- and corners lie under the ring and the circle is what the player sees. Returns the ring's rectangle (from the bar's left
-- edge and top) and whether the button is covered at these metrics (every scale of the options and of a fitted bar).
function L.ring(m, socketX)
  local pad = round((m.socket - m.button) / 2)
  return { x = socketX, y = m.socketY, size = m.socket, window = m.window,
           covers = m.window <= m.button and m.socket >= m.button and pad >= 0 }
end

-- which slot a right click means (O1205, owner 2026-12-28): the base button covers 36 of a slot's 44 px and nothing of its
-- key box, so a click on the slot's edge, on its number or between two slots opened the layout menu. A slot is its whole
-- column now, from the top of the bar's body to its bottom, half the gap on each side. `x`, `y` are from the bar's left and
-- top edge, `list` the cells (kind, x). nil off the slots (the ends of the bar, the globes, over the body): the layout menu.
function L.slotAt(x, y, list, m)
  x, y = num(x), num(y)
  if not x or not y or y < m.bodyTop or y >= m.height then return nil end
  for i, c in ipairs(list or {}) do
    local isSlot = c.kind == 'slot'
    local left = c.x - (isSlot and m.gap / 2 or 0)
    if x >= left and x < left + (isSlot and m.pitch or m.socket) then return i end
  end
  return nil
end

-- The round chat and gear buttons over the right end of the bar: size, top (from the bar's top edge) and the right
-- margins (from the bar's right edge) of the gear and the chat button. They end CORNER_GAP above the top of the slot
-- frames, so a square frame never covers a round button (they used to end exactly on the frames' top at 100% and ran
-- into them below that: the frames start 14 px under the body's top at 100% but 11 px at 75%, the buttons stayed 22 px).
-- A bar with little room above its slots draws them smaller (no less than 12 px).
function L.cornerButtons(m)
  local size = math.max(12, math.min(L.CORNER_BUTTON, m.slotY - L.CORNER_GAP))
  local right = m.width - (m.bodyX + m.bodyW) + m.bodyCap + m.pad
  return { size = size, top = math.max(0, m.slotY - L.CORNER_GAP - size), gearRight = right,
           chatRight = right + size + L.CORNER_SPACING }
end

-- The options that fit `available` pixels of width: the scale goes down in steps to FIT_MIN_SCALE first, then
-- the slot count down by 2 (never under FIT_MIN_COUNT). Returns the fitted options, whether anything was cut, and
-- the bar's metrics for them (a fitted bar is under the option range, so use these, not metrics(opts)).
function L.fit(opts, available)
  opts = opts or {}
  local o = { count = L.clampCount(opts.count), scale = L.clampScale(opts.scale), globes = opts.globes ~= false }
  available = num(available) or math.huge
  local cut = false
  local function size() return L.metrics({ count = o.count, scale = o.scale, globes = o.globes, raw = true }) end
  while size().width > available and o.scale > L.FIT_MIN_SCALE do
    o.scale = math.max(L.FIT_MIN_SCALE, o.scale - L.SCALE_STEP)
    cut = true
  end
  while size().width > available and o.count - 2 >= L.FIT_MIN_COUNT do
    o.count = o.count - 2
    cut = true
  end
  return o, cut, size()
end

-- ------------------------------------------------------------------ place
-- Place the bar sideways and up.
--   regionLeft, regionRight  the full game root, including the area behind side panels
--   width, height            the bar
--   x                        left edge from regionLeft; nil = centred in the region
--   lift                     pixels over the window's bottom gap
--   windowHeight
-- Returns { left, top-lift-clamped lift, x (nil when centred), centredLeft, bottom (distance of the bar's bottom
-- edge from the window's bottom edge) }.
function L.place(p)
  local left = math.floor(num(p.regionLeft) or 0)
  local right = math.max(left, math.floor(num(p.regionRight) or left))
  local width = math.floor(num(p.width) or 0)
  local centred = left + math.floor((right - left - width) / 2)
  local x = num(p.x)
  local at = x and (left + math.floor(x)) or centred
  at = math.max(left, math.min(math.max(left, right - width), at))
  local maxLift = math.max(0, math.floor((num(p.windowHeight) or 0) - (num(p.height) or 0) - L.BOTTOM_GAP))
  local lift = math.max(0, math.min(maxLift, math.floor(num(p.lift) or 0)))
  return { left = at, lift = lift, x = x and (at - left) or nil, centredLeft = centred,
           bottom = L.BOTTOM_GAP + lift }
end

-- the bottom margin of the base status line (game_textmessage statusLabel: cancel and failure texts such as "That loot
-- belongs to someone else for 25 more seconds.") so it sits just above the bar, not behind it (V41, 2026-11-27: the line
-- was drawn at 10 px from the bottom, under the bar, and no refusal could be read)
L.STATUS_GAP = 4
function L.statusMargin(place, height)
  return math.floor((num(place and place.bottom) or 0) + (num(height) or 0) + L.STATUS_GAP)
end

-- the place while the bar is dragged by its handle: where it was at the press plus the mouse travel
-- (start = { left, lift, mouseX, mouseY })
function L.dragPlace(start, mouseX, mouseY, regionLeft)
  local dx = math.floor((num(mouseX) or 0) - (num(start.mouseX) or 0))
  local dy = math.floor((num(mouseY) or 0) - (num(start.mouseY) or 0))
  return (num(start.left) or 0) + dx - (num(regionLeft) or 0), math.max(0, (num(start.lift) or 0) - dy)
end

-- at the end of a move: back to the centre (x nil) when within SNAP of it, onto the bottom when within SNAP
function L.snap(place)
  local x = place.x
  if x == nil or math.abs(place.left - place.centredLeft) <= L.SNAP then x = nil end
  local lift = place.lift
  if lift <= L.SNAP then lift = 0 end
  return x, lift
end

function L.rect(placed, m, windowHeight)
  return { x = placed.left, y = (num(windowHeight) or 0) - placed.bottom - m.height, width = m.width, height = m.height }
end

function L.overlap(a, b)
  if not a or not b then return false end
  return a.x < b.x + b.width and b.x < a.x + a.width and a.y < b.y + b.height and b.y < a.y + a.height
end

-- ------------------------------------------------------------------ slots of the first action bar
-- the slot buttons in slot order. The base names them "<bar>.<slot>" (1.1 .. 1.50); the hotbar moves them inside their
-- parent (potion socket first, then the shown slots, the utility socket, the rest), so after a death (a fast relog) the
-- children came back in that moved order and slot 13 was read as slot 11: the bar showed F11, an empty slot, F1..F7 and
-- F12 (seen in a client 2026-11-27, V34). Sorted by the slot number of the id; a list with an id that is not of that
-- form stays as it is. idOf(button) -> id
function L.sortSlots(list, idOf)
  if type(list) ~= 'table' then return list end
  local keyed = {}
  for i, b in ipairs(list) do
    local id = idOf and idOf(b)
    local n = type(id) == 'string' and tonumber(id:match('^%d+%.(%d+)$')) or nil
    if not n then return list end
    keyed[i] = { n = n, i = i, b = b }
  end
  table.sort(keyed, function(a, b) if a.n ~= b.n then return a.n < b.n end return a.i < b.i end)
  local out = {}
  for i, k in ipairs(keyed) do out[i] = k.b end
  return out
end

-- total: slots the bar has. Returns { shown = {1..count}, potion = index | nil, utility = index | nil, hidden = list }.
-- The sockets use slots 13 and 14 whatever the count is, so a slot never changes its spell when the count changes.
function L.slotPlan(total, count)
  total = math.max(0, math.floor(num(total) or 0))
  count = math.max(1, math.floor(num(count) or L.DEFAULT_COUNT)) -- a fitted bar may have fewer than 6
  local plan = { shown = {}, hidden = {} }
  local socket = {}
  for kind, idx in pairs(L.SOCKET_SLOTS) do
    if idx <= total then plan[kind] = idx socket[idx] = true end
  end
  for i = 1, total do
    if i <= count and i <= total then plan.shown[#plan.shown + 1] = i
    elseif not socket[i] then plan.hidden[#plan.hidden + 1] = i end
  end
  return plan
end

-- the label of a key box: the slot's own hotkey text, the socket's default key, or empty
function L.keyLabel(hotkey, socketKind)
  local t = type(hotkey) == 'string' and hotkey:gsub('^%s+', ''):gsub('%s+$', '') or ''
  if t ~= '' then
    t = t:gsub('Shift%+', 'S+'):gsub('Ctrl%+', 'C+'):gsub('Alt%+', 'A+')
    if #t > 5 then t = t:sub(1, 5) end
    return t
  end
  return socketKind and L.SOCKET_KEYS[socketKind] or ''
end

-- ------------------------------------------------------------------ default keys (owner: hotkeys 1-8 by default)
-- The base hotkey sets (Options.array.hotkeyOptions.hotkeySets[name].chatOn / .chatOff, lists of
-- { actionsetting = { action = 'TriggerActionButton_<bar>.<slot>' }, keysequence = 'F1' }) give the slots of the first
-- bar the stock keys F1..F12. Slots 1..8 get the number keys, slots 13 and 14 (the sockets) get Q and E. Only the
-- "Chat Off" list is touched: that is the mode where the movement keys work. In "Chat On" the keys go to the chat line,
-- so the digits and letters must stay free there; its F keys stay (the F keys work in both modes).
-- Rule per default, in one set, one time (the caller keeps the done flag per set):
--   a slot with the stock key (or a blank one) gets the new key; a slot with no entry gets it (fresh set);
--   a slot with any other key keeps it (the player's own choice, never replaced);
--   a key held by another entry is not taken, except Go North-West / Go North-East (Q and E of the stock walking
--   set): their entries are dropped, desktop diagonals use WASD chords.
L.DEFAULT_KEY_SLOTS = {
  { slot = 1, key = '1', stock = 'F1' }, { slot = 2, key = '2', stock = 'F2' }, { slot = 3, key = '3', stock = 'F3' },
  { slot = 4, key = '4', stock = 'F4' }, { slot = 5, key = '5', stock = 'F5' }, { slot = 6, key = '6', stock = 'F6' },
  { slot = 7, key = '7', stock = 'F7' }, { slot = 8, key = '8', stock = 'F8' },
  { slot = L.SOCKET_SLOTS.potion, key = L.SOCKET_KEYS.potion }, { slot = L.SOCKET_SLOTS.utility, key = L.SOCKET_KEYS.utility },
}
L.KEY_STEAL_ACTIONS = { GoNorthWest = true, GoNorthEast = true }
L.KEYS_NODE = 'chaos_hotbar_keys'

local function lower(v) return type(v) == 'string' and v:lower() or nil end

-- Applies the default keys to one chatOff list of a bar (barNumber 1 = the first bottom bar). Returns true when the
-- list changed, then the slots left alone because another entry holds their key.
function L.applyDefaultKeys(list, barNumber)
  if type(list) ~= 'table' then return false, {} end
  barNumber = math.floor(num(barNumber) or 1)
  local changed, skipped = false, {}
  for _, d in ipairs(L.DEFAULT_KEY_SLOTS) do
    local action = 'TriggerActionButton_' .. barNumber .. '.' .. d.slot
    local entry
    for _, e in ipairs(list) do
      local a = type(e) == 'table' and type(e.actionsetting) == 'table' and e.actionsetting.action
      if a == action and not e.secondary then entry = e break end
    end
    local want = lower(d.key)
    local current = entry and lower(entry.keysequence) or ''
    local replace = entry == nil or current == '' or (d.stock ~= nil and current == lower(d.stock))
    if replace and current ~= want then
      local holders, blocked = {}, false
      for i, e in ipairs(list) do
        if e ~= entry and type(e) == 'table' and lower(e.keysequence) == want then
          local a = type(e.actionsetting) == 'table' and e.actionsetting.action
          if a and L.KEY_STEAL_ACTIONS[a] and not e.secondary then holders[#holders + 1] = i else blocked = true end
        end
      end
      if blocked then
        skipped[#skipped + 1] = d.slot
      else
        for k = #holders, 1, -1 do table.remove(list, holders[k]) end
        if entry then entry.keysequence = d.key
        else list[#list + 1] = { actionsetting = { action = action }, keysequence = d.key } end
        changed = true
      end
    end
  end
  return changed, skipped
end

-- applyDefaultKeys over the chatOff list of every hotkey set not yet in `done` ({ [setName] = true }, kept by the caller
-- in g_settings node L.KEYS_NODE; a key the player clears later stays cleared). Returns: the set named `current` changed,
-- any set changed, the updated done table.
function L.applyToSets(sets, done, current, barNumber)
  done = type(done) == 'table' and done or {}
  local anyChanged, currentChanged = false, false
  if type(sets) ~= 'table' then return false, false, done end
  for name, set in pairs(sets) do
    if type(set) == 'table' and type(set.chatOff) == 'table' and not done[name] then
      if L.applyDefaultKeys(set.chatOff, barNumber) then
        anyChanged = true
        if name == current then currentChanged = true end
      end
      done[name] = true
    end
  end
  return currentChanged, anyChanged, done
end

-- ------------------------------------------------------------------ default Q/E potions
L.EVERFULL_HEALTH_ID = 38645
L.EVERFULL_MANA_ID = 38649
L.DEFAULT_SOCKET_ITEMS = {
  { slot = L.SOCKET_SLOTS.potion, itemId = L.EVERFULL_HEALTH_ID, useType = 'UseOnYourself' },
  { slot = L.SOCKET_SLOTS.utility, itemId = L.EVERFULL_MANA_ID, useType = 'UseOnYourself' },
}
L.POTIONS_NODE = 'chaos_hotbar_potions'

function L.hasMappingAction(entry)
  local a = type(entry) == 'table' and type(entry.actionsetting) == 'table' and entry.actionsetting or nil
  if not a then return false end
  if (tonumber(a.useObject) or 0) > 0 then return true end
  if type(a.chatText) == 'string' and a.chatText ~= '' then return true end
  if a.passiveAbility ~= nil and a.passiveAbility ~= '' then return true end
  if type(a.equipmentPreset) == 'table' and next(a.equipmentPreset) ~= nil then return true end
  if type(a.multiActions) == 'table' and #a.multiActions > 0 then return true end
  return false
end

function L.applyDefaultSocketItems(mappings, barNumber)
  if type(mappings) ~= 'table' then return false end
  barNumber = math.floor(num(barNumber) or 1)
  local changed = false
  for _, d in ipairs(L.DEFAULT_SOCKET_ITEMS) do
    local existing
    for _, e in ipairs(mappings) do
      if type(e) == 'table' and e.actionBar == barNumber and e.actionButton == d.slot then
        existing = e
        break
      end
    end
    if not L.hasMappingAction(existing) then
      local setting = {
        useObject = d.itemId,
        useType = d.useType,
        upgradeTier = 0,
        useEquipSmartMode = false,
      }
      if existing then
        existing.actionsetting = setting
      else
        mappings[#mappings + 1] = { actionBar = barNumber, actionButton = d.slot, actionsetting = setting }
      end
      changed = true
    end
  end
  return changed
end

function L.applySocketItemsToSets(sets, done, current, barNumber)
  done = type(done) == 'table' and done or {}
  local anyChanged, currentChanged = false, false
  if type(sets) ~= 'table' then return false, false, done end
  for name, set in pairs(sets) do
    if type(set) == 'table' and not done[name] then
      if type(set.actionBarOptions) ~= 'table' then set.actionBarOptions = {} end
      if type(set.actionBarOptions.mappings) ~= 'table' then set.actionBarOptions.mappings = {} end
      if L.applyDefaultSocketItems(set.actionBarOptions.mappings, barNumber) then
        anyChanged = true
        if name == current then currentChanged = true end
      end
      done[name] = true
    end
  end
  return currentChanged, anyChanged, done
end

-- ------------------------------------------------------------------ cooldown number
-- The big number on a slot: whole seconds left rounded up, one decimal under 2 s, "1m" from 60 s, nothing without a
-- cooldown. Also the dark fill's share (0..1, the part still to wait).
function L.cooldown(durationMs, elapsedMs)
  local d, e = num(durationMs) or 0, num(elapsedMs) or 0
  if d <= 0 or e >= d then return '', 0 end
  local left = d - math.max(0, e)
  local share = math.min(1, left / d)
  if left >= 60000 then return math.ceil(left / 60000) .. 'm', share end
  if left < 2000 then return string.format('%.1f', math.ceil(left / 100) / 10), share end
  return tostring(math.ceil(left / 1000)), share
end

-- ------------------------------------------------------------------ the event line
L.EVENT_SHOW_MS = 4000  -- full for this long
L.EVENT_FADE_MS = 1000  -- then it fades out (5 s in all)

-- A game message as a short event, or nil: "Loot of a rat: 3 gold coins" -> "Gained 3 gold coins",
-- "You advanced to Level 120" -> "Level 120". Anything else is no event.
function L.eventFromMessage(text)
  if type(text) ~= 'string' then return nil end
  local items = text:match('^[Ll]oot of [^:]*:%s*(.+)$') or text:match('^[Ll]oot de [^:]*:%s*(.+)$') -- the server's pt-BR line
  if items then
    if items:lower():find('^nothing%.?$') or items:lower():find('^nada%.?$') then return nil end
    items = items:gsub('%.$', '')
    if #items > 60 then items = items:sub(1, 57) .. '...' end
    return tr('Gained %s', items)
  end
  local lvl = text:match('[Aa]dvanced from Level %d+ to Level (%d+)') or text:match('[Aa]dvanced to [Ll]evel (%d+)')
  if lvl then return tr('Level %d', tonumber(lvl)) end
  return nil
end

-- state of the line: { text, at } ; the newest event replaces the one before
function L.pushEvent(state, text, now)
  state = state or {}
  if type(text) == 'string' and text ~= '' then state.text, state.at = text, num(now) or 0 end
  return state
end

-- text and opacity (0..1) of the line at `now`
function L.eventLine(state, now)
  if not state or not state.text then return '', 0 end
  local age = (num(now) or 0) - (state.at or 0)
  if age < 0 or age >= L.EVENT_SHOW_MS + L.EVENT_FADE_MS then return '', 0 end
  if age <= L.EVENT_SHOW_MS then return state.text, 1 end
  return state.text, 1 - (age - L.EVENT_SHOW_MS) / L.EVENT_FADE_MS
end

-- ------------------------------------------------------------------ settings
-- the saved options of one character (g_settings node L.NODE) with every value clamped; defaults for a new one
function L.settingsFor(saved, name)
  local e = type(saved) == 'table' and name and saved[name] or nil
  if type(e) ~= 'table' then e = {} end
  local globes = e.globes
  if globes == 'false' or globes == 0 then globes = false end
  local scale = e.scale
  if num(e.v) ~= L.SIZE_VERSION and (scale == nil or num(scale) == L.OLD_DEFAULT_SCALE) then scale = L.DEFAULT_SCALE end
  return { count = L.clampCount(e.count), scale = L.clampScale(scale), globes = globes ~= false,
           x = num(e.x) and math.floor(num(e.x)) or nil, lift = math.max(0, math.floor(num(e.lift) or 0)) }
end

function L.store(saved, name, s)
  saved = type(saved) == 'table' and saved or {}
  if not name then return saved end
  saved[name] = { v = L.SIZE_VERSION, count = L.clampCount(s.count), scale = L.clampScale(s.scale), globes = s.globes ~= false,
                  x = s.x and math.floor(s.x) or nil, lift = math.max(0, math.floor(num(s.lift) or 0)) }
  return saved
end

-- the diameter of the globes for the docked bar (game_shaderfx scales its art to it)
function L.orbDiameter(scale)
  return round(L.ORB_BASE * (L.clampScale(scale) / 100))
end

-- ------------------------------------------------------------------ finding the base bar (Death and re-login, 2026-11-09)
L.BAR_ID = 'actionbar.1'   -- the id game_actionbar gives its first bottom bar (createActionBars)
L.MIN_BAR_SLOTS = 6
L.ADOPT_FAST_TRIES = 70    -- 300 ms apart (21 s), then every ADOPT_SLOW_MS for as long as the layout is on
L.ADOPT_FAST_MS = 300
L.ADOPT_SLOW_MS = 2000

-- candidates: the children of gameBottomActionPanel as { id, slots, shown } where `shown` is the bar's OWN visible flag
-- (isExplicitlyVisible), never the effective one: the panel is hidden while the hotbar runs and a bar given back to it
-- reads invisible, so the second login of a client never found its bar. Returns the index to adopt: the bar with the
-- base id when it is shown and has slots, else the first shown bar with enough slots, else nil.
function L.pickBar(candidates)
  local first
  for i, e in ipairs(candidates or {}) do
    if e.shown and (tonumber(e.slots) or 0) >= L.MIN_BAR_SLOTS then
      if e.id == L.BAR_ID then return i end
      first = first or i
    end
  end
  return first
end

-- ms before adopt try number `tries` (0 is the first): quick at first, slow forever after (the bars of a login that
-- is slow to build must still be found; the old rule gave up after 21 s and left the frame half built)
function L.adoptDelay(tries)
  if (tonumber(tries) or 0) < L.ADOPT_FAST_TRIES then return L.ADOPT_FAST_MS end
  return L.ADOPT_SLOW_MS
end

-- whether the adopted bar was lost: destroyed, or no longer inside the hotbar's frame (the base took it back)
function L.barLost(barAlive, barParent, frame)
  return not barAlive or barParent ~= frame
end

-- the panel the base bar goes back to lays its children out by anchors (UIAnchorLayout): only then may the bar fill it.
-- panel: a widget or a fake with getLayout(); a layout without a class name counts as anchors (the engine's default)
function L.usesAnchors(panel)
  if not panel or type(panel.getLayout) ~= 'function' then return false end
  local ok, layout = pcall(panel.getLayout, panel)
  if not ok or not layout then return false end
  local okc, class = pcall(function() return layout:getClassName() end)
  if not okc or type(class) ~= 'string' then return true end
  return class == 'UIAnchorLayout'
end

return HotbarLogic
