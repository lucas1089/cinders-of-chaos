-- The tales on the campaign world (O1119): lays the rows of tales_campaign_config.lua over the tales of tales_config.lua.
-- No engine calls; read by tales_config.lua (the running map), tools/gen_wiki_data.lua (the campaign without a map) and
-- tests/tales_campaign_test.lua. Lua 5.1 / LuaJIT and 5.3.
local M = {}

-- the monsters of the hunts: {[lower name] = true}
function M.present(zones)
	local out = {}
	for _, z in ipairs(zones or {}) do
		for _, n in ipairs(z.monsters) do
			out[n:lower()] = true
		end
	end
	return out
end

-- the first monster of the steps that has no hunt on this map, or nil. A kill of one is a boss, which no hunt lists
local function missing(steps, counts, present)
	for i, s in pairs(steps or {}) do
		local count = s.count or counts and counts[i] and counts[i].count or 0
		for _, n in ipairs(count > 1 and s.monsters or {}) do
			if not present[n:lower()] then
				return n
			end
		end
	end
	return nil
end

-- the words that place an NPC: "Ask Cantor Velith in Bellwatch about the tale", "Pergunte ao Cantor Velith, em Bellwatch, sobre"
local function moveNpc(step, where)
	step.text = {
		en = step.text.en:gsub("(" .. step.npc .. ") in [%w ]- about the tale", "%1 in " .. where.en .. " about the tale"),
		pt = step.text.pt:gsub("(" .. step.npc .. "), n?[eo]m? [^,]+,",
			"%1, " .. (where.pt:find("^qualquer") and "em " or "no ") .. where.pt .. ",")
	}
end

local function set(to, from, keys)
	for _, k in ipairs(keys) do
		if from[k] ~= nil then
			to[k] = from[k]
		end
	end
end

-- cfg: tales_config.lua's table, changed in place. rows: tales_campaign_config.lua's. zones: the hunts of the running map
-- ({name, low, high, monsters}), or nil for "the campaign as written" (the wiki). english: {[zone name] = its English name}
-- -> the keys left on their old story, each with the monster that has no hunt: {{key, monster}}
function M.apply(cfg, rows, zones, english)
	local left, present = {}, zones and M.present(zones)
	for k, v in pairs(rows.story or {}) do
		cfg.story[k] = v
	end
	for _, t in ipairs(cfg.tales) do
		for _, s in ipairs(t.steps) do
			if s.kind == "talk" and rows.npcs[s.npc] then
				moveNpc(s, rows.npcs[s.npc])
			end
		end
		local row = rows.tales[t.key]
		local gone = row and present and missing(row.steps, t.steps, present)
		if gone then
			left[#left + 1] = {t.key, gone}
		elseif row then
			set(t, row, {"name", "story", "outro"})
			for i, s in pairs(row.steps or {}) do
				set(t.steps[i], s, {"monsters", "text", "reply"})
			end
			for _, s in ipairs(t.steps) do
				if s.kind == "elite" and not zones then
					s.text = {en = "Defeat " .. s.name .. " at the marked spot in " .. (english[row.zone] or row.zone),
						pt = "Derrote " .. s.name .. " no ponto marcado em " .. row.zone}
				end
			end
		end
	end
	for _, t in ipairs(rows.high) do
		local gone = present and missing(t.steps, nil, present)
		if gone then
			left[#left + 1] = {t.key, gone}
		else
			cfg.tales[#cfg.tales + 1] = t
		end
	end
	return left
end

return M
