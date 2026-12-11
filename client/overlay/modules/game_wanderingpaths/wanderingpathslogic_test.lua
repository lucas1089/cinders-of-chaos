-- luajit wanderingpathslogic_test.lua (CI runs every client/overlay/modules/*/*_test.lua from the repo root, under LuaJIT and Lua 5.3)
dofile((arg and arg[0] and arg[0]:match('^(.*[/\\])') or '') .. 'wanderingpathslogic.lua')
local L = WanderingPathsLogic
local n = 0
local function eq(a, b, m) n = n + 1 if a ~= b then error((m or '') .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b), 2) end end

eq(L.OPCODE, 100, 'opcode')
local count = 0
for k, f in pairs(L.MODS) do
  count = count + 1
  eq(type(f(10)), 'string', 'text of ' .. k)
end
eq(count, 34, '34 modifiers')
for _, k in ipairs(L.ORDER) do
  eq(type(L.OPTIONS[k]), 'function', 'name of ' .. k)
  eq(type(L.HINTS[k]), 'function', 'hint of ' .. k)
end

eq(L.group(1234567), '1,234,567', 'group')
eq(L.clock(95), '1:35', 'clock')
eq(L.clock(-3), '0:00', 'clock never below 0')

-- modifiers
eq(L.modText({ k = 'vitality', v = 40, t = 2 }), 'Monsters have +40% health (II)', 'a modifier with its tier')
eq(L.modText({ k = 'withering', v = 1 }), 'Players do not regenerate health', 'a fixed modifier')
eq(L.modText({ k = 'waning', v = 20 }), 'The path closes 20% sooner', 'waning')
eq(L.modText({ k = 'nope', v = 1 }), 'nope', 'unknown key')
eq(L.modText(nil), '', 'nothing')
eq(L.modColor({ s = 'b' }), '#e3c04f', 'a boon in gold')
eq(L.modColor({ s = 's' }), L.COLORS.s, 'a suffix')
local offer = {
  h = 'Ash Hollow', lv = 1000, lo = 950, hi = 1050, t = 5, min = 30, g = 1234567, n = 3,
  m = { { k = 'echo', v = 30, s = 'b' }, { k = 'blight', v = 20, s = 's' }, { k = 'haste', v = 30, s = 'p' } },
  b = { q = 25, r = 18, e = 12 },
  o = { { k = 'reroll', p = 50000, ok = true }, { k = 'raise', p = 180800, ok = true },
    { k = 'harder', p = 413300, ok = false, why = 'gold' }, { k = 'addmod', p = 284200, ok = false, why = 'bought' } }
}
local ms = L.mods(offer)
eq(ms[1].k, 'haste', 'prefixes first')
eq(ms[3].k, 'echo', 'boons last')
eq(L.huntLine(offer), 'Ash Hollow (hunt level 1000)', 'hunt line')
eq(L.huntLine({}), 'No path', 'no path')
eq(L.tierLine(offer), 'Modifier tier 5', 'tier')
eq(L.minutesLine(offer), 'The path lasts 30 minutes', 'minutes')
eq(L.rewardLine(offer.b), 'Item quantity +25%, rarity +18%, experience +12%', 'rewards')
eq(L.partyLine(offer), '2 of your party walk with you', 'party')
eq(L.partyLine({ n = 1 }), 'You walk alone', 'alone')
eq(L.goldLine(offer), 'Your gold: 1,234,567', 'gold')
local os_ = L.options(offer)
eq(#os_, 4, 'four options')
eq(os_[1].k, 'raise', 'raise first')
eq(os_[4].k, 'reroll', 'reroll last')
eq(L.optionName(os_[3]), 'Harder path (with a boon)', 'option name')
eq(L.price(os_[1]), '180,800 gold', 'price')
eq(L.optionState(os_[1]), 'ok', 'may buy')
eq(L.optionState(os_[2]), 'bought', 'bought')
eq(L.stateText('gold'), 'Not enough gold', 'gold state')
eq(L.stateText('ok'), '', 'no state text')

-- HUD
local hud = { h = 'Ash Hollow', left = 100, k = 12, n = 2 }
eq(L.hudTitle(hud), 'Ash Hollow', 'hud title')
eq(L.hudTitle(nil), 'Wandering Path', 'hud default')
eq(L.hudLine(hud), '12 slain, 2 walking', 'hud line')
eq(L.urgent(hud), true, 'urgent under 2 minutes')
eq(L.urgent({ left = 600 }), false, 'not urgent')
eq(L.endText('time'), 'The path closes. Well walked.', 'end')
eq(L.endText('other'), '', 'no end text')

-- O978: the leave warning
eq(L.warnSeconds({ s = 20 }), 20, 'warn seconds')
eq(L.warnSeconds({ s = '7' }), 7, 'warn seconds from a string')
eq(L.warnSeconds({}), nil, 'an empty warn clears')
eq(L.warnSeconds({ s = 0 }), nil, 'zero clears')
eq(L.warnSeconds(nil), nil, 'nothing')
eq(L.warnText({ s = 12 }), 'You are leaving the path: 12 s to return', 'warn text of our own')
eq(L.warnText({ s = 12, msg = 'Server text' }), 'Server text', "the server's text first")
eq(L.warnText({}), '', 'no text when cleared')

-- messages
eq(L.buyMessage('raise').data.k, 'raise', 'buy')
eq(L.enterMessage().action, 'enter', 'enter')
eq(L.leaveMessage().action, 'leave', 'leave')
eq(L.offerMessage().action, 'offer', 'offer')

-- pt-BR through ChaosLocale
ChaosLocale = { tr = function(s, ...) if s == 'Monsters have +%d%% health' then s = 'Monstros têm +%d%% de vida' end
  if s == 'You are leaving the path: %d s to return' then s = 'Você está saindo da senda: %d s para voltar' end
  if select('#', ...) > 0 then return string.format(s, ...) end return s end,
  localize = function(t) return (t:gsub(',', '.')) end }
eq(L.modText({ k = 'vitality', v = 40 }), 'Monstros têm +40% de vida', 'pt-BR')
eq(L.group(1234567), '1.234.567', 'pt-BR grouping')
eq(L.warnText({ s = 9 }), 'Você está saindo da senda: 9 s para voltar', 'pt-BR warning')
ChaosLocale = nil

print('wanderingpathslogic_test: ' .. n .. ' checks passed')
