-- Pure helpers of the Ember Atlas window (no client API), tested by emberatlasview_test.lua. O871 phase 3.
-- The tree and the state come from the server (server/data/scripts/chaos/emberatlas_core.lua E.treePayload /
-- E.statePayload), already in the player's language:
--   tree  {nodes = [{i, n, k = start|small|notable|junction|keystone, x, y, c = cost, l = links, t = lines,
--          r = [region keys], p = pinnacle key, g = glyph}], regions = [{k, n, c = colour, a = angle}], start, keystoneMax, cost}
--   state {earned, max, spent, points, alloc = [ids], regions = [{k, e, m}], refund = {gold, orbs},
--          reset = {gold, orbs, free}, orb, totals = [{region, name, lines}], first, msg}
-- The allocate / refund rules mirror atlas_core.lua (the server checks again; this only greys the buttons).
local function tr(s, ...) local g = (rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr) if g then return g(s, ...) end if select('#', ...) > 0 then return string.format(s, ...) end return s end -- i18n (client_chaos_locale)
EmberAtlasView = {}
local V = EmberAtlasView

-- the cells of the core icon sheet of the Rift Atlas (client/tools/gen_riftatlas_art.py GLYPHS, same order): reused
V.GLYPHS = { 'density', 'elite', 'time', 'reward', 'gold', 'key', 'upgrade', 'fragment', 'orb', 'rolls', 'goblin', 'coffer',
  'life', 'theme_abyss', 'theme_hall', 'theme_crypt', 'theme_sanctum', 'ks_ember', 'ks_crown', 'ks_ascent', 'ks_hourglass' }
V.CELL = 64
V.ZOOMS = { 0.3, 0.4, 0.5, 0.65, 0.8, 1.0 }
V.DEFAULT_ZOOM = 2
V.SIZES = { start = 90, small = 27, notable = 38, junction = 46, keystone = 60 }
V.MARGIN = 120

local GLYPH_INDEX = {}
for i, g in ipairs(V.GLYPHS) do GLYPH_INDEX[g] = i - 1 end

local function num(v) return tonumber(v) or 0 end

