-- Pure logic of the villain voice lines (O876; villain_lines.lua, villain_lines_config.lua; tests/villain_lines_test.lua). No engine calls.
-- Lua 5.1 / LuaJIT and Lua 5.3.
--   V.lang(l)                         -> "pt" for pt-BR / pt, else "en"
--   V.line(cfg, bossKey, event, lang) -> the text of an event (spawn, uber, p75, p50, p25, death, timeout) or nil
--   V.crossed(cfg, said, pct)         -> list of the phase events newly crossed at `pct` percent health (highest first); marks them in `said`
--   V.majority(langs)                 -> the language most of `langs` speaks ("en" on a tie)
ChaosVillainLinesCore = ChaosVillainLinesCore or {}
local V = ChaosVillainLinesCore

function V.lang(l)
	if l == "pt-BR" or l == "pt" or l == "pt_BR" then
		return "pt"
	end
	return "en"
end

function V.line(cfg, bossKey, event, lang)
	local b = cfg and cfg.bosses and cfg.bosses[bossKey]
	local pair = b and b[event]
	if type(pair) ~= "table" then
		return nil
	end
	return V.lang(lang) == "pt" and (pair[2] or pair[1]) or pair[1]
end

function V.crossed(cfg, said, pct)
	local out = {}
	pct = tonumber(pct) or 100
	for _, p in ipairs(cfg.phases or {}) do
		local key = "p" .. p
		if pct <= p and not said[key] then
			said[key] = true
			out[#out + 1] = key
		end
	end
	return out
end

function V.majority(langs)
	local pt, en = 0, 0
	for _, l in ipairs(langs or {}) do
		if V.lang(l) == "pt" then pt = pt + 1 else en = en + 1 end
	end
	return pt > en and "pt" or "en"
end

return V
