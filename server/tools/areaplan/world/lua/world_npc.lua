-- The talk of the NPCs of a generated world (O860, server/tools/world_gen.py; server/README.md "World generator phase 2
-- (O860)"). world_gen.py copies this file to <out>/npc/scripts/chaos_world_npc.lua; each NPC script of the world sets the
-- global WORLD_NPC (its role and words) and runs this file in the NPC's own Lua state. Lua 5.1 / LuaJIT and 5.3.
--
-- Roles (WORLD_NPC.role):
--   temple   the priest of the town: heals a wounded visitor out of a fight, tells of the town
--   shop     a shopkeeper: the trade window is the base library's (the XML's module_shop and shop_buyable)
--   banker   opens the bank window of the service NPCs (service_npcs_run.lua, key "banker"), or tells the balance
--   travel   carries a visitor to the temple of another continent ("yes" after the name; never while in a fight)
--   tproom   the keeper of the teleport room: names every hunt with its level, the quest room and the NPC hall
--   guide    the hall's guide: where the bank, the shops, the travel and the quest are
-- Every answer exists in English and pt-BR; the player's stored language (i18n_core.lua, storage 7101830 = 1 for pt-BR)
-- picks one. ChaosWorldNpc.answer is pure (tests/world_npc_test.lua); the rest is the engine glue.
ChaosWorldNpc = ChaosWorldNpc or {}
local W = ChaosWorldNpc

W.LANG_STORAGE = 7101830

local function has(text, words)
	for _, w in ipairs(words) do
		if text:find(w, 1, true) then
			return true
		end
	end
	return false
end
W.has = has

-- a whole word of the list in the text (for the short words: "no" is not in "know", "sim" not in "simple")
local function word(text, words)
	local padded = " " .. text:gsub("[%p%c]", " ") .. " "
	for _, w in ipairs(words) do
		if padded:find(" " .. w .. " ", 1, true) then
			return true
		end
	end
	return false
end
W.word = word

-- the language of a player: "pt" or "en"
function W.lang(player)
	local ok, v = pcall(function()
		return player:getStorageValue(W.LANG_STORAGE)
	end)
	return (ok and v == 1) and "pt" or "en"
end

-- one text of a {en = ..., pt = ...} pair (a plain string stands for both)
function W.pick(line, lang)
	if type(line) ~= "table" then
		return line
	end
	return line[lang] or line.en
end

-- a text with the names of the campaign's places as the player reads them (O1216): the world keeps them in pt-BR, an
-- English reader gets "Brenmoor Camp" (data/lib/chaos_place_names.lua through i18n_core.lua, O1064)
function W.places(text, lang)
	if lang == "pt" or not (ChaosI18n and ChaosI18n.placeText) then
		return text
	end
	return ChaosI18n.placeText("en", text)
end

-- one of our own lines in the player's language, its places too
function W.line(line, lang)
	return W.places(W.pick(line, lang), lang)
end

-- the text names this place, in pt-BR or in English
local function names(text, name)
	return text:find(name:lower(), 1, true) or text:find(W.places(name, "en"):lower(), 1, true)
end

local YES = {"yes", "sim"}
local NO = {"no", "nao", "não"}
local JOB = {"job", "name", "who", "trabalho", "nome", "quem"}

