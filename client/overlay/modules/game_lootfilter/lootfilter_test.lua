-- luajit lootfilter_test.lua && lua5.3 lootfilter_test.lua
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'lootfilterlogic.lua')
local L = LootFilterLogic
local fails = 0
local function eq(a, b, what)
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

eq(#L.RARITY_IDS, 6, 'six rarities an item can carry (Unique is the unique flag)')
eq(L.rarityName(3), 'Magic', 'name 3') eq(L.rarityName(4), 'Rare', 'name 4')
eq(L.rarityName(5), 'Legendary', 'name 5') eq(L.rarityName(10), 'Divine', 'name 10')
eq(L.rarityName(7), 'Legendary', 'an old Mythic is Legendary') eq(L.rarityName(13), 'Divine', 'an old Cosmic is Divine')
eq(L.canon(9), 5) eq(L.canon(12), 10) eq(L.canon(0), 0) eq(L.canon(99), 10)
eq(L.rarityName(0), nil, 'no rarity')

local s = L.normalize({ highlight = 4, dim = 2, show = { supplies = false } })
eq(s.lootMin, 0, 'missing field = default')
eq(s.show.supplies, false, 'category off')
eq(s.show.other, true, 'category on')
eq(L.normalize({ highlight = 40 }).highlight, 10, 'clamped to Divine')
eq(L.normalize({ highlight = 7 }).highlight, 5, 'a threshold saved with an old id is the rarity it became')
eq(L.normalize(nil).highlight, 3, 'nil = defaults')
-- O749: the Rarity Autoloot floor goes up to Rare; a Legendary floor saved before reads as Rare
eq(L.LOOT_FROM_MAX, 4, 'the Rarity Autoloot cap is Rare')
eq(L.normalize({ lootFrom = 5 }).lootFrom, 4, 'a Legendary floor is clamped to Rare')
eq(L.normalize({ lootFrom = 10 }).lootFrom, 4, 'a Divine floor is clamped to Rare')
eq(L.normalize({ lootFrom = 3 }).lootFrom, 3, 'a Magic floor stays')
eq(L.normalize({ lootMin = 5 }).lootMin, 5, 'the list floor is not capped')

-- O869: the lean loot chain routes (mirror of lootfilter_core.lua)
eq(#L.ROUTE_ROWS, 8, 'eight route rows')
eq(s.routes.rare, 'show', 'default: Rare stays in bag') eq(s.routes.common, 'show', 'default: Common stays in bag')
eq(s.routes.other, 'show', 'default: other loot stays in the bag')
eq(L.normalize({ routes = { orbs = 'sell' } }).routes.orbs, 'loot', 'an orb is never sold: the default')
eq(L.normalize({ routes = { magic = 'sell', rare = 'nope' } }).routes.magic, 'sell', 'a legal action stays')
eq(L.normalize({ routes = { rare = 'nope' } }).routes.rare, 'show', 'an unknown action is the default')
eq(#L.routeActions('orbs'), 4, 'orbs: no Sell option') eq(#L.routeActions('rare'), 5, 'rare: five options')
eq(L.routeRow({ gd = 1, g = 'currency' }), 'gold', 'gold')
eq(L.routeRow({ r = 5, g = 'equipment' }), 'fixed', 'Legendary always flies')
eq(L.routeRow({ r = 10, g = 'equipment' }), 'fixed', 'Divine always flies')
eq(L.routeRow({ r = 2, g = 'equipment', st = 1 }), 'fixed', 'a set piece always flies')
eq(L.routeRow({ r = 4, g = 'equipment' }), 'rare', 'Rare row') eq(L.routeRow({ r = 0, g = 'equipment' }), 'common', 'no rarity = Common')
eq(L.routeRow({ o = 1, g = 'currency' }), 'orbs', 'orbs') eq(L.routeRow({ m = 1, g = 'other' }), 'materials', 'materials')
eq(L.routeRow({ g = 'supplies' }), 'supplies', 'supplies') eq(L.routeRow({ g = 'other' }), 'other', 'other')
eq(L.routeOf({ u = 1 }, { rare = 'hide' }), 'explode', 'a unique explodes whatever the routes')
local hid = L.normalize({ routes = { magic = 'hide', other = 'hide' } })
eq(L.classify({ r = 3, g = 'equipment' }, hid), 'dim', 'a hidden row is dimmed')
eq(L.classify({ r = 0, g = 'other' }, hid), 'dim', 'hidden other loot is dimmed')
eq(L.classify({ o = 1, g = 'currency' }, L.normalize({ routes = { orbs = 'hide' } })), 'highlight', 'an orb still glows')
eq(L.classify({ r = 4, g = 'equipment' }, hid), 'highlight', 'Rare not hidden: glows')

eq(L.classify({ r = 4, g = 'equipment' }, s), 'highlight', 'Rare glows')
eq(L.classify({ r = 3, g = 'equipment' }, s), 'normal', 'Magic plain')
eq(L.classify({ r = 8, g = 'equipment' }, L.normalize({ highlight = 5 })), 'highlight', 'an old Chaos item glows from Legendary')
eq(L.classify({ r = 1, g = 'equipment' }, s), 'dim', 'Common dimmed')
eq(L.classify({ r = 0, g = 'supplies' }, s), 'dim', 'supplies off')
eq(L.classify({ u = 1, g = 'equipment' }, s), 'highlight', 'unique (JSON 1)')
eq(L.classify({ o = true, g = 'currency' }, { highlight = 0, dim = 10, show = { currency = false } }), 'highlight', 'orb')
eq(L.classify({ r = 0, g = 'other' }, s), 'normal', 'other shown')
eq(s.tier, 0, 'tier rule off by default')
local ts = L.normalize({ highlight = 5, tier = 7 })
eq(ts.tier, 7, 'tier rule')
eq(L.classify({ r = 1, t = 7, g = 'equipment' }, ts), 'highlight', 'a T7 modifier glows on Common gear')
eq(L.classify({ r = 1, t = 6, g = 'equipment' }, ts), 'normal', 'T6 does not')
eq(L.normalize({ tier = 99 }).tier, 8, 'tier clamped')

eq(L.color({ r = 5 }), '#ffd040', 'legendary colour')
eq(L.color({ u = 1, r = 5 }), L.UNIQUE_COLOR, 'unique colour')
eq(L.color({ o = 1 }), L.ORB_COLOR, 'orb colour')
eq(L.color({ r = 0 }), nil, 'no colour')
eq(L.glowStyle({ o = 1 }), 'soft', 'an orb glows softly')
eq(L.glowStyle({ o = true, r = 0 }), 'soft', 'an orb without rarity glows softly')
eq(L.glowStyle({ r = 5 }), 'glow', 'gear keeps the wide glow')
eq(L.glowStyle({ u = 1, o = 1 }), 'glow', 'a unique keeps the wide glow')
eq(L.glowStyle({}), 'glow', 'default glow')

eq(L.label({ nm = 'Dawnforged Helmet', r = 5 }), '[Legendary] Dawnforged Helmet', 'label')
eq(L.label({ nm = 'Soulreaper', u = 1 }), '[Unique] Soulreaper', 'unique label')
eq(L.tooltip({ nm = 'gold coin', c = 50, left = 20 }), '50x gold coin\n20 left in the corpse\nClick: loot all   Shift+click: loot one', 'stack tooltip')
eq(L.tooltip({ nm = 'Sword', r = 3, c = 1, left = 0 }), '[Magic] Sword\nLooted (or gone)', 'gone tooltip')
eq(L.tooltip({ nm = 'Sword', c = 1, left = 1 }), 'Sword\nClick: loot', 'single tooltip')
eq(L.tooltip({ nm = 'Sword', r = 4, c = 1, left = 1, x = 'Attack Speed +5%; Life on Kill +12' }),
  '[Rare] Sword\nAttack Speed +5%; Life on Kill +12\nClick: loot', 'tooltip with Chaos modifiers')
eq(L.thresholdText(0), 'Off', 'off')
eq(L.thresholdText(5), 'Legendary+', 'threshold')

local list = { 1, 2, 3, 4 }
local dropped = L.trim(list, 2)
eq(#list, 2, 'trimmed')
eq(list[1], 3, 'oldest dropped')
eq(dropped[2], 2, 'dropped keys')

-- loot feed rows: the monster icon and the item icons, no text
local o = L.outfit({ type = 34, head = 10, body = 20, legs = 30, feet = 40, addons = 3, shader = 'orange_energizer' })
eq(o.type .. ',' .. o.head .. ',' .. o.body .. ',' .. o.legs .. ',' .. o.feet .. ',' .. o.addons .. ',' .. o.auxType,
  '34,10,20,30,40,3,0', 'outfit for UICreature')
eq(o.shader, 'orange_energizer', 'tier shader kept')
eq(L.outfit({ type = 0, auxType = 2148 }).auxType, 2148, 'item look')
eq(L.outfit({ type = 0 }), nil, 'nothing to draw')
eq(L.outfit(nil), nil, 'no look (older server)')
eq(L.outfit({ type = '35', head = 999 }).head, 0, 'colour out of range')
eq(L.outfit({ type = 35, shader = '' }).shader, nil, 'no empty shader')
local t0 = os.time({ year = 2026, month = 10, day = 10, hour = 14, min = 32, sec = 5 })
eq(L.killTip('Dragon', t0), 'Dragon\nKilled at 14:32:05', 'monster tooltip')
eq(L.killTip(nil, t0, true), 'Unknown creature\nKilled at 14:32:05\nNothing to loot', 'empty corpse tooltip')
local row = L.feedRow({ k = '7', m = 'Dragon', look = { type = 34 }, items = { { id = 3031, c = 50, left = 50 }, 'junk', { n = 5, id = 1 } } }, t0)
eq(row.k, 7, 'kill id')
eq(row.outfit.type, 34, 'row outfit')
eq(row.empty, false, 'not empty')
eq(#row.items .. ':' .. row.items[1].n .. ':' .. row.items[2].n, '2:1:5', 'items in order, entry numbers kept')
row = L.feedRow({ k = 8, m = 'Rat', look = { type = 21 }, items = {} }, t0)
eq(row.empty, true, 'an empty corpse is a row too')
eq(row.tip, 'Rat\nKilled at 14:32:05\nNothing to loot', 'its tooltip')
eq(L.feedRow({ m = 'Rat' }, t0), nil, 'no kill id')
local c, gone = L.iconCount({ c = 50, left = 20 })
eq(c .. tostring(gone), '20false', 'count left in the corpse')
c, gone = L.iconCount({ c = 50, left = 0 })
eq(c .. tostring(gone), '50true', 'gone: the dropped count, greyed')
c, gone = L.iconCount({ c = 1 })
eq(c .. tostring(gone), '1false', 'no left yet')

-- rule counters and sounds (mirror of the server's lootfilter_core.lua)
local snd = L.normalizeSound(nil)
eq(snd.rules.unique .. snd.rules.power .. snd.rules.orb .. '/' .. snd.vol, '510/70', 'sound defaults like the server')
eq(snd.hunt, true, 'hunt tracker on by default')
local file, gain, rule = L.pickSound({ orb = 3, unique = 1 }, snd)
eq(file, '/modules/game_lootfilter/sounds/fanfare.ogg', 'unique first')
eq(gain, 0.7, 'volume as gain')
eq(rule, 'unique', 'the rule that played')
eq(L.pickSound({ orb = 3 }, snd), nil, 'orbs silent by default')
eq(L.pickSound({ rarity = 1, tier = 1 }, L.normalizeSound({ rules = { rarity = 0, tier = 3 } })), '/modules/game_lootfilter/sounds/ping.ogg',
  'a rule without sound is skipped')
eq(L.pickSound({ unique = 1 }, L.normalizeSound({ mute = true })), nil, 'mute all')
eq(L.pickSound({ unique = 1 }, L.normalizeSound({ vol = 0 })), nil, 'volume 0')
eq(L.pickSound(nil, snd), nil, 'no hits')
local n = L.normalizeSound({ rules = { unique = 9, orb = '2', bogus = 1 }, vol = 300, mute = 1, hunt = false })
eq(n.rules.unique .. n.rules.orb .. '/' .. n.vol .. tostring(n.mute) .. tostring(n.hunt), '02/100truefalse', 'normalized')
eq(L.soundFile(2), '/modules/game_lootfilter/sounds/bell.ogg', 'sound file')
eq(L.soundFile(0), nil, 'none')
eq(#L.SOUNDS, 5, 'five sounds')
eq(L.countLine({ session = { orb = 3 }, total = { orb = 1234 } }, 'orb'), 'Session 3   Total 1,234', 'counter line')
eq(L.countLine(nil, 'orb'), 'Session 0   Total 0', 'no counters yet')
local hr = L.huntRows({ session = { power = 2 }, total = { power = 7, tier = -1 } })
eq(#hr .. hr[2].key .. hr[2].session .. hr[2].total .. hr[4].total, '5power270', 'hunt rows')
-- the sound files the window offers exist (generated by client/tools/gen_lootfilter_sounds.py)
for _, s in ipairs(L.SOUNDS) do
  local f = io.open(dir .. 'sounds/' .. s.key .. '.ogg', 'rb')
  eq(f ~= nil, true, 'sound file ' .. s.key)
  if f then eq(f:read(4), 'OggS', 'Ogg ' .. s.key) f:close() end
end

-- the container redraw coalescer: a sale of 255 items is 510 engine calls (onSizeChange + onRemoveItem per item);
-- they become one scheduled redraw per container, and the redraw sees the last state
do
  local queue = {}
  local request = L.coalescer(function(fn) queue[#queue + 1] = fn end)
  local runs, seen, state = 0, nil, 0
  local function redraw() runs = runs + 1 seen = state end
  local scheduled = 0
  for i = 1, 255 do
    state = i
    if request(5, redraw) then scheduled = scheduled + 1 end -- onSizeChange
    if request(5, redraw) then scheduled = scheduled + 1 end -- onRemoveItem
  end
  eq(scheduled, 1, 'coalescer: 510 calls schedule one run')
  eq(#queue, 1, 'coalescer: one event queued')
  eq(request(6, redraw), true, 'coalescer: another container has its own run')
  for _, fn in ipairs(queue) do fn() end
  queue = {}
  eq(runs, 2, 'coalescer: one run per container')
  eq(seen, 255, 'coalescer: the run sees the last state')
  eq(request(5, redraw), true, 'coalescer: after the run a new change schedules again')
  eq(#queue, 1, 'coalescer: queued again')
  local boom = L.coalescer(function(fn) pcall(fn) end)
  boom(1, function() error('x') end)
  eq(boom(1, function() end), true, 'coalescer: a run that failed does not block the key')
end

-- a peek row only dresses the item it describes (owner 2026-11-02: a plain Nightmare Blade with the gold frame)
do
  local function item(id, attrs)
    return { getId = function() return id end,
      getCustomAttribute = function(_, k) return attrs and attrs[k] or 0 end }
  end
  -- the bag as the last peek saw it: slot 0 a Legendary blade, slot 1 an orb
  local rows = { [0] = { id = 7400, r = 5, u = 0, o = 0, g = 'equipment' }, [1] = { id = 9000, r = 0, u = 0, o = 1 } }
  local legendary, plain = item(7400, { [1] = 5 }), item(7400, {})
  eq(L.rowFits(rows[0], legendary, true), true, 'the row of the item in the slot fits')
  -- the Legendary blade leaves, a plain copy slides into slot 0 before the next peek answers
  eq(rows[0].id == plain:getId(), true, 'the old match (id only) took the stale row: the bug')
  eq(L.color(rows[0]), '#ffd040', 'and drew the Legendary gold on it')
  eq(L.rowFits(rows[0], plain, true), false, 'a plain item does not take a Legendary row')
  eq(L.rowFits({ id = 7400, r = 0, u = 0 }, legendary, true), false, 'nor a Legendary item a plain row')
  eq(L.rowFits({ id = 7400, r = 7, u = 0 }, legendary, true), true, 'an old id is the rarity it became')
  eq(L.rowFits({ id = 7400, r = 0, u = 1 }, item(7400, { [4] = 1 }), true), true, 'unique row, unique item')
  eq(L.rowFits({ id = 7400, r = 0, u = 1 }, plain, true), false, 'unique row, plain item')
  eq(L.rowFits(rows[1], item(9000, {}), true), true, 'an orb (no rarity) still fits')
  eq(L.rowFits(rows[0], item(7401, { [1] = 5 }), true), false, 'another item id')
  eq(L.rowFits(rows[0], plain, false), true, 'without the attributes only the id can be told')
  eq(L.rowFits(nil, plain, true), false, 'no row') eq(L.rowFits(rows[0], nil, true), false, 'empty slot')
  eq(L.rowFits(rows[0], { getId = function() return 7400 end }, true), true, 'an item without the method: id only')
end

-- the short Filter page (UI tour 2026-12-10): chosen by the room the screen leaves, never by $mobile
eq(L.shortLayout(476), true, '960 x 540: short')
eq(L.shortLayout(556), true, '1280 x 720 with the hotbar: short')
eq(L.shortLayout(656), false, '1280 x 720 without the hotbar: full')
eq(L.shortLayout(nil), false, 'a phone (no room): the style and its $mobile rules')
eq(L.shortLayout(0 / 0), false, 'no number')
do
  local f = io.open(dir .. 'lootfilter.otui', 'r')
  local src = f and f:read('*a') or ''
  if f then f:close() end
  eq(src:find('id: lootFilterWindow\n  size: 780 ' .. L.FULL_HEIGHT, 1, true) ~= nil, true, 'FULL_HEIGHT is the style height')
  for _, id in ipairs({ 'presetHeading', 'presets', 'presetInfo', 'corpseCard', 'codeEdit', 'exportButton', 'importButton',
      'previewHeading', 'savedLabel', 'pouchButton' }) do
    eq(src:find('id: ' .. id .. '\n', 1, true) ~= nil, true, id .. ' in lootfilter.otui')
  end
  -- the short page's rows: tabs 28 + 8, presets row 24, card 4 + 250, code row 4 + 24, heading 4 + 18, icons 4 + 38
  local short = 28 + 8 + 24 + 4 + 250 + 4 + 24 + 4 + 18 + 4 + 38
  eq(short <= 476 - 48, true, 'the short page fits a 476 high window less its title and frame')
end
-- audit regression: lootfilter cancels syncEvent, saveEvent, soundSaveEvent, and peekEvents on onGameEnd/terminate
do
  local fh = assert(io.open(dir .. 'lootfilter.lua', 'r'))
  local src = fh:read('*a'); fh:close()
  local ge = src:match('local function onGameEnd%(%)(.-)\nend') or ''
  local tm = src:match('function terminate%(%)(.-)\nend') or ''
  for _, name in ipairs({ 'syncEvent', 'saveEvent', 'soundSaveEvent', 'peekEvents' }) do
    eq(ge:find(name, 1, true) ~= nil, true, 'onGameEnd cancels ' .. name)
    eq(tm:find(name, 1, true) ~= nil, true, 'terminate cancels ' .. name)
  end
end

-- ---------------------------------------------------------------- the loot feed in its own window (O1217)
do
  local r = L.feedRect(nil, 1280, 600)
  eq(r.x .. ',' .. r.y .. ',' .. r.width .. ',' .. r.height, '12,205,260,190', 'first place: left edge, half way down')
  r = L.feedRect({ x = 5000, y = -40, width = 20, height = 5000 }, 1280, 600)
  eq(r.x .. ',' .. r.y .. ',' .. r.width .. ',' .. r.height, '1150,0,130,600', 'kept on screen, inside its limits')
  r = L.feedRect({ x = 0 / 0, y = 'x', width = math.huge }, 100, 80)
  eq(r.x .. ',' .. r.y .. ',' .. r.width .. ',' .. r.height, '0,0,100,80', 'broken numbers, a tiny screen')
  local f = L.feedSettings(nil, nil)
  eq(f.detached, false, 'the feed starts in the chat')
  eq(f.x, nil, 'no place yet')
  local node = L.feedStore(nil, 'Vexa', { detached = true, x = 30, y = 40, width = 300, height = 200 })
  f = L.feedSettings(node, 'Vexa')
  eq(f.detached and f.x + f.y + f.width + f.height, 570, 'kept per character')
  eq(L.feedSettings(node, 'Rook').detached, false, 'another character has its own')
  eq(L.feedSettings({ Vexa = { detached = 'true', x = '7', y = '8' } }, 'Vexa').detached, true, 'text values of the settings file')
end

-- the real lootfilter.lua on a small fake engine: out of the chat, moved, resized, back, a relog
do
  local env = setmetatable({}, { __index = _G })
  local Widget = {}
  local function new(id, parent, w, h)
    local o = setmetatable({ _id = id, _c = {}, _vis = true, _w = w or 100, _h = h or 20, _ml = 0, _mt = 0 }, Widget)
    if parent then o._p = parent; parent._c[#parent._c + 1] = o; rawset(parent, id, o) end
    return o
  end
  Widget.__index = function(_, k)
    local v = rawget(Widget, k)
    if v ~= nil then return v end
    if type(k) == 'string' and (k:match('^set') or k:match('^add') or k == 'fill' or k == 'breakAnchors' or k == 'raise') then
      return function() end
    end
  end
  function Widget:getParent() return self._p end
  function Widget:setParent(p)
    for i, c in ipairs(self._p._c) do if c == self then table.remove(self._p._c, i) break end end
    rawset(self._p, self._id, nil)
    self._p = p; p._c[#p._c + 1] = self; rawset(p, self._id, self)
  end
  function Widget:setId(id) self._id = id end
  function Widget:isDestroyed() return self._dead == true end
  function Widget:destroy() self._dead = true end
  function Widget:setVisible(v) self._vis = v and true or false end
  function Widget:show() self._vis = true end
  function Widget:hide() self._vis = false end
  function Widget:isVisible() return self._vis end
  function Widget:getWidth() return self._w end
  function Widget:getHeight() return self._h end
  function Widget:setSize(z) self._w, self._h = z.width, z.height end
  function Widget:setMarginLeft(v) self._ml = v end
  function Widget:setMarginTop(v) self._mt = v end
  function Widget:grabMouse() self._grab = true end
  function Widget:ungrabMouse() self._grab = false end

  local root, content = new('root', nil, 1280, 600), new('content', nil, 380, 120)
  local tab, online, node, sent, mobile = 'Local Chat', true, nil, 0, false
  local signals = {}
  env.g_game = { isOnline = function() return online end, getLocalPlayer = function() return { getName = function() return 'Vexa' end } end,
    getProtocolGame = function() return { sendExtendedOpcode = function() sent = sent + 1 end } end, getContainers = function() return {} end }
  env.g_app = { isMobile = function() return mobile end }
  env.g_logger = { warning = function(m) eq(m, nil, 'no warning') end, info = function() end }
  env.g_settings = { getNode = function() return node end, setNode = function(_, v) node = v end, save = function() end }
  env.g_clock = { millis = function() return 0 end }
  env.g_ui = { importStyle = function() end, createWidget = function(style, parent)
    if style == 'LootChannelPanel' then
      local p = new('lootChannelPanel', parent, 380, 120)
      for _, id in ipairs({ 'list', 'listScroll', 'hint', 'detach' }) do new(id, p) end
      return p
    elseif style == 'LootFeedWindow' then
      local w = new('lootFeedWindow', parent, 260, 190)
      new('dock', new('header', w)); new('body', w); new('grip', w)
      w._vis = false
      return w
    end
    return new('w', parent)
  end }
  env.json = { encode = function() return '' end }
  env.tr = function(t) return t end
  env.connect = function(o, t) signals[o] = t end
  env.disconnect = function() end
  env.scheduleEvent = function() return {} end
  env.addEvent, env.removeEvent = env.scheduleEvent, function() end
  env.MouseLeftButton, env.AnchorTop, env.AnchorLeft = 1, 1, 2
  env.modules = { game_interface = { getRootPanel = function() return root end },
    game_console = { g_chat = { contentPanel = content, getCurrentTabName = function() return tab end } } }
  local fh = assert(io.open(dir .. 'lootfilter.lua', 'r'))
  local src = fh:read('*a'); fh:close()
  -- the two private handlers the test drives
  src = src .. '\nTEST = { start = onGameStart, stop = onGameEnd, tab = updatePanelVisibility }\n'
  local chunk
  if rawget(_G, 'setfenv') then chunk = assert(loadstring(src, 'lootfilter')); setfenv(chunk, env)
  else chunk = assert(load(src, 'lootfilter', 't', env)) end
  chunk()

  env.TEST.start()
  local panel = content.lootChannelPanel
  eq(panel:isVisible(), false, 'in the chat, another tab: hidden')
  tab = 'Loot'; env.TEST.tab()
  eq(panel:isVisible(), true, 'in the chat, the Loot tab: shown')
  eq(env.isFeedDetached(), false, 'not detached')

  panel.detach.onClick()
  local win = root.lootFeedWindow
  eq(env.isFeedDetached() and panel:getParent() == win.body, true, 'the button takes the same panel out')
  eq(win:isVisible(), true, 'the window shows')
  eq(panel.detach:isVisible(), false, 'no detach button out there')
  tab = 'NPCs'; env.TEST.tab()
  eq(panel:isVisible() and win:isVisible(), true, 'shown whatever tab the chat is on')

  eq(win.header.onMousePress(win.header, { x = 100, y = 100 }, 1), true, 'the press is taken')
  win.header.onMouseMove(win.header, { x = 150, y = 60 })
  eq(win.header.onMouseRelease(win.header), true, 'the release ends the drag')
  eq(win._ml .. ',' .. win._mt, '62,165', 'moved')
  win.header.onMouseMove(win.header, { x = 900, y = 60 })
  eq(win._ml, 62, 'no move after the release')
  win.grip.onMousePress(win.grip, { x = 0, y = 0 }, 1)
  win.grip.onMouseMove(win.grip, { x = 40, y = -20 })
  win.grip.onMouseRelease(win.grip)
  eq(win._w .. ',' .. win._h, '300,170', 'resized')
  eq(win.header._grab or win.grip._grab, false, 'the mouse is given back')

  online = false; env.TEST.stop()
  eq(win:isVisible(), false, 'gone at the logout')
  online = true; env.TEST.start()
  eq(win:isVisible() and win._ml == 62 and win._w == 300, true, 'back at the same place after a login')

  win.header.dock.onClick()
  eq(panel:getParent() == content and not win:isVisible(), true, 'the X puts it back in the chat')
  eq(panel:isVisible(), false, 'and the NPCs tab is not covered')
  eq(node.Vexa.detached, false, 'saved')
  mobile = true; env.toggleFeed()
  eq(env.isFeedDetached(), false, 'a phone keeps it in the chat')
end

if fails > 0 then os.exit(1) end
print('lootfilter client tests OK')
