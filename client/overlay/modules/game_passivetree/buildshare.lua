-- Build code panel of the passive tree window: export / import a build (server/data/scripts/chaos/buildshare.lua).
-- The server encodes, decodes and validates; the client never decodes a code itself. It asks for a preview and shows
-- what the server sends: the nodes that would be allocated (shown in the tree), points needed vs. owned, what changes
-- and the price. Apply sends the code back with the price the preview showed.
--   buildExport -> buildCode {code}, buildPreview {code} -> buildPreview {...} | buildError {message},
--   buildApply {code, cost} -> buildApplied {message} | buildError {message}
-- The full build code (O391, buildcode.lua ChaosBuildCode, "CC1-"): Copy Full Build asks buildExport {full = true}
-- (the server adds the worn gear's server ids) and adds the class, level and the helper's spell rotation. Pasting one
-- shows what it holds and sends only its inner tree code to the same server preview, so the server's class and respec
-- rules decide what can be applied. The website draws it at page?plugin=chaos&p=build&c=CODE.
local function tr(s, ...) local g = (rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr) if g then return g(s, ...) end if select('#', ...) > 0 then return string.format(s, ...) end return s end -- i18n (client_chaos_locale)
ChaosTreeHandlers = ChaosTreeHandlers or {}
local buildWindow = nil
local preview = nil
local confirmBox = nil
local cardSummary = nil -- what a pasted full build code holds, shown above the server's preview

local function alive()
  if buildWindow and buildWindow.isDestroyed and buildWindow:isDestroyed() then
    buildWindow = nil -- the tree window was destroyed (logout)
  end
  return buildWindow
end

local function child(id)
  alive()
  return buildWindow and buildWindow:recursiveGetChildById(id)
end

-- the page is shown: the Build Code tab of the Build window is open (buildtools.lua; a window of its own without it)
local function isOpen()
  if not alive() then
    return false
  end
  if isBuildToolsOpen then
    return isBuildToolsOpen('code')
  end
  return buildWindow:isVisible()
end

local function setPreviewText(text, color)
  local label = child('previewText')
  if label then
    if cardSummary and text and text ~= '' then
      text = cardSummary .. '\n' .. text
    end
    label:setText(text or '')
    label:setColor(color or '#f0e4d0') -- ChaosKit text.primary
  end
end

local function refreshButtons()
  local apply, cancel = child('applyButton'), child('cancelButton')
  if apply then
    apply:setEnabled(preview ~= nil and preview.change == true)
  end
  if cancel then
    cancel:setEnabled(preview ~= nil)
  end
end

function openBuildShare()
  local tree = getTreeWindow()
  if not tree then
    return
  end
  if not alive() then
    -- the Build Code page of the Build window (buildtools.lua)
    buildWindow = g_ui.loadUI('buildshare', (buildPage and buildPage('code')) or tree)
  end
  if showBuildTools then
    showBuildTools('code')
  else
    buildWindow:show()
    buildWindow:raise()
    buildWindow:focus()
  end
  refreshButtons()
end

local function closeConfirm()
  if confirmBox then
    confirmBox:destroy()
    confirmBox = nil
  end
end

-- leave the preview: the tree shows the saved allocation again
function cancelBuildPreview()
  closeConfirm()
  cardSummary = nil
  if preview then
    preview = nil
    sendAction('requestNodesUnlocked')
    sendAction('requestPoints')
  end
  setPreviewText('')
  refreshButtons()
end

-- leaves the preview; hides the Build window while its Build Code tab is the open one
function closeBuildShare()
  cancelBuildPreview()
  if isBuildToolsOpen then
    if isBuildToolsOpen('code') then
      hideBuildTools()
    end
  elseif buildWindow then
    buildWindow:hide()
  end
end

function toggleBuildShare()
  if isOpen() then
    closeBuildShare()
  else
    openBuildShare()
  end
end

function destroyBuildShare()
  closeConfirm()
  preview = nil
  if buildWindow then
    buildWindow:destroy()
    buildWindow = nil
  end
end

function exportBuild()
  cardSummary = nil
  sendAction('buildExport')
end

function exportFullBuild()
  cardSummary = nil
  sendAction('buildExport', {full = true})
end

-- the spell ids of the helper's rotation (the shooter profile), else the Auto rotation preset of the class and level
local function rotationSpells(player)
  local ids = {}
  local helper = modules.game_helper and modules.game_helper._Helper
  if helper and helper.getShooterProfile and ChaosAutoRotation and ChaosAutoRotation.ruleIds then
    local okProfile, profile = pcall(helper.getShooterProfile)
    if okProfile and profile then
      ids = ChaosAutoRotation.ruleIds(profile.rules)
    end
  end
  if #ids == 0 and ChaosAutoRotation and ChaosAutoRotation.presetFor and player then
    local preset = ChaosAutoRotation.presetFor(player:getVocation(), player:getLevel())
    for i, id in ipairs(preset and preset.spells or {}) do
      ids[i] = id
    end
  end
  return ids
end

local function spellName(id)
  local spells = modules.game_chaosspells and modules.game_chaosspells.ChaosSpellData
  local data = rawget(_G, 'ChaosAutoRotationData')
  return ChaosBuildCode.spellName(id, spells, data and data.spells)
end

local SLOT_NAMES = {[1] = 'Head', [2] = 'Amulet', [4] = 'Armour', [5] = 'Right hand', [6] = 'Left hand', [7] = 'Legs',
  [8] = 'Feet', [9] = 'Ring', [10] = 'Ammo'}

local function codeError(kind)
  local texts = {
    empty = tr('Paste a build code into the box first.'),
    toolong = tr('That build code is too long.'),
    format = tr('That is not a full build code (they start with CC1-).'),
    version = tr('That full build code is from a newer format than this client reads. Update the client.'),
    checksum = tr('That build code is damaged: the checksum does not match (check for a typo).'),
    tree = tr('The passive tree part of that build code is damaged.'),
  }
  return texts[kind] or tr('That build code is damaged (check for a typo or a missing part).')
end

-- the lines of a pasted full build code: class and level, spells, gear
local function cardLines(card)
  local lines = {}
  local class = ChaosBuildCode.className(card.class)
  if class and card.level then
    lines[#lines + 1] = tr('Full build: %s, level %d.', class, card.level)
  elseif class then
    lines[#lines + 1] = tr('Full build: %s.', class)
  else
    lines[#lines + 1] = tr('Full build code.')
  end
  if #card.spells > 0 then
    local names = {}
    for i, id in ipairs(card.spells) do
      names[i] = spellName(id)
    end
    lines[#lines + 1] = tr('Spells: %s.', table.concat(names, ', '))
  end
  if #card.gear > 0 then
    local slots = {}
    for i, g in ipairs(card.gear) do
      slots[i] = tr(SLOT_NAMES[g.slot] or '?')
    end
    lines[#lines + 1] = tr('Gear in %d slots: %s (the website shows the items).', #card.gear, table.concat(slots, ', '))
  end
  return table.concat(lines, '\n')
end

function pasteBuild()
  local edit = child('codeEdit')
  if edit then
    edit:setText((g_window.getClipboardText() or ''):gsub('%s+', ' '):sub(1, 1000))
  end
end

function importBuild()
  local edit = child('codeEdit')
  local code = edit and edit:getText() or ''
  if code:gsub('%s', '') == '' then
    setPreviewText(tr('Paste a build code into the box first.'), '#f07a66')
    return
  end
  cardSummary = nil
  local full = ChaosBuildCode.extract(code)
  if full then
    local card, kind = ChaosBuildCode.decode(full)
    if not card then
      setPreviewText(codeError(kind), '#f07a66')
      return
    end
    cardSummary = cardLines(card)
    if not card.tree then
      setPreviewText(tr('This code has no passive tree to import.'), '#e3c04f')
      return
    end
    code = card.tree -- only the tree goes to the server's preview and its rules
  end
  setPreviewText(tr('Asking the server for a preview...'))
  sendAction('buildPreview', {code = code})
end

function applyBuild()
  if not preview or not preview.change then
    return
  end
  closeConfirm()
  local price = (preview.cost or 0) > 0 and (tr('%s gold coins', formatGold(preview.cost))) or 'free'
  local text = tr('Apply this build (%d nodes%s)?\nPrice: %s.', preview.applied or 0,
    (preview.removed or 0) > 0 and tr(', %d of your nodes taken back', preview.removed) or '', price)
  local sentCode, sentCost = preview.code, preview.cost or 0
  local function ok()
    sendAction('buildApply', {code = sentCode, cost = sentCost})
    closeConfirm()
  end
  confirmBox = displayGeneralBox(tr('Import build'), text, {
    {text = tr('Apply'), callback = ok},
    {text = tr('Cancel'), callback = closeConfirm},
    anchor = AnchorHorizontalCenter
  }, ok, closeConfirm)
end

-- ------------------------------------------------------------------------------------------------ server messages
ChaosTreeHandlers.buildCode = function(data)
  if type(data) ~= 'table' or type(data.code) ~= 'string' then
    return
  end
  openBuildShare()
  local edit = child('codeEdit')
  if data.full then
    local player = g_game.getLocalPlayer()
    local spells = rotationSpells(player)
    local gear = type(data.gear) == 'table' and data.gear or {}
    local code = ChaosBuildCode.encode({
      class = player and ChaosBuildCode.classOfVocation(player:getVocation()) or nil,
      level = player and player:getLevel() or nil,
      tree = data.code,
      spells = spells,
      gear = gear,
    })
    if not code then
      setPreviewText(tr('The full build code could not be made.'), '#f07a66')
      return
    end
    if edit then
      edit:setText(code)
    end
    g_window.setClipboardText(code)
    setPreviewText(tr('Your full build code (passive tree, %d spells, %d items) was copied to the clipboard.\nPaste it on Discord, or open it on the website: Build page.',
      #spells, #gear))
    return
  end
  if edit then
    edit:setText(data.code)
  end
  g_window.setClipboardText(data.code)
  setPreviewText(tr('Your build code (%d nodes%s) was copied to the clipboard.\nShare it, or paste it in chat as a build link: [build %s]',
    #(data.nodes or {}), data.paragon and tr(' and your Paragon points') or '', data.code))
end

ChaosTreeHandlers.buildPreview = function(data)
  if type(data) ~= 'table' then
    return
  end
  local tree = getTreeWindow()
  if not tree or not tree:isVisible() then
    return -- a chat preview (!build import) while the window is closed: the chat has the summary
  end
  openBuildShare()
  preview = data
  local edit = child('codeEdit')
  if edit and edit:getText() == '' then
    edit:setText(data.code or '')
  end
  local lines = {data.summary or ''}
  lines[#lines + 1] = tr('Points: the build needs %d, you own %d.', data.wanted or 0, data.points or 0)
  if data.change then
    lines[#lines + 1] = tr('The tree shows the build now. Apply Build to take it, Cancel Preview to go back.')
  end
  setPreviewText(table.concat(lines, '\n'), data.change and '#f0e4d0' or '#e3c04f')
  showTreeAllocation(data.nodes or {}, true, data.masteries)
  refreshButtons()
end

ChaosTreeHandlers.buildError = function(data)
  local text = type(data) == 'table' and data.message or tr('The build could not be imported.')
  if isOpen() then
    setPreviewText(text, '#f07a66')
  else
    sendMessageBox(tr('Build code'), text)
  end
end

ChaosTreeHandlers.buildApplied = function(data)
  preview = nil
  refreshButtons()
  setPreviewText(type(data) == 'table' and data.message or tr('Build imported.'), '#5fb35a')
end
