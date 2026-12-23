-- luajit screenfit_centre_test.lua && lua5.3 screenfit_centre_test.lua (CI runs it from the repo root)
-- O572: the real screenfit.lua hooks on a fake engine, with every window the hub menu opens. The windows are read from
-- the .otui files of every module the hub registers (the CATEGORIES list of chaos_topbar.lua and every module that calls
-- api.addEntry): id, size and anchors of each window block, resolved through the style chain, and (fit rule) the whole
-- widget tree of each window with its anchors, margins, paddings and sizes. Each is made, shown, laid out the way the
-- engine does (anchors place it, no anchors leave it at 0,0) and the queued events run. A window with no anchors must end
-- up placed in the game screen below the menu bar; a window the style places must stay valid (never the top left); a
-- window the player dragged is never moved again. Fit rule: at 960 x 540 (desktop) every window shows whole on the
-- screen, its frame and its bottom buttons, and gets its height back at 1280 x 720.
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
local MOD = dir .. '../'
dofile(dir .. 'screenfit_logic.lua')
dofile(dir .. 'centre_logic.lua')
dofile(dir .. 'fit_logic.lua')
dofile(dir .. 'share_logic.lua')
local C = WindowCentreLogic

local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

local function readFile(path)
  local f = io.open(path, 'rb')
  if not f then return nil end
  local s = f:read('*a')
  f:close()
  return s
end

