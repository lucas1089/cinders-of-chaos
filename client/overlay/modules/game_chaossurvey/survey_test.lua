-- Exercise the window through the registered opcode and actual click handlers.
local dir = arg[0]:match('^(.*[/\\])') or './'
dofile(dir .. 'surveylogic.lua')
local function noop() end
local receive
local w = { setText = noop, setColor = noop, hide = noop, show = noop, raise = noop, focus = noop,
  setMaxLength = noop, setVisible = noop, setCurrentIndex = noop, addOption = noop, setHeight = noop,
  getHeight = function() return 10 end, getMarginTop = function() return 0 end,
  getText = function() return '' end, isVisible = function() return false end }
for _, id in ipairs({'sourceLabel', 'sourceCombo', 'textEdit', 'counter', 'status', 'skipButton'}) do w[id] = w end
w.funRow = { getChildById = function(self, id) return self[id] end }
w.sendButton = { setEnabled = function(self, value) self.enabled = value end }
w.setEnabled = noop
local function choice()
  return { setId = function(self, id) w.funRow[id] = self end, setText = noop,
    setChecked = function(self, value) self.checked = value end }
end
w.yesButton, w.noButton = choice(), choice()
g_ui = { importStyle = noop, createWidget = function(style)
  if style == 'SurveyWindow' then return w end
  return choice()
end }
ProtocolGame = { registerExtendedJSONOpcode = function(_, cb) receive = cb end }
connect, tr, g_logger = noop, string.format, { warning = error }
dofile(dir .. 'survey.lua')
init()
debugShow(50)
local b = w.funRow.fun3
b.onClick()
assert(b.checked and w.sendButton.enabled)
b.onClick()
assert(not b.checked and not w.sendButton.enabled, 'clicking again clears the rating')
receive(nil, 122, { action = 'done', data = { s = 20 } })
b.onClick()
assert(b.checked and w.sendButton.enabled, 'old acknowledgement must not close a later survey')
print('survey_test: ok')
