-- The waystone device window (the glue; the rules are waystonelogic.lua, tested there). The base server's waystone
-- system sends "show" on extended opcode 202 when the device is used (or a Waystone Tier is used on it, or in the own
-- hideout: server/tools/patch_waystone_hideout.py part 2); this window lists the tiers (all fifteen with part 3, in a scroll list: it showed six rows and no scrollbar, beta 2026-10-24) with
-- their monster level and the count the player carries, opens the portals of the picked one and sets the portal look. Protocol: waystonelogic.lua.
-- UI revamp batch 10: no window of its own any more. The page is the Device tab of the Rift Atlas window
-- (game_riftatlas atlasPage('device')); the tab shows while the device is in use, the window's X closes it.
local W = ChaosWaystone

local window
local rows = {}
local rowWidgets = {}
local selected = 1
local looks = {}
local building = false

local function send(msg)
  local protocol = g_game.getProtocolGame()
  if protocol then
    protocol:sendExtendedOpcode(W.OPCODE, json.encode(msg))
  end
end

local function setStatus(text)
  if window then window.statusLabel:setText(text or '') end
end

local function refreshButtons()
  if not window then return end
  local row = rows[selected]
  window.openButton:setEnabled(W.teleportRequest(row) ~= nil)
  local source = W.sourceText(row, tr)
  if source ~= '' then setStatus(source) end
end

local function pick(i)
  selected = i
  local w = rowWidgets[i]
  if w then
    w:focus()
    -- a deep tier picked by its waystone is scrolled into view (seen 2026-11-26: Tier XX picked, rows I-VI shown)
    -- (again after the new rows took their place)
    window.tierList:ensureChildVisible(w)
    scheduleEvent(function()
      if window and not w:isDestroyed() then window.tierList:ensureChildVisible(w) end
    end, 80)
  end
  refreshButtons()
end

local function showRows()
  if not window then return end
  window.tierList:destroyChildren()
  rowWidgets = {}
  for i, r in ipairs(rows) do
    local w = g_ui.createWidget('WaystoneTierRow', window.tierList)
    w.item:setItemId(r.look)
    w.name:setText(tr('Waystone Tier %s', r.roman))
    local count, level = W.countText(r, tr), W.levelText(r, tr)
    w.count:setText(level ~= '' and count ~= '' and (level .. '  ' .. count) or (level .. count))
    w:setOpacity(r.usable and 1 or 0.55)
    w.onFocusChange = function(self, focused)
      self:setChecked(focused)
      if focused then
        selected = i
        refreshButtons()
      end
    end
    rowWidgets[i] = w
  end
end

local function atlas() return modules.game_riftatlas end

function show()
  if not window then return end
  local a = atlas()
  if a and a.openAtlas then a.openAtlas('device', true) end
end

function hide()
  local a = atlas()
  if a and a.closeDevice then a.closeDevice() end
end

function openPortals()
  local req = W.teleportRequest(rows[selected])
  if not req then
    setStatus(tr('You carry no waystone of this tier.'))
    return
  end
  setStatus(tr('Opening the portals...'))
  send(req)
end

function askLooks()
  send({ action = 'choice' })
end

local function showLooks(list)
  if not window then return end
  looks = list
  local box = window.infoCard.lookBox
  building = true
  box:clearOptions()
  for _, c in ipairs(list) do
    box:addOption(c.text, c.id)
  end
  building = false
  box:setVisible(#list > 0)
  setStatus(#list > 1 and tr('Pick a portal look.') or tr('Only the default look is unlocked.'))
end

local function onLookChange(box, text, data)
  if building or data == nil then return end
  send({ action = 'choice_apply', choiceId = tonumber(data) })
end

local function onExtendedOpcode(protocol, opcode, buffer)
  local okDecode, msg = pcall(json.decode, buffer)
  if not okDecode or not window then return end
  local kind, text = W.classify(msg, tr)
  if kind == 'show' then
    rows = W.rows(msg)
    showRows()
    window.infoCard.lookBox:setVisible(false)
    setStatus('')
    show()
    pick(W.firstRow(rows, msg.pick))
  elseif kind == 'close' then
    hide()
    if text and modules.game_textmessage and modules.game_textmessage.displayGameMessage then
      modules.game_textmessage.displayGameMessage(text)
    end
  elseif kind == 'choices' then
    showLooks(W.choices(msg))
  elseif kind == 'status' then
    setStatus(text)
  end
end

local function onGameEnd()
  hide()
  rows, rowWidgets, looks = {}, {}, {}
end

-- the page lives in the Rift Atlas window; without that window there is no device page (logged once)
local function buildPage()
  local a = atlas()
  local host = a and a.atlasPage and a.atlasPage('device')
  if not host then
    g_logger.warning('[waystone] no device page: game_riftatlas is not loaded')
    return
  end
  g_ui.importStyle('waystone')
  window = g_ui.createWidget('WaystonePage', host)
  window:fill('parent')
  window.infoCard.lookBox.onOptionChange = onLookChange
end

function init()
  buildPage()
  ProtocolGame.registerExtendedOpcode(W.OPCODE, onExtendedOpcode)
  connect(g_game, { onGameEnd = onGameEnd })
end

function terminate()
  disconnect(g_game, { onGameEnd = onGameEnd })
  ProtocolGame.unregisterExtendedOpcode(W.OPCODE)
  if window and not window:isDestroyed() then window:destroy() end
  window = nil
end
