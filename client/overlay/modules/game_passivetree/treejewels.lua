-- Tree jewels (O949): the jewel sockets of the passive tree (nodes with jewelSocket = true, 942 - 981). Extended opcode
-- 187 (server tree_jewels.lua: open / set {node, id} / take {node}; state, result). The tooltip of a socket names its
-- jewel and the jewel's stats (treejewelsview.lua); a right-click on an allocated socket opens a menu: set one of the
-- jewels the character carries, take the set one out, or refund the node (respec.lua). client/MANIFEST.md.
CODE_TREE_JEWELS = 187

local jewelState = {sockets = {}, own = {}, max = 0, kinds = {}, grades = {}, first = 0}

local function send(action, data)
  if not g_game.getFeature(GameExtendedOpcode) then
    return
  end
  local protocolGame = g_game.getProtocolGame()
  if protocolGame then
    protocolGame:sendExtendedJSONOpcode(CODE_TREE_JEWELS, {action = action, data = data or {}})
  end
end

local function isAllocated(id)
  local map = getTreeNodeMap and getTreeNodeMap()
  local node = map and map[id]
  return node ~= nil and node.alloc == true
end

-- the tooltip lines of a socket node (passivetree.lua setNodeTooltip)
function treeJewelSocketLines(node)
  return TreeJewelsView.lines(jewelState, node.id, isAllocated, function(stats)
    return getCustomStatString(stats)
  end, tr)
end

local function refreshSockets()
  local map = getTreeNodeMap and getTreeNodeMap()
  if not map then
    return
  end
  for id, node in pairs(map) do
    if node.jewelSocket then
      local widget = getTreeNodeWidget and getTreeNodeWidget(id)
      if widget and not widget:isDestroyed() then
        setNodeTooltip(widget, node)
      end
    end
  end
end

-- respec.lua onNodeMousePress: a right-click on an allocated socket; refund() asks the node's refund. true: handled
function openTreeJewelMenu(id, refund)
  local map = getTreeNodeMap and getTreeNodeMap()
  local node = map and map[id]
  if not node or not node.jewelSocket then
    return false
  end
  local menu = g_ui.createWidget('PopupMenu')
  menu:setGameMenu(true)
  for _, item in ipairs(TreeJewelsView.menu(jewelState, id, tr)) do
    menu:addOption(item.label, function()
      send(item.action, item.data)
    end)
  end
  menu:addSeparator()
  menu:addOption(tr('Refund node'), refund)
  menu:display(g_window.getMousePosition())
  return true
end

local function onJewelsOpcode(protocol, code, buffer)
  local ok, msg = pcall(json.decode, buffer)
  if not ok or type(msg) ~= 'table' then
    return
  end
  if msg.action == 'state' and type(msg.data) == 'table' then
    jewelState = msg.data
    refreshSockets()
  end
end

local function onJewelsGameStart()
  scheduleEvent(function()
    if g_game.isOnline() then
      send('open')
    end
  end, 1500)
end

function initTreeJewels()
  ProtocolGame.registerExtendedOpcode(CODE_TREE_JEWELS, onJewelsOpcode)
  connect(g_game, {onGameStart = onJewelsGameStart})
  if g_game.isOnline() then
    onJewelsGameStart()
  end
end

function terminateTreeJewels()
  ProtocolGame.unregisterExtendedOpcode(CODE_TREE_JEWELS, onJewelsOpcode)
  disconnect(g_game, {onGameStart = onJewelsGameStart})
  jewelState = {sockets = {}, own = {}, max = 0, kinds = {}, grades = {}, first = 0}
end

-- the tree window opened: the carried jewels may have changed since the last state
function requestTreeJewels()
  send('open')
end
