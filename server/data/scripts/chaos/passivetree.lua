-- game_passivetree (extended opcode 65)
--
-- Client contract (client/overlay/modules/game_passivetree/passivetree.lua). The client sends
-- through sendExtendedJSONOpcode as {"action":..., "data":...}:
--   client -> server  requestPoints                      -> server sendPoints
--                     requestNodesUnlocked               -> server sendNodes
--                     sendNodes  {nodes:[ids], preset:N} -> saved (no reply on success)
--                     resetPreset N                      -> priced by respec.lua (respec_config.lua), then sendNodes + sendPoints
--                     respec.lua / buildshare.lua add refundNode, respecInfo, buildExport, buildPreview, buildApply
--                     refund                             -> resync (sendPoints + sendNodes)
--   server -> client  {"action":"sendPoints","data":<free points number>}
--                     {"action":"bossPoints","data":{got, total, label, bosses}} after every sendPoints (bosspoints.lua)
--                     {"action":"treeBudget","data":{total, cap, over}} after every sendPoints (O899: the tree's points,
--                     the cap of the tree budget, the points past it that are Paragon points)
--                     {"action":"sendNodes","data":{"preset":N,"presetsTable":[{"name":".."}],"nodes":[ids],"vocation":"knight"}}
--                     {"action":"sendMessage","data":{"title":"..","message":".."}}
--   Planner and mastery nodes (rules in passivetree_core.lua, numbers in passivetree_config.lua), same opcode:
--   client -> server  planApply {nodes:[ids to add], masteries:[{id, choice}]}  -> the whole plan checked like a save
--                                                       (validatePlan) and saved at once, or nothing; then planResult
--                     masteryChoose {id, choice}         -> the effect of a saved mastery changes for the single-node
--                                                       refund price (respec.lua); then planResult
--   server -> client  {"action":"planResult","data":{"ok":bool,"message":".."}} (sendNodes + sendPoints after a change)
--                     sendNodes also carries "masteries":[{"id":n,"choice":c}] (the active preset's chosen effects)
--   Paragon track (paragon.lua, ChaosParagon.actions), same opcode:
--   client -> server  paragonRequest                     -> server paragonState
--                     paragonApply {alloc:{stat:n}}      -> absolute allocation, validated; saved, applied, paragonState
--                     paragonReset                       -> costs level*250 gold, then paragonState
--   server -> client  {"action":"paragonState","data":{unlocked, level, startLevel, total, spent, free, resetCost, categories}}
--
-- Tree topology comes from passivetree_data.lua (generated from the client's nodes.lua).
-- The server validates every save: known ids, no duplicates, every node connected to the root
-- (node 1) through other allocated nodes, and #nodes <= points the player owns, and at most keystoneMax keystones
-- (O447, passivetree_config.lua; validateNodes ends with it, so the plan, the build code and the Auto build obey it too;
-- sendNodes carries keystoneMax; a login refunds a tree over the cap for free, refundOverCap).
--
-- The node bonuses are applied by passivetree_effects.lua through ChaosPassiveTree.listeners
-- (called after each save, reset and at login with the summed customStats). You can also read
-- ChaosPassiveTree.getBonuses(player) or register per-stat appliers in ChaosPassiveTree.appliers.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
if not ChaosPassiveTreeConfig then
	dofile("data/scripts/chaos/passivetree_config.lua")
end
if not ChaosPassiveTreeCore then
	dofile("data/scripts/chaos/passivetree_core.lua")
end
local Core = ChaosPassiveTreeCore
local planCfg = ChaosPassiveTreeConfig

local OPCODE = ChaosOpcodes.passivetree
local cfg = Chaos.passive
local T = Chaos.tables.passiveTree

ChaosPassiveTree = ChaosPassiveTree or {}
ChaosPassiveTree.appliers = ChaosPassiveTree.appliers or {} -- [statName] = function(player, totalValue)

local treeData -- loaded on first use

local function getTree()
	if not treeData then
		treeData = Chaos.load("passivetree_data.lua")
	end
	return treeData
end

local function sendMessageBox(player, title, message)
	-- the title stays English; the message is a refusal of the core or a formatted line
	Chaos.send(player, OPCODE, "sendMessage", {title = title, message = Chaos.tx(player, message)})
end

-- the parts of a character's tree budget (O899, passivetree_core.lua budget): the level points by the bands of
-- Chaos.passive, the quest / GM points (passiveExtraPoints), +1 per major boss killed once (bosspoints.lua: kept
-- through every reset, refund and build code), minus the free points exchanged for Paragon points (paragon.lua
-- paragonConvert; O146), for good. Returns tree (at most Chaos.passive.cap), overflow (the points past the cap: Paragon
-- points, paragon.lua pointsOf), raw (before the cap), converted.
local function budget(player, level)
	local extra = player:getStorageValue(Chaos.storage.passiveExtraPoints)
	local bosses = ChaosBossPoints and ChaosBossPoints.count and ChaosBossPoints.count(player) or 0
	local converted = Chaos.storage.paragonConverted and math.max(0, player:getStorageValue(Chaos.storage.paragonConverted)) or 0
	local tree, overflow, raw = Core.budget(level or player:getLevel(), math.max(0, extra), bosses, converted, cfg)
	return tree, overflow, raw, converted
end

local function totalPoints(player)
	return (budget(player))
end

-- preset rows: {{preset=1,name="..",nodes={ids},masteries={[id]=choice}}, ...} ordered by preset
-- (the nodes text is "ids" or "ids|id:choice,..." : passivetree_core.lua parseAlloc)
local function loadPresets(guid)
	local rows = Chaos.select(
		"SELECT `preset`, `name`, `nodes` FROM `" .. T .. "` WHERE `player_id` = " .. guid .. " ORDER BY `preset`",
		{{"preset", "n"}, {"name", "s"}, {"nodes", "s"}}
	)
	for _, row in ipairs(rows) do
		row.nodes, row.masteries = Core.parseAlloc(row.nodes)
	end
	return rows
end

-- masteries: the chosen effects to keep ({[id] = choice}); only those of nodes in ids are written. Callers that do not
-- pass them drop every choice (a reset); a refund or a re-save passes the row's own (row.masteries).
local function savePreset(guid, preset, name, ids, masteries)
	table.sort(ids)
	db.query(
		"INSERT INTO `" .. T .. "` (`player_id`, `preset`, `name`, `nodes`) VALUES (" .. guid .. ", " .. preset .. ", " ..
			db.escapeString(name) .. ", " .. db.escapeString(Core.formatAlloc(ids, masteries)) ..
			") ON DUPLICATE KEY UPDATE `nodes` = VALUES(`nodes`)"
	)
end

local function activePreset(rows)
	return rows[1]
end

local function freePoints(player, rows)
	local active = activePreset(rows)
	local spent = active and #active.nodes or 0
	return math.max(0, totalPoints(player) - spent)
end

local function sendPoints(player, rows)
	rows = rows or loadPresets(player:getGuid())
	Chaos.send(player, OPCODE, "sendPoints", freePoints(player, rows))
	-- O899: the tree's points against its cap ("Tree 180/250") and the points past it (Paragon points)
	local total, overflow = budget(player)
	Chaos.send(player, OPCODE, "treeBudget", {total = total, cap = cfg.cap or 0, over = overflow})
	if ChaosBossPoints and ChaosBossPoints.sendInfo then
		ChaosBossPoints.sendInfo(player) -- "Boss points n/10" under the points box
	end
end

local function sendNodes(player, rows)
	rows = rows or loadPresets(player:getGuid())
	local presetsTable = {}
	for i, row in ipairs(rows) do
		presetsTable[i] = {name = row.name}
	end
	local active = activePreset(rows)
	Chaos.send(player, OPCODE, "sendNodes", {
		preset = active and active.preset or 0,
		presetsTable = presetsTable,
		nodes = active and active.nodes or {},
		-- the chosen effect of each allocated mastery node
		masteries = Core.toList(active and Core.cleanMasteries(getTree(), active.nodes, active.masteries) or {}),
		-- which per-class node variants (keystones) the client must show: the ones the server applies
		vocation = ChaosPassiveTree.vocationKey and ChaosPassiveTree.vocationKey(player) or nil,
		-- the class lane the plain nodes read (O305: the lane the tree was made under, kept through an ascension)
		lane = ChaosPassiveTree.laneKey and ChaosPassiveTree.laneKey(player, rows) or nil,
		-- the class (which class nodes it may take) and its line (whose class section the client shows)
		cls = ChaosPassiveTree.classKey(player),
		line = ChaosPassiveTree.lineKey(player),
		-- the most keystones a character may hold (O447); the client counts the ones among `nodes` itself
		keystoneMax = Core.keystoneMax(planCfg)
	})
end

-- Returns cleaned id list or nil, errorText
local function validateNodes(player, rawNodes)
	local tree = getTree()
	if type(rawNodes) ~= "table" then
		return nil, "Malformed request."
	end
	local seen, ids = {}, {}
	for _, raw in ipairs(rawNodes) do
		local id = Chaos.toInt(raw, 1)
		if not id or not tree.nodes[id] then
			return nil, "Unknown node in request."
		end
		if not ChaosClassTree.allowed(tree.nodes[id], ChaosPassiveTree.classKey(player)) then
			return nil, "That node belongs to another class."
		end
		if id ~= tree.root and not seen[id] then
			seen[id] = true
			ids[#ids + 1] = id
		end
	end

	if #ids > totalPoints(player) then
		return nil, "You do not own enough passive points for that allocation."
	end

	-- connectivity: BFS from the root, only stepping onto allocated nodes
	local reached, queue, head, count = {[tree.root] = true}, {tree.root}, 1, 0
	while head <= #queue do
		local current = queue[head]
		head = head + 1
		for _, neighbour in ipairs(tree.nodes[current].n) do
			if seen[neighbour] and not reached[neighbour] then
				reached[neighbour] = true
				count = count + 1
				queue[#queue + 1] = neighbour
			end
		end
	end
	if count ~= #ids then
		return nil, "Every allocated node must be connected to the starting node."
	end
	-- the keystone cap (O447). Every door that writes a tree ends here: a save, a plan, a build code, an Auto build.
	local capOk, capText = Core.checkKeystones(tree, seen, planCfg)
	if not capOk then
		return nil, capText
	end
	return ids
end

-- key of the per-class node variants (keystones 621 / 624): ChaosClasses.keystoneKey (classes.lua): Warrior "knight",
-- Juggernaut "juggernaut", Berserker "berserker", Ranger "paladin", Deadeye "deadeye", Beastmaster "beastmaster",
-- Mystic / Elementalist "sorcerer", Illusionist "illusionist"; the other lines their class key (a variant only for the
-- Iron Sage, "ironsage" Overgrowth on 621, and the Sentinel, "sentinel" Thorns on 624).
-- The class sections and the restricted nodes use the class key (class_tree.lua).
if not ChaosClasses then
	dofile("data/scripts/chaos/classes.lua")
end
if not ChaosClassTree then
	dofile("data/scripts/chaos/class_tree.lua")
end
function ChaosPassiveTree.vocationKey(player)
	local vocation = player:getVocation()
	return vocation and ChaosClasses.keystoneKey(vocation:getId()) or nil
end

function ChaosPassiveTree.classKey(player)
	local vocation = player:getVocation()
	return vocation and ChaosClasses.classKey(vocation:getId()) or nil
end

function ChaosPassiveTree.lineKey(player)
	local vocation = player:getVocation()
	return vocation and ChaosClasses.lineKey(vocation:getId()) or nil
end

-- stats a node gives this vocation: its own variant (node.v) if it has one, else the shared stats; a mastery node the
-- chosen effect (choice; nothing without one); a plain node the lane of laneKey when given (O305)
function ChaosPassiveTree.nodeStats(node, vocationKey, choice, laneKey)
	return Core.nodeStats(node, vocationKey, choice, laneKey)
end

-- the class lane the plain nodes of the saved tree read (O305): the lane the tree was made under, kept through an
-- ascension or a switch inside the line, until nothing would change (an empty tree, or no allocated node that differs
-- between the lanes: passivetree_core.lua treeLane). Chaos.storage.passiveLane records the vocation id of that lane.
-- rows: the presets when the caller has them.
function ChaosPassiveTree.laneKey(player, rows)
	local vocation = player:getVocation()
	if not vocation then
		return nil
	end
	local vocId = vocation:getId()
	local key = Chaos.storage.passiveLane
	if not key then
		return ChaosClasses.keystoneKey(vocId)
	end
	local active = activePreset(rows or loadPresets(player:getGuid()))
	local stored = tonumber(player:getStorageValue(key)) or -1
	local lane, record = Core.treeLane(getTree(), active and active.nodes or {}, stored, vocId, ChaosClasses.keystoneKey,
		Chaos.classes and Chaos.classes.baseOf)
	if record ~= stored then
		player:setStorageValue(key, record)
	end
	return lane
end

-- a tree built from nothing in one step (Auto build "Reset and apply") is made under the character's own class
function ChaosPassiveTree.resetLane(player)
	local key = Chaos.storage.passiveLane
	if key and player:getVocation() then
		player:setStorageValue(key, player:getVocation():getId())
	end
end

function ChaosPassiveTree.getBonuses(player)
	local tree = getTree()
	local rows = loadPresets(player:getGuid())
	local active = activePreset(rows)
	local bonuses = {}
	local vocationKey = ChaosPassiveTree.vocationKey(player)
	local classKey = ChaosPassiveTree.classKey(player)
	local laneKey = ChaosPassiveTree.laneKey(player, rows)
	if active then
		for _, id in ipairs(active.nodes) do
			local node = tree.nodes[id]
			-- a node of another class (a vocation change before the next login check) gives nothing
			local stats = node and ChaosClassTree.allowed(node, classKey) and
				ChaosPassiveTree.nodeStats(node, vocationKey, active.masteries and active.masteries[id], laneKey)
			if stats then
				for stat, value in pairs(stats) do
					bonuses[stat] = (bonuses[stat] or 0) + value
				end
			end
		end
	end
	-- the jewels set in allocated sockets of the active preset (O949, tree_jewels.lua): the same stats, the same caps
	if ChaosTreeJewels and ChaosTreeJewels.addBonuses then
		ChaosTreeJewels.addBonuses(player, bonuses, active and active.nodes or {})
	end
	return bonuses
end

-- last computed bonuses per player id (read by passivetree_effects.lua during combat)
ChaosPassiveCache = ChaosPassiveCache or {}
-- listeners[i] = function(player, bonuses) : called once after every apply (login, save, reset)
ChaosPassiveTree.listeners = ChaosPassiveTree.listeners or {}

local function applyBonuses(player)
	local bonuses = ChaosPassiveTree.getBonuses(player)
	-- the Paragon track's percentages go into the same table (keys paragonX), so every effect sums tree + Paragon
	if ChaosParagon and ChaosParagon.addBonuses then
		ChaosParagon.addBonuses(player, bonuses)
	end
	-- the held Vocation Trial nodes (trials.lua): not passive points, kept through the tree's resets
	if ChaosTrials and ChaosTrials.addBonuses then
		ChaosTrials.addBonuses(player, bonuses)
	end
	ChaosPassiveCache[player:getId()] = bonuses
	-- the class nodes' flags, for the class scripts and the spells (another Lua state): one storage
	ChaosClassTree.write(player, bonuses)
	for stat, applier in pairs(ChaosPassiveTree.appliers) do
		applier(player, bonuses[stat] or 0)
	end
	for _, listener in ipairs(ChaosPassiveTree.listeners) do
		listener(player, bonuses)
	end
end
ChaosPassiveTree.apply = applyBonuses

local function handleSave(player, data)
	if type(data) ~= "table" then
		return
	end
	local guid = player:getGuid()
	local ids, err = validateNodes(player, data.nodes)
	if not ids then
		sendMessageBox(player, "Error saving passive tree", err)
		sendNodes(player)
		sendPoints(player)
		return
	end

	local rows = loadPresets(guid)
	local tree = getTree()
	-- Only one preset slot exists in the client UI: a save always goes to the active preset (activePreset: the lowest
	-- saved one; slot 1 when none) and is checked against it. data.preset is ignored: saving a fresh set into another
	-- slot number that then becomes the active one would be a free respec.
	local active = activePreset(rows)
	local preset = active and active.preset or 1
	local name = active and active.name or ("Preset " .. preset)
	local saved = active and active.nodes or nil
	-- allocations only go up: taking a node back is a priced reset or refund (respec.lua), never a plain save
	if saved and #saved > 0 then
		local kept = {}
		for _, id in ipairs(ids) do
			kept[id] = true
		end
		for _, id in ipairs(saved) do
			if not kept[id] then
				sendMessageBox(player, "Error saving passive tree",
					"Saved nodes cannot be removed by saving. Use a refund (right-click a node) or a reset.")
				sendNodes(player)
				sendPoints(player)
				return
			end
		end
	end
	-- mastery nodes: the saved choices stay; a newly added mastery needs its effect in data.masteries (planApply is the
	-- client's way; this plain save keeps working for the rest)
	local savedSet = {}
	for _, id in ipairs(saved or {}) do
		savedSet[id] = true
	end
	local choices = Core.toMap(data.masteries) or {}
	local masteries = Core.cleanMasteries(tree, saved or {}, active and active.masteries)
	for _, id in ipairs(ids) do
		if not savedSet[id] and Core.isMastery(tree.nodes[id]) then
			if not Core.validChoice(tree.nodes[id], choices[id]) then
				sendMessageBox(player, "Error saving passive tree", "Choose an effect for every new mastery node.")
				sendNodes(player)
				sendPoints(player)
				return
			end
			masteries[id] = choices[id]
		end
	end
	savePreset(guid, preset, name, ids, masteries)
	sendPoints(player)
	applyBonuses(player)
	if ChaosGapFx and #ids > #(saved or {}) then -- O606: new nodes
		ChaosGapFx.on(player, "talent_point")
	end
end

local function planResult(player, ok, message)
	Chaos.send(player, OPCODE, "planResult", {ok = ok == true, message = Chaos.tx(player, message)})
end

-- the whole plan in one request: checked fully (validatePlan: the same rules as a save), saved at once or not at all
local function handlePlanApply(player, data)
	local guid = player:getGuid()
	local rows = loadPresets(guid)
	local active = activePreset(rows)
	local tree = getTree()
	-- nodes already held are not an error: the client's view was behind (a refund, a reply still on its way). They are
	-- left out of the plan; a plan of nothing else answers with the saved tree so the client catches up.
	local plan, dropped = Core.dropOwned(active and active.nodes or {}, type(data) == "table" and data or nil)
	if dropped > 0 and type(plan.nodes) == "table" and #plan.nodes == 0 then
		planResult(player, false, "You already have those nodes. Your tree was refreshed.")
		sendNodes(player, rows)
		sendPoints(player, rows)
		return
	end
	local result, err = Core.validatePlan(tree, active and active.nodes or {}, active and active.masteries or {},
		plan, {
			classKey = ChaosPassiveTree.classKey(player), allowed = ChaosClassTree.allowed, points = totalPoints(player),
			maxNodes = planCfg.maxPlanNodes
		})
	if result then
		-- and the plain save's own check once more on the final list (known ids, class, connected, points)
		local ids, invalid = validateNodes(player, result.ids)
		if not ids then
			result, err = nil, invalid
		end
	end
	if not result then
		planResult(player, false, err)
		sendNodes(player, rows)
		sendPoints(player, rows)
		return
	end
	local preset = active and active.preset or 1
	savePreset(guid, preset, active and active.name or ("Preset " .. preset), result.ids, result.masteries)
	sendNodes(player)
	sendPoints(player)
	applyBonuses(player)
	if ChaosGapFx and #result.added > 0 then -- O606
		ChaosGapFx.on(player, "talent_point")
	end
	planResult(player, true, string.format(#result.added == 1 and "%d node allocated." or "%d nodes allocated.", #result.added))
end

-- a saved mastery takes another effect: the single-node refund price (respec.lua), the same free cases
local function handleMasteryChoose(player, data)
	if type(data) ~= "table" then
		return
	end
	local guid = player:getGuid()
	local rows = loadPresets(guid)
	local active = activePreset(rows)
	local tree = getTree()
	local id, choice = Chaos.toInt(data.id, 1), Chaos.toInt(data.choice, 1)
	local ok, err = Core.checkMasteryChange(tree, active and active.nodes or {}, active and active.masteries or {}, id, choice)
	if not ok then
		planResult(player, false, err)
		sendNodes(player, rows)
		return
	end
	local R = ChaosRespec
	local cost = (planCfg.masteryChangeUsesNodePrice and R and R.nodeCost) and R.nodeCost(player) or 0
	if cost > 0 and not R.pay(player, cost) then
		planResult(player, false, string.format("You need %s gold coins (carried or in the bank) to change the effect.",
			ChaosRespecCore and ChaosRespecCore.formatGold(cost) or tostring(cost)))
		return
	end
	local masteries = Core.cleanMasteries(tree, active.nodes, active.masteries)
	masteries[id] = choice
	savePreset(guid, active.preset, active.name, active.nodes, masteries)
	sendNodes(player)
	sendPoints(player)
	applyBonuses(player)
	if R and R.sendInfo then
		R.sendInfo(player)
	end
	planResult(player, true, cost > 0 and string.format("Mastery effect changed for %s gold coins.",
		ChaosRespecCore and ChaosRespecCore.formatGold(cost) or tostring(cost)) or "Mastery effect changed (free).")
end

-- Inspect Player (inspect.lua): the public view of a character's active tree
function ChaosPassiveTree.publicView(player)
	local active = activePreset(loadPresets(player:getGuid()))
	local nodes = active and active.nodes or {}
	return {
		nodes = nodes, masteries = Core.toList(Core.cleanMasteries(getTree(), nodes, active and active.masteries)),
		cls = ChaosPassiveTree.classKey(player), line = ChaosPassiveTree.lineKey(player),
		vocation = ChaosPassiveTree.vocationKey(player), lane = ChaosPassiveTree.laneKey(player), total = totalPoints(player)
	}
end

local function handleReset(player, data)
	local guid = player:getGuid()
	local rows = loadPresets(guid)
	local preset = Chaos.toInt(data, 0) or 0
	if preset < 1 then
		preset = rows[1] and rows[1].preset or 1
	end
	local target
	for _, row in ipairs(rows) do
		if row.preset == preset then
			target = row
		end
	end
	if not target or #target.nodes == 0 then
		sendMessageBox(player, "Reset", "There is nothing to reset.")
		sendPoints(player, rows)
		return
	end

	local cost = player:getLevel() * cfg.resetCostPerLevel
	if not Chaos.pay(player, cost) then
		sendMessageBox(player, "Reset", string.format("You need %d gold coins (carried or in the bank) to reset your passive tree.", cost))
		return
	end
	savePreset(guid, preset, target.name, {})
	sendNodes(player)
	sendPoints(player)
	applyBonuses(player)
	if ChaosGapFx then -- O606
		ChaosGapFx.on(player, "respec")
	end
	sendMessageBox(player, "Reset", string.format("Your passive tree was reset for %d gold coins.", cost))
end

-- store services (shop_services.lua): free reset of every preset (respec offer, vocation change)
function ChaosPassiveTree.hasAllocation(player)
	for _, row in ipairs(loadPresets(player:getGuid())) do
		if #row.nodes > 0 then
			return true
		end
	end
	return false
end

function ChaosPassiveTree.resetAll(player)
	db.query("UPDATE `" .. T .. "` SET `nodes` = '' WHERE `player_id` = " .. player:getGuid())
	sendNodes(player)
	sendPoints(player)
	applyBonuses(player)
end

-- respec.lua / buildshare.lua (single-node refund, priced full reset, build codes) use these, and add their opcode
-- actions to ChaosPassiveTree.extraActions (checked first; a handler that returns true has handled the message)
ChaosPassiveTree.internal = {getTree = getTree, loadPresets = loadPresets, savePreset = savePreset, sendNodes = sendNodes,
	sendPoints = sendPoints, sendMessageBox = sendMessageBox, totalPoints = totalPoints, validateNodes = validateNodes,
	budget = budget, core = Core}
ChaosPassiveTree.extraActions = ChaosPassiveTree.extraActions or {}

local LoginEvent = CreatureEvent("ChaosPassiveTreeLogin")

-- A preset that holds more nodes than the character owns points (a death took levels, the point rate went down) keeps
-- every node: the points owned only fall short for a while (debt), new points come back as the level does. Before O190
-- this emptied the preset at login, so one death at level 1000 with all points spent wiped the whole tree (beta
-- 2026-10-24). The player is told how many nodes are over; nothing is removed or written.
local function noteOverBudget(player)
	local total = totalPoints(player)
	local over = 0
	for _, row in ipairs(loadPresets(player:getGuid())) do
		over = math.max(over, Core.debt(#row.nodes, total))
	end
	if over > 0 then
		player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player,
			"Your passive tree holds %d more nodes than your %d passive points (you lost levels). Nothing was removed; you get new points when your level is back.",
			over, total))
	end
	return over
end
ChaosPassiveTree.noteOverBudget = noteOverBudget

-- presets that hold nodes the class may not hold (another class's section after a class change, the keystones 621 /
-- 624 for a class without a variant there) or nodes the tree no longer has: those nodes, and the ones that only
-- connected through them, are refunded for free and the player is told how many (never a silent wipe)
local function refundForeignNodes(player)
	local tree = getTree()
	local classKey = ChaosPassiveTree.classKey(player)
	if not classKey then
		return 0 -- vocation not readable now: every class node would look foreign, so remove nothing
	end
	local total = 0
	for _, row in ipairs(loadPresets(player:getGuid())) do
		local kept, removed = ChaosClassTree.sanitize(tree, row.nodes, classKey)
		if #removed > 0 then
			savePreset(player:getGuid(), row.preset, row.name, kept, row.masteries)
			total = total + #removed
		end
	end
	if total > 0 then
		player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player, total == 1 and
			"Your passive tree: %d node your class cannot hold (or that left the tree) was refunded for free." or
			"Your passive tree: %d nodes your class cannot hold (or that left the tree) were refunded for free.", total))
	end
	return total
end
ChaosPassiveTree.refundForeignNodes = refundForeignNodes

-- nodes whose meaning changed a lot (passivetree_config.lua `reworked`): once per version, every preset and saved
-- loadout of the character loses them (and the nodes only connected through them), for free, with a message.
-- Chaos.storage.passiveRework keeps the last version handled (a new character simply records it).
local function refundReworked(player)
	local key = Chaos.storage.passiveRework
	local list = planCfg.reworked
	if not key or type(list) ~= "table" or #list == 0 then
		return 0
	end
	local seen = player:getStorageValue(key)
	local drop, newest, any = Core.reworkedSince(list, seen, getTree(), ChaosPassiveTree.vocationKey(player))
	if newest == seen then
		return 0
	end
	local total, inLoadouts = 0, 0
	if any then
		local tree = getTree()
		for _, row in ipairs(loadPresets(player:getGuid())) do
			local kept, removed = Core.dropNodes(tree, row.nodes, drop)
			if #removed > 0 then
				savePreset(player:getGuid(), row.preset, row.name, kept, row.masteries)
				total = total + #removed
			end
		end
		if ChaosLoadouts and ChaosLoadouts.dropNodes then
			local ok, n = pcall(ChaosLoadouts.dropNodes, player, drop)
			if ok then
				inLoadouts = tonumber(n) or 0
			else
				print("[ChaosPassiveTree] reworked nodes in loadouts: " .. tostring(n))
			end
		end
	end
	player:setStorageValue(key, newest)
	if total + inLoadouts > 0 then
		player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player, total == 1 and
			"Your passive tree: %d node whose effect changed or that left the tree was refunded for free%s." or
			"Your passive tree: %d nodes whose effect changed or that left the tree were refunded for free%s.", total,
			inLoadouts > 0 and Chaos.t(player, "; your saved loadouts lost %d", inLoadouts) or ""))
	end
	return total
end
ChaosPassiveTree.refundReworked = refundReworked

-- a class change inside the line (an ascension, a switch between ascended classes): the saved tree keeps the lane it was
-- made under, so every allocated node keeps its stats (O305; laneKey). The player is told once when the lane differs
-- from the new class's and how to move it. `live` = the player is in the game (the client gets the nodes again).
local function noteLaneChange(player, live)
	local vocation = player:getVocation()
	if not vocation or not Chaos.storage.passiveLane then
		return 0
	end
	local rows = loadPresets(player:getGuid())
	local lane = ChaosPassiveTree.laneKey(player, rows)
	local own = ChaosClasses.keystoneKey(vocation:getId())
	if live then
		if lane and own and lane ~= own then
			local stored = tonumber(player:getStorageValue(Chaos.storage.passiveLane)) or -1
			local ok, made = pcall(function() return stored > 0 and Vocation(stored) or nil end)
			made = ok and made or nil
			player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player,
				"Your passive tree keeps the %s lane: every node you hold gives what it gave. A reset of the tree (or Auto build, Reset and apply) moves it to the %s lane.",
				made and made:getName() or "old", vocation:getName()))
		end
		applyBonuses(player)
		sendNodes(player, rows)
		sendPoints(player, rows)
	end
	return 0
end
ChaosPassiveTree.noteLaneChange = noteLaneChange

-- the keystone cap (O447): a character that holds more keystones than the cap (a beta character made before the rule)
-- gets its whole tree back for free at the login, once: the cap itself is checked, so a character at or under it is
-- never touched and a second login finds an empty tree. Every preset row over the cap is emptied (the same write as the
-- priced reset of handleReset, without the price); the player is told why. Saved loadouts are not touched: a loadout
-- over the cap is refused when it is loaded (loadouts.lua), with the same text. Returns the number of points refunded.
local function refundOverCap(player)
	local tree = getTree()
	local guid = player:getGuid()
	local rows = loadPresets(guid)
	local over = Core.overCapPresets(tree, rows, planCfg)
	if #over == 0 then
		return 0
	end
	local isOver, worst, refunded = {}, 0, 0
	for _, entry in ipairs(over) do
		isOver[entry.preset] = true
		worst = math.max(worst, entry.keystones)
	end
	for _, row in ipairs(rows) do
		if isOver[row.preset] then
			refunded = refunded + #row.nodes
			savePreset(guid, row.preset, row.name, {})
		end
	end
	player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player,
		"Your passive tree held %d keystones; a character may hold at most %d. All %d points were refunded for free. Open the tree to spend them again, or use Auto build.",
		worst, Core.keystoneMax(planCfg), refunded))
	return refunded
