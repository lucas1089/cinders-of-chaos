-- Credits page: every third-party source of the game (docs/CREDITS.md, generated into credits_data.lua by
-- client/tools/gen_credits.py). UI revamp batch 13: a page of the Help window (game_helpsearch), rail entry Credits.
-- Opened by the login screen's CREDITS button (client_chaos_login) and by System > Credits in the Chaos menu bar
-- (client_chaos_topbar), also on the login screen: the Help window works offline. What it draws: creditsview.lua.

local page
local pageHooks
local STYLE = {
  intro = 'CreditsIntro', section = 'CreditsSection', note = 'CreditsNote', name = 'CreditsName',
  line = 'CreditsLine', credit = 'CreditsCredit'
}

local function host()
  local m = modules and modules.game_helpsearch
  if m and m.helpPage then return m end
  return nil
end

local function render()
  if not page then return end
  local area = page:getChildById('creditsArea')
  area:destroyChildren()
  for _, b in ipairs(CreditsView.blocks(ChaosCreditsData, tr)) do
    local label = g_ui.createWidget(STYLE[b.style] or 'CreditsLine', area)
    label:setText(b.text)
    label:setColor(b.color)
  end
  local scroll = page:getChildById('creditsScroll')
  if scroll then scroll:setValue(0) end
end

function show()
  local h = host()
  if h then h.openHelp('credits') end
end

function hide()
  local h = host()
  if h and h.isHelpOpen('credits') then h.closeHelp() end
end

function toggle()
  local h = host()
  if h and h.isHelpOpen('credits') then hide() else show() end
end

function init()
  local h = host()
  if not h then
    g_logger.warning('[credits] the Help window (game_helpsearch) is not loaded')
    return
  end
  g_ui.importStyle('credits')
  local parent = h.helpPage('credits')
  if not parent then return end
  page = g_ui.createWidget('CreditsPage', parent)
  -- each time it shows: the headings follow the language chosen since
  pageHooks = { onShow = function() render() end }
  h.registerPage('credits', pageHooks)
end

function terminate()
  local h = host()
  if h and pageHooks then h.unregisterPage('credits', pageHooks) end
  if page then page:destroy() end
  page, pageHooks = nil, nil
end
