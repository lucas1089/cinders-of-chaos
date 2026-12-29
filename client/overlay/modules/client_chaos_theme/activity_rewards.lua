-- Optional rewards use DAT IDs. A server item ID is never a sprite ID here.
local Rewards = {}

function Rewards.items(entries)
  local items = {}
  for _, entry in ipairs(type(entries) == 'table' and entries or {}) do
    local id = type(entry) == 'table' and tonumber(entry.clientId)
    if id and id >= 1 and id <= 65535 and id == math.floor(id) then
      local count = tonumber(entry.count)
      items[#items + 1] = {
        id = id,
        count = count and count >= 1 and count <= 65535 and math.floor(count) or 1,
        name = type(entry.name) == 'string' and entry.name or '',
        everyDepth = tonumber(entry.everyDepth),
        minDepth = tonumber(entry.minDepth),
        rare = entry.rare == true,
      }
    end
  end
  return items
end

function Rewards.render(panel, entries, tooltip)
  if not panel then return false end
  panel:destroyChildren()
  local items = Rewards.items(entries)
  for _, entry in ipairs(items) do
    local slot = g_ui.createWidget('ChaosActivityRewardSlot', panel)
    local item = slot:getChildById('item')
    item:setItemId(entry.id)
    item:setItemCount(entry.count)
    slot:setTooltip(tooltip and tooltip(entry) or entry.name)
  end
  panel:setVisible(#items > 0)
  return #items > 0
end

ChaosActivityRewards = Rewards
_G.ChaosActivityRewards = Rewards
return Rewards
