-- The tales in the quest tracker (O1251, owner 2026-12-28: "as side quests não estão aparecendo no feed"): the pure rules, tested
-- by tests/tales_tracker_test.lua. Engine side tales_tracker.lua; the tales are tales_core.lua's. server/README.md "Side
-- quests in the quest tracker".
if not ChaosTalesCore then
	dofile("data/scripts/chaos/tales_core.lua")
end
ChaosTalesTrackerCore = ChaosTalesTrackerCore or {}
local K = ChaosTalesTrackerCore
local M = ChaosTalesCore

-- a kill step ends with its monsters in brackets: the line in the tracker is short, its tooltip has the whole text
function K.short(text)
	local s = tostring(text or ""):gsub("%s*%b()%s*$", "")
	return s ~= "" and s or tostring(text or "")
end

-- the tracker rows of a character: one per tale in progress, in the order of the config, else the next chapter of the
-- story when it can be taken now (the one the map marks too, M.questGoals). stateOf(t), countOf(t): the stored values.
-- {key, title, hint, progress, target, state = "open", where?}
K.MAX = 12 -- rows sent; the client shows a few and counts the rest
function K.rows(stateOf, countOf, level, lang)
	local out = {}
	if M.cfg().enabled == false then
		return out
	end
	lang = M.lang(nil, lang) -- "pt-BR" and "pt" are one language to the tales
	for _, t in ipairs(M.tales()) do
		local state = M.state(t, stateOf(t))
		local step = state >= 1 and state <= #t.steps and t.steps[state] or nil
		if step and #out < K.MAX then
			local text, name = M.t(step.text, lang), M.t(t.name, lang)
			local target = step.kind == "kill" and math.max(1, math.floor(tonumber(step.count) or 1)) or 1
			local row = {key = t.key, title = K.short(text), hint = name .. ": " .. text,
				progress = step.kind == "kill" and math.min(target, M.count(countOf(t))) or 0, target = target, state = "open"}
			if M.PLACED[step.kind] and type(step.pos) == "table" then
				row.where = {k = "pos", pos = {x = step.pos.x, y = step.pos.y, z = step.pos.z}, label = name}
			end
			out[#out + 1] = row
		end
	end
	if #out == 0 and M.cfg().npc then
		local offer = M.storyOffer(stateOf, level)
		if offer then
			local text = M.t(offer.name, lang) .. ": " .. M.t(M.cfg().ui.storyTake, lang)
			out[1] = {key = offer.key, title = text, hint = text, progress = 0, target = 1, state = "open"}
		end
	end
	return out
end

-- what the player sees of the rows as one string: the same string, nothing to send again
function K.sig(rows, lang)
	local parts = {tostring(lang or "")}
	for _, r in ipairs(rows or {}) do
		parts[#parts + 1] = string.format("%s:%d/%d:%s", r.key, r.progress, r.target, r.hint)
	end
	return table.concat(parts, ";")
end

return K
