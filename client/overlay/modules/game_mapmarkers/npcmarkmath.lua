-- Pure helpers of the marks over NPC heads (O415; no client API), tested by npcmarkmath_test.lua.
-- The server (poi.lua action npcmarks) says which NPC, by name, has a quest for this character: new (a gold "!": a quest
-- to start), ready (a gold "?": a step to turn in or report here), progress (a grey "?": a quest of this NPC in progress,
-- O1031), locked (a grey "!": a quest that waits for a level).
-- npcmarks.lua draws one small image over each such NPC in view. The screen maths is the same as the NPC dialogue's
-- (game_npctalk): the visible tiles fill the map widget, a walking creature is drawn back toward the tile it left.
NpcMarkMath = {}
local M = NpcMarkMath

M.ICONS = '/images/chaos/mapmarkers/'
-- O1031: progress (a grey "?": a quest of this NPC the character is on, not ready to turn in yet)
M.MARKS = { new = 'npcmark_new', ready = 'npcmark_ready', progress = 'npcmark_progress', locked = 'npcmark_locked' }
M.BOB_MS = 1000              -- O1031: the mark rises and sinks once a second
M.BOB_PX = 1.5               -- by this many art pixels (times the mark's scale on screen)
M.WIDTH, M.HEIGHT = 16, 24   -- the art (client/tools/gen_mapmarker_art.py)
M.TICK_MS = 33               -- how often the marks follow the NPCs and the camera while any is in view
M.MAX = 40                   -- marks the client keeps

local function lower(s)
  return tostring(s or ''):lower()
end

-- the image of a mark kind, or nil for an unknown one
function M.image(mark)
  local name = M.MARKS[mark]
  return name and (M.ICONS .. name) or nil
end

-- a server message {full, set = [{n, m}], clear = [name]} -> a clean one (unknown marks and junk dropped)
function M.parse(data)
  local out = { full = false, set = {}, clear = {} }
  if type(data) ~= 'table' then return out end
  out.full = data.full == true
  for _, e in ipairs(type(data.set) == 'table' and data.set or {}) do
    if type(e) == 'table' and type(e.n) == 'string' and e.n ~= '' and M.MARKS[e.m] then
      out.set[#out.set + 1] = { n = e.n, m = e.m }
    end
  end
  for _, n in ipairs(type(data.clear) == 'table' and data.clear or {}) do
    if type(n) == 'string' and n ~= '' then out.clear[#out.clear + 1] = n end
  end
  return out
end

-- the marks by NPC name (lower case) -> mark kind; a full message starts again, a difference changes what it names.
-- Returns the number of marks kept (at most M.MAX: later ones are ignored).
function M.apply(state, msg)
  if msg.full then
    for k in pairs(state) do state[k] = nil end
  end
  for _, n in ipairs(msg.clear) do state[lower(n)] = nil end
  local count = 0
  for _ in pairs(state) do count = count + 1 end
  for _, e in ipairs(msg.set) do
    local key = lower(e.n)
    if state[key] == nil then
      if count >= M.MAX then break end
      count = count + 1
    end
    state[key] = e.m
  end
  return count
end

-- the mark kind of an NPC by its name, or nil
function M.markFor(state, name)
  return state[lower(name)]
end

-- ---------------------------------------------------------------- where it goes on the screen
-- screen pixels per sprite pixel: the visible tiles fill the map rect (cut to its aspect, never letterboxed)
function M.stretch(mapRect, vis, spriteSize)
  spriteSize = spriteSize or 32
  if not vis or vis.width <= 0 or vis.height <= 0 then return 1 end
  return math.max(mapRect.width / (vis.width * spriteSize), mapRect.height / (vis.height * spriteSize))
end

-- the map widget's drawn part: with the aspect kept, the visible tiles fill a centred rect of the widget
function M.mapRect(panelRect, vis, keepAspect, spriteSize)
  spriteSize = spriteSize or 32
  if not keepAspect or not vis or vis.width <= 0 or vis.height <= 0 then return panelRect end
  local scale = math.min(panelRect.width / (vis.width * spriteSize), panelRect.height / (vis.height * spriteSize))
  local w, h = math.floor(vis.width * spriteSize * scale), math.floor(vis.height * spriteSize * scale)
  return { x = panelRect.x + math.floor((panelRect.width - w) / 2), y = panelRect.y + math.floor((panelRect.height - h) / 2),
    width = w, height = h }
end

-- a creature's walk offset in sprite pixels: it stands on `to` already and is drawn back toward `from` until the step is
-- done (progress 0..1)
function M.walkOffset(from, to, progress, spriteSize)
  if not from or not to or from.z ~= to.z then return 0, 0 end
  local dx, dy = from.x - to.x, from.y - to.y
  if math.abs(dx) > 1 or math.abs(dy) > 1 then return 0, 0 end
  local left = 1 - math.max(0, math.min(1, progress or 1))
  spriteSize = spriteSize or 32
  return dx * spriteSize * left, dy * spriteSize * left
end

-- the screen centre of the tile at `pos` (plus the creature's walk offset `off`) for a camera at `cam` whose followed
-- creature is drawn at `camOff`; nil on another floor
function M.tileCenter(mapRect, stretch, spriteSize, cam, camOff, pos, off)
  if not cam or not pos or cam.z ~= pos.z then return nil end
  spriteSize = spriteSize or 32
  camOff, off = camOff or { x = 0, y = 0 }, off or { x = 0, y = 0 }
  local cx, cy = mapRect.x + mapRect.width / 2, mapRect.y + mapRect.height / 2
  return {
    x = math.floor(cx + ((pos.x - cam.x) * spriteSize + off.x - camOff.x) * stretch + 0.5),
    y = math.floor(cy + ((pos.y - cam.y) * spriteSize + off.y - camOff.y) * stretch + 0.5),
  }
end

-- the mark's size on screen: its art times the map's stretch, kept between 3/4 and 2 times so it stays readable
function M.size(stretch)
  local s = math.max(0.75, math.min(2, stretch or 1))
  return math.floor(M.WIDTH * s + 0.5), math.floor(M.HEIGHT * s + 0.5)
end

-- the top left of the mark over a creature: its bottom edge `gap` pixels over the top of the NPC's name. The name is
-- drawn about 16 px above the head point (sprite / 2 + the look's displacement + 2, plus the lift of a tall look,
-- client_chaos_infolift; the same point the NPC dialogue's bubble points at). Returns x, y, w, h, or nil when
-- the mark is wholly outside the map rect.
function M.place(mapRect, stretch, spriteSize, center, dispY, lift, gap)
  spriteSize = spriteSize or 32
  local w, h = M.size(stretch)
  local head = center.y - math.floor((spriteSize / 2 + (dispY or 8) + 2 + (lift or 0)) * stretch)
  local nameTop = head - 16
  local x = center.x - math.floor(w / 2)
  local y = nameTop - (gap or 2) - h
  if x + w < mapRect.x or x > mapRect.x + mapRect.width or y + h < mapRect.y or y > mapRect.y + mapRect.height then
    return nil
  end
  return x, y, w, h
end

-- O1031: the soft bob of the marks: a vertical offset in screen pixels at clock `ms` for a mark drawn at `scale` (the
-- art times the map's stretch, M.size). A sine over M.BOB_MS of M.BOB_PX art pixels, rounded to whole screen pixels;
-- `phase` (0..1) shifts one NPC's mark so the marks of a crowd do not move as one. Negative is up.
function M.bob(ms, scale, phase)
  local t = ((tonumber(ms) or 0) % M.BOB_MS) / M.BOB_MS + (tonumber(phase) or 0)
  local px = M.BOB_PX * math.max(0.75, math.min(2, tonumber(scale) or 1))
  local v = -math.sin(2 * math.pi * t) * px
  return v >= 0 and math.floor(v + 0.5) or -math.floor(-v + 0.5)
end

-- a phase 0..1 from a creature id, so neighbours bob out of step
function M.phase(id)
  return ((tonumber(id) or 0) % 7) / 7
end

-- ---------------------------------------------------------------- the quest monsters (O1251, owner 2026-12-28)
-- server message mobmarks {list = [name]} -> {any = bool, names = {[lower case name] = true}}: the monsters the open quest
-- steps ask for, the whole list each time; "*" means every monster in view (a kill step that counts any monster of the
-- hunt the character stands in)
M.MOB_MARK = 'new'           -- the gold "!"
M.MOB_NAMES = 200            -- names the client keeps
function M.parseMobs(data)
  local out, n = { any = false, names = {} }, 0
  local names = type(data) == 'table' and type(data.list) == 'table' and data.list or {}
  for _, name in ipairs(names) do
    if name == '*' then
      out.any = true
    elseif type(name) == 'string' and name ~= '' and n < M.MOB_NAMES then
      out.names[lower(name)] = true
      n = n + 1
    end
  end
  return out
end

-- a monster's name without the server's level suffix ("Ghoul [25]"), lower case
function M.mobName(name)
  return (lower(name):gsub('%s*%[%d+%]%s*$', ''))
end

function M.mobMarked(mobs, name)
  if type(mobs) ~= 'table' then return false end
  return mobs.any == true or (mobs.names or {})[M.mobName(name)] == true
end

-- which tracked creatures get a widget: {id = {name, mob}} + the marks by name + the quest monsters -> list of {id, mark},
-- ordered by id. mob: a monster, matched against the quest monsters only
function M.wanted(state, creatures, mobs)
  local out = {}
  for id, c in pairs(creatures) do
    local mark
    if c.mob then
      mark = M.mobMarked(mobs, c.name) and M.MOB_MARK or nil
    else
      mark = M.markFor(state, c.name)
    end
    if mark then out[#out + 1] = { id = id, mark = mark } end
  end
  table.sort(out, function(a, b) return a.id < b.id end)
  return out
end
