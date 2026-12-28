-- Next Goals: the pure parts of the panel and the tracker (no client API), tested by goalsview_test.lua.
-- Server: server/data/scripts/chaos/goals.lua (and ascension_tracker.lua), extended opcode 178 (JSON {action, data}):
--   goals {header = {level, done, total, season, more, next, nextName,
--                    band = {key, name, text, from, to, index, count}},
--          goals = [row], upcoming = [row], gear = [{text, where}], hunts = [{id, name, lo, hi, where}], hereWhere}
--     row = {key, level, state = open | done | locked, title, why, effort, where, progress, target, reward}
--     where = {k = window | info | tasks | finder | npc | temple | hunts | plan | room, m, f, page, q, id, pos, label}
--   tracker {rows = [{key, title, progress, target}]}
--   ascension {rows = [{key, title, progress, target, state}]}
--   spellquest {rows = [{key, title, progress, target, state}]}
--   tales {rows = [{key, title, hint, progress, target, state, where}]}
--   welcome {title, step, count, rows = [{key, title, progress, target, state, hint, where}]}   (welcomepath.lua, O370)
--   done {text}
-- The window code (goals.lua) keeps one GoalsView state and draws from it.
local function tr(s, ...) local g = (rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr) if g then return g(s, ...) end if select('#', ...) > 0 then return string.format(s, ...) end return s end -- i18n (client_chaos_locale)

GoalsView = {}
local V = GoalsView

-- tokens of client/tools/gen_ui_kit.py: warning, success, text.muted (UI revamp batch 5)
V.STATE_COLOR = { open = '#e3c04f', done = '#5fb35a', locked = '#9b8c77' }

local function list(value)
  local out = {}
  if type(value) == 'table' then
    for _, v in ipairs(value) do
      if type(v) == 'table' then out[#out + 1] = v end
    end
  end
  return out
end

local function num(v, d)
  return tonumber(v) or d or 0
end

-- the right margin of a goal row's title and why lines when the "?" of game_howitworks stands left of the go button:
-- the usual gap, the button and its gap (4) again; never less than the usual gap
function V.helpMargin(gap, buttonWidth)
  gap = tonumber(gap) or 8
  local w = tonumber(buttonWidth) or 0
  if w <= 0 then return gap end
  return gap + w + 4
end

function V.new()
  return { header = nil, goals = {}, upcoming = {}, gear = {}, hunts = {}, here = nil, tracker = {}, ascension = {}, spellquest = {}, side = {},
    welcome = {}, welcomeStep = 0, welcomeCount = 0 }
end

function V.onGoals(st, data)
  data = type(data) == 'table' and data or {}
  st.header = type(data.header) == 'table' and data.header or nil
  st.goals = list(data.goals)
  st.upcoming = list(data.upcoming)
  st.gear = list(data.gear)
  st.hunts = list(data.hunts)
  st.here = type(data.hereWhere) == 'table' and data.hereWhere or nil
  return st
end

function V.onTracker(st, data)
  st.tracker = list(type(data) == 'table' and data.rows or nil)
  return st
end

-- ascension {rows = [{key, title, progress, target, state = open | done}]}: the steps of the ascension quest (server
-- ascension_tracker.lua); no rows hides the section
function V.onAscension(st, data)
  st.ascension = list(type(data) == 'table' and data.rows or nil)
  return st
end

-- spellquest {rows = [...]}: the steps of the line spell quest the character is on (server spellquest_tracker.lua); same
-- rows as the ascension section (V.ascensionLine draws them); no rows hides the section
function V.onSpellQuest(st, data)
  st.spellquest = list(type(data) == 'table' and data.rows or nil)
  return st
end

-- tales {rows = [{key, title, hint, progress, target, state, where}]}: the side quests, the Archivist's tales in progress
-- (server tales_tracker.lua, O1206, owner 2026-12-28); no rows hides the section
function V.onSide(st, data)
  st.side = list(type(data) == 'table' and data.rows or nil)
  return st
end

-- welcome {title, step, count, rows}: the current step of the welcome path of a new character (server welcomepath.lua,
-- O370); no rows hides the section
function V.onWelcome(st, data)
  data = type(data) == 'table' and data or {}
  st.welcome = list(data.rows)
  st.welcomeStep, st.welcomeCount = num(data.step), num(data.count)
  st.welcomeChapter = type(data.chapterName) == 'string' and data.chapterName or ''
  -- the campaign's act quest (server campaign_core.lua K.trackerView) has no skip line
  st.welcomeNoSkip = data.noSkip == true
  return st
end

-- the colour of the tracker's first head, one per section as in tracker.otui: {kit token, hex}
function V.headColor(st)
  if #st.welcome > 0 then return { 'accent', '#ec8233' } end
  if #(st.side or {}) > 0 then return { 'accent.hover', '#fa9d50' } end
  if #st.tracker > 0 then return { 'warning', '#e3c04f' } end
  if #st.ascension > 0 then return { 'success', '#5fb35a' } end
  return { 'info', '#5c93d9' }
end

-- the main quest section's head (server mainquest.lua, O551; it replaced the welcome path): "Main Quest 13/103" (folded:
-- "Main Quest (13/103) +")
function V.welcomeTitle(st, folded)
  local i, n = num(st.welcomeStep), num(st.welcomeCount)
  if folded then return tr('Main Quest (%d/%d) +', i, n) end
  return tr('Main Quest %d/%d', i, n)
