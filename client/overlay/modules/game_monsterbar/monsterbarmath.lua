-- Pure part of game_monsterbar (monsterbarmath_test.lua): where the bar goes.
-- The bar is a child of the map panel, but the map panel is not the part of the game view you can see: in the
-- extended view it is taller than the window (it starts at y -80 at 1280x720, -120 at 1920x1080) and the top menu
-- bar and the side panels lie over it. The bar goes at the top of the part on screen, centred over the character
-- (the centre of the map panel) and moved sideways only as far as it takes to stay on screen and clear of the
-- character plate.
MonsterBarMath = {}
local M = MonsterBarMath

M.GAP = 6 -- below the top of what is visible (the menu bar or the window edge)
M.TOP_NOTICES = { 'saveWatchTimer', 'pvpZoneHud' } -- root panel children at the top centre the bar stays under

-- How big a monster is drawn (Creature:setDrawScale, base patch 0020). Owner 2026-10-31 (O351): "monstros como o
-- inferno juggernaut estao muito grandes, deixe esse tamanho somente pra bosses". Bosses and omens are drawn BOSS_SCALE
-- bigger; a rift guardian keeps its art; any other monster whose body is taller than BODY_MAX_H or wider than
-- BODY_MAX_W pixels (at 1x, from the outfit anchors: {centre x, ground row, top, left, right, ...}) is shrunk to fit,
-- never below SCALE_MIN (the engine's own floor). A 5x5 look (Inferno Juggernaut, 111 px tall) comes out at about 0.6.
M.BOSS_SCALE = 1.5
M.BODY_MAX_H = 68
M.BODY_MAX_W = 96
M.SCALE_MIN = 0.5
-- Looks drawn at their own size whatever the tier (seen in a client 2026-11-25, V5): Malgrath (outfit 3530, O637) plays its
-- attacks as effects that carry its body at the outfit's own pixel grid (client/tools/sprites/gen_malgrath_boss.py), and an
-- effect is never scaled; at BOSS_SCALE the standing boss was 1.5x its attacks, so it shrank at every attack and grew back.
M.NATIVE_LOOKS = { [3530] = true }
-- Looks drawn at a scale of their own whatever the tier (O768, owner 2026-11-25 "talath pode ser maior"): Talath (outfit 3529, a
-- 5x5 boss of O608, 107 x 120 px at 1x) at 1.75, about Malgrath's size (181 x 197 px at 1x); its attacks are tile effects, not
-- effects that carry its body, so it is scaled like any boss.
M.LOOK_SCALE = { [3529] = 1.75 }

function M.bodySize(anchor)
  if type(anchor) ~= 'table' or type(anchor[2]) ~= 'number' or type(anchor[3]) ~= 'number'
      or type(anchor[4]) ~= 'number' or type(anchor[5]) ~= 'number' then
    return nil
  end
  return anchor[5] - anchor[4], anchor[2] - anchor[3]
end

-- tier: the server's tier ('boss', ...) or nil while unknown; role: 'omen' | 'guardian' | nil; look: the outfit id (optional)
function M.drawScale(anchor, tier, role, look)
  if look and M.NATIVE_LOOKS[look] then
    return 1
  end
  if look and M.LOOK_SCALE[look] then
    return M.LOOK_SCALE[look]
  end
  if tier == 'boss' or role == 'omen' then
    return M.BOSS_SCALE
  end
  if role == 'guardian' then
    return 1
  end
  local w, h = M.bodySize(anchor)
  if not w or (h <= M.BODY_MAX_H and w <= M.BODY_MAX_W) then
    return 1
  end
  local f = math.min(M.BODY_MAX_H / math.max(h, 1), M.BODY_MAX_W / math.max(w, 1))
  return math.max(M.SCALE_MIN, math.floor(f * 100 + 0.5) / 100)
end

-- a body too big for an ordinary monster: the client asks the server for the tier at once, so a boss is never left shrunk
function M.isOversized(anchor)
  return M.drawScale(anchor, nil, nil) < 1
end

-- how wide the part of the map panel on screen is
function M.room(panel, limits)
  limits = limits or {}
  return math.min(panel.x + panel.width, limits.right or math.huge) - math.max(panel.x, limits.left or -math.huge)
end

-- the minimap window floats over the map's top right corner: the bar's row ends at its left edge (O1220, a 960 px wide
-- window drew the boss bar under it). `map`: its rect, nil when it is closed or in a side panel.
M.ROW = 110 -- how far under limits.top the bar's row reaches
function M.clipMap(panel, limits, map)
  if map and map.width > 0 and map.x > panel.x + panel.width / 2 and map.y < (limits.top or panel.y) + M.ROW then
    limits.right = math.min(limits.right or math.huge, map.x)
  end
  return limits
end

-- the free width beside the character plate when a bar of `least` pixels fits there, else the whole view's
function M.rowRoom(panel, limits, plate, least)
  local room = M.room(panel, limits)
  if plate and plate.width > 0 and plate.y < (limits.top or panel.y) + M.ROW then
    local beside = M.room(panel, { left = plate.x + plate.width + M.GAP, right = limits.right })
    if beside >= least then return math.min(room, beside) end
  end
  return room
end

local function overlaps(a, x, y, w, h)
  return a.x < x + w and x < a.x + a.width and a.y < y + h and y < a.y + a.height
end

-- `side`: the gap beside a rect of `avoid` (nil: `gap`).
-- panel: the map panel rect; limits: {left, right, top, bottom} of the screen not covered (each may be nil);
-- width, height: the bar; avoid: rects that lie over the map near its top (the character plate in the top left
-- corner reaches under the bar at 1024 px wide): the bar moves right of them while it fits, else below them.
-- Returns the bar's margin-top (from the panel's top, for anchors.top: parent.top) and its offset from the panel's
-- horizontal centre (margin-left, for anchors.horizontalCenter: parent.horizontalCenter).
function M.place(panel, limits, width, height, gap, avoid, side)
  limits = limits or {}
  gap = gap or M.GAP
  side = side or gap
  local x1, y1 = panel.x, panel.y
  local x2, y2 = panel.x + panel.width, panel.y + panel.height
  if limits.left then x1 = math.max(x1, limits.left) end
  if limits.right then x2 = math.min(x2, limits.right) end
  if limits.top then y1 = math.max(y1, limits.top) end
  if limits.bottom then y2 = math.min(y2, limits.bottom) end

  local top = y1 + gap
  if top + height > y2 then top = math.max(y1, y2 - height) end -- a very short view: as high as it fits

  local center = panel.x + math.floor(panel.width / 2)
  local left = center - math.floor(width / 2)
  if left + width > x2 then left = x2 - width end
  if left < x1 then left = x1 end -- a view narrower than the bar: its left edge stays on screen

  for _, a in ipairs(avoid or {}) do
    if a.width > 0 and a.height > 0 and overlaps(a, left, top, width, height) then
      if a.x + a.width + side + width <= x2 and a.x < left + math.floor(width / 2) then
        left = a.x + a.width + side
      elseif a.y + a.height + gap + height <= y2 then
        top = a.y + a.height + gap
      end
    end
  end
  return top - panel.y, left + math.floor(width / 2) - center
