-- luajit charselect_test.lua && lua5.3 charselect_test.lua (from any folder)
-- charselect.lua on a permissive fake engine, loaded in a sandbox as the engine loads the module: the table other modules reach as
-- modules.client_chaos_charselect.CharSelect, and choose(name), which the test tours use to enter with one character of the account.
local dir = (arg and arg[0] or ''):match('^(.*/)') or './'
local n = 0
local function eq(a, b, what)
  n = n + 1
  if a ~= b then error(what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b), 2) end
end
local function noop() end

local Widget = {}
local function widget(id)
  local w = { _id = id, _byId = {}, _kids = {}, _shown = false }
  return setmetatable(w, { __index = function(t, k)
    if Widget[k] then return Widget[k] end
    if k:match('^get%u') then return function() return 800 end end
    if k:match('^set%u') or k:match('^add%u') or k:match('^break%u') or k:match('^ensure%u') or k == 'raise' or k == 'focus' then
      return noop
    end
    local c = widget(k)
    rawset(t, k, c)
    return c
  end })
end
function Widget:isDestroyed() return false end
function Widget:isVisible() return self._shown end
function Widget:isOn() return false end
function Widget:show() self._shown = true end
function Widget:hide() self._shown = false end
function Widget:setVisible(v) self._shown = v end
function Widget:getText() return '' end
function Widget:setText(v) self._text = v end
function Widget:setChecked(v) self._checked = v end
function Widget:destroyChildren() self._kids = {} end
function Widget:getChildren() return self._kids end
function Widget:getFocusedChild() return self._focused end
function Widget:focusChild(c) self._focused = c end
function Widget:getTextSize() return { width = 60, height = 12 } end
function Widget:getChildById(id)
  self._byId[id] = self._byId[id] or widget(id)
  return self._byId[id]
end
function Widget:recursiveGetChildById(id) return self:getChildById(id) end

