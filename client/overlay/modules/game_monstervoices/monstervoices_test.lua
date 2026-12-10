-- Run from the repo root: luajit client/overlay/modules/game_monstervoices/monstervoices_test.lua (and lua5.3)
-- Covers monstervoices_core.lua (the index, the modes, pt-BR only, a yell in capitals) with the real voices_data.lua and
-- the locale's cp1252 conversion, then monstervoices.lua on a fake game_console: the Chat.onTalk wrap swaps only a
-- monster's line for a pt-BR client, passes the rest through, and terminate puts the console's method back.
local dir = arg[0]:match('^(.*)/[^/]*$') or '.'
dofile(dir .. '/../client_chaos_locale/locale_core.lua')
dofile(dir .. '/monstervoices_core.lua')
dofile(dir .. '/voices_data.lua')
local V = MonsterVoicesCore
local L = ChaosLocaleCore

local fails, checks = 0, 0
local function eq(a, b, msg)
  checks = checks + 1
  if a ~= b then
    fails = fails + 1
    print('FAIL ' .. msg .. ': got ' .. tostring(a) .. ', want ' .. tostring(b))
  end
end

local MODES = { Say = 1, MonsterSay = 36, MonsterYell = 37, NpcFrom = 5, Yell = 3 }

-- ---------------------------------------------------------------- the data
local n = 0
for en, pt in pairs(ChaosMonsterVoicesData) do
  n = n + 1
  eq(type(en) == 'string' and en ~= '' and type(pt) == 'string' and pt ~= '' and pt ~= en, true, 'row ' .. tostring(en))
end
eq(n > 400, true, 'the table holds the Chaos monster voices (' .. n .. ')')

-- ---------------------------------------------------------------- the core
local index = V.build(ChaosMonsterVoicesData, L.toCp1252)
eq(index.count, n, 'every row indexed')
eq(V.translate(index, 'pt-BR', MODES.MonsterSay, 'Death awaits all!', MODES), 'A morte espera por todos!', 'a say line')
eq(V.translate(index, 'pt-BR', MODES.MonsterYell, 'KNEEL IN THE ASH!', MODES), 'AJOELHE-SE NAS CINZAS!', 'a yell line')
eq(V.translate(index, 'pt-BR', MODES.MonsterSay, 'Every power has its price.', MODES), 'Todo poder tem seu pre\231o.',
  'accents become cp1252')
eq(V.translate(index, 'pt-BR', MODES.MonsterYell, 'DEATH AWAITS ALL!', MODES), 'A MORTE ESPERA POR TODOS!',
  'a line in capitals finds its row, the pt-BR in capitals')
eq(V.translate(index, 'pt-BR', MODES.MonsterYell, 'EVERY POWER HAS ITS PRICE.', MODES), 'TODO PODER TEM SEU PRE\199O.',
  'capitals of an accented letter in cp1252')
eq(V.translate(index, 'en', MODES.MonsterSay, 'Death awaits all!', MODES), 'Death awaits all!', 'English client keeps it')
eq(V.translate(index, nil, MODES.MonsterSay, 'Death awaits all!', MODES), 'Death awaits all!', 'no language: kept')
eq(V.translate(index, 'pt-BR', MODES.Say, 'Death awaits all!', MODES), 'Death awaits all!', 'a player saying it: kept')
eq(V.translate(index, 'pt-BR', MODES.NpcFrom, 'Death awaits all!', MODES), 'Death awaits all!', 'an NPC: kept')
eq(V.translate(index, 'pt-BR', MODES.MonsterSay, 'A stock monster line.', MODES), 'A stock monster line.',
  'a line without a row (stock monsters) stays English')
eq(V.translate(index, 'pt-BR', MODES.MonsterSay, nil, MODES), nil, 'no text')
eq(V.translate(index, 'pt-BR', MODES.MonsterSay, 'Death awaits all!', nil), 'Death awaits all!', 'no MessageModes')
eq(V.isMonsterMode(MODES.MonsterYell, MODES), true, 'yell is a monster mode')
eq(V.isMonsterMode(MODES.Yell, MODES), false, 'player yell is not')
local small = V.build({ ['Hi!'] = 'Oi!', [''] = 'x', bad = 5 }, nil)
eq(small.count, 1, 'empty and non-string rows dropped')
eq(V.translate(small, 'pt-BR', MODES.MonsterSay, 'HI!', MODES), 'OI!', 'capitals without the locale conversion')

-- ---------------------------------------------------------------- the module on a fake console
MessageModes = MODES
ChaosLocale = { lang = 'pt-BR' }
local seen = {}
local Chat = {}
function Chat.onTalk(self, name, level, mode, text, channelId, pos)
  seen[#seen + 1] = { self = self, name = name, level = level, mode = mode, text = text, channelId = channelId, pos = pos }
  return true
end
local original = Chat.onTalk
modules = { game_console = { Chat = Chat } }
local events = {}
function scheduleEvent(fn) events[#events + 1] = fn return #events end
function removeEvent() end
dofile(dir .. '/monstervoices.lua')
local M = ChaosMonsterVoices
M.init()
eq(M.hooked(), true, 'hooked at init')
eq(Chat.onTalk ~= original, true, 'Chat.onTalk wrapped')
local pos = { x = 1, y = 2, z = 7 }
local r = Chat.onTalk(Chat, 'Ghoul Shaman', 0, MODES.MonsterSay, 'Death awaits all!', 0, pos)
eq(r, true, 'the console result passes back')
eq(seen[1].text, 'A morte espera por todos!', 'pt-BR client: the monster line swapped')
eq(seen[1].name, 'Ghoul Shaman', 'name kept')
eq(seen[1].mode, MODES.MonsterSay, 'mode kept')
eq(seen[1].pos, pos, 'position kept (the text over the monster)')
eq(seen[1].self, Chat, 'self kept')
Chat.onTalk(Chat, 'Somebody', 10, MODES.Say, 'Death awaits all!', 0, pos)
eq(seen[2].text, 'Death awaits all!', 'a player line untouched')
ChaosLocale.lang = 'en'
Chat.onTalk(Chat, 'Ghoul Shaman', 0, MODES.MonsterYell, 'KNEEL IN THE ASH!', 0, pos)
eq(seen[3].text, 'KNEEL IN THE ASH!', 'English client untouched')
ChaosLocale.lang = 'pt-BR'
Chat.onTalk(Chat, 'Ghoul Shaman', 0, MODES.MonsterYell, 'KNEEL IN THE ASH!', 0, pos)
eq(seen[4].text, 'AJOELHE-SE NAS CINZAS!', 'a language change applies to the next line')
M.terminate()
eq(Chat.onTalk, original, 'terminate puts the console method back')
eq(M.hooked(), false, 'unhooked')

-- the console loads later: the hook is retried
modules = { game_console = {} }
M.init()
eq(M.hooked(), false, 'no console yet')
modules.game_console.Chat = Chat
events[#events]()
eq(M.hooked(), true, 'hooked on a retry')
M.terminate()

print(string.format('monstervoices_test: %d checks, %d failed', checks, fails))
if fails > 0 then os.exit(1) end
