-- Appended to test_uitour only in the disposable assembly (ui_tour_probe.lua).
function T.audit(view, done, global, later, waitFor, still, log)
  local hub, unlocks = global('ChaosTopBarHub'), global('ChaosTopBarUnlocks')
  local state = unlocks.auditState()
  assert(state.loaded and next(state.entries), 'missing unlock state')
  assert(state.all == (os.getenv('UT_PROFILE') == 'staff'), 'wrong staff state')
  assert(g_window.getWidth() == view.width and g_window.getHeight() == view.height, 'wrong viewport')
  local queue, index = {}, 0
  local function visible(w)
    assert(w and w:isVisible(), 'missing visible widget')
    return w
  end
  local function child(w, id)
    return visible(w:recursiveGetChildById(id))
  end
  local function step()
    index = index + 1
    if queue[index] then return queue[index]() end
    done()
  end
  local function shot(name, inspect, after)
    later(L.DRAW_MS, function()
      local detail = inspect()
      still(view, name, detail)
      later(L.HOLD_MS, after or step)
    end)
  end
  local function violation(key)
    log('fail disabled system ' .. view.id .. ' ' .. key)
  end
  local function cards(panel, count)
    local rows, names = panel:getChildren(), {}
    assert(#rows == count, 'incomplete card list')
    for i,w in ipairs(rows) do
      local key = assert(visible(w).auditKey, 'missing card key')
      assert(child(w, 'name'):getText() ~= '', 'blank card')
      if disabled[key] then violation(key) end
      names[i] = key
    end
    return 'cards ' .. count .. ' ' .. table.concat(names, ', ')
  end
  local function page(prefix, id, tab, fav)
    queue[#queue+1] = function()
      if fav then assert(hub.openFavourites()) else assert(hub.open(id)) end
      local win = child(rootWidget, 'chaosHubWindow')
      if tab then
        local b = visible(child(win, 'tabs'):getChildren()[tab])
        b.onClick(b)
      end
      shot(prefix .. '_' .. id .. '_' .. (tab or 0), function()
        local group, active = hub.auditPage()
        local panel = child(visible(win), 'cards')
        if not tab then
          assert(#group.tabs == 0 and #panel:getChildren() == 1)
          local empty = visible(panel:getChildren()[1])
          assert(not empty.auditKey and empty:getText() ~= '')
          return 'empty favourites'
        end
        assert(group.id == id and active == tab, 'wrong menu page')
        local count = #group.tabs[tab].cards
        assert(count > 0, 'empty menu page')
        return cards(panel, count)
      end)
    end
  end
  local function pages(prefix, whole)
    unlocks.setShowAll(whole)
    assert(state.showAll == whole)
    local groups = hub.auditModel()
    assert(#groups > 0, 'empty menu')
    for _,group in ipairs(groups) do
      assert(#group.tabs > 0)
      for i=1,#group.tabs do page(prefix, group.id, i) end
    end
  end
  pages('menu', false)
  queue[#queue+1] = function()
    hub.close()
    pages('whole', true)
    assert(hub.openFavourites())
    local fav = hub.auditPage()
    if #fav.tabs == 0 then page('menu', 'favourites', nil, true) end
    for i=1,#fav.tabs do page('menu', fav.id, i, true) end
    for i,query in ipairs(L.auditQueries(ChaosLocale.lang)) do
      queue[#queue+1] = function()
        assert(hub.openSearch())
        local win = child(rootWidget, 'chaosHubSearch')
        local box = child(win, 'query')
        box:setText(query)
        shot('search_' .. i, function()
          local panel = child(visible(win), 'results')
          assert(box:getText() == query and panel.auditQuery == query, 'search did not run')
          return query .. ' ' .. cards(panel, panel.auditCount)
        end)
      end
    end
    queue[#queue+1] = function()
      hub.close()
      unlocks.setShowAll(false)
      local board = modules.game_leaderboard
      board.hide()
      board.toggle()
      waitFor(function()
        local combo = child(child(rootWidget, 'leaderboardWindow'), 'boardCombo')
        if #combo.options > 0 then return combo end
      end, 10000, function(combo)
        local before = {}
        for _,w in ipairs(rootWidget:getChildren()) do before[w] = true end
        combo:onMousePress(combo:getPosition(), MouseLeftButton)
        local popup
        shot('ranking_categories', function()
          local names = L.auditBoards(combo.options, boards, violation)
          for _,name in ipairs(names) do log('category ' .. name) end
          for _,w in ipairs(rootWidget:getChildren()) do
            if not before[w] and w:isVisible() and L.popupMatches(w, names) then popup = w end
          end
          assert(popup, 'category popup missing or incomplete')
          return 'categories ' .. #names
        end, function()
          popup:destroy()
          board.hide()
          step()
        end)
      end, function() error('ranking unavailable') end)
    end
    step()
  end
  step()
end
