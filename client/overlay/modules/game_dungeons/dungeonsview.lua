-- Pure helpers of the Dungeons window (no client API), tested by dungeonsview_test.lua.
-- The difficulty panel: the table of server/data/scripts/chaos/dungeons_difficulty.lua (D.levels; the server test
-- dungeons_difficulty_test.lua checks this copy) and, for a dungeon with its own health curves (the Vault and the
-- generated dungeons 6-9), the percents the server sends as `health = {monsters = {six}, boss = {six}}` in its
-- "dungeon" payload. A payload without `health` (a base dungeon, or an older server) gets the table's texts, the same
-- strings as dungeons.otui.
local function tr(s, ...) local g = (rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr) if g then return g(s, ...) end if select('#', ...) > 0 then return string.format(s, ...) end return s end -- i18n (client_chaos_locale)
DungeonsView = {}
local V = DungeonsView

V.LEVELS = {
  { health = 100, damage = 100, experience = 0, gold = 0, loot = 0 },
  { health = 200, damage = 130, experience = 75, gold = 75, loot = 0 },
  { health = 320, damage = 190, experience = 100, gold = 100, loot = 15 },
  { health = 500, damage = 280, experience = 200, gold = 200, loot = 30 },
  { health = 800, damage = 400, experience = 300, gold = 300, loot = 45 },
  { health = 1300, damage = 600, experience = 400, gold = 400, loot = 60 },
}

-- the panel texts of dungeons.otui (tr keys with their pt-BR entries)
V.DEFAULT = {
  'Monster Health 100%\nMonster Damage 100%',
  'Monster Health 200%\nMonster Damage 130%\nBonus XP +75%\nGold Drop +75%',
  'Monster Health 320%\nMonster Damage 190%\nBonus XP +100%\nGold Drop +100%\nLoot Chance +15%',
  'Monster Health 500%\nMonster Damage 280%\nBonus XP +200%\nGold Drop +200%\nLoot Chance +30%',
  'Monster Health 800%\nMonster Damage 400%\nBonus XP +300%\nGold Drop +300%\nLoot Chance +45%',
  'Monster Health 1300%\nMonster Damage 600%\nBonus XP +400%\nGold Drop +400%\nLoot Chance +60%',
}

local function clampDifficulty(d)
  d = math.floor(tonumber(d) or 1)
  if d ~= d or d < 1 then return 1 end
  if d > #V.LEVELS then return #V.LEVELS end
  return d
end

-- a sane percent from the payload, or nil (missing, not a number, NaN, out of range)
local function percent(v)
  v = tonumber(v)
  if not v or v ~= v or v < 1 or v > 100000 then return nil end
  return math.floor(v)
end

-- monsters, boss percents of difficulty d from a payload's `health`, or nil when it has none usable
function V.healthOf(health, d)
  if type(health) ~= 'table' or type(health.monsters) ~= 'table' or type(health.boss) ~= 'table' then
    return nil
  end
  d = clampDifficulty(d)
  local m, b = percent(health.monsters[d]), percent(health.boss[d])
  if not m or not b then return nil end
  return m, b
end