end
ChaosPassiveTree.refundOverCap = refundOverCap

-- O899 (the cap of 250 points and the point bands): once per character, at the login. Every preset holds at most the
-- new budget (plus a death's old debt, O190); the nodes over it are refunded for free, farthest from the start first,
-- so the tree stays connected (passivetree_core.lua migration). The tree points past the cap are Paragon points by the
-- rule itself, and the points the old rule gave above the new one (levels 860 and up) are kept as Paragon points
-- (Chaos.storage.treeCapLegacy, paragon.lua pointsOf): no point is lost. Saved loadouts are cut to the new budget the
-- same way (loadouts.lua trimNodes). Chaos.storage.treeCapMigrated records the run; a second login does nothing.
local CAP_VERSION = 1
local function migrateCap(player)
	local key = Chaos.storage.treeCapMigrated
	if not key or player:getStorageValue(key) >= CAP_VERSION then
		return nil
	end
	local guid = player:getGuid()
	local tree = getTree()
	local rows = loadPresets(guid)
	local _, _, _, converted = budget(player)
	local extra = math.max(0, player:getStorageValue(Chaos.storage.passiveExtraPoints))
	local bosses = ChaosBossPoints and ChaosBossPoints.count and ChaosBossPoints.count(player) or 0
	local plan = Core.migration(tree, {level = player:getLevel(), extra = extra, bosses = bosses, converted = converted,
		presets = rows}, cfg)
	local refunded = 0
	for i, row in ipairs(rows) do
		local cut = plan.presets[i]
		if cut and #cut.removed > 0 then
			savePreset(guid, row.preset, row.name, cut.keep, row.masteries)
			refunded = math.max(refunded, #cut.removed)
		end
	end
	local inLoadouts = 0
	if ChaosLoadouts and ChaosLoadouts.trimNodes then
		local ok, n = pcall(ChaosLoadouts.trimNodes, player, plan.tree)
		if ok then
			inLoadouts = tonumber(n) or 0
		else
			print("[ChaosPassiveTree] tree cap in loadouts: " .. tostring(n))
		end
	end
	if plan.legacy > 0 and Chaos.storage.treeCapLegacy then
		player:setStorageValue(Chaos.storage.treeCapLegacy, math.max(0, player:getStorageValue(Chaos.storage.treeCapLegacy)) + plan.legacy)
	end
	player:setStorageValue(key, CAP_VERSION)
	if refunded == 0 and plan.overflow == 0 and plan.legacy == 0 and inLoadouts == 0 then
		return plan -- a new or low character: recorded, nothing to log or say
	end
	print(string.format("[ChaosPassiveTree] tree cap migration: %s level %d, tree %d (was %d), %d nodes refunded, %d Paragon points past the cap, %d kept of the old rule, %d loadout nodes",
		player.getName and player:getName() or tostring(guid), player:getLevel(), plan.tree, plan.oldTree, refunded, plan.overflow, plan.legacy, inLoadouts))
	if refunded > 0 or plan.overflow > 0 or plan.legacy > 0 then -- the loadouts alone: logged, not worth a message
		player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player,
			"The passive tree now holds at most %d points. Your tree has %d; %d nodes were refunded for free and %d points became Paragon points.",
			cfg.cap or 0, plan.tree, refunded, plan.overflow + plan.legacy))
	end
	return plan
