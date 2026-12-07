-- Pure helpers of game_shaderfx (no client API; shaderfx_test.lua). The UI widget shaders of base patch 0044:
-- liquid orbs (chaos_ui_orb), the shine across legendary and unique frames (chaos_ui_shine) and greyscale for
-- locked items (chaos_ui_grey). Lua 5.1 / LuaJIT and Lua 5.3.
ShaderFxLogic = {}
local L = ShaderFxLogic

-- the UI shaders: name -> {vertex, fragment} (files in data/shaders, ".frag" added by the client)
L.UI_SHADERS = {
  { name = 'chaos_ui_orb', vertex = '/shaders/chaos_ui_vertex', fragment = '/shaders/chaos_ui_orb' },
  { name = 'chaos_ui_shine', vertex = '/shaders/chaos_ui_vertex', fragment = '/shaders/chaos_ui_shine' },
  { name = 'chaos_ui_grey', vertex = '/shaders/chaos_ui_vertex', fragment = '/shaders/chaos_ui_grey' },
}

L.SHINE_FROM_RARITY = 5   -- Legendary (game_itemrarity RARITY ids) and up, and every unique
L.SHINE_PERIOD = 3.5      -- seconds between sweeps
L.SHINE_STRENGTH = 0.8
L.SHINE_WIDTH = 0.12
L.UNIQUE_SHINE_STRENGTH = 1.0
L.LOCKED_ATTR = 3         -- item custom attribute 3 (ChaosItemAttr.LOCKED): 1 = locked

-- the liquid colours are the kit's bar tokens (client_chaos_theme kit_tokens.lua, UI revamp batch 1); the fallback is the value
local function kc(name, fallback)
  local kit = rawget(_G, 'ChaosKit')
  return kit and kit.color and kit.color(name, fallback) or fallback
end
L.ORB_COLORS = { health = kc('bar.health', '#b3261e'), mana = kc('bar.mana', '#2f5fc4') }
L.SLOSH_DECAY_PER_SECOND = 0.12 -- what is left of the slosh after one second
L.SLOSH_MIN = 0.01

-- orb sizes (Options > Graphics > Orb size, option liquidOrbSize): 1 small (the first size, 76 px), 2 medium (the
-- default, about 2x), 3 large (about 2.5x). The liquid keeps the ring opening's proportion (50 of 76) and the number a
-- font that reads at that size (the beta found the 11 px number of the medium orb too small).
L.ORB_SIZES = {
  { size = 76, font = 'chaos-outline-11px' },
  { size = 150, font = 'chaos-display-16px' },
  { size = 190, font = 'chaos-splash-20px' },
}
L.ORB_DEFAULT_SIZE = 2
L.ORB_EDGE = 6    -- from the window's corner when there is no chat panel to sit beside (mobile)

function L.orbSize(option)
  local i = math.floor(tonumber(option) or 0)
  local entry = L.ORB_SIZES[i] or L.ORB_SIZES[L.ORB_DEFAULT_SIZE]
  return entry.size, math.floor(entry.size * 50 / 76 + 0.5), entry.font
end

-- Globes docked into the central hotbar (game_hotbar, O414): any diameter, drawn from the nearest ring and mask art
-- (scaled by the widget, image-smooth). Returns size, liquid size, font, ring image, mask image and the mask image's
-- width in texels (the plain globe's clip is in the image's texels, not the drawn size: owner screenshot 2026-11-05,
-- the fill sat up and left of the ring when the docked diameter was not one of the art sizes).
function L.dockedSize(diameter)
  local d = math.max(40, math.floor(tonumber(diameter) or L.ORB_SIZES[1].size))
  local nearest, best = 1, math.huge
  for i, e in ipairs(L.ORB_SIZES) do
    local gap = math.abs(e.size - d)
    if gap < best then nearest, best = i, gap end
  end
  local artSize, artLiquid = L.orbSize(nearest)
  local font = d < 100 and L.ORB_SIZES[1].font or (d < 160 and L.ORB_SIZES[2].font or L.ORB_SIZES[3].font)
  return d, math.floor(d * 50 / 76 + 0.5), font, L.ORB_IMAGES .. 'orb_ring_' .. artSize, L.ORB_IMAGES .. 'orb_mask_' .. artLiquid,
    artLiquid * 2
end

-- The Orb size option on docked globes: the hotbar scale sets the diameter at medium; small and large scale it, and
-- extra (the pixels a large globe grows past its cap) tells the placement to let it grow outward, not into the bar.
-- Without this the option did nothing while the globes sat in the hotbar (the default on PC).
L.DOCK_SCALE = { 0.75, 1, 1.15 }
function L.dockedDiameter(diameter, option)
  local i = math.floor(tonumber(option) or 0)
  local f = L.DOCK_SCALE[i] or L.DOCK_SCALE[L.ORB_DEFAULT_SIZE]
  local base = math.floor(tonumber(diameter) or L.ORB_SIZES[1].size)
  local d = math.max(40, math.floor(base * f + 0.5))
  return d, math.max(0, d - base)
