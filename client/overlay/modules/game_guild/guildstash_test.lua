-- Exercise the permissions window across refreshes and out-of-order action replies.
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
function tr(s, ...) return string.format(s, ...) end
local function noop() end
local function widget()
  return setmetatable({
    setText = function(self, s) self.text = s end,
    isVisible = function(self) return self.shown end,
    show = function(self) self.shown = true end,
    hide = function(self) self.shown = false end,
    addOption = function(self, s) self.options[#self.options + 1] = s end,
    setCurrentIndex = function(self, i) self.selected = self.options[i] end,
    options = {}, setChecked = noop, setEnabled = noop, setVisible = noop, setColor = noop,
    destroyChildren = noop, clearOptions = noop, raise = noop, focus = noop, setTooltip = noop,
  }, {__index = function(t, k) t[k] = widget() return t[k] end})
end
local windows, row, sent = {}, nil, {}
g_ui = {
  displayUI = function(name) windows[name] = widget() return windows[name] end,
  createWidget = function(kind)
    local w = widget()
    if kind == 'GuildPermRow' then row = w end
    return w
  end,
}
json = {encode = function(data) return data end}
g_game = {getProtocolGame = function()
  return {sendExtendedOpcode = function(_, _, msg) sent[#sent + 1] = msg end}
end}
dofile(dir .. 'guildstashview.lua')
dofile(dir .. 'guildstash.lua')
local view = {
  active = true, role = {edit = true, settings = true, rank = 3}, settings = {newDays = 2},
  members = {{guid = 2, name = 'First', rank = 1}},
  rules = {{who = 'player', whoId = 99, limit = 2, view = true}},
}
local function refresh() onStashMessage('stash', view) end
refresh()
openStashPerms()
local days = windows.guildstash_perms.newDays
assert(row.who.selected == 'Player: #99', 'never display another player for a saved rule')
row.limit:onTextChange('invalid')
refresh()
saveStashPerms()
assert(#sent == 0, 'refresh must not discard an invalid limit')
row.limit:onTextChange('4')
days:onTextChange('-1')
saveStashPerms()
assert(#sent == 0, 'invalid days cannot be submitted')
days:onTextChange('8')
saveStashPerms()
assert(sent[1].data.settings.newDays == 8 and sent[1].data.rules[1].limit == 4)
onStashMessage('message', {source = 'stashTake', ok = true})
refresh()
row.limit:onTextChange('5')
onStashMessage('message', {source = 'stashPerms', ok = true})
refresh()
saveStashPerms()
assert(sent[2].data.rules[1].limit == 5 and sent[2].data.settings.newDays == 8, 'keep edits while saving')
onStashMessage('message', {source = 'stashPerms', ok = false})
refresh()
saveStashPerms()
assert(sent[3].data.rules[1].limit == 5, 'keep edits when the server rejects a save')
onStashMessage('message', {source = 'stashPerms', ok = true})
refresh()
assert(row.limit.text == '2' and days.text == '2', 'load the server state after confirmation')
print('guildstash_test: permissions refresh and save checks passed')