tr = function(s, ...) if select('#', ...) > 0 then return string.format(s, ...) end return s end
connect, disconnect, scheduleEvent, removeEvent = noop, noop, noop, noop
local any = function() return setmetatable({}, { __index = function() return noop end }) end
g_settings = { getString = function() return '' end, set = noop, get = noop, getBoolean = noop, getNode = noop }
g_logger, g_client, g_keyboard, g_app, g_things, HTTP = any(), any(), any(), any(), any(), any()
g_game = { isOnline = function() return false end, getFeature = noop }
local root = widget('root')
g_ui = { getRootWidget = function() return root end, importStyle = noop, createWidget = function(style, parent)
  local w = widget(style)
  if parent then parent._kids[#parent._kids + 1] = w end
  return w
end }
modules = {}
-- the login server's order is not the list's: the stock list sorts its rows
G = { characters = { { name = 'Zed', worldName = 'W', level = 9 }, { name = 'Ana', worldName = 'W', level = 5 } } }
local win = root:getChildById('charactersWindow')
local rows = win:getChildById('characters')
for _, name in ipairs({ 'Ana', 'Zed' }) do
  local row = widget('row')
  rawset(row, 'characterName', name)
  rows._kids[#rows._kids + 1] = row
end
rows._focused = rows._kids[1]
CharacterList = { show = function() win._shown = true end, hide = noop, create = noop, isVisible = function() return win._shown end,
  destroy = noop, rebuildCharactersList = noop, doLogin = noop, isAutoReconnectEnabled = noop }

local Sandbox = dofile(dir .. '../../../tools/sandbox_load.lua')
Sandbox.load(dir, 'client_chaos_charselect').init()
eq(rawget(_G, 'CharSelect'), nil, 'the table is not in _G')
local CharSelect = modules.client_chaos_charselect.CharSelect
eq(CharSelect.isVisible() or false, false, 'hidden before the list opens')
CharacterList.show()
eq(CharSelect.isVisible(), true, 'shown with the list')
eq(CharacterList.isVisible(), true, 'the stock list says so too')
eq(CharSelect.choose('Zed'), true, 'a character by name')
eq(rows._focused.characterName, 'Zed', 'the stock list follows: CharacterList.doLogin() enters with it')
eq(CharSelect.choose('Nobody'), false, 'no such character')
eq(rows._focused.characterName, 'Zed', 'and the choice stays')

-- a login with Google or Discord: the account login takes its token once, the game while it is played, 30 minutes more, 12 hours in all (O1169)
do
  local logins, entered, asked, scheduled, left, online, now = {}, 0, {}, {}, 0, false, 1000000
  local realTime = os.time
  os.time = function() return now end
  EnterGame = { doLogin = function(_, password) logins[#logins + 1] = password end }
  modules.client_chaos_sociallogin = { ChaosSocialLogin = { again = function(note) asked[#asked + 1] = note return true end } }
  local hidden
  CharacterList = { show = function() win._shown = true end, hide = function(showLogin) win._shown, hidden = false, showLogin end, create = noop,
    isVisible = function() return win._shown end, destroy = noop, rebuildCharactersList = noop, isAutoReconnectEnabled = noop,
    doLogin = function() entered = entered + 1 end }
  local signals
  connect = function(_, s) if s.onGameEnd then signals = s end end
  scheduleEvent = function(f) scheduled[#scheduled + 1] = f end
  g_game.isOnline = function() return online end
  g_game.safeLogout = function() left = left + 1 end
  g_settings.set = noop
  local env = Sandbox.load(dir, 'client_chaos_charselect')
  env.init()

  G.account, G.password, G.gtoken = 'acc', 'secret', ''
  env.CharSelect.afterCreate('Newbie')
  eq(logins[1], 'secret', 'a password login reads the list again with the password')
  eq(#asked, 0, 'and asks nothing')

  G.password, G.gtoken = 'chaos-sso1:' .. ('0f'):rep(32), 'chaos-sso'
  CharacterList.show()
  env.CharSelect.afterCreate('Newbie')
  eq(#logins, 1, 'the used token is not sent to the account login again')
  eq(asked[1]:find('Newbie was created', 1, true), 1, 'the provider login starts again and says why')
  eq(hidden, true, 'back at the login window')

  CharacterList.show()
  now = now + 1200
  CharacterList.doLogin()
  eq(entered, 1, '20 minutes in the list: the token still enters')
  signals.onGameStart() online = true
  now = now + 1200
  CharacterList.doLogin()
  eq(entered, 2, '20 minutes of play: the token still enters')
  signals.onGameStart()
  now = now + 7 * 3600
  CharacterList.doLogin()
  eq(entered, 3, 'seven hours of play: the token still enters')
  signals.onGameStart()
  now = now + 3600
  online = false
  signals.onGameEnd()
  now = now + 1200
  CharacterList.doLogin()
  eq(entered, 4, 'an hour of play, then 20 minutes in the list: the token still enters')
  signals.onGameStart() signals.onGameEnd()
  now = now + 1800
  CharacterList.doLogin()
  eq(entered, 4, 'half an hour in the list: the token the server would refuse is not sent')
  eq(#asked, 2, 'the provider login starts again')
  table.remove(asked)

  G.password = 'chaos-sso1:' .. ('1e'):rep(32)
  CharacterList.show()
  signals.onGameStart() online = true
  now = now + 12 * 3600 - 300
  CharacterList.doLogin()
  eq(entered, 5, 'a new token has its own 12 hours')
  signals.onGameStart()
  now = now + 300
  CharacterList.doLogin()
  eq(entered, 5, '12 hours after the sign-in: over, also while playing')
  eq(left, 1, 'the game is left first')
  eq(#asked, 1, 'nothing opens over the running game')
  online = false
  signals.onGameEnd()
  for _, f in ipairs(scheduled) do f() end
  eq(#asked, 2, 'then the provider login starts again')
  signals.onGameEnd()
  eq(#scheduled, 1, 'once')
  CharacterList.doLogin()
  eq(#asked, 3, 'offline: at once')

  G.password = 'secret'
  CharacterList.doLogin()
  eq(entered, 6, 'a password has no window')
  os.time = realTime
end
print('charselect_test: ' .. n .. ' checks OK')
