-- Cinders Forge, cutscenes (O1151): what cutscene_config.lua holds and what the server's own check says. Run from server/.
--   sceneplay.lua read     stdin = the config's text -> {scenes, limits, problems, length}
--   sceneplay.lua frames   the client's own maths (cutscenelogic.lua) on a grid of moments: tools/forge/cutscene_test.js holds the page to it
local J = dofile(arg[0]:gsub("[^/\\]*$", "") .. "jsonout.lua")
if arg[1] == "frames" then
	dofile("../client/overlay/modules/game_cutscenes/cutscenelogic.lua")
	local L, out = CutsceneLogic, {glide = {}, fade = {}, shake = {}, facing = {}}
	for _, g in ipairs({{0, 0, 4, -1, 1200, 1400}, {4, -1, -7, 5, 0, 900}, {2, 2, 2, 2, 50, 0}, {-3, 0, 1, 4, 10, 333}}) do
		for now = 0, 3000, 70 do
			local x, y, done = L.glideAt({fx = g[1], fy = g[2], tx = g[3], ty = g[4], t0 = g[5], ms = g[6]}, now)
			out.glide[#out.glide + 1] = {g, now, {x, y, done}}
		end
	end
	for _, f in ipairs({{0, 1, 0, 1}, {1, 0, 200, 900}, {0.4, 1, 300, 0}}) do
		for now = 0, 1500, 60 do
			out.fade[#out.fade + 1] = {f, now, math.floor(L.fadeAt({from = f[1], to = f[2], t0 = f[3], ms = f[4]}, now) * 1000 + 0.5)}
		end
	end
	for _, s in ipairs({{300, 900, 4}, {0, 500, 12}, {0, 0, 3}}) do
		for now = 0, 1500, 37 do
			out.shake[#out.shake + 1] = {s, now, {L.shakeAt({t0 = s[1], ms = s[2], px = s[3]}, now)}}
		end
	end
	for dx = -2, 2 do
		for dy = -2, 2 do
			out.facing[#out.facing + 1] = {{dx, dy}, L.facing(0, 0, dx, dy, 3)}
		end
	end
	return io.write(J.json(out))
end
dofile("data/scripts/chaos/cutscene_core.lua")
local C = ChaosCutsceneCore
local cfg = assert((loadstring or load)(io.read("*a"), "=cutscene_config.lua"))()
local out = {scenes = cfg.scenes, problems = C.validate(cfg), length = {}, limits = {scenes = cfg.maxScenes, next = cfg.nextIndex, ms = cfg.maxLengthMs,
	steps = cfg.maxSteps, x = cfg.maxOffset.x, y = cfg.maxOffset.y, skip = cfg.skipAfterMs}}
for i, s in ipairs(cfg.scenes) do
	out.length[i] = C.length(s)
end
io.write(J.json(out))
