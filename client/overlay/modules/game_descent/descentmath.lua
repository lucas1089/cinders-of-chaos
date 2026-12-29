-- Pure helpers of the Ember Descent window, HUD and boon cards (no client API), tested by descentmath_test.lua.
local function tr(s, ...) local g = (rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr) if g then return g(s, ...) end if select('#', ...) > 0 then return string.format(s, ...) end return s end -- i18n (client_chaos_locale)
DescentMath = {}
local M = DescentMath

M.COLORS = {
  text = '#f0e4d0', dim = '#9b8c77', gold = '#e3c04f', bright = '#e3c04f', good = '#5fb35a', bad = '#f07a66',
  curse = '#f07a66', ember = '#ec8233'
}

-- room type -> name and colour on the HUD
M.ROOMS = {
  combat = { name = 'Combat', color = '#f0e4d0' },
  elite = { name = 'Elite', color = '#ec8233' },
  treasure = { name = 'Treasure', color = '#e3c04f' },
  shrine = { name = 'Shrine', color = '#5c93d9' },
  merchant = { name = 'Merchant', color = '#5fb35a' },
  boss = { name = 'Boss', color = '#f07a66' }
}

local ROMAN = { 'I', 'II', 'III', 'IV', 'V' }

-- 75 -> "1:15"; nil and negative -> "0:00"
function M.clock(seconds)
  seconds = math.max(0, math.floor(tonumber(seconds) or 0))
  return string.format('%d:%02d', math.floor(seconds / 60), seconds % 60)
end

-- seconds left now, from the value the server sent and the time since it arrived
function M.left(sent, receivedAt, now)
  return math.max(0, (tonumber(sent) or 0) - math.max(0, (now or 0) - (receivedAt or 0)))
end

local function lnum(text) local c = rawget(_G, 'ChaosLocale') if c and c.localize then return c.localize(text) end return text end
-- 1234567 -> "1,234,567"
function M.number(n)
  n = math.floor(tonumber(n) or 0)
  local s = tostring(math.abs(n))
  local out = s:reverse():gsub('(%d%d%d)', '%1,'):reverse()
  if out:sub(1, 1) == ',' then out = out:sub(2) end
  return lnum(((n < 0 and '-' or '') .. out))
end

function M.roomName(kind)
  local r = M.ROOMS[kind]
  return r and r.name or tostring(kind or '')
end

function M.roomColor(kind)
  local r = M.ROOMS[kind]
  return r and r.color or M.COLORS.text
end

-- "Room 3 / 10 - Elite"
function M.roomLine(d)
  if type(d) ~= 'table' then return '' end
  return tr('Room %d / %d - %s', tonumber(d.room) or 0, tonumber(d.rooms) or 0, M.roomName(d.type))
end

-- rooms cleared in percent (the progress bar)
function M.progress(d)
  local rooms = tonumber(d and d.rooms) or 0
  if rooms <= 0 then return 0 end
  return math.min(100, math.floor((tonumber(d.depth) or 0) * 100 / rooms))
end

-- what the room asks of the player now
function M.stateLine(d)
  if type(d) ~= 'table' then return '' end
  local s = d.state
  if s == 'choose' then return tr('Room cleared: choose a boon.') end
  if s == 'travel' then return tr('The next door opens...') end
  if s == 'done' then return tr('The descent is over.') end
  if s == 'rest' then
    if d.ready then return tr('Waiting for the party...') end
    if d.type == 'shrine' then return tr('Use the altar (health for a boon), then Continue.') end
    if d.type == 'merchant' then return tr('Spend your embers at the stand, then Continue.') end
    return tr('Continue when you are ready.')
  end
  if d.type == 'boss' then
    return d.bossName and (tostring(d.bossName) .. ' awaits.') or tr('The last hall.')
  end
  local left = tonumber(d.monsters) or 0
  local waves = tonumber(d.waves) or 0
  if waves > 0 then
    return tr(left == 1 and 'Wave %d / %d - %d monster left' or 'Wave %d / %d - %d monsters left', math.max(1, tonumber(d.wave) or 0), waves, left)
  end
  return tr(left == 1 and '%d monster left' or '%d monsters left', left)
end

-- "Embers 120   Rewards +25%"
function M.embersLine(d)
  if type(d) ~= 'table' then return '' end
  local text = tr('Embers %s', M.number(d.embers))
  if (tonumber(d.reward) or 0) > 0 then
    text = text .. tr('   Rewards +%d%%', tonumber(d.reward))
  end
  if (tonumber(d.ward) or 0) > 0 then
    text = text .. tr('   Ward %s', M.number(d.ward))
  end
  return text
end

-- the icon of a boon / curse key ("" for a key that is not a plain name)
function M.icon(key, curse)
  key = tostring(key or '')
  if not key:match('^[%w_]+$') then return '' end
  return '/images/game/buffs/descent_' .. (curse and 'c_' or 'b_') .. key