end

-- a main quest row: the usual ascension row line, with the weakest resistance group of a resistance step after it
function V.welcomeLine(r)
  local text, pct, color = V.ascensionLine(r)
  if type(r) == 'table' and type(r.detail) == 'string' and r.detail ~= '' then
    text = text .. '  (' .. r.detail .. ')'
  end
  return text, pct, color
end

-- mq {state, step, count, chapters = [{n, name, intro, from, to, done, total}], steps = [{i, key, ch, level, title, hint,
-- state = done | open | todo}], epilogue = [{key, level, title, text}]}: the whole quest for the chapter window (server mainquest.lua)
function V.onMQ(st, data)
  data = type(data) == 'table' and data or {}
  st.mq = {
    state = num(data.state, -1), step = num(data.step, 1), count = num(data.count),
    chapters = list(data.chapters), steps = list(data.steps), epilogue = list(data.epilogue),
    -- the campaign's page (server campaign_core.lua K.questState) has no Go and no Skip button
    noGo = data.noGo == true, hideGo = data.hideGo == true
  }
  return st
end

-- the chapter a window opens on: the chapter of the open step, else the first with steps left, else the first
function V.mqChapter(mq)
  if not mq then return 1 end
  for _, s in ipairs(mq.steps) do
    if s.state == 'open' then return num(s.ch, 1) end
  end
  for _, c in ipairs(mq.chapters) do
    if num(c.done) < num(c.total) then return num(c.n, 1) end
  end
  return 1
end

function V.mqChapterLine(c)
  -- the epilogue chapter has no count while it holds no steps (O750: Chapter 8 has steps)
  if num(c.n) >= 8 and num(c.total) == 0 then return tostring(c.name or '') end
  return tr('%s  %d/%d', tostring(c.name or ''), num(c.done), num(c.total))
end

