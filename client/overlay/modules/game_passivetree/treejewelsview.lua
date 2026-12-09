-- Tree jewels (O949): the socket's tooltip lines and its right-click menu, without engine calls (treejewels.lua uses it,
-- treejewelsview_test.lua tests it). The state is the server's `state` of opcode 187 (tree_jewels.lua X.state):
-- {sockets = {{n, i}}, own = {{i, c}}, max, kinds = {{key, name, stats = {per grade}}}, grades = {names}}.
-- A jewel index i (1 ..) is kind = floor((i - 1) / #grades) + 1, grade = (i - 1) % #grades + 1, as tree_jewels_core.lua.
TreeJewelsView = TreeJewelsView or {}
local V = TreeJewelsView

local floor = math.floor

function V.parse(state, index)
  local g = #((state and state.grades) or {})
  index = tonumber(index)
  if g < 1 or not index or index < 1 then
    return nil
  end
  local kind, grade = floor((index - 1) / g) + 1, (index - 1) % g + 1
  if not (state.kinds or {})[kind] then
    return nil
  end
  return kind, grade
end

function V.name(state, index)
  local kind, grade = V.parse(state, index)
  if not kind then
    return '?'
  end
  return (state.grades[grade] or '') .. ' ' .. (state.kinds[kind].name or '')
end

function V.stats(state, index)
  local kind, grade = V.parse(state, index)
  if not kind then
    return {}
  end
  return (state.kinds[kind].stats or {})[grade] or {}
end

-- {[node] = index} of the set jewels
function V.map(state)
  local map = {}
  for _, s in ipairs((state and state.sockets) or {}) do
    local n, i = tonumber(s.n), tonumber(s.i)
    if n and i then
      map[n] = i
    end
  end
  return map
end

-- the sockets whose jewel counts: allocated ones, lowest ids first, at most state.max (tree_jewels_core.lua K.active)
function V.active(state, isAllocated)
  local nodes = {}
  for n in pairs(V.map(state)) do
    if isAllocated(n) then
      nodes[#nodes + 1] = n
    end
  end
  table.sort(nodes)
  local out = {}
  for i = 1, math.min(#nodes, tonumber(state and state.max) or 0) do
    out[nodes[i]] = true
  end
  return out
end

-- the tooltip lines of a socket node; statFn(stats) -> list of stat texts (passivetree.lua getCustomStatString)
function V.lines(state, node, isAllocated, statFn, tr)
  local out = {tr('A jewel socket: it gives nothing by itself and holds one tree jewel.')}
  local index = V.map(state)[node]
  if index then
    out[#out + 1] = tr('Holds: %s.', V.name(state, index))
    for _, line in ipairs(statFn(V.stats(state, index))) do
      out[#out + 1] = line
    end
    if not isAllocated(node) then
      out[#out + 1] = tr('Allocate the socket to use the jewel.')
    elseif not V.active(state, isAllocated)[node] then
      out[#out + 1] = tr('Rests: only %d jewels count at once (the lowest sockets first).', tonumber(state.max) or 0)
    end
    out[#out + 1] = tr('Right-click to take it out.')
  elseif not isAllocated(node) then
    out[#out + 1] = tr('Allocate the socket, then right-click it to set a jewel.')
  else
    local owned = 0
    for _, o in ipairs((state and state.own) or {}) do
      owned = owned + (tonumber(o.c) or 0)
    end
    out[#out + 1] = owned > 0 and tr('Right-click to set one of your %d jewels.', owned)
      or tr('You carry no jewel. Jewels drop from monsters of level 100 or more.')
  end
  return out
end

-- the menu of a socket: {{label, action, data}}; a set jewel can be taken out, an empty allocated socket takes any
-- jewel the character carries
function V.menu(state, node, tr)
  local items = {}
  local index = V.map(state)[node]
  if index then
    items[#items + 1] = {label = tr('Take out %s', V.name(state, index)), action = 'take', data = {node = node}}
    return items
  end
  local own = {}
  for _, o in ipairs((state and state.own) or {}) do
    own[#own + 1] = o
  end
  table.sort(own, function(a, b)
    return (tonumber(a.i) or 0) < (tonumber(b.i) or 0)
  end)
  local first = tonumber(state and state.first) or 0
  for _, o in ipairs(own) do
    local i = tonumber(o.i)
    if i and (tonumber(o.c) or 0) > 0 then
      items[#items + 1] = {label = tr('Set %s (%d)', V.name(state, i), tonumber(o.c) or 0), action = 'set',
        data = {node = node, id = first + i - 1}}
    end
  end
  return items
end
