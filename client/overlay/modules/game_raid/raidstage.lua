-- Approved actor anchors in the 912 x 442 backdrop and its 707 x 316 crop.
RaidStage = {}

local bosses = {
  ulthar = { look = 2127, desktop = {340, -95, 640, 640}, mobile = {201, -122, 512, 512} },
  morwen = { look = 2128, desktop = {544, 162, 256, 256}, mobile = {403, 155, 128, 128} },
  colossus = { look = 2129, desktop = {428, 16, 384, 384}, mobile = {284, -14, 288, 288} },
  hexmaw = { look = 3528, desktop = {592, 240, 160, 160}, mobile = {387, 114, 160, 160} },
  sovereign = { look = 2131, desktop = {529, 144, 256, 256}, mobile = {324, 18, 256, 256} },
}

function RaidStage.actor(key, compact, width, height, smallBossPixels)
  local boss = bosses[key]
  if not boss or width <= 0 or height <= 0 then return nil end
  local r = compact and boss.mobile or boss.desktop
  local sx, sy = width / (compact and 707 or 912), height / (compact and 316 or 442)
  local scale = math.min(sx, sy, height * 0.84 / r[4], width * 0.48 / r[3])
  local w, h = math.floor(r[3] * scale), math.floor(r[4] * scale)
  if smallBossPixels and smallBossPixels > 0 then
    local room = math.min(height * 0.84, width * 0.48)
    local integerScale = math.floor(room / smallBossPixels)
    if integerScale > 0 then w, h = smallBossPixels * integerScale, smallBossPixels * integerScale end
  end
  local x = (r[1] + r[3] / 2) * sx - w / 2
  local y = (r[2] + r[4]) * sy - h
  return {
    look = boss.look,
    x = math.floor(math.max(0, math.min(width - w - 6, x))),
    y = math.floor(math.max(0, math.min(height - h - 12, y))),
    width = w, height = h,
  }
end

function RaidStage.windowHeight(height)
  return math.min(620, height - 20)
end
