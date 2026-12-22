-- Main Quest page of the Journal (game_goals, O551): the chapters, their steps and the epilogue, from the server's `mq`
-- message (GoalsView.onMQ). Functions are of the module (initMainQuest and terminateMainQuest are called from goals.lua,
-- which owns the channel and the Journal). UI revamp batch 5: a page of the Journal, no window of its own.

local V = GoalsView
local mqPanel
local chosen -- the chapter shown

local function kit(name, hex) local K = rawget(_G, 'ChaosKit'); return (K and K.color and K.color(name, hex)) or hex end

local function shown()
  return mqPanel ~= nil and isJournalOpen and isJournalOpen('mainquest')
end

-- the intro, each step's title and hint and each chapter row as tall as their wrapped lines: a hint of two lines in a
-- narrow page wraps to five and ran over the next row, a step title and a chapter name ran past the edge (O760)
local fitEvent
local function textHeight(label)
  local ok, size = pcall(function() return label:getTextSize() end)
  local h = ok and type(size) == 'table' and size.height
  return type(h) == 'number' and h or 0
end

local function fitRows()
  fitEvent = nil
  if not shown() then return end
  local ih = textHeight(mqPanel.introLabel)
  if ih > 0 then mqPanel.introLabel:setHeight(math.max(32, ih + 2)) end
  for _, b in ipairs(mqPanel.chapterList:getChildren()) do
    b:setHeight(math.max(36, textHeight(b) + 14))
  end
  -- a kit card has 8 px padding on each side: the row is its two texts, the gap and 16 px
  for _, row in ipairs(mqPanel.stepList:getChildren()) do
    local th = math.max(14, textHeight(row.title))
    row.title:setHeight(th)
    local h = math.max(14, textHeight(row.hint))
    row.hint:setHeight(h)
    row:setHeight(math.max(56, th + h + 20))
  end
end

local function fitLater()
  if fitEvent then removeEvent(fitEvent) end
  fitEvent = scheduleEvent(fitRows, 50)
end

-- "Skip chapter": the first click asks, a second one within SKIP_CONFIRM_MS skips
local SKIP_CONFIRM_MS = 4000
local skipArmed, skipEvent
local function resetSkip()
  skipArmed = false
  if skipEvent then removeEvent(skipEvent) skipEvent = nil end
  if mqPanel then mqPanel.skipChapterButton:setText(tr('Skip chapter')) end
end

local hooks = {
  onShow = function()
    chosen = nil
    resetSkip()
    sendData('mqOpen')
    drawMainQuest()
  end,
  onHide = function() resetSkip() end,
}

function initMainQuest(page)
  if not page then return end
  pcall(g_ui.importStyle, 'mainquest') -- its own .otui: goals.otui does not carry MainQuestPanel
  mqPanel = g_ui.createWidget('MainQuestPanel', page)
  connect(mqPanel, { onGeometryChange = fitLater })
  registerPage('mainquest', hooks)
end

function terminateMainQuest()
  if fitEvent then removeEvent(fitEvent) fitEvent = nil end
  if skipEvent then removeEvent(skipEvent) skipEvent = nil end
  if unregisterPage then pcall(unregisterPage, 'mainquest', hooks) end
  mqPanel = nil -- destroyed with the Journal
end

local function mq()
  local st = mqState()
  return st and st.mq or nil
end

local function stepColor(s)
  if s.state == 'done' then return kit('success', '#5fb35a') end
  if s.state == 'open' then return kit('warning', '#e3c04f') end
  return kit('text.muted', '#9b8c77')
end

function drawMainQuest()
  if not shown() then return end
  local data = mq()
  mqPanel.waitLabel:setVisible(data == nil)
  mqPanel.chapterList:destroyChildren()
  mqPanel.stepList:destroyChildren()
  if not data then
    mqPanel.goButton:setEnabled(false)
    mqPanel.skipChapterButton:setEnabled(false)
    return
  end
  chosen = chosen or V.mqChapter(data)
  for _, c in ipairs(data.chapters) do
    local b = g_ui.createWidget('MQChapterButton', mqPanel.chapterList)
    b:setText(V.mqChapterLine(c))
    b:setChecked(tonumber(c.n) == chosen)
    local n = tonumber(c.n)
    b.onClick = function() chosen = n drawMainQuest() end
  end
  local intro = ''
  for _, c in ipairs(data.chapters) do
    if tonumber(c.n) == chosen then intro = tostring(c.intro or '') end
  end
  mqPanel.introLabel:setText(intro)
  -- Chapter 8 (O750): its steps, then the epilogue cards
  for _, s in ipairs(V.mqSteps(data, chosen)) do
    local row = g_ui.createWidget('MQStepRow', mqPanel.stepList)
    -- the kit glyph in front of the step (V.mqStepMark), not the text marks "[x]", "[>]", "[ ]"
    local mark = V.mqStepMark(s)
    row.mark:setImageSource(mark.source)
    row.mark:setImageClip(mark.clip)
    row.mark:setVisible(true)
    row.title:setMarginLeft(22)
    row.title:setText(V.mqStepLine(s, true))
    row.title:setColor(stepColor(s))
    row.hint:setText(tostring(s.hint or ''))
  end
  if chosen >= 8 then
    for _, e in ipairs(data.epilogue) do
      local row = g_ui.createWidget('MQStepRow', mqPanel.stepList)
      row.title:setText(tr('%s (from level %d)', tostring(e.title or ''), tonumber(e.level) or 0))
      row.hint:setText(tostring(e.text or ''))
    end
  end
  mqPanel.goButton:setEnabled(data.state == 0)
  mqPanel.skipChapterButton:setEnabled(data.state == 0)
  -- the campaign's acts have no Go and no Skip (owner 2026-12-19); the lists then take the buttons' row (a hidden widget
  -- keeps its place, and both frames hang from goButton.top)
  mqPanel.goButton:setVisible(not data.noGo and not data.hideGo)
  mqPanel.skipChapterButton:setVisible(not data.noGo)
  local gap = data.noGo and -mqPanel.goButton:getHeight() or 8
  mqPanel.chapterFrame:setMarginBottom(gap)
  mqPanel.stepFrame:setMarginBottom(gap)
  fitLater()
end

function showMainQuest()
  openJournal('mainquest')
end

function hideMainQuest()
  if shown() then hide() end
end

function toggleMainQuest()
  if shown() then hide() else showMainQuest() end
end

function skipChapter()
  if not skipArmed then
    skipArmed = true
    mqPanel.skipChapterButton:setText(tr('Click again to skip'))
    skipEvent = scheduleEvent(function() skipEvent = nil resetSkip() end, SKIP_CONFIRM_MS)
    return
  end
  resetSkip()
  sendData('mqSkip', { scope = 'chapter' })
  scheduleEvent(function() sendData('mqOpen') end, 300)
end

-- the Go button: the open step's where, as a click on the tracker row does it
function goCurrentStep()
  local st = mqState()
  if st and st.mq and st.mq.hideGo then return end
  local r = st and st.welcome and st.welcome[1]
  if not r then return end
  if V.action(r.where) then runWhere(r.where) end
  sendData('mqGo', { step = r.key })
end
