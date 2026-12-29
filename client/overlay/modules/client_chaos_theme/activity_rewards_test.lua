-- Optional activity previews use only known DAT IDs in server order.
local dir = (arg[0] or ''):match('^(.*[/\\])') or './'
local rewards = dofile(dir .. 'activity_rewards.lua')
assert(#rewards.items(nil) == 0, 'older servers have an empty preview')
assert(#rewards.items({{id = 3000, name = 'Server ID'}}) == 0, 'server IDs are never used as sprites')
local items = rewards.items({
  {clientId = 127, name = 'Orb of Upheaval', everyDepth = 2},
  {clientId = nil, name = 'Missing item'},
  {clientId = 127.5, name = 'Fractional ID'},
  {clientId = 65536, name = 'Out of range'},
  {clientId = 231, count = 20, name = 'Orb of Fate', minDepth = 6, rare = true},
})
assert(#items == 2 and items[1].id == 127 and items[2].id == 231, 'known sprites retain their order')
assert(items[1].count == 1 and items[1].everyDepth == 2, 'previews keep the cadence with a default stack')
assert(items[2].count == 20 and items[2].minDepth == 6 and items[2].rare, 'counts and rarity survive the preview')

local function panel()
  return {
    items = {},
    destroyChildren = function(self) self.items = {} end,
    setVisible = function(self, visible) self.visible = visible end,
  }
end
g_ui = {
  createWidget = function(_, parent)
    local slot = { item = {}, setTooltip = function(self, s) self.tooltip = s end }
    function slot:getChildById() return self.item end
    function slot.item:setItemId(id) self.id = id end
    function slot.item:setItemCount(count) self.count = count end
    parent.items[#parent.items + 1] = slot
    return slot
  end,
}
local box = panel()
assert(rewards.render(box, {{clientId = 500, count = 12, name = 'Orb of Fate'}}))
assert(box.visible and box.items[1].item.id == 500 and box.items[1].item.count == 12)
assert(box.items[1].tooltip == 'Orb of Fate')
assert(not rewards.render(box, nil) and not box.visible and #box.items == 0,
  'switching back to a payload without IDs clears stale icons')
local file = assert(io.open(dir .. 'chaos_theme.lua', 'r'))
local theme = file:read('*a')
file:close()
local kit = assert(theme:find("importStyle('chaos_kit')", 1, true))
local activities = assert(theme:find("importStyle('activity_stage')", 1, true))
assert(kit < activities, 'activity reward slots extend the kit, so it must load first')
print('activity_rewards_test: optional payload, legacy fallback and style order passed')
