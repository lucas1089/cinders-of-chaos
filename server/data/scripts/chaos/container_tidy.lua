-- Container tidy (O889, client game_containertidy; server/README.md "Container tidy (O889)"): which bags of one of the
-- player's open containers are empty. Read only: nothing is moved here (the client moves the items with ordinary item
-- moves, checked by the engine like a drag). Pure part: container_tidy_core.lua.
-- Assumed engine API (TFS 1.4): Player:getContainerById, Container:getSize / getItem / getCapacity, Item:isContainer.
if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
dofile("data/scripts/chaos/container_tidy_core.lua")

ChaosContainerTidy = ChaosContainerTidy or {}
local X = ChaosContainerTidy
local K = ChaosContainerTidyCore
local OPCODE = ChaosOpcodes.containerTidy or 162

function X.peek(player, cid)
	local c = player.getContainerById and player:getContainerById(cid)
	if not c then
		return nil
	end
	local size = math.min(c:getSize(), K.MAX_SLOTS)
	local entries = {}
	for i = 0, size - 1 do
		local it = c:getItem(i)
		if it and it:isContainer() then
			local inside = it:getSize()
			local onlyBags = inside > 0 and inside <= K.MAX_SLOTS
			if onlyBags then
				for j = 0, inside - 1 do
					local sub = it:getItem(j)
					if not (sub and sub:isContainer() and sub:getSize() == 0) then
						onlyBags = false
						break
					end
				end
			end
			local cap = it.getCapacity and it:getCapacity() or inside
			entries[#entries + 1] = {index = i, container = true, size = inside, onlyBags = onlyBags, cap = cap}
		end
	end
	return {cid = cid, e = K.emptyIndexes(entries), k = K.keepers(entries)}
end

local ext = CreatureEvent("ChaosContainerTidyExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local msg = Chaos.decode(buffer)
	if not msg or msg.action ~= "peek" then
		return
	end
	if Chaos.limited and Chaos.limited(player, "tidy.peek", 250) then
		return
	end
	local cid = K.parsePeek(msg.data)
	if not cid then
		return
	end
	local ok, res = pcall(X.peek, player, cid)
	if ok and res then
		Chaos.send(player, OPCODE, "bags", res)
	elseif not ok then
		print("[container_tidy] " .. tostring(res))
	end
end
ext:type("extendedopcode")
ext:register()

local login = CreatureEvent("ChaosContainerTidyLogin")
function login.onLogin(player)
	player:registerEvent("ChaosContainerTidyExtended")
	return true
end
login:type("login")
login:register()
