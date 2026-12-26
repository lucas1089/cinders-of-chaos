-- Cutscenes, the pure part (cutscene.lua is the engine side; tests/cutscene_test.lua). A scene of cutscene_config.lua is
-- checked, measured and written for the wire in the player's language here; the session rules (who may start, when a
-- skip counts, when the server ends it on its own) too. No engine calls. Lua 5.1 / LuaJIT and Lua 5.3.
ChaosCutsceneCore = ChaosCutsceneCore or {}
local C = ChaosCutsceneCore

-- kind -> the fields it carries on the wire (besides t and k)
C.KINDS = {
	bars = {"on"},
	fade = {"to", "ms"},
	text = {"text", "ms"},
	camera = {"dx", "dy", "ms"},
	follow = {},
	actor = {"id", "look", "dx", "dy", "dir"},
	move = {"id", "dx", "dy", "ms"},
	face = {"id", "dir"},
	say = {"id", "text"},
	effect = {"fx", "dx", "dy"},
	clear = {"id"},
	shake = {"ms", "px"}
}
C.LOOK = {"type", "head", "body", "legs", "feet", "addons"}
-- the moments a scene can play at by itself -> what its `of` is
C.WHEN = {login = "nothing", level = "number", zone = "string", act = "string", boss = "string"}

local function int(v)
	v = tonumber(v)
	if not v or v ~= v or v == math.huge or v == -math.huge then
		return nil
	end
	return math.floor(v)
end

local function needsText(k)
	return k == "text" or k == "say"
end

local function hasPos(k)
	return k == "camera" or k == "actor" or k == "move" or k == "effect"
end

