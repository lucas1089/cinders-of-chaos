-- Read the actual migration in the base patch. Test both old saved profiles
-- and a fresh profile without replacing non-movement action bindings.
local path = 'client/base-patches/0252-wasd-desktop.patch'
local file = assert(io.open(path, 'r'))
local patch = file:read('*a')
file:close()
local body = {}
for line in patch:gmatch('[^\n]+') do
  if line:sub(1, 1) == '+' and line:sub(1, 3) ~= '+++' then
    if line:find('desktopMovement(Options', 1, true) then break end
    body[#body + 1] = line:sub(2)
  end
end
local mobile = false
g_app = {isMobile = function() return mobile end}
local migrate = assert((loadstring or load)(table.concat(body, '\n') .. '\nreturn desktopMovement'))()
local function bind(action, key, secondary)
  return {actionsetting = {action = action}, keysequence = key, secondary = secondary}
end
local bar = bind('TriggerActionButton_1.1', '1')
local profile = {chatOn = {bind('GoWest', 'Left'), bar}, chatOff = {
  bind('GoSouthEast', 'C'), bind('GoNorthWest', 'Q'), bind('GoNorthEast', 'E'), bind('GoSouthWest', 'Z'),
  bind('GoNorth', 'Up'), bind('GoNorth', 'NUp', true), bind('GoWest', 'Left'), bar,
}}
mobile = true
migrate(profile)
assert(#profile.chatOff == 8 and #profile.chatOn == 2)
mobile = false
for _, set in ipairs({profile, {chatOff = {bar}, chatOn = {bar}}}) do
  for _ = 1, 2 do
    migrate(set)
    assert(#set.chatOn == 1 and set.chatOn[1] == bar)
    assert(#set.chatOff == 5 and bar.keysequence == '1')
    local expected = {GoNorth='W', GoWest='A', GoSouth='S', GoEast='D'}
    for _, item in ipairs(set.chatOff) do
      if item ~= bar then
        local a = item.actionsetting.action
        assert(expected[a] and item.keysequence == expected[a] and not item.secondary)
        expected[a] = nil
      end
    end
    assert(not next(expected))
  end
end
assert(patch:find('desktopMovement(Options.hotkeySets[profile])', 1, true))
assert(patch:find('desktopMovement(Options.currentHotkeySet)', 1, true))
assert(patch:find('function bindKeys()\n+  if not g_app.isMobile() then return end', 1, true))
print('Desktop and mobile movement profiles OK')
