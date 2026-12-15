-- Installed only in ui_tour's temporary server with the tester helper.
-- Exercise real owner binding and store delivery, without a payment.
local samples = {
  orbs = {29851, 29852, 29853},
  gems = {32001, 32002, 32003},
  keys = {32072, 32071},
  runes = {32101, 32102, 32103},
  loot = {2148, 2152, 2376},
}

local function prepare(id)
  local player = Player(id)
  if not player or not ChaosTesterHelperCore.eligible(player:getName(), player:getStorageValue(7102900)) then
    return
  end
  local p = ChaosPouches
  for _, kind in ipairs(ChaosPouchesConfig.order) do
    if samples[kind] and not p.owned(player)[kind] then
      assert(p.storeGive(player, kind, "UI tour") == true, kind .. " delivery failed")
      local bag = assert(p.carried(player)[kind], kind .. " missing after delivery")
      for _, itemId in ipairs(samples[kind]) do
        bag:addItem(itemId, 1)
      end
    end
  end
  p.sendSettings(player, false)
end

local login = CreatureEvent("UiTourPouches")
function login.onLogin(player)
  addEvent(prepare, 1500, player:getId())
  return true
end
login:register()
