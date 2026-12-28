-- Dragging the tree (O1233). The view holds the background and two panels of about 1400 widgets a zoom level (up to three
-- levels are kept). A margin set on such a panel lays all its widgets out again, twice a mouse move (left, then top) and
-- the hidden levels too: the drag stuttered. UIWidget:panTo (client base patch 0278) moves a panel and all it holds by the
-- same number of pixels with no layout; the margins are the same, so a later layout gives the same places.
-- Pure but for the widgets handed in; treepan_test.lua runs it on fakes.
TreePan = {}

function TreePan.clamp(x, y, limitX, limitY)
  return math.max(-limitX, math.min(limitX, x)), math.max(-limitY, math.min(limitY, y))
end

-- one panel at the margins x, y; a client without the patch sets the margins as before
function TreePan.place(panel, x, y)
  if panel.panTo then
    panel:panTo(x, y)
  else
    panel:setMarginLeft(x)
    panel:setMarginTop(y)
  end
end

-- every panel of the view, they move together
function TreePan.placeAll(view, x, y)
  for _, panel in ipairs(view:getChildren()) do
    TreePan.place(panel, x, y)
  end
end

-- where the drag took the tree: the point of it under the mouse stays under the mouse
function TreePan.grab(panel, mousePos)
  return { x = mousePos.x - panel:getMarginLeft(), y = mousePos.y - panel:getMarginTop() }
end

function TreePan.drag(view, grab, mousePos, limitX, limitY)
  TreePan.placeAll(view, TreePan.clamp(mousePos.x - grab.x, mousePos.y - grab.y, limitX, limitY))
end
