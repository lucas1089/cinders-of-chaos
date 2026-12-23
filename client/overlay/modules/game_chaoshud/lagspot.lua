-- game_chaoshud: the connection label of the base client ("Low lag (32 ms)", in any language: a text that ends in a
-- number of ms in brackets) kept clear of the character plate and the rest of the HUD (UI tour 2026-12-10: on a phone
-- it stood over the portrait). The pure rules, lagspot_test.lua; the engine side in chaoshud.lua (moveLag).
LagSpot = {}
local L = LagSpot

L.GAP = 6
L.EDGE = 4  -- pixels kept from the screen's top and left edges

local function num(v) return type(v) == 'number' and v == v and v ~= math.huge and v ~= -math.huge end
local function rectOk(r) return type(r) == 'table' and num(r.x) and num(r.y) and num(r.width) and num(r.height) and r.width > 0 and r.height > 0 end

-- is this the connection label's text: "... (N ms)" at its end
function L.isLagText(s)
  return type(s) == 'string' and s:match('%(%s*%d+%s*ms%s*%)%s*$') ~= nil
end

local function overlaps(a, b)
  return math.min(a.x + a.width, b.x + b.width) - math.max(a.x, b.x) > 0
    and math.min(a.y + a.height, b.y + b.height) - math.max(a.y, b.y) > 0
end

local function inside(r, root)
  return r.x >= root.x and r.y >= root.y and r.x + r.width <= root.x + root.width and r.y + r.height <= root.y + root.height
end

local function clear(r, hud)
  for _, o in ipairs(hud) do
    if overlaps(r, o) then return false end
  end
  return true
end

-- where the label of `rect` goes: nil when it covers no HUD piece (left where it is) or when no spot is free; else
-- {x, y}: right of the plate level with its top, right of it level with its bottom, under it, in that order; the first
-- spot on the screen that covers no HUD piece. plate: the character plate's rect, hud: list of rects (the plate may be
-- among them), root: the screen.
function L.place(rect, plate, hud, root)
  if not (rectOk(rect) and rectOk(root)) then return nil end
  local list = {}
  for _, o in ipairs(type(hud) == 'table' and hud or {}) do if rectOk(o) then list[#list + 1] = o end end
  if rectOk(plate) then list[#list + 1] = plate end
  local w, h = rect.width, rect.height
  -- UI audit 2026-12-16: the label stood at the screen's top edge with its top rows cut; it keeps L.EDGE pixels inside
  local edgeY = root.y + L.EDGE
  local clipped = rect.y < edgeY or rect.x < root.x
  if clipped then
    local r = { x = math.max(rect.x, root.x + L.EDGE), y = math.max(rect.y, edgeY), width = w, height = h }
    if inside(r, root) and clear(r, list) then return { x = r.x, y = r.y } end
  elseif clear(rect, list) then
    return nil
  end
  if not rectOk(plate) then return nil end
  local spots = {
    { x = plate.x + plate.width + L.GAP, y = math.max(plate.y, edgeY) },
    { x = plate.x + plate.width + L.GAP, y = plate.y + plate.height - h },
    { x = plate.x, y = plate.y + plate.height + L.GAP },
  }
  for _, p in ipairs(spots) do
    local r = { x = p.x, y = p.y, width = w, height = h }
    if inside(r, root) and clear(r, list) then return { x = p.x, y = p.y } end
  end
  return nil
end

-- the rect that holds every rect of the list (nil: none of them is usable): the label with its icon and its fps line
function L.union(rects)
  local x1, y1, x2, y2
  for _, r in ipairs(type(rects) == 'table' and rects or {}) do
    if rectOk(r) then
      x1, y1 = math.min(x1 or r.x, r.x), math.min(y1 or r.y, r.y)
      x2, y2 = math.max(x2 or r.x + r.width, r.x + r.width), math.max(y2 or r.y + r.height, r.y + r.height)
    end
  end
  return x1 and { x = x1, y = y1, width = x2 - x1, height = y2 - y1 } or nil
end

return L