end
ChaosPassiveTree.migrateCap = migrateCap

function LoginEvent.onLogin(player)
	player:registerEvent("ChaosPassiveTreeExtended")
	refundReworked(player)
	noteLaneChange(player, false)
	refundForeignNodes(player)
	migrateCap(player)
	refundOverCap(player)
	noteOverBudget(player)
	applyBonuses(player)
	return true
end

local ExtendedEvent = CreatureEvent("ChaosPassiveTreeExtended")

function ExtendedEvent.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local msg = Chaos.decode(buffer)
	if not msg then
		return
	end

	local action = msg.action
	if type(action) ~= "string" then
		return
	end
	-- nearly every request loads the presets from the database, the extra actions too (respec.lua resetPreset and
	-- refundNode, buildshare.lua buildExport), which run before the limits below: per action (ratelimit.lua), so
	-- opening the window (requestPoints + requestNodesUnlocked) passes; planApply keeps its own "Too fast" answer
	-- autobuildPreview has its own limit that always answers (passive_builds.lua, O560); another autobuild action refused here
	-- is answered too, never dropped without a word
	if action ~= "planApply" and action ~= "autobuildPreview" and ChaosRateLimit
		and not ChaosRateLimit.allow(player, "passivetree.req." .. action, action == "resetPreset" and 1000 or 200) then
		if action:sub(1, 9) == "autobuild" then
			Chaos.send(player, OPCODE, "autobuildError", {message = Chaos.t(player, "Too fast: wait a moment and try again.")})
		end
		return
	end
	local extra = ChaosPassiveTree.extraActions[action]
	if extra and extra(player, msg.data) then
		return
	end
	if action == "requestPoints" then
		sendPoints(player)
	elseif action == "requestNodesUnlocked" then
		sendNodes(player)
	elseif action == "sendNodes" then
		-- a SELECT, a graph walk, an INSERT and every bonus re-applied: at most once a second (ratelimit.lua)
		if ChaosRateLimit and not ChaosRateLimit.allow(player, "passivetree.save", 1000) then
			return
		end
		handleSave(player, msg.data)
	elseif action == "planApply" then
		if ChaosRateLimit and not ChaosRateLimit.allow(player, "passivetree.save", planCfg.rateMs or 1000) then
			planResult(player, false, "Too fast: wait a moment and apply again.")
			return
		end
		handlePlanApply(player, msg.data)
	elseif action == "masteryChoose" then
		if ChaosRateLimit and not ChaosRateLimit.allow(player, "passivetree.mastery", planCfg.rateMs or 1000) then
			return
		end
		handleMasteryChoose(player, msg.data)
	elseif action == "resetPreset" then
		if ChaosRateLimit and not ChaosRateLimit.allow(player, "passivetree.reset", 1000) then
			return
		end
		handleReset(player, msg.data)
	elseif action == "refund" then
		sendNodes(player)
		sendPoints(player)
	elseif ChaosParagon and ChaosParagon.actions and ChaosParagon.actions[action] then
		ChaosParagon.actions[action](player, msg.data)
	end
end

LoginEvent:type("login")
LoginEvent:register()
ExtendedEvent:type("extendedopcode")
ExtendedEvent:register()