-- the steps of one chapter (n), each {title, state, level, hint}; the epilogue cards for the last chapter
function V.mqSteps(mq, n)
  local out = {}
  if not mq then return out end
  for _, s in ipairs(mq.steps) do
    if num(s.ch) == n then out[#out + 1] = s end
  end
  return out
end

-- The campaign as quest lines of the Quest Log (mods/game_questlog, base patch 0263; owner 2026-12-18 "questline não
-- aparece aqui": the log of the side dock showed only its empty state, the server's quest log has no Chaos line). One
-- line a chapter (an act of the campaign), its steps as the missions, from the `mq` the Journal already gets.
-- -> {{id, name, completed, missions = {{name, description, completed}}}}; ids are negative (never a server quest id)
function V.mqQuestLines(mq)
  local out = {}
  if type(mq) ~= 'table' then return out end
  for _, c in ipairs(mq.chapters or {}) do
    local n = num(c.n)
    local missions = {}
    for _, s in ipairs(V.mqSteps(mq, n)) do
      local desc = tostring(s.hint or '')
      local held = V.mqItemText(s)
      if held then desc = held .. (desc ~= '' and '\n' .. desc or '') end
      if num(s.level) > 0 and s.state ~= 'done' then
        desc = tr('(level %d)', num(s.level)) .. (desc ~= '' and '\n' .. desc or '')
      end
      missions[#missions + 1] = { name = tostring(s.title or ''), description = desc, completed = s.state == 'done' }
    end
    if n >= 8 then
      for _, e in ipairs(mq.epilogue or {}) do
        missions[#missions + 1] = { name = tr('%s (from level %d)', tostring(e.title or ''), num(e.level)),
          description = tostring(e.text or ''), completed = false }
      end
    end
    if #missions > 0 then
      -- a chapter without a number gets an id past every chapter's (-1 .. -n stay the chapters', saved pins keep them)
      out[#out + 1] = { id = n > 0 and -n or -(1000 + #out + 1), name = tostring(c.name or ''),
        completed = num(c.total) > 0 and num(c.done) >= num(c.total), missions = missions }
    end
  end
  return out
end

-- the quest items of the open step (server mainquest.lua O553: `item` = {name, held, target}): what the character carries
function V.mqItemText(s)
  local it = type(s) == 'table' and s.item
  if type(it) ~= 'table' or s.state ~= 'open' then return nil end
  return tr('(%d/%d held)', num(it.held), num(it.target))
end

-- the kit glyph in front of a step of the Main Quest page (mainquest.lua): the kit check box sheet (16 x 128, cells of
-- 16: off at 0, on at 64) for a step to come and a done one, the kit side chevron (16 x 32, ">" at 16) for the open one.
-- Returns {source, clip}; the page draws it instead of the text marks "[x]", "[>]", "[ ]".
V.MQ_MARKS = {
  done = { source = '/images/chaos/kit/checkbox', clip = { x = 0, y = 64, width = 16, height = 16 } },
  open = { source = '/images/chaos/kit/chevron_side', clip = { x = 0, y = 16, width = 16, height = 16 } },
  todo = { source = '/images/chaos/kit/checkbox', clip = { x = 0, y = 0, width = 16, height = 16 } },
}
function V.mqStepMark(s)
  local state = type(s) == 'table' and s.state or nil
  if state == 'done' or state == 'open' then return V.MQ_MARKS[state] end
  return V.MQ_MARKS.todo
end

-- noMark: the page draws the kit glyph (V.mqStepMark) in front, so no text mark
function V.mqStepLine(s, noMark)
  local mark = s.state == 'done' and '[x] ' or (s.state == 'open' and '[>] ' or '[ ] ')
  if noMark then mark = '' end
  local held = V.mqItemText(s)
  local text = mark .. tostring(s.title or '')
  if held then text = text .. '  ' .. held end
  if num(s.level) > 0 and s.state ~= 'done' then
    return text .. '  ' .. tr('(level %d)', num(s.level))
  end
  return text
end

-- "Level 300-499: World bosses" / "Level 2000+: The apex"
function V.headerLine(h)
  if not h or type(h.band) ~= 'table' then return tr('Next Goals') end
  local b = h.band
  if b.to then
    return tr('Level %d-%d: %s', num(b.from, 1), num(b.to), tostring(b.name or ''))
  end
  return tr('Level %d+: %s', num(b.from, 1), tostring(b.name or ''))
end

function V.summaryLine(h)
  if not h then return '' end
  local parts = { tr('Goals done: %d / %d', num(h.done), num(h.total)) }
  if h.next then
    parts[#parts + 1] = tr('Next band at level %d: %s', num(h.next), tostring(h.nextName or ''))
  end
  return table.concat(parts, '   ')
end

-- the band strip: "4 / 13" bands, a percent of the way through the game's bands
function V.bandPercent(h)
  if not h or type(h.band) ~= 'table' then return 0 end
  local i, n = num(h.band.index, 1), math.max(1, num(h.band.count, 1))
  return math.floor(i * 100 / n)
end

-- one goal row: text lines, the bar, the button
function V.goalRow(r)
  local target = math.max(1, num(r.target, 1))
  local p = math.max(0, math.min(target, num(r.progress)))
  local out = { title = tostring(r.title or '?'), why = tostring(r.why or ''), effort = tostring(r.effort or ''),
    reward = '', state = r.state or 'open', color = V.STATE_COLOR[r.state or 'open'] or V.STATE_COLOR.open }
  if r.state == 'locked' then
    out.percent, out.label = 0, tr('Unlocks at level %d', num(r.level))
  elseif r.state == 'done' then
    out.percent, out.label = 100, tr('Done')
  else
    out.percent = math.floor(p * 100 / target)
    out.label = target == 1 and tr('Not yet') or string.format('%d / %d', p, target)
  end
  if r.reward and r.reward ~= '' and r.state ~= 'done' then
    out.reward = tr('Reward: %s', tostring(r.reward))
  end
  out.button = (r.state == 'open' and type(r.where) == 'table') and V.whereButton(r.where) or nil
  return out
end

-- the text of a "where" button
function V.whereButton(w)
  if type(w) ~= 'table' then return nil end
  if w.k == 'window' or w.k == 'info' then return tr('Open') end
  if w.k == 'tasks' then return tr('Kill Tasks') end
  if w.k == 'finder' then return tr('Item Finder') end
  if type(w.pos) == 'table' then return tr('Show on map') end
  if w.k == 'hunts' then return tr('Bestiary') end
  return nil
end

-- what a "where" button does (goals.lua runs it):
--   {call = 'module.function', args = {...}}   a window
--   {map = pos, label}                         a mark on the map
--   nil                                        nothing to do
-- O761: a "where" that opens the Helper (the main quest's first step): the client opens it on its Auto setup button
function V.isHelper(w)
  return type(w) == 'table' and w.k == 'window' and w.m == 'game_helper'
end

function V.action(w)
  if type(w) ~= 'table' then return nil end
  if w.k == 'window' and type(w.m) == 'string' and type(w.f) == 'string' then
    return { call = w.m .. '.' .. w.f, args = {} }
  elseif w.k == 'info' and type(w.page) == 'string' then
    return { call = 'game_chaosinfo.openPage', args = { w.page } }
  elseif w.k == 'tasks' then
    return { call = 'game_bestiary.showTasks', args = {} }
  elseif w.k == 'finder' and tonumber(w.id) then
    return { call = 'game_itemfinder.open', args = { tonumber(w.id) } }
  end
  local pos = type(w.pos) == 'table' and w.pos or nil
  if pos and tonumber(pos.x) and tonumber(pos.y) and tonumber(pos.z) then
    return { map = { x = tonumber(pos.x), y = tonumber(pos.y), z = tonumber(pos.z) }, label = tostring(w.label or '') }
  end
  if w.k == 'hunts' then
    return { call = 'game_bestiary.show', args = {} }
  end
  return nil
end

function V.huntLine(h)
  return tr('%s (levels %d-%d)', tostring(h.name or h.id or '?'), num(h.lo), num(h.hi))
end

function V.upcomingLine(r)
  return tr('Level %d: %s', num(r.level), tostring(r.title or '?'))
end

-- the tracker: "Defeat a world boss" and "0 / 1"
function V.trackerLine(r)
  local target = math.max(1, num(r.target, 1))
  local p = math.max(0, math.min(target, num(r.progress)))
  local count = target == 1 and '' or string.format('  %d/%d', p, target)
  return tostring(r.title or '?') .. count, math.floor(p * 100 / target)
end

-- an ascension row for the tracker: text (the count is shown when there are several steps, "Done" once finished),
-- the bar percent and the colour of the text
function V.ascensionLine(r)
  local target = math.max(1, num(r.target, 1))
  local p = math.max(0, math.min(target, num(r.progress)))
  local title = tostring(r.title or '?')
  if r.state == 'done' or p >= target then
    return title .. '  ' .. tr('Done'), 100, V.STATE_COLOR.done
  end
  local count = target == 1 and '' or string.format('  %d/%d', p, target)
  return title .. count, math.floor(p * 100 / target), V.STATE_COLOR.open
end

-- a tracker line broken into lines of at most `width` characters at the spaces (a word longer than that gets its own
-- line), so the whole goal shows in the narrow tracker. Returns the text with newlines and the line count.
function V.wrapLine(text, width)
  text = tostring(text or '')
  width = math.max(1, width or 28)
  local lines, cur = {}, ''
  for word in text:gmatch('%S+') do
    if cur == '' then
      cur = word
    elseif #cur + 1 + #word <= width then
      cur = cur .. ' ' .. word
    else
      lines[#lines + 1] = cur
      cur = word
    end
  end
  if cur ~= '' or #lines == 0 then lines[#lines + 1] = cur end
  return table.concat(lines, '\n'), #lines
end

function V.doneText(d)
  if type(d) ~= 'table' then return '' end
  return tr('Goal done: %s', tostring(d.text or ''))
end

-- "and 3 more from earlier levels"
function V.moreLine(h)
  local n = h and num(h.more) or 0
  if n <= 0 then return '' end
  return tr('and %d more from earlier levels', n)
end

-- Where the tracker sits: left edge of the visible map (right edge of the left side panels when the root has them),
-- half way down the map. A pure list of {edge, target id, target edge}, so a re-anchor after the side panels changed
-- (Options > Interface > Show Left Horizontal Panel can add or remove a left panel) equals the first anchoring.
function V.trackerAnchors(hasLeftPanels)
  return {
    { 'left', hasLeftPanels and 'gameLeftPanels' or 'gameMapPanel', hasLeftPanels and 'right' or 'left' },
    { 'verticalCenter', 'gameMapPanel', 'verticalCenter' },
  }
end

-- UI audit 2026-12-16: the tracker is docked under the minimap, right aligned with it, while the minimap window sits over
-- the map (the right column of the layout) and nothing else holds that place. map, mini: rects { x, y, width, height } on
-- the screen; w, h: the tracker's size; gap: the space under the minimap; bottomY: the lowest y it may reach (the hotbar
-- or the chat). others: rects of the windows that stand in the same column (Party, VIP List, Battle List lifted by
-- game_chaosdock): the tracker goes under every one it would meet (UI tour 2026-12-22: Party List covered its text).
-- Returns x, y of the tracker's top left, or nil when it does not fit there (it stays at the left edge).
function V.trackerDock(map, mini, w, h, gap, bottomY, others)
  if type(map) ~= 'table' or type(mini) ~= 'table' then return nil end
  local mx, mw, mh = num(mini.x), num(mini.width), num(mini.height)
  if mw <= 0 or mh <= 0 then return nil end
  local right = mx + mw
  if mx < num(map.x) or right > num(map.x) + num(map.width) + 2 then return nil end
  w, h = num(w), num(h)
  local x = math.max(num(map.x), right - w)
  local y = num(mini.y) + mh + num(gap)
  local moved = true
  while moved do -- y only grows past a rect's bottom, so each rect moves it once at most
    moved = false
    for _, r in ipairs(others or {}) do
      local rx, ry, rw, rh = num(r.x), num(r.y), num(r.width), num(r.height)
      if rw > 0 and rh > 0 and rx < x + w and rx + rw > x and ry < y + h and ry + rh + num(gap) > y then
        y, moved = ry + rh + num(gap), true
      end
    end
  end
  if bottomY ~= nil and y + h > num(bottomY) then return nil end
  return x, y
end

-- UI audit 2026-12-16: on a phone the tracker steps aside while the chat is open (the chat and the tracker share the
-- left half of a small screen)
function V.hideForChat(isPhone, chatOpen)
  return isPhone == true and chatOpen == true
end

-- A tall tracker (goals, ascension and spell quest together) centred on the map climbed over the character plate and
-- the buff bar top left and hid the health and mana bars (seen in a client 2026-11-27, V38, a Templar of level 1483
-- with the Ascension section open). Screen y of the map top, its height, the tracker's height and the lowest point of
-- the plate and buff bar (minY): nil keeps the centre, else the top margin from the map top that keeps it under them.
function V.trackerTopMargin(mapY, mapH, h, minY)
  mapY, mapH, h = num(mapY), num(mapH), num(h)
  if minY == nil then return nil end
  minY = num(minY)
  local top = mapY + math.floor((mapH - h) / 2)
  if top >= minY then return nil end
  return minY - mapY
end

-- F46: with goals, ascension and spell quest open the tracker (about 450 px) kept its top under the plate (V38) but its
-- bottom ran over the top of the chat. Screen y of the map top, its height, the tracker's height, the lowest point of the
-- plate and buff bar (minY, nil: none) and the top of the chat under it (maxY, nil: none). Returns the top margin from
-- the map top (nil: the centre fits) and the pixels the tracker still lacks between minY and maxY (0 when it fits:
-- goals.lua then shows fewer rows and a "+N more" line).
function V.trackerPlace(mapY, mapH, h, minY, maxY)
  mapY, mapH, h = num(mapY), num(mapH), num(h)
  local centre = mapY + math.floor((mapH - h) / 2)
  local top = centre
  if maxY ~= nil and top + h > num(maxY) then top = num(maxY) - h end
  if minY ~= nil and top < num(minY) then top = num(minY) end
  local over = 0
  if maxY ~= nil and top + h > num(maxY) then over = top + h - num(maxY) end
  if top == centre then return nil, over end
  return top - mapY, over
end

-- the rows to try next when the tracker lacks room: one fewer than shown, at least one (nil: nothing left to take)
function V.fewerRows(shown)
  shown = math.floor(num(shown))
  if shown <= 1 then return nil end
  return shown - 1
end

-- Tracker: at most `max` rows over the sections in order (V.SECTIONS). Returns the rows shown per
-- section and the count left out ("+N" line). max nil or below 1 shows everything. Phone and desktop both take 3 (UI audit 2026-12-16).
function V.budget(counts, max)
  local shown, hidden, left = {}, 0, tonumber(max) and math.floor(max) or nil
  if left and left < 1 then left = nil end
  for i, n in ipairs(counts) do
    n = math.max(0, num(n))
    local take = left and math.min(n, left) or n
    shown[i] = take
    hidden = hidden + (n - take)
    if left then left = left - take end
  end
  return shown, hidden
end

-- the tracker's rows by section, the main quest first, then the side quests (at most V.SIDE_MAX of them, so a full list of
-- tales leaves room for a goal), the goals, the ascension and the spell quest: {welcome, side, tracker, ascension,
-- spellquest = rows shown}, the count left out and the count shown
V.SIDE_MAX = 3
V.SECTIONS = { 'welcome', 'side', 'tracker', 'ascension', 'spellquest' }
function V.sectionRows(st, max)
  local counts, over = {}, 0
  for i, key in ipairs(V.SECTIONS) do
    counts[i] = #(st[key] or {})
    if key == 'side' and counts[i] > V.SIDE_MAX then
      over = counts[i] - V.SIDE_MAX
      counts[i] = V.SIDE_MAX
    end
  end
  local shown, hidden = V.budget(counts, max)
  local take, total = {}, 0
  for i, key in ipairs(V.SECTIONS) do
    take[key] = shown[i]
    total = total + shown[i]
  end
  return take, hidden + over, total
end

-- "+3 more"
function V.hiddenLine(n)
  n = num(n)
  if n <= 0 then return '' end
  return tr('+%d more', n)
end

-- a tracker position (x, y of the top left, pixels in the root panel) that keeps the whole tracker of w x h inside the
-- parent of pw x ph
function V.clampPosition(x, y, w, h, pw, ph)
  local function clamp(v, lo, hi) return math.max(lo, math.min(hi, v)) end
  return clamp(math.floor(num(x)), 0, math.max(0, num(pw) - num(w))), clamp(math.floor(num(y)), 0, math.max(0, num(ph) - num(h)))
end

-- a saved position of one character from the settings node {[name] = {x, y}}; nil when there is none
function V.savedPosition(node, name)
  local e = type(node) == 'table' and node[tostring(name or '')] or nil
  if type(e) ~= 'table' then return nil end
  local x, y = tonumber(e.x), tonumber(e.y)
  if not x or not y then return nil end
  return math.floor(x), math.floor(y)
end

-- a press and a release closer than this (pixels) is a click on the title (fold), farther is a drag
V.DRAG_THRESHOLD = 4
function V.isDrag(dx, dy)
  return math.abs(num(dx)) >= V.DRAG_THRESHOLD or math.abs(num(dy)) >= V.DRAG_THRESHOLD
end

-- whether the tracker shows: enabled, something to show (a row of any section), online, and
-- no other HUD has asked it aside (hiddenBy: key -> true; the dungeon kill counter and the invasion HUD, V35)
function V.trackerShown(st, enabled, online, hiddenBy)
  if not (enabled and online) then return false end
  if type(hiddenBy) == 'table' and next(hiddenBy) ~= nil then return false end
  st = st or {}
  return #(st.welcome or {}) > 0 or #(st.side or {}) > 0 or #(st.tracker or {}) > 0 or #(st.ascension or {}) > 0 or #(st.spellquest or {}) > 0
end

return V
