local dir = (debug.getinfo(1, 'S').source:sub(2):match('^(.*[/\\])') or '')
local widgets, scheduled = {}, {}
local noop = function() end

local function widget(id)
  if not widgets[id] then
    widgets[id] = {
      visible = false,
      recursiveGetChildById = function(_, name) return widget(name) end,
      setVisible = function(self, visible) self.visible = visible end,
      setText = function(self, text) self.text = text end,
      show = function(self) self.visible = true end,
      hide = function(self) self.visible = false end,
      isVisible = function(self) return self.visible end,
      getChildren = function() return {} end,
    }
    setmetatable(widgets[id], {__index = function() return noop end})
  end
  return widgets[id]
end

g_ui = {displayUI = function() return widget('window') end}
rootWidget = {getWidth = function() return 1280 end, getHeight = function() return 720 end}
ChaosEndlessStage = {place = noop}
tr = function(s) return s end
json = {decode = function(payload) return payload end}
scheduleEvent = function(fn) scheduled[#scheduled + 1] = fn end
local function flush()
  local pending = scheduled
  scheduled = {}
  for _, fn in ipairs(pending) do fn() end
end

dofile(dir .. 'infinity_tower.lua')
local milestones, podium = {}, {}
populateMilestones = function(rows) milestones[#milestones + 1] = rows end
populatePodium = function(rows) podium[#podium + 1] = rows end
populateRankings, populateSeasonInfos = noop, noop

show()
assert(widget('loadingLabel').visible, 'loading label visible on first open')
assert(not widget('rewardPanel').visible, 'milestones hidden before server data')
selectTab('season')
assert(not widget('podiumPanel').visible, 'podium hidden before server data')
flush()
assert(#milestones == 0 and #podium == 0, 'no fallback prizes were populated')

local first = {action = 'open', milestones = {{points = 60000, items = {{id = 3031, count = 300}}}}}
local latest = {action = 'update', milestones = first.milestones, topRewards = {{place = 1}}}
onExtendedOpcode(nil, 214, first)
onExtendedOpcode(nil, 214, latest)
flush()
assert(not widget('loadingLabel').visible and widget('podiumPanel').visible)
assert(#milestones == 1 and milestones[1] == latest.milestones, 'only the latest payload renders')
assert(#podium == 1 and podium[1] == latest.topRewards)
selectTab('tower')
assert(widget('rewardPanel').visible and not widget('podiumPanel').visible)
print('tower loading: no placeholder rewards; latest server data and both tabs passed')
