-- client_chaos_screenfit (O952): windows sized by a share of the game screen (the pure rules, share_logic_test.lua; the
-- engine side in screenfit.lua). Owner 2026-12-10, option "% com mínimo e máximo": a window of S.SHARES opens with a
-- width and a height that are a share of the game screen (the root widget), never smaller than its designed size (the
-- .otui size, or a minimum of its own) and never larger than S.MAX times it, inside the room the fit rule keeps (the
-- menu bar, the character plate, the hotbar). The extra room goes to the lists and scroll areas anchored to grow with
-- the window; an axis where no list grows keeps its designed size (S.grows). Text and icons do not scale here: that is
-- the interface scale of game_chaosuiscale (base patch 0129). The window is never made smaller here: a screen too small
-- for the designed size is the fit rule's (fit_logic.lua), which runs after this one.
-- Options > Interface "Window size" (base patch 0247, dataset key windowSize): 1 automatic (default), 2 fixed.
WindowShareLogic = {}
local S = WindowShareLogic

S.AUTO, S.FIXED = 1, 2
S.MAX = 1.5            -- a window never grows past this times its designed size
S.MARGIN = 4           -- interface pixels kept free at the screen's sides (WindowFitLogic.MARGIN)
S.GROW_MIN = 0.5       -- an axis is kept only when a list grows by at least this share of the window's growth
S.DEFAULT = { width = 0.55, height = 0.70 }

-- the windows that grow, by id: true takes S.DEFAULT; a table gives its own share (width, height) and may give `min` and
-- `max` ({ width, height } in interface pixels) for what its content needs. Each has a list or scroll area anchored to
-- the window's edges (share_logic_test.lua walks the real .otui trees: the list grows with the window, nothing meets).
S.SHARES = {
  -- lists of rows: a log, a ranking, a roster
  bossSpawnsWindow = true,        -- game_bossspawns: the boss rows
  candlemarkWindow = true,        -- game_candlemarks: the mark list
  conquestWindow = true,          -- game_conquest: the zone list
  deathRecapWindow = true,        -- game_deathrecap: the hits before the death
  dpsDetails = true,              -- game_dpsmeter: the damage rows
  factionsWindow = true,          -- game_factions: the faction rows
  guildWindow = true,             -- game_guild: the member rows
  huntWindow = true,              -- game_hunt: the hunt log
  leaderboardWindow = true,       -- game_leaderboard: the ranking
  partyFinderWindow = true,       -- game_partyfinder: the party rows
  raidWindow = true,              -- game_raid: the raid list
  referralWindow = true,          -- game_referral: the friends list
  battlegroundBoard = true,       -- game_battleground: the score rows
  playerInspectWindow = true,     -- game_playerinspect: the item list (it grows in height only)
  spellbookWindow = true,         -- game_spellbook: the spell list (height only)
  seasonWindow = true,            -- game_season: the reward track
  charmsWindow = true,            -- game_charms: the unlocks and the totals
  hideoutWindow = true,           -- game_hideout: the decor and placed lists
  loadoutsWindow = true,          -- game_loadouts: the slot list and the summary
  mentorWindow = true,            -- game_mentor: every tab is a list
  professionsWindow = true,       -- game_professions: the area and board lists
  stashFindWindow = { width = 0.45, height = 0.60 },   -- game_stash: a search box with its results under it
  -- the big windows that want more of the screen: a side list and a wide page
  bestiaryWindow = { width = 0.62, height = 0.78 },     -- categories, entries and the entry page
  craftingTableWindow = { width = 0.62, height = 0.78 },-- the recipe list and the materials
  itemFinderWindow = { width = 0.62, height = 0.75 },   -- the results and the item page
  chaosMarketWindow = { width = 0.65, height = 0.78 },  -- the offer list
  shopWindow = { width = 0.58, height = 0.72, max = { width = 960, height = 620 } }, -- the rail and the offers
  helpWindow = { width = 0.65, height = 0.78 },         -- the help list
  adminWindow = { width = 0.65, height = 0.80 },        -- categories, actions and parameters
}

