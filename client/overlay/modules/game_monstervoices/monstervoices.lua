-- game_monstervoices: monster voice lines in pt-BR for a pt-BR client (ROADMAP 147; client/MANIFEST.md
-- "Monster voices in pt-BR (ROADMAP 147)").
-- The engine says a monster's voice in English to everyone near it; a per-listener line would need an engine patch.
-- The client shows monster speech in Lua: the class method Chat.onTalk of the base game_console writes the chat line
-- and puts the text over the monster. This module wraps that method (as client_chaos_streamer does) and, when
-- ChaosLocale.lang is pt-BR, swaps the text of a MonsterSay / MonsterYell message for its line in voices_data.lua
-- (monstervoices_core.lua). English clients, players, NPCs and lines without an entry are untouched.
-- Global (not sandboxed): ChaosMonsterVoices.init(), .terminate(), .translate(mode, text).

ChaosMonsterVoices = ChaosMonsterVoices or {}
local M = ChaosMonsterVoices
local V = MonsterVoicesCore

local HOOK_TRIES = 60        -- the console's Chat class is looked for every 500 ms if it is not there at init
local index = nil
local hooks = nil            -- { class, talk, ourTalk }
local hookEvent, hookTries = nil, 0

local function buildIndex()
  if index then return index end
  local L = rawget(_G, 'ChaosLocaleCore')
  index = V.build(rawget(_G, 'ChaosMonsterVoicesData') or {}, L and L.toCp1252 or nil)
  return index
end

local function lang()
  local loc = rawget(_G, 'ChaosLocale')
  return loc and loc.lang or 'en'
end

function M.translate(mode, text)
  return V.translate(buildIndex(), lang(), mode, text, rawget(_G, 'MessageModes'))
end

local function consoleChat()
  local console = modules and modules.game_console
  local chat = console and rawget(console, 'Chat')
  if type(chat) == 'table' and type(chat.onTalk) == 'function' then return chat end
  return nil
end

local function hook()
  if hooks then return true end
  local chat = consoleChat()
  if not chat then return false end
  local h = { class = chat, talk = chat.onTalk }
  h.ourTalk = function(self, name, level, mode, text, ...)
    local ok, out = pcall(M.translate, mode, text)
    if ok and type(out) == 'string' then text = out end
    return h.talk(self, name, level, mode, text, ...)
  end
  chat.onTalk = h.ourTalk
  hooks = h
  return true
end

local function unhook()
  local h = hooks
  if not h then return end
  if h.class.onTalk == h.ourTalk then h.class.onTalk = h.talk end
  hooks = nil
end

local function tryHook()
  hookEvent = nil
  if hook() then return end
  hookTries = hookTries + 1
  if hookTries < HOOK_TRIES and scheduleEvent then hookEvent = scheduleEvent(tryHook, 500) end
end

function M.init()
  hookTries = 0
  tryHook()
end

function M.terminate()
  if hookEvent and removeEvent then removeEvent(hookEvent) end
  hookEvent = nil
  unhook()
  index = nil
end

function M.hooked() return hooks ~= nil end
