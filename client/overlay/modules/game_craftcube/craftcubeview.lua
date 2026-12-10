-- Recipe Cube window: pure parts (no client API), so craftcubeview_test.lua runs under plain Lua. Every text is
-- {pattern, args...}: the window passes it to tr(pattern, args...), so each pattern is a key of the client's pt-BR table
-- (client_chaos_locale, "Run-time keys"). The server (craftcube.lua, O870) sends:
--   info  {recipes = [{key, slots, gold, elements, sockets}], tiers, families, runes, runeCost, minLevel}
--   state {items = [{path, id, cid, name, count, rarity, kind, unique, essence, pack, set, locked}], capped}
--   preview {ok, recipe, gold, why, text}   result {ok, recipe, text}

CraftCubeView = {}
local V = CraftCubeView

V.MAX_TEXT = 48
V.OK = '#5fb35a'  -- kit tokens (UI revamp batch 7): success
V.BAD = '#f07a66'
V.DIM = '#9b8c77'

-- recipe key -> {name, what to put in}; the server's keys (chaos_craftlayer_config.lua recipes)
V.RECIPES = {
  imbue = { 'Imbue', 'One piece of gear and one essence: the piece becomes Magic or Rare with the essence\'s modifier.' },
  essence = { 'Refine essences', 'Three essences of one kind: one essence of the next quality.' },
  element = { 'Elemental rare', 'Three Rare items of one kind and an element: a Rare with that element\'s modifier.' },
  unique = { 'Socket a unique', 'Three copies of one unique: one copy with an extra socket.' },
  packtier = { 'Upgrade pack items', 'Three pack items of one kind and tier: one of the next tier.' },
  packset = { 'Complete a set', 'Three pieces of one pack set: the piece of the set you lack.' },
}
V.ORDER = { 'imbue', 'essence', 'element', 'unique', 'packtier', 'packset' }
V.ELEMENTS = { flame = 'Flame', frost = 'Frost', storm = 'Storm', venom = 'Venom' }

local function int(v)
  v = tonumber(v)
  if not v or v ~= v or v == math.huge or v == -math.huge then return 0 end
  return math.max(0, math.floor(v))
end

local function tbl(v)
  return type(v) == 'table' and v or {}
end

local function str(v)
  if type(v) ~= 'string' then return '' end
  if #v > V.MAX_TEXT then return v:sub(1, V.MAX_TEXT) end
  return v
end

function V.plain(t)
  if type(t) ~= 'table' then return tostring(t or '') end
  if #t <= 1 then return tostring(t[1] or '') end
  local ok, s = pcall(string.format, t[1], (table.unpack or unpack)(t, 2))
  return ok and s or tostring(t[1])
end