end

-- what covers the map: the window's edges (the root panel), the side panels, the console and action bars below it and
-- the top menu bar. `rect(id)` gives the rect of the root panel's visible child `id`, or nil.
function M.screenLimits(root, rect)
  local limits = { left = root.x, right = root.x + root.width, top = root.y, bottom = root.y + root.height }
  local lp = rect('gameLeftPanels')
  if lp then limits.left = math.max(limits.left, lp.x + lp.width) end
  local rp = rect('gameRightPanels')
  if rp then limits.right = math.min(limits.right, rp.x) end
  for _, id in ipairs({ 'bottomSplitter', 'gameBottomActionPanel', 'gameBottomPanel', 'chaosHotbar' }) do
    local b = rect(id)
    if b and b.y > root.y + root.height / 2 then limits.bottom = math.min(limits.bottom, b.y) end
  end
  local bar = rect('chaosMenuBar')
  if bar and bar.y < root.y + 60 then limits.top = math.max(limits.top, bar.y + bar.height) end
  -- the notices of the top centre (the server save timer, the PvP zone HUD): the bar goes under them, never over them
  -- (owner 2026-12-18: "Server save in 1:24" sat on the bar's plaque)
  for _, id in ipairs(M.TOP_NOTICES) do
    local n = rect(id)
    if n and n.y < root.y + root.height / 3 then limits.top = math.max(limits.top, n.y + n.height) end
  end
  return limits
end
