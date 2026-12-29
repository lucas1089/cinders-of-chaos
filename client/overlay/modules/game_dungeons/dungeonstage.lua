-- Stage positions from the approved Dungeons maquette, in backdrop pixels.
DungeonStage = {}
local S = DungeonStage

-- Danger tiers from the stage art. These colors encode difficulty, not interface states.
S.lockedRamp = '#28221f'
S.rampColors = {'#b0a492', '#be8674', '#bc4a40', '#ac2e2e', '#921c32', '#7a1446'}

S.anchors = {
  ["DimCellars"] = { desktop = { 575, 205, 192, 192 }, mobile = { 405, 128, 144, 144 } },
  ["SporeboundCloister"] = { desktop = { 532, 139, 288, 288 }, mobile = { 374, 100, 192, 192 } },
  ["Bones"] = { desktop = { 434, -45, 480, 480 }, mobile = { 324, 7, 288, 288 } },
  ["MasterElement"] = { desktop = { 476, 32, 384, 384 }, mobile = { 369, 90, 192, 192 } },
  ["UnlitPriory"] = { desktop = { 432, -15, 480, 480 }, mobile = { 323, 25, 288, 288 } },
  ["CrowfootGaol"] = { desktop = { 494, 112, 288, 288 }, mobile = { 348, 82, 192, 192 } },
  ["Forbidden"] = { desktop = { 494, 112, 288, 288 }, mobile = { 348, 82, 192, 192 } },
  ["Rootkraken"] = { desktop = { 480, 40, 384, 384 }, mobile = { 339, 34, 256, 256 } },
  ["SilkboundBarrow"] = { desktop = { 532, 95, 336, 336 }, mobile = { 391, 107, 192, 192 } },
  ["HollowVault"] = { desktop = { 385, -20, 448, 448 }, mobile = { 221, -86, 384, 384 } },
  ["MarrowCrypts"] = { desktop = { 466, 19, 384, 384 }, mobile = { 330, 20, 256, 256 } },
  ["WaxenMasquerade"] = { desktop = { 471, 37, 384, 384 }, mobile = { 333, 32, 256, 256 } },
  ["IronCrucible"] = { desktop = { 466, 19, 384, 384 }, mobile = { 330, 20, 256, 256 } },
  ["FallenSanctum"] = { desktop = { 471, 19, 384, 384 }, mobile = { 333, 20, 256, 256 } },
  ["PyreThrone"] = { desktop = { 474, 28, 384, 384 }, mobile = { 335, 26, 256, 256 } },
  ["Weekly"] = { desktop = { 385, -20, 448, 448 }, mobile = { 221, -86, 384, 384 } },
}

-- Provisional boss lines from the 2026-12-29 script review.
S.lines = {
  [1] = "The bone prince who keeps the crypt.",
  [2] = "The lord who bends every element here.",
  [3] = "The forbidden knight atop the tower.",
  [4] = "The root-jawed maw lurking below.",
  [5] = "He still counts coins no one will spend.",
  [6] = "Walks on the ribs of a dead giant.",
  [7] = "Still guards a forge no hand works.",
  [8] = "Fallen seraph singing a broken hymn.",
  [9] = "Wyrm chained to the throne she burned.",
  [10] = "The warden of each week's trial.",
  [11] = "Goblin chief who eats every flame.",
  [12] = "The abbess claimed by living mould.",
  [13] = "The prior who drowned every hearth.",
  [14] = "The gaoler who threw his keys away.",
  [15] = "She sews each guest into her shroud.",
  [16] = "Waxen host crowned in burning candles.",
}

function S.outfit(payload)
  if type(payload) ~= 'table' then return nil end
  local creature = tonumber(payload.lookType or payload.type) or 0
  local item = tonumber(payload.lookTypeEx or payload.auxType) or 0
  if creature <= 0 and item <= 0 then return nil end
  return {
    type = creature, auxType = item,
    head = tonumber(payload.lookHead or payload.head) or 0,
    body = tonumber(payload.lookBody or payload.body) or 0,
    legs = tonumber(payload.lookLegs or payload.legs) or 0,
    feet = tonumber(payload.lookFeet or payload.feet) or 0,
    addons = tonumber(payload.lookAddons or payload.addons) or 0,
  }
end
function S.gold(dungeon, difficulty, level)
  if type(dungeon) ~= 'table' or type(dungeon.chestGold) ~= 'table' then return nil end
  local cap = tonumber(dungeon.chestUpTo)
  if cap and tonumber(level) and tonumber(level) > cap then return nil end
  local gold = dungeon.chestGold[difficulty]
  if type(gold) == 'number' and gold > 0 and gold < math.huge and math.floor(gold) == gold then return gold end
end

function S.actorRect(art, compact, width, height, smallBossPixels)
  local shape = S.anchors[art]
  if not shape or width <= 0 or height <= 0 then return nil end
  local rect = compact and shape.mobile or shape.desktop
  local sx, sy = width / (compact and 707 or 912), height / (compact and 316 or 442)
  -- UICreature scales the opaque sprite to the rectangle. Keep the feet near
  -- the art anchor and fit the actual creature inside the visible stage.
  local scale = math.min(sx, sy, height * 0.84 / rect[4], width * 0.48 / rect[3])
  local w, h = math.floor(rect[3] * scale), math.floor(rect[4] * scale)
  local center = (rect[1] + rect[3] / 2) * sx
  local bottom = (rect[2] + rect[4]) * sy
  if compact and smallBossPixels and smallBossPixels > 0 then
    local room = math.min(height - 24, width - center)
    local integerScale = math.floor(room / smallBossPixels)
    if integerScale > 0 then
      w, h = smallBossPixels * integerScale, smallBossPixels * integerScale
      bottom = height - 22
    end
  end
  return {
    x = math.floor(math.max(0, math.min(width - w - 6, center - w / 2))),
    y = math.floor(math.max(0, math.min(height - h - 12, bottom - h))),
    width = w, height = h,
  }
end

function S.layout(width, height, menuBottom, mobile)
  local compact = mobile or width < 1100 or height < 640
  local windowWidth = math.min(1160, width - 20)
  local railWidth = compact and 208 or 232
  return {
    compact = compact,
    width = windowWidth,
    height = math.min(650, height - math.max(16, (menuBottom or 0) + 8)),
    rail = railWidth,
    tileWidth = math.floor((windowWidth - railWidth - 60) / 6),
    tileHeight = compact and 64 or 82,
  }
end
function S.scrollForCard(current, viewport, offset, height)
  if offset < current then return offset end
  if offset + height > current + viewport then return math.max(0, offset + height - viewport) end
  return current
end