local window, view, decoView, nodesView = nil
local pointsOwned = 0
CODE_SKILLTREE = 65
local DEBUG = false
local focusedNode = nil
local currentPreset = 0
local currentSelected = 0
changesPending = false
ignorePoints = false
STARTOFFSET = {
	x = 0,
	y = -200
}
LASTPOS = {
	x = 0,
	y = 0
}
local LIMIT_X = 8000
local LIMIT_Y = 7000
local SCROLL_X = -700
local SCROLL_Y = 1200
local t_insert = table.insert
local m_pi = math.pi
local m_sin = math.sin
local m_cos = math.cos
local m_tan = math.tan
local m_atan2 = math.atan2
local m_sqrt = math.sqrt
local m_max = math.max


-- the variant key of the node variants (keystones 621 / 624) shown; the server names it in sendNodes, because the
-- number the client's player:getVocation() returns does not follow one scheme (an Elite Knight reports 4)
local serverVocation = nil
-- the class (which class nodes it may take: node.classes) and its line (whose class section is shown: node.line),
-- also from sendNodes (class keys of the server: ChaosClasses.classKey / lineKey)
local serverClass, serverLine = nil, nil

-- the tree of another character (Inspect Player, viewother.lua): {name, cls, line, vocation, nodes, masteries} while it
-- is shown read-only in place of the own tree; nil otherwise
local viewing = nil
-- the chosen effect of each saved mastery node ([id] = choice), from sendNodes
local savedMasteries = {}
-- the node ids the server saved for this character ([id] = true), from the last sendNodes: the planner counts them as
-- owned even when the window could not show one allocated, so a plan never prices a node the server already has
local savedIds = {}

-- fallback before the server named them: the client reports server vocation ids (base patch 0016)
local CLASS_OF = { [4] = "warrior", [8] = "juggernaut", [14] = "berserker", [3] = "ranger", [7] = "deadeye",
  [15] = "beastmaster", [1] = "mystic", [5] = "elementalist", [10] = "illusionist", [11] = "thief", [12] = "ninja",
  [13] = "samurai", [17] = "monk", [18] = "shadowfist", [19] = "ironsage", [20] = "necromancer", [21] = "lich",
  [22] = "bonelord", [23] = "templar", [24] = "inquisitor", [25] = "sentinel" }
local LINE_OF = { warrior = "warrior", juggernaut = "warrior", berserker = "warrior", ranger = "ranger", deadeye = "ranger",
  beastmaster = "ranger", mystic = "mystic", elementalist = "mystic", illusionist = "mystic", thief = "thief", ninja = "thief",
  samurai = "thief", monk = "monk", shadowfist = "monk", ironsage = "monk", necromancer = "necromancer",
  lich = "necromancer", bonelord = "necromancer", templar = "templar", inquisitor = "templar", sentinel = "templar" }
local VARIANT_OF = { warrior = "knight", ranger = "paladin", mystic = "sorcerer", elementalist = "sorcerer" }

local function getPlayerClass()
  if viewing then
    return viewing.cls
  end
  if serverClass then
    return serverClass
  end
  local player = g_game.getLocalPlayer()
  return CLASS_OF[player and player:getVocation() or 0]
end

local function getPlayerLine()
  if viewing then
    return viewing.line
  end
  if serverLine then
    return serverLine
  end
  return LINE_OF[getPlayerClass() or ""]
end

local function getPlayerVocation()
  if viewing then
    return viewing.vocation
  end
  if serverVocation then
    return serverVocation
  end
  local class = getPlayerClass()
  return class and (VARIANT_OF[class] or class) or nil
end

-- the lane the saved tree's plain nodes read (O305, V30: kept from the class it was made under; sendNodes `lane`)
local serverLane = nil
local function getTreeLaneKey()
  if viewing then
    return viewing.lane
  end
  return serverLane
end

-- the per-class table a node is read with: a plain node the tree's lane, a keystone the class's own (treelanes.lua)
local function nodeVariant(node)
  return node[TreeLanes.variantKey(node, getPlayerVocation(), getTreeLaneKey())]
end

-- class nodes: shown only to their line (node.line); taken only by their classes (node.classes)
-- hidden nodes (node.hidden: a stray node of the original tree) are never shown
local function nodeShown(node)
  return not node.hidden and (not node.line or node.line == getPlayerLine())
end

local function nodeAllowed(node)
  if not node.classes then
    return true
  end
  local class = getPlayerClass()
  for _, key in ipairs(node.classes) do
    if key == class then
      return true
    end
  end
  return false
end

-- the class names for "Requires: ..." on a locked node
local CLASS_NAMES = { warrior = "Warrior", juggernaut = "Juggernaut", berserker = "Berserker", ranger = "Ranger",
  deadeye = "Deadeye", beastmaster = "Beastmaster", mystic = "Mystic", elementalist = "Elementalist",
  illusionist = "Illusionist", thief = "Thief", ninja = "Ninja", samurai = "Samurai", monk = "Monk",
  shadowfist = "Shadowfist", ironsage = "Iron Sage", necromancer = "Necromancer", lich = "Lich", bonelord = "Bone Lord",
  templar = "Templar", inquisitor = "Inquisitor", sentinel = "Sentinel" }

-- radius of a class section's start medallion (treedata/icons.lua cs..., 150 x 150): its link starts there
START_RIM = 70

local orbitDist = {
	[0] = 0,
	60,
	80,
	120,
	191,
	250,
	290
}
local allocNodes = {}
local nodeMap = {}
local spare = {} -- the window's own decoView / nodesView: the first layer's panels (startBuild)
local treeData = {}

passiveButton, VocationSelected = nil


function init()
	passiveButton = modules.client_topmenu.addRightGameToggleButton('passiveButton', tr('Passive Tree'), '/images/topbuttons/passive_tree', toggle, false, 8)

	if not passiveButton then
		return
	end
	modules.game_passivetree.hide()

	connect(g_game, {
		onGameStart = create,
		onGameEnd = destroy
	})
	ProtocolGame.registerExtendedOpcode(CODE_SKILLTREE, onExtendedOpcode)
	initTrials() -- trials.lua: the Trials button shows an open trial
	initTreeJewels() -- treejewels.lua: the jewel sockets (O949, opcode 187)

	if g_game.isOnline() then
		create()
		show()
	end

	return
end

-- the tree window (paragon.lua puts the Paragon panel into it)
function getTreeWindow()
	return window
end

function isVisible()
    return window and window:isVisible()
end

