-- luajit helper_potionslot_sandbox_test.lua && lua5.3 helper_potionslot_sandbox_test.lua (from the repository root or this folder)
-- Player report 8: the potion squares refused every potion. game_helper is sandboxed, so its globals live in the module's own
-- table and never in _G. The two files are loaded that way here (plain dofile put them in _G and hid the bug).
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
local env = setmetatable({}, { __index = _G })
for _, name in ipairs({ 'helper_potions', 'helper_potionslot' }) do
  local chunk
  if setfenv then
    chunk = setfenv(assert(loadfile(dir .. name .. '.lua')), env)
  else
    chunk = assert(loadfile(dir .. name .. '.lua', 't', env))
  end
  chunk()
end
assert(rawget(_G, 'ChaosHelperPotions') == nil, 'the module globals stay out of _G')
local S = env.ChaosHelperPotionSlot
-- the potions of the report: mana and strong mana, health and strong health, and every Everfull
local ids = { 268, 237, 266, 236 }
for _, e in ipairs(env.ChaosHelperPotions.EVERFULL_ITEMS) do ids[#ids + 1] = e.look end
assert(#ids > 4, 'the Everfull potions are listed')
for _, id in ipairs(ids) do
  local got, why = S.accept(id, { id = 0 })
  assert(got and got.id == id, 'potion ' .. id .. ' refused: ' .. tostring(why))
end
local got, why = S.accept(3031, { id = 0 })
assert(got == nil and why == 'notPotion', 'gold is still refused')
print('helper_potionslot_sandbox_test: ok')
