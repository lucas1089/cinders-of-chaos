-- luajit optionsmirror_test.lua (CI runs every client *_test.lua from the repo root, under LuaJIT and Lua 5.3)
-- The Settings window's pure parts (UI revamp batch 13): the rail, the redirects of client_settings.openOptions and the
-- plan of rows a mirrored page of the base Options window is drawn from.
local n, failed = 0, 0
local function eq(a, b, m)
  n = n + 1
  if a ~= b then failed = failed + 1 print('FAIL ' .. (m or '') .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)) end
end

local dir = (arg and arg[0] and arg[0]:match('^(.*[/\\])')) or ''
dofile(dir .. 'optionsmirror.lua')
local M = OptionsMirror

-- the rail: eleven entries, two groups, every key has a subtitle
eq(#M.RAIL, 11, 'eleven rail entries')
local groups = 0
for _, r in ipairs(M.RAIL) do
  if r.group then groups = groups + 1 end
  eq(type(M.SUBTITLE[r.key]), 'string', 'subtitle of ' .. r.key)
end
eq(groups, 2, 'two captions on the rail')
eq(M.RAIL[1].key, 'general', 'General first')

-- redirects: a page of the base window lands on the Settings page that holds it; hotkey pages stay classic
eq(M.pageFor(nil), nil, 'no redirect: the page last shown')
eq(M.pageFor('graphics'), 'graphics', 'graphics')
eq(M.pageFor('effects'), 'graphics', 'effects sit on Graphics')
eq(M.pageFor('hud'), 'interface', 'HUD sits on Interface')
eq(M.pageFor('screenshot'), 'general', 'screenshot sits on General')
eq(M.pageFor('controls'), 'general', 'controls sit on General')
eq(M.pageFor('customHotkeys'), nil, 'custom hotkeys: the classic window')
eq(M.pageFor('generalHotkeys'), nil, 'general hotkeys: the classic window')
eq(M.pageFor('sound'), 'sound', 'a Settings key is itself')
eq(M.isHotkeyPage('actionsHotkeys'), true, 'action bar hotkeys are a hotkey page')
eq(M.isHotkeyPage('graphics'), false, 'graphics is not')
-- every base page is somewhere: on a mirrored page, or a hotkey page
for id in pairs(M.CLASSIC_TOP) do
  eq(M.pageFor(id) ~= nil or M.isHotkeyPage(id), true, 'base page ' .. id .. ' has a place')
end

-- the plan
local W = {}
local function item(kind, extra)
  local t = extra or {}
  t.kind = kind
  t.widget = t.widget or W
  return t
end
local rows, unsupported = M.plan({
  item('label', { text = 'Mouse Preset:' }), item('select', { options = { 'A', 'B' } }),
  item('select', { options = { 'Loot: Right' } }),
  item('help', { text = 'How the mouse works.' }),
  item('group'),
    item('check', { text = 'Use Default Keyboard Delay' }),
    item('label', { text = 'Delay: 30 ms' }), item('range', { min = 0, max = 100 }),
    item('sep'),
  item('endgroup'),
  item('group'), item('endgroup'),
  item('image'),
  item('para', { text = 'A line\nand another' }),
  item('button', { text = 'Reset' }),
})
eq(unsupported, false, 'nothing classic here')
eq(rows[1].kind, 'field', 'label + combo box: one field')
eq(rows[1].label.text, 'Mouse Preset:', 'the field keeps its label')
eq(rows[2].kind, 'field', 'a combo box alone is a field too')
eq(rows[2].label, nil, 'without a label')
eq(rows[2].tip, 'How the mouse works.', 'the help mark gives its text to the row before it')
eq(rows[3].kind, 'group', 'a card')
eq(rows[4].kind, 'check', 'a check box')
eq(rows[5].kind, 'field', 'label + slider')
eq(rows[5].control.kind, 'range', 'the slider')
eq(rows[6].kind, 'endgroup', 'the separator at the end of the card is gone, the card ends')
eq(rows[7].kind, 'para', 'the empty card is gone, the image is skipped')
eq(rows[8].kind, 'button', 'a button')
eq(#rows, 8, 'eight rows')

-- a list or tabs: that part opens in the classic window, the rest is still drawn
rows, unsupported = M.plan({
  item('check', { text = 'Show names' }),
  item('list'), item('row', { text = 'preset 1' }), item('endrow'), item('endlist'),
  item('tabs'), item('tab', { text = 'A' }), item('endtabs'),
  item('check', { text = 'Show bars' }),
})
eq(unsupported, true, 'a list sends the part to the classic window')
eq(#rows, 2, 'the two check boxes stay')
eq(rows[2].item.text, 'Show bars', 'the row after the list')

-- nested panels make one card
rows = M.plan({ item('group'), item('group'), item('check', { text = 'x' }), item('endgroup'), item('endgroup') })
eq(#rows, 3, 'group, check, endgroup')
eq(rows[1].kind .. rows[3].kind, 'groupendgroup', 'one card')

-- an icon button without text is no setting
rows = M.plan({ item('button', { text = '', image = { src = 'x' } }), item('check', { text = 'y' }) })
eq(#rows, 1, 'icon button skipped')

-- O1204: the labels of a base preview are not copied as plain text; the control says that it has a preview
local function named(id, parent)
  return { getId = function() return id end, getParent = function() return parent end }
end
local card = named('card')
local fontRow = named('numberFontPreview', card)
local fontCombo = item('select', { options = { 'A', 'B' }, widget = named('numberFont', card) })
rows = M.plan({
  item('group'),
    item('label', { text = 'Number font', widget = named('numberFontLabel', card) }), fontCombo,
    item('label', { text = '1234', widget = named('w1', fontRow) }),
    item('label', { text = '2580', widget = named('w2', fontRow) }),
  item('endgroup'),
  item('label', { text = 'Other', widget = named('w3', card) }),
})
eq(#rows, 4, 'card, field, end of the card and the label outside')
eq(rows[2].kind, 'field', 'the number font field stays')
eq(rows[4].item.text, 'Other', 'a label outside the preview stays')
eq(M.hasPreview(fontCombo), true, 'the number font has a preview')
eq(M.hasPreview(item('select', { widget = named('mousePreset') })), false, 'another combo box has none')
eq(M.hasPreview(item('select')), false, 'a widget without an id')
local pf = io.open(dir .. '../../../base-patches/0235-number-font-option.patch', 'r')
local patch = pf and pf:read('*a') or ''
if pf then pf:close() end
for control, preview in pairs(M.PREVIEWS) do
  eq(patch:find('id: ' .. control .. '\n', 1, true) ~= nil, true, 'patch 0235 has the control ' .. control)
  eq(patch:find('id: ' .. preview .. '\n', 1, true) ~= nil, true, 'patch 0235 has the preview ' .. preview)
end

-- combo box and slider values for the base widget
eq(M.comboIndex(2, 1, 3), 2, 'a new choice')
eq(M.comboIndex(2, 2, 3), nil, 'the choice it has')
eq(M.comboIndex(5, 1, 3), nil, 'out of the list')
eq(M.sliderValue(41.6, 40, 0, 100), 42, 'rounded')
eq(M.sliderValue(150, 40, 0, 100), 100, 'held to the range')
eq(M.sliderValue(40.2, 40, 0, 100), nil, 'the value it has')
eq(M.sliderValue('x', 40, 0, 100), nil, 'not a number')

print('optionsmirror_test: ' .. n .. ' checks, ' .. failed .. ' failed')
if failed > 0 then os.exit(1) end