-- The tree covers the whole game: the minimap of game_rightpaneltoggle (floating or spanning the right columns on the
-- game root, raised on its tick) and its edge button hide while it is open (UI tour 2026-12-10: "Map View" drew over the
-- toolbar's right end and the close X). Called by show / hide and by the window's own visibility change.
-- "Drawing the tree..." over the empty map while the widgets are built a slice per frame (UI audit 16: the first open
-- showed a blank canvas)
function setTreeLoading(on)
	local label = window and window:recursiveGetChildById("treeLoading")
	if label then
		label:setVisible(on and true or false)
	end
end

local function setTreeCover(on)
	local rpt = rawget(_G, 'ChaosRightPanel')
	if rpt and rpt.setCover then
		pcall(rpt.setCover, 'game_passivetree', on and true or false)
	end
end

function toggle()
	if modules.game_passivetree.isVisible() then
	  hide()
	else
	  show()
	end
  end

function changeVocation(button)
	VocationSelected = button.getText(button):lower()

	rebuildTree()

	return
end

function terminate()
	disconnect(g_game, {
		onGameStart = create,
		onGameEnd = destroy
	})
	ProtocolGame.unregisterExtendedOpcode(CODE_SKILLTREE, onExtendedOpcode)
	terminateTrials() -- trials.lua
	terminateTreeJewels() -- treejewels.lua

	if passiveButton then
		passiveButton:destroy()

		passiveButton = nil
	end

	VocationSelected = nil

	destroy()

	return
end

-- client setting "Painted icons" (g_settings 'chaosPaintedIcons', the Buff Bar settings; off by default): a keystone's
-- or mastery's painted 64 px icon (treedata/painted.lua, client/tools/gen_painted_icons.py), else nil (the normal one).
-- Read when the tree is drawn, so a change shows the next time the tree opens.
function paintedTreeIcon(node, vocationNode)
	if type(treeData.painted) ~= "table" then
		return nil
	end
	local ok, on = pcall(g_settings.getBoolean, "chaosPaintedIcons")
	if not (ok and on == true) then
		return nil
	end
	local key = node.icon
	if not node.isStartNode and vocationNode and treeData.icons[vocationNode.icon] then
		key = vocationNode.icon
	end
	return key and treeData.painted[key] or nil
end

-- ------------------------------------------------------------------------------------------------ the toolbar
-- passivetree.otui "toolbar": row 1 the free points, the boss points (bosspoints.lua) and the Primary / Secondary line
-- (statinfo.lua); row 2 the action buttons, one width each (toolbarview.lua), with game_loadouts' Loadouts button last
local TOOLBAR_BUTTONS = {"applyPoints", "resetPresetButton", "paragonButton", "buildShareButton", "autoBuildButton",
	"statInfoButton", "trialsButton", "loadoutsButton"}
local TOOLBAR_GAP, TOOLBAR_SIDE, TOOLBAR_MAX = 4, 12, 150
local toolbarBusy = false
local headerText, headerFit = "", nil -- the whole Primary / Secondary line; the {text, width} it was last fitted for

local function layoutToolbar(bar)
	local buttons = {}
	for _, id in ipairs(TOOLBAR_BUTTONS) do
		local button = window:getChildById(id)
		if button then
			buttons[#buttons + 1] = button
		end
	end
	local row = TreeToolbar.row(bar:getWidth(), #buttons, TOOLBAR_GAP, TOOLBAR_SIDE, TOOLBAR_MAX)
	for i, button in ipairs(buttons) do
		if button:getWidth() ~= row.width then
			button:setWidth(row.width)
		end
		local margin = i == 1 and row.left or TOOLBAR_GAP
		if button:getMarginLeft() ~= margin then
			button:setMarginLeft(margin)
		end
		if button:getId() == "loadoutsButton" and button:getHeight() ~= buttons[1]:getHeight() then
			-- made at runtime by game_loadouts as a plain TreeButton: same height and label wrapping as the others
			button:setHeight(buttons[1]:getHeight())
			button:setTextWrap(true)
		end
	end
	-- the Primary / Secondary line starts after the counters
	local points, boss, header = bar:getChildById("points"), bar:getChildById("bossPoints"), bar:getChildById("statHeader")
	local keystones = bar:getChildById("keystones")
	if header and points then
		local margin = 24
		if keystones and keystones:isExplicitlyVisible() then
			margin = margin + 16 + keystones:getWidth() -- the keystone counter sits between the points and the boss points
		end
		if boss and boss:isExplicitlyVisible() then
			margin = margin + 16 + boss:getWidth()
		end
		if header:getMarginLeft() ~= margin then
			header:setMarginLeft(margin)
		end
		local width = bar:getWidth() - points:getMarginLeft() - points:getWidth() - margin - header:getMarginRight()
		if not headerFit or headerFit.text ~= headerText or headerFit.width ~= width then
			headerFit = {text = headerText, width = width}
			-- one line in the body font; when it does not fit, Primary and Secondary on two lines of the caption
			-- font (UI audit 16: the line was cut at the right)
			header:setFont("verdana-11px-rounded")
			local measure = function(s)
				header:setText(s)
				return header:getTextSize().width
			end
			local tooLong = TreeToolbar.fit(headerText, math.max(0, width), measure) ~= headerText
			local lines, cut = {headerText}, false
			if tooLong then
				header:setFont("verdana-9px-rounded")
				local two = TreeToolbar.fitLines(headerText, math.max(0, width), measure)
				lines, cut = two.lines, two.cut
				if #lines == 1 then
					header:setFont("verdana-11px-rounded")
					lines = {(TreeToolbar.fit(headerText, math.max(0, width), measure))}
				end
			end
			local text = table.concat(lines, "\n")
			header:setHeight(#lines > 1 and 26 or 16)
			header:setMarginTop(#lines > 1 and -5 or 0)
			header:setText(text)
			if cut then
				header:setTooltip(headerText)
			else
				header:removeTooltip()
			end
		end
	end
end

-- the Zoom - / Zoom + pair between the search bar and the plan bar, else above them (TreeToolbar.zoomPlace)
local ZOOM_GAP, ZOOM_PAD, ZOOM_BOTTOM = 8, 8, 16
local function layoutZoom()
	local less, plus = window:getChildById("zoomLess"), window:getChildById("zoomPlus")
	local search, plan = window:getChildById("searchBar"), window:getChildById("planBar")
	if not less or not plus or not search or not plan then
		return
	end
	local wx = window:getX()
	local centre = math.floor(window:getWidth() / 2)
	local place = TreeToolbar.zoomPlace(centre, search:getX() - wx + search:getWidth(), plan:getX() - wx, less:getWidth(),
		ZOOM_GAP, ZOOM_PAD)
	local marginRight = ZOOM_GAP / 2 + place.shift
	if less:getMarginRight() ~= marginRight then
		less:setMarginRight(marginRight)
	end
	if plus:getMarginLeft() ~= ZOOM_GAP / 2 - place.shift then
		plus:setMarginLeft(ZOOM_GAP / 2 - place.shift)
	end
	local bottom = ZOOM_BOTTOM
	if place.raise then
		bottom = plan:getMarginBottom() + math.max(plan:getHeight(), search:getHeight()) + ZOOM_PAD
	end
	if less:getMarginBottom() ~= bottom then
		less:setMarginBottom(bottom)
	end
end

-- called on every layout update of the window and the toolbar: changes only what differs, so it settles at once
function layoutTreeToolbar()
	local bar = window and window:getChildById("toolbar")
	if not bar or toolbarBusy then
		return
	end
	toolbarBusy = true
	pcall(layoutZoom)
	local ok, err = pcall(layoutToolbar, bar)
	toolbarBusy = false
	if not ok then
		g_logger.error("[Passive tree] toolbar layout failed: " .. tostring(err))
	end
end

-- statinfo.lua: the Primary / Secondary line of the class
function setTreeHeaderText(text)
	headerText = tostring(text or "")
	layoutTreeToolbar()
end

-- O899: the tree's points against its cap, from the server's treeBudget (TreeToolbar.budget, toolbarview.lua)
local treeBudget = nil

local function setTreePointsText()
	local label = window and window:recursiveGetChildById("points")
	if label then
		local text = tr('%s points', formatShortNumber(pointsOwned))
		local b = TreeToolbar.budget(treeBudget, tr)
		if b then
			label:setText(text .. '  ' .. b.text)
			label:setTooltip(b.tooltip)
		else
			label:setText(text)
		end
	end
	layoutTreeToolbar()
end

-- the tree budget against the cap (O899, action treeBudget); a tool that loads this file with stub globals
-- (unity/tools/gen_tree_data.lua) may hand a non-table, so only a table is kept
if type(ChaosTreeHandlers) ~= "table" then ChaosTreeHandlers = {} end
ChaosTreeHandlers.treeBudget = function(data)
	treeBudget = type(data) == "table" and data or nil
	setTreePointsText()
end

-- The keystone cap (O447): a character holds at most `keystoneMax` keystones. The number comes with every sendNodes
-- (server passivetree_config.lua keystoneMax); treekeystones.lua counts the saved and planned keystones of the window.
local keystoneMax = 3 -- TreeKeystones.DEFAULT_MAX (treekeystones.lua pins it to the server's config); sendNodes sets the live one
local keystoneCapped = false

-- the keystones held now: the saved ones and the planned ones (the own tree only)
function getTreeKeystones()
	local plannedIds = plannerIds and plannerIds() or {}
	return TreeKeystones.held(treeData.nodes or {}, getTreeSaved(), plannedIds), keystoneMax
end

-- the line a keystone's tooltip gets when the cap is full
function getTreeKeystoneCapText()
	return tr("You can hold at most %d keystones. Refund one to take another.", keystoneMax)
end

-- the counter "Keystones 2/3" in the toolbar and the cap note in the tooltips of the keystones not taken. Called after
-- every change of the saved or planned nodes (applyAllocation, the planner).
function refreshTreeKeystones()
	local label = window and window:recursiveGetChildById("keystones")
	if not label then
		return
	end
	local held, max = getTreeKeystones()
	if isTreeReadOnly() then
		label:setVisible(false)
		label:setText("")
	else
		label:setText(tr("Keystones %d/%d", held, max))
		label:setColor(held >= max and "#ec8233" or "#e3c04f") -- accent at the cap, else warning (gold)
		label:setTooltip(getTreeKeystoneCapText())
		label:setVisible(true)
	end
	local capped = held >= max
	if capped ~= keystoneCapped then
		keystoneCapped = capped
		-- the tooltips of the keystones that are not taken say why they cannot be
		for id, node in pairs(treeData.nodes or {}) do
			local widget = node.isKeystone and getTreeNodeWidget(id)
			if widget and not widget:isDestroyed() then
				setNodeTooltip(widget, node)
			end
		end
	end
	layoutTreeToolbar()
end

-- true when taking `extra` more keystones (the ones on a path to a clicked node) would go past the cap
function treeKeystonesOver(extra)
	local held, max = getTreeKeystones()
	return TreeKeystones.over(held, extra, max)
end

function create()
	if window then
		return
	end

	local treeX = getTreeData()

	for k, v in pairs(treeX) do
		treeData[k] = v
	end

	window = g_ui.loadUI("passivetree", modules.game_interface.getRootPanel())
	window.chaosNoMirror = true -- a drawn view: the RmlUi window mirror (client_chaos_rmlmirror) leaves it in OTUI
	connect(window, {onVisibilityChange = function(_, visible) setTreeCover(visible) end})
	pcall(function() modules.game_howitworks.attach(window, 'passive') end) -- game_howitworks: the ? button
	if window.howButton then
		window.howButton:setMarginRight(44) -- left of the toolbar's kit X (24 px, 32 on a phone, 4 px from the edge)
		window.howButton:setMarginTop(8)
	end
	window.onMouseWheel = function (self, mousePos, mouseWheel)
		local bt = rawget(_G, 'buildToolsWindow') or (window and window:recursiveGetChildById('buildToolsWindow'))
		if bt and bt:isVisible() and bt:containsPoint(mousePos) then
			return true
		end
		if mouseWheel == MouseWheelUp then
			zoomPlus()
		else
			zoomLess()
		end

		return
	end

	-- the toolbar follows the window's size and the Loadouts button game_loadouts adds later
	headerFit = nil
	connect(window, {onGeometryChange = layoutTreeToolbar, onLayoutUpdate = layoutTreeToolbar})
	connect(window.toolbar, {onLayoutUpdate = layoutTreeToolbar})
	connect(window, {onGeometryChange = function() if fitStats then fitStats() end end})
	setTreePointsText()

	view = window:recursiveGetChildById("view")
	background = window:recursiveGetChildById("background")
	decoView = window:recursiveGetChildById("decoView")
	nodesView = window:recursiveGetChildById("nodesView")

	background:setWidth(LIMIT_X)
	background:setHeight(LIMIT_Y)
	decoView:setWidth(LIMIT_X)
	decoView:setHeight(LIMIT_Y)
	nodesView:setWidth(LIMIT_X)
	nodesView:setHeight(LIMIT_Y)
	background:setMarginLeft(SCROLL_X)
	background:setMarginTop(SCROLL_Y)
	decoView:setMarginLeft(SCROLL_X)
	decoView:setMarginTop(SCROLL_Y)
	nodesView:setMarginLeft(SCROLL_X)
	nodesView:setMarginTop(SCROLL_Y)

	spare = {decoView, nodesView}
	-- the planner (planner.lua) and the search (search.lua)
	g_keyboard.bindKeyDown('Ctrl+Z', function() plannerUndo() end, window)
	g_keyboard.bindKeyDown('Ctrl+Y', function() plannerRedo() end, window)
	g_keyboard.bindKeyDown('Ctrl+F', function() focusTreeSearch() end, window)
	local searchEdit = window:recursiveGetChildById("searchEdit")
	g_keyboard.bindKeyDown('Enter', function() treeSearchNext() end, searchEdit)
	g_keyboard.bindKeyDown('Shift+Enter', function() treeSearchPrev() end, searchEdit)

	view.onDragEnter = onDragEnter
	view.onDragLeave = onDragLeave
	view.onDragMove = onDragMove

	for _, child in pairs(nodesView:getChildren()) do
		child.setHeight(child, child.getHeight(child)*SCALE)
		child.setWidth(child, child.getWidth(child)*SCALE)
		child.setImageHeight(child, child.getImageHeight(child)*SCALE)
		child.setImageWidth(child, child.getImageWidth(child)*SCALE)
		child.setIconWidth(child, child.getIconWidth(child)*SCALE)
		child.setIconHeight(child, child.getIconHeight(child)*SCALE)
	end

	for _, child in pairs(decoView:getChildren()) do
		child.setHeight(child, child.getHeight(child)*SCALE)
		child.setWidth(child, child.getWidth(child)*SCALE)
		child.setImageHeight(child, child.getImageHeight(child)*SCALE)
		child.setImageWidth(child, child.getImageWidth(child)*SCALE)
	end

	hide()

	return
end

-- Building the tree: about 620 node widgets, as many connectors and the group backgrounds (~1400 widgets) cost the
-- client roughly 0.75 s. Done in one go that stalled the whole client, and the client's cycle events (the helper's
-- 50 ms healing loop) then ran every missed cycle back to back on the same frame clock, each one casting a spell:
-- 80 to 100 packets in one second, so the server kicked the player (maxPacketsPerSecond 50).
-- So the widgets are built once per zoom level and vocation, in slices of BUILD_SLICE_MS across frames (a job list,
-- not a coroutine: the engine's C++ bindings always read the main Lua stack), and an allocation (the server's
-- sendNodes, or the one kept on zoom) is applied to the built widgets in one pass.
local BUILD_SLICE_MS = 30
local nodeWidgets = {} -- [node id] = node widget
local connectorWidgets = {} -- ["a-b"] = connector widget
local connectorStyles = {} -- [connector widget] = current style name
local builtFor = nil -- key (zoom + vocation) of the widgets in nodesView/decoView
local buildingFor = nil -- key of the build in progress
local jobs = {} -- queued work (building, then showing an allocation): each job returns true while it has work left
local jobIndex = 1
local jobEvent = nil
local queueJobs, stepJobs
local buildSliceStart = 0
local pendingAlloc = nil -- {ids = {..}, block = bool}: applied as soon as the widgets are built
local statsShown = false -- the bonus list matches the shown allocation

-- Zoom levels are cached: the widgets of each zoom level of the shown class live in their own pair of panels (a layer,
-- [treeKey] = {key, deco, nodes, nodeWidgets, connectorWidgets, connectorStyles, used}). A zoom step back to a level
-- built before only swaps the visible layer and re-applies the node states (syncLayer) instead of destroying and
-- creating ~1400 widgets again; layers of another class (a class change, an inspected tree) are dropped. Hidden panels
-- are not drawn, so a cached level costs memory only. treeStats counts the work (getTreeStats(), the measurements in
-- client/MANIFEST.md).
local layers = {}
local MAX_LAYERS = 3 -- the three zoom levels (0.7, 0.49, 0.343)
local layerClock = 0
local buildingPanels = nil -- the panels of the build in progress (destroyed if it is cancelled)
local treeStats = {builds = 0, reuses = 0, widgets = 0, lastBuildWidgets = 0, lastBuildMs = 0, lastSwitchMs = 0}

function getTreeStats()
	local count, panels = 0, {}
	for key, layer in pairs(layers) do
		count = count + 1
		panels[#panels + 1] = string.format("%s=%s/%s%s", key, layer.deco:getId(), layer.nodes:getId(), key == builtFor and "*" or "")
	end
	return {panels = table.concat(panels, " "), builds = treeStats.builds, reuses = treeStats.reuses, widgets = treeStats.widgets,
		lastBuildWidgets = treeStats.lastBuildWidgets, lastBuildMs = treeStats.lastBuildMs, lastSwitchMs = treeStats.lastSwitchMs,
		layers = count, builtFor = builtFor, buildingFor = buildingFor, jobsDone = jobIndex - 1, jobs = #jobs,
		vocationKnown = serverVocation ~= nil}
end

local function newTreeWidget(style, parent)
	treeStats.widgets = treeStats.widgets + 1
	return g_ui.createWidget(style, parent)
end

local function nowMs()
	return g_clock.realMillis and g_clock.realMillis() or g_clock.millis()
end

local syncBuild = false -- createNodes(): build everything in one go

local function sliceUsed()
	return not syncBuild and nowMs() - buildSliceStart >= BUILD_SLICE_MS
end

-- a job that calls fn(item) for every item of list, in order, a slice at a time
local function slicedJob(list, fn)
	local i = 1
	return function()
		while i <= #list do
			fn(list[i])
			i = i + 1
			if sliceUsed() then
				return i <= #list
			end
		end
		return false
	end
end

local function scaleNodeWidget(child)
	child.setHeight(child, child.getHeight(child)*SCALE)
	child.setWidth(child, child.getWidth(child)*SCALE)
	child.setImageHeight(child, child.getImageHeight(child)*SCALE)
	child.setImageWidth(child, child.getImageWidth(child)*SCALE)
	child.setIconWidth(child, child.getIconWidth(child)*SCALE)
	child.setIconHeight(child, child.getIconHeight(child)*SCALE)
end

local function scaleDecoWidget(child)
	child.setHeight(child, child.getHeight(child)*SCALE)
	child.setWidth(child, child.getWidth(child)*SCALE)
	child.setImageHeight(child, child.getImageHeight(child)*SCALE)
	child.setImageWidth(child, child.getImageWidth(child)*SCALE)
end

local function treeKey()
	return string.format("%.4f|%s|%s|%s", SCALE, tostring(getPlayerVocation()), tostring(getPlayerClass()),
		tostring(getTreeLaneKey()))
end

local function destroyChildrenJob(parent)
	return function()
		local children = parent:getChildren()
		for i = #children, 1, -1 do
			children[i]:destroy()
			if sliceUsed() then
				return i > 1
			end
		end
		return false
	end
end

-- the tooltip of a node widget: name, stats, the class lines; a mastery node lists its effects and marks the chosen one
-- (saved, planned, or the inspected character's)
function setNodeTooltip(widget, node)
	local vocationNode = nodeVariant(node)
	local tooltipType = 1
	if node.isUncommon then
		tooltipType = 2
	elseif node.isRare or node.isMastery then
		tooltipType = 3
	elseif node.isVeryRare then
		tooltipType = 7
	elseif node.isMythic then
		tooltipType = 6
	elseif node.isDivine then
		tooltipType = 8
	end
	local customStats = (vocationNode and vocationNode.customStats) or node.customStats
	local nodeName = (vocationNode and vocationNode.name) or node.name or ""
	local title = nodeName .. ((DEBUG and " (ID: " .. node.id .. ")") or "")
	local texts
	if node.isMastery then
		texts = {}
		for _, line in ipairs(TreeText.lines(node.stats or {})) do
			table.insert(texts, line)
		end
		local chosen = getChosenMastery(node.id)
		for i, effect in ipairs(node.masteries or {}) do
			table.insert(texts, string.format("%d. %s%s: %s", i, effect.name or "", chosen == i and tr(" (chosen)") or "",
				table.concat(getCustomStatString(effect.customStats or {}), " ")))
		end
		if node.locked then
			local names = {}
			for _, key in ipairs(node.classes or {}) do
				table.insert(names, CLASS_NAMES[key] or key)
			end
			table.insert(texts, tr("Requires: %s.", table.concat(names, ", ")))
		end
	elseif customStats then
		texts = getCustomStatString(customStats)
		-- keystones: the class's own description lines under the stats (a class node: its own lines)
		for _, line in ipairs(TreeText.lines((vocationNode and vocationNode.stats) or ((node.classes or node.isKeystone) and node.stats) or {})) do
			table.insert(texts, line)
		end
		-- the keystone cap (O447): a keystone that is not held cannot be taken while the cap is full
		if node.isKeystone and keystoneCapped and not viewing and not node.alloc and not node.planned and not node.locked then
			table.insert(texts, tr("You can hold at most %d keystones. Refund one to take another.", keystoneMax))
		end
		if node.locked then
			local names = {}
			for _, key in ipairs(node.classes) do
				table.insert(names, CLASS_NAMES[key] or key)
			end
			table.insert(texts, tr("Requires: %s.", table.concat(names, ", ")))
		end
	elseif node.stats then
		texts = {}
		for _, line in ipairs(TreeText.lines(node.stats)) do
			table.insert(texts, line)
		end
		if node.locked then
			table.insert(texts, tr("Your class has no keystone here."))
		end
	elseif node.jewelSocket and treeJewelSocketLines then
		-- a jewel socket (O949, treejewels.lua): its jewel and the jewel's stats, or how to set one
		texts = treeJewelSocketLines(node)
		if node.locked then
			local names = {}
			for _, key in ipairs(node.classes or {}) do
				table.insert(names, CLASS_NAMES[key] or key)
			end
			table.insert(texts, tr("Requires: %s.", table.concat(names, ", ")))
		end
	end
	if texts then
		-- statinfo.lua: what each stat does; shown only while Alt is held (treetips.lua, onTreeAlt below)
		local extra = (customStats and not node.isMastery and statInfoLines) and statInfoLines(customStats) or {}
		widget.treeTip = { title = title, texts = texts, extra = extra, style = tooltipType }
		widget.setExtendedTooltip(widget, title, TreeTips.lines(texts, extra, treeAltDown, tr), tooltipType)
	end
	if markStatNode and not node.isMastery then
		markStatNode(widget, customStats) -- statinfo.lua: gold / silver border for Primary / Secondary
	end
end

-- The border of a node widget: a search match (search.lua, widget.searchFrame = {width, color}) wins; else the gold /
-- silver Primary / Secondary mark (statinfo.lua, widget.statColor), only while the Stats panel is open. Shown always,
-- the marks framed almost every node of the tree (most nodes carry a Primary or Secondary stat), so a tree with no
-- point spent looked lit up.
local statMarksShown = false

function applyTreeNodeBorder(widget)
	if not widget or widget:isDestroyed() then
		return
	end
	local frame = widget.searchFrame
	if frame then
		widget:setBorderWidth(frame.width)
		widget:setBorderColor(frame.color)
	elseif statMarksShown and widget.statColor then
		widget:setBorderWidth(2)
		widget:setBorderColor(widget.statColor)
	else
		widget:setBorderWidth(0)
	end
end

-- statinfo.lua: the Stats panel opened (true) or closed
function setTreeStatMarksShown(shown)
	shown = shown == true
	if statMarksShown == shown then
		return
	end
	statMarksShown = shown
	for _, widget in pairs(nodeWidgets or {}) do
		applyTreeNodeBorder(widget)
	end
end

-- Alt shows the stat explanations in node tooltips (treetips.lua). The shared Alt poll (client_chaos_theme althelp.lua)
-- runs while the window is open: on a change every node widget gets its tooltip text again, and the one under the mouse
-- shows the new text at once.
treeAltDown = false

local function onTreeAlt(down)
	if not window or not window:isVisible() then
		return
	end
	treeAltDown = down
	for _, widget in pairs(nodeWidgets or {}) do
		local t = not widget:isDestroyed() and widget.treeTip
		if t then
			widget.setExtendedTooltip(widget, t.title, TreeTips.lines(t.texts, t.extra, down, tr), t.style)
		end
	end
	local hovered = ChaosAltHelp.hovered and ChaosAltHelp.hovered() -- g_ui.getHoveredWidget is not bound in our engine
	if hovered and hovered.treeTip then
		ChaosAltHelp.redraw(hovered:getTooltip())
	end
end

function startTreeAltPoll()
	local A = rawget(_G, 'ChaosAltHelp')
	if A then
		A.watch('game_passivetree', onTreeAlt)
		treeAltDown = A.isDown()
	end
end

function stopTreeAltPoll()
	local A = rawget(_G, 'ChaosAltHelp')
	if A then
		A.unwatch('game_passivetree')
	end
	treeAltDown = false
end

-- statinfo.lua: new stat texts arrived; redo the tooltip and mark of every node widget
function refreshStatMarks()
	for id, widget in pairs(nodeWidgets or {}) do
		local node = treeData and treeData.nodes and treeData.nodes[id]
		if node and not widget:isDestroyed() then
			setNodeTooltip(widget, node)
		end
	end
end

-- the jobs that build every widget of the tree at the current SCALE (sizes already scaled), in order
local function buildTree()
	local jobs = {}

	if SCALE_MAX <= SCALE then
		window.zoomPlus:setEnabled(false)
	else
		window.zoomPlus:setEnabled(true)
	end

	if SCALE <= SCALE_MIN then
		window.zoomLess:setEnabled(false)
	else
		window.zoomLess:setEnabled(true)
	end

	allocNodes = {}
	nodeWidgets = {}
	connectorWidgets = {}
	connectorStyles = {}

	t_insert(jobs, destroyChildrenJob(decoView))
	t_insert(jobs, destroyChildrenJob(nodesView))

	local widget = nil

	-- the class section's groups only when the player's line has a section
	local hasSection = false
	for _, node in pairs(treeData.nodes) do
		if node.line and node.line == getPlayerLine() then
			hasSection = true
			break
		end
	end
	local groups = {}
	for key, group in pairs(treeData.groups) do
		if not group.section or hasSection then
			t_insert(groups, {key, group})
		end
	end
	t_insert(jobs, slicedJob(groups, function(entry)
		local _, group = entry[1], entry[2]
		if group.orbit ~= 0 then
			widget = newTreeWidget("DecorationCircle", decoView)

			widget.setMarginLeft(widget, group.x*SCALE)
			widget.setMarginTop(widget, group.y*SCALE)

			if group.bgOffsetY then
				widget.setMarginBottom(widget, group.bgOffsetY*SCALE)
			end

			widget.setImageSource(widget, "/images/passivetree/PSGroupBackground" .. group.orbit)

			if DEBUG then
				widget.setText(widget, _)
			end

			scaleDecoWidget(widget)
			widget = nil

			if group.mastery then
				widget = newTreeWidget("DecorationCircle", decoView)

				widget.setMarginLeft(widget, group.x*SCALE)
				widget.setMarginTop(widget, group.y*SCALE)

				local masteryIcon = treeData.icons[group.mastery]

				widget.setImageSource(widget, masteryIcon.file)
				widget.setWidth(widget, masteryIcon.w*SCALE)
				widget.setHeight(widget, masteryIcon.h*SCALE)
				widget.setImageClip(widget, masteryIcon.x .. " " .. masteryIcon.y .. " " .. masteryIcon.w .. " " .. masteryIcon.h)

				if DEBUG then
					widget.setText(widget, _)
				end
				scaleDecoWidget(widget)
			end
		end
	end))

	local ids = TreePlan.buildIds(treeData.nodes, nodeShown)
	nodeMap = {}

	t_insert(jobs, slicedJob(ids, function(id)
		local node = treeData.nodes[id]

		if node or false then
			local group = treeData.groups[node.group]
			local vocationNode = nodeVariant(node)
			local icon = treeData.icons[node.icon]

			if not node.isStartNode and vocationNode then
				icon = treeData.icons[vocationNode.icon] or icon
			end
			icon = paintedTreeIcon(node, vocationNode) or icon

			node.id = id
			node.linkedId = {}
			node.groupX = group
			node.locked = not nodeAllowed(node)

			if node.isStartNode then
				node.alloc = true
				node.x, node.y = group.x, group.y
				allocNodes[node.id] = node
				widget = newTreeWidget("DecorationCircle", decoView)

				widget.setMarginLeft(widget, group.x*SCALE)
				widget.setMarginTop(widget, group.y*SCALE)
				widget.setImageSource(widget, icon.file)
				widget.setImageClip(widget, icon.x .. " " .. icon.y .. " " .. icon.w .. " " .. icon.h)
				scaleDecoWidget(widget)
			else
				node.alloc = false

				if group then
					node.angle = (node.orbitIndex * m_pi) / 180
					local defaultDist = orbitDist[node.orbit]
					local customDist = node.orbitDist and node.orbitDist > 0 and node.orbitDist or 0
					local dist = customDist > 0 and customDist or defaultDist
					node.x = group.x + m_sin(node.angle) * dist
					node.y = group.y - m_cos(node.angle) * dist
				end

				local nodeClass = "CommonNode"

				if node.isMastery then
					nodeClass = "MasteryNode"
				elseif node.isUncommon then
					nodeClass = "UncommonNode"
				elseif node.isRare then
					nodeClass = "RareNode"
				elseif node.isVeryRare then
					nodeClass = "VeryRareNode"
				elseif node.isMythic then
					nodeClass = "MythicNode"
				elseif node.isDivine then
					nodeClass = "DivineNode"
				end

				widget = newTreeWidget(nodeClass, nodesView)

				widget.setId(widget, node.id)
				widget.setMarginLeft(widget, node.x*SCALE)
				widget.setMarginTop(widget, node.y*SCALE)
				widget.setIconOffsetX(widget, widget.getIconOffsetX(widget)*SCALE)
				widget.setIconOffsetY(widget, widget.getIconOffsetY(widget)*SCALE)
				widget.setImageClip(widget, icon.x .. " " .. icon.y .. " " .. icon.w .. " " .. icon.h)
				if icon.file then -- keystone icons live in their own sheet (treedata/icons.lua)
					widget.setImageSource(widget, icon.file)
				end

				if DEBUG then
					widget.setText(widget, id)
				end

				setNodeTooltip(widget, node)
				if node.locked then
					widget.setOpacity(widget, 0.45)
				end

				widget.onClick = onClickNode
				widget.onMousePress = onNodeMousePress -- respec.lua: right-click refund of a saved node
				scaleNodeWidget(widget)
				nodeWidgets[node.id] = widget
			end

			nodeMap[node.id] = node
			widget = nil
		end
	end))

	local function BuildConnector(node1, node2)
		if node1.groupX == node2.groupX and node1.orbit == node2.orbit then
			if node2.angle < node1.angle then
			  node1, node2 = node2, node1
			end

			local angle1 = node1.angle
			local angle2 = node2.angle
			local arcAngle = angle2 - angle1

			if arcAngle < 0 then
			  arcAngle = arcAngle + 2 * m_pi
			end

			local flip = false
			if arcAngle > m_pi then
			  arcAngle = 2 * m_pi - arcAngle
			  flip = true
			end

			if arcAngle < m_pi * 0.9 then
			  local lineType = "Normal"
			  if node1.alloc and node2.alloc then
				lineType = "Active"
			  elseif node1.alloc and not node2.alloc then
				lineType = "Intermediate"
			  end

			  local distX = (node2.x - node1.x) / SCALE
			  local distY = (node2.y - node1.y) / SCALE
			  local dist  = m_sqrt(distX * distX + distY * distY)

			  local orbitType = getOrbitType(node1.orbit, dist, node1.id)
			  local style = "Orbit" .. orbitType .. lineType
			  local widget = newTreeWidget(style, decoView)
			  widget:setId(node1.id .. "-" .. node2.id)
			  connectorWidgets[node1.id .. "-" .. node2.id] = widget
			  connectorStyles[widget] = style

			  local avgAngle = angle1 + (arcAngle / 2)
			  local rotation = (avgAngle * 180 / m_pi) + (flip and -45 or 45)
			  widget:setRotation(rotation)

			  local midX = (node1.x + node2.x) / 2
			  local midY = (node1.y + node2.y) / 2
			  widget:setMarginLeft(midX * SCALE)
			  widget:setMarginTop(midY * SCALE)
			  scaleDecoWidget(widget)

				widget = nil

				return
			end
		end

		local vX = (node2.x - node1.x) / SCALE
  		local vY = (node2.y - node1.y) / SCALE
  		local dist = m_sqrt(vX * vX + vY * vY)
  		local endS = dist / 256
  		local angle = (m_atan2(vY, vX) * 180 / m_pi)

  		local x = (node1.x + node2.x) / 2
  		local y = (node1.y + node2.y) / 2
  		local lineType = "Normal"
  		if node1.alloc and node2.alloc then
    		lineType = "Active"
  		elseif node1.alloc and not node2.alloc then
    		lineType = "Intermediate"
  		end

  		local style = "LineConnector" .. lineType
  		local widget = newTreeWidget(style, decoView)
  		widget:setId(node1.id .. "-" .. node2.id)
  		connectorWidgets[node1.id .. "-" .. node2.id] = widget
  		connectorStyles[widget] = style
  		widget:setMarginLeft(x * SCALE)
  		widget:setMarginTop(y * SCALE)
  		widget:setRotation(angle)
  		widget:setWidth(endS * 256 * SCALE)
  		scaleDecoWidget(widget)

		widget = nil

		return
	end

	local nodes = {}
	for _, node in pairs(treeData.nodes) do
		t_insert(nodes, node)
	end
	t_insert(jobs, slicedJob(nodes, function(node)
		if not nodeMap[node.id] then
			return -- a node not shown to this class (another line's section)
		end
		for _, otherId in pairs(node.out or {}) do
			local other = nodeMap[otherId]

			if other then
				t_insert(node.linkedId, otherId)
				t_insert(other.linkedId, node.id)

				-- the root's links are not drawn (its nodes sit on its ring); a class section's start draws its link
				local rootLink = (node.isStartNode and not node.line) or (other.isStartNode and not other.line)
				if not rootLink then
					-- a class start's link begins at the rim of its medallion, not under it
					local a, b = node, other
					if a.isStartNode or b.isStartNode then
						local st, o = a.isStartNode and a or b, a.isStartNode and b or a
						local dx, dy = o.x - st.x, o.y - st.y
						local len = m_sqrt(dx * dx + dy * dy)
						local r = START_RIM / len
						local rim = {id = st.id, x = st.x + dx * r, y = st.y + dy * r, alloc = st.alloc}
						if a.isStartNode then a = rim else b = rim end
					end
					BuildConnector(a, b)
				end
			end
		end
	end))

	return jobs
end

local function connectorOf(id1, id2)
	return connectorWidgets[id1 .. "-" .. id2] or connectorWidgets[id2 .. "-" .. id1]
end

-- restyle the connectors of a node after its (or its neighbours') allocation changed
local function refreshConnectors(node)
	for _, list in ipairs({node.out or {}, node.inputs or {}}) do
		for _, otherId in pairs(list) do
			local connector = connectorOf(node.id, otherId)

			if connector then
				local other = nodeMap[otherId]
				local lineType = "Normal"

				-- allocated on both ends: active; the allocation's edge, or a link of the plan (planner.lua): intermediate
				if node.alloc and other.alloc then
					lineType = "Active"
				elseif node.alloc or other.alloc or (node.planned and other.planned) then
					lineType = "Intermediate"
				end

				local style
				if node.groupX == other.groupX and node.orbit == other.orbit then
					local vX = other.x - node.x
					local vY = other.y - node.y
					local dist = m_sqrt(vX*vX + vY*vY)
					style = "Orbit" .. getOrbitType(node.orbit, dist) .. lineType
				else
					style = "LineConnector" .. lineType
				end

				if connectorStyles[connector] ~= style then
					connector.setStyle(connector, style)
					connectorStyles[connector] = style
				end
			end
		end
	end
end

-- the undirected links of the shown nodes (TreePlan.graph), built once per nodeMap
local shownGraph, shownGraphFor = nil, nil
local function treeGraph()
	if shownGraphFor ~= nodeMap then
		shownGraph, shownGraphFor = TreePlan.graph(nodeMap), nodeMap
	end
	return shownGraph
end

-- Shows an allocation on the built widgets: the given ids that connect to a start node through each other over the
-- undirected links (the server's check, passivetree_core reach), the rest unallocated. Only the nodes whose state
-- changes are touched: their widgets and connectors are updated by jobs a slice per frame (a few hundred style changes
-- cost ~0.25 s), the bonus list is recalculated once. blocked: the shown nodes cannot be taken back (saved on the server).
local function applyAllocation(ids, blocked)
	local starts = {}
	for id, node in pairs(nodeMap) do
		if node.isStartNode then
			starts[id] = true
		end
	end
	local target = TreePlan.connected(treeGraph(), ids, starts, function(id)
		return nodeMap[id] ~= nil
	end, function(id, set)
		local exclude = nodeMap[id].exclude
		return exclude ~= nil and set[exclude] == true
	end)

	local changed = {}
	allocNodes = {}
	for id, node in pairs(nodeMap) do
		local alloc = target[id] == true
		if node.alloc ~= alloc then
			node.alloc = alloc
			changed[#changed + 1] = node
		end
		if alloc then
			allocNodes[id] = node
		end
		node.blocked = (alloc and blocked) or nil
		local widget = nodeWidgets[id]
		if widget then
			widget.blocked = node.blocked
		end
	end

	queueJobs({
		slicedJob(changed, function(node)
			local widget = nodeWidgets[node.id]
			if widget and widget.isOn(widget) ~= node.alloc then
				widget.setOn(widget, node.alloc)
			end
		end),
		slicedJob(changed, refreshConnectors)
	})

	if #changed > 0 or not statsShown then
		statsShown = true
		calculateStats()
	end
	-- planner.lua: planned ids that are allocated now leave the plan; the planned marks follow the new allocation
	if plannerOnAllocation then
		plannerOnAllocation()
	end
end

local function applyPendingAllocation()
	local pending = pendingAlloc
	pendingAlloc = nil
	if pending then
		applyAllocation(pending.ids, pending.block)
	end
end

local function isBuilding()
	return jobIndex <= #jobs
end

-- runs queued jobs until the slice is used up, then continues on the next frame
function stepJobs()
	jobEvent = nil
	if not window then
		return
	end
	local queue = jobs
	buildSliceStart = nowMs()
	while jobIndex <= #queue do
		local ok, more = pcall(queue[jobIndex])
		if queue ~= jobs then
			return -- cancelled meanwhile
		end
		if not ok then
			g_logger.error("[Passive tree] building the tree failed: " .. tostring(more))
			more = false
		end
		if not more then
			jobIndex = jobIndex + 1
		end
		if sliceUsed() then
			break
		end
	end
	if jobIndex > #queue then
		jobs, jobIndex = {}, 1
	elseif not jobEvent then
		jobEvent = scheduleEvent(stepJobs, 1)
	end
end

function queueJobs(list)
	for _, job in ipairs(list) do
		jobs[#jobs + 1] = job
	end
	if not jobEvent and not syncBuild then
		jobEvent = scheduleEvent(stepJobs, 1)
	end
end

local function cancelBuild()
	if jobEvent then
		removeEvent(jobEvent)
		jobEvent = nil
	end
	jobs, jobIndex = {}, 1
	buildingFor = nil
	if buildingPanels then
		-- a build that never finished: its half-built panels are not a layer
		for _, panel in ipairs(buildingPanels) do
			panel:destroy()
		end
		buildingPanels = nil
	end
end

local function classOfKey(key)
	return tostring(key or ""):match("^[^|]*|(.*)$")
end

local function dropLayer(key)
	local layer = layers[key]
	layers[key] = nil
	if layer then
		layer.deco:destroy()
		layer.nodes:destroy()
	end
end

local function layerPanels()
	local deco = table.remove(spare, 1) or g_ui.createWidget("Panel", view)
	local nodes = table.remove(spare, 1) or g_ui.createWidget("Panel", view)
	for _, panel in ipairs({deco, nodes}) do
		panel:centerIn("parent")
		panel:setWidth(LIMIT_X)
		panel:setHeight(LIMIT_Y)
		-- where the view was dragged to (every child of the view moves together)
		panel:setMarginLeft(background:getMarginLeft())
		panel:setMarginTop(background:getMarginTop())
	end
	return deco, nodes
end

-- the widget states of the active layer from the node flags (alloc, planned, blocked) and the mastery tooltips
local function syncLayer()
	for id, node in pairs(nodeMap) do
		local widget = nodeWidgets[id]
		if widget then
			local on = node.alloc == true
			if widget:isOn() ~= on then
				widget:setOn(on)
			end
			local planned = node.planned == true and not on
			if widget:isChecked() ~= planned then
				widget:setChecked(planned)
			end
			widget.blocked = node.blocked
			if node.isMastery then
				setNodeTooltip(widget, node)
			end
			applyTreeNodeBorder(widget) -- the Stats panel may have opened or closed while this layer was hidden
		end
	end
	for _, node in pairs(nodeMap) do
		refreshConnectors(node)
	end
end

-- planner.lua and search.lua mark the new widgets (a layer was built or shown)
local function afterWidgetsReady()
	if plannerRefresh then
		plannerRefresh()
	end
	if refreshTreeSearch then
		refreshTreeSearch()
	end
end

local function startBuild(key)
	cancelBuild()
	local current = builtFor and layers[builtFor]
	if current then
		current.deco:setVisible(false)
		current.nodes:setVisible(false)
	end
	builtFor = nil
	for other in pairs(layers) do
		if classOfKey(other) ~= classOfKey(key) then
			dropLayer(other)
		end
	end
	local cached = layers[key]
	if cached then
		-- a zoom level built before: show it, no widget is created
		local started = nowMs()
		decoView, nodesView = cached.deco, cached.nodes
		nodeWidgets, connectorWidgets, connectorStyles = cached.nodeWidgets, cached.connectorWidgets, cached.connectorStyles
		layerClock = layerClock + 1
		cached.used = layerClock
		syncLayer()
		decoView:setVisible(true)
		nodesView:setVisible(true)
		setTreeLoading(false)
		builtFor = key
		treeStats.reuses = treeStats.reuses + 1
		applyPendingAllocation()
		afterWidgetsReady()
		treeStats.lastSwitchMs = nowMs() - started
		return
	end
	local count, oldest = 0, nil
	for other, layer in pairs(layers) do
		count = count + 1
		if not oldest or layer.used < layers[oldest].used then
			oldest = other
		end
	end
	if count >= MAX_LAYERS and oldest then
		dropLayer(oldest)
	end
	decoView, nodesView = layerPanels()
	buildingPanels = {decoView, nodesView}
	buildingFor = key
	statsShown = false
	decoView:setVisible(false)
	nodesView:setVisible(false)
	setTreeLoading(true)
	buildSliceStart = nowMs()
	local started, before = nowMs(), treeStats.widgets
	local list = buildTree()
	list[#list + 1] = function()
		layerClock = layerClock + 1
		layers[buildingFor] = {key = buildingFor, deco = decoView, nodes = nodesView, nodeWidgets = nodeWidgets,
			connectorWidgets = connectorWidgets, connectorStyles = connectorStyles, used = layerClock}
		buildingPanels = nil
		builtFor = buildingFor
		buildingFor = nil
		decoView:setVisible(true)
		nodesView:setVisible(true)
		setTreeLoading(false)
		-- lay the map out again now that its widgets exist: on the first open the view had no size yet when the
		-- build started, and the canvas stayed blank until the next zoom (UI audit 16)
		if view and not view:isDestroyed() then
			view:updateLayout()
		end
		treeStats.builds = treeStats.builds + 1
		treeStats.lastBuildMs = nowMs() - started
		treeStats.lastBuildWidgets = treeStats.widgets - before
		applyPendingAllocation()
		afterWidgetsReady()
		return false
	end
	queueJobs(list)
	stepJobs()
end

-- show the allocation `ids` once the widgets for the current zoom and vocation exist (built if needed, over frames)
local function showAllocation(ids, blocked)
	if not window then
		return
	end
	pendingAlloc = {ids = ids or {}, block = blocked}
	local key = treeKey()
	if buildingFor then
		if buildingFor == key then
			return -- the running build applies it
		end
	elseif builtFor == key then
		applyPendingAllocation()
		return
	end
	startBuild(key)
end

-- buildshare.lua: shows a build preview the same way sendNodes shows the saved allocation (masteries: the preview's
-- [{id, choice}]); the planner is closed while a preview is shown
local previewShown = false
function showTreeAllocation(ids, blocked, masteries)
	changesPending = false
	previewShown = true
	if plannerReset then
		plannerReset()
	end
	if masteries then
		savedMasteries = masteryMap(masteries)
	end
	showAllocation(ids, blocked)
end

function isTreePreviewShown()
	return previewShown
end

-- ------------------------------------------------------------------------------------------------ for planner.lua,
-- search.lua and viewother.lua
function masteryMap(list)
	local out = {}
	for _, m in pairs(type(list) == "table" and list or {}) do
		local id, choice = tonumber(type(m) == "table" and m.id), tonumber(type(m) == "table" and m.choice)
		if id and choice then
			out[id] = choice
		end
	end
	return out
end

function getTreeNodeMap()
	return nodeMap
end

-- the per-class node variant shown (keystones 621 / 624)
function getTreeVariant()
	return getPlayerVocation()
end

-- the variant key one node is read with: a plain node the saved tree's lane (O305), else getTreeVariant (search.lua)
function getTreeNodeVariant(node)
	return TreeLanes.variantKey(node, getPlayerVocation(), getTreeLaneKey())
end

function getTreeNodeWidget(id)
	return nodeWidgets[id]
end

function getTreeAllocated()
	return allocNodes
end

-- the ids the server saved (a set; see savedIds); empty while another character's tree is shown
function getTreeSaved()
	if viewing then
		return {}
	end
	return savedIds
end

function getTreeFreePoints()
	return pointsOwned
end

function isTreeBusy()
	return isBuilding() or buildingFor ~= nil
end

function isTreeReadOnly()
	return viewing ~= nil
end

function getTreeViewing()
	return viewing
end

-- the saved effect of a mastery (the inspected character's while one is shown)
function getSavedMastery(id)
	if viewing then
		return viewing.masteries[id]
	end
	return savedMasteries[id]
end

-- the effect shown for a mastery: the planned choice, else the saved one
function getChosenMastery(id)
	local planned = plannerChoice and plannerChoice(id)
	return planned or getSavedMastery(id)
end

-- a node's widget and links after its planned flag (or chosen effect) changed
function refreshTreeNode(node)
	local widget = nodeWidgets[node.id]
	if widget then
		local planned = node.planned == true and not node.alloc
		if widget:isChecked() ~= planned then
			widget:setChecked(planned)
		end
		if node.isMastery then
			setNodeTooltip(widget, node)
		end
	end
	refreshConnectors(node)
end

-- centre the view on a node (search.lua): every child of the view moves together, within the drag limits
function panTreeTo(node)
	if not view or not node or not node.x then
		return
	end
	local x = math.max(-LIMIT_X / 4, math.min(LIMIT_X / 4, -node.x * SCALE))
	local y = math.max(-LIMIT_Y / 4, math.min(LIMIT_Y / 4, -node.y * SCALE))
	for _, child in pairs(view:getChildren()) do
		child:setMarginLeft(x)
		child:setMarginTop(y)
	end
end

-- viewother.lua: show another character's tree (data = {name, cls, line, vocation, nodes, masteries}) or, with nil,
-- the own tree again (the last sendNodes that arrived meanwhile, else a fresh one)
local ownNodes = nil
function setTreeViewing(data)
	if data then
		viewing = {name = data.name, cls = data.cls, line = data.line, vocation = data.vocation, lane = type(data.lane) == "string" and data.lane or nil, nodes = data.nodes or {},
			masteries = masteryMap(data.masteries)}
		showAllocation(viewing.nodes, true)
		return
	end
	if not viewing then
		return
	end
	viewing = nil
	if ownNodes then
		local data = ownNodes
		ownNodes = nil
		updateNodes(data)
	else
		showAllocation({}, true)
		sendAction("requestNodesUnlocked")
	end
end

local function allocatedIds()
	if pendingAlloc then
		return pendingAlloc.ids -- not shown yet (a build is running): the allocation it will show
	end
	local ids = {}
	for id, node in pairs(allocNodes) do
		if not node.isStartNode then
			ids[#ids + 1] = id
		end
	end
	return ids
end

-- build again for the current zoom and vocation, keeping the shown allocation
function rebuildTree()
	builtFor = nil
	showAllocation(allocatedIds(), true)
end

-- synchronous full build (kept for callers outside the module); the window itself builds in slices
function createNodes()
	cancelBuild()
	for key in pairs(layers) do
		dropLayer(key)
	end
	decoView, nodesView = layerPanels()
	syncBuild = true
	local ok, err = pcall(function()
		for _, job in ipairs(buildTree()) do
			while job() do
			end
		end
	end)
	syncBuild = false
	if not ok then
		error(err)
	end
	builtFor = treeKey()
	layerClock = layerClock + 1
	layers[builtFor] = {key = builtFor, deco = decoView, nodes = nodesView, nodeWidgets = nodeWidgets,
		connectorWidgets = connectorWidgets, connectorStyles = connectorStyles, used = layerClock}
	decoView:setVisible(true)
	nodesView:setVisible(true)
	setTreeLoading(false)
end

function onExtendedOpcode(protocol, code, buffer)
	if not g_game.isOnline() then
		return
	end

	local json_status, json_data = pcall(function ()
		return json.decode(buffer)
	end)

	if not json_status then
		g_logger.error("[Passive tree Bar] JSON error: " .. tostring(buffer))

		return false
	end

	local action = json_data.action
	local data = json_data.data

	if action == "sendPoints" then
		pointsOwned = data
		updatePoints(0)
		-- the top menu's Passive Tree card shows the free points (client_chaos_topbar): tell it they changed
		pcall(function()
			local top = modules.client_chaos_topbar
			if top and top.ChaosTopBar and top.ChaosTopBar.refresh then
				top.ChaosTopBar.refresh()
			end
		end)
	elseif action == "sendMessage" then
		sendMessageBox(data.title, data.message)
	elseif action == "sendNodes" then
		updateNodes(data)
	elseif action == "paragonState" then
		onParagonState(data) -- paragon.lua
	elseif ChaosTreeHandlers and ChaosTreeHandlers[action] then
		ChaosTreeHandlers[action](data) -- buildshare.lua, respec.lua
	end

	return
end

function updateNodes(data)
	if requestTreeTotals and not viewing then
		requestTreeTotals(400) -- totals.lua: the allocation changed
	end
	if viewing then
		ownNodes = data -- shown when the inspected tree is closed
		return
	end
	previewShown = false
	savedMasteries = masteryMap(data.masteries)
	savedIds = {}
	for _, raw in pairs(type(data.nodes) == "table" and data.nodes or {}) do
		local id = tonumber(raw)
		if id then
			savedIds[id] = true
		end
	end
	-- the keystone cap and the counter (O447)
	keystoneMax = TreeKeystones.max(data.keystoneMax)
	refreshTreeKeystones()
	if type(data.vocation) == "string" then
		serverVocation = data.vocation
	end
	serverLane = type(data.lane) == "string" and data.lane or nil
	if type(data.cls) == "string" then
		serverClass = data.cls
	end
	if type(data.line) == "string" then
		serverLine = data.line
	end
	currentPreset = data.preset
	currentSelected = currentPreset

	-- data.presetsTable: the server's preset slots; the old preset panel went (UI revamp batch 8), Loadouts keeps builds
	-- one pass over the built widgets (built first, over a few frames, when the zoom or the vocation changed)
	changesPending = false
	showAllocation(data.nodes, true)
	return
end

ISUPDATINGLOCAL = false

-- rebuild for the current zoom, keeping the shown allocation (every shown node blocked, as before)
function updateLocal()
	showAllocation(allocatedIds(), true)
end

-- a left click on a node: the planner (planner.lua) plans the path to it, takes a planned node out, or opens the choice
-- of a mastery; nothing is sent before Apply
function onClickNode(widget)
	if isBuilding() or viewing then
		return false
	end
	local node = nodeMap[tonumber(widget.getId(widget))]
	if not node then
		return false
	end
	return plannerClick(node)
end

function canAllocate(node)
	if node.locked then
		sendMessageBox(tr("Error Allocating node"), tr("This node belongs to another class."))

		return false
	end

	if allocNodes[node.exclude] then
		sendMessageBox(tr("Error Allocating node"), tr("You can not allocate 2 big nodes of the same path"))

		return false
	end

	slot1 = pairs
	slot2 = node.out or {}

	for _, otherId in slot1(slot2) do
		local other = nodeMap[otherId]

		if other and other.alloc then
			return true
		end
	end

	slot1 = pairs
	slot2 = node.inputs or {}

	for _, otherId in slot1(slot2) do
		local other = nodeMap[otherId]

		if other and other.alloc then
			return true
		end
	end

	return false
end

-- a node next to a start node (the root, or the line's class section start): it connects on its own
function isStartLink(id)
	local node = nodeMap[id]
	if not node then
		return false
	end
	for _, list in ipairs({node.out or {}, node.inputs or {}}) do
		for _, otherId in pairs(list) do
			local other = nodeMap[otherId]
			if other and other.isStartNode then
				return true
			end
		end
	end
	return false
end

function hasPathToStart(node, visited)
	if visited[node.id] then
		return false
	end

	visited[node.id] = true
	slot2 = pairs
	slot3 = node.out or {}

	for _, otherId in slot2(slot3) do
		local other = nodeMap[otherId]

		if other and other.alloc and ((isStartLink(otherId)) or hasPathToStart(other, visited)) then
			return true
		end
	end

	slot2 = pairs
	slot3 = node.inputs or {}

	for _, otherId in slot2(slot3) do
		local other = nodeMap[otherId]

		if other and other.alloc and ((isStartLink(otherId)) or hasPathToStart(other, visited)) then
			return true
		end
	end

	return false
end

function canUnAllocate(node)
	node.alloc = false
	allocNodes[node.id] = nil
	slot1 = pairs
	slot2 = node.out or {}

	for _, otherId in slot1(slot2) do
		local other = nodeMap[otherId]

		if other and other.alloc and not other.isStartNode then
			if isStartLink(otherId) then
				node.alloc = true
				allocNodes[node.id] = node

				return true
			end

			if not hasPathToStart(other, {}) then
				node.alloc = true
				allocNodes[node.id] = node

				return false
			end
		end
	end

	slot1 = pairs
	slot2 = node.inputs or {}

	for _, otherId in slot1(slot2) do
		local other = nodeMap[otherId]

		if other and other.alloc and not other.isStartNode then
			if isStartLink(otherId) then
				node.alloc = true
				allocNodes[node.id] = node

				return true
			end

			if not hasPathToStart(other, {}) then
				node.alloc = true
				allocNodes[node.id] = node

				return false
			end
		end
	end

	for id, other in pairs(allocNodes) do
		if not other.isStartNode and hasPathToStart(other, {}) then
			node.alloc = true
			allocNodes[node.id] = node

			return true
		end
	end

	if isStartLink(node.id) then
		node.alloc = true
		allocNodes[node.id] = node

		return true
	end

	node.alloc = true
	allocNodes[node.id] = node

	return false
end

function getOrbitType(orbit, dist, nodeId)
	local orbitType = orbit
	dist = math.floor(dist)

	if orbitType == 4 and dist < SCALE/120 then
		orbitType = 3
	elseif orbitType == 1 and SCALE/80 < dist then
		orbitType = 6
	elseif orbitType ~= 4 and SCALE/80 < dist then
		orbitType = 5
	end

	return orbitType
end

function onDragEnter(widget, mousePos)
	local childCount = widget.getChildCount(widget)

	for i = 1, childCount, 1 do
		local child = widget.getChildByIndex(widget, i)
		child.hotSpot = {
			x = mousePos.x - child.getMarginLeft(child),
			y = mousePos.y - child.getMarginTop(child)
		}
	end

	return true
end

function onDragLeave(widget)
	return true
end

function onDragMove(widget, mousePos, mouseMoved)
	local childCount = widget.getChildCount(widget)

	for i = 1, childCount, 1 do
		local child = widget.getChildByIndex(widget, i)
		local offsetX = mousePos.x - child.hotSpot.x
		local offsetY = mousePos.y - child.hotSpot.y

		if offsetX < -LIMIT_X/4 then
			offsetX = -LIMIT_X/4
		end

		if offsetY < -LIMIT_Y/4 then
			offsetY = -LIMIT_Y/4
		end

		if LIMIT_X/4 < offsetX then
			offsetX = LIMIT_X/4
		end

		if LIMIT_Y/4 < offsetY then
			offsetY = LIMIT_Y/4
		end

		child.setMarginLeft(child, offsetX)
		child.setMarginTop(child, offsetY)
	end

	return
end

-- Info & Bonuses as tall as its lines, up to the search bar (TreeToolbar.statsHeight). The style's 300 (240 under
-- $mobile) cut the last line at both tour sizes; a desktop of 960 x 540 does not take $mobile, so it is sized here.
local STATS_MIN_HEIGHT, STATS_GAP = 120, 8
function fitStats()
	if not window or window:isDestroyed() then
		return
	end
	local stats = window:recursiveGetChildById("stats")
	if not stats or stats.folded then
		return
	end
	local labels = stats:recursiveGetChildById("labels")
	local search = window:getChildById("searchBar")
	if not labels or not search then
		return
	end
	local content, n = 0, 0
	for _, child in ipairs(labels:getChildren()) do
		if child:isVisible() then
			content = content + child:getHeight() + child:getMarginTop() + child:getMarginBottom()
			n = n + 1
		end
	end
	if n > 1 then
		content = content + 2 * (n - 1) -- the list's spacing (passivetree.otui labels layout)
	end
	local chrome = stats:getHeight() - labels:getHeight()
	local h = TreeToolbar.statsHeight(content, chrome, stats:getY(), search:getY(), STATS_GAP, STATS_MIN_HEIGHT)
	if h > 0 and h ~= stats:getHeight() then
		stats:setHeight(h)
	end
end

-- Info & Bonuses folds down to its button and opens again, sized to its lines
function toggleStats()
	local stats = window:recursiveGetChildById("stats")
	local button = stats:getChildById("statsToggle")
	local list = stats:getChildById("statsList")
	if stats.folded then
		stats:setHeight(stats.folded)
		stats.folded = nil
		list:setVisible(true)
		fitStats()
	else
		stats.folded = stats:getHeight()
		list:setVisible(false)
		stats:setHeight(button:getHeight())
	end
end

function onSelectSpell()
	calculateStats()

	return
end

function onSpellLevelChange(widget, value)
	calculateStats()

	return
end

-- the summed stats of the allocated nodes (planned: of the planner's nodes instead); a mastery gives its chosen effect
function getSkillTreeBonuses(planned)
	local nodes = {}

	if planned then
		nodes = plannerIds and plannerIds() or {}
	else
		for k, v in pairs(allocNodes) do
			table.insert(nodes, k)
		end
	end

	local bonusTable = {}

	for k, id in pairs(nodes) do
		local node = nodeMap[id]

		if node then
			local vocationNode = nodeVariant(node)
			local customStats = (vocationNode and vocationNode.customStats) or node.customStats
			if node.isMastery then
				local effect = (node.masteries or {})[getChosenMastery(id) or 0]
				customStats = effect and effect.customStats or nil
			end

			if customStats then
				for name, value in pairs(customStats) do
					if not bonusTable[name] then
						bonusTable[name] = value
					else
						bonusTable[name] = bonusTable[name] + value
					end
				end
			end
		end
	end

	return bonusTable
end

-- the class text at the top of "Info & Bonuses" (by class key, the server's sendNodes `cls`): what the class plays as and
-- where its keystones are (short lines: the panel is narrow)
local function special(title, color, lines)
	-- built when the panel opens (the language may have changed since the module loaded): TreeText.lines translates
	return function()
		local shown = TreeText.lines(lines)
		return { { { title .. ":", color, "\n" .. table.concat(shown, "\n"), "#f0e4d0" }, height = 14 * (#shown + 1) + 4 } }
	end
end

local vocationSpecials = {
	warrior = special("Warrior", "#d9743a", {"Melee, heavy armour, the most health.", "Keystones: Cleaving Arc, Bulwark.", "Class section (top left): Juggernaut", "and Berserker paths after ascension.", "Ascends: Juggernaut or Berserker."}),
	juggernaut = special("Juggernaut", "#d9743a", {"The tank: taunts, damage reduction,", "shield block. Keystones: Immovable,", "Bulwark. Class section (top left),", "keystone Unbroken Line."}),
	berserker = special("Berserker", "#d9743a", {"Two-handed area damage, rage as", "health drops. Keystones: Cleaving Arc,", "Undying Rage. Class section (top left),", "keystone Open Veins."}),
	ranger = special("Ranger", "#6fbf5a", {"Bows and crossbows. Keystones:", "Ricochet, Deadeye.", "Class section (top left): Deadeye", "and Beastmaster paths after ascension.", "Ascends: Deadeye or Beastmaster."}),
	deadeye = special("Deadeye", "#6fbf5a", {"The top single-target damage.", "Keystones: Hunter's Focus,", "Deadeye. Class section (top left),", "keystone Lone Mark."}),
	beastmaster = special("Beastmaster", "#6fbf5a", {"Companions beside you, bow with", "arrow splash. Keystones: Ricochet,", "Pack Alpha. Class section (top left),", "keystone Wolfbond."}),
	mystic = special("Mystic", "#5a9be0", {"Spells, wands and rods. Keystones:", "Arcane Echo, Elemental Overload.", "Class section (top left): Elementalist", "and Illusionist paths after ascension.", "Ascends: Elementalist or Illusionist."}),
	elementalist = special("Elementalist", "#5a9be0", {"The top area damage. Keystones:", "Arcane Echo, Elemental Overload.", "Class section (top left),", "keystone Convergence."}),
	illusionist = special("Illusionist", "#5a9be0", {"The best healer, party attack buffs.", "Keystones: Shared Phantasm,", "Inspiring Illusion. Class section", "(top left), keystone Phantom Double."}),
	thief = special("Thief", "#a77be0", {"Light blades, shurikens, stealth.", "Class section (top left): Ninja", "and Samurai paths after ascension.", "Line keystone: Blackblood Creed.", "Wrath / Resolve: Shadow Twin,", "Viper's Verdict."}),
	ninja = special("Ninja", "#a77be0", {"Dual daggers, evasion, shadow.", "Class section (top left), keystone", "Living Shadow; Blackblood Creed;", "Shadow Twin, Viper's Verdict."}),
	samurai = special("Samurai", "#a77be0", {"Duelist off-tank: parries, counters,", "taunts. Class section (top left),", "keystone Way of the Blade;", "Blackblood Creed; Shadow Twin,", "Viper's Verdict."}),
	necromancer = special("Necromancer", "#4fc2b0", {"Skeletons, curses and corpses.", "Class section (top left): Lich and", "Bone Lord paths after ascension.", "Line keystone: Covenant of the Grave.", "Wrath / Resolve: Corpse Detonation,", "Reaper's Toll."}),
	lich = special("Lich", "#4fc2b0", {"Curses, rot, life drain, one shade.", "Class section (top left), keystone", "Hoarded Souls; Covenant of the Grave;", "Corpse Detonation, Reaper's Toll."}),
	bonelord = special("Bone Lord", "#4fc2b0", {"The army, the Bone Golem, a banner.", "Class section (top left), keystone", "Bone Colossus; Covenant of the Grave;", "Corpse Detonation, Reaper's Toll."}),
	monk = special("Monk", "#e0b84a", {"Unarmed strikes build chi, finishers", "spend it. Class section (top left):", "Shadowfist and Iron Sage paths.", "Line keystone: Scarred Discipline.", "Wrath / Resolve: Seventh Palm,", "Piercing Palm."}),
	shadowfist = special("Shadowfist", "#e0b84a", {"Single-target burst, focus crits.", "Class section (top left), keystone", "Hundred Hands; Scarred Discipline;", "Seventh Palm, Piercing Palm."}),
	ironsage = special("Iron Sage", "#e0b84a", {"Chi healer: Kindled Breath, Mantra,", "Chi Ward. Class section (top left),", "keystone Flowing Mercy; Scarred", "Discipline; Overgrowth (Wrath);", "Piercing Palm (Resolve)."}),
	templar = special("Templar", "#f0e0a0", {"Holy melee, shield, a defence aura.", "Class section (top left): Inquisitor", "and Sentinel paths after ascension.", "Line keystone: Penitent's Wrath.", "Wrath / Resolve: Radiant Rebuke,", "Dawnchain."}),
	inquisitor = special("Inquisitor", "#f0e0a0", {"Holy area damage, Judgement, Zealotry.", "Class section (top left), keystone", "Divine Verdict; Penitent's Wrath;", "Radiant Rebuke, Dawnchain."}),
	sentinel = special("Sentinel", "#f0e0a0", {"Tank-support, the strongest aura.", "Class section (top left), keystone", "Bastion; Penitent's Wrath; Radiant", "Rebuke (Wrath); Thorns (Resolve)."})
}


-- a section heading of the Info & Bonuses list: a kit separator line and the heading in the title font, in place of
-- the "-------- NAME --------" text lines (UI audit 16). `label` is the InfoLabel already made for the heading.
function addInfoHeading(labels, label, text)
	local line = g_ui.createWidget("ChaosKitSeparator", labels)
	if line then
		line:setMarginTop(4)
		labels:moveChildToIndex(line, labels:getChildIndex(label))
	end
	label:setText(text)
	label:setFont("chaos-heading-14px")
	label:setColor("#ec8233") -- ChaosKit accent
end

function calculateStats()
	local bonuses = getSkillTreeBonuses()
	local bonusText = getCustomStatString(bonuses, true)
	local stats = window:recursiveGetChildById("stats")
	local labels = stats.recursiveGetChildById(stats, "labels")

	labels.destroyChildren(labels)

	if vocationSpecials[getPlayerClass() or ""] then
		for _, sp in pairs(vocationSpecials[getPlayerClass()]()) do
			local label = g_ui.createWidget("InfoLabel", labels)

			label.setColoredText(label, sp[1])
			-- InfoLabel grows to its wrapped lines (text-vertical-auto-resize); the fixed height only without it
			if not label.setTextVerticalAutoResize then
				label.setHeight(label, sp.height)
			end
		end
	end

	local label = g_ui.createWidget("InfoLabel", labels)

	addInfoHeading(labels, label, tr("Current bonuses"))

	for k, v in pairs(bonusText) do
		label = g_ui.createWidget("InfoLabel", labels)

		label:setText(v)
	end
	-- a tree with no node yet: a line under the heading, not an empty section (1280 x 720 review)
	if next(bonusText) == nil then
		label = g_ui.createWidget("InfoLabel", labels)
		label:setText(tr("None yet: take a node of the tree to get its bonus."))
		label:setColor("#9b8c77") -- text.muted
	end

	-- the planner's nodes (planner.lua): what Apply would add
	local plannedIds = plannerIds and plannerIds() or {}
	if #plannedIds > 0 then
		label = g_ui.createWidget("InfoLabel", labels)
		addInfoHeading(labels, label, tr("Planned (%d)", #plannedIds))
		for _, v in pairs(getCustomStatString(getSkillTreeBonuses(true), true)) do
			label = g_ui.createWidget("InfoLabel", labels)
			label:setText(v)
			label:setColor("#7fd8ff") -- tree.planned
		end
	end

	-- Paragon track (paragon.lua): the applied bonuses, added on top of the tree's by the server (not of an inspected tree)
	local paragon = not viewing and getParagonState and getParagonState()
	if paragon then
		label = g_ui.createWidget("InfoLabel", labels)
		addInfoHeading(labels, label, tr("Paragon"))
		local lines = ParagonMath.bonusLines(paragon)
		if not paragon.unlocked then
			lines = {tr("Unlocks at level %d.", paragon.startLevel or 1000)}
		elseif #lines == 0 then
			lines = {tr("%d Paragon points to spend (Paragon button).", paragon.free or 0)}
		elseif (paragon.free or 0) > 0 then
			table.insert(lines, tr("%d unspent Paragon points.", paragon.free))
		end
		for _, line in ipairs(ParagonMath.masteryLines(paragon)) do
			table.insert(lines, line)
		end
		for _, line in ipairs(lines) do
			label = g_ui.createWidget("InfoLabel", labels)
			label:setText(line)
		end
	end

	-- raw against effective values (soft caps) and the critical chance / damage including gear (totals.lua, O146)
	local totalLines = not viewing and treeTotalsLines and treeTotalsLines() or {}
	if #totalLines > 0 then
		label = g_ui.createWidget("InfoLabel", labels)
		addInfoHeading(labels, label, tr("Totals (raw -> effective)"))
		for _, line in ipairs(totalLines) do
			label = g_ui.createWidget("InfoLabel", labels)
			label:setText(line.text)
			label:setColor(line.color)
		end
	end

	-- a wrapped line grows to its lines a frame later (the engine wraps on the label's geometry event), after the list
	-- laid out its rows and set its scroll range: the last line was half cut at the bottom (UI tour 2026-12-10). Each
	-- line lays the list out again when its height changes, so the rows move down and the range reaches the last line.
	for _, child in ipairs(labels:getChildren()) do
		child.onGeometryChange = function(self, oldRect, newRect)
			if oldRect and newRect and oldRect.height == newRect.height then return end
			local parent = self:getParent()
			if parent and not parent:isDestroyed() then parent:updateLayout() end
			fitStats()
		end
	end
	labels:updateLayout()
	fitStats()

	return
end

function destroy()
	stopTreeAltPoll()
	setTreeCover(false)
	serverVocation, serverLane = nil, nil -- the next character may have another class
	serverClass, serverLine = nil, nil
	destroyParagon() -- paragon.lua
	if destroyTreeTotals then
		destroyTreeTotals() -- totals.lua
	end
	destroyTrials() -- trials.lua
	if destroyBuildTools then
		destroyBuildTools() -- buildtools.lua: the Build window goes with the tree window
	end
	cancelBuild()
	builtFor = nil
	pendingAlloc = nil
	layers, spare = {}, {} -- the panels go with the window
	viewing, savedMasteries, savedIds = nil, {}, {}
	if destroyPlanner then
		destroyPlanner() -- planner.lua
	end
	allocNodes = {}
	nodeWidgets = {}
	connectorWidgets = {}
	connectorStyles = {}
	if window then
		view = nil
		decoView = nil
		nodesView = nil
		background = nil
		treeData = {}

		window:destroy()

		window = nil
		pointsOwned = 0

		g_extendedtooltip.hide()
	end

	return
end

function show()
	SCALE = SCALE_MAX

	if not window then
		return
	end
	if viewing and closeOtherTree then
		closeOtherTree() -- viewother.lua: the own tree again
	end

	sendAction("requestPoints")
	sendAction("requestNodesUnlocked")
	sendAction("paragonRequest")
	if requestTreeJewels then
		requestTreeJewels() -- treejewels.lua: the carried jewels and the set ones
	end
	if requestTreeTotals then
		requestTreeTotals(350) -- totals.lua
	end
	if requestStatInfo then
		requestStatInfo() -- statinfo.lua
	end
	setTreeCover(true)
	window:show()
	window:raise()
	window:focus()
	startTreeAltPoll()
	layoutTreeToolbar()
	-- The widgets are kept between openings: the tree shows the allocation it had (rebuilt only when the zoom went back
	-- to the default) until the server's sendNodes, which then changes only the nodes that differ. Before the first
	-- sendNodes the vocation (keystone icons) is not known, so the first build waits for it instead of building twice.
	if not builtFor then
		setTreeLoading(true)
	end
	if serverVocation then
		showAllocation(allocatedIds(), true)
	else
		scheduleEvent(function()
			if window and window:isVisible() and not builtFor and not isBuilding() then
				showAllocation({}, true)
			end
		end, 1000)
	end
	for _, child in pairs(view:getChildren()) do
		child.setMarginLeft(child, STARTOFFSET.x)
		child.setMarginTop(child, STARTOFFSET.y)
	end

	return
end

function hide()
	if not window then
		return
	end

	stopTreeAltPoll()
	if closeBuildTools then
		closeBuildTools() -- buildtools.lua: the Build window (Auto build, Build Code, Trends, Stats)
	end
	closeParagon()
	closeTrials()
	if closeAutoBuild then
		closeAutoBuild() -- autobuild.lua
	end
	if closeStatInfo then
		closeStatInfo() -- statinfo.lua
	end
	if closeMasteryChoice then
		closeMasteryChoice() -- planner.lua
	end
	if viewing and closeOtherTree then
		closeOtherTree() -- viewother.lua
	end
	window:hide()
	setTreeCover(false)

	if messageBox then
		messageBox:destroy()

		messageBox = nil
	end

	return
end

function sendAction(action, data)
	if not g_game.getFeature(GameExtendedOpcode) then
		return
	end

	local protocolGame = g_game.getProtocolGame()

	if data == nil then
		data = {}
	end

	if protocolGame then
		protocolGame.sendExtendedJSONOpcode(protocolGame, CODE_SKILLTREE, {
			action = action,
			data = data
		})
	end

	return
end

-- Apply: the planner's whole plan in one planApply request (planner.lua)
function applyPoints()
	if viewing then
		return
	end
	plannerApply()
end

function refund()
	sendAction("refund")

	return
end

function updatePoints(value)
	pointsOwned = pointsOwned + value

	setTreePointsText()
	if plannerUpdateBar then
		plannerUpdateBar() -- planner.lua: the plan's cost against the free points
	end

	return
end

local zoomFrom = nil -- the SCALE before the last zoom step (updateZoom)
SCALE_CHANGE = 0.70
SCALE_MAX = 0.7
SCALE_MIN = 0.4
SCALE = SCALE_MAX

function zoomLess()
	if SCALE <= SCALE_MIN then
		window.zoomLess:setEnabled(false)
		return
	end

	window.zoomLess:setEnabled(true)
	zoomFrom = SCALE
	SCALE = SCALE * SCALE_CHANGE

	updateZoom()
end

function zoomPlus()
	if SCALE_MAX <= SCALE then
		window.zoomPlus:setEnabled(false)
		return
	end

	window.zoomPlus:setEnabled(true)
	zoomFrom = SCALE
	SCALE = SCALE / SCALE_CHANGE

	updateZoom()
end

-- the widgets are built (and sized) for the new SCALE by updateLocal, a slice per frame (or a cached zoom level is
-- shown); the view keeps the same point of the tree in its centre
function updateZoom()
	if view and zoomFrom and zoomFrom > 0 then
		local ratio = SCALE / zoomFrom
		for _, child in pairs(view:getChildren()) do
			local x = math.max(-LIMIT_X / 4, math.min(LIMIT_X / 4, child:getMarginLeft() * ratio))
			local y = math.max(-LIMIT_Y / 4, math.min(LIMIT_Y / 4, child:getMarginTop() * ratio))
			child:setMarginLeft(x)
			child:setMarginTop(y)
		end
	end
	updateLocal()
	return
end

function reset()
	if messageBox then
	  messageBox:destroy()
	  messageBox = nil
	end

	local player = g_game.getLocalPlayer()
	local level  = player and player:getLevel() or 1
	local cost   = level * 250

	local text = tr("You are about to reset your passive tree for %d gold coins (Level: %d x 250 gold per level). Proceed?",
	  cost, level)
	if respecResetText then
	  text = respecResetText() -- respec.lua: the server's price (respecInfo)
	end

	local function okFunc()
	  sendAction("resetPreset", currentSelected)
	  sendAction("requestPoints")
	  messageBox:destroy()
	  messageBox = nil
	end

	local function cancelFunc()
	  messageBox:destroy()
	  messageBox = nil
	end

	messageBox = displayGeneralBox(
	  tr("Reset Warning"),
	  text,
	  {
		{ text = tr("Ok"),     callback = okFunc },
		{ text = tr("Cancel"), callback = cancelFunc },
		anchor = AnchorHorizontalCenter
	  },
	  okFunc
	)
  end


function sendMessageBox(title, message)
	if messageBox then
		messageBox:destroy()

		messageBox = nil
	end

	local function okFunc()
		messageBox:destroy()

		messageBox = nil

		return
	end

	messageBox = displayGeneralBox(title, message, {
		{
			text = tr("Ok"),
			callback = okFunc
		},
		anchor = AnchorHorizontalCenter
	}, okFunc)

	return
end

-- keystone stats (nodes 621 and 624, one pair per class since 2026-10-20: the Iron Sage Overgrowth and Piercing Palm,
-- the Sentinel Radiant Rebuke and Thorns; and the keystones of the class sections); effects on the server in passivetree_keystones.lua and the class scripts (class_tree.lua)
KEYSTONE_NAMES = {
	ksCleavingArc = "Cleaving Arc", ksBulwark = "Bulwark", ksRicochet = "Ricochet", ksDeadeye = "Deadeye",
	ksArcaneEcho = "Arcane Echo", ksOverload = "Elemental Overload", ksOvergrowth = "Overgrowth", ksThorns = "Thorns",
	ksSharedPhantasm = "Shared Phantasm", ksInspiringIllusion = "Inspiring Illusion",
	ksImmovable = "Immovable", ksUndyingRage = "Undying Rage", ksHuntersFocus = "Hunter's Focus", ksPackAlpha = "Pack Alpha",
	ksLivingShadow = "Living Shadow", ksWayOfTheBlade = "Way of the Blade", ksHoardedSouls = "Hoarded Souls",
	ksBoneColossus = "Bone Colossus", ksHundredHands = "Hundred Hands", ksFlowingMercy = "Flowing Mercy",
	ksDivineVerdict = "Divine Verdict", ksBastion = "Bastion",
	ksBlackbloodCreed = "Blackblood Creed", ksGraveCovenant = "Covenant of the Grave",
	ksScarredDiscipline = "Scarred Discipline", ksPenitentWrath = "Penitent's Wrath",
	-- the build archetype keystones (server archetypes_config.lua; docs/BUILDS.md)
	arPyreOath = "Pyre Oath", arSanguine = "Sanguine Covenant", arThornbound = "Thornbound Oath",
	arOpenHand = "Open Hand Creed", arContagion = "Contagion Rite", arCascade = "Cascade Edge",
	arStormstring = "Stormstring", arWinterLattice = "Winter's Lattice", arEffigy = "Effigy Covenant",
	arCinderSigil = "Sigil of Cinders", arAetherEdge = "Aether Edge", arReliquary = "Reliquary Vow",
	arSnarewright = "Snarewright's Creed", arVigils = "Covenant of Vigils", arIronTithe = "Iron Tithe",
	arHollowVessel = "Hollow Vessel",
	-- the third round: the Warrior and Ranger lines
	arExecutioner = "Executioner's Verdict", arEarthbreaker = "Earthbreaker", arRampage = "Rampage",
	arLastStand = "Last Stand", arLongshot = "Longshot", arBarbed = "Barbed Quiver", arOpeningShot = "Opening Shot",
	arHobble = "Hobbling Shot",
	-- 621 / 624 of the Thief, Necromancer, Monk and Templar lines (server class_keystones_config.lua)
	ksShadowTwin = "Shadow Twin", ksViperVerdict = "Viper's Verdict", ksCorpseBlast = "Corpse Detonation",
	ksReapersToll = "Reaper's Toll", ksSeventhPalm = "Seventh Palm", ksPiercingPalm = "Piercing Palm",
	ksRadiantRebuke = "Radiant Rebuke", ksDawnchain = "Dawnchain",
	-- the keystones of the class sections of the Warrior, Ranger and Mystic lines (server section_keystones_config.lua, O449)
	ksUnbrokenLine = "Unbroken Line", ksOpenVeins = "Open Veins", ksLoneMark = "Lone Mark", ksWolfbond = "Wolfbond",
	ksConvergence = "Convergence", ksPhantomDouble = "Phantom Double",
	-- the round 4 keystones (server round4_keystones_config.lua, O450)
	arMomentum = "Momentum", arAttunement = "Attunement", arOpenWounds = "Open Wounds",
	-- the rotation rites (server rotation_rites_config.lua, O873 item 6)
	rtNarrowRite = "Narrow Rite", rtEchoRite = "Echoing Rite"
}
-- class notables of the class sections (their effect is in the node's own tooltip lines)
CLASS_NOTABLE_NAMES = {
	ctTwinFangs = "Twin Fangs", ctFleetShadow = "Fleet Shadow", ctIronParry = "Iron Parry",
	ctSpreadingBlight = "Spreading Blight", ctLingeringRot = "Lingering Rot", ctLegion = "Legion",
	ctBannerBearer = "Banner Bearer", ctNerveStrike = "Nerve Strike", ctDeepMantra = "Deep Mantra",
	ctBurningZeal = "Burning Zeal", ctSanctuary = "Sanctuary"
}

-- withKeystones: also list the allocated keystones by name (the bonus summary; a node's tooltip has the name as title)
function getCustomStatString(t, withKeystones)
	local texts = {}

	if withKeystones then
		local names = {}
		for key, name in pairs(KEYSTONE_NAMES) do
			if t[key] then
				table.insert(names, name)
			end
		end
		table.sort(names)
		for _, name in ipairs(names) do
			table.insert(texts, tr("Keystone: %s", name))
		end
		names = {}
		for key, name in pairs(CLASS_NOTABLE_NAMES) do
			if t[key] then
				table.insert(names, name)
			end
		end
		table.sort(names)
		for _, name in ipairs(names) do
			table.insert(texts, tr("Class: %s", name))
		end
	end

	-- a spell modifier mastery effect (O451): the spell, the free support and its numbers (treespellmods.lua)
	if t.spellMod and TreeSpellMods then
		local line = TreeSpellMods.text(t.spellMod)
		if line then
			table.insert(texts, line)
		end
	end

	-- a combo mastery effect (O686 phase 6b): the spell combos' window or pauses (treespellmods.lua)
	if t.comboMod and TreeSpellMods then
		local line = TreeSpellMods.comboText(t.comboMod)
		if line then
			table.insert(texts, line)
		end
	end

	if t.strength then
		table.insert(texts, tr("+%.1f strength.", t.strength/1))
	end

	if t.dexterity then
		table.insert(texts, tr("+%.1f dexterity.", t.dexterity/1))
	end

	if t.attackSpeed then
		table.insert(texts, tr("+%.1f%% Attack Speed (at most 1 attack per second).", t.attackSpeed/1))
	end

	if t.spirit then
		table.insert(texts, tr("+%.1f spirit.", t.spirit/1))
	end

	if t.wisdom then
		table.insert(texts, tr("+%.1f wisdom.", t.wisdom/1))
	end

	if t.vitality then
		table.insert(texts, tr("+%.1f vitality.", t.vitality/1))
	end

	if t.intelligence then
		table.insert(texts, tr("+%.1f intelligence.", t.intelligence/1))
	end

	if t.incrementWater then
		table.insert(texts, tr("+%.1f Water Damage.", t.incrementWater/1))
	end

	if t.incrementHoly then
		table.insert(texts, tr("+%.1f Holy Damage.", t.incrementHoly/1))
	end

	if t.incrementPhysical then
		table.insert(texts, tr("+%.1f Physical Damage.", t.incrementPhysical/1))
	end

	if t.incrementEarth then
		table.insert(texts, tr("+%.1f Earth Damage.", t.incrementEarth/1))
	end

	if t.incrementFire then
		table.insert(texts, tr("+%.1f Fire Damage.", t.incrementFire/1))
	end

	if t.incrementDeath then
		table.insert(texts, tr("+%.1f Death Damage.", t.incrementDeath/1))
	end

	if t.incrementHealth then
		table.insert(texts, tr("+%.1f Health Spells.", t.incrementHealth/1))
	end

	if t.incrementIce then
		table.insert(texts, tr("+%.1f Ice Damage.", t.incrementIce/1))
	end

	if t.incrementEnergy then
		table.insert(texts, tr("+%.1f Energy Damage.", t.incrementEnergy/1))
	end

	if t.incrementArcane then
		table.insert(texts, tr("+%.1f Arcane Damage.", t.incrementArcane/1))
	end

	if t.incrementLifeDrain then
		table.insert(texts, tr("+%.1f Life Drain Damage.", t.incrementLifeDrain/1))
	end

	if t.incrementManaDrain then
		table.insert(texts, tr("+%.1f Mana Drain Damage.", t.incrementManaDrain/1))
	end

	if t.incrementDrown then
		table.insert(texts, tr("+%.1f Drown Damage.", t.incrementDrown/1))
	end

	if t.absorbFire then
		table.insert(texts, tr("+%.1f Fire Absorption.", t.absorbFire/1))
	end

	if t.absorbDeath then
		table.insert(texts, tr("+%.1f Death Absorption.", t.absorbDeath/1))
	end

	if t.absorbEnergy then
		table.insert(texts, tr("+%.1f Energy Absorption.", t.absorbEnergy/1))
	end

	if t.absorbIce then
		table.insert(texts, tr("+%.1f Ice Absorption.", t.absorbIce/1))
	end

	if t.absorbArcane then
		table.insert(texts, tr("+%.1f Arcane Absorption.", t.absorbArcane/1))
	end

	if t.absorbWater then
		table.insert(texts, tr("+%.1f Water Absorption.", t.absorbWater/1))
	end

	if t.absorbPhysical then
		table.insert(texts, tr("+%.1f Physical Absorption.", t.absorbPhysical/1))
	end

	if t.absorbDrown then
		table.insert(texts, tr("+%.1f Drown Absorption.", t.absorbDrown/1))
	end

	if t.absorbLife then
		table.insert(texts, tr("+%.1f Life Drain Absorption.", t.absorbLife/1))
	end

	if t.absorbMana then
		table.insert(texts, tr("+%.1f Mana Drain Absorption.", t.absorbMana/1))
	end

	if t.absorbHoly then
		table.insert(texts, tr("+%.1f Holy Absorption.", t.absorbHoly/1))
	end

	if t.absorbEarth then
		table.insert(texts, tr("+%.1f Earth Absorption.", t.absorbEarth/1))
	end

	if t.experience then
		table.insert(texts, tr("+%.1f%% Experience Gained.", t.experience * 0.1))
	end

	if t.loot then
		table.insert(texts, tr("+%.1f%% Loot Increased.", t.loot * 0.2))
	end

	if t.rarityLoot then
		table.insert(texts, tr("+%.1f%% Rarity Loot Increased.", t.rarityLoot * 1.0))
	end

	if t.speed then
		table.insert(texts, tr("+%.1f Increased Speed.", t.speed / 10))
	end

	if t.swordSkill then
		table.insert(texts, tr("+%.1f Sword Skill.", t.swordSkill/1))
	end

	if t.axeSkill then
		table.insert(texts, tr("+%.1f Axe Skill.", t.axeSkill/1))
	end

	if t.clubSkill then
		table.insert(texts, tr("+%.1f Club Skill.", t.clubSkill/1))
	end

	if t.distanceSkill then
		table.insert(texts, tr("+%.1f Distance Skill.", t.distanceSkill/1))
	end

	if t.magicSkill then
		table.insert(texts, tr("+%.1f Magic Level.", t.magicSkill/1))
	end

	if t.shieldingSkill then
		table.insert(texts, tr("+%.1f Shielding Skill.", t.shieldingSkill/1))
	end

	if t.craftingSkill then
		table.insert(texts, tr("+%.1f Crafting Skill.", t.craftingSkill/1))
	end

	if t.herbalistSkill then
		table.insert(texts, tr("+%.1f Herbalist Skill.", t.herbalistSkill/1))
	end

	if t.woodcuttingSkill then
		table.insert(texts, tr("+%.1f Woodcutting Skill.", t.woodcuttingSkill/1))
	end

	if t.miningSkill then
		table.insert(texts, tr("+%.1f Mining Skill.", t.miningSkill/1))
	end

	if t.armorsmithSkill then
		table.insert(texts, tr("+%.1f Armorsmith Skill.", t.armorsmithSkill/1))
	end

	if t.jewelsmithSkill then
		table.insert(texts, tr("+%.1f Jewelsmith Skill.", t.jewelsmithSkill/1))
	end

	if t.weaponsmithSkill then
		table.insert(texts, tr("+%.1f Weaponsmith Skill.", t.weaponsmithSkill/1))
	end

	if t.criticalHitChance then
		table.insert(texts, tr("+%.1f Critical Hit Chance.", t.criticalHitChance/1))
	end

	if t.criticalHitAmount then
		table.insert(texts, tr("+%.1f Critical Hit Amount.", t.criticalHitAmount/1))
	end

	if t.lifeLeechChance then
		table.insert(texts, tr("+%.1f Life Leech Chance.", t.lifeLeechChance/1))
	end

	if t.lifeLeechAmount then
		table.insert(texts, tr("+%.1f Life Leech Amount.", t.lifeLeechAmount/1))
	end

	if t.manaLeechChance then
		table.insert(texts, tr("+%.1f Mana Leech Chance.", t.manaLeechChance/1))
	end

	if t.manaLeechAmount then
		table.insert(texts, tr("+%.1f Mana Leech Amount.", t.manaLeechAmount/1))
	end

	if t.multiIncrement then
		table.insert(texts, tr("+%.1f Increase all damage elements.", t.multiIncrement/1))
	end

	if t.absorbAllElements then
		table.insert(texts, tr("+%.1f Absorb all Elements.", t.absorbAllElements/1))
	end


	return texts
end

return