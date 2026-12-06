-- Container tidy (O889), the pure part of the server side: container_tidy.lua answers the client's question which bags of
-- an open container are empty (the client sees inside a bag only once it is open). The tidy itself is the client's
-- (game_containertidy): it stacks and nests by ordinary item moves, the same packets as a drag with the mouse, so the
-- engine checks every move as it checks a player's own; nothing is created, removed or moved by a script.
-- tests/container_tidy_test.lua. No engine calls. Lua 5.1 / LuaJIT and Lua 5.3.
--   client -> server  peek {cid}
--   server -> client  bags {cid, e = [absolute slot index of each empty container],
--                           k = [[slot, free slots] of each container that holds only empty containers]}
ChaosContainerTidyCore = ChaosContainerTidyCore or {}
local K = ChaosContainerTidyCore

K.MAX_SLOTS = 400 -- a container larger than this is not walked

-- the container id of a peek (the client's window id, 0-15), or nil
function K.parsePeek(data)
	if type(data) ~= "table" then
		return nil
	end
	local cid = tonumber(data.cid)
	if not cid or cid ~= math.floor(cid) or cid < 0 or cid > 15 then
		return nil
	end
	return cid
end

-- entries = {{index, container = bool, size = items inside}}: the indexes of the empty containers, in order
function K.emptyIndexes(entries)
	local out = {}
	for _, e in ipairs(entries or {}) do
		if type(e) == "table" and e.container and tonumber(e.size) == 0 and tonumber(e.index) then
			out[#out + 1] = e.index
		end
	end
	table.sort(out)
	return out
end

-- the bags that hold only empty bags (a bag the tidy already nested into) and their free slots: the client nests the
-- other empty bags into the first one with room. entries as above plus onlyBags = bool, cap = capacity.
-- -> {{index, free}} in order
function K.keepers(entries)
	local out = {}
	for _, e in ipairs(entries or {}) do
		local size, cap = tonumber(e.size), tonumber(e.cap)
		if type(e) == "table" and e.container and e.onlyBags and size and size > 0 and cap and tonumber(e.index) then
			out[#out + 1] = {e.index, math.max(0, cap - size)}
		end
	end
	table.sort(out, function(a, b) return a[1] < b[1] end)
	return out
end

return K
