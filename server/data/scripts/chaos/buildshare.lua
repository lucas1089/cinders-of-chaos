-- buildshare.lua: export / import a passive tree build as a short code (ROADMAP 18). Format and import rules in
-- buildshare_core.lua; the server decides everything, the client only shows what it gets.
--
-- Import rules (also in server/README.md "Build sharing"):
--   * same class line (base class: Warrior, Ranger, Mystic, Thief lines); keystone variants follow the importer's class
--   * every node known, connected to the start through the build's own nodes, keystones only if the class has them
--   * more nodes than the character owns points: the first N nodes in path order are applied (nodes it already has
--     first), the rest is listed in the preview as left out
--   * the build only adds to the current tree: free. It takes nodes (or Paragon points) back: the full reset price of
--     respec.lua for that part (tree / Paragon), the same as the Reset buttons, including the free cases
--   * the Paragon part is applied when the code has one and the track is unlocked
--
-- Protocol (opcode 65, through ChaosPassiveTree.extraActions in passivetree.lua):
--   client -> server  buildExport                  -> buildCode {code, nodes, paragon} (format version 3: with the masteries)
--                     buildExport {full = true}    -> buildCode {code, nodes, paragon, full = true, gear = [{slot, id}]}
--                                                     (the client's full build code, O391: worn gear, server ids)
--                     buildPreview {code}          -> buildPreview {code, nodes, current, wanted, applied, skipped, added,
--                                                     removed, treeReset, paragon, paragonChange, paragonReset, cost,
--                                                     free, points, notes, change, masteries = [{id, choice}]} or
--                                                     buildError {message}
--                     buildApply {code, cost}      -> applied (sendNodes, sendPoints, paragonState, respecInfo) and
--                                                     buildApplied {message}, or buildError {message}; cost is the price
--                                                     the preview showed: a higher price now is refused
-- Chat: !build export | !build import <code> (preview) | !build confirm | !build cancel

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
if not ChaosBuildShare then
	dofile("data/scripts/chaos/buildshare_core.lua")
end

local B = ChaosBuildShare
local OPCODE = ChaosOpcodes.passivetree
local PENDING_SECONDS = 300

ChaosPassiveTree = ChaosPassiveTree or {}
ChaosPassiveTree.extraActions = ChaosPassiveTree.extraActions or {}

B.pending = B.pending or {} -- player id -> {code, cost, time} of a chat preview

local function className(index)
	local name = B.lineName(index)
	return name and (name .. " line class") or "character without a class"
end

-- the code's class byte: the player's class line (base class of Chaos.classes, e.g. Juggernaut -> "warrior")
local function classOf(player)
	local vocation = player:getVocation()
	local base = vocation and ChaosClasses and ChaosClasses.baseOf and ChaosClasses.baseOf(vocation:getId())
	for name, id in pairs((Chaos.classes and Chaos.classes.ids) or {}) do
		if id == base then
			return B.lineIndex(name)
		end
	end
	return 0
end

local function activeRow(T, player)
	return T.loadPresets(player:getGuid())[1]
end

local function context(T, player)
	local active = activeRow(T, player)
	local ctx = {
		classId = classOf(player), className = className, current = active and active.nodes or {},
		currentMasteries = active and T.core.cleanMasteries(T.getTree(), active.nodes, active.masteries) or {},
		points = T.totalPoints(player),
		keystoneKey = ChaosPassiveTree.vocationKey and ChaosPassiveTree.vocationKey(player) or nil,
		classKey = ChaosPassiveTree.classKey and ChaosPassiveTree.classKey(player) or nil
	}
	local P = ChaosParagon
	if P and P.defs then
		local max = {}
		for key, def in pairs(P.defs) do
			max[key] = def.maxPoints
		end
		-- the build codes carry the category part only: the masteries (O146) stay as they are, and their ranks come off the
		-- points a code can use
		local current, mastery = {}, 0
		if P.split then
			current, mastery = P.split(P.allocation(player)), P.masterySpent(P.allocation(player))
		else
			for key, n in pairs(P.allocation(player)) do
				current[key] = n
			end
		end
		local owned = P.pointsOf and P.pointsOf(player) or P.totalPoints(player:getLevel())
		ctx.paragon = {unlocked = P.unlocked(player:getLevel()), total = math.max(0, owned - mastery), current = current,
			max = max}
	end
	return ctx
end

function B.exportCode(player)
	local T = ChaosPassiveTree.internal
	local active = activeRow(T, player)
	local build = {classId = classOf(player), nodes = active and active.nodes or {},
		masteries = active and T.core.cleanMasteries(T.getTree(), active.nodes, active.masteries) or nil}
	if ChaosParagon and ChaosParagon.allocation then
		local alloc = ChaosParagon.allocation(player)
		if ChaosParagon.split then
			alloc = ChaosParagon.split(alloc) -- the masteries are not part of a code
		end
		if ChaosParagon.spent(alloc) > 0 then
			build.paragon = alloc
		end
	end
	-- the jewels set in the allocated sockets (O949, tree_jewels.lua): a version 7 code; none keeps version 6
	if ChaosTreeJewels and ChaosTreeJewels.map and active and ChaosTreeJewels.config.enabled then
		local held = {}
		for _, id in ipairs(active.nodes) do
			held[id] = true
		end
		local jewels, any = {}, false
		for node, index in pairs(ChaosTreeJewels.map(player)) do
			if held[node] then
				jewels[node], any = index, true
			end
		end
		build.jewels = any and jewels or nil
	end
	return B.encode(build), build
end

-- preview data, or nil + error text
function B.preview(player, code)
	local T = ChaosPassiveTree.internal
	local build, err = B.decode(B.extract(code) or code)
	if not build then
		return nil, err
	end
	local ctx = context(T, player)
	local plan
	plan, err = B.plan(T.getTree(), build, ctx)
	if not plan then
		return nil, err
	end
	local R = ChaosRespec
	local cost = 0
	if plan.treeReset then
		cost = cost + (R and R.fullCost(player, "tree") or player:getLevel() * Chaos.passive.resetCostPerLevel)
	end
	if plan.paragonReset then
		cost = cost + (R and R.fullCost(player, "paragon") or player:getLevel() * Chaos.passive.resetCostPerLevel)
	end
	return {
		code = B.encode(build), nodes = plan.nodes, current = ctx.current, wanted = plan.wanted, applied = plan.applied,
		skipped = plan.skipped, added = plan.added, removed = plan.removed, treeReset = plan.treeReset,
		paragon = plan.paragon, paragonChange = plan.paragonChange or false, paragonReset = plan.paragonReset or false,
		cost = cost, free = (plan.treeReset or plan.paragonReset) and R and R.freeText(player) or nil, points = ctx.points,
		notes = plan.notes, change = plan.treeChange or plan.paragonChange or false,
		className = className(build.classId), masteries = T.core.toList(plan.masteries)
	}, nil, plan
end

-- player: the language of the lines (nil: English); the notes of the plan are English reasons
local function summary(p, player)
	local lines = {Chaos.t(player, "Build for a %s: %d nodes, %d applied (%d new, %d taken back).", p.className, p.wanted,
		p.applied, p.added, p.removed)}
	if p.paragon and p.paragonChange then
		lines[#lines + 1] = Chaos.t(player, "The Paragon allocation changes too.")
	end
	for _, note in ipairs(p.notes) do
		lines[#lines + 1] = Chaos.tx(player, note)
	end
	if not p.change then
		lines[#lines + 1] = Chaos.t(player, "You already have this build: nothing would change.")
	elseif p.cost > 0 then
		lines[#lines + 1] = Chaos.t(player, "It takes points back, so it costs the full reset price: %s gold coins.",
			ChaosRespecCore and ChaosRespecCore.formatGold(p.cost) or tostring(p.cost))
	elseif p.free then
		lines[#lines + 1] = Chaos.t(player, "It takes points back; the reset is free (%s).", Chaos.tx(player, p.free))
	else
		lines[#lines + 1] = Chaos.t(player, "It only adds nodes: free.")
	end
	return table.concat(lines, "\n")
end
B.summary = summary

-- apply; returns true, message or nil, error
function B.apply(player, code, seenCost)
	local T = ChaosPassiveTree.internal
	local p, err, plan = B.preview(player, code)
	if not p then
		return nil, err
	end
	if not p.change then
		return nil, Chaos.t(player, "You already have this build: nothing changed.")
	end
	if seenCost and p.cost > seenCost then
		return nil, Chaos.t(player, "The price changed since the preview. Preview the build again.")
	end
	-- the same checks as a normal save (known ids, connected, points owned)
	local ids, invalid = T.validateNodes(player, plan.nodes)
	if not ids then
		return nil, Chaos.tx(player, invalid)
	end
	local R = ChaosRespec
	if p.cost > 0 and not (R and R.pay(player, p.cost) or (not R and Chaos.pay(player, p.cost))) then
		return nil, Chaos.t(player, "You need %s gold coins (carried or in the bank) to take points back for this build.",
			ChaosRespecCore and ChaosRespecCore.formatGold(p.cost) or tostring(p.cost))
	end
	if (p.treeReset or p.paragonReset) and R then
		R.useFree(player)
	end
	local guid = player:getGuid()
	if plan.treeChange then
		local active = activeRow(T, player)
		T.savePreset(guid, active and active.preset or 1, active and active.name or "Preset 1", ids, plan.masteries)
	end
	local P = ChaosParagon
	if plan.paragon and plan.paragonChange and P then
		local merged = {}
		for key, n in pairs(plan.paragon) do
			merged[key] = n
		end
		if P.split then
			for key, n in pairs(select(2, P.split(P.allocation(player)))) do -- the masteries stay
				merged[key] = n
			end
		end
		P.save(guid, merged)
		P.cache[player:getId()] = merged
	end
	ChaosPassiveTree.apply(player)
	T.sendNodes(player)
	T.sendPoints(player)
	if P and P.sendState then
		P.sendState(player)
	end
	if R then
		R.sendInfo(player)
	end
	local text = Chaos.t(player, "Build imported: %d nodes allocated%s.", #ids,
		p.cost > 0 and Chaos.t(player, " for %s gold coins", ChaosRespecCore.formatGold(p.cost)) or "")
	if p.skipped > 0 then
		text = text .. Chaos.t(player, " %d nodes were left out (not enough points).", p.skipped)
	end
	return true, text
end

-- ------------------------------------------------------------------------------------------------ opcode
local actions = ChaosPassiveTree.extraActions

local function sendError(player, text)
	Chaos.send(player, OPCODE, "buildError", {message = Chaos.tx(player, text)})
end

actions.buildExport = function(player, data)
	local code, build = B.exportCode(player)
	local reply = {code = code, nodes = build.nodes, paragon = build.paragon}
	if type(data) == "table" and data.full == true then
		-- the client's full build code (O391): it adds the class, level and spells it knows; the server ids of the
		-- worn gear only the server has
		reply.full = true
		reply.gear = B.cardGear(function(slot)
			local item = player:getSlotItem(slot)
			return item and item:getId() or nil
		end)
	end
	Chaos.send(player, OPCODE, "buildCode", reply)
	return true
end

actions.buildPreview = function(player, data)
	local code = type(data) == "table" and data.code or data
	local p, err = B.preview(player, type(code) == "string" and code or "")
	if not p then
		sendError(player, err)
	else
		p.summary = summary(p, player)
		Chaos.send(player, OPCODE, "buildPreview", p)
	end
	return true
end

actions.buildApply = function(player, data)
	if type(data) ~= "table" or type(data.code) ~= "string" then
		sendError(player, Chaos.t(player, "Malformed request."))
		return true
	end
	local ok, text = B.apply(player, data.code, Chaos.toInt(data.cost, 0))
	if ok then
		Chaos.send(player, OPCODE, "buildApplied", {message = text})
		player:sendTextMessage(MESSAGE_EVENT_ADVANCE, text)
	else
		sendError(player, text)
	end
	return true
end

-- ------------------------------------------------------------------------------------------------ chat

local logout = CreatureEvent("ChaosBuildShareLogout")
function logout.onLogout(player)
	B.pending[player:getId()] = nil
	return true
end
logout:register()

local login = CreatureEvent("ChaosBuildShareLogin")
function login.onLogin(player)
	player:registerEvent("ChaosBuildShareLogout")
	return true
end
login:register()
