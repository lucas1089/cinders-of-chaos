-- Realm War window, toasts and particle layer: the pure rules (no engine calls), shared by realmwar.lua and
-- realmwarlogic_test.lua (O864, docs/GUERRA_DOS_REINOS.md sections 6 and 11; client/MANIFEST.md "Realm War (O864)").
-- `s` is the server's state (server data/scripts/chaos/realmwar_core.lua K.payload, opcode 158):
--   now, week, freezeAt, weekEndAt, frozen, minLevel, level, canJoin, season, side ('sky' | 'hell' | '')
--   change = {cost, tokens, used, pending, ok, why}
--   score = {sky = {points, active, avg, bonus}, hell = {...}, leader}, last = {week, winner}
--   zones = {{id, name, bar, owner, lvl = {a, b}, boss = {name, alive, respawnAt} | nil}}, support
--   me = {points, cap, today, dayMult, qualify, zonePoints = {['3'] = n}, multiClient}
--   contracts = {{slot, zone, kind, label, need, have, done, points}}
--   rewards = {buff = {active, until, xp, loot}, pending = {{week, kind, tokens, gold, orbs = {{id, n}}}},
--              season = {won = {sky, hell}, joined, weeks, frame, title}}
-- Unknown fields are ignored and a missing one reads as empty. The server decides; the buttons only mirror its rules.
-- The particle layer (section 6): `bars` {zones = {{id, bar}}, here} paints embers rising where Hell leads the zone the
-- player stands in and feathers and light falling where Heaven leads, in tiers by the bar. The art is three tiles a side
-- (client/tools/gen_realmwar_art.py, alpha 0 / 144 / 255 only); a tier is a layer shown or hidden, never a half opacity.
local function tr(s, ...) local g = (rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr) if g then return g(s, ...) end if select('#', ...) > 0 then return string.format(s, ...) end return s end -- i18n (client_chaos_locale)
local function lnum(text) local c = rawget(_G, 'ChaosLocale') if c and c.localize then return c.localize(text) end return text end

RealmWarLogic = RealmWarLogic or {}
local L = RealmWarLogic

L.OPCODE = 158                -- ChaosOpcodes.realmWar
L.ZONES = 9                   -- realmwar_config.lua zones (1 Heaven's end .. 9 Hell's end)
L.FLIP_AT = 60                -- realmwar_config.lua bar.flipAt
L.NEAR_FLIP = 50              -- realmwar_config.lua bar.nearFlip
L.BAR_WIDTH = 180             -- the track of a zone bar in pixels (realmwar.otui RealmWarZoneRow bar width)
L.PROBE_DELAY_MS = 3000       -- after the game starts: one quiet `open` to learn whether the war is on
L.CLOSE_AFTER_MS = 450        -- the `close` of that probe waits out the server's 400 ms rate limit
L.BARS_FRESH_S = 330          -- the server pushes `bars` every 300 s; older ones no longer show particles
L.ARM_MS = 5000               -- a side button asks for a second click within this time
L.OPTION_KEY = 'realmWarParticles'

L.SIDES = {
  sky = { name = 'Heaven', color = '#f2d16b', fill = '#c9a640' },
  hell = { name = 'Hell', color = '#d9442b', fill = '#a8321e' },
}
L.ORDER = { 'sky', 'hell' }
L.COLORS = { gold = '#e8b84a', text = '#d6c9ae', dim = '#8c8070', good = '#6fd86f', bad = '#e05a3a', none = '#6b6258' }
L.FRAMES = { bronze = 'Bronze', silver = 'Silver', gold = 'Gold' }

local function num(v) local n = tonumber(v) if not n or n ~= n or n == math.huge or n == -math.huge then return 0 end return n end
local function int(v) return math.floor(num(v)) end
local function list(v) return type(v) == 'table' and v or {} end
local function str(v) return type(v) == 'string' and v or '' end

function L.side(v)
  if v == 'sky' or v == 'hell' then return v end
  return ''
end

function L.other(side)
  if side == 'sky' then return 'hell' elseif side == 'hell' then return 'sky' end
  return ''
end

