-- run from the repository root: luajit client/overlay/modules/test_uitour/uitourlogic_test.lua
dofile('client/overlay/modules/test_uitour/uitourlogic.lua')
dofile('client/overlay/modules/client_chaos_topbar/topbar_tree.lua')
local L = ChaosUiTourLogic
local Tree = ChaosTopBarTree
local n, bad = 0, 0
local function check(c, what) n = n + 1; if not c then bad = bad + 1; print('FAIL ' .. what) end end
local function env(t) return function(k) return t[k] end end

local function probe(free, expected)
  local route = L.walkProbe(free)
  local x, y, keys = 0, 0, ''
  for _, d in ipairs(route or {}) do
    x, y, keys = x + d[3], y + d[4], keys .. d[1]
    check((x == 0 and y == 0) or free(x, y), 'walk only on free tiles')
  end
  check(keys == expected and x == 0 and y == 0, 'return to start via ' .. expected)
end
probe(function() return true end, 'WSAD')
probe(function(x,y) return (x == 0 and y > 0) or (x == 1 and y == 2) end, 'SSDAWW')
probe(function(x,y) return x == 0 and y == 1 or y == 3 end, '')
probe(function(x,y) return y == 0 end, '')

-- the switch
local cfg = L.parseEnv(env({CHAOS_UITOUR = '1', CHAOS_LIVE_ACCOUNT = 'a1', CHAOS_LIVE_PASSWORD = 'p w', CHAOS_LIVE_CHARACTER = 'Tester Uia'}))
check(cfg and cfg.account == 'a1' and cfg.password == 'p w' and cfg.character == 'Tester Uia', 'armed with account, password and character')
check(cfg and #cfg.views == #L.VIEWS and cfg.only == nil, 'every view and every window by default')
local c0, why0 = L.parseEnv(env({CHAOS_LIVE_ACCOUNT = 'a1', CHAOS_LIVE_PASSWORD = 'x'}))
check(c0 == nil and why0 == 'off', 'no switch: off, whatever else is set')
check(L.parseEnv(env({CHAOS_UITOUR = 'yes', CHAOS_LIVE_ACCOUNT = 'a', CHAOS_LIVE_PASSWORD = 'x'})) == nil, 'only 1 arms it')
local c1, why1 = L.parseEnv(env({CHAOS_UITOUR = '1', CHAOS_LIVE_ACCOUNT = 'a'}))
check(c1 == nil and why1:find('password', 1, true), 'no password: refused with the reason')
check(L.parseEnv(nil) == nil and L.parseEnv(function() error('boom') end) == nil, 'no getenv or one that throws: off')
local c2 = L.parseEnv(env({CHAOS_UITOUR = '1', CHAOS_LIVE_ACCOUNT = 'a', CHAOS_LIVE_PASSWORD = 'x', CHAOS_UITOUR_VIEWS = 'mobile',
  CHAOS_UITOUR_ONLY = 'game_bank, game_market'}))
check(c2 and #c2.views == 1 and c2.views[1].id == 'mobile', 'one view by name')
check(c2 and c2.only.game_bank and c2.only.game_market, 'only some windows')
local cv = L.parseEnv(env({CHAOS_UITOUR = '1', CHAOS_LIVE_ACCOUNT = 'a', CHAOS_LIVE_PASSWORD = 'x', CHAOS_UITOUR_VIDEO = '1',
  CHAOS_UITOUR_STONE = '40150,40560,7', CHAOS_UITOUR_START = ' 40112, 40586 ,7'}))
check(cv and cv.video and cv.stone.x == 40150 and cv.stone.z == 7 and cv.start.y == 40586, 'the video, the stone and the start')
check(cfg and not cfg.video and cfg.stone == nil, 'no video by default')
check(L.parsePos('1,2') == nil and L.parsePos('1,2,16') == nil and L.parsePos('a,b,c') == nil and L.parsePos(nil) == nil, 'bad positions refused')
check(L.dist({x = 1, y = 1, z = 7}, {x = 4, y = 3, z = 7}) == 3 and L.dist({x = 1, y = 1, z = 7}, {x = 1, y = 1, z = 6}) == math.huge, 'distance')
do
  local h = L.hop({x = 100, y = 100, z = 7}, {x = 195, y = 15, z = 7}, 10)
  check(h.x == 110 and h.y == 90 and h.z == 7, 'a hop goes 10 tiles each way at most')
  local e = L.hop({x = 100, y = 100, z = 7}, {x = 104, y = 97, z = 7}, 10)
  check(e.x == 104 and e.y == 97, 'a close target is the hop itself')
  local v = L.hop({x = 100, y = 100, z = 7}, {x = 195, y = 15, z = 7}, 6, 4)
  check(v.x == 106 and v.y == 96, 'a hop inside the view: 6 east-west, 4 north-south')
  check(L.sign(-3) == -1 and L.sign(0) == 0 and L.sign(9) == 1, 'sign')
  check(L.stepDir({x = 5, y = 5, z = 7}, {x = 4, y = 4, z = 7}) == 7 and L.stepDir({x = 5, y = 5, z = 7}, {x = 5, y = 6, z = 7}) == 2,
    'step directions')
  check(L.stepDir({x = 5, y = 5, z = 7}, {x = 7, y = 5, z = 7}) == nil, 'no step two tiles away')
end
local c3, why3 = L.parseEnv(env({CHAOS_UITOUR = '1', CHAOS_LIVE_ACCOUNT = 'a', CHAOS_LIVE_PASSWORD = 'x', CHAOS_UITOUR_VIEWS = 'tv'}))
check(c3 == nil and why3:find('view', 1, true), 'an unknown view is refused')

-- the views: even sizes (x11grab and H.264), the desktop 1280 x 720 and a phone-like 960 x 540
local sizes = {}
for _, v in ipairs(L.VIEWS) do
  check(v.width % 2 == 0 and v.height % 2 == 0, 'view ' .. v.id .. ' is an even size')
  check(v.id:match('^[a-z]+$') ~= nil, 'view id ' .. v.id .. ' is [a-z]')
  sizes[v.id] = v.width .. 'x' .. v.height
end
check(sizes.desktop == '1280x720' and sizes.mobile == '960x540', 'desktop 1280x720 and mobile 960x540')
check(L.VIEWS[1].width >= L.VIEWS[2].width and L.VIEWS[1].height >= L.VIEWS[2].height, 'the first view is the largest (the screen size)')

-- every card of the hub tree has a stable NAME, and every NAME is unique and safe for a file name
local cards, byName = {}, {}
for _, hub in ipairs(Tree.HUBS) do
  for _, tab in ipairs(hub.tabs) do
    for _, card in ipairs(tab.cards) do cards[#cards + 1] = card end
  end
end
check(#cards > 50, 'the tree has its cards')
for _, card in ipairs(cards) do
  check(L.NAMES[card] ~= nil, 'the card "' .. card .. '" has a NAME in uitourlogic.lua NAMES')
end
for text, name in pairs(L.NAMES) do
  check(L.validName(name), 'NAME ' .. name .. ' is [a-z0-9_]')
  check(byName[name] == nil, 'NAME ' .. name .. ' once (' .. text .. ', ' .. tostring(byName[name]) .. ')')
  byName[name] = text
end
for _, s in pairs(L.SCREENS) do
  check(L.validName(s) and byName[s] == nil, 'screen ' .. s .. ' is a free NAME')
end
for text in pairs(Tree.PIN_ONLY or {}) do check(L.NAMES[text] ~= nil, 'the pin-only entry ' .. text .. ' has a NAME') end
for text in pairs(L.SKIP) do check(L.NAMES[text] ~= nil, 'skipped ' .. text .. ' is an entry of the table') end
for _, text in ipairs(L.EXTRA) do check(L.NAMES[text] ~= nil, 'extra ' .. text .. ' has a NAME') end

-- the plan
local plan, skipped = L.plan(Tree.HUBS)
local inPlan = {}
for _, p in ipairs(plan) do
  check(not inPlan[p.name], 'planned once: ' .. p.name)
  inPlan[p.name] = p.text
end
check(#plan + #skipped == #cards + #L.EXTRA, 'every card and extra is planned or skipped')
check(inPlan.client_settings == 'Options', 'Options is in the tour')
check(inPlan.game_shop == 'Store', 'the Store is in the tour')
for _, s in ipairs(skipped) do check(L.SKIP[s.text] and s.why ~= '', 'skipped with a reason: ' .. s.text) end
check(not inPlan.client_chaos_topbar__logout and not inPlan.client_chaos_topbar__exit, 'never Logout or Exit')
check(not inPlan.game_townportal__town_portal, 'never the portal spell')
check(plan[1].text == Tree.HUBS[1].tabs[1].cards[1], 'the tree order')
local only = L.plan(Tree.HUBS, {game_bank = true, client_chaos_topbar__exit = true})
check(#only == 1 and only[1].name == 'game_bank', 'only the named windows (a skipped one stays out)')
local fresh = L.plan({{tabs = {{cards = {'Brand New Window', 'Bank'}}}}})
check(fresh[1].name == 'entry_brand_new_window' and fresh[2].name == 'game_bank', 'a card without a row gets entry_<slug>')
check(#L.plan(nil) == #L.EXTRA, 'no tree: only the extras')
check(L.slug(' Raid: Ashen Sepulchre ') == 'raid_ashen_sepulchre' and L.slug('!!') == 'entry', 'slug')

-- the still line and the script's reading of it (tools/ci/ui_tour.sh: the same pattern)
local line = 'INFO: uitour: ' .. L.stillLine(L.VIEWS[2], 'game_bank', 'entry "Bank" shows bankWindow')
local v, name, w, h = L.parseStill(line)
check(v == 'mobile' and name == 'game_bank' and w == 960 and h == 540, 'the still line reads back')
check(L.parseStill('uitour: still Desktop/x 1x1') == nil and L.parseStill('uitour: ready') == nil, 'other lines are not stills')
local f = io.open('tools/ci/ui_tour.sh', 'r')
if f then
  local sh = f:read('*a')
  f:close()
  check(sh:find('uitour: still ([a-z]+)\\/([a-z0-9_]+) ([0-9]+)x([0-9]+)', 1, true) ~= nil, 'ui_tour.sh reads the same still pattern')
  check(sh:find('CHAOS_UITOUR=1', 1, true) ~= nil, 'ui_tour.sh arms the tour')
  check(sh:find(L.ENV_VIEWS, 1, true) ~= nil and sh:find(L.ENV_ONLY, 1, true) ~= nil, 'ui_tour.sh passes the views and the window list')
end

-- the diff of visible widgets
local function wd(id, parent, wdt, hgt) return {id = id, parent = parent, width = wdt or 300, height = hgt or 200} end
local before = {r = wd('root', nil, 1280, 720), ['r/a'] = wd('a', 'r')}
local after = {r = before.r, ['r/a'] = before['r/a'], ['r/b'] = wd('bankWindow', 'r'), ['r/b/x'] = wd('list', 'r/b'),
  ['r/t'] = wd('timer', 'r', 40, 12), ['r/h'] = wd('howWindow', 'r')}
local d = L.diff(before, after)
check(#d.added == 1 and d.added[1] == 'r/b' and #d.removed == 0, 'the new window, not its children, not a small label, not the card')
local d2 = L.diff(after, before)
check(#d2.removed == 1 and d2.removed[1] == 'r/b' and #d2.added == 0, 'a window that went away')
local small = {r = before.r, ['r/s'] = wd('slot', 'r', 30, 30), ['r/s/w'] = wd('inner', 'r/s')}
local d3 = L.diff(before, small)
check(#d3.added == 1 and d3.added[1] == 'r/s/w', 'a window inside a new small holder is still found')
check(#L.diff(before, before).added == 0, 'nothing changed')
check(not L.isWindowLike({id = 'notificationPanel', width = 300, height = 200}), 'a toast is no window (Inventory showed only one)')
-- a HUD piece of an entry counts at any size (seventh review: the empty Task Tracker is 210 x 54)
local hud = {r = before.r, ['r/a'] = before['r/a'], ['r/t'] = wd('bestiaryTracker', 'r', 210, 54)}
check(#L.diff(before, hud).added == 0, 'a small HUD piece is no window by default')
local dh = L.diff(before, hud, L.hudSet('Task Tracker'))
check(#dh.added == 1 and dh.added[1] == 'r/t', 'the Task Tracker HUD counts for its own entry')
do
  local compact = {p = wd('PartyWindow', 'r', 176, 55)}
  local other = {x = wd('partyFinderWindow', 'r', 420, 300)}
  check(#L.entryDiff('Party', {}, compact).added == 1, 'compact party opened')
  check(#L.entryDiff('Party', compact, {}).removed == 1, 'party starts open')
  check(#L.entryDiff('Party', {}, other).added == 0, 'unrelated window cannot pass')
  check(#L.entryDiff('Party', compact, {q = compact.p}).added == 0, 'reparenting is no toggle')
  check(#L.entryDiff('Party Finder', {}, compact).added == 0, 'threshold unchanged elsewhere')
  check(not L.partyKey({p = wd('PartyWindow', 'r', 176, 0)}), 'zero height cannot pass')
end
check(L.hudSet('Bank') == nil, 'an entry with no HUD piece has no keep set')
for text, id in pairs(L.HUD) do
  check(L.NAMES[text] ~= nil and type(id) == 'string' and id ~= '', 'HUD piece of a named card: ' .. text)
end

-- the screen fit's tries of a pictured window, lowest target first
check(L.fitLine({id = 'mobile'}, 'game_riftatlas__rift_atlas', 'riftAtlasWindow', {[494] = 'squeezed: a', [436] = 'under the bottom: b'})
  == 'fit mobile/game_riftatlas__rift_atlas riftAtlasWindow: 436: under the bottom: b | 494: squeezed: a', 'fit line')
check(L.fitLine({id = 'mobile'}, 'x', 'w', nil) == nil and L.fitLine({id = 'mobile'}, 'x', 'w', {}) == nil, 'no fit line without tries')

-- timing: the script has time to grab, the watchdog is above the worst tour
check(L.HOLD_MS >= 1500, 'the window stays long enough for the screen grab')
check(L.WATCHDOG_MS > L.worstMs(#plan, #L.VIEWS), 'the watchdog is above the worst case of the whole tour')
check(L.pickCharacter({'Tester Aka', 'Tester Uia'}, 'tester uia') == 2, 'the named character, any case')
check(L.pickCharacter({'A'}) == 1 and L.pickCharacter({}) == nil, 'first, or none')

-- a second destroy: one line with the id and the caller
local dl = L.destroyLine('widget16074', '\nstack traceback:\n\tmodules/x/x.lua:12: in function terminate')
check(dl == 'uitour: second destroy of widget16074: stack traceback: | modules/x/x.lua:12: in function terminate', 'destroy line: ' .. dl)
check(L.destroyLine(nil, nil) == 'uitour: second destroy of ?: ', 'destroy line without id or trace')

-- the passive tree's build state at its picture
local tl = L.treeLine({id = 'desktop'}, {builtFor = '1:5', jobsDone = 3, jobs = 9, vocationKnown = true, builds = 1, lastBuildMs = 840, layers = 1})
check(tl == 'uitour: tree desktop: built 1:5, building -, jobs 3/9, vocation known, builds 1, last build 840 ms, layers 1', 'tree line: ' .. tl)
check(L.treeLine(nil, nil):find('vocation unknown', 1, true) ~= nil, 'tree line without state')

check(L.auditQueries('pt-BR')[2] == 'atlas das brasas', 'Portuguese search')
check(L.auditQueries('en')[3] == 'realm war', 'English search')
local opts = {{data='maps', text='Waystone Maps'}, {data='season', text='Self-Found'}}
local flags = {maps=true, season=true, race=false}
local hit
local function flag(key) hit = key end
local names = L.auditBoards(opts, flags, flag)
check(not hit and #names == 2, 'maps and seasonal Self-Found are legitimate')
local function widget(text, children)
  return {getText=function() return text end, getChildren=function() return children or {} end,
          isVisible=function() return true end}
end
check(not L.popupMatches(widget(names[1]), names), 'partial popup')
check(L.popupMatches(widget('', {widget(names[2]), widget(names[1])}), names), 'visible popup')
opts[3] = {data='race', text='Corrida'}
L.auditBoards(opts, flags, flag)
check(hit == 'race', 'race disabled despite localized name')
hit, flags.race = nil, true
L.auditBoards(opts, flags, flag)
check(not hit, 'race switched on')
check(not pcall(L.auditBoards, {}, flags, flag), 'no ranking data')
check(not pcall(L.auditBoards, {{text='?'}}, flags, flag), 'unreadable category')
local map, atlas = widget('Waystone'), widget('Atlas')
map.auditKey, atlas.auditKey = 'map', 'atlas'
map.recursiveGetChildById = function(w) return w end
atlas.recursiveGetChildById = map.recursiveGetChildById
local off = {atlas=true}
L.auditCards({map}, 1, 'waystone', 'waystone', off, flag)
check(not hit, 'legitimate map result')
L.auditCards({atlas}, 1, nil, nil, off, flag)
check(hit == 'atlas', 'disabled card in menu')
hit = nil
L.auditCards({map, atlas}, 2, 'waystone', 'waystone', off, flag)
check(hit == 'atlas', 'disabled search result')
check(not pcall(L.auditCards, {}, 0, 'atlas', nil, off, flag), 'missing search completion')
check(not pcall(L.auditCards, {}, 1, nil, nil, off, flag), 'missing widget')
check(pcall(L.auditCards, {}, 0, 'atlas', 'atlas', off, flag), 'completed empty search')
local data = {rows = {{group = 'hunt'}}, total = 1, pity = {{key = 'rift'}}}
local expected = {rift = true, divine = false}
hit = nil
L.auditCollection(data, {{}}, expected, {}, flag)
check(not hit, 'active rows')
data.pity[2] = {key = 'divine'}
L.auditCollection(data, {{}, {}}, expected, {}, flag)
check(hit == 'divine', 'disabled forge row')
check(not pcall(L.auditCollection, data, {}, expected, {}, flag), 'missing rendered rows')
check(L.hudSet('Quest Tracker').questTracker, 'track the base widget even when minimized')
for _,view in ipairs({{width=1280, height=720}, {width=960, height=540}}) do
  local rect = {x=view.width-176, y=1, width=176, height=120}
  local function belowMap(x,y) return x < view.width-266 or y >= 230 end
  check(not pcall(L.auditWindow, rect, view, belowMap), 'only a sliver of the title above Map View')
  rect.y = 232
  check(pcall(L.auditWindow, rect, view, belowMap), 'clear below Map View')
  check(not pcall(L.auditWindow, rect, view, function(_,y) return y < 280 end), 'covered body')
  rect.y = view.height-119
  check(not pcall(L.auditWindow, rect, view, belowMap), 'one pixel below viewport')
end
assert(loadfile('tools/ci/ui_tour_menu.lua'))
assert(loadfile('tools/ci/ui_tour_probe.lua'))

print(('uitourlogic_test: %d checks, %d failures'):format(n, bad))
os.exit(bad == 0 and 0 or 1)
