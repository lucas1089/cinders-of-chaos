-- The Settings window's pure parts (client_chaos_options, UI revamp batch 13): which page of the rail holds which page of
-- the base Options window (client_settings), where a redirect of client_settings.openOptions lands, and the plan of rows
-- a mirrored page is drawn from. The plan reads the items of ChaosRmlForm.collect (client_chaos_rmlform): a label just
-- before a combo box, a slider or a text field becomes one field row; a help mark gives its text to the row before it;
-- a list or a tab bar (the hotkey lists, the HUD presets) cannot be mirrored and sends that part to the classic window.
-- Tested by optionsmirror_test.lua.

OptionsMirror = OptionsMirror or {}
local M = OptionsMirror

-- the rail of the Settings window, in order; group = the caption above a run of entries
M.RAIL = {
  { key = 'general', label = 'General', group = 'Client' },
  { key = 'graphics', label = 'Graphics' },
  { key = 'interface', label = 'Interface' },
  { key = 'hotkeys', label = 'Hotkeys' },
  { key = 'sound', label = 'Sound', group = 'Game' },
  { key = 'access', label = 'Accessibility' },
  { key = 'numbers', label = 'Damage Numbers' },
  { key = 'buffs', label = 'Buff Bar' },
  { key = 'layout', label = 'Layout' },
  { key = 'gamepad', label = 'Controller' },
  { key = 'perf', label = 'Performance' },
}

-- the line under the page title
M.SUBTITLE = {
  general = 'Mouse, keyboard, gameplay and screenshots.',
  graphics = 'Drawing, frame rate, light and effects.',
  interface = 'Bars, names, the console and the game window.',
  hotkeys = 'Keys for actions, spells and the action bars.',
  sound = 'Game sounds, region music, ambience and footsteps.',
  access = 'Colours, text size and flashes.',
  numbers = 'How the numbers above the map move.',
  buffs = 'The buff bar under the character plate.',
  layout = 'Layout mode, the hotbar, the chat and the side panel.',
  gamepad = 'What the sticks and the buttons do.',
  perf = 'Live numbers and a 60 second record.',
}

-- the base Options pages each mirrored page holds, in order (a section each)
M.SOURCES = {
  general = {
    { id = 'controls', label = 'Controls' },
    { id = 'gameplay', label = 'Gameplay' },
    { id = 'misc', label = 'Misc.' },
    { id = 'screenshot', label = 'Screenshot' },
  },
  graphics = {
    { id = 'graphics', label = 'Graphics' },
    { id = 'effects', label = 'Effects' },
  },
  interface = {
    { id = 'interface', label = 'Interface' },
    { id = 'hud', label = 'HUD' },
    { id = 'console', label = 'Console' },
    { id = 'gameWindow', label = 'Game Window' },
    { id = 'actionsBars', label = 'Action Bars' },
  },
}

-- the hotkey pages: key capture and lists, set in the classic window
M.HOTKEYS = {
  { id = 'generalHotkeys', label = 'General Hotkeys', hint = 'Keys for moving, attacking and the client.' },
  { id = 'actionsHotkeys', label = 'Action Bar Hotkeys', hint = 'A key for every slot of the action bars.' },
  { id = 'customHotkeys', label = 'Custom Hotkeys', hint = 'Your own keys for spells, items and text.' },
}

function M.isKey(key)
  for _, r in ipairs(M.RAIL) do
    if r.key == key then return true end
  end
  return false
end

function M.isHotkeyPage(id)
  for _, h in ipairs(M.HOTKEYS) do
    if h.id == id then return true end
  end
  return false
end

-- a redirect of client_settings.openOptions: the Settings page that holds it, or nil (a hotkey page: classic window)
function M.pageFor(redirectId)
  if redirectId == nil then return nil end
  if M.isKey(redirectId) then return redirectId end
  for key, list in pairs(M.SOURCES) do
    for _, s in ipairs(list) do
      if s.id == redirectId then return key end
    end
  end
  return nil
end

-- the top entry of the classic window's menu that shows a base page (its sub pages open under it)
M.CLASSIC_TOP = {
  controls = 'controls', generalHotkeys = 'controls', actionsHotkeys = 'controls', customHotkeys = 'controls',
  interface = 'interface', hud = 'interface', console = 'interface', gameWindow = 'interface', actionsBars = 'interface',
  graphics = 'graphics', effects = 'graphics', misc = 'misc', gameplay = 'misc', screenshot = 'misc',
}

