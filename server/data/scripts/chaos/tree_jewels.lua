-- Tree jewels (O949): engine glue. Rules: tree_jewels_core.lua; numbers: tree_jewels_config.lua; client: the socket
-- menu of the passive tree window (game_passivetree treejewels.lua, extended opcode ChaosOpcodes.treeJewels = 187).
-- server/README.md "Tree jewels (O949)".
--
-- The sockets live in player storages (cfg.storage: seven sockets a key, four bits each), so they follow the character
-- like its other storages and need no table. The bonuses join the tree's own in passivetree.lua getBonuses
-- (ChaosTreeJewels.addBonuses), under the same caps. The drops ride loot.lua step 3e (ChaosTreeJewels.lootDrop), the
-- boss kills counted by the chase pity rule (chase_pity_core.lua) in storage +0.
--
-- Protocol (JSON {action, data}):
--   client -> server  open | set {node, id} | take {node}
--   server -> client  state {sockets = [{n, i}], active = [node], own = [{i, c}], max, kinds = [{key, name, stats =
--                     [{stat = value} per grade]}], grades = [name], first, looks = [client id per index]}
--                     result {ok, text}
-- Lua 5.1 / LuaJIT and 5.3.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
if not ChaosChasePityCore then
	dofile("data/scripts/chaos/chase_pity_core.lua")
end
dofile("data/scripts/chaos/tree_jewels_core.lua")

local K = ChaosTreeJewelsCore
local P = ChaosChasePityCore
local cfg = dofile("data/scripts/chaos/tree_jewels_config.lua")
local OPCODE = ChaosOpcodes.treeJewels or cfg.opcode
local ST = cfg.storage
local M = cfg.messages

ChaosTreeJewels = ChaosTreeJewels or {}
local X = ChaosTreeJewels
X.config = cfg
X.random = X.random or function()
	return math.random()
end

local socketList
local function sockets()
	if not socketList then
		local tree = ChaosPassiveTree and ChaosPassiveTree.internal and ChaosPassiveTree.internal.getTree()
		socketList = K.sockets(tree)
	end
	return socketList
end
X.sockets = sockets

local function storage(player, off)
	return math.max(0, tonumber(player:getStorageValue(ST.base + off)) or 0)
end

local function bump(player, off)
	player:setStorageValue(ST.base + off, storage(player, off) + 1)
end

function X.map(player)
	local values = {}
	for k = 1, ST.socketKeys do
		values[k] = storage(player, ST.sockets + k - 1)
	end
	return K.unpack(cfg, values, sockets())
end

local function saveMap(player, map)
	local values = K.pack(cfg, map, sockets())
	for k = 1, ST.socketKeys do
		player:setStorageValue(ST.base + ST.sockets + k - 1, values[k])
	end
end

-- the active preset's allocated nodes (passivetree.lua)
local function allocated(player)
	local I = ChaosPassiveTree and ChaosPassiveTree.internal
	if not I then
		return {}
	end
	local rows = I.loadPresets(player:getGuid())
	return rows[1] and rows[1].nodes or {}
end

-- passivetree.lua getBonuses: the jewels that count, added to the tree's bonuses
function X.addBonuses(player, bonuses, nodes)
	if not cfg.enabled then
		return bonuses
	end
	return K.addBonuses(cfg, X.map(player), nodes or allocated(player), bonuses)
end

local function send(player, action, data)
	Chaos.send(player, OPCODE, action, data or {})
end

local function result(player, ok, text, ...)
	text = Chaos.t(player, text, ...)
	send(player, "result", {ok = ok and true or false, text = text})
	player:sendTextMessage(ok and (MESSAGE_EVENT_ADVANCE or MESSAGE_INFO_DESCR) or (MESSAGE_STATUS_SMALL or MESSAGE_INFO_DESCR),
		text)
	return ok
end

local function clientId(id)
	local ok, c = pcall(function() return ItemType(id):getClientId() end)
	return ok and tonumber(c) or 0
end

local function jewelName(player, id)
	local kind, grade = K.parse(cfg, id)
	if not kind then
		return "?"
	end
	return Chaos.t(player, cfg.grades[grade].name) .. " " .. Chaos.t(player, cfg.kinds[kind].name)
end