end

-- "Stack 2 of 3", "" for a boon that does not stack
function M.stacksText(stacks, max)
  stacks, max = tonumber(stacks) or 0, tonumber(max) or 1
  if max <= 1 then return '' end
  return tr('Stack %d of %d', stacks, max)
end

-- the tooltip of a held boon {n, d, s, m} or curse {n, d, r}
function M.tooltip(b, curse)
  if type(b) ~= 'table' then return '' end
  local head = tostring(b.n or '')
  if curse then
    return head .. ' (curse)\n' .. tostring(b.d or '') .. ((tonumber(b.r) or 0) > 0 and
      tr('\nRewards +%d%%', tonumber(b.r)) or '')
  end
  local roman = (tonumber(b.m) or 1) > 1 and ROMAN[tonumber(b.s) or 1] or nil
  return head .. (roman and (' ' .. roman) or '') .. '\n' .. tostring(b.d or '')
end

-- the card's title: a boon already held shows the rank it becomes ("Ember Edge II")
function M.cardTitle(c)
  if type(c) ~= 'table' then return '' end
  local next = (tonumber(c.s) or 0) + 1
  if (tonumber(c.m) or 1) > 1 and next > 1 then
    return tostring(c.n or '') .. ' ' .. (ROMAN[next] or tostring(next))
  end
  return tostring(c.n or '')
end

function M.cardNote(c)
  if type(c) ~= 'table' then return '' end
  local have, max = tonumber(c.s) or 0, tonumber(c.m) or 1
  if max <= 1 then return tr('Unique boon') end
  if have == 0 then return tr('New (stacks to %d)', max) end
  return tr('Held %d of %d', have, max)
end

-- the x of each of `count` cards of width w with gap between them, centred in `width`
function M.cardLayout(count, w, gap, width)
  local xs = {}
  count = math.max(0, math.floor(tonumber(count) or 0))
  local total = count * w + math.max(0, count - 1) * gap
  local x = math.floor((width - total) / 2)
  for i = 1, count do
    xs[i] = x + (i - 1) * (w + gap)
  end
  return xs
end

-- O871 phase 3: the Ember Atlas's boon choice and Kindled Path add cards (up to 5). Up to `fit` cards (3) keep the 3-card look
-- (width w, gap); more cards share the row: the gap drops to `tight` (8) and the width shrinks to what the row holds, never
-- wider than w and never under minW (104). Returns {w = card width, xs = the x of each card, button = the Choose width}
function M.cardRow(count, width, w, gap)
  count = math.max(0, math.floor(tonumber(count) or 0))
  width = tonumber(width) or 608
  w, gap = w or 180, gap or 14
  if count <= 3 then
    return { w = w, xs = M.cardLayout(count, w, gap, width), button = 120 }
  end
  local tight = 8
  local cw = math.floor((width - (count - 1) * tight) / count)
  cw = math.max(104, math.min(w, cw))
  return { w = cw, xs = M.cardLayout(count, cw, tight, width), button = math.min(120, cw - 16) }
end

