-- client_chaos_locale: the client's language, English or Portuguese (Brazil) (client/MANIFEST.md "Localization").
--
-- * tr(): every Chaos module writes its texts as tr('English %s', x) (OTUI: !text: tr('English')). This module puts
--   its tr in front of the base client's one: the pt-BR table (pt_br.lua) first, then the base client's tr (its own
--   locale files translate the base windows), then the English. A module that defines tr later (client_locales) does
--   not replace it: the global `tr` is served by a hook on _G's metatable and a later `tr = f` becomes the base one.
-- * The choice: g_settings 'chaos-language' ('pt-BR' | 'en'). The first run takes pt-BR when the system's locale is
--   Portuguese (locale_core.lua L.fromSystem), else English. The base client's locale follows (client_locales
--   setLocale 'pt' / 'en', when it has one).
-- * Where to change it: Options > Interface > Language (base patch 0053), the login screen and the character list
--   (client_chaos_login, client_chaos_charselect): ChaosLocale.showMenu(widget) opens the choice.
-- * A change reloads the modules at once when not in game (windows built from OTUI read their texts when loaded); in
--   game the open windows' plain texts are swapped at once (M.relabel, V37) and the modules reload when the game ends.
-- * The server writes its texts in the player's language too: the language goes with the display scale hello on
--   opcode 157 ({action = 'hello', lang}) at every game start and at a change (server i18n.lua, Chaos.t).

-- the hook below runs for every global lookup that misses: it must not look up globals itself
local type, rawget, rawset, pcall, getmetatable, setmetatable = type, rawget, rawset, pcall, getmetatable, setmetatable

ChaosLocale = ChaosLocale or {}
local M = ChaosLocale
local L = ChaosLocaleCore
local SETTING = 'chaos-language'
local OPCODE = 157

M.lang = M.lang or 'en'
M.tables = M.tables or {}

-- ---------------------------------------------------------------- tr
local function chaosTr(text, ...)
  local hook = rawget(_G, '__chaosTrHook')
  return L.translate(M.table, hook and hook.base or nil, text, ...)
end

-- the same function for a module that cannot read the global one: with the hook below the global `tr` lives in _G's
-- metatable, so rawget(_G, 'tr') is nil (game_itemtooltip tooltiplogic.lua asks ChaosLocale.tr then; O479)
M.tr = chaosTr

local function installHook()
  if rawget(_G, '__chaosTrHook') then
    return true
  end
  local hook = { base = rawget(_G, 'tr') }
  local ok = pcall(function()
    local mt = getmetatable(_G)
    if mt == nil then
      mt = {}
      setmetatable(_G, mt)
    end
    local oldIndex, oldNewIndex = mt.__index, mt.__newindex
    mt.__index = function(t, k)
      if k == 'tr' then return chaosTr end
      if type(oldIndex) == 'function' then return oldIndex(t, k) end
      if type(oldIndex) == 'table' then return oldIndex[k] end
      return nil
    end
    mt.__newindex = function(t, k, v)
      if k == 'tr' then
        if v ~= chaosTr then hook.base = v end
        return
      end
      if type(oldNewIndex) == 'function' then return oldNewIndex(t, k, v) end
      if type(oldNewIndex) == 'table' then oldNewIndex[k] = v return end
      rawset(t, k, v)
    end
    rawset(_G, 'tr', nil)
  end)
  if not ok then
    -- _G's metatable is locked: a plain wrap (re-checked at every game start)
    rawset(_G, 'tr', chaosTr)
    hook.plain = true
  end
  rawset(_G, '__chaosTrHook', hook)
  return ok
end

local function rewrapPlain()
  local hook = rawget(_G, '__chaosTrHook')
  if hook and hook.plain and rawget(_G, 'tr') ~= chaosTr then
    hook.base = rawget(_G, 'tr')
    rawset(_G, 'tr', chaosTr)
  end
end

