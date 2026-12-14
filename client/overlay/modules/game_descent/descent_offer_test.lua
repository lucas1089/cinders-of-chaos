-- Regression test for game_descent local `offer` binding (luajit and lua5.3).
-- Run from repo root or module dir.
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
loadstring = loadstring or load
dofile(dir .. 'descentmath.lua')

local count, fails = 0, 0
local function check(cond, what)
  count = count + 1
  if not cond then
    fails = fails + 1
    print('FAIL ' .. what)
  end
end
local function eq(a, b, what)
  check(a == b, what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b))
end

local function makeWidget(id, parent)
  local w = {
    _id = id,
    _parent = parent,
    _visible = true,
    _checked = false,
    _enabled = true,
    _children = {},
    _byId = {},
    _text = '',
  }
  if parent then
    table.insert(parent._children, w)
    if id then
      parent._byId[id] = w
      rawset(parent, id, w)
    end
  end
  local methods
  methods = {
    getId = function(self) return self._id end,
    getParent = function(self) return self._parent end,
    show = function(self) self._visible = true end,
    hide = function(self) self._visible = false end,
    setVisible = function(self, v) self._visible = v and true or false end,
    isVisible = function(self) return self._visible end,
    setChecked = function(self, v) self._checked = v and true or false end,
    isChecked = function(self) return self._checked end,
    setEnabled = function(self, v) self._enabled = v and true or false end,
    isEnabled = function(self) return self._enabled end,
    setText = function(self, t) self._text = tostring(t or '') end,
    getText = function(self) return self._text end,
    destroy = function(self) self._destroyed = true end,
    destroyChildren = function(self)
      self._children = {}
      self._byId = {}
    end,
    getChildren = function(self) return self._children end,
    getWidth = function() return 608 end,
    getHeight = function() return 400 end,
    getX = function() return 0 end,
    getY = function() return 0 end,
    getMarginTop = function() return 0 end,
    getRect = function() return { x = 0, y = 0, width = 608, height = 400 } end,
    getChildById = function(self, cid)
      if self._byId[cid] then return self._byId[cid] end
      return makeWidget(cid, self)
    end,
  }
  methods.recursiveGetChildById = function(self, cid)
    if self._byId[cid] then return self._byId[cid] end
    for _, ch in ipairs(self._children) do
      local found = ch:recursiveGetChildById(cid)
      if found then return found end
    end
    return nil
  end
  return setmetatable(w, {
    __index = function(t, k)
      if methods[k] then return methods[k] end
      if type(k) == 'string' and k:match('^get') then return function() return 0 end end
      if type(k) == 'string' and (k:match('^set') or k:match('^[a-z]')) then
        return function() end
      end
      return function() end
    end,
  })
end

local function buildDescentWindow(parent)
  local w = makeWidget('descentWindow', parent)
  w._visible = false
  makeWidget('closeX', w)
  local tabs = makeWidget('tabs', w)
  makeWidget('infoTab', tabs)
  local offerTab = makeWidget('offerTab', tabs)
  offerTab:setVisible(false)
  makeWidget('shopTab', tabs)
  local infoPage = makeWidget('infoPage', w)
  for _, cid in ipairs({ 'lines', 'craftLine', 'craftButton', 'normalButton', 'weeklyButton', 'message' }) do
    makeWidget(cid, infoPage)
  end
  local offerPage = makeWidget('offerPage', w)
  for _, cid in ipairs({ 'cards', 'curseStrip', 'curseCheck', 'curseIcon', 'curseText', 'offerTitle', 'offerClock', 'skipButton' }) do
    makeWidget(cid, offerPage)
  end
  local shopPage = makeWidget('shopPage', w)
  for _, cid in ipairs({ 'embers', 'wares' }) do
    makeWidget(cid, shopPage)
  end
  return w
end

-- wrap recursiveGetChildById fallback only on rootWidget for unknown plates
local root = makeWidget('rootWidget', nil)
local chaosHud = makeWidget('chaosHud', root)
chaosHud:setVisible(false)
local buffBar = makeWidget('buffBar', root)
buffBar:setVisible(false)
local mapPanel = makeWidget('mapPanel', root)

