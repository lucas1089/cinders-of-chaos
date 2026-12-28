-- The edge of the protection zone round every waypoint and teleport (O1256, owner 2026-12-28: "sempre mostre até onde vai a
-- pz perto de cada waypoint/tp"). The client does not know which tiles are a protection zone: game_placemarks asks for the
-- squares round the player on the place marks' opcode (place_marks.lua hands the action `pz` to X.ask) and draws the line.
-- Read from the live map, so it holds on every map, the installed one too. An old client asks nothing and gets nothing.
-- Rules: pz_border_core.lua; numbers: pz_border_config.lua; server/README.md "Edge of the protection zone (O1256)".
-- Assumed engine API (TFS 1.4): Tile(x, y, z), Tile:hasFlag, getGround, getItems, Item:getActionId, TILESTATE_*.
if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
dofile("data/scripts/chaos/pz_border_core.lua")

ChaosPzBorder = ChaosPzBorder or {}
local X = ChaosPzBorder
local K = ChaosPzBorderCore
X.config = dofile("data/scripts/chaos/pz_border_config.lua")
local cfg = X.config

function X.probe(x, y, z)
	local tile = Tile(x, y, z)
	local ground = tile and tile:getGround()
	if not ground then
		return nil
	end
	local pz = tile:hasFlag(TILESTATE_PROTECTIONZONE)
	local open = not tile:hasFlag(TILESTATE_IMMOVABLEBLOCKSOLID or TILESTATE_BLOCKSOLID)
	local anchor = tile:hasFlag(TILESTATE_TELEPORT) or K.isWaypoint(cfg, ground:getActionId())
	if pz and not anchor then
		for _, item in ipairs(tile:getItems() or {}) do
			if K.isWaypoint(cfg, item:getActionId()) then
				anchor = true
				break
			end
		end
	end
	return pz, open, anchor
end

X.reader = K.newReader(cfg, X.probe, os.time)

-- `pz {z, k = [[cx, cy], ...]}` -> `pz {z, k = [[cx, cy, [i, mask, ...]], ...]}`: an empty list too, so it is not asked again
function X.ask(player, data)
	if not cfg.enabled then
		return false
	end
	local pos = player:getPosition()
	local rows = {}
	for _, c in ipairs(K.wanted(cfg, data, pos)) do
		rows[#rows + 1] = {c[1], c[2], X.reader.edges(c[1], c[2], pos.z)}
	end
	if #rows == 0 then
		return false
	end
	return Chaos.send(player, ChaosOpcodes.placeMarks, "pz", {z = pos.z, k = rows})
end
