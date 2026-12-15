-- Replaces only tour() in the assembled test_spelltour module.
local function tour()
  fitWindow()
  -- Keep the test floor readable without changing a player's saved options.
  local function frameScene()
    if finished then return end
    pcall(function()
      local map = modules.game_interface.getMapPanel()
      map:setMinimumAmbientLight(1.0)
      if map.setDrawNames then map:setDrawNames(false) end
      if map.setDrawHealthBars then map:setDrawHealthBars(false) end
      if map.setDrawTexts then map:setDrawTexts(false) end
    end)
    pcall(function()
      for _, parent in ipairs({rootWidget, modules.game_interface.getRootPanel()}) do
        for _, child in ipairs(parent:getChildren()) do
          if child:getId() == 'notificationPanel' then child:setOpacity(0) end
        end
      end
    end)
    later(150, frameScene)
  end
  frameScene()
  -- A neutral map for colour comparison in this throwaway process only.
  pcall(function()
    local map = modules.game_interface.getMapPanel()
    if map.setDrawLights then map:setDrawLights(false) log('unlit preview') end
    if map.setShader then map:setShader('') end
  end)
  pcall(function() g_app.setMaxFps(30) end)
  local function captionAt(at, title)
    later(at, function()
      showCaption(title)
      log('caption ' .. title)
    end)
  end
  local function walkAt(at)
    local dirs = {East, South, West, North}
    local counts = {2, 1, 2, 1}
    for i = 0, 3 do
      local dir = dirs[i + 1]
      later(at + i * 1800, function() g_game.turn(dir) end)
      for j = 1, counts[i+1] do
        later(at + i * 1800 + j * 400, function() g_game.walk(dir) end)
      end
    end
  end
  local labels = {'Chuva de brasas', 'Relampago', 'Bola de fogo'}
  local function spells(at, title)
    later(at - 300, function() g_game.talk('/artpilot origin') end)
    for i = 1, 3 do
      local n = i
      local start = at + (i - 1) * 4600
      captionAt(start, title .. '   /   ' .. labels[i])
      later(start + 250, function() g_game.talk('/artpilot ' .. n) end)
    end
  end
  local function sample()
    if finished then return end
    local player = me()
    if player then
      local p = player:getPosition()
      log(('pose %d %d %d %d'):format(player:getOutfit().type, player:getDirection(), p.x, p.y))
    end
    later(300, sample)
  end
  sample()
  log('ready')
  captionAt(250, 'Cinders of Chaos   /   Visual inicial')
  walkAt(3500)
  spells(11000, 'Antes   /   Efeitos originais')
  later(25300, function()
    g_game.talk('/artpilot w8')
    g_client.clearHdEffects()
    for i, name in ipairs({'cinder-shower', 'chain-lightning', 'fireball'}) do
      local key = 'artpilot' .. i
      assert(g_client.setHdEffectKey(key, '/data/hdfx/' .. name .. '.png', 4, 3, 12, 14, 128, false))
      assert(g_client.setHdEffect(0, ({7, 11, 5})[i], key, 3.5, 0, 0, false, 850))
    end
    g_client.setHdEffectsEnabled(true)
    log('HD registered ' .. g_client.getHdEffectCount())
  end)
  captionAt(25400, 'Warborn   /   Arte do Cinders em formato Sprgen W8')
  walkAt(27200)
  later(35000, function()
    log('outfit ' .. tostring(me():getOutfit().type))
  end)
  spells(36100, 'Depois   /   SFX Lab')
  captionAt(50300, 'Warborn   /   Caminhada em 4 sentidos')
  walkAt(50700)
  later(58900, function() T.finish('art pilot', true) end)
end

