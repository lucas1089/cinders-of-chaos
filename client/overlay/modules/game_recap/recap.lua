-- Session recap at login (O889; client/MANIFEST.md "game_recap"). After a relog the server (data/scripts/chaos/
-- session_recap.lua, extended opcode 177) sends the last hunting session (from the hunt tracker, hunt.lua) and what
-- happened while away (market sales), once; this window shows it. The client says at the hello whether it wants it:
-- option Options > Interface "Session recap at login" (sessionRecap, base patch 0234; without the patch the check box
-- of the window keeps the choice in g_settings). Rules: recaplogic.lua (recaplogic_test.lua). Not run in a client.
local L = RecapLogic

local window = nil
local handlers = {}
local reported = {}
local SETTING = 'chaosSessionRecap'
local updating = false

local function warn(name, err)
  if not reported[name] then
    reported[name] = true
    g_logger.warning('[recap] ' .. name .. ': ' .. tostring(err))
  end
end

local function safe(name, fn)
  return function(...)
    local ok, res = pcall(fn, ...)
    if not ok then warn(name, res) return nil end
    return res
  end
end

local function dataset()
  local s = modules.client_settings
  local opts = s and s.GameOptions
  if not opts or not opts.getDataSet then return nil end
  local ok, data = pcall(opts.getDataSet, opts, L.OPTION)
  if ok and type(data) == 'table' then return data end
  return nil
end

local function isOn()
  local d = dataset()
  if d then return L.isOn(d.value) end
  return g_settings.getString(SETTING) ~= '0'
end

local function setOn(on)
  local s = modules.client_settings
  if dataset() and s and s.setOption then
    pcall(s.setOption, L.OPTION, on)
  else
    g_settings.set(SETTING, on and '1' or '0')
  end
end

local function int(n)
  if ChaosLocale and ChaosLocale.int then return ChaosLocale.int(n) end
  return tostring(n)
end

local LABELS = {
  time = function() return tr('Time hunted') end,
  xp = function() return tr('Experience') end,
  loot = function() return tr('Loot value') end,
  profit = function() return tr('Profit') end,
  kills = function() return tr('Kills') end,
  top = function() return tr('Most killed') end,
  drop = function() return tr('Best drop') end,
}

function hide()
  if window and not window:isDestroyed() then window:destroy() end
  window = nil
end

local function show(r)
  hide()
  local ok, ui = pcall(g_ui.displayUI, 'recap')
  if not ok or not ui then return warn('ui', ui) end
  window = ui
  if r.away and r.away > 0 then
    window.awayLabel:setText(tr('You were away for %s.', L.duration(r.away)))
  else
    window.awayLabel:setText(tr('Welcome back.'))
  end
  local rows = L.rows(r, { int = int, duration = L.duration })
  window.sessionTitle:setVisible(#rows > 0)
  window.rows:setVisible(#rows > 0)
  for _, row in ipairs(rows) do
    local w = g_ui.createWidget('RecapRow', window.rows)
    w.label:setText(LABELS[row.id] and LABELS[row.id]() or row.id)
    w.value:setText(row.value)
    if row.loss then w.value:setColor('#f07a66') end -- danger.text
  end
  -- the card as tall as its rows (8 px padding round them)
  local rowH = 22
  pcall(function() rowH = window.rows:getChildren()[1]:getHeight() end)
  window.rows:setHeight(#rows > 0 and (#rows * rowH + 16) or 0)
  window.notesTitle:setVisible(#r.notes > 0)
  for _, n in ipairs(r.notes) do
    local w = g_ui.createWidget('RecapNote', window.notes)
    w:setText(n)
  end
  updating = true
  window.showAtLogin:setChecked(isOn())
  updating = false
  window:raise()
  window:focus()
end

-- Open Journal: the next goals of the level (game_goals), the recap closes
function openJournal()
  local goals = modules.game_goals
  hide()
  if goals and goals.openJournal then pcall(goals.openJournal, 'goals') end
end

function onShowToggle(checked)
  if updating then return end
  setOn(checked)
end

-- called by the settings module (dataset.lua, base patch 0234) when "Session recap at login" changes
function onOptionChange(value)
  if window and not window:isDestroyed() then
    updating = true
    window.showAtLogin:setChecked(L.isOn(value))
    updating = false
  end
end

local function onMessage(protocol, opcode, msg)
  if type(msg) ~= 'table' or msg.action ~= 'recap' then return end
  local r = L.parse(msg.data)
  if r and isOn() then show(r) end
end

local function onGameStart()
  hide()
  local protocol = g_game.getProtocolGame()
  if protocol then protocol:sendExtendedOpcode(L.OPCODE, json.encode(L.hello(isOn()))) end
end

function init()
  handlers.game = { onGameStart = safe('start', onGameStart), onGameEnd = hide }
  connect(g_game, handlers.game)
  ProtocolGame.registerExtendedJSONOpcode(L.OPCODE, safe('message', onMessage))
end

function terminate()
  disconnect(g_game, handlers.game)
  pcall(ProtocolGame.unregisterExtendedJSONOpcode, L.OPCODE)
  hide()
end
