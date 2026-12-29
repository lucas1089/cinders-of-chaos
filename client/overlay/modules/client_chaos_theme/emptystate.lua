-- ChaosEmptyState: the kit empty state (docs/UI_DESIGN_SYSTEM.md section 5 "Empty state", section 8 "Empty states") for
-- a list that has nothing to show: the kit glyph, one line of what is missing, one line of how to get it, and at most
-- one action button. UI audit 22: Market, Supply Stash, Loot Splitter, Item Finder and others showed an empty black box
-- or a "0 entries" line.
-- Two parts:
--   * pure: E.model(opts) checks and trims the texts (tested by emptystate_test.lua);
--   * engine: E.show(host, opts) puts the state centred over `host` (made once, kept as host's child 'chaosEmpty'),
--     E.hide(host) hides it. opts = {title = text, hint = text, action = button text, onAction = function,
--     over = id of a child of host to centre on (the list itself when host is its frame; default: host),
--     width = the text block's width (default E.WIDTH), icon = optional image path}.
--     host must have no layout of its own: give the frame of a list, not the list.
-- The texts are passed translated (tr() at the call site, so check_locales sees them).
-- The module is sandboxed: the table is set on _G too. Modules read it with rawget(_G, 'ChaosEmptyState').
ChaosEmptyState = {}
local E = ChaosEmptyState
if rawget(_G, 'ChaosEmptyState') ~= E then _G.ChaosEmptyState = E end

E.ID = 'chaosEmpty'
E.DEFAULT_ICON = '/images/chaos/kit/empty'
E.WIDTH = 280 -- the text block: the hint wraps inside it
E.MAX = 120   -- bytes of one line; a longer text belongs in a help card (section 8), it is cut here

local function clean(s)
  if s == nil then return nil end
  s = tostring(s):gsub('[\r\n]+', ' '):gsub('^%s+', ''):gsub('%s+$', '')
  if s == '' then return nil end
  if #s > E.MAX then s = s:sub(1, E.MAX - 3):gsub('%s+%S*$', '') .. '...' end
  return s
end

-- opts -> {title, hint, action, hasAction} or nil when there is no title (nothing to say)
function E.model(opts)
  if type(opts) ~= 'table' then return nil end
  local title = clean(opts.title)
  if not title then return nil end
  local action = clean(opts.action)
  local hasAction = action ~= nil and type(opts.onAction) == 'function'
  return { title = title, hint = clean(opts.hint), action = hasAction and action or nil, hasAction = hasAction,
    icon = type(opts.icon) == 'string' and clean(opts.icon) or E.DEFAULT_ICON }
end

local function alive(w)
  return w ~= nil and not (w.isDestroyed and w:isDestroyed())
end

local function build(host, over, width)
  width = tonumber(width) or E.WIDTH
  local box = g_ui.createWidget('UIWidget', host)
  box:setId(E.ID)
  box:setPhantom(true)
  local target = (over and host:getChildById(over)) and over or 'parent'
  box:addAnchor(AnchorHorizontalCenter, target, AnchorHorizontalCenter)
  box:addAnchor(AnchorVerticalCenter, target, AnchorVerticalCenter)
  box:setWidth(width)
  local layout = UIVerticalLayout.create(box)
  layout:setFitChildren(true)
  layout:setSpacing(4)
  box:setLayout(layout)
  local icon = g_ui.createWidget('ChaosKitEmptyIcon', box)
  icon:setId('icon')
  -- the icon is 32 px; centred in the column by side margins
  icon:setMarginLeft(math.floor((width - 32) / 2))
  icon:setMarginRight(math.floor((width - 32) / 2))
  local title = g_ui.createWidget('ChaosKitEmptyTitle', box)
  title:setId('title')
  title:setTextWrap(true)
  title:setTextAutoResize(true)
  local hint = g_ui.createWidget('ChaosKitEmptyHint', box)
  hint:setId('hint')
  hint:setTextWrap(true)
  hint:setTextAutoResize(true)
  local button = g_ui.createWidget('ChaosKitButton', box)
  button:setId('action')
  button:setPhantom(false)
  button:setMarginLeft(math.floor((width - 120) / 2))
  button:setMarginRight(math.floor((width - 120) / 2))
  button:setMarginTop(4)
  return box
end

-- the empty state over host, made the first time; returns the widget (or nil without a title)
function E.show(host, opts)
  if not alive(host) then return nil end
  local m = E.model(opts)
  local box = host:getChildById(E.ID)
  if not m then
    if alive(box) then box:setVisible(false) end
    return nil
  end
  if not alive(box) then box = build(host, opts.over, opts.width) end
  local icon = m.icon
  if icon ~= E.DEFAULT_ICON and not g_resources.fileExists(icon) then icon = E.DEFAULT_ICON end
  box:getChildById('icon'):setImageSource(icon)
  box:getChildById('title'):setText(m.title)
  local hint = box:getChildById('hint')
  hint:setText(m.hint or '')
  hint:setVisible(m.hint ~= nil)
  local button = box:getChildById('action')
  button:setVisible(m.hasAction)
  if m.hasAction then
    button:setText(m.action)
    button.onClick = function() opts.onAction() end
  else
    button.onClick = nil
  end
  box:setVisible(true)
  box:raise()
  return box
end

function E.hide(host)
  if not alive(host) then return end
  local box = host:getChildById(E.ID)
  if alive(box) then box:setVisible(false) end
end

return E
