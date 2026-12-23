-- NPCs made in the Forge (O1082, tools/forge "Montar NPC"): who they are, where they stand and what they say. Plain data, no engine
-- calls. The rules and the conversation: forge_npcs_core.lua; the startup: forge_npcs.lua; the talk: data/npc/scripts/forge_npc.lua;
-- the greeting, the farewell, the look and the shop stand in data/npc/<name>.xml. server/README.md "Forge NPCs (O1082)".
--
-- One row a NPC:
--   key       the NPC's own word (a-z, 0-9, _), also the name of data/npc/scripts/forge_<key>.lua
--   name      as in data/npc/<name>.xml
--   place     {x, y, z} the tile, or {town = id} beside that town's temple; map = "name": only on that map (config.lua mapName)
--   nodes     the conversation, a tree: {words = {...}, say = "...", nodes = {...}}. A word is a whole word or phrase of the player's line, English
--             and pt-BR side by side; the answers below a node are heard first, then the ones on top. say is English, pt-BR in
--             i18n_strings.lua; {word} makes a word the player can click
--   of a node: level = the lowest level; gold, items = {{id, count}, ...} what the answer costs (stackable items only);
--             refuse = said when the level or the cost is missing; does = what happens after the cost is paid:
--             {act = "travel", x, y, z} | {act = "heal"} | {act = "give", items = {{id, count}, ...}} | {act = "window", window = key}
--             (window: a key of service_npcs_config.lua npcs with a window)
return {
	enabled = true,
	delayMs = 4500, -- after the other startup NPCs
	offsets = {{-6, -4}, {6, -4}, {-6, 4}, {6, 4}, {-8, 0}, {8, 0}, {0, -7}, {0, 7}}, -- beside a temple
	npcs = {
	}
}
