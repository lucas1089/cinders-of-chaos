-- Container tidy (O889), the pure part of game_containertidy (containertidy.lua runs it; tidylogic_test.lua).
-- Tidy never removes an item. It plans one ordinary item move at a time, the same move as a drag with the mouse, and
-- the engine checks each like a player's own:
--   1. stack: a stackable item goes onto the first stack of the same item that has room (up to 100);
--   2. bags: an empty bag goes into the bag that already holds only empty bags (or into the first empty bag); which
--      bags are empty the server says (data/scripts/chaos/container_tidy.lua, extended opcode 162: the client sees
--      inside a bag only once it is open);
--   3. at the end the open windows of empty bags close.
-- After every move the plan starts again from what the container holds then (stateless): a move the server refused, or
-- an item the player moved meanwhile, only changes the next plan. No engine calls. Lua 5.1 / LuaJIT and Lua 5.3.
ContainerTidyLogic = {}
local L = ContainerTidyLogic

L.OPCODE = 162
L.STACK = 100           -- the largest stack
L.MOVE_MS = 220         -- one move this often
L.PEEK_MS = 320         -- after a bag move, ask the server again this much later
L.MAX_STEPS = 80        -- one tidy does at most this many moves

-- items = {{slot, id, count, stackable, container}} (slots of the window, 0 first) -> {from, to, count} or nil
function L.stackStep(items)
  local firstRoom = {}
  local list = {}
  for _, it in ipairs(items or {}) do
    if type(it) == 'table' and it.slot and it.id then list[#list + 1] = it end
  end
  table.sort(list, function(a, b) return a.slot < b.slot end)
  for _, it in ipairs(list) do
    if it.stackable and (it.count or 0) > 0 then
      local target = firstRoom[it.id]
      if target and target.slot ~= it.slot then
        local room = L.STACK - target.count
        return { from = it.slot, to = target.slot, count = math.min(it.count, room) }
      end
      if (it.count or 0) < L.STACK and not target then firstRoom[it.id] = it end
    end
  end
  return nil
end

-- the peek: {cid, e = [absolute slots of empty bags], k = [[absolute slot, free]]}, first = the window's first absolute
-- index (pages). -> {empty = [window slots], keepers = [{slot, free}]}
function L.parseBags(data, first)
  first = tonumber(first) or 0
  local out = { empty = {}, keepers = {} }
  if type(data) ~= 'table' then return out end
  for _, s in ipairs(type(data.e) == 'table' and data.e or {}) do
    s = tonumber(s)
    if s and s >= first then out.empty[#out.empty + 1] = s - first end
  end
  for _, k in ipairs(type(data.k) == 'table' and data.k or {}) do
    local s, free = type(k) == 'table' and tonumber(k[1]), type(k) == 'table' and tonumber(k[2])
    if s and free and s >= first then out.keepers[#out.keepers + 1] = { slot = s - first, free = free } end
  end
  table.sort(out.empty)
  table.sort(out.keepers, function(a, b) return a.slot < b.slot end)
  return out
end

-- one bag move: bags from L.parseBags, isBag(slot) -> the client sees a container there (a guard against a stale peek)
-- -> {from, to} or nil
function L.bagStep(bags, isBag)
  isBag = isBag or function() return true end
  local keeper
  for _, k in ipairs(bags.keepers or {}) do
    if k.free > 0 and isBag(k.slot) then keeper = k.slot break end
  end
  local empties = {}
  for _, s in ipairs(bags.empty or {}) do
    if isBag(s) then empties[#empties + 1] = s end
  end
  if not keeper then
    if #empties < 2 then return nil end
    keeper = table.remove(empties, 1)
  end
  for _, s in ipairs(empties) do
    if s ~= keeper then return { from = s, to = keeper } end
  end
  return nil
end

-- the open windows to close at the end: empty, and a bag inside another (the main backpack stays open)
-- windows = {{id, count, hasParent}}
function L.toClose(windows)
  local out = {}
  for _, w in ipairs(windows or {}) do
    if w.hasParent and (w.count or 0) == 0 then out[#out + 1] = w.id end
  end
  table.sort(out)
  return out
end

function L.peek(cid)
  return { action = 'peek', data = { cid = cid } }
end

-- the button size (UI revamp batch 2, docs/UI_DESIGN_SYSTEM.md section 6): at least the kit's desktop hit size (20 px, the
-- 19 px title band and one pixel) and its 32 px touch target on a phone. The glyph stays 12 / 18 px in the middle.
function L.buttonSize(mobile)
  return mobile and 32 or 20
end

function L.glyphSize(mobile)
  return mobile and 18 or 12
end

-- a phone: the 32 px button hangs below the 19 px title band, so the contents start under it (nil: leave the base 19 / 20)
function L.contentsTop(mobile)
  return mobile and 36 or nil
end

return L
