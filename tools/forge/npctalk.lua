-- npctalk.lua: a talk with an NPC of the Forge (core/npcmaker_store.py, O1082) on a small NPC library. The answers come from the game's own
-- files: data/npc/scripts/forge_npc.lua, forge_npcs_core.lua and i18n_core.lua; nothing of the talk is copied here. Run from server/:
--   lua ../tools/forge/npctalk.lua SPEC.lua   SPEC.lua returns {npc, params (the XML's), pt = {[en] = pt}, windows, who = {lang, level, gold,
--                                             items = {[id] = count}, fight}, lines = {...}}: one JSON text {faults, talk, who}
-- As a library (server/tests/forge_npcs_test.lua): dofile gives talk(spec) -> result. Plain Lua 5.1 / LuaJIT / 5.3.

local function talk(spec)
	local out, who = {}, spec.who or {}
	who.items = who.items or {}
	who.gold = who.gold or 0
	local function add(kind, a, b)
		out[#out + 1] = {kind = kind, text = a, more = b}
	end

	local realDofile, saved = dofile, {}
	local function set(name, v)
		saved[#saved + 1] = {name, rawget(_G, name)}
		rawset(_G, name, v)
	end

	-- the engine's names the scripts read
	for i, n in ipairs({"CALLBACK_MESSAGE_DEFAULT", "CALLBACK_GREET", "CALLBACK_FAREWELL", "CALLBACK_CREATURE_DISAPPEAR", "CALLBACK_ONTRADEREQUEST",
			"MESSAGE_GREET", "MESSAGE_FAREWELL", "MESSAGE_WALKAWAY", "MESSAGE_SENDTRADE", "CONST_ME_POFF", "CONST_ME_TELEPORT", "CONDITION_INFIGHT"}) do
		set(n, i)
	end

	local player = {}
	function player.getId() return 1 end
	function player.getName() return who.name or "Aelin" end
	function player.getLevel() return who.level or 100 end
	function player.getMaxHealth() return 1000 end
	function player.getStorageValue(_, key) return ChaosI18n and key == ChaosI18n.STORAGE and who.lang == "pt-BR" and 1 or -1 end
	function player.getItemCount(_, id) return who.items[id] or 0 end
	function player.removeItem(_, id, n)
		if (who.items[id] or 0) < n or who.stuck == id then return false end
		who.items[id] = who.items[id] - n
		add("took", id, n)
		return true
	end
	function player.addItem(_, id, n) who.items[id] = (who.items[id] or 0) + n add("gave", id, n) end
	function player.isPzLocked() return who.fight == true end
	function player.hasCondition() return who.fight == true end
	function player.getPosition() return {sendMagicEffect = function() end} end
	function player.teleportTo(_, p) add("travel", p.x .. "," .. p.y .. "," .. p.z) return true end
	function player.sendExtendedOpcode(_, op) add("window", op) end
	set("Player", function() return player end)
	set("Position", function(x, y, z) return {x = x, y = y, z = z, sendMagicEffect = function() end} end)
	set("ItemType", function(id) return {isStackable = function() return not (spec.single and spec.single[id]) end} end)
	set("ChaosNpcFocus", {hears = function() return true end})
	set("Chaos", {
		heal = function() add("heal") end,
		totalMoney = function() return who.gold end,
		pay = function(_, n)
			if who.gold < n or who.broke then return false end
			who.gold = who.gold - n
			add("paid", n)
			return true
		end
	})
	set("ChaosOpcodes", setmetatable({}, {__index = function(_, k) return k end}))
	set("ChaosI18n", nil)

	-- the NPC library, as far as a talk needs it
	local handler, shop = {calls = {}, messages = {}, focused = false}, false
	set("KeywordHandler", {new = function() return {} end})
	set("FocusModule", {new = function() return {} end})
	set("NpcHandler", {new = function() return handler end})
	function handler:setCallback(k, f) self.calls[k] = f end
	function handler:getCallback(k) return self.calls[k] end
	function handler:setMessage(k, t) self.messages[k] = t end
	function handler:getMessage(k) return self.messages[k] end
	function handler:addModule() end
	function handler:isFocused() return self.focused end
	function handler:say(t) add("npc", t) end
	function handler:line(k) add("npc", (tostring(self.messages[k] or ""):gsub("|PLAYERNAME|", player.getName()))) end
	function handler:onCreatureSay(cid, kind, msg)
		local w = ChaosForgeNpcsCore.flat(msg)
		if w == " hi " or w == " hello " or w == " oi " then
			if not self.focused and self.calls[CALLBACK_GREET](cid) then
				self.focused = true
				self:line(MESSAGE_GREET)
			end
		elseif not self.focused then
			return
		elseif w == " bye " or w == " farewell " or w == " tchau " then
			self.calls[CALLBACK_FAREWELL](cid)
			self.focused = false
			self:line(MESSAGE_FAREWELL)
		elseif w == " trade " and shop then
			add("shop")
		elseif not self.calls[CALLBACK_MESSAGE_DEFAULT](cid, kind, msg) then
			add("silent")
		end
	end
	set("NpcSystem", {parseParameters = function()
		local p = spec.params or {}
		handler.messages = {[MESSAGE_GREET] = p.message_greet, [MESSAGE_FAREWELL] = p.message_farewell, [MESSAGE_WALKAWAY] = p.message_walkaway}
		shop = p.module_shop == "1"
	end})
	set("dofile", function(path)
		if path == "data/scripts/chaos/forge_npcs_config.lua" then
			return {npcs = {spec.npc}}
		end
		local got = realDofile(path)
		if path:find("i18n_core", 1, true) then -- the words that are not in the file yet
			local pt = ChaosI18n.strings["pt-BR"]
			for en, t in pairs(spec.pt or {}) do pt[en] = t end
		end
		return got
	end)
	for _, n in ipairs({"onCreatureAppear", "onCreatureDisappear", "onCreatureSay", "onThink"}) do set(n, nil) end
	set("FORGE_NPC", spec.npc.key)

	local ok, err = pcall(function()
		dofile("data/npc/scripts/forge_npc.lua")
		for _, line in ipairs(spec.lines or {}) do
			add("player", line)
			onCreatureSay(1, 0, line)
		end
	end)
	local faults = ok and ChaosForgeNpcsCore.faults(spec.npc, spec.windows) or {}
	for i = #saved, 1, -1 do rawset(_G, saved[i][1], saved[i][2]) end
	if not ok then
		return {error = tostring(err)}
	end
	return {faults = faults, talk = out, who = who}
end

if not (arg and arg[0] and arg[0]:find("npctalk", 1, true)) then
	return talk
end

local function text(v)
	return '"' .. tostring(v):gsub('[%c"\\]', function(c) return string.format("\\u%04x", c:byte()) end) .. '"'
end
local got = talk(assert(loadfile(arg[1]))())
if got.error then
	print('{"error":' .. text(got.error) .. "}")
	return
end
local faults, rows, items = {}, {}, {}
for i, f in ipairs(got.faults) do faults[i] = "[" .. text(f[1]) .. "," .. text(f[2]) .. "," .. text(f[3]) .. "]" end
for i, r in ipairs(got.talk) do
	rows[i] = "{\"kind\":" .. text(r.kind) .. (r.text and ",\"text\":" .. text(r.text) or "") .. (r.more and ",\"more\":" .. text(r.more) or "") .. "}"
end
for id, n in pairs(got.who.items) do items[#items + 1] = text(id) .. ":" .. n end
table.sort(items)
print(string.format('{"faults":[%s],"talk":[%s],"gold":%d,"items":{%s}}', table.concat(faults, ","), table.concat(rows, ","), got.who.gold,
	table.concat(items, ",")))
