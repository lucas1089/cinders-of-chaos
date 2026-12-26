-- uitourlogic.lua: the pure part of the test-only UI tour (test_uitour, tools/ci/ui_tour.sh, client/MANIFEST.md "UI tour (UI revamp)").
-- Which environment arms it, the views (window sizes), the stable NAME of every window, the order of the tour, the still line
-- the script reads and the diff of visible widgets that tells which window an entry opened. No engine calls.
ChaosUiTourLogic = {}
local L = ChaosUiTourLogic

L.ENV_ON = 'CHAOS_UITOUR'
L.ENV_ACCOUNT = 'CHAOS_LIVE_ACCOUNT'
L.ENV_PASSWORD = 'CHAOS_LIVE_PASSWORD'
L.ENV_CHARACTER = 'CHAOS_LIVE_CHARACTER'
L.ENV_VIEWS = 'CHAOS_UITOUR_VIEWS'   -- comma list of view ids (default: every view)
L.ENV_ONLY = 'CHAOS_UITOUR_ONLY'     -- comma list of NAMEs (default: every window)
L.ENV_VIDEO = 'CHAOS_UITOUR_VIDEO'   -- 1: the video tour (every window, then the backpacks and the waypoint; the script records it)
L.ENV_STONE = 'CHAOS_UITOUR_STONE'   -- x,y,z of the city waypoint stone the video walks to (the server's "stone ... at" line)
L.ENV_START = 'CHAOS_UITOUR_START'   -- x,y,z of a zone start the video walks into first, so the waypoint has a zone to travel to

-- the window sizes of the tour: the client window is resized to each in turn; the script grabs that rectangle at 0,0
L.VIEWS = {
  {id = 'desktop', width = 1280, height = 720},
  {id = 'mobile', width = 960, height = 540},
}

L.START_MS = 8000          -- after init, before the login screen still (the first-start check and the screen settle)
L.RESIZE_MS = 2500         -- after a resize, before the next still
L.OPEN_WAIT_MS = 4000      -- an entry has this long to show a window (a server answer included)
L.DRAW_MS = 1200           -- after the window shows, before its still (it draws, its list fills)
L.HOLD_MS = 2000           -- the window stays this long after its still line (the script grabs the screen meanwhile)
L.CLOSE_MS = 700           -- after the close, before the leftovers are hidden
L.GAP_MS = 400             -- between two windows
L.POLL_MS = 250
L.WATCHDOG_MS = 75 * 60000
L.MAX_DEPTH = 6            -- how deep the visible widget walk goes (root > game root > right panels > side > window)
L.MIN_W, L.MIN_H = 100, 60 -- a smaller widget that shows is not a window (labels, timers, icons)

-- widgets that are never the window of an entry: the How it works card (game_howitworks) shows the first time a window
-- opens and is hidden before every still; the hub menu itself; the toasts (game_chaosnotify), which a toggle entry such as
-- Inventory may raise while its window stays hidden
L.IGNORE = { howWindow = true, chaosTopBar = true, topBarHub = true, hubWindow = true, notificationPanel = true }

-- HUD pieces some entries show instead of a window: smaller than L.MIN_W x L.MIN_H, yet the entry's picture. The entry
-- text -> the widget id. The empty Task Tracker is a title and one hint row, 54 px high (UI tour seventh review
-- 2026-12-10: "showed no window" though the tracker was on the screen)
L.HUD = {
  ['Task Tracker'] = 'bestiaryTracker',
  ['Quest Tracker'] = 'goalsTracker',
  ['Party'] = 'PartyWindow',
  ['Goal Tracker'] = 'goalsTracker',
}

-- the stable NAME of every card of client_chaos_topbar/topbar_tree.lua: the module that registers it, with the entry when one
-- module has more than one card. uitourlogic_test.lua fails when a card of the tree has no NAME here.
L.NAMES = {
  ['Inventory'] = 'game_inventory',
  ['Skills'] = 'game_skills',
  ['Spellbook'] = 'game_spellbook',
  ['Passive Tree'] = 'game_passivetree',
  ['Character Info'] = 'game_chaosinfo_character',
  ['Achievements'] = 'game_achievements',
  ['Spell Supports'] = 'game_spellsupports',
  ['Loadouts'] = 'game_loadouts',
  ['Charms'] = 'game_charms',
  ['Chaos Pact'] = 'game_pact',
  ['Deck of Cards'] = 'game_carddeck',
  ['Outfit'] = 'client_chaos_topbar__outfit',
  ['Transmog'] = 'game_transmog',
  ['Cosmetics'] = 'game_cosmetics',
  ['Pets'] = 'game_pets',
  ['Hideout'] = 'game_hideout',
  ['Town Portal'] = 'game_townportal__town_portal',
  ['Portal Style'] = 'game_townportal__portal_style',
  ['House'] = 'game_chaosinfo_house',
  ['Hunt Tracker'] = 'game_hunt',
  ['Battle List'] = 'game_battle',
  ['Minimap'] = 'game_minimap',
  ['Bestiary'] = 'game_bestiary__bestiary',
  ['Helper'] = 'game_helper',
  ['Party Finder'] = 'game_partyfinder',
  ['Auto Loot'] = 'game_autoloot',
  ['Loot Filter'] = 'game_lootfilter',
  ['Loot Splitter'] = 'game_lootsplitter',
  ['Auto Seller'] = 'game_pouches',
  ['DPS Meter'] = 'game_dpsmeter',
  ['Death Recap'] = 'game_deathrecap',
  ['Nemesis'] = 'game_nemesis',
  ['Collection Log'] = 'game_collectionlog',
  ['Map Overlay'] = 'game_mapoverlay__map_overlay',
  ['Map Overlay Settings'] = 'game_mapoverlay__map_overlay_settings',
  ['Map Markers'] = 'game_mapmarkers',
  ['Party'] = 'game_party_list',
  ['Party Frames'] = 'game_partyframes',
  ['Group Queue'] = 'game_groupqueue',
  ['Dungeons'] = 'game_dungeons',
  ['Bounty Board'] = 'game_bounty',
  ['Quest Log'] = 'client_chaos_topbar__quest_log',
  ['Daily Reward'] = 'game_daily',
  ['Next Goals'] = 'game_goals__next_goals',
  ['Main Quest'] = 'game_goals__main_quest',
  ['Rifts'] = 'game_chaosinfo_rift',
  ['Rift Atlas'] = 'game_riftatlas__rift_atlas',
  ['Waystone Atlas'] = 'game_riftatlas__waystone_atlas',
  ['Ember Atlas'] = 'game_emberatlas',
  ['Infinity Tower'] = 'game_infinitytower',
  ['Slaughtering Grounds'] = 'game_slaughter',
  ['Ember Descent'] = 'game_descent',
  ['Raid: Ashen Sepulchre'] = 'game_raid',
  ['Boss Spawns'] = 'game_bossspawns',
  ['Season'] = 'game_season',
  ['Season Pass'] = 'game_battlepass',
  ['Weekly Chest'] = 'game_weeklychest',
  ['Ember Cache'] = 'game_embercache',
  ['Events'] = 'game_chaosinfo_events',
  ['Kill Tasks'] = 'game_bestiary__kill_tasks',
  ['Task Tracker'] = 'game_bestiary__task_tracker',
  ['Quest Tracker'] = 'game_questlog',
  ['Goal Tracker'] = 'game_goals__goal_tracker',
  ['Goal Board'] = 'game_goalboard',
  ['Arena'] = 'game_arena',
  ['Battleground'] = 'game_battleground',
  ['Scorched Marches'] = 'game_pvpzone',
  ['Guild Siege'] = 'game_siege',
  ['Guild Wars'] = 'game_guildwar',
  ['Realm War'] = 'game_realmwar',
  ['Market'] = 'game_market',
  ['Bank'] = 'game_bank',
  ['Supply Stash'] = 'game_stash',
  ['Crafting Bench'] = 'game_crafting__crafting_bench',
  ['Salvage'] = 'game_crafting__salvage',
  ['Professions'] = 'game_professions',
  ['Orb Exchange'] = 'game_orbexchange',
  ['Recipe Cube'] = 'game_craftcube',
  ['Item Finder'] = 'game_itemfinder',
  ['Ancestral Store'] = 'game_chaosinfo_ancestral',
  ['Guild'] = 'game_guild',
  ['VIP List'] = 'game_viplist',
  ['Inspect Player'] = 'game_playerinspect',
  ['Mentors'] = 'game_mentor',
  ['Community'] = 'game_community',
  ['Referral'] = 'game_referral',
  ['Leaderboards'] = 'game_leaderboard',
  ['Notifications'] = 'game_chaosnotify',
  ['Options'] = 'client_settings',
  ['Hotkeys'] = 'game_hotkeys',
  ['Codex'] = 'game_codex',
  ['Help Search'] = 'game_helpsearch',
  ['Logout'] = 'client_chaos_topbar__logout',
  ['Exit'] = 'client_chaos_topbar__exit',
  ['Sound'] = 'game_chaossound',
  ['Drop Feed'] = 'game_dropfeed',
  ['Buff Bar'] = 'game_buffbar',
  ['New Window Look'] = 'client_chaos_topbar__new_window_look',
  ['Accessibility'] = 'client_chaos_access',
  ['Chronicle'] = 'game_chronicle',
  ['Patch Notes'] = 'game_patchnotes',
  ['Server Info'] = 'game_chaosinfo_server',
  ['Services'] = 'game_chaosinfo_services',
  ['Report a Bug'] = 'game_bugreport',
  ['Report a Player'] = 'game_antibot',
  ['Join Discord'] = 'client_chaos_topbar__join_discord',
  ['Credits'] = 'client_chaos_credits',
  ['Console'] = 'client_terminal',
  ['DAT Offset Studio'] = 'game_offsets',
  ['Performance'] = 'client_chaos_perf',
  ['Admin Panel'] = 'game_admin',
  -- on no tab (topbar_tree.lua PIN_ONLY): its own button on the bar
  ['Store'] = 'game_shop',
}

-- entries the tour never runs, with the reason: they leave the game, close the client, open a browser, cast a spell, or
-- switch the whole window look
L.SKIP = {
  ['Logout'] = 'leaves the game',
  ['Exit'] = 'leaves the game',
  ['Join Discord'] = 'opens a browser',
  ['Town Portal'] = 'casts the portal spell',
  ['New Window Look'] = 'switches every window to the other look',
  ['Admin Panel'] = 'staff only',
  ['DAT Offset Studio'] = 'staff only',
}

-- entries outside the hub tabs that still open a window
L.EXTRA = { 'Store' }

-- the screens that are no menu entry: the login screen and the character list before the game, the HUD with every window
-- closed (the first still in the game)
L.SCREENS = { login = 'screen_login', charlist = 'screen_charlist', hud = 'screen_hud' }

local function split(s)
  local out = {}
  for part in tostring(s or ''):gmatch('[^,%s]+') do out[#out + 1] = part end
  return out
end

-- config from the environment; nil, reason when it is not armed or incomplete. getenv is os.getenv or a fake.
function L.parseEnv(getenv)
  if type(getenv) ~= 'function' then return nil, 'no environment' end
  local function get(name)
    local ok, v = pcall(getenv, name)
    if ok and type(v) == 'string' and v ~= '' then return v end
    return nil
  end
  if get(L.ENV_ON) ~= '1' then return nil, 'off' end
  local account, password = get(L.ENV_ACCOUNT), get(L.ENV_PASSWORD)
  if not account or not password then return nil, 'the environment names no account and password' end
  local views = {}
  local want = split(get(L.ENV_VIEWS))
  for _, v in ipairs(L.VIEWS) do
    local keep = #want == 0
    for _, w in ipairs(want) do if w == v.id then keep = true end end
    if keep then views[#views + 1] = v end
  end
  if #views == 0 then return nil, 'no known view in ' .. L.ENV_VIEWS end
  local only
  local names = split(get(L.ENV_ONLY))
  if #names > 0 then
    only = {}
    for _, n in ipairs(names) do only[n] = true end
  end
  return {account = account, password = password, character = get(L.ENV_CHARACTER), views = views, only = only,
    video = get(L.ENV_VIDEO) == '1', stone = L.parsePos(get(L.ENV_STONE)), start = L.parsePos(get(L.ENV_START))}
end

-- "x,y,z" -> {x, y, z}, nil for anything else
function L.parsePos(s)
  if type(s) ~= 'string' then return nil end
  local x, y, z = s:match('^%s*(%d+)%s*,%s*(%d+)%s*,%s*(%d+)%s*$')
  if not x then return nil end
  x, y, z = tonumber(x), tonumber(y), tonumber(z)
  if z > 15 or x > 65535 or y > 65535 then return nil end
  return {x = x, y = y, z = z}
end

-- the tiles between two positions on one floor (the larger of the two distances); math.huge across floors
function L.dist(a, b)
  if not a or not b or a.z ~= b.z then return math.huge end
  return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y))
end

-- the next hop of a long walk: a point at most `hop` tiles from p toward target on each axis (the client finds no path
-- far out of view, so a long walk goes in hops); target itself when it is that close
-- hop: the most tiles each way (hopY the most north / south, default hop): a hop stays inside the client's view
-- (8 x 6 tiles round the player), where the map knows the tiles a path needs
function L.hop(p, target, hop, hopY)
  hop = hop or 10
  hopY = hopY or hop
  local function step(a, b, h)
    local d = b - a
    if d > h then return a + h end
    if d < -h then return a - h end
    return b
  end
  return {x = step(p.x, target.x, hop), y = step(p.y, target.y, hopY), z = target.z}
end

function L.sign(v)
  return v > 0 and 1 or v < 0 and -1 or 0
end

-- the walk direction of one step from a to a neighbouring b (the engine's Otc::Direction numbers: North 0, East 1,
-- South 2, West 3, NorthEast 4, SouthEast 5, SouthWest 6, NorthWest 7), nil when b is not a neighbour
function L.stepDir(a, b)
  if not a or not b or a.z ~= b.z then return nil end
  local dx, dy = b.x - a.x, b.y - a.y
  local map = {['0,-1'] = 0, ['1,0'] = 1, ['0,1'] = 2, ['-1,0'] = 3, ['1,-1'] = 4, ['1,1'] = 5, ['-1,1'] = 6, ['-1,-1'] = 7}
  return map[dx .. ',' .. dy]
end

-- a NAME for any entry text: lower case, [a-z0-9_] only
function L.slug(text)
  local s = tostring(text or ''):lower():gsub('[^a-z0-9]+', '_'):gsub('^_+', ''):gsub('_+$', '')
  if s == '' then s = 'entry' end
  return s
end

-- the NAME of an entry: the table above, else entry_<slug> (a card added after this file; the test asks for a row)
function L.nameOf(text)
  return L.NAMES[text] or ('entry_' .. L.slug(text))
end

function L.validName(name)
  return type(name) == 'string' and name:match('^[a-z0-9_]+$') ~= nil
end

-- the tour order: the cards of the hub tree (hub -> tab -> card, the tree of the client being toured: ChaosTopBarTree.HUBS),
-- then the EXTRA entries; SKIP entries out, each NAME once, `only` (a set of NAMEs) when given. Returns the list of
-- {text, name} and the list of {text, name, why} left out.
function L.plan(hubs, only)
  local out, skipped, seen = {}, {}, {}
  local function add(text)
    local name = L.nameOf(text)
    if seen[name] then return end
    seen[name] = true
    if only and not only[name] then return end
    if L.SKIP[text] then
      skipped[#skipped + 1] = {text = text, name = name, why = L.SKIP[text]}
      return
    end
    out[#out + 1] = {text = text, name = name}
  end
  for _, hub in ipairs(type(hubs) == 'table' and hubs or {}) do
    for _, tab in ipairs(hub.tabs or {}) do
      for _, card in ipairs(tab.cards or {}) do add(card) end
    end
  end
  for _, text in ipairs(L.EXTRA) do add(text) end
  return out, skipped
end

-- the line the script reads: "still VIEW/NAME WxH" (tools/ci/ui_tour.sh cuts stills/VIEW/NAME.png of that size at 0,0)
function L.stillLine(view, name, extra)
  local s = ('still %s/%s %dx%d'):format(view.id, name, view.width, view.height)
  if extra and extra ~= '' then s = s .. ' ' .. extra end
  return s
end

-- the log line of a second destroy of one widget (uitour.lua T.watchDestroy): the id and the Lua caller's traceback,
-- on one line so the redacted log keeps it next to the engine's own "destroy widget two times" warning
function L.destroyLine(id, trace)
  local t = tostring(trace or ''):gsub('^%s+', ''):gsub('%s*\n%s*', ' | ')
  return ('uitour: second destroy of %s: %s'):format(tostring(id or '?'), t)
end

-- the passive tree's build state at its picture (passivetree.lua getTreeStats), one line
function L.treeLine(view, st)
  st = type(st) == 'table' and st or {}
  return ('uitour: tree %s: built %s, building %s, jobs %s/%s, vocation %s, builds %s, last build %s ms, layers %s'):format(
    tostring(view and view.id or '?'), tostring(st.builtFor or '-'), tostring(st.buildingFor or '-'),
    tostring(st.jobsDone or '?'), tostring(st.jobs or '?'), st.vocationKnown and 'known' or 'unknown',
    tostring(st.builds or '?'), tostring(st.lastBuildMs or '?'), tostring(st.layers or '?'))
end

-- why the screen fit (client_chaos_screenfit) did not make a window of the picture lower: one line of its tries
-- (w.chaosFitTried: target height -> reason), lowest target first; nil when it has none. The 960 x 540 stills showed some
-- windows over the character plate with no word why (UI tour seventh review 2026-12-10)
function L.fitLine(view, name, id, tried)
  if type(tried) ~= 'table' then return nil end
  local keys = {}
  for k in pairs(tried) do if tonumber(k) then keys[#keys + 1] = tonumber(k) end end
  if #keys == 0 then return nil end
  table.sort(keys)
  local parts = {}
  for _, k in ipairs(keys) do parts[#parts + 1] = ('%d: %s'):format(k, tostring(tried[k])) end
  return ('fit %s/%s %s: %s'):format(tostring(view and view.id or '?'), tostring(name), tostring(id), table.concat(parts, ' | '))
end

-- the reverse of stillLine (the script's sed rule, kept equal by the test): view, name, width, height or nil
function L.parseStill(line)
  local view, name, w, h = tostring(line):match('uitour: still ([a-z]+)/([a-z0-9_]+) ([0-9]+)x([0-9]+)')
  if not view then return nil end
  return view, name, tonumber(w), tonumber(h)
end

-- a visible widget counts as a window when it is large enough and not ignored. w = {id, width, height}
-- keep: a set of ids that count whatever their size (the HUD piece of the entry, L.hudSet)
function L.isWindowLike(w, keep)
  if type(w) ~= 'table' or L.IGNORE[w.id] then return false end
  if keep and keep[w.id] and (w.width or 0) > 0 and (w.height or 0) > 0 then return true end
  return (w.width or 0) >= L.MIN_W and (w.height or 0) >= L.MIN_H
end

-- the keep set of an entry for L.diff: its HUD piece, or nil
function L.hudSet(text)
  local id = L.HUD[text]
  return id and { [id] = true } or nil
end

-- what changed between two snapshots of the visible widgets: {key -> {id, width, height, parent = key of the parent}}. added
-- and removed hold only the outermost changed windows (a window that shows brings its children with it: the window is the
-- one named, not a panel inside it). keep: ids that count at any size (L.hudSet)
function L.diff(before, after, keep)
  local function outer(set, other)
    local keys = {}
    for k, w in pairs(set) do
      if not other[k] and L.isWindowLike(w, keep) then
        local inner, p, guard = false, w.parent, 0
        while p and set[p] and guard < 64 do
          if not other[p] and L.isWindowLike(set[p], keep) then inner = true break end
          p, guard = set[p].parent, guard + 1
        end
        if not inner then keys[#keys + 1] = k end
      end
    end
    table.sort(keys)
    return keys
  end
  return {added = outer(after, before), removed = outer(before, after)}
end

-- Party can be shorter than MIN_H. Only its own visibility transition counts,
-- even when another window changes or the same list moves to a different parent.
function L.partyKey(set)
  local keep = L.hudSet('Party')
  for k,w in pairs(set) do
    if keep[w.id] and L.isWindowLike(w, keep) then return k end
  end
end

function L.entryDiff(text, before, after)
  if text ~= 'Party' then return L.diff(before, after, L.hudSet(text)) end
  local old, new = L.partyKey(before), L.partyKey(after)
  return {added = not old and new and {new} or {}, removed = old and not new and {old} or {}}
end

-- the index of the character to enter: the one named character, else the first; nil when the list is empty
function L.pickCharacter(names, wanted)
  if type(names) ~= 'table' or #names == 0 then return nil end
  if wanted then
    for i, n in ipairs(names) do
      if tostring(n):lower() == tostring(wanted):lower() then return i end
    end
  end
  return 1
end

-- the longest the tour can take with n entries and v views (the watchdog must be above it)
function L.worstMs(n, v)
  local per = L.OPEN_WAIT_MS + L.DRAW_MS + L.HOLD_MS + L.CLOSE_MS + L.GAP_MS
  return L.START_MS + v * (3 * L.RESIZE_MS + n * per) + 4 * 120000
end

-- Find the closest turn in the visible corridor. The route walks back on the
-- same tiles, so all four bindings have to work to reach the starting square.
function L.walkProbe(free)
  local dirs = {{'W','S',0,-1}, {'S','W',0,1}, {'A','D',-1,0}, {'D','A',1,0}}
  local blocked = {}
  for n = 0, 6 do
    for _, d in ipairs(dirs) do
      local x, y = n * d[3], n * d[4]
      if n > 0 and not free(x, y) then blocked[d] = true end
      if not blocked[d] and (n > 0 or free(d[3], d[4])) then
        for _, side in ipairs(dirs) do
          if side[3] * d[3] + side[4] * d[4] == 0 and free(x + side[3], y + side[4]) then
            local back = {d[2], d[1], -d[3], -d[4]}
            local across = {side[2], side[1], -side[3], -side[4]}
            if n == 0 then return {d, back, side, across} end
            local route = {}
            for i = 1, n do route[#route+1] = d end
            route[#route+1] = side
            route[#route+1] = across
            for i = 1, n do route[#route+1] = back end
            return route
          end
        end
      end
    end
  end
end

-- Test the title, body and lower edge after the map and other HUD layers settle.
function L.auditWindow(rect, view, reaches)
  local x, y, w, h = rect.x, rect.y, rect.width, rect.height
  assert(w >= 24 and h >= 24 and x >= 0 and y >= 0 and x + w <= view.width and y + h <= view.height,
    'window outside viewport')
  for _,dy in ipairs({9, math.floor(h / 2), h - 10}) do
    for _,dx in ipairs({10, math.floor(w / 2), w - 11}) do
      assert(reaches(x + dx, y + dy), 'covered window at ' .. (x + dx) .. ',' .. (y + dy))
    end
  end
end

function L.auditCollection(data, widgets, expected, groups, violation)
  assert(#data.rows > 0 and #data.rows == data.total, 'incomplete catalog')
  assert(#widgets == #data.pity, 'incomplete pity panel')
  local seen = {}
  for _,p in ipairs(data.pity) do
    assert(expected[p.key] ~= nil and not seen[p.key], 'unknown or duplicate pity row ' .. p.key)
    if not expected[p.key] then violation(p.key) end
    seen[p.key] = true
  end
  for key,on in pairs(expected) do assert(not on or seen[key], 'missing pity row ' .. key) end
  for _,row in ipairs(data.rows) do
    if groups[row.group] == false then violation(row.group) end
  end
  return 'collection rows ' .. #data.rows .. ' pity ' .. #widgets
end

function L.auditQueries(lang)
  assert(lang == 'pt-BR' or lang == 'en', 'unknown search language')
  if lang == 'pt-BR' then return {'waystone', 'atlas das brasas', 'guerra dos reinos'} end
  return {'waystone', 'ember atlas', 'realm war'}
end

-- Compare canonical option IDs, never substrings of localized map or season names.
function L.auditCards(rows, count, query, completed, disabled, violation)
  assert(query == completed, 'search did not run')
  assert(#rows == count, 'incomplete card list')
  local names = {}
  for i,w in ipairs(rows) do
    local key = w.auditKey
    assert(type(key) == 'string' and key:find('%S'), 'missing card key')
    local label = w:recursiveGetChildById('name')
    assert(w:isVisible() and label:isVisible() and label:getText():find('%S'), 'unreadable card')
    if disabled[key] then violation(key) end
    names[i] = key
  end
  return 'cards ' .. count .. ' ' .. table.concat(names, ', ')
end

function L.auditBoards(options, allowed, violation)
  local seen, names = {}, {}
  for i,o in ipairs(options) do
    local key = o.data
    assert(allowed[key] ~= nil and not seen[key], 'unknown or repeated category ' .. tostring(key))
    assert(type(o.text) == 'string' and o.text:find('%S'), 'blank category')
    if not allowed[key] then violation(key) end
    seen[key], names[i] = true, o.text
  end
  for key,on in pairs(allowed) do
    assert(not on or seen[key], 'missing category ' .. key)
  end
  assert(#names > 0, 'empty ranking')
  return names
end

function L.popupMatches(popup, names)
  local left = {}
  for _,name in ipairs(names) do left[name] = (left[name] or 0) + 1 end
  local function visit(w)
    if not w:isVisible() then return end
    local text = w:getText()
    if left[text] then
      left[text] = left[text] - 1
      if left[text] == 0 then left[text] = nil end
    end
    for _,c in ipairs(w:getChildren()) do visit(c) end
  end
  visit(popup)
  return #names > 0 and next(left) == nil
end

return L