-- ---------------------------------------------------------------- numbers (O506)
-- Numbers for the language in use (locale_core.lua L.formatNumber / formatInteger / localize): 1.234.567 and 1,5 in
-- pt-BR, 1,234,567 and 1.5 in English. A module that cannot read the global ChaosLocale reads it with rawget(_G, 'ChaosLocale')
-- and keeps its own English text when there is none (the unit tests of the modules run without a client).
function M.number(value) return L.formatNumber(value, M.lang) end
function M.int(value) return L.formatInteger(value, M.lang) end
-- a number text written in the English form (what the client's own groupers write) for the language in use
function M.localize(text) return L.localize(text, M.lang) end
-- an amount the player typed, with '.' or ',' as the thousands sign (L.parseAmount); nil when it is not one
function M.parseAmount(text, decimals) return L.parseAmount(text, M.lang, decimals) end

-- ---------------------------------------------------------------- boss names (O1045)
-- Every boss of ours has a pt-BR name (boss_names_data.lua). ChaosLocale.bossName(name) is the name a window shows
-- (the bestiary, the monster bar, the Boss Spawns window, the Death Recap): the pt-BR one in pt-BR, else the name.
-- The name over the head: base patch 0258 (g_client.setCreatureDisplayName) draws a monster of that name with the
-- text set here; English clears the table. creature:getName() stays the English name every module keys by.
M.bossNames = M.bossNames or {}
function M.bossName(name)
  return L.bossName(M.bossNames, name, M.lang)
end

local function syncBossNames()
  if not (g_client and g_client.setCreatureDisplayName) then return false end
  if g_client.clearCreatureDisplayNames then pcall(g_client.clearCreatureDisplayNames) end
  if M.lang ~= 'pt-BR' then return true end
  -- keyed by the lower-case English name; the engine matches the creature's name in any case
  for low, shown in pairs(M.bossNames) do
    pcall(g_client.setCreatureDisplayName, low, shown)
  end
  return true
end

-- ---------------------------------------------------------------- the system's language
local function systemNames()
  local names = {}
  if os and os.getenv then
    for _, v in ipairs({ 'LC_ALL', 'LC_MESSAGES', 'LANG', 'LANGUAGE' }) do
      local ok, val = pcall(os.getenv, v)
      if ok and val then names[#names + 1] = val end
    end
  end
  -- the C library's name of the user's locale ("Portuguese_Brazil.1252" on Windows, "pt_BR.UTF-8" on Linux); the
  -- process keeps its own locale (number formatting stays as it is)
  if os and os.setlocale then
    local ok, current = pcall(os.setlocale, nil)
    local ok2, native = pcall(os.setlocale, '')
    if ok and current then pcall(os.setlocale, current) end
    if ok2 and native then names[#names + 1] = native end
  end
  return names
end

-- ---------------------------------------------------------------- base client, server
local function baseLocaleName()
  local cl = modules and modules.client_locales
  if not cl or not cl.getCurrentLocale then return nil end
  local ok, cur = pcall(cl.getCurrentLocale)
  return ok and type(cur) == 'table' and cur.name or nil
end

-- the base client's locale to the one of `lang`; true when it changed
local function syncBase(lang)
  local cl = modules and modules.client_locales
  if not cl or not cl.setLocale then return false end
  local before = baseLocaleName()
  for _, name in ipairs(L.BASE_NAMES[lang] or {}) do
    if before == name then return false end
    local ok, r = pcall(cl.setLocale, name)
    if ok and r ~= false and baseLocaleName() == name then return true end
  end
  return false
end

local function sendHello()
  if not (g_game and g_game.isOnline and g_game.isOnline()) then return end
  local protocol = g_game.getProtocolGame()
  if protocol and json then
    protocol:sendExtendedOpcode(OPCODE, json.encode(L.hello(M.lang)))
  end
end

-- ---------------------------------------------------------------- the choice
local reloadOnEnd = false

local function reload()
  if g_modules and g_modules.reloadModules then
    scheduleEvent(function() pcall(g_modules.reloadModules) end, 50)
  end
end

local function onGameStart()
  rewrapPlain()
  sendHello()
end

local function onGameEnd()
  if reloadOnEnd then
    reloadOnEnd = false
    reload()
  end
end

function M.get()
  return M.lang
end

function M.name(lang)
  return L.NAMES[lang or M.lang] or tostring(lang)
end

-- V37: the open windows took their texts from tr() when they were built; swap them for the new language now
-- (locale_core.lua L.relabelMap). Typed input is never touched (a text edit keeps its text, only its placeholder
-- changes), nor the chat log (consoleBuffer: what players wrote). Texts a module formats itself ('Buy (3)') are its own:
-- it redraws them from M.watch (V39).
local SKIP_SUBTREE = { consoleBuffer = true }
local function swap(map, get, set, w)
  if not w[get] or not w[set] then return 0 end
  local ok, s = pcall(w[get], w)
  local new = ok and type(s) == 'string' and s ~= '' and map[s]
  if not new then return 0 end
  pcall(w[set], w, new)
  return 1
end
-- V39 (seen in a client): the engine binds setPlaceholder but no getPlaceholder, so the placeholders stayed English.
-- The text the .otui gave is in the widget's style (`placeholder`, already through tr); one this module set is
-- remembered on the widget (chaosPlaceholder), as the style keeps the first one.
function M.placeholderOf(w)
  if w.getPlaceholder then
    local ok, s = pcall(w.getPlaceholder, w)
    return ok and s or nil
  end
  local own = w.chaosPlaceholder
  if type(own) == 'string' then return own end
  if not w.getStyle then return nil end
  local ok, style = pcall(w.getStyle, w)
  return ok and type(style) == 'table' and type(style.placeholder) == 'string' and style.placeholder or nil
end
local function swapPlaceholder(map, w)
  if not w.setPlaceholder then return 0 end
  local s = M.placeholderOf(w)
  local new = type(s) == 'string' and s ~= '' and map[s]
  if not new then return 0 end
  if pcall(w.setPlaceholder, w, new) then pcall(function() w.chaosPlaceholder = new end) end
  return 1
end
function M.relabel(from, to, subtree)
  local root = subtree or g_ui and g_ui.getRootWidget and g_ui.getRootWidget()
  if not root then return 0 end
  local other = (from ~= 'en' and from) or (to ~= 'en' and to) or nil
  local map = L.relabelMap(other and M.tables[other], from, to)
  if next(map) == nil then return 0 end
  local n, stack = 0, { root }
  while #stack > 0 do
    local w = table.remove(stack)
    local okId, id = pcall(w.getId, w)
    if not (okId and SKIP_SUBTREE[id]) then
      local okC, class = pcall(w.getClassName, w)
      local isEdit = okC and class == 'UITextEdit'
      if not isEdit then n = n + swap(map, 'getText', 'setText', w) end
      n = n + swap(map, 'getTooltip', 'setTooltip', w)
      if isEdit then n = n + swapPlaceholder(map, w) end
      local okK, kids = pcall(w.getChildren, w)
      if okK and type(kids) == 'table' then
        for i = 1, #kids do stack[#stack + 1] = kids[i] end
      end
    end
  end
  return n
end

-- V39: a module whose window shows texts it formats itself redraws them after a switch in game: M.watch(key, fn),
-- fn(lang) runs before the plain texts are swapped (a second watch with the same key replaces the first: a module reload)
M.watchers = M.watchers or {}
function M.watch(key, fn)
  if type(key) ~= 'string' then return end
  M.watchers[key] = type(fn) == 'function' and fn or nil
end
local function notify(lang)
  local keys = {}
  for k in pairs(M.watchers) do keys[#keys + 1] = k end
  table.sort(keys)
  for _, k in ipairs(keys) do pcall(M.watchers[k], lang) end
end

function M.set(lang, quiet)
  lang = L.normalize(lang)
  if not lang then return false end
  local changed = lang ~= M.lang
  local before = M.lang
  M.lang = lang
  M.table = lang ~= 'en' and M.tables[lang] or nil
  pcall(g_settings.set, SETTING, lang)
  pcall(syncBossNames)
  local baseChanged = syncBase(lang)
  sendHello()
  if changed then
    -- the modules draw their own texts first; the swap then catches a plain text they took from elsewhere (an item name)
    notify(lang)
    pcall(M.relabel, before, lang)
  end
  if quiet or not (changed or baseChanged) then return true end
  if g_game and g_game.isOnline and g_game.isOnline() then
    reloadOnEnd = true
    if displayInfoBox then
      displayInfoBox(tr('Language'), tr('Language: %s. The open windows and the server messages use it now; a few texts follow at the next login.', M.name(lang)))
    end
  else
    reload()
  end
  return true
end

-- a menu with the languages under `widget` (Options, the login screen and the character list)
function M.showMenu(widget)
  local menu = g_ui.createWidget('PopupMenu')
  if menu.setGameMenu then menu:setGameMenu(g_game and g_game.isOnline and g_game.isOnline() or false) end
  for _, lang in ipairs(L.LANGS) do
    local mark = lang == M.lang and '> ' or '   '
    menu:addOption(mark .. M.name(lang), function() M.set(lang) end)
  end
  local pos = widget and widget.getPosition and widget:getPosition() or g_window.getMousePosition()
  if widget and widget.getHeight then pos = { x = pos.x, y = pos.y + widget:getHeight() } end
  menu:display(pos)
  return menu
end

-- the text of a language button: "Idioma: Português (Brasil)" / "Language: English"
function M.buttonText()
  return tr('Language: %s', M.name(M.lang))
end

function init()
  M.tables['pt-BR'] = L.prepare(ChaosLocaleStrings and ChaosLocaleStrings['pt-BR'])
  M.bossNames = L.prepareBossNames(rawget(_G, 'ChaosBossNames'))
  installHook()
  local ok, saved = pcall(g_settings.getString, SETTING)
  local lang = L.choose(ok and saved ~= '' and saved or nil, systemNames())
  M.set(lang, true)
  connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  -- the base client's locales load after this module: match them once everything is loaded (the base windows of a
  -- first Portuguese run are rebuilt in Portuguese then)
  scheduleEvent(function()
    rewrapPlain()
    if syncBase(M.lang) and not (g_game and g_game.isOnline and g_game.isOnline()) then
      reload()
    end
  end, 100)
end

function terminate()
  disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
end
