-- Walking shots: the engine part (walkshot_core.lua has the rules, walkshot_config.lua the numbers).
--   ChaosShots.launch(owner, shots, opts) -> true, or nil (off, nothing to fly, over a limit: the caller does without)
--     owner   any key: one fight; ChaosShots.stop(owner) ends all its shots
--     shots   {spec, ...} of ChaosShotCore.new, each with z
--     opts    open(x, y)      the floor the shots may cross
--             targets()       {{id, x, y}, ...}: who can be hit now, asked once a step
--             hit(id, x, y)   somebody was hit: the caller deals the damage
--             alive()         asked before every step and after every hit; false ends the volley
--             stepMs, element (the missile) or missile (an engine id)
--             each            true: every shot may hit the same target (default: once by the whole volley)
--             onStep(n, v)    after every step, onEnd(why) once: "done" or "stopped"
-- One timer a volley: the next step is only asked for while the volley lives, so nothing is left running after a stop,
-- the owner's end or a reload of the scripts.
-- Assumed engine API (TFS 1.4.2): addEvent, stopEvent, Position:sendDistanceEffect.

dofile("data/scripts/chaos/walkshot_core.lua")
ChaosShotConfig = dofile("data/scripts/chaos/walkshot_config.lua")

ChaosShots = ChaosShots or {}
local W = ChaosShots
local S = ChaosShotCore

local function finish(v, why)
	if v.over then
		return
	end
	v.over = true
	if v.event and stopEvent then
		stopEvent(v.event)
	end
	v.event = nil
	W.volleys[v.id] = nil
	if v.opts.onEnd then
		pcall(v.opts.onEnd, why)
	end
end

-- shots in flight: of one owner, of all
function W.count(owner)
	local mine, all = 0, 0
	for _, v in pairs(W.volleys) do
		all = all + #v.shots
		if v.owner == owner then
			mine = mine + #v.shots
		end
	end
	return mine, all
end

local function room(owner)
	local c = ChaosShotConfig
	local mine, all = W.count(owner)
	return math.min(c.maxPerOwner - mine, c.maxShots - all)
end

-- owner = nil: every shot of the server
function W.stop(owner)
	local gone = {}
	for _, v in pairs(W.volleys or {}) do
		if owner == nil or v.owner == owner then
			gone[#gone + 1] = v
		end
	end
	for _, v in ipairs(gone) do
		finish(v, "stopped")
	end
	return #gone
end

-- a reload of the scripts: the shots of the old code end
W.stop(nil)
W.volleys = {}
W.seq = W.seq or 0

local function missileOf(opts)
	local c = ChaosShotConfig
	return opts.missile or _G[c.missile[opts.element or "physical"] or c.fallback] or _G[c.fallback]
end

-- the missiles of one step: each tile of the shot from where it was
local function draw(v, s, x, y)
	if not v.missile then
		return
	end
	local dx, dy = s.x - x, s.y - y
	for _, t in ipairs(s.bar) do
		Position(t.x - dx, t.y - dy, s.z):sendDistanceEffect(Position(t.x, t.y, s.z), v.missile)
	end
end

local function lives(v)
	if v.over then
		return false
	end
	local ok, alive = pcall(v.opts.alive or function() return true end)
	if ok and alive and ChaosShotConfig.enabled then
		return true
	end
	finish(v, "stopped")
	return false
end

local step

local function fly(v)
	v.event = nil
	if not lives(v) then
		return
	end
	local targets = v.opts.targets and v.opts.targets() or {}
	local on = {}
	for _, t in ipairs(targets) do
		local k = t.x .. "," .. t.y
		on[k] = on[k] or {}
		on[k][#on[k] + 1] = t.id
	end
	local function at(x, y)
		return on[x .. "," .. y]
	end
	local flying = {}
	local spare = room(v.owner)
	for _, s in ipairs(v.shots) do
		if s.steps > 0 then
			local hits, pieces = S.strike(s, at)
			for _, id in ipairs(hits) do
				if v.opts.hit then
					pcall(v.opts.hit, id, s.x, s.y)
				end
				if not lives(v) then -- the hit ended the fight
					return
				end
			end
			for _, piece in ipairs(pieces) do
				if spare > 0 then
					spare = spare - 1
					flying[#flying + 1] = piece
				end
			end
		end
		flying[#flying + 1] = s
	end
	v.shots = {}
	for _, s in ipairs(flying) do
		local x, y = s.x, s.y
		if S.advance(s, v.opts.open, targets) then
			draw(v, s, x, y)
			v.shots[#v.shots + 1] = s
		end
	end
	v.n = v.n + 1
	if v.opts.onStep then
		pcall(v.opts.onStep, v.n, v)
	end
	if v.over then
		return
	end
	if #v.shots == 0 then
		finish(v, "done")
		return
	end
	v.event = addEvent(function() step(v) end, v.stepMs)
end

-- an error in a caller's function ends the volley instead of leaving it in the count
step = function(v)
	local ok, err = pcall(fly, v)
	if not ok then
		print("[Chaos walking shots] " .. tostring(err))
		finish(v, "stopped")
	end
end

function W.launch(owner, shots, opts)
	if not ChaosShotConfig.enabled or #shots == 0 or #shots > room(owner) then
		return nil
	end
	W.seq = W.seq + 1
	local v = {id = W.seq, owner = owner, opts = opts, shots = {}, n = 0, stepMs = S.stepMs(opts.stepMs), missile = missileOf(opts)}
	local done = {}
	for i, spec in ipairs(shots) do
		local own = {}
		for k, value in pairs(spec) do
			own[k] = value
		end
		own.done = not opts.each and done or nil
		v.shots[i] = S.new(own)
	end
	W.volleys[v.id] = v
	step(v)
	return true
end