end

-- The plain globe (liquid orbs off, or no ui shaders): the mask drawn as far up as the fill, cut from the bottom.
-- Returns the clip {x, y, width, height} of an image `texels` wide and the height in pixels of a liquid `liquid` high.
function L.plainClip(fill, texels, liquid)
  local f = math.max(0, math.min(1, tonumber(fill) or 0))
  local h = math.floor(texels * f + 0.5)
  return { x = 0, y = texels - h, width = texels, height = h }, math.floor(liquid * f + 0.5)
end

-- the ring and mask images of an orb size: one pair per size, each at twice the size it is drawn
-- (tools/gen_orb_art.py). One 76 px ring and 64 px mask stretched to the medium and large orbs looked blurred and
-- stepped (owner screenshot 2026-10-21).
L.ORB_IMAGES = '/modules/game_shaderfx/images/'
function L.orbArt(option)
  local size, liquid = L.orbSize(option)
  return L.ORB_IMAGES .. 'orb_ring_' .. size, L.ORB_IMAGES .. 'orb_mask_' .. liquid
end

-- 0..1 fill of an orb (0 without a maximum)
function L.fill(value, max)
  value, max = tonumber(value) or 0, tonumber(max) or 0
  if max <= 0 or value <= 0 then return 0 end
  if value >= max then return 1 end
  return value / max
end

-- the slosh after the fill moved from `old` to `new`: a bigger change sloshes more, it never drops on a change
function L.sloshAfter(old, new, slosh)
  slosh = tonumber(slosh) or 0
  local d = math.abs((tonumber(new) or 0) - (tonumber(old) or 0))
  if d <= 0 then return slosh end
  return math.min(1, math.max(slosh, 0.25 + d * 3))
end

-- the slosh after dtMs milliseconds of rest (0 once it is too small to see)
function L.decay(slosh, dtMs)
  slosh = tonumber(slosh) or 0
  local s = slosh * (L.SLOSH_DECAY_PER_SECOND ^ ((tonumber(dtMs) or 0) / 1000))
  if s < L.SLOSH_MIN then return 0 end
  return s
end

-- a stable 0..1 number for a text (two widgets of different ids get different phases)
function L.phaseOf(text)
  text = tostring(text or '')
  local h = 7
  for i = 1, #text do
    h = (h * 31 + text:byte(i)) % 1000003
  end
  return (h % 1000) / 1000
end

-- the four shader values of an orb: fill, slosh, phase, foam line on
function L.orbParams(fill, slosh, phase)
  return math.max(0, math.min(1, tonumber(fill) or 0)), math.max(0, math.min(1, tonumber(slosh) or 0)),
    math.max(0, math.min(1, tonumber(phase) or 0)), 1
end

-- the shine of a rarity frame: nil (no shine) or the four shader values (phase offset s, period s, strength, width)
function L.shineParams(rarityId, unique, enabled, key)
  if not enabled then return nil end
  rarityId = tonumber(rarityId) or 0
  if not unique and rarityId < L.SHINE_FROM_RARITY then return nil end
  return L.phaseOf(key) * L.SHINE_PERIOD, L.SHINE_PERIOD, unique and L.UNIQUE_SHINE_STRENGTH or L.SHINE_STRENGTH,
    L.SHINE_WIDTH
end

-- is an item locked by its player (custom attribute 3 = 1, the crafting bench's Lock button)? Only that lock is drawn
-- grey. A bound item carries another value (2: the Everfull potions, server potions_config.lua bindLock): it stays
-- locked on the server but is drawn in its own colours (a grey red potion looked like a black, empty flask).
-- item = anything with getCustomAttribute
L.PLAYER_LOCK = 1
function L.isLocked(item)
  if not item or not item.getCustomAttribute then return false end
  local ok, v = pcall(item.getCustomAttribute, item, L.LOCKED_ATTR)
  return ok and tonumber(v) == L.PLAYER_LOCK
end

-- what a slot's item shader should become: 'grey' to set it, 'clear' to take back our grey, nil to leave it
function L.greyAction(locked, greyedByUs)
  if locked and not greyedByUs then return 'grey' end
  if not locked and greyedByUs then return 'clear' end
  return nil
end

-- an item slot: grey it, or take our grey back. The mark is set BEFORE setItemShader: the engine calls the slot's
-- onItemChange from setItemShader, game_itemrarity answers with onSlotItem and so this again; with the mark set after
-- the call every re-entry greyed once more, without end ("stack overflow" at each container with a locked item, such
-- as the store's Loot Bag or Everfull Ration: live test 2026-10-14). Returns the action taken.
function L.applyItemGrey(widget, on)
  local action = L.greyAction(on, widget.sfxGrey == true)
  if action == 'grey' then
    widget.sfxGrey = true
    widget:setItemShader('chaos_ui_grey')
  elseif action == 'clear' then
    widget.sfxGrey = nil
    widget:setItemShader('')
  end
  return action
end