local function lines(cmd)
  local out = {}
  local p = io.popen(cmd)
  if not p then return out end
  for l in p:lines() do out[#out + 1] = l end
  p:close()
  return out
end

-- ---------------------------------------------------------------- the hub's modules
local function hubModules()
  local mods = {}
  local top = readFile(MOD .. 'client_chaos_topbar/chaos_topbar.lua') or ''
  local a = top:find('local CATEGORIES', 1, true)
  local b = top:find('local CATEGORY_ALIAS', 1, true)
  for name in top:sub(a, b):gmatch("'([%w_]+)'") do
    if name:find('^game_') or name:find('^client_') then mods[name] = true end
  end
  for _, path in ipairs(lines("grep -rl 'api.addEntry,' '" .. MOD .. "' --include=*.lua")) do
    if not path:find('_test%.lua$') and not path:find('/client_chaos_topbar/') then
      mods[path:match('/([%w_]+)/[^/]+$')] = true
    end
  end
  return mods
end

-- ---------------------------------------------------------------- .otui trees
-- a node: { name = class or style token, base = style it derives from (declarations), props, children, file }.
-- Blocks of a key with no value ($mobile:, $hover:, layout:) are skipped; layout: marks the node (a box layout places
-- its children, which the fake does not lay out).
local function parseOtui(text, decl, tops, file)
  local stack = {}
  local skipIndent
  for line in (text .. '\n'):gmatch('([^\n]*)\n') do
    line = line:gsub('\r$', '')
    local indent = #(line:match('^( *)'))
    local body = line:sub(indent + 1)
    if body == '' or body:find('^//') then
      -- comment or blank
    elseif skipIndent and indent > skipIndent then
      -- inside a skipped block
    else
      skipIndent = nil
      while #stack > 0 and stack[#stack].indent >= indent do table.remove(stack) end
      local parent = stack[#stack]
      local key, value = body:match('^([%w%.%-&!@$][^:]*):%s*(.-)%s*$')
      if key and not body:find('^[%w_]+%s*<') then
        if value == '' then
          skipIndent = indent
          if key == 'layout' and parent then parent.node.layout = true end
        elseif parent then
          parent.node.props[key] = value
          if key == 'layout' then parent.node.layout = true end
        end
      else
        local name, base = body:match('^([%w_]+)%s*<%s*([%w_]+)%s*$')
        if not name then name = body:match('^([%w_]+)%s*$') end
        if name then
          local node = { name = name, base = base, props = {}, children = {}, file = file }
          if indent == 0 then
            if base then decl[name] = node end
            tops[#tops + 1] = node
          elseif parent then
            parent.node.children[#parent.node.children + 1] = node
          end
          stack[#stack + 1] = { indent = indent, node = node }
        end
      end
    end
  end
end

local function chain(decl, name)
  local out, seen = {}, {}
  while name and decl[name] and not seen[name] do
    seen[name] = true
    out[#out + 1] = name
    name = decl[name].base
  end
  out[#out + 1] = name
  return out
end

local function isWindowClass(decl, name)
  for _, n in ipairs(chain(decl, name)) do
    if n == 'UIWindow' or n == 'MainWindow' or n == 'Window' then return true end
  end
  return false
end

-- the base client styles the overlay derives from that scroll (data/styles of the base tree)
local BASE_SCROLL = { UIScrollArea = true, TextList = true, VerticalList = true, HorizontalList = true,
  ScrollablePanel = true, StoreScrollablePanel = true, UITextList = true }

-- the props and children of a node through its style chain: base first, the node's own last
local function resolveNode(decl, node)
  local props, kids, layout = {}, {}, node.layout
  local token = node.base or node.name
  local ch = chain(decl, token)
  local cls = 'UIWidget'
  for _, n in ipairs(ch) do
    if BASE_SCROLL[n] then cls = 'UIScrollArea' break end
    if n == 'UIScrollBar' then cls = 'UIScrollBar' break end
    if n == 'UIWindow' or n == 'MainWindow' or n == 'Window' then cls = 'UIWindow' break end
  end
  for i = #ch, 1, -1 do
    local d = decl[ch[i]]
    if d and d ~= node then
      for k, v in pairs(d.props) do props[k] = v end
      for _, c in ipairs(d.children) do kids[#kids + 1] = c end
      if d.layout then layout = true end
    end
  end
  for k, v in pairs(node.props) do props[k] = v end
  for _, c in ipairs(node.children) do kids[#kids + 1] = c end
  if props['vertical-scrollbar'] then cls = 'UIScrollArea' end
  return props, kids, cls, layout
end

local function sizeOf(props)
  local width, height
  local sw, sh = (props.size or ''):match('^(%-?%d+)%s+(%-?%d+)')
  if sw then width, height = tonumber(sw), tonumber(sh) end
  if props.width and tonumber(props.width) then width = tonumber(props.width) end
  if props.height and tonumber(props.height) then height = tonumber(props.height) end
  return width, height
end

local function resolve(decl, w)
  local props = resolveNode(decl, w)
  local width, height = sizeOf(props)
  width, height = width or 236, height or 207   -- the ChaosWindow default
  local anchors = {}
  for k in pairs(props) do
    local a = k:match('^anchors%.(%w+)$')
    if a then anchors[a] = true end
  end
  return { width = width, height = height, anchors = anchors, margin = props.margin }
end

local decl = {}
local function hubWindows()
  local mods = hubModules()
  local all = {}
  -- every style of every module first (a window style may come from another module's theme file)
  local files = lines("find '" .. MOD .. "' -name '*.otui'")
  table.sort(files)
  for _, path in ipairs(files) do
    local tops = {}
    parseOtui(readFile(path), decl, tops, path)
    for _, w in ipairs(tops) do w.module = path:match('/([%w_]+)/[^/]+$') all[#all + 1] = w end
  end
  local out = {}
  for _, w in ipairs(all) do
    local cls = w.base or w.name
    if mods[w.module] and isWindowClass(decl, cls) and not (w.base and w.props.virtual == 'true') then
      local r = resolve(decl, w)
      r.id = w.props.id or w.name
      r.module = w.module
      r.style = w.base ~= nil
      r.node = w
      out[#out + 1] = r
    end
  end
  return out, mods
end

-- ---------------------------------------------------------------- the fake engine
local queue = {}
function addEvent(fn) queue[#queue + 1] = fn end
local function flush()
  local n = 0
  while #queue > 0 and n < 100 do
    local fn = table.remove(queue, 1)
    fn()
    n = n + 1
  end
end

local ROOT_W, ROOT_H, BAR_H = 1280, 720, 38
local root, bar, hudPortrait, hotbar, minimap, healthOrb, manaOrb
local hudOn = true
local online = false

local Widget = {}
Widget.__index = Widget
function Widget:getRect() return { x = self.x, y = self.y, width = self.w, height = self.h } end
function Widget:getWidth() return self.w end
function Widget:getHeight() return self.h end
function Widget:getId() return self.id end
function Widget:getParent() return self.parent end
function Widget:getPaddingRect() return self:getRect() end
function Widget:isDestroyed() return false end
function Widget:isVisible() return self.visible end
function Widget:isExplicitlyVisible() return self.visible end
function Widget:getClassName() return self.class end
function Widget:getChildren() return self.children or {} end
function Widget:recursiveGetChildById(id)
  if id == 'chaosMenuBar' then return bar end
  if not hudOn then return nil end
  if id == 'chaosHud' then return hudPortrait end
  if id == 'chaosHotbar' then return hotbar end
  if id == 'minimapWindow' then return minimap end
  if id == 'healthOrb' then return healthOrb end
  if id == 'manaOrb' then return manaOrb end
  for _, c in ipairs(self.children or {}) do
    if c.id == id then return c end
    local found = c.children and Widget.recursiveGetChildById(c, id)
    if found then return found end
  end
  return nil
end
function Widget:breakAnchors() self.anchored = false end
function Widget:hide()
  self.visible = false
  if self.onVisibilityChange then self:onVisibilityChange(false) end
end
function Widget:raise() self.raised = (self.raised or 0) + 1 end
function Widget:setPosition(p)
  local old = self:getRect()
  self.x, self.y = p.x, p.y
  if self.relayout then self:relayout() end
  if self.onGeometryChange then self:onGeometryChange(old, self:getRect()) end
end
function Widget:setWidth(v)
  if self.node then
    self.node.fixedW = v
    self.win:relayout()
    return
  end
  local old = self:getRect()
  self.w = v
  if self.anchored then self:place() end
  if self.relayout then self:relayout() end
  if self.onGeometryChange then self:onGeometryChange(old, self:getRect()) end
end
function Widget:setHeight(h)
  if self.node then
    self.node.fixedH = h
    self.win:relayout()
    return
  end
  local old = self:getRect()
  self.h = h
  if self.anchored then self:place() end
  if self.relayout then self:relayout() end
  if self.onGeometryChange then self:onGeometryChange(old, self:getRect()) end
end

-- the engine's anchor layout of the root, as far as the windows here use it
local function layout(w)
  if not w.anchored then return end
  local a, x, y = w.anchors, 0, 0
  if a.fill then w.x, w.y, w.w, w.h = 0, 0, ROOT_W, ROOT_H return end
  if a.centerIn then x, y = math.floor((ROOT_W - w.w) / 2), math.floor((ROOT_H - w.h) / 2)
  else
    if a.horizontalCenter then x = math.floor((ROOT_W - w.w) / 2) elseif a.right then x = ROOT_W - w.w end
    if a.verticalCenter then y = math.floor((ROOT_H - w.h) / 2) elseif a.bottom then y = ROOT_H - w.h end
  end
  w.x, w.y = x, y
end

-- ---------------------------------------------------------------- the widget tree of a window
local function num(v) return tonumber(v) end

local function boxOf(props, name)
  local t, r, b, l = 0, 0, 0, 0
  local all = props[name]
  if all then
    local v = {}
    for n in all:gmatch('%-?%d+') do v[#v + 1] = tonumber(n) end
    if #v == 1 then t, r, b, l = v[1], v[1], v[1], v[1]
    elseif #v == 2 then t, r, b, l = v[1], v[2], v[1], v[2]
    elseif #v == 3 then t, r, b, l = v[1], v[2], v[3], v[2]
    elseif #v >= 4 then t, r, b, l = v[1], v[2], v[3], v[4] end
  end
  t = num(props[name .. '-top']) or t
  r = num(props[name .. '-right']) or r
  b = num(props[name .. '-bottom']) or b
  l = num(props[name .. '-left']) or l
  return { top = t, right = r, bottom = b, left = l }
end

-- one fake widget of the tree; props resolved through the style chain
local function buildTree(nodeProps, nodeKids, win, parent, cls, hasLayout)
  local width, height = sizeOf(nodeProps)
  local w = setmetatable({ class = cls, props = nodeProps, id = nodeProps.id, parent = parent, win = win,
    children = {}, x = 0, y = 0, w = width or 0, h = height or 0, natW = width, natH = height,
    visible = nodeProps.visible ~= 'false', inLayout = parent and parent.layoutBox or false }, Widget)
  w.node = w
  if not w.natH and (nodeProps['text-auto-resize'] == 'true' or nodeProps.text or nodeProps['!text']) then w.natH = 16 end
  if not w.natW and nodeProps['text-auto-resize'] == 'true' then w.natW = 80 end
  w.margin = boxOf(nodeProps, 'margin')
  w.padding = boxOf(nodeProps, 'padding')
  w.anchors = {}
  for k, v in pairs(nodeProps) do
    local edge = k:match('^anchors%.(%w+)$')
    if edge then w.anchors[edge] = v end
  end
  w.layoutBox = hasLayout
  for _, kid in ipairs(nodeKids) do
    local p, k, c, l = resolveNode(decl, kid)
    w.children[#w.children + 1] = buildTree(p, k, win, w, c, l)
  end
  return w
end

-- an edge of a widget: for the parent, its padding box
local function edge(t, which, isParent)
  local pad = isParent and t.padding or { top = 0, right = 0, bottom = 0, left = 0 }
  local x1, y1 = t.x + pad.left, t.y + pad.top
  local x2, y2 = t.x + t.w - pad.right, t.y + t.h - pad.bottom
  if which == 'top' then return y1 elseif which == 'bottom' then return y2
  elseif which == 'left' then return x1 elseif which == 'right' then return x2
  elseif which == 'verticalCenter' then return math.floor((y1 + y2) / 2)
  elseif which == 'horizontalCenter' then return math.floor((x1 + x2) / 2) end
  return nil
end

local function target(w, spec)
  local tid, which = (spec or ''):match('^([%w_]+)%.(%w+)$')
  if not tid then
    if spec == 'parent' then return w.parent, nil, true end
    return nil
  end
  local p = w.parent
  if tid == 'parent' then return p, which, true end
  local sibs = p.children
  for i, s in ipairs(sibs) do
    if s == w then
      if tid == 'prev' then return sibs[i - 1], which, false end
      if tid == 'next' then return sibs[i + 1], which, false end
    end
  end
  for _, s in ipairs(sibs) do
    if s.id == tid and s ~= w then return s, which, false end
  end
  return nil
end

-- one axis of the anchor layout: a = start edge, b = end edge, c = centre edge
local function axis(w, a, b, c, size, nat)
  local m = w.margin
  local ma, mb = (a == 'top') and m.top or m.left, (b == 'bottom') and m.bottom or m.right
  local fill, centre = w.anchors.fill, w.anchors.centerIn
  local s, e, mid
  if fill then
    local t = target(w, fill .. '.' .. a) or w.parent
    s = edge(t, a, t == w.parent) + ma
    e = edge(t, b, t == w.parent) - mb
  elseif centre then
    local t = target(w, centre .. '.' .. c) or w.parent
    mid = edge(t, c, t == w.parent)
  else
    local ta, wa, pa = target(w, w.anchors[a])
    local tb, wb, pb = target(w, w.anchors[b])
    local tc, wc, pc = target(w, w.anchors[c])
    if ta and wa then s = edge(ta, wa, pa) + ma end
    if tb and wb then e = edge(tb, wb, pb) - mb end
    if tc and wc and not s and not e then mid = edge(tc, wc, pc) end
  end
  local len = nat or 0
  if s and e then return s, e - s end
  if s then return s, len end
  if e then return e - len, len end
  if mid then return mid - math.floor(len / 2), len end
  return nil, len
end

local function solve(w)
  for _, c in ipairs(w.children) do
    if w.layoutBox then
      -- a box layout places them: one under the other from the parent's padding box (not judged by the rule's verify
      -- differently from the engine: they move with the parent)
      c.w = c.fixedW or c.natW or 0
      c.h = c.fixedH or c.natH or 0
    end
  end
  local y0 = w.y + w.padding.top
  for _ = 1, 4 do
    for _, c in ipairs(w.children) do
      if w.layoutBox then
        c.x, c.y = w.x + w.padding.left, y0
      else
        local x, cw = axis(c, 'left', 'right', 'horizontalCenter', c.w, c.fixedW or c.natW)
        local y, ch = axis(c, 'top', 'bottom', 'verticalCenter', c.h, c.fixedH or c.natH)
        c.x, c.w = x or (w.x + w.padding.left), cw
        c.y, c.h = y or (w.y + w.padding.top), ch
      end
    end
  end
  for _, c in ipairs(w.children) do solve(c) end
end

local UIWindow = { onDragMove = function(self, pos, moved) self.dragged = true end }
UIWindow.__index = UIWindow

local function newWindow(spec)
  local w = setmetatable({ id = spec.id, class = 'UIWindow', w = spec.width, h = spec.height, x = 0, y = 0,
    visible = false, parent = root, anchors = spec.anchors, anchored = next(spec.anchors) ~= nil, children = {} }, Widget)
  root.children[#root.children + 1] = w
  -- a widget takes its class methods when it is made
  -- the class's own field first, then UIWidget's (the engine's class chain: UIWindow < UIWidget)
  setmetatable(w, { __index = function(t, k) local v = UIWindow[k] if v ~= nil then return v end return Widget[k] end })
  w.place = function(self) layout(self) end
  if spec.node then
    local props, kids, _, hasLayout = resolveNode(decl, spec.node)
    w.padding = boxOf(props, 'padding')
    w.layoutBox = hasLayout
    for _, kid in ipairs(kids) do
      local p, k, c, l = resolveNode(decl, kid)
      w.children[#w.children + 1] = buildTree(p, k, w, w, c, l)
    end
    w.relayout = function(self) solve(self) end
  else
    w.padding = { top = 0, right = 0, bottom = 0, left = 0 }
  end
  return w
end

local function show(w)
  w.visible = true
  local old = w:getRect()
  layout(w)
  if w.relayout then w:relayout() end
  if w.onVisibilityChange then w:onVisibilityChange(true) end
  if w.onGeometryChange then w:onGeometryChange(old, w:getRect()) end
  flush()
end

local function hide(w)
  w.visible = false
  if w.onVisibilityChange then w:onVisibilityChange(false) end
end

local function setup(w, h, isOnline)
  ROOT_W, ROOT_H = w, h
  online = isOnline
  local hook = root and root.onGeometryChange
  root = setmetatable({ x = 0, y = 0, w = w, h = h, visible = true, class = 'UIWidget', children = {} }, Widget)
  root.onGeometryChange = hook
  bar = setmetatable({ x = math.floor((w - 588) / 2), y = 0, w = 588, h = BAR_H, visible = true, class = 'UIWidget', parent = root }, Widget)
  -- the character plate and the minimap where the client draws them (UI tour stills 2026-12-10: plate 12,12 248 x 84,
  -- "Map View" 355 x 195 at the top right)
  hudPortrait = setmetatable({ x = 12, y = 12, w = 248, h = 84, visible = true, class = 'UIWidget', parent = root }, Widget)
  hotbar = setmetatable({ x = math.floor((w - 740) / 2), y = h - 120, w = 740, h = 120, visible = true, class = 'UIWidget',
    parent = root }, Widget)
  -- the minimap ("Map View") top right, the globes in the hotbar's end caps, standing out above it
  minimap = setmetatable({ x = w - 355, y = 0, w = 355, h = 195, visible = true, class = 'UIMiniWindow', parent = root }, Widget)
  healthOrb = setmetatable({ x = hotbar.x - 40, y = h - 125, w = 120, h = 125, visible = true, class = 'UIWidget', parent = root }, Widget)
  manaOrb = setmetatable({ x = hotbar.x + 740 - 80, y = h - 125, w = 120, h = 125, visible = true, class = 'UIWidget', parent = root }, Widget)
end

local function hudRects()
  if not hudOn then return nil end
  local out = {}
  local weights = { 1, 3, 2, 2, 2, 2 }
  for i, h in ipairs({ bar, hudPortrait, hotbar, healthOrb, manaOrb, minimap }) do
    local r = h:getRect()
    r.weight = weights[i]
    out[#out + 1] = r
  end
  return out
end

-- the real hooks. The class field holds a list of slots, as connect() of another module leaves it (game_chaossound watches
-- window visibility): the hook must call each slot, not the table (seen in a client 2026-11-25: every opening threw)
local slotCalls = { 0, 0 }
UIWindow.onVisibilityChange = { function() slotCalls[1] = slotCalls[1] + 1 end, function() slotCalls[2] = slotCalls[2] + 1 end }
setup(1280, 720, false)
g_ui = { getRootWidget = function() return root end }
g_game = { isOnline = function() return online end }
g_app = { isMobile = function() return false end }
function connect(obj, hooks) for k, fn in pairs(hooks) do obj[k] = fn end end
function disconnect(obj, hooks) for k in pairs(hooks) do obj[k] = nil end end
modules = { game_interface = { getMapPanel = function()
  return setmetatable({ x = 200, y = 0, w = ROOT_W - 400, h = ROOT_H, visible = true, class = 'UIWidget' }, Widget)
end } }
_G.UIWindow = UIWindow
_G.UIWidget = Widget
dofile(dir .. 'panel_logic.lua')
dofile(dir .. 'screenfit.lua')
init()
setSides(false)   -- first the middle, the rule of every window without a side; the sides are the last section
eq(type(root.onGeometryChange), 'function', 'the screen resize hook is connected')

-- a resize of the screen: the engine calls the root's geometry hook
local function resizeTo(w, h, isOnline, windows)
  local hook = root.onGeometryChange
  ROOT_W, ROOT_H = w, h
  root.w, root.h = w, h
  bar.x = math.floor((w - 588) / 2)
  hotbar.x, hotbar.y = math.floor((w - 740) / 2), h - 120
  minimap.x = w - 355
  healthOrb.x, healthOrb.y = hotbar.x - 40, h - 125
  manaOrb.x, manaOrb.y = hotbar.x + 740 - 80, h - 125
  online = isOnline
  for _, win in ipairs(windows or {}) do layout(win) if win.relayout then win:relayout() end end
  if hook then hook(root) end
  flush()
end

-- ---------------------------------------------------------------- the windows of the hub
local wins, mods = hubWindows()
local nmods = 0
for _ in pairs(mods) do nmods = nmods + 1 end
eq(nmods >= 60, true, 'the hub registers many modules (read ' .. nmods .. ')')
eq(#wins >= 60, true, 'the hub opens many windows (read ' .. #wins .. ')')

-- the shown widgets of a window that end under its bottom edge (beyond what the style draws out on purpose)
local function cutWidgets(w)
  local out = {}
  local bottom = w.y + w.h
  local function walk(n, shown, inScroll)
    for _, c in ipairs(n.children) do
      local vis = shown and c.visible
      if vis and not inScroll and c.h > 0 and c.y + c.h > bottom + 1 then
        -- an ornament anchored to the bottom with a negative margin sticks out by design
        local by = (c.margin.bottom < 0) and -c.margin.bottom or 0
        if c.y + c.h > bottom + by + 1 then out[#out + 1] = tostring(c.id or c.class) end
      end
      walk(c, vis, inScroll or c.class == 'UIScrollArea')
    end
  end
  walk(w, true, false)
  return out
end

-- windows that no fit can make low enough at 960 x 540: what would have to give is not one widget the rule can lower.
-- Empty: game_dungeons (700 tall) was here until it got a short screen layout of its own (OWN_LAYOUT below).
local TOO_TALL = {}

-- windows that lay themselves out for a short screen from their module's Lua before they show (the general fit cannot
-- reach the sizes their $mobile rules give, which a desktop window does not read). Each entry returns the window's width
-- and height for the screen and a function that sets the module's sizes on the fake tree, from the module's pure rules.
local function findNode(n, id)
  for _, c in ipairs(n.children) do
    if c.id == id then return c end
    local f = findNode(c, id)
    if f then return f end
  end
end
local OWN_LAYOUT = {
  -- game_dungeons: DungeonsView.layoutFor picks full / medium / short by the room under the menu bar (dungeons.lua
  -- fitScreen, on show and on a resize); windowOps and tileOps are what it sets
  dungeonsWindow = function(rw, rh)
    if not DungeonsView then dofile(MOD .. 'game_dungeons/dungeonsview.lua') end
    local V = DungeonsView
    local key = V.layoutFor(rh, BAR_H)
    return V.LAYOUTS[key].width, V.LAYOUTS[key].window, function(w)
      for _, op in ipairs(V.windowOps(key)) do
        local n = findNode(w, op.id)
        eq(n ~= nil, true, 'dungeons layout: ' .. op.id .. ' is in the window')
        if n then
          if op.height then n.fixedH = op.height end
          if op.marginTop then n.margin.top = op.marginTop end
          if op.marginBottom then n.margin.bottom = op.marginBottom end
          if op.visible ~= nil then n.visible = op.visible end
        end
      end
      local tiles = V.tileOps(key)
      for _, tile in ipairs(findNode(w, 'difficulties').children) do
        tile.fixedH = tiles.height
        local icon = tile.children[1]
        icon.fixedH, icon.visible, icon.margin.top = tiles.icon.height, tiles.icon.visible, tiles.icon.marginTop
      end
    end
  end,
}

-- windows too wide to stand beside the plate whose fixed rows cannot give the rows to fit under it at 1280 x 720 (about
-- 490 rows between the plate and the globes): the fit of the room under the bar is kept and they cover the plate's lower
-- edge. professions: four profession rows of 64 px and the gather list would keep under a row; lootfilter: its two
-- filter cards; supports: the rune box and socket panel at their floor; community: the Brazier's week list has no
-- scroll; dungeons: its own layouts (DungeonsView.layoutFor); riftatlas: the node card and totals at their floor. An
-- entry goes when its window fits.
local UNDER_PLATE_NO = { professionsWindow = true, lootFilterWindow = true, supportsWindow = true, communityWindow = true,
  dungeonsWindow = true, riftAtlasWindow = true }

-- the top of the hotbar or of a globe standing out above it (screenfit.lua screenInfo hudTop)
local function hudTop() return math.min(hotbar.y, healthOrb.y, manaOrb.y) end

local function overlapOf(a, b)
  local ox = math.min(a.x + a.width, b.x + b.width) - math.max(a.x, b.x)
  local oy = math.min(a.y + a.height, b.y + b.height) - math.max(a.y, b.y)
  return (ox > 0 and oy > 0) and ox * oy or 0
end

-- windows that the style places on purpose (an anchor other than centerIn); they must still never sit at the top left
local function check(spec, rw, rh, isOnline)
  setup(rw, rh, isOnline)
  local own
  if OWN_LAYOUT[spec.id] then
    local width, height, apply = OWN_LAYOUT[spec.id](rw, rh)
    local copy = {}
    for k, v in pairs(spec) do copy[k] = v end
    copy.width, copy.height = width, height
    spec, own = copy, apply
  end
  local w = newWindow(spec)
  if own then own(w) end
  show(w)
  local r = w:getRect()
  local tag = spec.module .. '/' .. tostring(spec.id) .. ' at ' .. rw .. 'x' .. rh
  local bounds = C.usableArea({ x = 0, y = 0, width = rw, height = rh }, BAR_H)
  if spec.anchors.fill then
    eq(r.x == 0 and r.y == 0, true, tag .. ': a fill window covers the screen')
    return w
  end
  local fits = spec.width < bounds.width or spec.height < bounds.height   -- a window over the whole screen starts at its edge
  -- the HUD that sits in the corner on purpose (KEEP_PLACE of screenfit.lua); a wide window the rule itself put at the
  -- corner of the usable area (the least HUD covered, chaosPlaced) is placed, not left there
  if spec.id ~= 'chaosPerfWindow' and fits then
    if w.chaosPlaced then
      eq(r.x == 0 and r.y == 0, false, tag .. ': placed, not at the screen corner')
    else
      eq(C.atOrigin({ x = r.x, y = r.y }, bounds), false, tag .. ': not at the top left (' .. r.x .. ',' .. r.y .. ')')
    end
  end
  if next(spec.anchors) == nil then
    -- no anchors: placed in the map panel (the whole screen when offline), below the bar, clear of the HUD
    local map = isOnline and { x = 200, y = 0, width = rw - 400, height = rh } or nil
    local want = C.openPosition({ pos = { x = 0, y = 0 }, size = { width = r.width, height = r.height },
      root = { x = 0, y = 0, width = rw, height = rh }, barBottom = BAR_H, map = map, obstacles = hudRects() })
    eq(want ~= nil, true, tag .. ': a rule exists for it')
    if want then
      eq(r.x, want.x, tag .. ': placed x'); eq(r.y, want.y, tag .. ': placed y')
      if r.width < bounds.width and r.height < bounds.height then
        eq(r.y >= BAR_H, true, tag .. ': below the menu bar')
      end
    end
  end
  if TOO_TALL[spec.id] and rh < spec.height then
    -- named: its own layout must change; the entry goes when the window fits
    eq(r.y + r.height > rh, true, tag .. ': still too tall (drop it from TOO_TALL when it fits)')
    eq(r.y >= 0, true, tag .. ': its title and close control stay on the screen')
  elseif spec.id ~= 'chaosPerfWindow' then
    -- the fit rule: the whole frame on the screen, nothing that shows under its bottom edge
    eq(r.y >= 0 and r.y + r.height <= rh, true, tag .. ': the whole frame on the screen (' .. r.y .. '..' .. (r.y + r.height) .. ') ' .. tostring(w.chaosFitWhy))
    local cut = cutWidgets(w)
    eq(#cut, 0, tag .. ': nothing under the bottom edge (' .. table.concat(cut, ',') .. ')')
    -- the room a window keeps: above the hotbar while that room is a desktop's (F.CLEAR_MIN), else under the bar
    local room = rh - BAR_H
    local clear = hudOn and (hudTop() - BAR_H) or nil
    if clear and clear - 2 * WindowFitLogic.MARGIN >= WindowFitLogic.CLEAR_MIN then room = clear end
    -- a window too wide to stand beside the character plate keeps under it (F.clearTop; UI tour 2026-12-10: Pets,
    -- Market, the Tower covered the plate's bars)
    local ct = hudOn and WindowFitLogic.clearTop(r.width, rw, hudPortrait:getRect(), minimap:getRect())
    local under = ct and (hudTop() - ct) or nil
    if under and under - 2 * WindowFitLogic.MARGIN >= WindowFitLogic.CLEAR_MIN and under < room then room = under end
    -- too wide to stand beside the plate, too tall for the room between it and the hotbar: from under the plate to the
    -- screen's bottom first (F.PLATE_MIN; UI tour 2026-12-10, third review: the Deck of Cards covered the whole plate)
    local plateDown = ct and (rh - ct - 2 * WindowFitLogic.MARGIN) or nil
    if plateDown and plateDown < WindowFitLogic.PLATE_MIN then plateDown = nil end
    if spec.height + 2 * WindowFitLogic.MARGIN <= room and plateDown and spec.height > plateDown and r.height ~= spec.height then
      eq(r.height, plateDown, tag .. ': made as low as the room under the plate')
      eq(r.y >= ct, true, tag .. ': under the plate (' .. r.y .. ')')
      eq(overlapOf(r, hudPortrait:getRect()), 0, tag .. ': clear of the plate')
    elseif spec.height + 2 * WindowFitLogic.MARGIN <= room and w.chaosShare and w.chaosShare.applied then
      -- (O952) grown by its share of the screen, inside the room
      eq(r.height >= spec.height and r.height + 2 * WindowFitLogic.MARGIN <= room, true, tag .. ': grown by its share inside the room (' .. r.height .. ')')
    elseif spec.height + 2 * WindowFitLogic.MARGIN <= room then
      eq(r.height, spec.height, tag .. ': a window that fits keeps its height')
    elseif w.chaosFit and under and room == under and not UNDER_PLATE_NO[spec.id] then
      eq(r.y >= ct and r.y + r.height <= hudTop(), true, tag .. ': fitted between the plate and the hotbar (' .. r.y .. '..' .. (r.y + r.height) .. ') ' .. tostring(w.chaosFitTried and w.chaosFitTried[under - 2 * WindowFitLogic.MARGIN]))
      eq(overlapOf(r, hudPortrait:getRect()), 0, tag .. ': clear of the plate')
    elseif w.chaosFit and clear and room == clear then
      -- made lower to clear the hotbar (UI tour 2026-12-10: Atlas and Dungeons covered hotbar slots at 1280 x 720)
      eq(r.y + r.height <= hudTop(), true, tag .. ': fitted above the hotbar (' .. (r.y + r.height) .. ')')
    end
  end
  return w
end

local unanchored = 0
local sizes = { { 1280, 720 }, { 960, 540 } }
local seen = {}
local fitted = 0
for _, spec in ipairs(wins) do
  if next(spec.anchors) == nil then unanchored = unanchored + 1 end
  for _, s in ipairs(sizes) do
    for _, on in ipairs({ false, true }) do
      local w = check(spec, s[1], s[2], on)
      if s[1] == 960 and on and w.chaosFit then fitted = fitted + 1 end
    end
  end
  seen[spec.id] = true
end
-- each UI revamp batch moves windows onto the centred kit main window, so fewer are left without anchors (batch 6: 2;
-- batch 14: 1, the admin panel moved onto ChaosKitMainWindow; the last one was the ChaosWindow style of the admin
-- fallback file, removed in the UI cleanup). The bug case is still walked: the Crafting window below has no anchors.
eq(unanchored, 0, 'no hub window is left without anchors (' .. unanchored .. ')')
eq(seen.craftingWindow, true, 'the Crafting window is walked (the forge is its page since UI revamp batch 7)')
eq(fitted >= 30, true, 'many hub windows are made lower at 960 x 540 (' .. fitted .. ')')

-- the windows the owner saw cut at 960 x 540 (2026-12-10) are among the walked ones and are made lower
for _, id in ipairs({ 'bossSpawnsWindow', 'huntWindow', 'goalsWindow', 'lootFilterWindow', 'deathRecapWindow',
    'orbExchangeWindow', 'nemesisWindow', 'dungeonsWindow', 'craftingWindow', 'riftAtlasWindow', 'pactWindow',
    'communityWindow', 'seasonWindow', 'supportsWindow', 'helpWindow', 'rewardsWindow' }) do
  eq(seen[id], true, id .. ' is walked')
end

-- fifth review of the UI tour (2026-12-10): at 960 x 540 the room from under the plate to the bottom squashed what it
-- took. A strict target (fit_logic F.targets) takes a window only as it is: no fixed list made lower, never a window of
-- F.PLATE_NO; covering the plate beats squashing the content.
local function specOf(id)
  for _, sp in ipairs(wins) do if sp.id == id then return sp end end
end
hudOn = true
do
  local plateDown = 540 - (12 + 84) - 2 * WindowFitLogic.MARGIN
  -- the Dungeons rail (a ScrollablePanel of a fixed height) was made lower: its cards showed their art only
  local dw = check(specOf('dungeonsWindow'), 960, 540, true)
  eq(dw.h ~= plateDown, true, 'Dungeons at 960 x 540: not squashed under the plate (' .. dw.h .. ')')
  eq(dw.chaosFit == nil or #dw.chaosFit.parts == 0, true, 'Dungeons at 960 x 540: no part of it made lower (the rail)')
  -- the PvP window's Season ratings cards were cut to their top edge
  local pw = check(specOf('pvpWindow'), 960, 540, true)
  eq(pw.h ~= plateDown, true, 'PvP at 960 x 540: not under the plate (' .. pw.h .. ')')
  eq(tostring(pw.chaosFitTried and pw.chaosFitTried[plateDown]):find('PLATE_NO', 1, true) ~= nil, true,
    'PvP at 960 x 540: the plate target refused by name')
  -- the Deck of Cards keeps the room under the plate (its own parts, F.PARTS: third review)
  local cw = check(specOf('cardDeckWindow'), 960, 540, true)
  eq(cw.h, plateDown, 'Deck of Cards at 960 x 540: still under the plate')
end

-- a page shown after the window was made lower (the Loot window's Alerts page, fifth review: its Volume row stood under
-- the Reset buttons): fitted again with the page shown, the rows and the button apart
do
  local tops = {}
  parseOtui([[
FifthReviewPages < UIWindow
  id: fifthPagesWindow
  size: 700 560

  UIWidget
    id: pageA
    anchors.fill: parent
    margin-top: 30

    UIScrollArea
      id: listA
      anchors.fill: parent

  UIWidget
    id: pageB
    anchors.fill: parent
    margin-top: 30
    visible: false

    UIWidget
      id: rows
      anchors.top: parent.top
      anchors.left: parent.left
      anchors.right: parent.right
      height: 400

    UIWidget
      id: resetButton
      anchors.bottom: parent.bottom
      anchors.left: parent.left
      size: 120 24
]], decl, tops, 'fifth_review.otui')
  setup(960, 540, true)
  local spec = resolve(decl, tops[1])
  spec.id, spec.node, spec.module = 'fifthPagesWindow', tops[1], 'test'
  local pw = newWindow(spec)
  show(pw)
  local plateDown = 540 - (12 + 84) - 2 * WindowFitLogic.MARGIN
  eq(pw.h, plateDown, 'pages: made as low as the room under the plate on its first page')
  local pageA, pageB = findNode(pw, 'pageA'), findNode(pw, 'pageB')
  pageA.visible = false
  pageB.visible = true
  pw:relayout()
  pageB:onVisibilityChange(true)
  flush()
  local rows, button = findNode(pw, 'rows'), findNode(pw, 'resetButton')
  eq(rows.y + rows.h <= button.y, true, 'pages: the second page fitted again, its rows above its button (' ..
    (rows.y + rows.h) .. ' / ' .. button.y .. ')')
  eq(pw.h > plateDown, true, 'pages: taller now (' .. pw.h .. ')')
  eq(pw.y + pw.h <= 540, true, 'pages: still whole on the screen')
  -- shown again: nothing new meets, nothing moves
  local y, h = pw.y, pw.h
  pageB:onVisibilityChange(true)
  flush()
  eq(pw.y == y and pw.h == h, true, 'pages: the same page again changes nothing')
end

-- sixth review (2026-12-10): the page chosen while the window was hidden (the tour opened Loot Filter, closed it, then
-- Drop Feed: openLoot('alerts') picks the page, then shows the window). No page announced itself to a visible window,
-- and the show kept the fit of the Filter page: the Reset buttons over the Volume row. The show judges the page again.
do
  local tops = {}
  parseOtui([[
SixthReviewPages < UIWindow
  id: sixthPagesWindow
  size: 700 560

  UIWidget
    id: pageA
    anchors.fill: parent
    margin-top: 30

    UIScrollArea
      id: listA
      anchors.fill: parent

  UIWidget
    id: pageB
    anchors.fill: parent
    margin-top: 30
    visible: false

    UIWidget
      id: rows
      anchors.top: parent.top
      anchors.left: parent.left
      anchors.right: parent.right
      height: 400

    UIWidget
      id: resetButton
      anchors.bottom: parent.bottom
      anchors.left: parent.left
      size: 120 24
]], decl, tops, 'sixth_review.otui')
  setup(960, 540, true)
  local spec = resolve(decl, tops[1])
  spec.id, spec.node, spec.module = 'sixthPagesWindow', tops[1], 'test'
  local pw = newWindow(spec)
  show(pw)
  local plateDown = 540 - (12 + 84) - 2 * WindowFitLogic.MARGIN
  eq(pw.h, plateDown, 'hidden page: made as low as the room under the plate on its first page')
  hide(pw)
  local pageA, pageB = findNode(pw, 'pageA'), findNode(pw, 'pageB')
  pageA.visible = false
  pageB.visible = true
  pw:relayout()
  pageB:onVisibilityChange(true)   -- the window is hidden: nothing to judge yet
  flush()
  show(pw)
  local rows, button = findNode(pw, 'rows'), findNode(pw, 'resetButton')
  eq(rows.y + rows.h <= button.y, true, 'hidden page: shown again on the second page, its rows above its button (' ..
    (rows.y + rows.h) .. ' / ' .. button.y .. ')')
  eq(pw.y + pw.h <= 540 and pw.y >= 0, true, 'hidden page: whole on the screen (' .. pw.y .. '..' .. (pw.y + pw.h) .. ')')
  eq(#cutWidgets(pw), 0, 'hidden page: nothing under the bottom edge')
  -- back to the first page while hidden: the second fit stays (nothing new meets), the window stays whole
  hide(pw)
  pageB.visible, pageA.visible = false, true
  pw:relayout()
  show(pw)
  eq(pw.y + pw.h <= 540 and pw.y >= 0, true, 'hidden page: back on the first page, whole on the screen')
end

-- the same with the real Loot window: opened on Filter, closed, opened on Alerts (the tour's Drop Feed still)
do
  local lspec = specOf('lootFilterWindow')
  eq(lspec ~= nil, true, 'the Loot window is walked')
  setup(960, 540, true)
  local lw = newWindow(lspec)
  show(lw)
  hide(lw)
  local filter, alerts = findNode(lw, 'filterPage'), findNode(lw, 'alertsPage')
  eq(filter ~= nil and alerts ~= nil, true, 'Loot: Filter and Alerts pages found')
  filter.visible, alerts.visible = false, true
  lw:relayout()
  alerts:onVisibilityChange(true)
  flush()
  show(lw)
  local vol, mute = findNode(lw, 'volumeCombo'), findNode(lw, 'muteCheck')
  local rs, rt = findNode(lw, 'resetSessionButton'), findNode(lw, 'resetTotalButton')
  local low = math.max(vol.y + vol.h, mute.y + mute.h)
  eq(rs.y >= low and rt.y >= low, true, 'Loot on Alerts: the Reset buttons under the Volume row (' .. low .. ' / ' .. rs.y .. ', ' .. rt.y .. ')')
  eq(rs.y + rs.h <= lw.y + lw.h and rt.y + rt.h <= lw.y + lw.h, true, "Loot on Alerts: the Reset buttons inside the window (" .. (rs.y + rs.h) .. " / " .. lw.y .. ".." .. (lw.y + lw.h) .. ") " .. tostring(lw.chaosFitWhy) .. " h " .. lw.h)
  eq(lw.y >= 0 and lw.y + lw.h <= 540, true, 'Loot on Alerts: whole on the screen (' .. lw.y .. '..' .. (lw.y + lw.h) .. ')')
  eq(#cutWidgets(lw), 0, 'Loot on Alerts: nothing under the bottom edge (' .. table.concat(cutWidgets(lw), ',') .. ')')
  hide(lw)
end

-- the Crafting window as an example (UI revamp batch 7): 960x600 centred in a 1280x720 screen below the bar (no HUD)
hudOn = false
setup(1280, 720, false)
local forge = newWindow({ id = 'craftingWindow', width = 960, height = 600, anchors = {} })
show(forge)
eq(forge.x, 160, 'crafting x'); eq(forge.y, 38 + math.floor((682 - 600) / 2), 'crafting y')
-- closed and opened again: the place is kept
hide(forge); show(forge)
eq(forge.x, 160, 'reopened: same x'); eq(forge.y, 38 + math.floor((682 - 600) / 2), 'reopened: same y')

-- the player drags it: never recentred, also not when it is dropped at the corner and reopened
local moved = newWindow({ id = 'dragWindow', width = 400, height = 300, anchors = {} })
show(moved)
moved:onDragMove({ x = 0, y = 0 }, { x = 1, y = 1 })
moved:setPosition({ x = 0, y = 0 })
hide(moved); show(moved)
eq(moved.x == 0 and moved.y == 0, true, 'a dragged window stays where the player left it')

-- a window the player moved before is not touched on a later opening: a valid place is kept
local placed = newWindow({ id = 'placedWindow', width = 400, height = 300, anchors = {} })
placed.x, placed.y = 77, 150
show(placed)
eq(placed.x == 77 and placed.y == 150, true, 'a valid place is kept')

-- a window larger than the screen keeps the title in view (no tree: nothing can give rows, the scroll rule stays)
setup(960, 540, false)
local huge = newWindow({ id = 'hugeWindow', width = 1100, height = 700, anchors = {} })
show(huge)
eq(huge.x <= 0, true, 'a window wider than the screen starts at the left edge')
eq(huge.h, 540 - BAR_H - 2 * WindowFitLogic.MARGIN, 'an empty window is simply made lower')

-- a window shown is raised above the windows already open
setup(1280, 720, false)
local first = newWindow({ id = 'firstWindow', width = 400, height = 300, anchors = { centerIn = true } })
show(first)
eq(first.raised, 1, 'a window that opens is raised')

-- the toasts (game_chaosnotify, chaosTopLayer on the root) stay above a window that shows or takes the focus (UI tour
-- 2026-12-10, third review: the "New Adventurer" toast half behind the Spellbook)
do
  local tick = 0
  local function stamp(wd) local base = wd.raise function wd:raise() tick = tick + 1 self.raisedAt = tick if base then base(self) end end end
  local toast = setmetatable({ id = 'notificationPanel', class = 'UIWidget', x = 900, y = 60, w = 300, h = 110, visible = true,
    parent = root, chaosTopLayer = true }, Widget)
  root.children[#root.children + 1] = toast
  stamp(toast)
  local book = newWindow({ id = 'spellbookProbe', width = 640, height = 480, anchors = { centerIn = true } })
  stamp(book)
  show(book)
  eq(book.raisedAt ~= nil and toast.raisedAt ~= nil and toast.raisedAt > book.raisedAt, true, 'a toast stays above a window that opens')
  book.raisedAt, toast.raisedAt = nil, nil
  book:raise()                    -- the engine's UIWindow raises a window that takes the focus
  if book.onFocusChange then book:onFocusChange(true) end
  eq(toast.raisedAt ~= nil and toast.raisedAt > book.raisedAt, true, 'a toast stays above a window that takes the focus')
  local hiddenToast = toast
  hiddenToast.visible = false
  hiddenToast.raisedAt = nil
  raiseTopLayer()
  eq(hiddenToast.raisedAt, nil, 'a hidden toast is left alone')
  hide(book)
  for i, c in ipairs(root.children) do if c == toast then table.remove(root.children, i) break end end
end

-- the HUD that is anchored to the top left on purpose is left alone
local perf = newWindow({ id = 'chaosPerfWindow', width = 300, height = 200, anchors = { top = true, left = true } })
show(perf)
eq(perf.x == 0 and perf.y == 0, true, 'the perf window keeps its corner')
-- its corner is under the character plate (12,12 248 x 84) and the buff row under it (to y 128): at margin-top 60 it
-- covered the plate's mana bar at both sizes (UI tour 2026-12-10, third review)
do
  local text = readFile(MOD .. 'client_chaos_perf/perf.otui') or ''
  local block = text:match('ChaosPerfWindow < ChaosKitWindow\n(.-)\n\n') or ''
  local top = tonumber(block:match('\n  margin%-top: (%d+)'))
  eq(top ~= nil and top >= 12 + 84 + 32, true, 'the perf window opens under the plate and its buffs (margin-top ' .. tostring(top) .. ')')
end

-- ---------------------------------------------------------------- the fit rule on one window, step by step
hudOn = true
local function specOf(id)
  for _, s in ipairs(wins) do if s.id == id then return s end end
end
local bossSpec = specOf('bossSpawnsWindow')
setup(960, 540, true)
local boss = newWindow(bossSpec)
show(boss)
-- 700 wide: no room beside the plate, and the room between the plate and the hotbar is a phone's: from under the plate
-- to the screen's bottom (over the hotbar, not the plate's bars; UI tour 2026-12-10, third review)
eq(boss.h, 540 - (12 + 84) - 2 * WindowFitLogic.MARGIN, 'Boss Spawns: under the plate at 960 x 540')
eq(boss.y >= BAR_H, true, 'Boss Spawns: below the menu bar')
eq(overlapOf(boss:getRect(), hudPortrait:getRect()), 0, 'Boss Spawns: clear of the plate at 960 x 540 (' .. boss.y .. ')')
local function child(w, id)
  local found
  local function walk(n) for _, c in ipairs(n.children) do if c.id == id then found = found or c end walk(c) end end
  walk(w)
  return found
end
local refresh = child(boss, 'refreshButton')
eq(refresh and refresh.y + refresh.h <= boss.y + boss.h, true, 'Boss Spawns: Refresh inside the frame')
eq(refresh and refresh.h, 24, 'Boss Spawns: Refresh keeps its size')
-- the screen grows: the height comes back
resizeTo(1280, 720, true, { boss })
-- 700 wide: no room beside the plate (264..921), so it is made as low as the room between the plate and the hotbar
local bossUnder = 720 - 125 - (12 + 84) - 2 * WindowFitLogic.MARGIN
eq(boss.h, bossUnder, 'Boss Spawns: at 1280 x 720 as low as the room under the plate')
eq(boss.chaosFit ~= nil and boss.chaosFit.fitted, bossUnder, 'Boss Spawns: the fit under the plate kept')
eq(overlapOf(boss:getRect(), hudPortrait:getRect()), 0, 'Boss Spawns: clear of the plate at 1280 x 720 (' .. boss.y .. ')')
-- lower again
resizeTo(960, 540, true, { boss })
eq(boss.h < 560, true, 'Boss Spawns: lower again at 960 x 540')

-- a window whose list has a fixed height: the list gives the rows, the buttons below keep their size
setup(960, 540, false)
decl.FitProbeWindow = { name = 'FitProbeWindow', base = 'ChaosKitMainWindow', props = { id = 'fitProbe', size = '400 600' },
  children = {
    { name = 'UIScrollArea', props = { id = 'list', ['anchors.top'] = 'parent.top', ['anchors.left'] = 'parent.left',
      ['anchors.right'] = 'parent.right', height = '480', ['vertical-scrollbar'] = 'bar' }, children = {} },
    { name = 'ChaosKitButton', props = { id = 'ok', ['anchors.top'] = 'list.bottom', ['anchors.right'] = 'parent.right',
      ['margin-top'] = '8' }, children = {} },
  } }
local probeSpec = { id = 'fitProbe', width = 400, height = 600, anchors = { centerIn = true }, node = decl.FitProbeWindow,
  module = 'test' }
local probe = check(probeSpec, 960, 540, false)
local list, ok = child(probe, 'list'), child(probe, 'ok')
eq(probe.chaosFit ~= nil, true, 'fixed list: fitted')
eq(list.h < 480, true, 'fixed list: the list is lower (' .. list.h .. ')')
eq(ok.h, 24, 'fixed list: the button keeps its size')
eq(ok.y + ok.h <= probe.y + probe.h, true, 'fixed list: the button inside the frame')
hide(probe)
setup(1280, 720, false)
probe.parent = root
show(probe)
local clear720 = 720 - 125 - BAR_H - 2 * WindowFitLogic.MARGIN
eq(probe.h, clear720, 'fixed list: at 1280 x 720 as tall as the room above the hotbar and its globes')
eq(probe.y + probe.h <= 720 - 125, true, 'fixed list: clear of the hotbar at 1280 x 720')
eq(ok.y + ok.h <= probe.y + probe.h, true, 'fixed list: the button inside the frame at 1280 x 720')

-- a window of fixed rows with nothing to give: kept as it is (the scroll rule), never cut
setup(960, 540, false)
decl.FitStackWindow = { name = 'FitStackWindow', base = 'ChaosKitMainWindow', props = { id = 'fitStack', size = '400 600' },
  children = {
    { name = 'UIWidget', props = { id = 'block', ['anchors.top'] = 'parent.top', ['anchors.left'] = 'parent.left',
      size = '300 500' }, children = {} },
    { name = 'ChaosKitButton', props = { id = 'go', ['anchors.top'] = 'block.bottom', ['anchors.left'] = 'parent.left' },
      children = {} },
  } }
local stack = newWindow({ id = 'fitStack', width = 400, height = 600, anchors = { centerIn = true }, node = decl.FitStackWindow })
show(stack)
eq(stack.h, 600, 'fixed rows: the height is kept')
eq(stack.chaosFit, nil, 'fixed rows: no fit')
eq(#cutWidgets(stack), 0, 'fixed rows: nothing cut inside the window')

-- ---------------------------------------------------------------- the UI tour of 2026-12-10 (regressions)
-- a widget inside a window shown or hidden by its module (a tab page): the engine relays out and tells the widget
local function setShown(win, c, v)
  c.visible = v
  if win.relayout then win:relayout() end
  if c.onVisibilityChange then c:onVisibilityChange(v) end
  flush()
end

-- a scroll bar lays out its own slider: with a long list the slider is short and gets shorter with the bar. Walked like
-- any panel it read as squeezed and Boss Spawns (108 rows) kept its height in a real client at 960 x 540
setup(960, 540, false)
decl.FitBarWindow = { name = 'FitBarWindow', base = 'ChaosKitMainWindow', props = { id = 'fitBar', size = '400 600' },
  children = {
    { name = 'UIScrollArea', props = { id = 'rows', ['anchors.top'] = 'parent.top', ['anchors.left'] = 'parent.left',
      ['anchors.bottom'] = 'close.top', width = '360', ['vertical-scrollbar'] = 'rowsBar' }, children = {} },
    { name = 'UIScrollBar', props = { id = 'rowsBar', ['anchors.top'] = 'rows.top', ['anchors.bottom'] = 'rows.bottom',
      ['anchors.left'] = 'rows.right', width = '12' }, children = {
        { name = 'UIWidget', props = { id = 'slider', ['anchors.top'] = 'parent.top', ['anchors.bottom'] = 'parent.bottom',
          ['anchors.left'] = 'parent.left', width = '12', ['margin-bottom'] = '500' }, children = {} } } },
    { name = 'ChaosKitButton', props = { id = 'close', ['anchors.bottom'] = 'parent.bottom', ['anchors.right'] = 'parent.right' },
      children = {} },
  } }
local barWin = newWindow({ id = 'fitBar', width = 400, height = 600, anchors = { centerIn = true }, node = decl.FitBarWindow })
show(barWin)
eq(barWin.chaosFit ~= nil, true, 'long list: fitted though its scroll bar slider gets shorter (' .. tostring(barWin.chaosFitWhy) .. ')')
eq(barWin.y + barWin.h <= 540, true, 'long list: the whole frame on the screen')

-- a window made at the start, before the root has its size (the engine's first window is small): its geometry changes
-- while it is hidden. It kept no anchors and a stale corner place (Referral at 10,0, the Info pages at 0,14 over the
-- portrait)
setup(640, 480, false)
local early = newWindow({ id = 'earlyWindow', width = 580, height = 540, anchors = { centerIn = true } })
layout(early)   -- centred on the small root: its top above the screen
early:onGeometryChange({ x = 0, y = 0, width = 0, height = 0 }, early:getRect())
flush()
eq(early.anchored, true, 'a hidden window keeps its anchors while the root is small')
setup(1280, 720, true)
early.parent = root
root.children[#root.children + 1] = early
show(early)
eq(overlapOf(early:getRect(), hudPortrait:getRect()), 0, 'opened later: clear of the portrait (' .. early.x .. ',' .. early.y .. ')')
eq(early.y >= BAR_H, true, 'opened later: below the menu bar')

-- the minimap and the globes are HUD: a window with room between them opens clear of them (it covered "Map View" and
-- the top of the mana globe at 1280 x 720)
setup(1280, 720, true)
local hunt = newWindow({ id = 'huntLike', width = 640, height = 520, anchors = { centerIn = true } })
show(hunt)
for _, h in ipairs({ minimap, manaOrb, healthOrb, hudPortrait, hotbar }) do
  eq(overlapOf(hunt:getRect(), h:getRect()), 0, 'room between the HUD: clear of ' .. tostring(h.class) .. ' at ' .. h.x .. ',' .. h.y)
end

-- the windows the second review of the UI tour saw over the plate's lower half, its level badge and bars at 1280 x 720
-- (Pets, Transmog and Cosmetics share the wardrobe; the Forge, Salvage and the Recipe Cube the crafting window) and the
-- help pages over the portrait: made as low as the room between the plate and the hotbar, opened under the plate; a
-- window that can stand beside the minimap keeps clear of it too
hudOn = true
for _, id in ipairs({ 'wardrobeWindow', 'craftingWindow', 'chaosMarketWindow', 'infinityTowerWindow', 'itemFinderWindow',
    'helpWindow', 'pvpWindow' }) do
  local spec = specOf(id)
  eq(spec ~= nil, true, id .. ' is a hub window')
  if spec then
    local w = check(spec, 1280, 720, true)
    local r = w:getRect()
    eq(overlapOf(r, hudPortrait:getRect()), 0, id .. ': clear of the plate at 1280 x 720 (' .. r.x .. ',' .. r.y .. ' ' .. r.width .. 'x' .. r.height .. ')')
    eq(r.y + r.height <= hudTop(), true, id .. ': clear of the hotbar at 1280 x 720')
    if r.width <= minimap.x - 2 * C.GAP then
      eq(overlapOf(r, minimap:getRect()), 0, id .. ": clear of the minimap at 1280 x 720 (" .. r.x .. "," .. r.y .. " " .. r.width .. "x" .. r.height .. " placed " .. tostring(w.chaosPlaced) .. ")")
    end
    hide(w)
  end
end

-- the third review of the UI tour (2026-12-10) at 960 x 540: the Deck of Cards started at y 5 over the whole plate, the
-- Tower at y 0; a wide window too tall for the room between the plate and the hotbar is made as low as the room under
-- the plate and opens there, over the hotbar (F.PLATE_MIN), not over the plate's bars
-- PLATE_960_NO: the Tower's inner layout is being redone in its own module; its fixed rows (the season panel down to
-- nextRewardLabel) cannot give the rows yet, so it keeps the room under the bar (its title in view). The entry goes
-- when it fits.
local PLATE_960_NO = { infinityTowerWindow = true }
for _, id in ipairs({ 'cardDeckWindow', 'infinityTowerWindow', 'rewardsWindow', 'wardrobeWindow', 'bossSpawnsWindow' }) do
  local spec = specOf(id)
  eq(spec ~= nil, true, id .. ' is a hub window')
  if spec then
    local w = check(spec, 960, 540, true)
    local r = w:getRect()
    eq(r.y >= BAR_H, true, id .. ': its title under the menu bar at 960 x 540 (it started at y 0 / 5 over the plate)')
    if PLATE_960_NO[id] then
      eq(r.height < 540 - 2 * WindowFitLogic.MARGIN, true, id .. ': made lower at 960 x 540')
    else eq(overlapOf(r, hudPortrait:getRect()), 0, id .. ': clear of the plate at 960 x 540 (' .. r.x .. ',' .. r.y .. ' ' .. r.width .. 'x' .. r.height .. ' ' .. tostring(w.chaosFitTried and w.chaosFitTried[436]) .. ')') end
    eq(r.y >= 0 and r.y + r.height <= 540, true, id .. ': whole on the screen at 960 x 540')
    hide(w)
  end
end

-- a tab page shown after the fit: the window is judged again (Siege, Achievements and the Collection Log ran their other
-- pages under the bottom edge at 960 x 540)
setup(960, 540, false)
decl.FitTabWindow = { name = 'FitTabWindow', base = 'ChaosKitMainWindow', props = { id = 'fitTab', size = '400 600' },
  children = {
    { name = 'UIScrollArea', props = { id = 'pageA', ['anchors.top'] = 'parent.top', ['anchors.left'] = 'parent.left',
      ['anchors.right'] = 'parent.right', height = '480', ['vertical-scrollbar'] = 'x' }, children = {} },
    { name = 'UIWidget', props = { id = 'pageB', ['anchors.top'] = 'parent.top', ['anchors.left'] = 'parent.left',
      size = '300 500', visible = 'false' }, children = {} },
    { name = 'ChaosKitButton', props = { id = 'tabOk', ['anchors.top'] = 'pageA.bottom', ['anchors.right'] = 'parent.right',
      ['margin-top'] = '8' }, children = {} },
  } }
local tabWin = newWindow({ id = 'fitTab', width = 400, height = 600, anchors = { centerIn = true }, node = decl.FitTabWindow })
show(tabWin)
eq(tabWin.chaosFit ~= nil, true, 'tabs: fitted on the first page')
setShown(tabWin, child(tabWin, 'pageA'), false)
setShown(tabWin, child(tabWin, 'pageB'), true)
eq(#cutWidgets(tabWin), 0, 'tabs: the second page is not cut by the fit (' .. table.concat(cutWidgets(tabWin), ',') .. ')')
eq(tabWin.y >= 0, true, 'tabs: the title stays on the screen')

-- a window opened over another one it mostly covers closes it: no strip of the Help window round Quest Log, Autoloot
-- and Hunt, and nothing opened next stays behind it
setup(1280, 720, true)
local help = newWindow({ id = 'helpLike', width = 960, height = 560, anchors = { centerIn = true } })
show(help)
local quest = newWindow({ id = 'questLike', width = 700, height = 540, anchors = { centerIn = true } })
show(quest)
eq(help.visible, false, 'the covered Help window is closed')
eq(quest.visible, true, 'the new window shows')
local box = newWindow({ id = 'boxLike', width = 300, height = 150, anchors = { centerIn = true } })
show(box)
eq(quest.visible, true, 'a small dialog over a window leaves it open')
local card = newWindow({ id = 'howWindow', width = 520, height = 440, anchors = {} })
show(card)
eq(quest.visible, true, 'the How it works card never closes the window it explains')

-- a panel of the game screen opened under a root window (the DPS meter, the stash, the VIP list, the Quest Tracker
-- live in the game root panel, below every root window): the root window that covers it is closed
local gamePanel = setmetatable({ x = 0, y = 0, w = 1280, h = 720, visible = true, class = 'UIWidget', parent = root,
  children = {} }, Widget)
root.children[#root.children + 1] = gamePanel
local tracker = setmetatable({ id = 'questTrackerLike', x = 500, y = 200, w = 260, h = 232, visible = false,
  class = 'UIMiniWindow', parent = gamePanel, children = {} }, Widget)
gamePanel.children[1] = tracker
eq(overlapOf(quest:getRect(), tracker:getRect()) > 0, true, 'the panel is under the open window')
tracker.visible = true
tracker:onVisibilityChange(true)
flush()
eq(quest.visible, false, 'a panel opened under a window comes to the front: the window closes')

-- ---------------------------------------------------------------- windows sized by a share of the screen (O952)
-- every window of the share list on its real .otui tree: at the share of the screen, between its designed size and
-- 1.5 times it, inside the room the fit rule keeps, a list grown with the window on each axis that grew, nothing cut and
-- no siblings that meet; Options > Interface "Window size" fixed gives the designed size back
local S = WindowShareLogic
for id in pairs(S.SHARES) do eq(specOf(id) ~= nil, true, 'share list: ' .. id .. ' is a hub window') end
for id in pairs(S.EXCLUDED) do eq(specOf(id) ~= nil, true, 'share exclusions: ' .. id .. ' is a hub window') end
for id in pairs(S.SHARES) do eq(S.EXCLUDED[id], nil, 'share list: ' .. id .. ' is not also excluded') end

local function scrollAreas(n, out)
  out = out or {}
  for _, c in ipairs(n.children or {}) do
    if c.class == 'UIScrollArea' then out[#out + 1] = c else scrollAreas(c, out) end
  end
  return out
end

local function siblingsMeet(n)
  for _, kids in ipairs({ n.children or {} }) do
    for i = 1, #kids do
      for j = i + 1, #kids do
        local a, b = kids[i], kids[j]
        if a.visible and b.visible and a.w > 0 and a.h > 0 and b.w > 0 and b.h > 0 then
          local ox = math.min(a.x + a.w, b.x + b.w) - math.max(a.x, b.x)
          local oy = math.min(a.y + a.h, b.y + b.h) - math.max(a.y, b.y)
          if ox > 0 and oy > 1 then return tostring(a.id or a.class) .. ' / ' .. tostring(b.id or b.class) end
        end
      end
    end
  end
  for _, c in ipairs(n.children or {}) do
    if c.class ~= 'UIScrollArea' then
      local m = siblingsMeet(c)
      if m then return m end
    end
  end
  return nil
end

local grownAt = {}
for _, size in ipairs({ { 1920, 1080 }, { 2560, 1440 }, { 1280, 720 }, { 960, 540 } }) do
  local rw, rh = size[1], size[2]
  for id in pairs(S.SHARES) do
    local spec = specOf(id)
    if spec then
      onOption('windowSize', 1)
      setup(rw, rh, true)
      local w = newWindow(spec)
      -- the designed tree, to know which pairs already meet by design
      w.visible = true
      layout(w)
      w:relayout()
      local metBefore = siblingsMeet(w)
      local listsBefore = {}
      for _, a in ipairs(scrollAreas(w)) do listsBefore[a] = { w = a.w, h = a.h } end
      w.visible = false
      show(w)
      local tag = id .. ' at ' .. rw .. 'x' .. rh
      local r = w:getRect()
      local share = S.shareOf(id)
      eq(r.width >= spec.width and r.width <= math.floor(spec.width * S.MAX), true, tag .. ': width between designed and 1.5x (' .. r.width .. ')')
      eq(r.height <= math.floor(spec.height * S.MAX), true, tag .. ': no taller than 1.5x (' .. r.height .. ')')
      if w.chaosShare and w.chaosShare.applied then
        eq(r.height >= spec.height, true, tag .. ': grown, never lower than designed (' .. r.height .. ')')
      end
      eq(r.x >= 0 and r.y >= 0 and r.x + r.width <= rw and r.y + r.height <= rh, true, tag .. ': the whole frame on the screen')
      local cut = cutWidgets(w)
      eq(#cut, 0, tag .. ': nothing under the bottom edge (' .. table.concat(cut, ',') .. ')')
      if not metBefore then eq(siblingsMeet(w), nil, tag .. ': no siblings meet') end
      eq(r.width <= math.max(spec.width, math.floor(rw * share.width)), true, tag .. ': no wider than its share')
      eq(r.height <= math.max(spec.height, math.floor(rh * share.height)), true, tag .. ': no taller than its share')
      local dw, dh = r.width - spec.width, r.height - spec.height
      if w.chaosShare and w.chaosShare.applied then
        grownAt[rw] = (grownAt[rw] or 0) + 1
        local gw, gh = false, false
        for a, b in pairs(listsBefore) do
          if a.visible ~= false then
            if a.w - b.w >= dw * S.GROW_MIN then gw = true end
            if a.h - b.h >= dh * S.GROW_MIN then gh = true end
          end
        end
        if dw > 0 then eq(gw, true, tag .. ': a list takes the extra width') end
        if dh > 0 then eq(gh, true, tag .. ': a list takes the extra height') end
        -- clear of the character plate's bars and the hotbar when it was grown to the room between them
        eq(overlapOf(r, hudPortrait:getRect()), 0, tag .. ': clear of the plate (' .. r.x .. ',' .. r.y .. ')')
        eq(r.y + r.height <= hudTop(), true, tag .. ': clear of the hotbar')
      end
      if rw == 960 then eq(dw == 0 and dh <= 0, true, tag .. ': a small screen keeps the designed size or lower') end
      -- fixed: the designed size back at once, and on the next opening
      onOption('windowSize', 2)
      eq(w:getWidth(), spec.width, tag .. ': fixed gives the width back')
      if rh >= 720 then eq(w:getHeight() <= spec.height, true, tag .. ': fixed gives the height back') end
      onOption('windowSize', 1)
      eq(w:getWidth(), r.width, tag .. ': automatic again')
    end
  end
end
local nShares = 0
for _ in pairs(S.SHARES) do nShares = nShares + 1 end
eq((grownAt[1920] or 0) >= nShares - 2, true, 'most share windows grow at 1920 x 1080 (' .. tostring(grownAt[1920]) .. ' of ' .. nShares .. ')')
eq((grownAt[960] or 0), 0, 'none grows at 960 x 540')

-- a size someone else set (the player through a resize border, a module that sets its own size) is kept
setup(1920, 1080, true)
onOption('windowSize', 1)
local hw = newWindow(specOf('huntWindow'))
show(hw)
eq(hw.chaosShare and hw.chaosShare.applied ~= nil, true, 'the Hunt window grows at 1920 x 1080')
hide(hw)
hw:setHeight(610)
show(hw)
eq(hw:getHeight(), 610, 'a height set by the module while hidden is kept')
eq(hw.chaosShare.off, true, 'and the window leaves the share rule')
hide(hw)
show(hw)
eq(hw:getHeight(), 610, 'kept on the next opening too')
-- the player moved it: the size still follows the share, the place stays the player's
local lw = newWindow(specOf('leaderboardWindow'))
show(lw)
local grown = lw:getRect()
hide(lw)
lw.chaosMoved = true
lw.anchored = false
lw:setPosition({ x = 1700, y = 900 })
show(lw)
eq(lw:getWidth(), grown.width, 'a moved window keeps its share width')
eq(lw.x + lw.w <= 1920 and lw.y + lw.h <= 1080, true, 'and comes back onto the screen when it grew past the edge')
-- the screen grows while it is open: it grows with it; it shrinks: the designed size and the fit rule again
setup(1280, 720, true)
local gw = newWindow(specOf('guildWindow'))
show(gw)
local small = gw:getRect()
resizeTo(1920, 1080, true, { gw })
eq(gw:getWidth() > small.width, true, 'a larger screen: it grows (' .. small.width .. ' -> ' .. gw:getWidth() .. ')')
resizeTo(960, 540, true, { gw })
eq(gw:getWidth(), specOf('guildWindow').width, 'a small screen: the designed width')
eq(gw.y + gw.h <= 540, true, 'and the fit rule keeps it on the screen')
-- an excluded window keeps its size
setup(1920, 1080, true)
local ew = newWindow(specOf('craftingWindow'))
show(ew)
eq(ew:getWidth() == specOf('craftingWindow').width and ew.chaosShare == nil, true, 'an excluded window keeps its designed size')
onOption('windowSize', 1)

-- the Store at 800 x 600 (owner 2026-12-18): 860 wide it ran past the right edge with its X. game_shop gives it the
-- screen's width less 4 px each side before it shows (ShopView.fitWidth, shop.lua fitScreenWidth): on its real tree the
-- whole frame, the X and the bottom stay on the screen
do
  dofile(MOD .. 'game_shop/shopview.lua')
  local spec = specOf('shopWindow')
  setup(800, 600, true)
  local wide = newWindow(spec)
  show(wide)
  eq(wide.x + wide.w > 800, true, 'the 860 Store at 800 x 600: past the right edge')
  hide(wide)
  local store = newWindow(spec)
  store.w = ShopView.fitWidth(spec.width, 800, 4, 760)
  show(store)
  local r = store:getRect()
  eq(r.width, 792, 'the Store at 800 x 600: 792 wide')
  eq(r.x >= 0 and r.x + r.width <= 800, true, 'the Store at 800 x 600: inside the width (' .. r.x .. ')')
  eq(r.y >= 0 and r.y + r.height <= 600, true, 'the Store at 800 x 600: inside the height (' .. r.y .. ', ' .. r.height .. ')')
  local x = findNode(store, 'closeX')
  eq(x ~= nil and x.x >= 0 and x.x + x.w <= 800 and x.y >= 0, true, 'the Store at 800 x 600: its X on the screen')
  local cut = cutWidgets(store)
  eq(#cut, 0, 'the Store at 800 x 600: nothing under the bottom edge (' .. table.concat(cut, ',') .. ')')
  hide(store)
  -- the whole cycle with the Store open: 1490 x 714 (grown by its share), 800 x 600, 1490 x 714 again. game_shop's
  -- onScreenResize runs on the root's signal, before the screen fit's pass one event later: it sets the size and clears
  -- the share record (shop.lua fitScreenWidth); a window with no resize border is never hand sized
  local function onScreen(w, rw, rh, tag)
    local q = w:getRect()
    eq(q.x >= 0 and q.y >= 0 and q.x + q.width <= rw and q.y + q.height <= rh, true, tag .. ': the frame on the screen')
    local cx = findNode(w, 'closeX')
    eq(cx ~= nil and cx.x >= 0 and cx.x + cx.w <= rw and cx.y >= 0, true, tag .. ': its X on the screen')
  end
  setup(1490, 714, true)
  local cyc = newWindow(spec)
  show(cyc)
  local grown = cyc:getRect()
  eq(grown.width >= spec.width, true, 'the Store at 1490 x 714: its share width (' .. grown.width .. ')')
  onScreen(cyc, 1490, 714, 'the Store at 1490 x 714')
  local function shopFit(w, width)
    w:setWidth(width)
    w:setHeight(spec.height)
    w.chaosShare = nil
  end
  shopFit(cyc, ShopView.fitWidth(spec.width, 800, 4, 760))
  resizeTo(800, 600, true, { cyc })
  eq(cyc:getWidth(), 792, 'resized to 800 x 600 while open: 792 wide')
  eq(cyc.chaosShare ~= nil and cyc.chaosShare.off ~= true, true, 'still under the share rule')
  onScreen(cyc, 800, 600, 'resized to 800 x 600')
  eq(#cutWidgets(cyc), 0, 'resized to 800 x 600: nothing under the bottom edge')
  -- made lower at 800 x 600: the next size game_shop sets is not the fitted height, so fitHeight gives its lists their
  -- rows back and drops the fit record ("the module set its own height"); shareSize's restoreFit is followed by the
  -- designed size, so no old height comes back
  eq(cyc.chaosFit ~= nil, true, 'resized to 800 x 600: made lower by the fit rule')
  shopFit(cyc, spec.width)
  resizeTo(1490, 714, true, { cyc })
  eq(cyc:getWidth(), grown.width, 'back to 1490 x 714: the share width again')
  eq(cyc:getHeight(), grown.height, 'back to 1490 x 714: the same height')
  onScreen(cyc, 1490, 714, 'back to 1490 x 714')
  hide(cyc)
end

-- the sign-in panel is never closed by a window over it: the update panel opens over it at every start, and a
-- remembered login (autologin) showed the sign-in panel first; on a small first frame (600 x 480 before the window
-- grew) the update panel covered it and the login screen stayed empty (owner log 2026-12-20)
setup(600, 480, true)
local signIn = newWindow({ id = 'enterGame', width = 540, height = 224, anchors = { centerIn = true } })
show(signIn)
local upd = newWindow({ id = 'chaosUpdatePanel', width = 460, height = 226, anchors = { centerIn = true } })
show(upd)
eq(signIn.visible, true, 'the update panel never closes the sign-in panel')
local other = newWindow({ id = 'otherOverLogin', width = 560, height = 300, anchors = { centerIn = true } })
show(other)
eq(signIn.visible, true, 'no window closes the sign-in panel')
eq(upd.visible, true, 'no window closes the update panel')
hide(other)
hide(upd)
hide(signIn)

-- a phone: no centring (the $mobile rules lay windows out), but the window keeps between the menu bar and the hotbar
-- with its globes (UI audit 2026-12-16: the Spellbook, Character Info, the Pact and the Wardrobe covered them)
-- ---------------------------------------------------------------- windows by side (panel_logic.lua, owner 2026-12-23)
setSides(true)
hudOn = true
do
  local P = WindowPanelLogic
  -- every left window of the hub: at the left edge under the menu bar, whole on the screen, nothing cut
  local n = 0
  for _, s in ipairs({ { 1920, 1080 }, { 1280, 720 }, { 960, 540 } }) do
    for _, spec in ipairs(wins) do
      if P.slotOf(spec.id) == 'left' and not OWN_LAYOUT[spec.id] then
        setup(s[1], s[2], true)
        local w = newWindow(spec)
        show(w)
        local tag = spec.id .. ' at ' .. s[1] .. 'x' .. s[2]
        local r = w:getRect()
        eq(r.x <= 2 * P.MARGIN + 8, true, tag .. ': at the left edge (' .. r.x .. ')')
        eq(r.y >= 0 and r.y + r.height <= s[2], true, tag .. ': whole on the screen (' .. r.y .. '..' .. (r.y + r.height) .. ')')
        eq(#cutWidgets(w), 0, tag .. ': nothing cut (' .. table.concat(cutWidgets(w), ',') .. ')')
        if r.height + BAR_H + 2 * P.MARGIN + 16 <= s[2] then eq(r.y >= BAR_H, true, tag .. ': under the menu bar (' .. r.y .. ')') end
        n = n + 1
      end
    end
  end
  eq(n >= 90, true, 'the left windows are walked (' .. n .. ')')

  local dock = { open = true, closed = 0 }
  function dock.isOpen() return dock.open end
  function dock.coverRight() return dock.open and 384 or 0 end
  function dock.close() dock.open = false dock.closed = dock.closed + 1 end
  function dock.owns(w) return dock.float == w end
  local sheet, talking = 0, false
  modules.game_chaosdock = { ChaosDock = dock }
  modules.game_cinderspanels = { releaseSheet = function() sheet = sheet + 1 end, occupied = function() return talking end }
  local function win(id, width, height)
    return newWindow({ id = id, width = width or 640, height = height or 480, anchors = { centerIn = true } })
  end

  setup(1280, 720, true)
  local book, guild, atlas, help, ask = win('spellbookWindow'), win('guildWindow', 820), win('riftAtlasWindow', 960, 600),
    win('helpWindow', 500, 200), win('amountWindow', 300, 160)
  show(book)
  eq(sheet, 1, 'the character sheet makes room')
  eq(dock.open, true, 'the inventory stays')
  show(guild)
  eq(book.visible, false, 'one left window closes the other')
  eq(guild.visible and dock.open, true, 'the guild stands beside the inventory')
  show(ask)
  eq(guild.visible, true, 'a dialog closes nothing')
  show(atlas)
  eq(guild.visible, false, 'the atlas closes the left side')
  eq(dock.open, false, 'and the right side')
  dock.open = true
  sideOpened('right', 384)
  eq(atlas.visible, false, 'the inventory closes the atlas')
  show(book)
  sideOpened('right', 384)
  eq(book.visible, true, 'the inventory opens beside the left window')
  sideOpened('left')
  eq(book.visible, false, 'the character sheet closes it')
  -- closed the way its own close button does it
  local asked
  modules.game_escclose = { closeWindow = function(w) asked = w hide(w) return true end }
  show(book) show(guild)
  eq(asked, book, 'closed through its own close control')
  modules.game_escclose = nil
  -- the player moved it: it is free, it neither closes a side nor is closed
  guild:onDragMove({ x = 300, y = 200 }, { x = 1, y = 1 })
  guild:setPosition({ x = 500, y = 60 })
  show(book)
  eq(guild.visible, true, 'a moved window is on no side')
  hide(guild) show(guild)
  eq(guild.x, 500, 'and keeps its place')
  eq(book.visible, true, 'and closes nothing')
  hide(book) hide(guild) hide(ask)
  -- an NPC talks on the left: the window opens in the middle and the talk goes on
  talking = true
  local charms = win('charmsWindow')
  show(charms)
  eq(charms.x > 100, true, 'beside a talk: the middle (' .. charms.x .. ')')
  hide(charms)
  talking = false
  -- 960 x 540: a wide window needs the dock's room, a narrow one does not; the Store of the dock's own tab keeps it
  setup(960, 540, true)
  dock.open, dock.closed = true, 0
  local narrow, wide, store = win('pactWindow', 640), win('leaderboardWindow', 760), win('shopWindow', 860)
  show(narrow)
  eq(dock.open, true, '640 beside the dock')
  dock.float = store
  show(store)
  eq(dock.open, true, "the dock's own Store")
  dock.float = nil
  show(wide)
  eq(dock.open, false, '760 closes the dock')
  -- the hub menu hides the window under it, and brings it back unless the pick took its place
  setup(1280, 720, true)
  dock.open = false
  local left, other = win('bestiaryWindow', 840), win('guildWindow', 820)
  show(left)
  left.show = show
  root.getChildById = function() return nil end
  local hub = newWindow({ id = 'chaosHubWindow', width = 780, height = 264, anchors = {} })
  table.remove(root.children)
  hub.parent = setmetatable({ x = 0, y = 0, w = 1280, h = 720, visible = true, class = 'UIWidget', parent = root }, Widget)
  root.children[#root.children + 1] = hub.parent
  local function menu(pick)
    hub.x, hub.y = 250, 52
    show(hub)
    eq(left.visible, false, 'under the menu')
    pick()
    hide(hub)
    flush()
  end
  menu(function() dock.open = true end)
  eq(left.visible and dock.open, true, 'the inventory from the menu: both stand')
  menu(function() dock.open = true show(other) end)
  eq(left.visible, false, 'another left window from the menu took its place')
  modules.game_chaosdock, modules.game_cinderspanels = nil, nil
end
setSides(false)

g_app = { isMobile = function() return true end }
setup(960, 540, false)
local phone = newWindow({ id = 'phoneWindow', width = 400, height = 300, anchors = {} })
show(phone)
eq(phone.x, 0, 'a phone window keeps its x')
eq(phone.y, BAR_H + 4, 'and moves under the menu bar (' .. tostring(phone.y) .. ')')
eq(phone.y + phone.h <= healthOrb.y - 4, true, 'and stays above the globes')
local tallPhone = newWindow({ id = 'phoneTall', width = 400, height = 520, anchors = {} })
show(tallPhone)
eq(tallPhone.y, BAR_H + 4, 'a window taller than the band starts under the menu bar')

eq(slotCalls[1] > 0 and slotCalls[1] == slotCalls[2], true, 'each connected visibility slot of the class runs on every change')

if fails > 0 then error(fails .. ' failure(s) of ' .. checks .. ' checks') end
print('screenfit_centre_test: OK (' .. checks .. ' checks, ' .. #wins .. ' hub windows, ' .. fitted .. ' made lower at 960x540)')
