-- Where a tile or a creature is on the game view right now, in screen pixels (O1117): the camera, the step of the own
-- character and the step of the creature counted in, the same maths as the quest marks (npcmarkmath.lua). Used by the party
-- marks (pings.lua) and by game_typing, which asks once per frame:
--   local f = MapSpot.frame()              nil without a map or a character
--   local p = MapSpot.tile(f, pos)         {x, y} the middle of a tile; nil on another floor
--   local p = MapSpot.name(f, creature)    {x, y} the middle of the top edge of the creature's name
MapSpot = {}
local S = MapSpot
local M = NpcMarkMath
local tracks = setmetatable({}, { __mode = 'k' }) -- creature -> {pos, from}: its last step
local DIRS = { ['0,-1'] = 0, ['1,0'] = 1, ['0,1'] = 2, ['-1,0'] = 3, ['1,-1'] = 4, ['1,1'] = 5, ['-1,1'] = 6, ['-1,-1'] = 7 }

local function walked(creature, size)
  local pos, t = creature:getPosition(), tracks[creature]
  if not t then
    t = { pos = pos }
    tracks[creature] = t
  elseif pos and t.pos and (pos.x ~= t.pos.x or pos.y ~= t.pos.y or pos.z ~= t.pos.z) then
    t.from, t.pos = t.pos, pos
  end
  if not t.from or not creature:isWalking() then return { x = 0, y = 0 } end
  local dir = DIRS[(t.pos.x - t.from.x) .. ',' .. (t.pos.y - t.from.y)]
  if not dir then return { x = 0, y = 0 } end
  local ms = creature:getStepDuration(false, dir)
  local x, y = M.walkOffset(t.from, t.pos, ms and ms > 0 and creature:getWalkTicksElapsed() / ms or 1, size)
  return { x = x, y = y }
end

function S.frame()
  local gi = modules.game_interface
  local map, me = gi and gi.getMapPanel and gi.getMapPanel(), g_game.getLocalPlayer()
  if not map or map:isDestroyed() or not me then return nil end
  local vis = map:getVisibleDimension()
  if not vis or vis.width <= 0 then return nil end
  local size = (g_sprites and g_sprites.spriteSize and g_sprites.spriteSize()) or 32
  local keep = map.isKeepAspectRatioEnabled and map:isKeepAspectRatioEnabled()
  local rect = M.mapRect(map.getPaddingRect and map:getPaddingRect() or map:getRect(), vis, keep, size)
  return { map = map, me = me, rect = rect, size = size, stretch = M.stretch(rect, vis, size), vis = vis, keep = keep,
           cam = map:getCameraPosition() or me:getPosition(), camOff = walked(me, size) }
end

function S.tile(f, pos, off)
  return M.tileCenter(f.rect, f.stretch, f.size, f.cam, f.camOff, pos, off)
end

function S.name(f, creature)
  local p = S.tile(f, creature:getPosition(), walked(creature, f.size))
  if not p then return nil end
  local disp = 8
  local ok, look = pcall(g_things.getThingType, (creature:getOutfit() or {}).type or 0, ThingCategoryCreature)
  if ok and look and look.getDisplacementY then disp = look:getDisplacementY() end
  local lift = creature.getInformationLift and creature:getInformationLift() or 0
  return { x = p.x, y = p.y - math.floor((f.size / 2 + disp + 2 + lift) * f.stretch) - 16 }
end

-- is a box w x h with its middle top at (x, y) at least partly on the shown map?
function S.shown(f, x, y, w, h)
  local r = f.rect
  return x + w / 2 > r.x and x - w / 2 < r.x + r.width and y + h > r.y and y < r.y + r.height
end
