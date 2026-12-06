-- Random look (O897): the Random button of the Customise Character window rolls every slot at once from what the
-- character owns. Pure rules without client API (tested by randomlookcore_test.lua with luajit and lua5.3; OutfitExtrasCore
-- and CustomiseCore are loaded first). The window (outfitextras.lua) calls RandomLookCore.roll and shows the result in the
-- preview; Ok sends it as a normal pick, so the server's ownership checks still decide.
--   outfit     one of the outfits of the packet (the engine sends only what the character may wear: owned and the
--              premium rule), the addons the character owns for it each on or off
--   colours    head, body, legs and feet, any of the 133 palette colours
--   mount, wings, aura, shader   one owned, or none
--   outline, footprints, kill effect, loot label, chat colour, spell effect, plate frame, pet   one owned, or the default
-- A slot with nothing owned keeps what it has; a row whose data has not come yet is left alone. "None" comes up with the
-- chance NONE_CHANCE where the slot allows it. Locked (greyed) cards are never rolled. Pair gate: an entry with a `pair`
-- above ctx.pair is skipped, and ctx.ok(kind, value) may refuse a look the client's sprites cannot draw.
RandomLookCore = {}
local R = RandomLookCore
local C = CustomiseCore

local function num(v) return tonumber(v) or 0 end

R.NONE_CHANCE = 0.25
-- the slots a roll covers, in the order the dice are thrown (a seed gives the same look every time)
R.SLOTS = { 'outfit', 'mount', 'wings', 'aura', 'shader', 'outline', 'spellskin', 'killfx', 'footprint', 'lootbeam',
  'chatcolor', 'frame', 'pet' }
R.CREATURE_KINDS = { outfit = true, mount = true, wings = true, aura = true }

-- a deterministic dice: rng(n) gives 1..n (Park-Miller, exact in LuaJIT doubles and Lua 5.3 integers)
function R.rng(seed)
  local x = math.floor(num(seed)) % 2147483647
  if x <= 0 then x = x + 2147483646 end
  return function(n)
    x = (x * 16807) % 2147483647
    n = math.floor(num(n))
    if n < 1 then return 1 end
    return (x % n) + 1
  end
end

local function dice(rng)
  if type(rng) == 'function' then return rng end
  return function(n)
    n = math.floor(num(n))
    if n < 1 then return 1 end
    return math.random(n)
  end
end

-- does the pair gate let this entry through
local function gate(ctx, kind, value, entry)
  if type(entry) == 'table' and ctx.pair ~= nil and num(entry.pair) > num(ctx.pair) then return false end
  if type(ctx.ok) == 'function' then
    local ok, yes = pcall(ctx.ok, kind, value)
    if ok and yes == false then return false end
  end
  return true
end

-- the owned values of a look list (outfit, mount, aura, shader) as cards: {value, addons?}
function R.ownedLooks(ctx, kind)
  local out = {}
  local list = type(ctx.lists) == 'table' and ctx.lists[kind] or nil
  for _, e in ipairs(type(list) == 'table' and list or {}) do
    if type(e) == 'table' and e.locked ~= true then
      local c = C.lookCards(kind, { e })[1]
      if c and gate(ctx, kind, c.value, e) then out[#out + 1] = c end
    end
  end
  return out
end

-- the owned options of an extras row (wings and the cosmetics), the default left out: {value, row}
function R.ownedOptions(ctx, key)
  local out = {}
  for _, r in ipairs(type(ctx.rows) == 'table' and ctx.rows or {}) do
    if r.key == key then
      for _, o in ipairs(type(r.options) == 'table' and r.options or {}) do
        if o.value ~= C.defaultValue(key) and gate(ctx, key, o.value, o.row) then out[#out + 1] = o end
      end
      return out, true
    end
  end
  return out, false
end

-- one of the list, or none (nil) with NONE_CHANCE when none is allowed
local function pick(roll, list, noneAllowed)
  if #list == 0 then return nil end
  if noneAllowed then
    local scale = 1000
    if roll(scale) <= math.floor(R.NONE_CHANCE * scale + 0.5) then return nil end
  end
  return list[roll(#list)]
end

-- ctx = { temp, lists (the window's display lists), rows (OutfitExtrasCore.rows), chosen, layers, keep = {slot = true},
--         pair?, ok? }
-- returns { temp, chosen, layers, rolled = {slot = true} }: the outfit being edited, the extras picked and the layers,
-- with every slot not kept and with something owned rolled
function R.roll(ctx, rng)
  ctx = type(ctx) == 'table' and ctx or {}
  local roll = dice(rng)
  local keep = type(ctx.keep) == 'table' and ctx.keep or {}
  local temp = C.copy(ctx.temp)
  local chosen = C.copy(ctx.chosen)
  local layers = C.copy(ctx.layers)
  local rolled = {}
  for _, key in ipairs(R.SLOTS) do
    if not keep[key] then
      if key == 'outfit' then
        local card = pick(roll, R.ownedLooks(ctx, 'outfit'), false)
        if card then
          temp.type = card.value
          local addons = 0
          for _, a in ipairs({ 1, 2 }) do
            if C.addonOwned(card.addons, a) and roll(2) == 2 then addons = addons + a end
          end
          temp.addons = addons
        end
        -- the colours go with the outfit: any of the palette
        for _, t in ipairs(C.TABS) do temp[t.field] = roll(C.COLORS) - 1 end
        layers.outfit = true
        rolled.outfit = true
      elseif key == 'mount' or key == 'aura' or key == 'shader' then
        local list = R.ownedLooks(ctx, key)
        if #list > 0 then
          local card = pick(roll, list, true)
          local value = card and card.value or C.defaultValue(key)
          temp[key] = value
          layers[key] = card ~= nil
          rolled[key] = true
        end
      else
        local list, known = R.ownedOptions(ctx, key)
        if known and #list > 0 then
          local o = pick(roll, list, true)
          local value = o and o.value or C.defaultValue(key)
          if key == 'wings' then temp.wings = value else chosen[key] = value end
          if C.LAYER_SET[key] then layers[key] = o ~= nil end
          rolled[key] = true
        end
      end
    end
  end
  return { temp = temp, chosen = chosen, layers = layers, rolled = rolled }
end