-- "Take the curse too: Frailty - You take 20% more damage. (+25% rewards, +30 embers)"
function M.curseLine(c)
  if type(c) ~= 'table' then return '' end
  local extra = {}
  if (tonumber(c.r) or 0) > 0 then extra[#extra + 1] = tr('+%d%% rewards', tonumber(c.r)) end
  if (tonumber(c.e) or 0) > 0 then extra[#extra + 1] = tr('+%d embers', tonumber(c.e)) end
  return string.format('%s - %s%s', tostring(c.n or ''), tostring(c.d or ''),
    #extra > 0 and (' (' .. table.concat(extra, ', ') .. ')') or '')
end

-- a ware of the merchant: can it be bought and the button text
function M.ware(w, embers)
  if type(w) ~= 'table' then return { can = false, text = '' } end
  local price = tonumber(w.p) or 0
  if w.off then return { can = false, text = tr('Not needed'), price = price } end
  local can = (tonumber(embers) or 0) >= price
  return { can = can, text = tr('%d embers', price), price = price }
end

-- the entry window: free runs, sigils, records
function M.infoLines(info)
  if type(info) ~= 'table' then return {} end
  local lines = {}
  local function add(text, color) lines[#lines + 1] = { text = text, color = color or M.COLORS.text } end
  add(tr('%d-%d rooms, %d minutes, up to %d players. Level %d+.', tonumber(info.rooms and info.rooms[1]) or 8,
    tonumber(info.rooms and info.rooms[2]) or 12, math.floor((tonumber(info.timeLimit) or 0) / 60),
    tonumber(info.maxPlayers) or 4, tonumber(info.minLevel) or 0), M.COLORS.dim)
  local banked = math.floor(tonumber(info.freeDailyCount) or 0)
  if info.freeDaily and banked > 1 then
    add(tr('Free descents: %d ready (unused days bank up to 3)', banked), M.COLORS.good)
  elseif info.freeDaily then
    add(tr('Free descent today: ready'), M.COLORS.good)
  else
    add(tr('Free descent today: used (next in %s)', M.hours(info.nextDaily)), M.COLORS.dim)
  end
  add(info.freeWeekly and tr('Free weekly descent: ready') or tr('Free weekly descent: used this week'),
    info.freeWeekly and M.COLORS.good or M.COLORS.dim)
  add(tr('%s: %d carried', tostring(info.craft and info.craft.name or tr('Ember Sigils')),
    tonumber(info.sigils) or 0), (tonumber(info.sigils) or 0) > 0 and M.COLORS.bright or M.COLORS.dim)
  add(tr('Best depth: %d%s   Runs: %d   Clears: %d', tonumber(info.best) or 0,
    info.bestClear and ' (conquered)' or '', tonumber(info.runs) or 0, tonumber(info.clears) or 0), M.COLORS.gold)
  add(tr('This week (seed %s): best depth %d', tostring(info.weekSeed or '?'), tonumber(info.weekBest) or 0),
    M.COLORS.gold)
  return lines
end

-- "4:05 h" style countdown for the next free run: hours and minutes
function M.hours(seconds)
  seconds = math.max(0, math.floor(tonumber(seconds) or 0))
  return string.format('%d:%02d h', math.floor(seconds / 3600), math.floor(seconds % 3600 / 60))
end

-- can a sigil be forged, and the line that says what it costs
function M.craft(info)
  local c = type(info) == 'table' and info.craft or nil
  if type(c) ~= 'table' then return { can = false, text = '' } end
  local shards, gold = tonumber(c.shards) or 0, tonumber(c.gold) or 0
  local hs, hg = tonumber(c.haveShards) or 0, tonumber(c.haveGold) or 0
  return { can = hs >= shards and hg >= gold,
    text = tr('Forge: %d rune shards (%d) and %s gold (%s)', shards, hs, M.number(gold), M.number(hg)) }
end

-- which entry buttons work: {normal, weekly} each {can, text}
function M.entryButtons(info)
  if type(info) ~= 'table' then return { normal = { can = false }, weekly = { can = false } } end
  local sig = tonumber(info.sigils) or 0
  local lvl = (tonumber(info.level) or 0) >= (tonumber(info.minLevel) or 0)
  local function one(free, label)
    if info.inRun then return { can = false, text = label } end
    if not lvl then return { can = false, text = label } end
    if free then return { can = true, text = tr('%s (free)', label) } end
    if sig > 0 then return { can = true, text = tr('%s (1 sigil)', label) } end
    return { can = false, text = label }
  end
  return { normal = one(info.freeDaily, tr('Descend')), weekly = one(info.freeWeekly, tr('Weekly Descent')) }
end

M.RESULTS = {
  cleared = { title = 'The Descent is conquered!', color = '#5fb35a' },
  fallen = { title = 'You fell in the Descent.', color = '#f07a66' },
  time = { title = 'The embers burned out.', color = '#ec8233' },
  left = { title = 'You left the Descent.', color = '#9b8c77' },
  logout = { title = 'You left the Descent.', color = '#9b8c77' },
  shutdown = { title = 'The Descent closed for a restart.', color = '#9b8c77' }
}

-- the end of a run: title, colour and the reward lines
function M.endLines(d)
  if type(d) ~= 'table' then return { title = '', color = M.COLORS.text, lines = {} } end
  local r = M.RESULTS[d.result] or { title = tostring(d.text or ''), color = M.COLORS.text }
  -- the title of a known result is a key of pt_br.lua (run-time keys); the server's own text is given as it is
  local title = M.RESULTS[d.result] and tr(r.title) or r.title
  local lines = { tr('Depth %d of %d', tonumber(d.depth) or 0, tonumber(d.rooms) or 0) .. (d.weekly and (' ' .. tr('(weekly)')) or '') }
  if (tonumber(d.gold) or 0) > 0 then lines[#lines + 1] = tr('%s gold to your bank', M.number(d.gold)) end
  for _, it in ipairs(type(d.items) == 'table' and d.items or {}) do
    lines[#lines + 1] = (it.unique and tr('Unique: ') or '') .. ((tonumber(it.count) or 1) > 1 and (it.count .. ' ') or '')
      .. tostring(it.name or '')
  end
  if d.title then lines[#lines + 1] = tr('New title: %s', tostring(d.title)) end
  return { title = title, color = r.color, lines = lines }
end

-- the party under the HUD: "Name 80%" or "Name (out)"
function M.partyLine(p)
  if type(p) ~= 'table' then return '' end
  if not p.alive then return tostring(p.name or '?') .. ' (out)' end
  return string.format('%s %d%%', tostring(p.name or '?'), tonumber(p.hp) or 0)
end

return M