-- the recipes of the info message in the window's order, known keys only: {{key, name, what, slots, elements}}
function V.recipes(info)
  local byKey = {}
  for _, r in ipairs(tbl(tbl(info).recipes)) do
    if type(r) == 'table' and V.RECIPES[r.key] then byKey[r.key] = r end
  end
  local out = {}
  for _, key in ipairs(V.ORDER) do
    local r = byKey[key]
    if r then
      local els = {}
      for _, e in ipairs(tbl(r.elements)) do
        if V.ELEMENTS[e] then els[#els + 1] = e end
      end
      out[#out + 1] = { key = key, name = V.RECIPES[key][1], what = V.RECIPES[key][2],
        slots = math.max(1, math.min(3, int(r.slots) > 0 and int(r.slots) or 3)), elements = els }
    end
  end
  return out
end

function V.recipeOf(recipes, key)
  for _, r in ipairs(recipes or {}) do
    if r.key == key then return r end
  end
  return nil
end

-- does the item fit the recipe's slots at all (the server decides; this only narrows the list)
function V.fits(item, key)
  item = tbl(item)
  if item.locked then return false end
  if key == 'essence' then return item.essence ~= nil end
  if key == 'imbue' then return true end
  if key == 'element' then return item.essence == nil and tonumber(item.rarity) == 4 and not item.unique end
  if key == 'unique' then return item.unique ~= nil end
  if key == 'packtier' then return item.pack ~= nil end
  if key == 'packset' then return item.set ~= nil end
  return true
end

-- the backpack items for the list: valid rows only, those that fit the recipe, essences first
function V.items(state, key)
  local out = {}
  for _, it in ipairs(tbl(tbl(state).items)) do
    if type(it) == 'table' and type(it.path) == 'string' and tonumber(it.id) and V.fits(it, key) then
      out[#out + 1] = it
    end
  end
  table.sort(out, function(a, b)
    local ea, eb = a.essence and 0 or 1, b.essence and 0 or 1
    if ea ~= eb then return ea < eb end
    return a.path < b.path
  end)
  return out
end

-- the name line of an item: "3x Lucid Essence of Flame" / the name
function V.itemLine(it)
  it = tbl(it)
  local n = int(it.count)
  if n > 1 then return { '%dx %s', n, str(it.name) } end
  return { '%s', str(it.name) }
end

-- slots: a list of {path, id, name, count}; add puts the item in the next free slot (not twice), at most `max`
function V.add(slots, it, max)
  slots = slots or {}
  for _, s in ipairs(slots) do
    if s.path == it.path then return slots, false end
  end
  if #slots >= (max or 3) then return slots, false end
  slots[#slots + 1] = { path = it.path, id = it.id, cid = it.cid, name = it.name, count = it.count }
  return slots, true
end

function V.remove(slots, i)
  if slots and slots[i] then table.remove(slots, i) end
  return slots
end

-- slots the state no longer has (the item moved or was used) go
function V.prune(slots, state)
  local have = {}
  for _, it in ipairs(tbl(tbl(state).items)) do
    if type(it) == 'table' then have[tostring(it.path) .. ':' .. tostring(it.id)] = it end
  end
  local out = {}
  for _, s in ipairs(slots or {}) do
    local it = have[tostring(s.path) .. ':' .. tostring(s.id)]
    if it then
      s.count, s.name = it.count, it.name
      out[#out + 1] = s
    end
  end
  return out
end

function V.payload(slots, key, element)
  local list = {}
  for i, s in ipairs(slots or {}) do
    if i > 3 then break end
    list[#list + 1] = { path = s.path, id = s.id }
  end
  return { slots = list, recipe = key, element = element }
end

-- the line under the slots: what the server said the slots make
function V.preview(p)
  p = tbl(p)
  if p.ok then
    local name = V.RECIPES[p.recipe] and V.RECIPES[p.recipe][1] or 'Recipe'
    local gold = int(p.gold)
    if gold > 0 then
      return { 'Ready: %s for %d gold.', name, gold }, V.OK
    end
    return { 'Ready: %s.', name }, V.OK
  end
  if type(p.text) == 'string' and p.text ~= '' then
    return { '%s', str(p.text):sub(1, 120) }, V.BAD
  end
  return { 'Put items in the cube.' }, V.DIM
end

-- the Combine button is lit only when the cube holds items and the server's last preview of them said ready (UI tour
-- 2026-12-10: it was lit over an empty cube). `p` the preview of the slots as they are now, nil while none came back.
function V.canCombine(slots, p)
  return type(slots) == 'table' and #slots > 0 and type(p) == 'table' and p.ok == true
end

-- the essence table of the info message: one line per tier
function V.tierLines(info)
  local out = {}
  for _, t in ipairs(tbl(tbl(info).tiers)) do
    if type(t) == 'table' then
      local rarity = int(t.rarity) >= 4 and 'Rare' or 'Magic'
      out[#out + 1] = { '%s: %s, modifier tier %d, monsters of level %d+, %d gold', str(t.name), rarity, int(t.tier), int(t.lo), int(t.gold) }
    end
  end
  return out
end

return V