-- windows left at their designed size, with the reason (named so they are not added by mistake)
S.EXCLUDED = {
  settingsWindow = 'its pages are fixed rows; a mirrored base page has no list to grow',
  craftingWindow = 'the forge, the recipe grid and the material slots are fixed; no list is anchored to the window',
  orbExchangeWindow = 'the trades box and the order form are fixed (fit_logic F.PARTS)',
  infinityTowerWindow = 'the floor ladder and the boss card are fixed panels',
  dungeonsWindow = 'sets its own size by the screen (DungeonsView.layoutFor)',
  wardrobeWindow = 'sets its own height when it opens (game_outfitextras)',
  supportsWindow = 'sets its own height by its layout (game_spellsupports)',
  pactWindow = 'its plates and limits table are fixed rows (fit_logic F.PARTS)',
  emberAtlasWindow = 'the atlas map is a fixed canvas; only the totals list would grow',
  riftAtlasWindow = 'the atlas map is a fixed canvas; only the totals list would grow',
  gambleWindow = 'a fixed grid of item slots: a bigger window leaves an empty strip',
  cardDeckWindow = 'a fixed grid of cards: a bigger window leaves an empty strip',
  masteryWindow = 'a small dialog',
  communityWindow = 'no scroll area: the Brazier week list is fixed rows',
  rewardsWindow = 'the daily calendar is a fixed grid',
  goalsWindow = 'fixed cards, no list anchored to the window',
  nemesisWindow = 'fixed cards, no list anchored to the window',
  lootFilterWindow = 'its two filter cards are fixed (fit_logic F.PARTS)',
  pvpWindow = 'one scrolled page of fixed cards',
}

local function num(v) return type(v) == 'number' and v == v and v ~= math.huge and v ~= -math.huge end

-- the share of a window id, or nil when it does not grow
function S.shareOf(id)
  if id == nil or S.EXCLUDED[id] then return nil end
  local e = S.SHARES[id]
  if e == true then return { width = S.DEFAULT.width, height = S.DEFAULT.height } end
  if type(e) == 'table' then
    return { width = e.width or S.DEFAULT.width, height = e.height or S.DEFAULT.height, min = e.min, max = e.max }
  end
  return nil
end

-- the option value read back: 1 automatic (also anything unknown, the default), 2 fixed
function S.mode(value)
  if value == S.FIXED or value == '2' or value == false or value == 'fixed' then return S.FIXED end
  return S.AUTO
end

