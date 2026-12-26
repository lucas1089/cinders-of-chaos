-- TEST ONLY: never shipped. It is not under server/data, so install_all.py never copies it. The Forge puts it into its own throwaway
-- copy of the server (tools/forge/play/) as data/scripts/zz_forge_play.lua, with forge_play_core.lua beside it.
-- Every half second it takes data/forge_play.in (one JSON request a line, written by the Forge) and answers in data/forge_play.out.
-- Only the character "Forja Teste" is ever moved, changed or given anything. A request for the character waits for its login.
-- API (TFS 1.4.2): GlobalEvent onThink, CreatureEvent onLogin, Game.loadMap, Game.createMonster, Game.reload, json.

dofile("data/forge_play_core.lua")
local K = ForgePlayCore
ForgePlay = ForgePlay or {waiting = {}, made = {}}
local S = ForgePlay

local function answer(id, ok, text, more)
	local row = more or {}
	row.id, row.ok, row.text = id, ok and true or false, text
	local f = io.open(K.OUT, "a")
	if f then
		f:write(json.encode(row), "\n")
		f:close()
	end
end

local function hero()
	return Player(K.CHARACTER)
end

local function standable(p)
	local tile = Tile(Position(p.x, p.y, p.z))
	if not tile or not tile:getGround() then
		return false
	end
	return not tile:hasFlag(TILESTATE_BLOCKSOLID) and not tile:hasFlag(TILESTATE_FLOORCHANGE) and not tile:hasFlag(TILESTATE_TELEPORT)
		and (tile:getCreatureCount() or 0) == 0
end

local function land(player, pos, most)
	for _, p in ipairs(K.rings(pos, most or 12)) do
		if standable(p) then
			local at = Position(p.x, p.y, p.z)
			player:teleportTo(at)
			at:sendMagicEffect(CONST_ME_TELEPORT)
			return p
		end
	end
	return nil
end

local RELOAD = {monsters = RELOAD_TYPE_MONSTERS, npcs = RELOAD_TYPE_NPCS, items = RELOAD_TYPE_ITEMS, spells = RELOAD_TYPE_SPELLS}

local ACT = {}