local function joinNames(list, lang)
	local parts = {}
	for _, x in ipairs(list) do
		parts[#parts + 1] = "{" .. x.name .. "}"
	end
	if #parts == 0 then
		return ""
	end
	if #parts == 1 then
		return parts[1]
	end
	return table.concat(parts, ", ", 1, #parts - 1) .. (lang == "pt" and " e " or " and ") .. parts[#parts]
end

local function fmt(line, lang, ...)
	return string.format(W.pick(line, lang), ...)
end

-- the reply to one line of a player: (text or nil, action or nil). state: the talk state of that player (a table the
-- caller keeps; state.pending is the destination a "yes" confirms). Actions: {kind = "heal"}, {kind = "bank"},
-- {kind = "balance"}, {kind = "travel", to = destination}.
local function answer(npc, text, state, lang)
	text = tostring(text or ""):lower()
	state = state or {}
	lang = lang or "en"
	local role = npc.role
	if role == "travel" and state.pending then
		local dest = state.pending
		if word(text, YES) then
			state.pending = nil
			return fmt({en = "Hold on. The way to %s opens.", pt = "Segure firme. O caminho para %s se abre."}, lang,
				dest.name), {kind = "travel", to = dest}
		elseif word(text, NO) then
			state.pending = nil
			return W.pick({en = "As you wish. The road waits.", pt = "Como quiser. A estrada espera."}, lang), nil
		end
	end
	if word(text, JOB) then
		return W.pick(npc.job, lang), nil
	end
	if role == "temple" then
		if has(text, {"heal", "help", "cura", "curar", "ajuda"}) then
			return nil, {kind = "heal"}
		elseif has(text, {"town", "temple", "city", "cidade", "templo"}) then
			return fmt({en = "This is the temple of %s. Those who fall here wake at this altar.",
				pt = "Este é o templo de %s. Quem cai aqui desperta neste altar."}, lang, npc.continent), nil
		end
	elseif role == "banker" then
		if has(text, {"balance", "saldo"}) then
			return nil, {kind = "balance"}
		elseif has(text, {"open", "bank", "account", "deposit", "withdraw", "abrir", "banco", "conta", "depositar", "sacar"}) then
			return nil, {kind = "bank"}
		end
	elseif role == "travel" then
		for _, dest in ipairs(npc.destinations or {}) do
			if has(text, dest.words or {}) or names(text, dest.name) then
				state.pending = dest
				if (npc.cost or 0) > 0 then
					return fmt({en = "To the temple of {%s} for %d gold coins? Say {yes}.",
						pt = "Para o templo de {%s} por %d moedas de ouro? Diga {sim}."}, lang, dest.name, npc.cost), nil
				end
				return fmt({en = "To the temple of {%s}? Say {yes}.", pt = "Para o templo de {%s}? Diga {sim}."}, lang,
					dest.name), nil
			end
		end
		if has(text, {"travel", "passage", "destination", "viajar", "viagem", "destino"}) then
			if #(npc.destinations or {}) == 0 then
				return W.pick({en = "No road leaves this land.", pt = "Nenhuma estrada sai desta terra."}, lang), nil
			end
			return fmt({en = "I carry you to the temple of %s.", pt = "Eu te levo ao templo de %s."}, lang,
				joinNames(npc.destinations, lang)), nil
		end
	elseif role == "tproom" then
		for _, h in ipairs(npc.hunts or {}) do
			if names(text, h.name) then
				return fmt({en = "%s is for levels %d to %d. Its portal glows on this floor.",
					pt = "%s é para os níveis %d a %d. O portal brilha neste salão."}, lang, h.name, h.level[1], h.level[2]), nil
			end
		end
		if has(text, {"hunt", "portal", "caça", "caca", "cacada"}) then
			local parts = {}
			for _, h in ipairs(npc.hunts or {}) do
				parts[#parts + 1] = string.format("{%s} (%d-%d)", h.name, h.level[1], h.level[2])
			end
			return fmt({en = "Every portal here leads to a hunt: %s. The sewer portal is for the first steps.",
				pt = "Cada portal aqui leva a uma caçada: %s. O portal do esgoto é para os primeiros passos."}, lang,
				table.concat(parts, ", ")), nil
		elseif has(text, {"quest", "missão", "missao", "chest", "baú", "bau"}) and npc.quest then
			return fmt({en = "One portal leads to %s. A chest waits at its end, once for every soul.",
				pt = "Um portal leva a %s. Um baú espera no fim, uma vez para cada alma."}, lang, npc.quest), nil
		elseif has(text, {"hall", "npc", "salão", "salao"}) and npc.hall then
			return fmt({en = "One portal leads to %s, where traders and a guide wait.",
				pt = "Um portal leva a %s, onde comerciantes e um guia esperam."}, lang, npc.hall), nil
		end
	elseif role == "guide" then
		if has(text, {"bank", "gold", "banco", "ouro"}) then
			return W.pick({en = "The banker keeps a desk in the depot of the plaza.",
				pt = "O banqueiro tem uma mesa no depósito da praça."}, lang), nil
		elseif has(text, {"shop", "trade", "potion", "loja", "poção", "pocao"}) then
			return W.pick({en = "The shops stand round the plaza, and my neighbour here sells supplies too.",
				pt = "As lojas ficam em volta da praça, e meu vizinho aqui também vende suprimentos."}, lang), nil
		elseif has(text, {"travel", "continent", "viajar", "continente"}) then
			return W.pick({en = "Only the temples lead off this land: the portals there, or the ferryman by the altar.",
				pt = "Só os templos levam para fora desta terra: os portais de lá, ou o barqueiro junto ao altar."}, lang), nil
		elseif has(text, {"quest", "missão", "missao"}) then
			return W.pick({en = "The teleport room holds a portal to the quest. Bring friends if the way is guarded.",
				pt = "A sala de teleporte tem um portal para a missão. Leve amigos se o caminho for guardado."}, lang), nil
		elseif has(text, {"hunt", "caça", "caca"}) then
			return W.pick({en = "Ask the keeper of the teleport room: he knows every hunt and its level.",
				pt = "Pergunte ao guardião da sala de teleporte: ele conhece cada caçada e seu nível."}, lang), nil
		end
	end
	return nil, nil
end

function W.answer(npc, text, state, lang)
	local said, action = answer(npc, text, state, lang)
	return W.places(said, lang), action
end

-- ------------------------------------------------------------------ the engine glue (only inside an NPC's Lua state)
if not (WORLD_NPC and KeywordHandler and NpcHandler) then
	return
end

local npc = WORLD_NPC
local keywordHandler = KeywordHandler:new()
local npcHandler = NpcHandler:new(keywordHandler)
NpcSystem.parseParameters(npcHandler)
local talk = {}

function onCreatureAppear(cid) npcHandler:onCreatureAppear(cid) end
function onCreatureDisappear(cid)
	talk[cid] = nil
	npcHandler:onCreatureDisappear(cid)
end
-- only the nearest NPC answers a greeting (data/lib/chaos_npc_focus.lua)
if not ChaosNpcFocus then pcall(dofile, "data/lib/chaos_npc_focus.lua") end
function onCreatureSay(cid, type, msg)
	if not ChaosNpcFocus or ChaosNpcFocus.hears(cid, npcHandler, msg) then
		npcHandler:onCreatureSay(cid, type, ChaosI18n and ChaosI18n.npcWords and ChaosI18n.npcWords(msg) or msg)
	end
end
function onThink() npcHandler:onThink() end

if not Chaos then pcall(dofile, "data/scripts/chaos/chaos_constants.lua") end
if not (ChaosI18n and ChaosI18n.placeText) then pcall(dofile, "data/scripts/chaos/i18n_core.lua") end

local function heal(player, lang)
	local okFight, fight = pcall(function()
		return player:isPzLocked()
	end)
	if okFight and fight then
		return W.pick({en = "Not while blood is still on your hands. Come back when the fight is over.",
			pt = "Não com sangue ainda nas mãos. Volte quando a luta acabar."}, lang)
	end
	local missing = player:getMaxHealth() - player:getHealth()
	if missing <= 0 then
		return W.pick({en = "You are whole. Go with the light.", pt = "Você está inteiro. Vá com a luz."}, lang)
	end
	if Chaos and Chaos.heal then
		Chaos.heal(player, missing)
	else
		player:addHealth("healing", missing)
	end
	pcall(function()
		player:getPosition():sendMagicEffect(CONST_ME_MAGIC_BLUE)
	end)
	return W.pick({en = "Your wounds close. Rest a while.", pt = "Suas feridas se fecham. Descanse um pouco."}, lang)
end

local function bank(player, lang, open)
	if open then
		local ok, R = pcall(function()
			if not ChaosServiceNpcsRun then
				dofile("data/scripts/chaos/service_npcs_run.lua")
			end
			return ChaosServiceNpcsRun
		end)
		if ok and R and R.open and R.open(player, "banker") then
			return W.pick({en = "Your account is open.", pt = "Sua conta está aberta."}, lang)
		end
	end
	local okB, balance = pcall(function()
		return player:getBankBalance()
	end)
	return string.format(W.pick({en = "Your account holds %d gold coins.", pt = "Sua conta guarda %d moedas de ouro."}, lang),
		okB and tonumber(balance) or 0)
end

local function travel(player, dest, lang)
	local okFight, fight = pcall(function()
		return player:isPzLocked()
	end)
	if okFight and fight then
		return W.pick({en = "You smell of battle. I carry no one who is still fighting.",
			pt = "Você cheira a batalha. Não levo ninguém que ainda esteja lutando."}, lang)
	end
	local cost = npc.cost or 0
	if cost > 0 and not player:removeMoney(cost) then
		return W.pick({en = "You do not carry enough gold.", pt = "Você não carrega ouro suficiente."}, lang)
	end
	local to = Position(dest.x, dest.y, dest.z)
	player:getPosition():sendMagicEffect(CONST_ME_TELEPORT)
	player:teleportTo(to)
	to:sendMagicEffect(CONST_ME_TELEPORT)
	return nil
end

local function creatureSayCallback(cid, type, msg)
	if not npcHandler:isFocused(cid) then
		return false
	end
	local player = Player(cid)
	if not player then
		return false
	end
	local lang = W.lang(player)
	talk[cid] = talk[cid] or {}
	local text, action = W.answer(npc, msg, talk[cid], lang)
	if action then
		local said
		if action.kind == "heal" then
			said = heal(player, lang)
		elseif action.kind == "bank" or action.kind == "balance" then
			said = bank(player, lang, action.kind == "bank")
		elseif action.kind == "travel" then
			if text then
				npcHandler:say(text, cid)
			end
			said = travel(player, action.to, lang)
			text = nil
		end
		text = text and said and (text .. " " .. said) or text or said
	end
	if text then
		npcHandler:say(text, cid)
		return true
	end
	return false
end

-- the greeting and the farewell in the player's language; chosen again when the talk ends (O1337): the messages are the
-- NPC's, and somebody else may have greeted it since
local function speak(cid)
	local player = cid and Player(cid)
	local lang = player and W.lang(player) or "en"
	if npc.greet then
		npcHandler:setMessage(MESSAGE_GREET, W.line(npc.greet, lang))
	end
	if npc.farewell then
		npcHandler:setMessage(MESSAGE_FAREWELL, W.line(npc.farewell, lang))
		npcHandler:setMessage(MESSAGE_WALKAWAY, W.line(npc.farewell, lang))
	end
	return true
end
npcHandler:setCallback(CALLBACK_GREET, speak)
npcHandler:setCallback(CALLBACK_FAREWELL, speak)
npcHandler:setCallback(CALLBACK_CREATURE_DISAPPEAR, speak)
npcHandler:setCallback(CALLBACK_MESSAGE_DEFAULT, creatureSayCallback)
npcHandler:addModule(FocusModule:new())