-- ---------------------------------------------------------------- index
-- {byId, adj (symmetric), list, pairs (each link once), regions (key -> region), start}
function V.index(tree)
  local ix = { byId = {}, adj = {}, list = {}, pairs = {}, regions = {}, start = num(tree and tree.start) }
  if type(tree) ~= 'table' then return ix end
  for _, r in ipairs(tree.regions or {}) do ix.regions[r.k] = r end
  for _, n in ipairs(tree.nodes or {}) do
    ix.byId[n.i] = n
    ix.adj[n.i] = ix.adj[n.i] or {}
    ix.list[#ix.list + 1] = n
  end
  local seen = {}
  for _, n in ipairs(ix.list) do
    for _, l in ipairs(n.l or {}) do
      if ix.byId[l] and l ~= n.i then
        ix.adj[n.i][l] = true
        ix.adj[l][n.i] = true
        local a, b = math.min(n.i, l), math.max(n.i, l)
        if not seen[a .. '-' .. b] then
          seen[a .. '-' .. b] = true
          ix.pairs[#ix.pairs + 1] = { a, b }
        end
      end
    end
  end
  return ix
end

function V.allocSet(state)
  local s = {}
  for _, id in ipairs(type(state) == 'table' and state.alloc or {}) do s[num(id)] = true end
  return s
end

local function held(ix, alloc, id)
  return id == ix.start or alloc[id] == true
end

local function keystones(ix, alloc)
  local n = 0
  for id in pairs(alloc) do
    local node = ix.byId[id]
    if node and node.k == 'keystone' then n = n + 1 end
  end
  return n
end

function V.connected(ix, alloc)
  local seen, queue, i = { [ix.start] = true }, { ix.start }, 1
  while queue[i] do
    local id = queue[i]
    i = i + 1
    for o in pairs(ix.adj[id] or {}) do
      if alloc[o] and not seen[o] then
        seen[o] = true
        queue[#queue + 1] = o
      end
    end
  end
  for id, v in pairs(alloc) do
    if v and id ~= ix.start and not seen[id] then return false end
  end
  return true
end

-- true, or false and a reason: unknown | held | points | keystone | path
function V.canAllocate(ix, alloc, id, points, keystoneMax)
  local node = ix.byId[id]
  if not node or node.k == 'start' then return false, 'unknown' end
  if alloc[id] then return false, 'held' end
  if num(node.c) > num(points) then return false, 'points' end
  if node.k == 'keystone' and keystones(ix, alloc) >= num(keystoneMax) then return false, 'keystone' end
  for o in pairs(ix.adj[id] or {}) do
    if held(ix, alloc, o) then return true end
  end
  return false, 'path'
end

function V.canRefund(ix, alloc, id)
  if not alloc[id] then return false, 'not held' end
  alloc[id] = nil
  local ok = V.connected(ix, alloc)
  alloc[id] = true
  if not ok then return false, 'path' end
  return true
end

-- start | alloc | avail (can be taken now) | reach (connected, but no points / keystone limit) | locked
function V.status(ix, alloc, id, points, keystoneMax)
  local node = ix.byId[id]
  if not node then return 'locked' end
  if node.k == 'start' then return 'start' end
  if alloc[id] then return 'alloc' end
  local ok, why = V.canAllocate(ix, alloc, id, points, keystoneMax)
  if ok then return 'avail' end
  if why == 'points' or why == 'keystone' then
    for o in pairs(ix.adj[id] or {}) do
      if held(ix, alloc, o) then return 'reach' end
    end
  end
  return 'locked'
end

function V.linkState(ix, alloc, a, b)
  local ha, hb = held(ix, alloc, a), held(ix, alloc, b)
  if ha and hb then return 'Active' end
  if ha or hb then return 'Intermediate' end
  return 'Normal'
end

-- ---------------------------------------------------------------- art
-- "x y w h" of the glyph's cell in the core sheet (an unknown glyph: the first cell)
function V.iconClip(glyph)
  local i = GLYPH_INDEX[glyph] or 0
  return string.format('%d 0 %d %d', i * V.CELL, V.CELL, V.CELL)
end

-- the glyph of a node (the server's `g`; one the sheet does not draw: the first cell)
function V.glyphOf(node)
  local g = node and node.g
  if g and GLYPH_INDEX[g] then return g end
  return 'density'
end

-- the frame image of a node kind in a state (the passive tree's frames; a junction wears the notable frame)
local FRAMES = {
  small = { alloc = 'common_active', avail = 'commont_canallocate', other = 'common_notallocated', size = { 56, 56 } },
  notable = { alloc = 'NotableFrameAllocated', avail = 'NotableFrameCanAllocate', other = 'NotableFrameUnallocated', size = { 95, 95 } },
  keystone = { alloc = 'KeystoneFrameAllocated', avail = 'KeystoneFrameCanAllocate', other = 'KeystoneFrameUnallocated', size = { 143, 149 } },
}
FRAMES.junction = FRAMES.notable
function V.frame(kind, status, s)
  local f = FRAMES[kind]
  if not f then return nil end
  local base = kind == 'junction' and V.SIZES.notable or V.SIZES[kind]
  local key = (status == 'alloc' and 'alloc') or (status == 'avail' and 'avail') or 'other'
  local scale = s / base
  return { source = '/images/passivetree/' .. f[key], w = math.floor(f.size[1] * scale + 0.5), h = math.floor(f.size[2] * scale + 0.5) }
end

-- the colour of a node's region ring (a junction or the centre: the gold of the atlas)
function V.regionColor(ix, node)
  local r = node and node.r or {}
  if #r == 1 and ix.regions[r[1]] then return ix.regions[r[1]].c or '#e3c04f' end
  return '#e3c04f'
end

-- ---------------------------------------------------------------- view
function V.nodeSize(kind, zoom)
  local s = V.SIZES[kind] or V.SIZES.small
  return math.max(8, math.floor(s * (0.45 + 0.55 * num(zoom)) + 0.5))
end

function V.world(ix)
  local b = { minX = 0, maxX = 0, minY = 0, maxY = 0 }
  for _, n in ipairs(ix.list) do
    b.minX, b.maxX = math.min(b.minX, num(n.x)), math.max(b.maxX, num(n.x))
    b.minY, b.maxY = math.min(b.minY, num(n.y)), math.max(b.maxY, num(n.y))
  end
  b.minX, b.minY = b.minX - V.MARGIN, b.minY - V.MARGIN
  b.maxX, b.maxY = b.maxX + V.MARGIN, b.maxY + V.MARGIN
  return { cx = (b.minX + b.maxX) / 2, cy = (b.minY + b.maxY) / 2, w = b.maxX - b.minX, h = b.maxY - b.minY }
end

function V.clampPan(px, py, zoom, world, viewW, viewH)
  local hw = math.max(0, world.w * zoom / 2 - viewW / 2)
  local hh = math.max(0, world.h * zoom / 2 - viewH / 2)
  return math.max(-hw, math.min(hw, num(px))), math.max(-hh, math.min(hh, num(py)))
end

function V.zoomStep(i, dir)
  return math.max(1, math.min(#V.ZOOMS, num(i) + (dir > 0 and 1 or -1)))
end

function V.place(world, node, zoom)
  return math.floor((num(node.x) - world.cx) * zoom + 0.5), math.floor((num(node.y) - world.cy) * zoom + 0.5)
end

function V.linkGeometry(world, a, b, zoom)
  local ax, ay = V.place(world, a, zoom)
  local bx, by = V.place(world, b, zoom)
  local dx, dy = bx - ax, by - ay
  return { x = math.floor((ax + bx) / 2 + 0.5), y = math.floor((ay + by) / 2 + 0.5),
    len = math.floor(math.sqrt(dx * dx + dy * dy) + 0.5), angle = (math.atan2 or math.atan)(dy, dx) * 180 / math.pi }
end

function V.panTo(world, node, zoom)
  local x, y = V.place(world, node, zoom)
  return -x, -y
end

-- the region label's place: out along the branch axis, past the keystones
function V.regionLabelPlace(world, region, zoom)
  local a = num(region.a) * math.pi / 180
  return V.place(world, { x = math.cos(a) * 820, y = math.sin(a) * 820 }, zoom)
end

-- ---------------------------------------------------------------- text
local KIND = { start = 'Start', small = 'Node', notable = 'Notable', junction = 'Junction', keystone = 'Keystone' }
local REASON = {
  unknown = 'Unknown node.', held = 'Allocated.', points = 'Not enough points: complete new sites to earn more.',
  keystone = 'You hold a keystone already: refund it first.', path = 'Not connected to your atlas yet.',
  ['not held'] = 'Not allocated.',
}

function V.reasonText(why) return REASON[why] and tr(REASON[why]) or tostring(why or '') end

function V.kindLine(node)
  if not node then return '' end
  if node.k == 'start' then return tr('Start of the atlas') end
  local c = num(node.c)
  return tr(c == 1 and '%s, %d point' or '%s, %d points', tr(KIND[node.k] or 'Node'), c)
end

function V.tooltip(node, status)
  if not node then return '' end
  local lines = { tostring(node.n or '') }
  if node.k ~= 'start' then lines[#lines + 1] = V.kindLine(node) end
  for _, t in ipairs(node.t or {}) do lines[#lines + 1] = tostring(t) end
  if status == 'alloc' then
    lines[#lines + 1] = tr('Allocated.')
  elseif status == 'avail' then
    lines[#lines + 1] = tr('Click, then Allocate.')
  end
  return table.concat(lines, '\n')
end

function V.pointsLine(state)
  return tostring(num(state and state.points))
end

function V.earnedLine(state)
  if not state then return '' end
  return tr('Earned %d / %d, spent %d', num(state.earned), num(state.max), num(state.spent))
end

-- one line per region: "Rifts 12 / 96" (names from the tree, in the player's language)
function V.regionLines(ix, state)
  local out = {}
  for _, r in ipairs(type(state) == 'table' and state.regions or {}) do
    local reg = ix.regions[r.k] or {}
    out[#out + 1] = { key = r.k, text = string.format('%s  %d / %d', tostring(reg.n or r.k), num(r.e), num(r.m)),
      color = reg.c or '#f0e4d0' }
  end
  return out
end

-- the totals block: a heading per region, then its lines
function V.totalLines(state)
  local out = {}
  for _, b in ipairs(type(state) == 'table' and state.totals or {}) do
    out[#out + 1] = { text = tostring(b.name or b.region), head = true }
    for _, l in ipairs(b.lines or {}) do out[#out + 1] = { text = '- ' .. tostring(l), head = false } end
  end
  return out
end

function V.short(n)
  n = num(n)
  if n >= 1000000 then return (string.format('%.1fkk', n / 1000000):gsub('%.0kk', 'kk')) end
  if n >= 1000 then return (string.format('%.0fk', n / 1000)) end
  return tostring(n)
end

function V.refundLabels(state)
  local r = type(state) == 'table' and state.refund or {}
  return tr('Refund %s', V.short(r.gold)), tr(num(r.orbs) == 1 and 'Refund %d orb' or 'Refund %d orbs', num(r.orbs))
end

-- the reset button text and the question it asks: free once, then gold or orbs
function V.resetLabel(state)
  local r = type(state) == 'table' and state.reset or {}
  if r.free then return tr('Reset all (free)') end
  return tr('Reset all')
end

function V.resetQuestion(state)
  local r = type(state) == 'table' and state.reset or {}
  if r.free then return tr('Refund every node of your atlas? The first reset is free.') end
  return tr('Refund every node of your atlas for %s gold or %d %s?', V.short(r.gold), num(r.orbs), tostring(state.orb or 'orbs'))
end

function V.firstLine(state)
  if type(state) == 'table' and state.first then
    return tr('The Ember Atlas joins the Rift and Waystone atlases in one tree. Your points carry over: every node is free to place.')
  end
  return ''
end

return V