-- one axis: the share of the screen, clamped to [designed or min, S.MAX x designed or max], then to the room; never
-- under the designed size (a smaller room is the fit rule's)
function S.axis(designed, share, screen, room, minV, maxV)
  if not (num(designed) and designed > 0) then return designed end
  if not (num(share) and share > 0 and num(screen) and screen > 0) then return designed end
  local lo = math.max(designed, num(minV) and minV or 0)
  local hi = num(maxV) and math.max(lo, maxV) or math.max(lo, math.floor(designed * S.MAX))
  local v = math.floor(screen * share)
  if v < lo then v = lo end
  if v > hi then v = hi end
  if num(room) and v > room then v = room end
  if v < designed then v = designed end
  return v
end

-- the size of a window: designed { width, height }, share (S.shareOf), screen { width, height, roomHeight } where
-- roomHeight(width) is the height the fit rule keeps for a window of that width (or a number, or nil for no limit).
-- Returns { width, height }.
function S.size(designed, share, screen)
  if type(designed) ~= 'table' or type(share) ~= 'table' or type(screen) ~= 'table' then return designed end
  local mn, mx = share.min or {}, share.max or {}
  local roomW = num(screen.width) and (screen.width - 2 * S.MARGIN) or nil
  local width = S.axis(designed.width, share.width, screen.width, roomW, mn.width, mx.width)
  local function roomAt(wd)
    local r = screen.roomHeight
    if type(r) == 'function' then r = r(wd) end
    return r
  end
  local function heightAt(room)
    return S.axis(designed.height, share.height, screen.height, room, mn.height, mx.height)
  end
  local room = roomAt(width)
  local height = heightAt(room)
  if width ~= designed.width then
    -- a wider window may lose the room beside the character plate (fit_logic F.clearTop): the width is grown only when
    -- the room it leaves holds the height the designed width would get (a 640 wide window at 1280 x 720 stood beside the
    -- plate at 560; at 704 it had to keep under the plate and was made lower than designed)
    local hD = heightAt(roomAt(designed.width))
    if num(room) and room < hD then width, height = designed.width, hD end
  end
  return { width = width, height = height }
end

-- did the lists take the room? before / after: the widgets of the window in the same order (as WindowFitLogic.verify
-- takes them, with `scroll` = a scroll area or list), dw / dh: what the window grew by. Returns { width = bool,
-- height = bool }: an axis is kept when a shown scroll area grew by at least S.GROW_MIN of the window's growth on it.
function S.grows(before, after, dw, dh)
  local out = { width = false, height = false }
  if type(before) ~= 'table' or type(after) ~= 'table' or #before ~= #after then return out end
  for i, a in ipairs(after) do
    local b = before[i]
    if a.scroll and a.shown and b.rect and a.rect then
      if num(dh) and dh > 0 and a.rect.height - b.rect.height >= dh * S.GROW_MIN then out.height = true end
      if num(dw) and dw > 0 and a.rect.width - b.rect.width >= dw * S.GROW_MIN then out.width = true end
    end
  end
  return out
end

-- the pairs of shown siblings that meet: a set of "i:j" (i < j, item indexes)
local function meeting(items)
  local byParent, out = {}, {}
  for i, a in ipairs(items) do
    if a.shown and a.rect and a.rect.width > 0 and a.rect.height > 0 then
      local list = byParent[a.parent or 0]
      if not list then list = {} byParent[a.parent or 0] = list end
      list[#list + 1] = i
    end
  end
  for _, list in pairs(byParent) do
    for x = 1, #list do
      for y = x + 1, #list do
        local p, q = items[list[x]].rect, items[list[y]].rect
        local ox = math.min(p.x + p.width, q.x + q.width) - math.max(p.x, q.x)
        local oy = math.min(p.y + p.height, q.y + q.height) - math.max(p.y, q.y)
        if ox > S.TOL and oy > S.TOL then out[math.min(list[x], list[y]) .. ':' .. math.max(list[x], list[y])] = true end
      end
    end
  end
  return out
end

-- did the growth keep the window whole? before / after as for S.grows (with `parent` = item index or 0, `id`), winBefore
-- / winAfter the window's rects. A shown widget must not end further under the window's bottom (or right edge) than it
-- did, nor get smaller, and two siblings that did not meet must not meet now (a decoration that covers the window, the
-- kit grain, meets the rest by design and may keep meeting them as both grow). Returns true, or false and the reason.
S.TOL = 1
function S.verify(before, after, winBefore, winAfter)
  if type(before) ~= 'table' or type(after) ~= 'table' or #before ~= #after then return false, 'the widgets changed' end
  local bottomB, bottomA = winBefore.y + winBefore.height, winAfter.y + winAfter.height
  local rightB, rightA = winBefore.x + winBefore.width, winAfter.x + winAfter.width
  for i, a in ipairs(after) do
    local b = before[i]
    if a.shown and b.shown then
      local name = tostring(a.id or i)
      if a.rect.y + a.rect.height - bottomA > math.max(0, b.rect.y + b.rect.height - bottomB) + S.TOL then
        return false, 'under the bottom: ' .. name
      end
      if a.rect.x + a.rect.width - rightA > math.max(0, b.rect.x + b.rect.width - rightB) + S.TOL then
        return false, 'past the right edge: ' .. name
      end
      if a.rect.height < b.rect.height - S.TOL or a.rect.width < b.rect.width - S.TOL then
        return false, 'smaller: ' .. name
      end
    end
  end
  local was = meeting(before)
  for k in pairs(meeting(after)) do
    if not was[k] then
      local i, j = k:match('^(%d+):(%d+)$')
      return false, 'overlap: ' .. tostring(after[tonumber(i)].id or i) .. ' / ' .. tostring(after[tonumber(j)].id or j)
    end
  end
  return true
end

-- is the size the window has now one this module or the fit rule left it at? rec = { designed, applied, fitted } (sizes
-- and the fitted height). A size of anyone else (the player through a resize border, a module that sets its own size)
-- is kept: the window leaves the share rule.
function S.ours(current, rec)
  if type(current) ~= 'table' or type(rec) ~= 'table' or type(rec.designed) ~= 'table' then return false end
  local widths, heights = { [rec.designed.width] = true }, { [rec.designed.height] = true }
  if type(rec.applied) == 'table' then
    widths[rec.applied.width] = true
    heights[rec.applied.height] = true
  end
  if num(rec.fitted) then heights[rec.fitted] = true end
  return widths[current.width] == true and heights[current.height] == true
end

-- UI audit 2026-12-16: on a phone a window covered the hotbar, the globes and the menu bar (the Spellbook, Character
-- Info, the Pact, the Wardrobe; the Wardrobe cut its colour palette and addon boxes, Skills its Offline Training row).
-- The band a phone window keeps inside: from under the menu bar (barBottom, else the root's top) to above the hotbar or
-- the top of a globe standing out of it (hudTop, else the root's bottom), margin pixels inside each. root = { y, height }.
-- Returns { top, height } or nil when the band has no room.
function S.mobileBand(root, barBottom, hudTop, margin)
  if type(root) ~= 'table' or not num(root.y) or not num(root.height) or root.height <= 0 then return nil end
  margin = num(margin) and margin or S.MARGIN
  local top = root.y
  if num(barBottom) and barBottom > root.y and barBottom < root.y + root.height then top = barBottom end
  local bottom = root.y + root.height
  if num(hudTop) and hudTop > top and hudTop < bottom then bottom = hudTop end
  local height = bottom - top - 2 * margin
  if height <= 0 then return nil end
  return { top = top + margin, height = height }
end

-- the y of a phone window of height h at y inside the band: kept when it fits, else moved in; a window taller than the
-- band starts at its top (its title in view; the screen fit's scroll shows the rest)
function S.mobileY(y, h, band)
  if type(band) ~= 'table' or not num(y) or not num(h) then return y end
  if h >= band.height then return band.top end
  return math.max(band.top, math.min(y, band.top + band.height - h))
end

return S
