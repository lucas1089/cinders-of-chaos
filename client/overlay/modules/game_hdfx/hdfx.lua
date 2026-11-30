-- game_hdfx: loads the HD effects that ship in data/hdfx (index.txt, map.txt and the sheets; base patch 0220) into the engine
-- and applies the option "HD effects" (Options > Graphics > Effects, dataset `hdEffects`, default off) at once. The match of
-- an effect to its sheet: client/tools/sprites/art_import/hd_fx_map.csv, client/MANIFEST.md "HD effects (O801)". A client
-- without patch 0220 has no g_client.setHdEffect: nothing changes.
local L = HdFxLogic
local loaded = false

local function hasEngine()
  return g_client and g_client.setHdEffect and g_client.setHdEffectKey and g_client.clearHdEffects and g_client.setHdEffectsEnabled
end

local function setting()
  local cs = modules.client_settings
  if not (cs and cs.getOption) then return nil end
  local ok, value = pcall(cs.getOption, L.OPTION)
  if ok then return value end
  return nil
end

local function read(name)
  local path = L.DIR .. '/' .. name
  if not g_resources.fileExists(path) then return nil end
  local ok, text = pcall(g_resources.readFileContents, path)
  if ok then return text end
  return nil
end

-- the tables are read the first time the option is on, so a player who keeps it off pays nothing
local function load()
  if loaded then return end
  loaded = true
  local keys, why = L.parseIndex(read('index.txt'))
  local rows
  if keys then rows, why = L.parseMap(read('map.txt'), keys) end
  if not keys or not rows then
    g_logger.warning('[hdfx] ' .. tostring(why))
    return
  end
  local nk, nr = L.register(g_client, keys, rows)
  g_logger.info('[hdfx] ' .. L.summary(nk, nr, true))
end

-- the settings module calls this when the value is applied (dataset.lua, base patch 0220)
function onOption(value)
  if not hasEngine() then return end
  local on = L.isOn(value)
  if on then load() end
  g_client.setHdEffectsEnabled(on)
end

function init()
  if not hasEngine() then return end
  onOption(setting())
end

function terminate()
  if hasEngine() then
    g_client.setHdEffectsEnabled(false)
    g_client.clearHdEffects()
  end
  loaded = false
end