-- the problems of one scene (empty: it can play)
function C.checkScene(cfg, s)
	local out = {}
	local function bad(msg)
		out[#out + 1] = tostring(s and s.id or "?") .. ": " .. msg
	end
	if type(s) ~= "table" then
		return {"a scene is not a table"}
	end
	if type(s.id) ~= "string" or not s.id:match("^[%w_]+$") then
		bad("id must be letters, digits and _")
	end
	local idx = int(s.index)
	if not idx or idx < 0 or idx >= (cfg.maxScenes or 30) then
		bad("index must be 0.." .. ((cfg.maxScenes or 30) - 1))
	end
	if idx and cfg.nextIndex and idx >= cfg.nextIndex then
		bad("index must be below nextIndex")
	end
	if s.when ~= nil then
		local want = type(s.when) == "table" and C.WHEN[s.when.on]
		if not want then
			bad("when.on is not a moment")
		elseif want == "nothing" and s.when.of ~= nil or want ~= "nothing" and type(s.when.of) ~= want or s.when.of == "" then
			bad("when.of does not fit " .. s.when.on)
		end
		if not s.once then
			bad("a scene with a moment needs once = true")
		end
	end
	if type(s.steps) ~= "table" or #s.steps == 0 then
		bad("no steps")
		return out
	end
	if #s.steps > (cfg.maxSteps or 80) then
		bad("more than " .. (cfg.maxSteps or 80) .. " steps")
	end
	local actors = {}
	local mx, my = (cfg.maxOffset or {}).x or 7, (cfg.maxOffset or {}).y or 5
	local last = -1
	for i, st in ipairs(s.steps) do
		local where = "step " .. i
		local k = type(st) == "table" and st.k or nil
		if not C.KINDS[k] then
			bad(where .. ": unknown kind " .. tostring(k))
		else
			local t = int(st.t)
			if not t or t < 0 then
				bad(where .. ": t must be a whole number of ms, 0 or more")
			elseif t < last then
				bad(where .. ": steps must be in time order")
			else
				last = t
			end
			if st.ms ~= nil and (not int(st.ms) or int(st.ms) < 0) then
				bad(where .. ": ms must be 0 or more")
			end
			if hasPos(k) then
				local dx, dy = int(st.dx), int(st.dy)
				if not dx or not dy then
					bad(where .. ": dx and dy needed")
				elseif math.abs(dx) > mx or math.abs(dy) > my then
					bad(where .. ": the tile is outside the part of the map the client holds")
				end
			end
			if needsText(k) then
				if type(st.text) ~= "string" or st.text == "" then
					bad(where .. ": English text needed")
				end
				if type(st.pt) ~= "string" or st.pt == "" then
					bad(where .. ": pt-BR text needed")
				end
			end
			if k == "fade" and (tonumber(st.to) or -1) ~= 0 and (tonumber(st.to) or -1) ~= 1 then
				bad(where .. ": fade to 0 or 1")
			end
			if k == "effect" and (not int(st.fx) or int(st.fx) < 1) then
				bad(where .. ": fx must be an effect id")
			end
			if k == "actor" then
				if type(st.id) ~= "string" or st.id == "" then
					bad(where .. ": actor id needed")
				elseif actors[st.id] then
					bad(where .. ": actor " .. st.id .. " already on the scene")
				end
				if type(st.look) ~= "table" or not int(st.look.type) or int(st.look.type) < 1 then
					bad(where .. ": look.type needed")
				end
				if type(st.id) == "string" then
					actors[st.id] = true
				end
			elseif k == "move" or k == "face" or k == "say" then
				if not actors[st.id] then
					bad(where .. ": actor " .. tostring(st.id) .. " is not on the scene")
				end
			elseif k == "clear" then
				if st.id == nil then
					actors = {}
				elseif not actors[st.id] then
					bad(where .. ": actor " .. tostring(st.id) .. " is not on the scene")
				else
					actors[st.id] = nil
				end
			end
			if (k == "face" or k == "actor") and st.dir ~= nil and (not int(st.dir) or int(st.dir) < 0 or int(st.dir) > 3) then
				bad(where .. ": dir must be 0..3")
			end
		end
	end
	if C.length(s) > (cfg.maxLengthMs or 60000) then
		bad("longer than " .. (cfg.maxLengthMs or 60000) .. " ms")
	end
	return out
end

-- every problem of the config (empty: all good)
function C.validate(cfg)
	local out = {}
	if type(cfg) ~= "table" or type(cfg.scenes) ~= "table" then
		return {"no scenes"}
	end
	local ids, idx = {}, {}
	for _, s in ipairs(cfg.scenes) do
		for _, p in ipairs(C.checkScene(cfg, s)) do
			out[#out + 1] = p
		end
		if type(s) == "table" then
			if ids[s.id] then
				out[#out + 1] = tostring(s.id) .. ": id used twice"
			end
			ids[s.id] = true
			if s.index ~= nil and idx[s.index] then
				out[#out + 1] = tostring(s.id) .. ": index " .. tostring(s.index) .. " used twice"
			end
			idx[s.index or -1] = true
		end
	end
	return out
end

function C.find(cfg, id)
	for _, s in ipairs(cfg and cfg.scenes or {}) do
		if s.id == id then
			return s
		end
	end
	return nil
end

-- the scenes of a moment, in the order of the config. A level also gives the scenes of the levels jumped over (from `was`)
function C.at(cfg, on, of, was)
	local out = {}
	for _, s in ipairs(cfg and cfg.scenes or {}) do
		local w = s.when
		if w and w.on == on then
			local hit = w.of == of
			if on == "level" then
				hit = w.of <= of and w.of > (was or of - 1)
			elseif on == "boss" then
				hit = tostring(w.of):lower() == tostring(of):lower()
			end
			if hit then
				out[#out + 1] = s
			end
		end
	end
	return out
end

-- the ms the scene lasts: the end of its last step
function C.length(s)
	local n = 0
	for _, st in ipairs(type(s) == "table" and s.steps or {}) do
		local e = (int(st.t) or 0) + math.max(0, int(st.ms) or 0)
		if e > n then
			n = e
		end
	end
	return n
end

-- what the client gets: the steps with the texts of the language (lang "pt-BR" or "en")
function C.wire(s, lang)
	local pt = lang == "pt-BR"
	local steps = {}
	for _, st in ipairs(s.steps) do
		local w = {t = int(st.t) or 0, k = st.k}
		for _, f in ipairs(C.KINDS[st.k] or {}) do
			if f == "text" then
				w.text = pt and st.pt or st.text
			elseif f == "look" then
				local l = {}
				for _, lf in ipairs(C.LOOK) do
					l[lf] = int(st.look and st.look[lf])
				end
				w.look = l
			elseif f == "on" then
				w.on = st.on and 1 or 0
			elseif f == "id" then
				w.id = st.id
			else
				w[f] = int(st[f])
			end
		end
		steps[#steps + 1] = w
	end
	return {id = s.id, len = C.length(s), skip = s.skip and 1 or 0, steps = steps}
end

-- the seen bits (storage +0)
function C.seen(mask, index)
	mask = math.max(0, int(mask) or 0)
	local bit = 2 ^ index
	return math.floor(mask / bit) % 2 == 1
end

function C.markSeen(mask, index)
	mask = math.max(0, int(mask) or 0)
	if C.seen(mask, index) then
		return mask
	end
	return mask + 2 ^ index
end

-- may the scene start? st = {busy, fight, seenMask, force}; ok, reason ("off", "unknown", "busy", "fight", "seen")
function C.canStart(cfg, s, st)
	if not cfg.enabled then
		return false, "off"
	end
	if not s or #C.checkScene(cfg, s) > 0 then
		return false, "unknown"
	end
	st = st or {}
	if st.busy then
		return false, "busy"
	end
	if st.fight and not st.force then
		return false, "fight"
	end
	if s.once and not st.force and C.seen(st.seenMask, s.index) then
		return false, "seen"
	end
	return true
end

-- a session of the server: when it ends whatever the client says
function C.session(cfg, s, now)
	return {id = s.id, index = s.index, started = now, ends = now + C.length(s) + (cfg.graceMs or 3000),
		skip = s.skip and true or false}
end

function C.expired(sess, now)
	return sess ~= nil and now >= sess.ends
end

function C.skipCounts(cfg, sess, now)
	return sess ~= nil and sess.skip and now - sess.started >= (cfg.skipAfterMs or 1500)
end

-- a client "done" counts once the scene could have ended (no early end by a forged message)
function C.doneCounts(sess, now, len)
	return sess ~= nil and now - sess.started >= (len or 0) - 500
end
