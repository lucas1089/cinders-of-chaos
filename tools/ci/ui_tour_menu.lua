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
  -- Exercise the real release handler on two window cards during the existing page pass.
  local checked = {}
  local function openCard(w)
    local key = w.auditKey
    local tracker = key == 'Quest Tracker'
    local collection = modules.game_collectionlog
    local function target()
      if tracker then
        local t = rootWidget:recursiveGetChildById('goalsTracker')
        return t and t:isVisible() and t:getWidth() > 0 and t:getHeight() > 0
      end
      return collection.auditCollection()
    end
    if tracker and target() then global('ChaosTopBar').run(key) end -- the text is on by default: the card shows it again
    assert(not target(), 'already open ' .. key)
    local pos = w:getPosition()
    assert(w.onMouseRelease(w, {x = pos.x + 2, y = pos.y + 2}, MouseLeftButton))
    waitFor(target, L.OPEN_WAIT_MS, function()
      shot(L.nameOf(key), function()
        assert(target(), 'closed too soon ' .. key)
        if tracker then
          -- text over the map: the gaps let clicks through, so only the bounds and the title are checked
          local t = child(rootWidget, 'goalsTracker')
          local r, title = t:getRect(), child(t, 'title')
          assert(r.x >= 0 and r.y >= 0 and r.x + r.width <= view.width and r.y + r.height <= view.height, 'tracker outside')
          local hit = rootWidget:recursiveGetChildByPos({x = title:getX() + 10, y = title:getY() + 8}, false)
          -- a passing toast has its strip under the minimap too (notifyview.lua toastPlace): it may lie over the title
          local toast = hit
          while toast and toast:getId() ~= 'notificationPanel' do toast = toast:getParent() end
          assert(toast or hit and hit:getId() == 'title', 'covered tracker title: ' .. (hit and tostring(hit:getId()) or 'nothing'))
          checked[key] = true
          return 'Quest Tracker shows goalsTracker'
        end
        local window = child(rootWidget, 'rewardsWindow')
        L.auditWindow(window:getRect(), view, function(x, y)
          local hit = rootWidget:recursiveGetChildByPos({x = x, y = y}, false)
          while hit do
            if hit:getId() == window:getId() then return true end
            hit = hit:getParent()
          end
          return false
        end)
        checked[key] = true
        local data, rows = collection.auditCollection()
        return L.auditCollection(data, rows, expectedPity, activeGroups, violation)
      end, function()
        assert(global('ChaosTopBar').run(key))
        later(L.CLOSE_MS, function()
          assert(not target(), 'did not close ' .. key)
          if tracker then global('ChaosTopBar').run(key) end -- on again, as at the login
          step()
        end)
      end)
    end, function() error('card did not open ' .. key) end)
  end
  local function page(prefix, id, tab, fav)
    queue[#queue+1] = function()
      if fav then assert(hub.openFavourites()) else assert(hub.open(id)) end
      local win = child(rootWidget, 'chaosHubWindow')
      if tab then
        local b = visible(child(win, 'tabs'):getChildren()[tab])
        b.onClick(b)
      end
      local probe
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
        if prefix == 'menu' and not fav then
          for _,w in ipairs(panel:getChildren()) do
            if w.auditKey == 'Quest Tracker' or w.auditKey == 'Collection Log' then probe = w end
          end
        end
        return L.auditCards(panel:getChildren(), count, nil, nil, disabled, violation)
      end, function()
        if probe then return openCard(probe) end
        step()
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
    assert(checked['Quest Tracker'] and checked['Collection Log'], 'missing window cards')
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
          assert(box:getText() == query, 'wrong search text')
          return query .. ' ' .. L.auditCards(panel:getChildren(), panel.auditCount, query,
            panel.auditQuery, disabled, violation)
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