-- the side's name: the key realmwar.side.<side> (pt-BR Céu / Inferno; a plain tr('Hell') is the dungeon difficulty, kept
-- English), English falls back to the name
function L.sideName(side)
  side = L.side(side)
  local s = L.SIDES[side]
  if not s then return '' end
  local key = 'realmwar.side.' .. side
  local text = tr(key)
  if type(text) ~= 'string' or text == key or text == '' then return s.name end
  return text
end

function L.sideColor(side)
  local s = L.SIDES[L.side(side)]
  return s and s.color or L.COLORS.dim
end

function L.fmtNum(n)
  n = int(n)
  local s = tostring(math.abs(n))
  local out = s:reverse():gsub('(%d%d%d)', '%1,'):reverse():gsub('^,', '')
  return lnum((n < 0 and '-' or '') .. out)
end

-- one decimal (the average per active player)
function L.fmtAvg(v)
  local n = math.floor(num(v) * 10 + 0.5)
  local s = tostring(math.floor(n / 10))
  local grouped = s:reverse():gsub('(%d%d%d)', '%1,'):reverse():gsub('^,', '')
  -- English form 4,447.3; ChaosLocale.localize writes 4.447,3 in pt-BR
  return lnum(grouped .. '.' .. tostring(n % 10))
end

-- a span of seconds in the two largest units: 2d 4h, 3h 12m, 45m, <1m
function L.duration(secs)
  secs = int(secs)
  if secs <= 0 then return tr('now') end
  local d, h, m = math.floor(secs / 86400), math.floor(secs % 86400 / 3600), math.floor(secs % 3600 / 60)
  if d > 0 then return tr('%dd %dh', d, h) end
  if h > 0 then return tr('%dh %dm', h, m) end
  if m > 0 then return tr('%dm', m) end
  return tr('<1m')
end

-- the bar clamped to -100 .. +100, whole
function L.bar(v)
  local b = int(v)
  if b > 100 then return 100 elseif b < -100 then return -100 end
  return b
end

-- ---------------------------------------------------------------- the score
function L.freezeText(s)
  if type(s) ~= 'table' then return tr('Loading...') end
  local now = num(s.now)
  if s.frozen then
    return tr('Score frozen. The new week starts in %s.', L.duration(num(s.weekEndAt) - now))
  end
  return tr('Score freezes in %s (Sunday 22:00).', L.duration(num(s.freezeAt) - now))
end

-- the line of one side: points, active players, the average that decides the week, the catch-up bonus
function L.scoreLine(s, side)
  local sc = list(list(list(s).score)[side])
  local text = tr('%s points, %d active, %s per player', L.fmtNum(sc.points), int(sc.active), L.fmtAvg(sc.avg))
  if int(sc.bonus) > 0 then text = text .. '  ' .. tr('(+%d%% catch-up)', int(sc.bonus)) end
  return text
end

function L.leaderText(s)
  local leader = L.side(list(list(s).score).leader)
  if leader == '' then return tr('Even so far'), L.COLORS.dim end
  return tr('%s leads the week', L.sideName(leader)), L.sideColor(leader)
end

function L.lastText(s)
  local last = list(list(s).last)
  if int(last.week) <= 0 then return '' end
  local w = L.side(last.winner)
  if w == '' then return tr('Last week ended in a draw.') end
  return tr('Last week: %s won.', L.sideName(w))
end

-- what the player does now: watch (below the level), choose a side, or the week's own points
function L.youText(s)
  s = list(s)
  local me = list(s.me)
  if not s.canJoin then
    return tr('The Realm War opens at level %d. You can watch it until then.', int(s.minLevel)), L.COLORS.dim
  end
  local side = L.side(s.side)
  if side == '' then return tr('Choose a side to take part.'), L.COLORS.gold end
  return tr('You fight for %s. This week: %s / %s points, a chest at %s.', L.sideName(side), L.fmtNum(me.points),
    L.fmtNum(me.cap), L.fmtNum(me.qualify)), L.sideColor(side)
end

