-- Render the hall through the real state handler with minimal widgets.
local dir = arg[0]:match('^(.*[/\\])') or './'
dofile(dir .. 'guildmath.lua')
local function noop() end
local receive, buttons = nil, {}
local widget = { setText = noop, setColor = noop, setVisible = noop, setTooltip = noop, setPercent = noop,
  destroyChildren = noop, hide = noop, show = noop, raise = noop, focus = noop, isVisible = function() return false end }
local panel = setmetatable({ setVisible = noop }, { __index = function() return widget end })
function widget:recursiveGetChildById(id)
  if id == 'guildPage' then return panel end
end
g_ui = { displayUI = function() return widget end }
function g_ui.createWidget(style)
  if style ~= 'GuildButtonRow' then return widget end
  local button = { visible = true, setEnabled = noop, setTooltip = noop, setWidth = noop,
    setText = function(self, label) self.label = label end,
    setVisible = function(self, visible) self.visible = visible end }
  buttons[#buttons + 1] = button
  return { label = widget, right = widget, button = button, setTooltip = noop }
end
ProtocolGame = { registerExtendedJSONOpcode = function(_, cb) receive = cb end }
connect, tr, g_logger = noop, string.format, { error = error }
dofile(dir .. 'guild.lua')
init()
receive(nil, 252, { action = 'state', data = { open = true, tab = 'hall', hall = {
  owned = true, rentState = 'paid', upgrades = {
    { tier = 1, max = 2 }, { tier = 2, max = 2, active = true }, { tier = 1, max = 1, active = false }
  }
} } })
assert(buttons[2].visible and buttons[2].label == 'Buy')
assert(not buttons[3].visible and not buttons[4].visible, 'maximum tier has no purchase button')
-- audit regression: switching from 'hall' to 'war' passes fresh == true to war hook
do
  local gotKey, gotFresh
  registerPage('war', { select = function(key, fresh) gotKey, gotFresh = key, fresh end })
  rail('wars')
  assert(gotKey == 'wars', 'war hook received key')
  assert(gotFresh == true, 'switching from hall to war passes fresh == true')
end
print('guild_test: ok')
