-- client_chaos_screenfit (owner 2026-12-23): which side of the screen a window belongs to and what it closes. Pure rules
-- (panel_logic_test.lua, the engine side in screenfit.lua; client/MANIFEST.md "Windows by side").
--  * left:  a window the player works in (character, bestiary, guild, a vendor, the market). It opens at the left edge
--           under the menu bar and closes the left or full one that was open. The dock on the right stays.
--  * right: the dock and the inventory (game_chaosdock, game_cinderspanels). They are not windows of this list.
--  * full:  a map or a gallery that wants the whole screen: it closes both sides, and any side closes it.
--  * no slot: dialogs, settings, help and overlays open in the middle as before and close nothing by this rule.
WindowPanelLogic = {}
local P = WindowPanelLogic

P.MARGIN = 4
P.DOCK_COVER = 0.25    -- a left window may run over this share of the dock; past it the dock closes

P.SLOTS = {
  -- the character
  cindersSheet = 'left', spellbookWindow = 'left', supportsWindow = 'left', loadoutsWindow = 'left', charmsWindow = 'left',
  pactWindow = 'left', cardDeckWindow = 'left', hideoutWindow = 'left', professionsWindow = 'left',
  pouchesWindow = 'left', helperWindow = 'left', lootFilterWindow = 'left', huntWindow = 'left', dpsDetails = 'left',
  -- what to do
  goalsWindow = 'left', rewardsWindow = 'left', seasonWindow = 'left', bestiaryWindow = 'left',
  bossSpawnsWindow = 'left', conquestWindow = 'left', raidWindow = 'left', descentWindow = 'left',
  slaughterWindow = 'left',
  candlemarkWindow = 'left', nemesisWindow = 'left', factionsWindow = 'left', realmWarWindow = 'left',
  pvpWindow = 'left', battlegroundBoard = 'left', leaderboardWindow = 'left', itemFinderWindow = 'left',
  -- people
  guildWindow = 'left', guildStashWindow = 'left', partyFinderWindow = 'left', mentorWindow = 'left',
  referralWindow = 'left', communityWindow = 'left', playerInspectWindow = 'left',
  -- vendors and benches: beside the inventory
  chaosMarketWindow = 'left', shopWindow = 'left', craftingWindow = 'left', craftingTableWindow = 'left',
  orbExchangeWindow = 'left', gambleWindow = 'left',
  -- the whole screen
  riftAtlasWindow = 'full', emberAtlasWindow = 'full', dungeonsWindow = 'full', infinityTowerWindow = 'full',
  wardrobeWindow = 'full',
}

-- windows of the hub list that keep the middle of the screen, with the reason
P.CENTRE = {
  amountWindow = 'a dialog', autoBuildSlotWindow = 'a dialog of the passive tree', brazierWindow = 'a dialog of the community window',
  giftOfferWindow = 'a dialog of the store', guildStashPermsWindow = 'a dialog of the guild stash',
  masteryWindow = 'a dialog of the passive tree', paragonWindow = 'opens over the passive tree',
  buildToolsWindow = 'opens over the passive tree', trialsWindow = 'opens over the passive tree',
  slaughterRest = 'the choice of a rest, over the fight', partyInviteWindow = 'a question', pvpZoneConfirm = 'a question', seasonJoinWindow = 'a question at the login',
  reportWindow = 'a dialog', stashFindWindow = 'the search box of the stash, beside it',
  mapMarkerSettings = 'settings', mapOverlaySettings = 'settings', partyFramesSettings = 'settings',
  settingsWindow = 'settings', helpWindow = 'help over what it explains', deathRecapWindow = 'opens by itself after a death',
  adminWindow = 'staff only', chaosPerfWindow = 'an overlay with its own corner',
}

function P.slotOf(id)
  return id ~= nil and P.SLOTS[id] or nil
end

-- a window of slot `new` opens: does the open one of slot `old` close?
function P.closes(new, old)
  if not new or not old then return false end
  return new == 'full' or old == 'full' or new == old
end

-- the place of a left window: the left edge, under the menu bar; one too tall for that room starts higher, never above
-- the screen (its title stays in view)
function P.leftPlace(size, root, barBottom, inset)
  local m = P.MARGIN + (inset or 0)
  local top = math.max(root.y, barBottom or root.y) + m
  local low = root.y + root.height - size.height - m
  return { x = root.x + math.max(0, math.min(m, root.width - size.width)), y = math.max(root.y, math.min(top, low)) }
end

-- the width of the dock a window at `x` covers is more than it may
function P.overDock(x, width, root, dockWidth)
  if not dockWidth or dockWidth <= 0 then return false end
  return x + width - (root.x + root.width - dockWidth) > dockWidth * P.DOCK_COVER
end

return P
