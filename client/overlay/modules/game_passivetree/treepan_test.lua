-- luajit client/overlay/modules/game_passivetree/treepan_test.lua (also lua5.3), from the repo root.
-- Dragging the tree (O1233): every panel of the view moves together, inside the limits, by one panTo each and no margin
-- setter (each of those lays about 1400 widgets out again); a client without base patch 0278 sets the margins.
local DIR = 'client/overlay/modules/game_passivetree/'
dofile(DIR .. 'treepan.lua')

local fails, count = 0, 0
local function ok(cond, msg)
  count = count + 1
  if not cond then
    fails = fails + 1
    print('FAIL ' .. msg)
  end
end

local function panel(patched, x, y)
  local p = { x = x or 0, y = y or 0, pans = 0, layouts = 0 }
  function p:getMarginLeft() return self.x end
  function p:getMarginTop() return self.y end
  function p:setMarginLeft(v) self.x = v; self.layouts = self.layouts + 1 end
  function p:setMarginTop(v) self.y = v; self.layouts = self.layouts + 1 end
  if patched then
    function p:panTo(a, b) self.x, self.y = a, b; self.pans = self.pans + 1 end
  end
  return p
end

local function viewOf(patched)
  local list = {}
  for i = 1, 7 do list[i] = panel(patched, -700, 100) end
  return { getChildren = function() return list end, list = list }
end

for _, patched in ipairs({ true, false }) do
  local name = patched and 'patched' or 'stock'
  local view = viewOf(patched)
  local grab = TreePan.grab(view.list[1], { x = 500, y = 400 })
  TreePan.drag(view, grab, { x = 500, y = 400 }, 2000, 1750)
  ok(view.list[1].x == -700 and view.list[1].y == 100, name .. ': the grab moves nothing')
  TreePan.drag(view, grab, { x = 530, y = 380 }, 2000, 1750)
  for i, p in ipairs(view.list) do
    ok(p.x == -670 and p.y == 80, name .. ': panel ' .. i .. ' follows the mouse')
    if patched then
      ok(p.pans == 2 and p.layouts == 0, name .. ': one panTo a move, no layout')
    else
      ok(p.layouts == 4, name .. ': the margins as before')
    end
  end
  TreePan.drag(view, grab, { x = 99999, y = -99999 }, 2000, 1750)
  ok(view.list[7].x == 2000 and view.list[7].y == -1750, name .. ': held inside the limits')
  TreePan.drag(view, grab, { x = 500, y = 400 }, 2000, 1750)
  ok(view.list[7].x == -700 and view.list[7].y == 100, name .. ': back from the limit, still under the mouse')
end

-- the window uses it: the drag, the search and the zoom set no margin of their own
local f = assert(io.open(DIR .. 'passivetree.lua', 'r'))
local lua = f:read('*a')
f:close()
for _, fn in ipairs({ 'onDragMove', 'panTreeTo', 'updateZoom' }) do
  local body = lua:match('\nfunction ' .. fn .. '%([^\n]*%)\n(.-)\nend\n') or ''
  ok(body:find('TreePan%.') ~= nil, fn .. ' moves the panels through TreePan')
  ok(body:find('setMargin') == nil, fn .. ' sets no margin itself')
end

print(('treepan_test: %d checks, %d failed'):format(count, fails))
if fails > 0 then os.exit(1) end