local created = {}
rootWidget = root
modules = {
  game_interface = {
    getMapPanel = function() return mapPanel end,
  },
}
ChaosHudMove = {
  isMoved = function() return false end,
  attach = function() end,
  detach = function() end,
}
g_ui = {
  importStyle = function() end,
  createWidget = function(style, parent)
    local w
    if style == 'DescentWindow' then
      w = buildDescentWindow(parent)
      created.window = w
    elseif style == 'DescentHud' then
      w = makeWidget('descentHud', parent)
      for _, cid in ipairs({ 'title', 'room', 'progress', 'state', 'embers', 'boons', 'curses',
          'boonsHeader', 'cursesHeader', 'party', 'continueButton', 'clock' }) do
        makeWidget(cid, w)
      end
      created.hud = w
    else
      w = makeWidget(style, parent)
    end
    return w
  end,
}
ProtocolGame = {
  registerExtendedOpcode = function() end,
  unregisterExtendedOpcode = function() end,
}
g_game = {
  isOnline = function() return false end,
  getProtocolGame = function() return nil end,
}
g_clock = { seconds = function() return 100 end }
g_logger = { warning = function() end, error = function() end }
local encoded, encN = {}, 0
json = {
  encode = function(t)
    encN = encN + 1
    local k = '__J' .. encN
    encoded[k] = t
    return k
  end,
  decode = function(s)
    if type(s) == 'table' then return s end
    return encoded[s] or {}
  end,
}
function connect() end
function disconnect() end
function tr(fmt, ...)
  if select('#', ...) > 0 then
    return string.format(fmt, ...)
  end
  return fmt
end
function scheduleEvent() return nil end
function removeEvent() end

local env = setmetatable({}, { __index = _G })
local chunk
if setfenv then
  chunk = assert(loadfile(dir .. 'descent.lua'))
  setfenv(chunk, env)
else
  chunk = assert(loadfile(dir .. 'descent.lua', 't', env))
end
chunk()

env.init()

local win = created.window
local tabs = win:recursiveGetChildById('tabs')
local offerTab = tabs:recursiveGetChildById('offerTab')
local infoPage = win:recursiveGetChildById('infoPage')
local offerPage = win:recursiveGetChildById('offerPage')
local cards = offerPage:recursiveGetChildById('cards')

eq(rawget(_G, 'offer'), nil, '_G.offer is nil before offer')
eq(rawget(env, 'offer'), nil, 'module env.offer is nil before offer')
eq(offerTab:isVisible(), false, 'offerTab starts hidden')

env.receive({
  action = 'offer',
  data = {
    room = 2,
    rooms = 6,
    timeout = 30,
    cards = {
      { k = 'ember_edge', n = 'Ember Edge', d = '+12% damage.', s = 0, m = 3 },
      { k = 'keen_eye', n = 'Keen Eye', d = '+5% crit.', s = 1, m = 3 },
    },
  },
})

eq(rawget(_G, 'offer'), nil, '_G.offer remains nil after receive(offer)')
eq(rawget(env, 'offer'), nil, 'module env.offer remains nil after receive(offer)')
eq(win:isVisible(), true, 'window opens when offer arrives')
eq(offerTab:isVisible(), true, 'offerTab becomes visible on offer')
eq(offerTab:isChecked(), true, 'offerTab is checked when offer page opens')
eq(offerPage:isVisible(), true, 'offerPage is visible')
eq(infoPage:isVisible(), false, 'infoPage is hidden when offer opens')
eq(#cards:getChildren(), 2, 'two offer cards rendered')

env.toggle()
eq(win:isVisible(), false, 'toggle hides open window')

env.toggle()
eq(win:isVisible(), true, 'toggle re-opens window')
eq(offerPage:isVisible(), true, 're-open restores active offerPage instead of infoPage')
eq(offerTab:isChecked(), true, 're-open keeps offerTab checked')

env.receive({ action = 'closeOffer' })
eq(offerTab:isVisible(), false, 'closeOffer hides offerTab')
eq(rawget(_G, 'offer'), nil, '_G.offer remains nil after closeOffer')

env.terminate()

print(string.format('descent_offer_test: %d checks, %d failed', count, fails))
if fails > 0 then os.exit(1) end