function X.state(player)
	local map = X.map(player)
	local list = {}
	for _, node in ipairs(sockets()) do
		if map[node] then
			list[#list + 1] = {n = node, i = map[node]}
		end
	end
	local active = {}
	for _, e in ipairs(K.active(cfg, map, allocated(player))) do
		active[#active + 1] = e.node
	end
	local own, looks = {}, {}
	for i = 1, K.count(cfg) do
		local id = K.idOfIndex(cfg, i)
		local ok, c = pcall(function() return player:getItemCount(id) end)
		c = ok and tonumber(c) or 0
		if c > 0 then
			own[#own + 1] = {i = i, c = c}
		end
		looks[i] = clientId(id)
	end
	local kinds = {}
	for k, kind in ipairs(cfg.kinds) do
		kinds[k] = {key = kind.key, name = Chaos.t(player, kind.name), stats = kind.stats}
	end
	local grades = {}
	for g, grade in ipairs(cfg.grades) do
		grades[g] = Chaos.t(player, grade.name)
	end
	return {sockets = list, active = active, own = own, max = cfg.maxActive, kinds = kinds, grades = grades,
		first = cfg.firstItem, looks = looks}
end

function X.send(player)
	send(player, "state", X.state(player))
end

local function refresh(player)
	if ChaosPassiveTree and ChaosPassiveTree.apply then
		ChaosPassiveTree.apply(player)
	end
	Chaos.saveCharacter(player)
	X.send(player)
end

function X.set(player, node, id)
	local map = X.map(player)
	local nodes = allocated(player)
	local ok0, have = pcall(function() return player:getItemCount(id) >= 1 end)
	local ok, why = K.setCheck(cfg, map, sockets(), nodes, node, id, ok0 and have)
	if not ok then
		if why == K.reasons.noJewel then
			return result(player, false, M.noJewel, jewelName(player, id))
		end
		return result(player, false, M[why] or M.noSocket)
	end
	local okRm, removed = pcall(function() return player:removeItem(id, 1) end)
	if not okRm or not removed then
		return result(player, false, M.noJewel, jewelName(player, id))
	end
	map[node] = K.index(cfg, id)
	saveMap(player, map)
	bump(player, ST.set)
	result(player, true, M.set, jewelName(player, id))
	local counts = false
	for _, e in ipairs(K.active(cfg, map, nodes)) do
		counts = counts or e.node == node
	end
	if not counts then
		player:sendTextMessage(MESSAGE_STATUS_SMALL or MESSAGE_INFO_DESCR, Chaos.t(player, M.over, cfg.maxActive))
	end
	refresh(player)
	return true
end

function X.take(player, node)
	local map = X.map(player)
	local ok, why = K.takeCheck(cfg, map, sockets(), node)
	if not ok then
		return result(player, false, M[why] or M.noSocket)
	end
	local id = K.idOfIndex(cfg, map[node])
	local okAdd, item = pcall(function() return player:addItem(id, 1) end)
	if not okAdd or not item then
		return result(player, false, M.bag)
	end
	map[node] = nil
	saveMap(player, map)
	result(player, true, M.taken, jewelName(player, id))
	refresh(player)
	return true
end

-- is the jewel installed on this server (its items.otb node from tools/install_tree_jewels.py)? A missing node (its
-- stock look absent: install step looticons2 not run) never drops. Cached per id.
X.installedCache = X.installedCache or {}
function X.installed(id)
	local hit = X.installedCache[id]
	if hit == nil then
		local ok, it = pcall(ItemType, id)
		hit = ok and it ~= nil and it:getId() ~= 0
		X.installedCache[id] = hit
	end
	return hit
end

-- loot.lua step 3e: a jewel into the corpse of the loot owner's kill; boss kills count in the pity
function X.lootDrop(corpse, owner, tier, level, itemFind)
	if not cfg.enabled or not owner or (tonumber(level) or 0) < cfg.drop.minLevel then
		return {}
	end
	local boss = tier == "boss"
	local misses = boss and storage(owner, ST.misses) or 0
	local forced = boss and P.forced(cfg.pity, misses)
	local id = K.roll(cfg, tier, level, itemFind, X.random, forced)
	if id and not X.installed(id) then
		id = nil
	end
	if boss then
		owner:setStorageValue(ST.base + ST.misses, P.nextMisses(cfg.pity, misses, id ~= nil))
	end
	if not id then
		return {}
	end
	local ok, item = pcall(function() return corpse:addItem(id, 1) end)
	if not ok or not item then
		return {}
	end
	bump(owner, ST.found)
	return {K.name(cfg, id)}
end

-- ---------------------------------------------------------------- protocol, login
local ext = CreatureEvent("ChaosTreeJewelsExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local m = Chaos.decode(buffer)
	if not m then
		return
	end
	if Chaos.limited and Chaos.limited(player, "treejewels." .. tostring(m.action), 300) then
		return
	end
	if not cfg.enabled then
		return result(player, false, M.disabled)
	end
	local d = type(m.data) == "table" and m.data or {}
	local ok, err = pcall(function()
		local node = Chaos.toInt and Chaos.toInt(d.node, 0, 99999) or tonumber(d.node)
		local id = Chaos.toInt and Chaos.toInt(d.id, 0, 99999) or tonumber(d.id)
		if m.action == "open" then
			X.send(player)
		elseif m.action == "set" then
			X.set(player, node, id)
		elseif m.action == "take" then
			X.take(player, node)
		end
	end)
	if not ok then
		print("[ChaosTreeJewels] " .. tostring(err))
	end
end
ext:type("extendedopcode")
ext:register()

local login = CreatureEvent("ChaosTreeJewelsLogin")
function login.onLogin(player)
	player:registerEvent("ChaosTreeJewelsExtended")
	return true
end
login:type("login")
login:register()
