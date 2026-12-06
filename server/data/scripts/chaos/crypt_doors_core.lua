-- Crypt doors pure logic (no engine calls): the pairs of the crypt kit doors (O886, client pair 105) read from
-- data/lib/chaos_crypt_kit_ids.lua, and what a use does: a closed door opens, an open door closes only when nothing stands
-- or lies in its way. Used by crypt_doors.lua and tested by server/tests/crypt_doors_test.lua. Lua 5.1 / LuaJIT and Lua 5.3.
-- server/README.md "Crypt kit (O886)".

ChaosCryptDoorsCore = ChaosCryptDoorsCore or {}
local K = ChaosCryptDoorsCore

-- {server id = {other = server id of the other state, open = bool}} of every door of the ids table
function K.pairs(ids)
	local out = {}
	for _, it in pairs(ids.items) do
		if it.group == "door" and it.door then
			out[it.id] = {other = it.door, open = it.open and true or false}
		end
	end
	return out
end

-- the ids the action listens to, sorted
function K.idList(doors)
	local list = {}
	for id in pairs(doors) do
		list[#list + 1] = id
	end
	table.sort(list)
	return list
end

-- what a use of the item does: "open" / "close" with the id it turns into, or "blocked" (an open door with something in
-- the doorway: a creature or an item other than the door itself), or nil for an id that is no crypt door.
-- blocked: true when the doorway holds a creature or an item.
function K.use(doors, id, blocked)
	local d = doors[id]
	if not d then
		return nil
	end
	if not d.open then
		return "open", d.other
	end
	if blocked then
		return "blocked", id
	end
	return "close", d.other
end

return K