-- a control of the base window with a preview of its own in the Settings window (O1204): control id -> the id of the base
-- preview, whose labels would come through as plain text without their font and colour
M.PREVIEWS = { numberFont = 'numberFontPreview' }

local function idOf(w)
  return w and w.getId and w:getId() or nil
end

-- true for an item inside a base preview: the Settings window draws that preview itself
function M.inPreview(it)
  local w = it.widget
  local parent = idOf(w and w.getParent and w:getParent())
  for _, id in pairs(M.PREVIEWS) do
    if parent == id then return true end
  end
  return false
end

function M.hasPreview(it)
  local id = idOf(it.widget)
  return id ~= nil and M.PREVIEWS[id] ~= nil
end

-- rows of a mirrored section from the collected items. Kinds: group / endgroup (a card), field (label + control),
-- check, button, text, para, sep. Returns rows and true when a part could not be mirrored (list, tabs).
function M.plan(items)
  local rows, unsupported = {}, false
  local skip, depth = 0, 0
  local i = 1
  local function last() return rows[#rows] end
  local function push(r) rows[#rows + 1] = r end
  while i <= #items do
    local it = items[i]
    local k = it.kind
    if skip > 0 then
      if k == 'list' or k == 'tabs' then skip = skip + 1
      elseif k == 'endlist' or k == 'endtabs' then skip = skip - 1 end
    elseif k == 'list' or k == 'tabs' then
      unsupported, skip = true, 1
    elseif k == 'group' then
      depth = depth + 1
      if depth == 1 then push({ kind = 'group' }) end
    elseif k == 'endgroup' then
      if depth == 1 then
        if last() and last().kind == 'group' then rows[#rows] = nil else push({ kind = 'endgroup' }) end
      end
      depth = math.max(0, depth - 1)
    elseif k == 'label' and M.inPreview(it) then
      -- drawn by the preview of its control
    elseif k == 'label' then
      local nx = items[i + 1]
      if nx and (nx.kind == 'select' or nx.kind == 'range' or nx.kind == 'input') then
        push({ kind = 'field', label = it, control = nx, tip = nx.tip or it.tip })
        i = i + 1
      else
        push({ kind = 'text', item = it, tip = it.tip })
      end
    elseif k == 'para' then
      push({ kind = 'para', item = it, tip = it.tip })
    elseif k == 'check' or k == 'button' then
      if not (k == 'button' and it.image and (it.text or '') == '') then push({ kind = k, item = it, tip = it.tip }) end
    elseif k == 'select' or k == 'range' or k == 'input' then
      push({ kind = 'field', control = it, tip = it.tip })
    elseif k == 'sep' then
      local l = last()
      if l and l.kind ~= 'sep' and l.kind ~= 'group' then push({ kind = 'sep' }) end
    elseif k == 'help' then
      local l = last()
      if l and l.kind ~= 'group' and l.kind ~= 'endgroup' and l.kind ~= 'sep' then
        l.tip = l.tip and (l.tip .. '\n\n' .. it.text) or it.text
      end
    end
    -- image, progress, row / tab (outside a list): decoration, not a setting
    i = i + 1
  end
  -- a separator at the end of a card or of the section says nothing
  local out = {}
  for n, r in ipairs(rows) do
    local nx = rows[n + 1]
    if not (r.kind == 'sep' and (nx == nil or nx.kind == 'endgroup')) then out[#out + 1] = r end
  end
  return out, unsupported
end

-- a combo box's choice: the 1-based index the base widget should take, nil when it already has it
function M.comboIndex(mirrorIndex, baseIndex, count)
  local idx = tonumber(mirrorIndex)
  if not idx or idx < 1 or idx > (count or idx) then return nil end
  if idx == baseIndex then return nil end
  return idx
end

-- a slider's value inside the base range, nil when it is the value already
function M.sliderValue(value, baseValue, min, max)
  local v = tonumber(value)
  if not v then return nil end
  v = math.floor(v + 0.5)
  if min and v < min then v = min end
  if max and v > max then v = max end
  if v == baseValue then return nil end
  return v
end

return M
