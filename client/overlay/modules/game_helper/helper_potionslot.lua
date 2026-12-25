-- ChaosHelperPotionSlot: the potion squares of the helper's Healing tab (pure Lua, no engine calls; tests:
-- helper_potionslot_test.lua). Owner 2026-12-10: "Em vez de mostrar uma lista enorme de poções no helper, coloque só um
-- quadrado para a pessoa arrastar a poção dela, ou para a pessoa clicar no quadrado e clicar na poção".
-- Each potion rule ({ id, percent, priority } of helperConfig.potions, the same keys as the old dropdown) is one item
-- square: a potion dragged from the backpack onto it, or a click on the square and then a click on a potion (the pick
-- mode, like "Use with"), sets the rule; a right click clears it. Only the potions of ChaosHelperPotions go in; a spirit
-- potion heals health or mana by the rule's priority (1 health, 2 mana), switched by the button beside the square.
ChaosHelperPotionSlot = ChaosHelperPotionSlot or {}
local S = ChaosHelperPotionSlot

-- a global of this sandboxed module: never in _G, so it is read by its plain name
local function Pot() return ChaosHelperPotions end

-- the texts of the square (every one through tr() in helper.lua; pt-BR in client_chaos_locale/pt_br.lua)
S.TEXT = {
  picking = 'Click a potion in your backpack',
  notPotion = 'Only potions go in this square',
  noItem = 'No potion picked',
  set = 'Potion set: %s',
  cleared = 'Potion square cleared',
}

local function num(v)
  if type(v) == 'string' then v = tonumber(v) end
  if type(v) ~= 'number' or v ~= v or v == math.huge or v == -math.huge then return nil end
  return math.floor(v)
end

-- the kind a rule heals now: 'health', 'mana' or nil (empty or unknown)
function S.kindOf(row)
  local P = Pot()
  return P and P.rowKind(row) or nil
end

-- Which potion an item put on a square makes, or nil and why ('noItem' | 'notPotion'). row: the rule as it is now.
-- A spirit potion keeps the rule's side: mana when the rule healed mana before (a mana potion, or a spirit potion on mana),
-- else health. Any other potion has priority 0 (what the old dropdown stored).
function S.accept(itemId, row)
  local id = num(itemId)
  if not id or id <= 0 then return nil, 'noItem' end
  local P = Pot()
  if not P or not P.isPotion(id) then return nil, 'notPotion' end
  local priority = 0
  if P.isBoth(id) then
    priority = (S.kindOf(row) == 'mana') and 2 or 1
  end
  return { id = id, priority = priority }
end

-- a spirit rule switches between health (1) and mana (2); any other rule stays. Returns the new priority.
function S.toggleKind(row)
  local P = Pot()
  if type(row) ~= 'table' or not P or not P.isBoth(row.id) then return row and row.priority or 0 end
  row.priority = (tonumber(row.priority) == 2) and 1 or 2
  return row.priority
end

-- The saved rule of any older version, fixed in place (called by ChaosHelperCfg.sanitize before the numbers are checked):
--   * the dropdown's key ("7642:2", "239") in `id` or `key`: the id and the spirit side;
--   * a spirit potion saved with priority 0 (the dropdown's health side): priority 1, so the square shows the side;
--   * a priority on any other potion is kept (it orders rules of the same percent).
-- A chosen potion always stays chosen. Returns the row.
function S.migrate(row)
  if type(row) ~= 'table' then return row end
  local key = row.id
  if type(row.key) == 'string' and (key == nil or key == 0 or key == '0' or key == '') then
    key = row.key
  end
  if type(key) == 'string' then
    local id, side = key:match('^%s*(%d+)%s*:?%s*(%d*)%s*$')
    if id then
      row.id = tonumber(id)
      if side ~= '' then row.priority = tonumber(side) end
    end
  end
  row.key = nil
  local P = Pot()
  local id = num(row.id)
  if P and id and P.isBoth(id) then
    local p = num(row.priority)
    row.priority = (p == 2) and 2 or 1
  end
  return row
end

-- What the square shows: { empty = true } or { id, count, kind, spirit }. count: what the character carries of it.
function S.view(row, count)
  local id = type(row) == 'table' and num(row.id) or nil
  if not id or id <= 0 then return { empty = true } end
  local P = Pot()
  return { id = id, count = math.max(0, num(count) or 0), kind = S.kindOf(row),
    spirit = P ~= nil and P.isBoth(id) or false, known = P ~= nil and P.isPotion(id) or false }
end

-- ---------------------------------------------------------------- the pick mode
-- idle -> picking (a click on square i) -> idle (a pick, a refusal or a cancel). A click on another square while
-- picking moves the pick to it.
function S.newPicker()
  return { state = 'idle', index = nil }
end

function S.isPicking(p)
  return p ~= nil and p.state == 'picking'
end

-- start (or move) the pick on square `index`; returns true when it was idle before
function S.begin(p, index)
  local was = p.state
  p.state, p.index = 'picking', index
  return was ~= 'picking'
end

-- the click that ends the pick: itemId of the item under the mouse (nil: nothing, a cancel). rows: the rules.
-- Returns { action = 'set' | 'refused' | 'cancel', index, id, priority, reason } or nil when not picking.
function S.release(p, itemId, rows)
  if not S.isPicking(p) then return nil end
  local index = p.index
  p.state, p.index = 'idle', nil
  if itemId == nil then return { action = 'cancel', index = index } end
  local got, why = S.accept(itemId, rows and rows[index])
  if not got then return { action = 'refused', index = index, reason = why } end
  return { action = 'set', index = index, id = got.id, priority = got.priority }
end

-- Escape or a right click: the pick ends without a change; returns the square it was on
function S.cancel(p)
  if not S.isPicking(p) then return nil end
  local index = p.index
  p.state, p.index = 'idle', nil
  return index
end

return ChaosHelperPotionSlot
