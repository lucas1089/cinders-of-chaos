local Stage = {}

-- Illustrations from the approved stage mockups, independent of the encounter.
local looks = { slaughter = {244, 256, 192}, descent = {2111, 256, 192}, tower = {557, 256, 192} }

function Stage.place(stage, activity, compact)
  local title = stage:getChildById('sceneTitle')
  title:setFont(compact and 'chaos-splash-20px' or 'chaos-dungeon-title-40px')
  title:setHeight(compact and 30 or 48)
  local backdrop = stage:getChildById('backdrop')
  backdrop:setImageClip(compact and {x = 205, y = 126, width = 707, height = 316}
    or {x = 0, y = 0, width = 912, height = 442})
  local actor = stage:getChildById('actor')
  local art = looks[activity]
  local width, height = stage:getWidth(), stage:getHeight()
  if width <= 0 or height <= 0 or not g_things.isValidDatId(art[1], ThingCategoryCreature) then
    actor:hide()
    return
  end
  local size = math.floor(math.min(art[compact and 3 or 2], width * .47, height * .96))
  if actor.stageLook ~= art[1] then
    actor:setOutfit({type = art[1]})
    actor.stageLook = art[1]
  end
  actor:setSize({width = size, height = size})
  actor:setPosition({x = stage:getX() + math.floor(width * (compact and .69 or .73) - size / 2),
    y = stage:getY() + math.floor(math.max(4, height * .92 - size))})
  actor:show()
end

function Stage.bind(stage, activity)
  local function place()
    if stage:isDestroyed() then return end
    Stage.place(stage, activity, g_app.isMobile() or rootWidget:getWidth() < 1100)
  end
  stage.onGeometryChange = place
  scheduleEvent(place, 0)
end

ChaosEndlessStage = Stage
_G.ChaosEndlessStage = Stage
