-- luajit client/overlay/modules/client_chaos_locale/joined_words_test.lua (and lua5.3), from any folder
-- A word joined to a number outside tr() stays English in a pt-BR client. The views run here with the real pt-BR table.
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
local mods = dir .. '../'
dofile(dir .. 'locale_core.lua')
local L = ChaosLocaleCore
local T = dofile(dir .. 'pt_br.lua') or rawget(_G, 'ChaosLocalePtBr')
local fails, n = 0, 0
local function eq(a, b, what)
  n = n + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end
function tr(s, ...)
  local found = type(T[s]) == 'string' and T[s] or s
  return select('#', ...) > 0 and string.format(found, ...) or found
end

dofile(mods .. 'game_gamble/gambleview.lua')
local cells = GambleView.cells({ near = true, money = 9000000, items = { { i = 1, id = 5, c = 5, n = 'axe', l = 10, p = 2000000 }, { i = 2, sold = true, p = 1000 } } })
eq(cells[1].priceText:match('%a.*$'), 'de ouro', 'the Gambler: price')
eq(cells[1].buyText:match('^%a+'), 'Comprar', 'the Gambler: button')
eq(cells[2].buyText, 'Vendido', 'the Gambler: sold')

dofile(mods .. 'game_bestiary/bestiaryview.lua')
eq(BestiaryView.rewardText({ gold = 250000, exp = 1200000, points = 3 }), '250k de ouro, 1.2M de exp, 3 pontos', 'task reward')
eq(BestiaryView.rewardShort({ gold = 30000, exp = 5000, points = 16 }), '30k de ouro, 5k de exp, 16 pontos', 'task reward, short')

dofile(mods .. 'game_hotbar/hotbar_logic.lua')
eq(HotbarLogic.eventFromMessage('Loot of a rat: 3 gold coins'), 'Ganhou 3 gold coins', 'event line: loot')
eq(HotbarLogic.eventFromMessage('Loot de Rat: 3 gold coins'), 'Ganhou 3 gold coins', 'event line: the pt-BR loot line of the server')
eq(HotbarLogic.eventFromMessage('Loot de Rat: nada'), nil, 'event line: nothing')
eq(HotbarLogic.eventFromMessage('You advanced from Level 119 to Level 120.'), 'N\195\173vel 120', 'event line: level')

dofile(mods .. 'game_hunt/huntmath.lua')
local summary = HuntMath.summary({ xp = 1, xph = 2, lv = 3, lvh = 4, sv = 5, pf = 6, pfh = 7, kc = 8 }, 60)
for _, word in ipairs({ 'Experience', 'Supplies', 'Kills', 'gold' }) do eq(summary:find(word, 1, true), nil, 'hunt summary: ' .. word) end

dofile(mods .. 'game_arena/arenatext.lua')
eq(ArenaText.ago(300):find('ago', 1, true), nil, 'arena: how long ago')
dofile(mods .. 'game_bossspawns/bossspawnsview.lua')
eq(BossSpawnsView.statusSub({ ago = 300, by = 'Ann' }, 0):find('Slain', 1, true), nil, 'bosses: the last kill')
dofile(mods .. 'game_siege/siegemath.lua')
eq((SiegeMath.holder({ holder = 'Ash' })), 'Obelisco: Ash', 'siege')

-- the windows with no view of their own: no unit or label is joined with '..'
local UNITS = { 'gold', 'exp', 'experience', 'points', 'marks', 'honor', 'likes', 'visits', 'pts', 'left', 'ago', 'back' }
for _, file in ipairs({ 'game_daily/daily.lua', 'game_bounty/bounty.lua', 'game_hunt/hunt.lua', 'game_hunt/huntmath.lua', 'game_gamble/gambleview.lua',
  'game_bestiary/bestiaryview.lua', 'game_mentor/mentorview.lua', 'game_battleground/bgview.lua', 'game_factions/factionsview.lua',
  'game_hideout/hideoutlogic.lua', 'game_achievements/achievementsview.lua', 'game_orbexchange/orbexchangeview.lua', 'game_arena/arenatext.lua' }) do
  local f = assert(io.open(mods .. file)) local src = f:read('*a') f:close()
  for _, u in ipairs(UNITS) do eq(src:find("%.%. ?['\"][smhd]? " .. u .. "['\"]"), nil, file .. ' joins "' .. u .. '"') end
  eq(src:find('and "day" or "days"', 1, true), nil, file .. ': an English plural as an argument')
end

if fails > 0 then error(fails .. ' failure(s)') end
print('joined_words_test: ' .. n .. ' checks passed')