function ACT.info(_, player)
	local p = player and player:getPosition()
	return true, player and "online" or "offline", {online = player ~= nil, x = p and p.x, y = p and p.y, z = p and p.z,
		level = player and player:getLevel(), vocation = player and player:getVocation():getName(), waiting = #S.waiting}
end

function ACT.reload(a)
	Game.reload(RELOAD[a.what])
	return true, "recarregado: " .. a.what
end

function ACT.empty(a)
	for _, p in ipairs(K.samples(a.pos, a.w, a.h, 8)) do
		if Tile(Position(p.x, p.y, p.z)) then
			return false, ("ocupado em %d, %d, %d"):format(p.x, p.y, p.z)
		end
	end
	return true, "livre"
end

function ACT.map(a)
	local ok = Game.loadMap("data/world/" .. a.file)
	return ok ~= false, ok ~= false and "mapa carregado" or "o servidor recusou o mapa"
end

local function make(n, p)
	local m = Game.createMonster(n, Position(p.x, p.y, p.z), true, true)
	if m then
		S.made[#S.made + 1] = m:getId()
	end
	return m
end

function ACT.spawns(a)
	local n, bad = 0, {}
	for _, s in ipairs(a.list) do
		if MonsterType(s.name) then
			n = n + (make(s.name, s.pos) and 1 or 0)
		else
			bad[s.name] = true
		end
	end
	local names = {}
	for k in pairs(bad) do
		names[#names + 1] = k
	end
	table.sort(names)
	return true, n .. " monstros", {made = n, unknown = names}
end

-- the mechanisms of the piece join the ones the server has; every piece is laid in its own place, with fresh marks for its chests
function ACT.mechs(a)
	local X, R = ChaosMapMechs, ChaosMapMechsCore
	if not X or not X.onUse or not R then
		return false, "este servidor não tem os mecanismos de mapa"
	end
	local new = R.index({id = "forge", maps = {{id = "forge", slot = X.config.storage.maps - 1, level = a.level, mechs = a.list}}}, "forge")
	if X.idx then
		for _, k in ipairs({"use", "step"}) do
			for at, m in pairs(new[k]) do
				X.idx[k][at] = m
			end
		end
		for _, w in ipairs(new.walls) do
			X.idx.walls[#X.idx.walls + 1] = w
		end
		X.idx.count = X.idx.count + new.count
	else
		X.idx = new
	end
	X.setup()
	return true, new.count .. " mecanismos"
end

function ACT.npcs(a)
	local n, bad = 0, {}
	for i, s in ipairs(a.list) do
		if Game.createNpc(s.name, Position(s.pos.x, s.pos.y, s.pos.z), true, true) then
			n = n + 1
		else
			bad[#bad + 1] = i
		end
	end
	return true, n .. " NPCs", {bad = bad}
end

function ACT.go(a, player)
	local p = land(player, a.pos)
	if not p then
		return false, ("não há piso livre perto de %d, %d, %d"):format(a.pos.x, a.pos.y, a.pos.z)
	end
	return true, ("em %d, %d, %d"):format(p.x, p.y, p.z), p
end

function ACT.npc(a, player)
	local npc = Npc(a.name)
	if not npc then
		return false, "este mundo não tem um NPC com esse nome"
	end
	local p = npc:getPosition()
	return ACT.go({pos = {x = p.x, y = p.y + 1, z = p.z}}, player)
end

function ACT.class(a, player)
	local voc = Vocation(a.vocation)
	if not voc then
		return false, "classe desconhecida"
	end
	if player:getVocation():getId() ~= a.vocation then
		player:setVocation(a.vocation)
	end
	-- down to 1 first: health, mana and capacity are then the new class's from the first level on
	player:removeExperience(player:getExperience(), false)
	player:addExperience(Game.getExperienceForLevel(a.level) - player:getExperience(), false)
	local magic = player:getBaseMagicLevel()
	if a.magic > magic then
		local mana = 0
		for l = magic, a.magic - 1 do
			mana = mana + voc:getRequiredManaSpent(l + 1)
		end
		player:addManaSpent(mana)
	end
	ACT.heal(nil, player)
	return true, ("%s, nível %d, nível mágico %d"):format(voc:getName(), player:getLevel(), player:getBaseMagicLevel())
end

function ACT.monster(a, player)
	if not MonsterType(a.name) then
		return false, "o servidor não conhece este monstro"
	end
	local at, n = player:getPosition(), 0
	at:getNextPosition(player:getDirection(), 2)
	local spots = K.rings({x = at.x, y = at.y, z = at.z}, 6)
	for _, p in ipairs(spots) do
		if n >= a.count then
			break
		end
		if standable(p) and make(a.name, p) then
			n = n + 1
		end
	end
	return n > 0, n .. " x " .. a.name
end

function ACT.clear()
	local n = 0
	for _, id in ipairs(S.made) do
		local m = Monster(id)
		if m then
			m:remove()
			n = n + 1
		end
	end
	S.made = {}
	return true, n .. " monstros tirados"
end

function ACT.item(a, player)
	local it = ItemType(a.item)
	if not it or it:getId() == 0 then
		return false, "o servidor não conhece este item"
	end
	local n = 0
	if it:isStackable() then
		n = player:addItem(a.item, a.count) and a.count or 0
	else
		for _ = 1, math.min(a.count, 20) do
			n = n + (player:addItem(a.item, 1) and 1 or 0)
		end
	end
	return n > 0, n > 0 and (n .. " x " .. it:getName()) or "sem espaço ou capacidade"
end

function ACT.spell(a, player)
	player:learnSpell(a.name)
	return player:hasLearnedSpell(a.name), a.name
end

function ACT.kit(_, player)
	if not ChaosTestKit or not ChaosTestKit.give then
		return false, "este servidor não tem o kit de teste"
	end
	ChaosTestKit.give(player)
	return true, "equipamento e poções da classe"
end

function ACT.heal(_, player)
	player:addHealth(player:getMaxHealth())
	player:addMana(player:getMaxMana())
	return true, "vida e mana cheias"
end

function ACT.immortal(a)
	S.immortal = a.on
	return true, a.on and "vida sempre cheia" or "vida como no jogo"
end

function ACT.storage(a, player)
	player:setStorageValue(a.key, a.value)
	return true, a.key .. " = " .. a.value
end

function ACT.bots(a)
	if not ForgeBots then
		return false, "este servidor não tem os robôs"
	end
	return ForgeBots.start(a)
end

function ACT.botsays(a)
	if not ForgeBots then
		return false, "este servidor não tem os robôs"
	end
	return true, "robôs", {state = ForgeBots.state(a.full)}
end

function ACT.bothear(a)
	return ForgeBots and ForgeBots.hear(a.list) or false, "ouvido"
end

function ACT.botstop()
	if not ForgeBots then
		return true, "parado"
	end
	return ForgeBots.stop()
end

local function run(r, player)
	local ok, good, text, more = pcall(ACT[r.kind], r.args, player)
	if not ok then
		return answer(r.id, false, tostring(good))
	end
	answer(r.id, good, text, more)
end

local function take()
	local f = io.open(K.IN, "r")
	if not f then
		return {}
	end
	local text = f:read("*a")
	f:close()
	if not os.remove(K.IN) then
		return {}
	end
	local out = {}
	for line in text:gmatch("[^\r\n]+") do
		local ok, row = pcall(json.decode, line)
		local r, why = K.request(ok and row or nil)
		if r then
			out[#out + 1] = r
		else
			answer(type(row) == "table" and tostring(row.id or "") or "", false, why)
		end
	end
	return out
end

function S.tick()
	local player = hero()
	if player and S.ready == player:getId() then
		local due = S.waiting
		S.waiting = {}
		for _, r in ipairs(due) do
			run(r, hero())
		end
		if S.immortal then
			ACT.heal(nil, player)
		end
	end
	for _, r in ipairs(take()) do
		if not r.waits then
			run(r, player)
		elseif player and S.ready == player:getId() then
			run(r, player)
		elseif #S.waiting < K.MAX_WAITING then
			S.waiting[#S.waiting + 1] = r
			answer(r.id, true, "esperando o personagem entrar", {waiting = true})
		else
			answer(r.id, false, "há pedidos demais esperando o personagem")
		end
	end
end

local login = CreatureEvent("ForgePlayLogin")
function login.onLogin(player)
	if player:getName() == K.CHARACTER then
		local id = player:getId()
		-- the kit, the welcome and the class of a first login are given first
		addEvent(function()
			if Player(id) then
				S.ready = id
			end
		end, 1500)
	end
	return true
end
login:register()

local tick = GlobalEvent("ForgePlayTick")
function tick.onThink()
	S.tick()
	return true
end
tick:interval(500)
tick:register()

local up = GlobalEvent("ForgePlayStartup")
function up.onStartup()
	os.remove(K.IN)
	S.waiting = {}
	return true
end
up:register()
print("[ForgePlay] ready")