-- the notes under it: daily falloff and the multi-client rule
function L.noteText(s)
  local me = list(list(s).me)
  local parts = {}
  local mult = num(me.dayMult)
  if me.dayMult ~= nil and mult < 1 then
    parts[#parts + 1] = tr('Daily falloff: activity points count %d%% now. Contracts never fall off.', math.floor(mult * 100 + 0.5))
  end
  if me.multiClient then parts[#parts + 1] = tr('Kills on a second client do not count. Contracts do.') end
  return table.concat(parts, ' ')
end

-- ---------------------------------------------------------------- the zones
-- {side, px}: the part of the track the bar fills, from the middle toward Heaven (right) or Hell (left)
function L.barFill(bar, width)
  bar = L.bar(bar)
  width = num(width) > 0 and num(width) or L.BAR_WIDTH
  local px = math.floor(math.abs(bar) / 100 * width / 2 + 0.5)
  if bar > 0 then return 'sky', px elseif bar < 0 then return 'hell', px end
  return '', 0
end

-- where a flip mark sits on the track (left edge in pixels): +60 and -60
function L.markAt(at, width)
  width = num(width) > 0 and num(width) or L.BAR_WIDTH
  return math.floor(width / 2 + at / 100 * width / 2 + 0.5)
end

function L.barText(bar)
  bar = L.bar(bar)
  if bar == 0 then return tr('Even') end
  return L.sideName(bar > 0 and 'sky' or 'hell') .. ' ' .. tostring(math.abs(bar))
end

function L.ownerText(owner)
  owner = L.side(owner)
  if owner == '' then return tr('Contested'), L.COLORS.dim end
  return tr('Held by %s', L.sideName(owner)), L.sideColor(owner)
end

-- the side within reach of a flip (the server's nearFlip rule), or ''
function L.nearFlip(bar, owner)
  bar, owner = L.bar(bar), L.side(owner)
  if bar >= L.NEAR_FLIP and bar < L.FLIP_AT and owner ~= 'sky' then return 'sky' end
  if bar <= -L.NEAR_FLIP and bar > -L.FLIP_AT and owner ~= 'hell' then return 'hell' end
  return ''
end

function L.bossText(boss, now)
  if type(boss) ~= 'table' then return '' end
  local name = str(boss.name)
  if name == '' then return '' end
  if boss.alive then return tr('%s is up', name) end
  local left = num(boss.respawnAt) - num(now)
  if left > 0 then return tr('%s returns in %s', name, L.duration(left)) end
  return tr('%s returns soon', name)
end

-- the nine rows of the map, by id: {id, name, bar, owner, lvl, boss, near, supported, mine, tip}
function L.zones(s)
  s = list(s)
  local byId = {}
  for _, z in ipairs(list(s.zones)) do
    local id = int(type(z) == 'table' and z.id)
    if id >= 1 and id <= L.ZONES then byId[id] = z end
  end
  local zp = list(list(s.me).zonePoints)
  local rows = {}
  for id = 1, L.ZONES do
    local z = byId[id]
    if z then
      local lvl = list(z.lvl)
      local owner = L.side(z.owner)
      local row = { id = id, name = str(z.name) ~= '' and str(z.name) or tr('Zone %d', id), bar = L.bar(z.bar), owner = owner,
        lvl = tr('Level %d-%d', int(lvl[1]), int(lvl[2])), boss = L.bossText(z.boss, s.now),
        supported = int(s.support) == id, mine = int(zp[tostring(id)] or zp[id]) }
      row.near = L.nearFlip(row.bar, owner)
      local ownerText = L.ownerText(owner)
      local tip = { row.name, row.lvl, ownerText, L.barText(row.bar) }
      if row.near ~= '' then tip[#tip + 1] = tr('Near the flip to %s', L.sideName(row.near)) end
      if row.boss ~= '' then tip[#tip + 1] = row.boss end
      if row.mine > 0 then tip[#tip + 1] = tr('Your points here this week: %s', L.fmtNum(row.mine)) end
      if row.supported then tip[#tip + 1] = tr('Your points from outside the Frontier go here.') end
      row.tip = table.concat(tip, '\n')
      rows[#rows + 1] = row
    end
  end
  return rows
end

function L.zoneName(s, id)
  id = int(id)
  for _, z in ipairs(list(list(s).zones)) do
    if type(z) == 'table' and int(z.id) == id then return str(z.name) end
  end
  return ''
end

-- the Support button of a zone row: shown with a side, pressed for the supported zone
function L.supportButton(s, id)
  s = list(s)
  if not s.canJoin or L.side(s.side) == '' then return false, false, '' end
  if int(s.support) == int(id) then return true, false, tr('Your points from outside the Frontier go here.') end
  return true, true, tr('Send your points from outside the Frontier (rifts, waystones, pinnacles) to this zone.')
end

-- ---------------------------------------------------------------- contracts
function L.contracts(s)
  local rows = {}
  for _, c in ipairs(list(list(s).contracts)) do
    if type(c) == 'table' then
      local need, have = math.max(1, int(c.need)), math.max(0, int(c.have))
      if have > need then have = need end
      rows[#rows + 1] = { label = str(c.label), done = c.done and true or false, percent = math.floor(have * 100 / need),
        progress = L.fmtNum(have) .. ' / ' .. L.fmtNum(need), points = tr('+%d points', int(c.points)),
        zone = L.zoneName(s, c.zone) }
    end
  end
  return rows
end

function L.contractsEmpty(s)
  s = list(s)
  if not s.canJoin then return tr('Contracts open at level %d.', int(s.minLevel)) end
  if L.side(s.side) == '' then return tr('Choose a side to get the contracts of the week.') end
  return tr('No contracts this week.')
end

function L.supportText(s)
  s = list(s)
  local name = L.zoneName(s, s.support)
  if name == '' then return tr('Supported zone: none. Pick one on the map.') end
  return tr('Supported zone: %s', name)
end

-- ---------------------------------------------------------------- rewards
function L.chestText(c)
  c = list(c)
  local parts = {}
  if int(c.tokens) > 0 then parts[#parts + 1] = tr('%d Conquest Tokens', int(c.tokens)) end
  if int(c.gold) > 0 then parts[#parts + 1] = tr('%s gold', L.fmtNum(c.gold)) end
  local orbs = 0
  for _, o in ipairs(list(c.orbs)) do orbs = orbs + math.max(0, int(type(o) == 'table' and o.n)) end
  if orbs > 0 then parts[#parts + 1] = tr('%d orbs', orbs) end
  local head = c.kind == 'victory' and tr('Victory chest') or tr('Chest')
  if #parts == 0 then return head end
  return head .. ': ' .. table.concat(parts, ', ')
end

-- {{text, color}} of the Rewards tab
function L.rewardLines(s)
  s = list(s)
  local r = list(s.rewards)
  local out = {}
  local buff = list(r.buff)
  if buff.active then
    out[#out + 1] = { tr('Victory blessing: +%d%% experience and +%d%% loot, %s left.', int(buff.xp), int(buff.loot),
      L.duration(num(buff['until']) - num(s.now))), L.COLORS.good }
  else
    out[#out + 1] = { tr('No victory blessing this week.'), L.COLORS.dim }
  end
  local me = list(s.me)
  if s.canJoin and L.side(s.side) ~= '' then
    local ok = int(me.points) >= int(me.qualify)
    out[#out + 1] = { tr('Earn %s points for a chest this week (%s so far).', L.fmtNum(me.qualify), L.fmtNum(me.points)),
      ok and L.COLORS.good or L.COLORS.text }
  end
  local pending = list(r.pending)
  if #pending == 0 then
    out[#out + 1] = { tr('No chest waiting.'), L.COLORS.dim }
  else
    for _, c in ipairs(pending) do out[#out + 1] = { L.chestText(c), L.COLORS.gold } end
  end
  local sea = list(r.season)
  local won = list(sea.won)
  out[#out + 1] = { tr('Season: Heaven won %d weeks, Hell %d. You took part in %d of %d.', int(won.sky), int(won.hell),
    int(sea.joined), int(sea.weeks)), L.COLORS.text }
  local frame = L.FRAMES[str(sea.frame)]
  if frame then out[#out + 1] = { tr('Portrait frame: %s', tr(frame)), L.COLORS.gold } end
  if str(sea.title) ~= '' then out[#out + 1] = { tr('Title: %s', str(sea.title)), L.COLORS.gold } end
  return out
end

function L.claimButton(s)
  local n = #list(list(list(s).rewards).pending)
  if n > 0 then return true, tr('Claim (%d)', n) end
  return false, tr('Claim')
end

-- ---------------------------------------------------------------- side choice
-- per side {shown, enabled, text, tip}, plus cancel {shown} and the info line
function L.sideButtons(s, armed)
  s = list(s)
  local side, change = L.side(s.side), list(s.change)
  local pending = L.side(change.pending)
  local out = { info = '', cancel = false }
  for _, k in ipairs(L.ORDER) do
    local b = { shown = true, enabled = false, text = tr('Fight for %s', L.sideName(k)), tip = '' }
    if not s.canJoin then
      b.tip = tr('Opens at level %d.', int(s.minLevel))
    elseif side == '' then
      b.enabled = true
      b.tip = tr('The first choice is free and counts at once for every character of your account.')
    elseif side == k then
      b.text = tr('Your side')
    elseif pending == k then
      b.text = tr('Joining at the week turn')
      b.tip = tr('The change applies on Monday 06:00 and costs %d Conquest Tokens then.', int(change.cost))
      out.cancel = true
    else
      b.text = tr('Change to %s', L.sideName(k))
      b.enabled = change.ok and true or false
      b.tip = change.ok and tr('Applies at the next week turn (Monday 06:00) for %d Conquest Tokens (you have %d). Once a season.',
        int(change.cost), int(change.tokens)) or str(change.why)
    end
    if armed == k and b.enabled then b.text = tr('Click again to confirm') end
    out[k] = b
  end
  if not s.canJoin then
    out.info = tr('The Realm War opens at level %d.', int(s.minLevel))
  elseif side == '' then
    out.info = tr('Pick the realm you fight for. Hunts, bosses, rifts and contracts then add points to it.')
  elseif pending ~= '' then
    out.info = tr('This week still counts for %s.', L.sideName(side))
  else
    out.info = tr('A side change costs %d Conquest Tokens and waits for the week turn. Once a season.', int(change.cost))
  end
  return out
end

-- ---------------------------------------------------------------- the board
function L.boardRows(b)
  local rows = {}
  for _, r in ipairs(list(list(b).rows)) do
    if type(r) == 'table' and #rows < 10 then
      local side = L.side(r.side)
      rows[#rows + 1] = { text = tr('%d. %s', int(r.rank), str(r.name)), side = L.sideName(side), color = L.sideColor(side),
        points = L.fmtNum(r.points) }
    end
  end
  return rows
end

function L.boardTitle(s, zone)
  zone = int(zone)
  if zone <= 0 then return tr('Top 10 of the whole war this week') end
  local name = L.zoneName(s, zone)
  return tr('Top 10 of %s this week', name ~= '' and name or tr('Zone %d', zone))
end

-- ---------------------------------------------------------------- toasts
L.TOAST_KINDS = { nearFlip = true, flip = true, boss = true, result = true }
L.TOAST_TYPE = 'REALM_WAR'      -- game_chaosnotify NOTIFICATION_TYPES

-- the text of a `toast` message (the server writes it in the player's language), or nil
function L.toastText(d)
  if type(d) ~= 'table' or not L.TOAST_KINDS[d.kind] then return nil end
  local text = str(d.text)
  if text == '' then return nil end
  if #text > 200 then text = text:sub(1, 200) end
  return text
end

-- ---------------------------------------------------------------- the particle layer
L.TILE = 256                  -- gen_realmwar_art.py SIZE
L.TICK_MS = 50
L.IMAGES = '/modules/game_realmwar/images/'
-- tiers by the size of the bar: 0 none, 1 far layer, 2 far + near, 3 far + near + dense
L.TIER_AT = { 15, 45, 75 }
-- the layers, back to front. vx, vy in pixels per second (embers rise: vy < 0, feathers fall: vy > 0); sway in pixels and
-- period in ms (a sine so the specks drift instead of sliding in a line); tier = the bar tier that shows it.
L.LAYERS = {
  { name = 'ember_far', kind = 'embers', tier = 1, vx = 3, vy = -14, sway = 8, period = 5200, phase = 0 },
  { name = 'ember_near', kind = 'embers', tier = 2, vx = 6, vy = -26, sway = 12, period = 3900, phase = 71 },
  { name = 'ember_dense', kind = 'embers', tier = 3, vx = -4, vy = -38, sway = 10, period = 3100, phase = 149 },
  { name = 'feather_far', kind = 'feathers', tier = 1, vx = -3, vy = 9, sway = 16, period = 6100, phase = 37 },
  { name = 'feather_near', kind = 'feathers', tier = 2, vx = 4, vy = 16, sway = 22, period = 4700, phase = 113 },
  { name = 'feather_dense', kind = 'feathers', tier = 3, vx = -2, vy = 24, sway = 18, period = 3600, phase = 191 },
}
-- the specks of each tile (gen_realmwar_art.py COUNTS; the test compares them): the cap of the effect
L.ART = { ember_far = 10, ember_near = 6, ember_dense = 8, feather_far = 6, feather_near = 4, feather_dense = 6 }

-- the option: on unless it is the boolean false (g_settings `realmWarParticles`, the check box of the window)
function L.optionOn(v)
  return v ~= false
end

function L.tier(bar)
  local a = math.abs(L.bar(bar))
  local t = 0
  for i, at in ipairs(L.TIER_AT) do
    if a >= at then t = i end
  end
  return t
end

function L.fxKind(bar)
  bar = L.bar(bar)
  if bar < 0 then return 'embers' elseif bar > 0 then return 'feathers' end
  return nil
end

-- a `bars` message -> {bars = {[id] = bar}, here = zone id or 0}; `here` is the zone the player stands in
function L.parseBars(d)
  d = list(d)
  local out = { bars = {}, here = 0 }
  for _, z in ipairs(list(d.zones)) do
    local id = int(type(z) == 'table' and z.id)
    if id >= 1 and id <= L.ZONES then out.bars[id] = L.bar(z.bar) end
  end
  local here = int(d.here)
  if here >= 1 and here <= L.ZONES then out.here = here end
  return out
end

-- the layers to show: {[name] = true}. Nothing outside a Frontier zone, with the option off, the window hidden (minimized),
-- or when the last `bars` is older than BARS_FRESH_S
function L.fxLayers(fx, optionOn, visible, nowS)
  local on = {}
  if type(fx) ~= 'table' or not optionOn or not visible then return on end
  if num(nowS) - num(fx.at) > L.BARS_FRESH_S then return on end
  local here = int(fx.here)
  if here < 1 then return on end
  local bar = list(fx.bars)[here]
  local kind, tier = L.fxKind(bar), L.tier(bar)
  if not kind or tier == 0 then return on end
  for _, layer in ipairs(L.LAYERS) do
    if layer.kind == kind and layer.tier <= tier then on[layer.name] = true end
  end
  return on
end

function L.anyOn(on)
  return next(on or {}) ~= nil
end

-- where the tile starts at a time (ms since the layer was made): whole pixels, 0 .. TILE - 1 each way
function L.offset(layer, tMs)
  local secs = num(tMs) / 1000
  local w = 2 * math.pi * num(tMs) / layer.period + layer.phase
  local x = layer.vx * secs + layer.sway * math.sin(w)
  local y = layer.vy * secs + layer.sway * 0.25 * math.cos(w * 0.77)
  return math.floor(x + layer.phase) % L.TILE, math.floor(y + layer.phase) % L.TILE
end

-- the image rectangle that fills a w x h widget for an offset (it starts a tile before; the engine clips)
function L.imageRect(ox, oy, w, h)
  return { x = ox - L.TILE, y = oy - L.TILE, width = w + L.TILE, height = h + L.TILE }
end

-- the most specks one side puts on a w x h game window (its three layers): an upper bound of the effect
function L.maxSpecks(kind, w, h)
  local tiles = math.ceil(num(w) / L.TILE + 1) * math.ceil(num(h) / L.TILE + 1)
  local per = 0
  for _, layer in ipairs(L.LAYERS) do
    if layer.kind == kind then per = per + (L.ART[layer.name] or 0) end
  end
  return tiles * per
end

return L