-- the text of difficulty d's panel; `health` is the dungeon's payload field (nil: the table's text)
-- a name that fits maxW pixels: the whole text, else cut with '..' at the end (measure(text) -> its width in pixels)
function V.fit(text, maxW, measure)
  text = tostring(text or '')
  if measure(text) <= maxW then return text end
  local cut = text
  while #cut > 1 do
    cut = cut:sub(1, #cut - 1)
    local try = cut:gsub('%s+$', '') .. '..'
    if measure(try) <= maxW then return try end
  end
  return cut
end

-- the fonts a card name tries in turn: the card's own, then the kit's caption size (ChaosKit fonts.caption). The card
-- keeps its height (V.LAYOUTS): a smaller letter, never a second line
V.TITLE_FONTS = { 'verdana-11px-rounded', 'verdana-9px-rounded' }

-- a card name in its room: the first font of V.TITLE_FONTS that shows it whole, else the last one with the name cut
-- ('..', V.fit). measure(text, font) -> width in pixels. Returns the text and the font. Before: the name was fitted to
-- the full card and the card narrowed after it, so "Master of the Eleme" was cut at the card edge (UI tour 2026-12-10)
function V.fitTitle(text, maxW, measure)
  text = tostring(text or '')
  for _, font in ipairs(V.TITLE_FONTS) do
    if measure(text, font) <= maxW then return text, font end
  end
  local last = V.TITLE_FONTS[#V.TITLE_FONTS]
  return V.fit(text, maxW, function(t) return measure(t, last) end), last
end

-- a card name on one line when it fits (V.fitTitle), else on two lines of the caption font (UI audit 21: "Master of the
-- Eleme.." at the card edge). Returns {lines, font}: the first line takes the most whole words that fit, the second the
-- rest, cut with '..' when still too long. The card then shows the level in its group chip, so it keeps its height.
function V.titleLines(text, maxW, measure)
  text = tostring(text or '')
  local one, font = V.fitTitle(text, maxW, measure)
  if one == text then return { lines = { one }, font = font } end
  local small = V.TITLE_FONTS[#V.TITLE_FONTS]
  local words = {}
  for w in text:gmatch('%S+') do words[#words + 1] = w end
  if #words < 2 then return { lines = { one }, font = font } end
  local first = words[1]
  local n = 1
  for i = 2, #words - 1 do
    local try = first .. ' ' .. words[i]
    if measure(try, small) > maxW then break end
    first, n = try, i
  end
  if measure(first, small) > maxW then return { lines = { one }, font = font } end
  local rest = table.concat(words, ' ', n + 1)
  local second = V.fit(rest, maxW, function(t) return measure(t, small) end)
  return { lines = { first, second }, font = small }
end

function V.panelText(d, health)
  d = clampDifficulty(d)
  local m, b = V.healthOf(health, d)
  if not m then
    return tr(V.DEFAULT[d])
  end
  local l = V.LEVELS[d]
  local lines = {
    tr('Monster Health %d%%', m),
    tr('Boss Health %d%%', b),
    tr('Monster Damage %d%%', l.damage),
  }
  if l.experience > 0 then lines[#lines + 1] = tr('Bonus XP +%d%%', l.experience) end
  if l.gold > 0 then lines[#lines + 1] = tr('Gold Drop +%d%%', l.gold) end
  if l.loot > 0 then lines[#lines + 1] = tr('Loot Chance +%d%%', l.loot) end
  return table.concat(lines, '\n')
end

-- banner art lives in /images/dungeons/<short name>.png; the server sends the full title. The Vault and the
-- generated dungeons 6-9 and 11-16 have banners drawn by client/tools/gen_dungeon_banners.py.
V.BANNERS = {
  ['Bones Dungeon'] = 'Bones',
  ['Master of the Elements'] = 'MasterElement',
  ['Forbidden Chevalier'] = 'Forbidden',
  ['Rootmaw'] = 'Rootkraken',
  ['Underworld'] = 'Underworld',
  ['The Hollow Vault'] = 'HollowVault',
  ['The Marrow Crypts'] = 'MarrowCrypts',
  ['The Iron Crucible'] = 'IronCrucible',
  ['The Fallen Sanctum'] = 'FallenSanctum',
  ['The Pyre Throne'] = 'PyreThrone',
  ['The Dim Cellars'] = 'DimCellars',
  ['The Sporebound Cloister'] = 'SporeboundCloister',
  ['The Unlit Priory'] = 'UnlitPriory',
  ['The Crowfoot Gaol'] = 'CrowfootGaol',
  ['The Silkbound Barrow'] = 'SilkboundBarrow',
  ['The Waxen Masquerade'] = 'WaxenMasquerade',
}
V.BANNER_FALLBACK = 'Underworld'

-- the Weekly Challenge (server weekly_challenge.lua, the "dungeon" payload's `weekly` = {label, theme, seed, current,
-- resetIn}): the line on top of the challenges and its text; nil without `weekly`
function V.weeklyTitle(w)
  if type(w) ~= 'table' or not w.label then return nil end
  return tr('Weekly Challenge %s: %s', tostring(w.label), tostring(w.theme or '?'))
end

-- 3725 -> "1h 02m", 200000 -> "2d 7h"
function V.span(seconds)
  seconds = math.max(0, math.floor(tonumber(seconds) or 0))
  local d, h, m = math.floor(seconds / 86400), math.floor(seconds % 86400 / 3600), math.floor(seconds % 3600 / 60)
  if d > 0 then return string.format('%dd %dh', d, h) end
  if h > 0 then return string.format('%dh %02dm', h, m) end
  return string.format('%dm', m)
end

function V.weeklyText(w)
  if type(w) ~= 'table' or not w.label then return nil end
  local lines = { tr('The same layout for everyone this week, always at difficulty 1. Solo or a party of up to 4.'),
    tr('Fastest clear per class: Leaderboards, Weekly Challenge Solo and Party. The top 3 of each class line get Conquest Tokens.') }
  -- the seed of the week's layout (V35, owner's row O390 "same dungeon and seed for all"): players can compare it
  if tonumber(w.seed) then
    table.insert(lines, 1, tr('Layout seed %s, the same for every player.', string.format('%d', tonumber(w.seed))))
  end
  if w.current == false then
    lines[#lines + 1] = tr('This layout is last week\'s: the new one opens at the next server save.')
  elseif tonumber(w.resetIn) then
    lines[#lines + 1] = tr('New layout in %s.', V.span(w.resetIn))
  end
  return table.concat(lines, '\n')
end

-- the objectives line of the mechanism on the way to the boss (the server's `mech`, O1173): "Hold the bone seals 1/3 (40%)"
function V.mechText(mech)
  local line = string.format('%s %d/%d', tostring(mech.text), tonumber(mech.done) or 0, tonumber(mech.need) or 1)
  local pct = tonumber(mech.pct)
  if pct then line = line .. string.format(' (%d%%)', pct) end
  if mech.optional then line = line .. ' ' .. tr('(optional)') end
  return line
end

-- the banner of a dungeon payload: the Weekly Challenge shows its week's theme ("Marrow Crypts" -> The Marrow Crypts)
function V.bannerTitle(dungeon)
  if type(dungeon) ~= 'table' then return nil end
  if type(dungeon.weekly) == 'table' and dungeon.weekly.theme then return 'The ' .. tostring(dungeon.weekly.theme) end
  return dungeon.title
end

-- the image path for a title; exists(path) says whether /images/dungeons/<name>.png is there
function V.bannerFor(title, exists)
  title = tostring(title or '')
  local candidates = { V.BANNERS[title], title, title:match('^(%S+)') }
  for _, name in ipairs(candidates) do
    if name and name ~= '' and exists('/images/dungeons/' .. name .. '.png') then
      return '/images/dungeons/' .. name
    end
  end
  return '/images/dungeons/' .. V.BANNER_FALLBACK
end

-- ------------------------------------------------------------------------------------------------ the card rail (O555)
-- The window shows one picture card per dungeon in a row, grouped. The server sends no dungeon type, so the client
-- derives the group from what the "list" and "dungeon" payloads carry: a `weekly` field makes the Weekly Challenge
-- group, every other dungeon falls into a level band by its required level.
local function short(n)
  local f = rawget(_G, 'formatShortNumber')
  if type(f) == 'function' then return f(n) end
  return tostring(n)
end

V.BAND_EDGES = { 500, 1000 } -- first level of the second and third band
V.GROUPS = { 'low', 'mid', 'high', 'weekly' } -- the order of the groups on the rail

-- the group key of a dungeon: `weekly` is the "dungeon" payload's field (a table), `level` the "list" entry's
function V.groupOf(level, weekly)
  if type(weekly) == 'table' then return 'weekly' end
  level = tonumber(level) or 1
  if level >= V.BAND_EDGES[2] then return 'high' end
  if level >= V.BAND_EDGES[1] then return 'mid' end
  return 'low'
end

-- heading of a group and the text of its filter chip
function V.groupTitle(key)
  if key == 'weekly' then return tr('Weekly') end
  if key == 'high' then return tr('Levels %d+', V.BAND_EDGES[2]) end
  if key == 'mid' then return tr('Levels %d-%d', V.BAND_EDGES[1], V.BAND_EDGES[2] - 1) end
  return tr('Levels 1-%d', V.BAND_EDGES[1] - 1)
end

-- the short tag on a card's picture
function V.groupTag(key)
  if key == 'weekly' then return tr('Weekly') end
  if key == 'high' then return tr('Late') end
  if key == 'mid' then return tr('Mid') end
  return tr('Early')
end

local function byLevel(a, b)
  local la, lb = tonumber(a.level) or 0, tonumber(b.level) or 0
  if la ~= lb then return la < lb end
  return (tonumber(a.id) or 0) < (tonumber(b.id) or 0)
end

-- entries = the "list" payload ({id, title, level, boss, queue}); infoOf(id) = the "dungeon" payload or nil.
-- -> the groups to draw, in rail order: { {key, title, items = {entries by level}}, ... }. filter = a group key, or
-- nil / 'all' / a key nobody has (then everything shows). Groups without a card are left out.
function V.arrange(entries, infoOf, filter)
  local byGroup = {}
  for _, e in ipairs(entries or {}) do
    local info = infoOf and infoOf(e.id) or nil
    local key = V.groupOf(e.level, info and info.weekly or nil)
    byGroup[key] = byGroup[key] or {}
    table.insert(byGroup[key], e)
  end
  if filter ~= nil and filter ~= 'all' and not byGroup[filter] then filter = nil end
  local out = {}
  for _, key in ipairs(V.GROUPS) do
    local items = byGroup[key]
    if items and (filter == nil or filter == 'all' or filter == key) then
      table.sort(items, byLevel)
      out[#out + 1] = { key = key, title = V.groupTitle(key), items = items }
    end
  end
  return out
end

-- the filter chips: All first, then every group that has a card, with its count
function V.filters(entries, infoOf)
  local groups = V.arrange(entries, infoOf, nil)
  local out = { { key = 'all', title = tr('All'), count = #(entries or {}) } }
  for _, g in ipairs(groups) do
    out[#out + 1] = { key = g.key, title = g.title, count = #g.items }
  end
  return out
end

-- the dungeon id the rail selects after a rebuild: the one that was chosen when it is still shown, else the first card
function V.pick(groups, wanted)
  local first
  for _, g in ipairs(groups or {}) do
    for _, e in ipairs(g.items) do
      if e.id == wanted then return e.id end
      first = first or e.id
    end
  end
  return first
end

-- ids in rail order
function V.railIds(groups)
  local ids = {}
  for _, g in ipairs(groups or {}) do
    for _, e in ipairs(g.items) do ids[#ids + 1] = e.id end
  end
  return ids
end

-- width of a group's container on the rail: every card carries its right margin (the gap), the last one too
function V.groupWidth(count, cardWidth, gap)
  count = math.max(0, math.floor(tonumber(count) or 0))
  return count * (cardWidth + gap)
end

-- the card width that shows every group of the rail at once when the cards nearly fit: counts = the cards of each group,
-- gap = the margin right of a card, groupGap = the margin right of a group. The cards narrow down to minWidth (85% of
-- the card, the art is cut to the card, never squeezed); when even that does not fit the rail scrolls at the full width.
-- Before: at 960 and 1280 the last group stood half out of the rail, its heading cut ("Levels 1000+", UI tour).
V.MIN_CARD_SHARE = 0.85
function V.fitCardWidth(railWidth, counts, gap, groupGap, preferred)
  preferred = math.floor(tonumber(preferred) or 0)
  railWidth = tonumber(railWidth) or 0
  gap, groupGap = tonumber(gap) or 0, tonumber(groupGap) or 0
  local cards, groups = 0, 0
  for _, n in ipairs(type(counts) == 'table' and counts or {}) do
    n = math.max(0, math.floor(tonumber(n) or 0))
    if n > 0 then cards, groups = cards + n, groups + 1 end
  end
  if cards == 0 or railWidth <= 0 or preferred <= 0 then return preferred end
  local room = railWidth - groups * groupGap - cards * gap
  local w = math.floor(room / cards)
  if w >= preferred then return preferred end
  if w < math.ceil(preferred * V.MIN_CARD_SHARE) then return preferred end
  return w
end

-- the card width of a rail that scrolls: fitCardWidth when every group fits; else the width (down to MIN_CARD_SHARE of
-- the card) that ends the rail's view on a card's right edge, with as many whole cards as that allows. At the full
-- width the view ended inside a card and cut the next group's column ("Levels 1000+" at 960 x 540, UI tour
-- 2026-12-10); the scroll bar shows that more follows. No card count or width: fitCardWidth.
function V.snapCardWidth(railWidth, counts, gap, groupGap, preferred)
  local fit = V.fitCardWidth(railWidth, counts, gap, groupGap, preferred)
  preferred = math.floor(tonumber(preferred) or 0)
  railWidth = tonumber(railWidth) or 0
  gap, groupGap = tonumber(gap) or 0, tonumber(groupGap) or 0
  if fit ~= preferred or railWidth <= 0 or preferred <= 0 then return fit end
  local list = {}
  for _, n in ipairs(type(counts) == 'table' and counts or {}) do
    n = math.max(0, math.floor(tonumber(n) or 0))
    if n > 0 then list[#list + 1] = n end
  end
  -- the right edge of card k at width w is k * w + b(k): the gaps of the cards before it and of the groups before its own
  local ends = {}
  for gi, n in ipairs(list) do
    for _ = 1, n do
      ends[#ends + 1] = { k = #ends + 1, b = (#ends) * gap + (gi - 1) * groupGap }
    end
  end
  if #ends == 0 then return fit end
  local total = ends[#ends]
  if total.k * preferred + total.b <= railWidth then return preferred end -- everything in view
  local minWidth = math.ceil(preferred * V.MIN_CARD_SHARE)
  for i = #ends, 1, -1 do
    local e = ends[i]
    local w = math.floor((railWidth - e.b) / e.k)
    if w >= minWidth then return math.min(w, preferred) end
  end
  return preferred
end

-- the art clip of a card `width` wide: the centre of the full card's clip {x, y, width, height}, as wide as the art
-- (the card less its 4 px margins), so a narrower card shows less of the picture instead of a squeezed one
function V.artClip(full, width)
  local aw = math.max(1, (tonumber(width) or 0) - 8)
  if aw >= full.width then return { x = full.x, y = full.y, width = full.width, height = full.height } end
  local x = full.x + math.floor((full.width - aw) / 2)
  return { x = x, y = full.y, width = aw, height = full.height }
end

-- the queue: the "list" sends a number, the "dungeon" payload { players, estimated }
function V.queuePlayers(q)
  if type(q) == 'table' then return tonumber(q.players) or 0 end
  return tonumber(q) or 0
end

function V.queueShort(players)
  players = V.queuePlayers(players)
  return players == 0 and tr('Ready to join') or tr('%s Players', players)
end

function V.queueText(players)
  if V.queuePlayers(players) == 0 then return tr('Queue: Open') end
  return tr('Queue: %s', V.queueShort(players))
end

-- 'red' from 6 players, 'orange' from 3, else 'green'
function V.queueTone(players)
  players = V.queuePlayers(players)
  if players >= 6 then return 'red' end
  if players >= 3 then return 'orange' end
  return 'green'
end

function V.levelText(level)
  return tr('%s+ Level', short(tonumber(level) or 1))
end

-- the text over a card the character cannot enter yet, nil when it can (or a level is not known)
function V.lockText(level, playerLevel)
  level, playerLevel = tonumber(level), tonumber(playerLevel)
  if not level or not playerLevel or playerLevel >= level then return nil end
  return tr('Needs level %s', short(level))
end

-- the boss chest of a leveling dungeon stays shut above a level (the server's `chestUpTo`, O1183): the line and whether the character
-- is above it. nil without a limit or from an older server
function V.chestNotice(upTo, playerLevel)
  upTo, playerLevel = tonumber(upTo), tonumber(playerLevel)
  if not upTo or upTo < 1 then return nil, false end
  return tr('The boss chest opens only up to level %d. You can still finish the run.', math.floor(upTo)),
    playerLevel ~= nil and playerLevel > upTo
end

V.DIFFICULTY_NAMES = { 'Normal', 'Hard', 'Expert', 'Master', 'Torment', 'Hell' }

function V.difficultyName(d)
  return tr(V.DIFFICULTY_NAMES[clampDifficulty(d)])
end

-- the hardest difficulty the character has unlocked ("Best: Hard"); nil for the first one (nothing to say yet) and for
-- the Weekly Challenge, which runs at Normal only: a clear unlocked Hard there and the card said "Best: Hard" over a
-- locked Hard tile (V35, seen in a client 2026-11-27)
function V.bestText(d, weekly)
  if weekly then return nil end
  d = clampDifficulty(d)
  if d <= 1 then return nil end
  return tr('Best: %s', V.difficultyName(d))
end

-- the chips of the chosen dungeon's header: level, queue and best difficulty (nil where there is nothing to say)
function V.headerChips(entry, dungeon, playerLevel)
  entry = entry or {}
  local req = dungeon and dungeon.req or {}
  local level = req.level or entry.level
  local players = V.queuePlayers(dungeon and dungeon.queue or entry.queue)
  local chips = {
    level = V.levelText(level),
    levelTone = V.lockText(level, playerLevel) and 'red' or 'plain',
    queue = V.queueText(players),
    queueTone = V.queueTone(players),
  }
  if dungeon then chips.best = V.bestText(dungeon.difficulty, dungeon.weekly) end
  return chips
end

-- the status field of the bottom bar: the level the dungeon asks while the character is below it, else the queue
function V.statusText(level, playerLevel, players)
  return V.lockText(level, playerLevel) or V.queueShort(players)
end

-- the kill counter's default spot (V11, seen 2026-11-25: the floating chat covered the objectives and the health globe
-- sat on its bar). `area` the map panel rect, `w` / `h` the counter's size, `avoid` the rects it must not cover (the
-- floating chat, the hotbar with its globes). Bottom left when that is free; else the lowest place on the left edge
-- just above a rect it would cover; else bottom left as before. Returns the margins of its bottom-left anchors
-- {left, bottom} (pixels from the area's left and bottom edges).
V.COUNTER_GAP = 4
local function overlaps(a, b)
  return a.x < b.x + b.width and b.x < a.x + a.width and a.y < b.y + b.height and b.y < a.y + a.height
end
function V.counterSpot(area, w, h, avoid)
  local bottom = area.y + area.height
  local tops = { bottom - h }
  for _, r in ipairs(avoid or {}) do
    if r and r.width and r.width > 0 and r.height > 0 then tops[#tops + 1] = r.y - V.COUNTER_GAP - h end
  end
  table.sort(tops, function(a, b) return a > b end)
  for _, y in ipairs(tops) do
    if y >= area.y and y + h <= bottom then
      local spot = { x = area.x, y = y, width = w, height = h }
      local free = true
      for _, r in ipairs(avoid or {}) do
        if r and r.width and overlaps(spot, r) then free = false; break end
      end
      if free then return { left = 0, bottom = bottom - (y + h) } end
    end
  end
  return { left = 0, bottom = 0 }
end

-- ------------------------------------------------------------------------------------------------ short screens
-- The window is 700 tall: on a desktop of 960 x 540 (and 1280 x 720 under the menu bar) it ran under the screen edge with
-- the queue bar and Join. Its cards, banner and difficulty tiles get smaller only by their $mobile rules, which a desktop
-- window does not read, so the general window fit (client_chaos_screenfit) cannot make it low enough. dungeons.lua picks
-- one of these layouts by the room the screen has (V.layoutFor) and sets the sizes from Lua; `full` is the .otui as
-- written, so going back to it undoes the others. `medium` (670) fits a 720 screen under the menu bar: a lower banner and
-- no "Difficulty" heading. `short` (940 x 480) fits 960 x 540 under the menu bar: the sizes of the phone rules where they
-- fit (the window's 940 width, so its frame shows on both sides; card fade and boss, a 40 px queue bar), smaller cards (156 x 104, a 50 px slice of the picture) and tiles (92, no
-- icon, six text lines of 12 px under the name), a 28 px banner, no header chips (the card, the requirements and the queue bar say the
-- same). Heights in interface pixels; clips {x, y, width, height} of the dungeon pictures (966 x 100).
-- UI tour 2026-12-22: the menu bar ends at 52, so 480 is all a 540 screen has; at 492 the general fit took the 12 px from
-- the rail and cut the queue line of the cards.
V.FIT_MARGIN = 4 -- client_chaos_screenfit WindowFitLogic.MARGIN: kept free above and below the window
V.LAYOUT_ORDER = { 'full', 'medium', 'short' }
V.LAYOUTS = {
  full = {
    window = 700, width = 960, rail = 190, group = 190, rowMargin = 6,
    card = 168, art = 100, artClip = { x = 408, y = 0, width = 148, height = 100 }, cardScrim = 40, boss = 64, partyLine = true,
    detailTop = 8, detailBottom = 8,
    banner = 64, bannerClip = { x = 120, y = 18, width = 725, height = 64 }, bannerScrim = 52,
    chips = 20, chipsTop = 6, heading = 16, headingTop = 6, tilesTop = 2,
    tile = 138, tileIcon = true, iconTop = 18, iconHeight = 42, reqTop = 12, queueBar = 46,
  },
  medium = {
    window = 670, width = 960, rail = 190, group = 190, rowMargin = 6,
    card = 168, art = 100, artClip = { x = 408, y = 0, width = 148, height = 100 }, cardScrim = 40, boss = 64, partyLine = true,
    detailTop = 8, detailBottom = 8,
    banner = 52, bannerClip = { x = 120, y = 24, width = 725, height = 52 }, bannerScrim = 52,
    chips = 20, chipsTop = 6, heading = 0, headingTop = 0, tilesTop = 6,
    tile = 138, tileIcon = true, iconTop = 18, iconHeight = 42, reqTop = 12, queueBar = 46,
  },
  short = {
    window = 480, width = 940, rail = 124, group = 124, rowMargin = 4,
    card = 104, art = 50, artClip = { x = 408, y = 25, width = 148, height = 50 }, cardScrim = 28, boss = 44, partyLine = false,
    detailTop = 4, detailBottom = 4,
    banner = 28, bannerClip = { x = 120, y = 36, width = 725, height = 28 }, bannerScrim = 28,
    chips = 0, chipsTop = 0, heading = 0, headingTop = 0, tilesTop = 2,
    tile = 92, tileIcon = false, iconTop = 14, iconHeight = 0, reqTop = 8, queueBar = 40,
  },
}

-- the layout for a screen `rootHeight` tall whose menu bar ends at `barBottom` (nil: no bar): the largest one that fits
-- under the bar with the margins, else the smallest (the general window fit then does what it can)
function V.layoutFor(rootHeight, barBottom)
  rootHeight = tonumber(rootHeight)
  if not rootHeight or rootHeight ~= rootHeight or rootHeight <= 0 then return 'full' end
  local bar = tonumber(barBottom) or 0
  if bar ~= bar or bar < 0 or bar >= rootHeight then bar = 0 end
  local room = rootHeight - bar - 2 * V.FIT_MARGIN
  for _, key in ipairs(V.LAYOUT_ORDER) do
    if V.LAYOUTS[key].window <= room then return key end
  end
  return V.LAYOUT_ORDER[#V.LAYOUT_ORDER]
end

-- the widgets of dungeons.otui a layout sizes, by id: {id, height, marginTop, marginBottom, visible, imageClip} (nil
-- fields stay as they are). The difficulty tiles have no ids: V.tileOps.
function V.windowOps(key)
  local L = V.LAYOUTS[key] or V.LAYOUTS.full
  return {
    { id = 'dungeonsRail', height = L.rail },
    { id = 'detail', marginTop = L.detailTop, marginBottom = L.detailBottom },
    { id = 'banner', height = L.banner, imageClip = L.bannerClip },
    { id = 'bannerScrim', height = L.bannerScrim },
    { id = 'chips', height = L.chips, marginTop = L.chipsTop, visible = L.chips > 0 },
    { id = 'difficultiesHeading', height = L.heading, marginTop = L.headingTop, visible = L.heading > 0 },
    { id = 'difficulties', height = L.tile, marginTop = L.tilesTop },
    { id = 'requirements', marginTop = L.reqTop },
    { id = 'queueBar', height = L.queueBar },
  }
end

-- each difficulty tile: its height and its icon (the info text hangs under the icon: hidden and 0 high, the text starts
-- iconTop + 4 under the tile's top, under the name)
function V.tileOps(key)
  local L = V.LAYOUTS[key] or V.LAYOUTS.full
  return { height = L.tile, icon = { visible = L.tileIcon, height = L.iconHeight, marginTop = L.iconTop } }
end

-- a card of the rail: the group box, the margin over its row, the card, its picture, fade and boss, the party line
function V.cardOps(key)
  local L = V.LAYOUTS[key] or V.LAYOUTS.full
  return { group = L.group, rowMargin = L.rowMargin, card = L.card, art = L.art, artClip = L.artClip, scrim = L.cardScrim,
    boss = L.boss, partyLine = L.partyLine }
end
