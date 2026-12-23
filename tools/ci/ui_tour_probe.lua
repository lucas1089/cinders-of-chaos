-- Run only in the disposable workflow assembly, from server/. Read the checked-out
-- switches independently of hello/state so a missing packet cannot enable a card.
local root = assert(arg[1])
local function read(path)
  local f = assert(io.open(path, 'rb'))
  local s = f:read('*a'):gsub('\r\n', '\n')
  f:close()
  return s
end
local function write(path, s)
  assert(loadstring(s, path))
  local f = assert(io.open(path, 'wb'))
  assert(f:write(s))
  assert(f:close())
end
local function config(id)
  return assert(dofile('data/scripts/chaos/' .. id .. '_config.lua'))
end
local function enabled(id)
  local flag = config(id).enabled
  assert(type(flag) == 'boolean', id)
  return flag
end

local disabled = {}
local function gate(text, on)
  assert(type(text) == 'string' and text ~= '', 'missing registration')
  if not on then disabled[text] = true end
end
for _, e in ipairs(config('unlocks').entries) do
  if e.switch then gate(e.menu, enabled(assert(e.switch:match('^(%w[%w_]*)_config%.lua$')))) end
end
-- These two modules register dynamically, outside the level unlock table.
for _, id in ipairs({'emberatlas', 'realmwar'}) do
  local s = read(root .. 'game_' .. id .. '/' .. id .. '.lua')
  local text = s:match("addEntry,%s*'adventure',%s*{%s*text%s*=%s*'([^']+)'")
  gate(text, enabled(id))
end
local chase, rewards = enabled('chase_pity'), enabled('content_rewards')
local expected = {
  rift = chase, guardian = chase and rewards,
  waystone = chase and rewards and enabled('waystone_tiers'),
  divine = chase and enabled('rarityforge'), pocket = chase and enabled('pocketboss'),
  fragment = chase and enabled('pinnacle')
}
for _,boss in ipairs(config('pinnacle').bosses) do
  expected['pinnacle_' .. boss.key] = enabled('pinnacle')
end
local groups = {raid = enabled('raid'), pinnacle = enabled('pinnacle'), ascended = enabled('uber')}
local race, ranking = config('ssf_race'), config('leaderboard')
local boards = { [ranking.ladder.key] = true }
local found = false
for _, b in ipairs(ranking.boards) do
  if b.key == race.board then found = true end
  boards[b.key] = b.key ~= race.board or enabled('ssf_race')
end
assert(found, 'missing race board')
local function literal(t)
  local rows = {}
  for k,v in pairs(t) do rows[#rows+1] = ('[%q]=%s'):format(k, tostring(v)) end
  return '{' .. table.concat(rows, ',') .. '}'
end

-- Attach canonical IDs to actual widgets before translation/truncation. Read
-- the live model and search completion, including successful zero-hit queries.
local dir = root .. 'client_chaos_topbar/'
local hub = read(dir .. 'topbar_hub.lua')
local function insert(anchor, code)
  local i, j = hub:find(anchor, 1, true)
  assert(i and not hub:find(anchor, j+1, true), anchor)
  hub = hub:sub(1,j) .. '\n  ' .. code .. hub:sub(j+1)
end
insert("local w = g_ui.createWidget('ChaosHubCard', parent)", "w.auditKey = card.text")
insert('hint:setText(searchHint())\n  end',
       'results.auditQuery, results.auditCount = searchQuery, #list')
write(dir .. 'topbar_hub.lua', hub .. [[

function Hub.auditModel() return rebuildModel().hubs end
function Hub.auditPage() return currentHub(), openTab end
]])
write(dir .. 'topbar_unlocks.lua', read(dir .. 'topbar_unlocks.lua') .. [[

function U.auditState() return state end
]])
local collection = root .. 'game_collectionlog/collectionlog.lua'
write(collection, read(collection) .. [[

function auditCollection()
  if isShown() and state then return state, window.pityPanel.pityList:getChildren() end
end
]])
local tour = root .. 'test_uitour/uitour.lua'
write(tour, read(tour) .. '\nlocal disabled, boards = ' .. literal(disabled) .. ', ' .. literal(boards)
      .. '\nlocal expectedPity, activeGroups = ' .. literal(expected) .. ', ' .. literal(groups)
      .. '\n' .. read('../tools/ci/ui_tour_menu.lua'))
