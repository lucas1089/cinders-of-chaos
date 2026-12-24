-- Pure helpers of the Season Pass window (no client API), tested by passview_test.lua.
local function tr(s, ...) local g = (rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr) if g then return g(s, ...) end if select('#', ...) > 0 then return string.format(s, ...) end return s end -- i18n (client_chaos_locale)
PassView = {}

local FREE, PREMIUM = 0, 1

-- audit 25: a reward with no item or look showed a letter ("T" for a title, "?" for the rest). It draws a glyph of the
-- hub menu's bar atlas now (client_chaos_topbar images/glyphs_bar, white, tinted by the reward colour).
PassView.GLYPH_ATLAS = '/modules/client_chaos_topbar/images/glyphs_bar'
PassView.GLYPHS = { title = 'laurel', portal = 'rift', frame = 'columns', shader = 'swirl', cosmetic = 'shirt',
  outfit = 'shirt', addon = 'helm', mount = 'horns', passxp = 'star', milestone = 'trophy' }
PassView.GLYPH_FALLBACK = 'star'

-- the atlas cell of a reward kind: {source, clip = "x y w h"}; nil without the atlas index (ChaosTopBarGlyphs, in the
-- table of the sandboxed client_chaos_topbar)
function PassView.glyphImage(kind, glyphs)
  local hub = (rawget(_G, 'modules') or {}).client_chaos_topbar
  glyphs = glyphs or hub and hub.ChaosTopBarGlyphs
  local atlas = type(glyphs) == 'table' and glyphs.bar
  if type(atlas) ~= 'table' or type(atlas.slots) ~= 'table' then return nil end
  local cell = atlas.slots[PassView.GLYPHS[kind] or PassView.GLYPH_FALLBACK] or atlas.slots[PassView.GLYPH_FALLBACK]
  if not cell then return nil end
  return { source = PassView.GLYPH_ATLAS, clip = string.format('%d %d %d %d', cell[1], cell[2], atlas.cell, atlas.cell) }
end
PassView.FREE, PassView.PREMIUM = FREE, PREMIUM

-- "0110" (the server's claimed string, tier 1 first) -> {[2] = true, [3] = true}
function PassView.claimedSet(str)
  local set = {}
  if type(str) ~= 'string' then return set end
  for i = 1, #str do
    if str:sub(i, i) == '1' then set[i] = true end
  end
  return set
end

-- state of one reward cell: 'claimed', 'claimable', 'premium' (reached, the account has no premium), 'locked'
-- (tier not reached), 'closed' (reached but the claim window is over)
function PassView.cellState(state, tier, track)
  state = type(state) == 'table' and state or {}
  local claimed = type(state.claimed) == 'table' and state.claimed[track + 1] or ''
  if type(claimed) == 'string' and claimed:sub(tier, tier) == '1' then return 'claimed' end
  if tier > (tonumber(state.tier) or 0) then return 'locked' end
  if track == PREMIUM and not state.premium then return 'premium' end
  local s = type(state.season) == 'table' and state.season.status or nil
  if s ~= 'active' and s ~= 'grace' then return 'closed' end
  return 'claimable'
end

-- rewards the account can claim now
function PassView.claimableCount(state)
  local n = 0
  local top = math.min(tonumber(state and state.tier) or 0, tonumber(state and state.maxTier) or 0)
  for t = 1, top do
    for _, track in ipairs({ FREE, PREMIUM }) do
      if PassView.cellState(state, t, track) == 'claimable' then n = n + 1 end
    end
  end
  return n
end

-- O871 phase 4: the season's reward track as milestones of the free track (state.milestones from season.lua): one row
-- each {glyph, text, color, tip, done}; the rewards are granted by the season when reached, so a milestone has no Claim
function PassView.milestoneRows(state)
  local out = {}
  local list = type(state) == 'table' and type(state.milestones) == 'table' and state.milestones or {}
  local glyph = { title = 'T', outfit = 'O', addon = 'A', mount = 'M' }
  for _, m in ipairs(list) do
    if type(m) == 'table' then
      local goal = math.max(1, math.floor(tonumber(m.value) or 1))
      local have = math.max(0, math.min(goal, math.floor(tonumber(m.progress) or 0)))
      local done = m.unlocked == true
      out[#out + 1] = {
        glyph = glyph[m.kind] or '?',
        kind = m.kind,
        text = tr('%s: %s', tostring(m.name or '?'), tostring(m.reward or '')),
        progress = done and tr('Unlocked') or string.format('%d / %d', have, goal),
        color = done and '#5fb35a' or '#9b8c77',
        tip = tr('Season milestone: the reward unlocks for the whole account when a season character reaches it.'),
        done = done,
      }
    end
  end
  return out
end

-- 93784 -> "1d 02h 03m", 3725 -> "1h 02m 05s", nil / negative -> "0h 00m 00s"
function PassView.formatTime(seconds)
  seconds = math.max(0, math.floor(tonumber(seconds) or 0))
  local d = math.floor(seconds / 86400)
  local h = math.floor((seconds % 86400) / 3600)
  local m = math.floor((seconds % 3600) / 60)
  local s = seconds % 60
  if d > 0 then return string.format('%dd %02dh %02dm', d, h, m) end
  return string.format('%dh %02dm %02ds', h, m, s)
end

-- seconds left now, from the value the server sent and the time since it arrived
function PassView.left(sent, receivedAt, now)
  return math.max(0, (tonumber(sent) or 0) - math.max(0, (now or 0) - (receivedAt or 0)))
end

-- progress bar: percent and text
function PassView.progress(state)
  local tier, max = tonumber(state.tier) or 0, tonumber(state.maxTier) or 0
  if max > 0 and tier >= max then return 100, tr('Max tier reached') end
  local into, need = tonumber(state.into) or 0, tonumber(state.need) or 0
  if need <= 0 then return 0, '' end
  return math.floor(into * 100 / need), tr('%d / %d XP to tier %d', into, need, tier + 1)
end

-- the button of an offer of the Packs page: text, enabled
function PassView.offerButton(offer)
  if type(offer) ~= 'table' then return '', false end
  if offer.owned then return tr('Owned'), false end
  local price = tonumber(offer.price)
  if not price then return tr('Unavailable'), false end
  local full = tonumber(offer.full) or price
  if price < full then return tr('Upgrade %d', price), true end
  return tr('Buy %d', price), true
end

-- the coins back of the premium track (state.coinBack, owner 2026-12-08): "X / 600 coins back, Y this week (max 150),
-- Z waiting"; after the season the weekly cap is gone (cap nil). '' without the premium track
function PassView.coinLine(cb)
  if type(cb) ~= 'table' then return '' end
  local back, total = math.floor(tonumber(cb.back) or 0), math.floor(tonumber(cb.total) or 0)
  local week, waiting = math.floor(tonumber(cb.week) or 0), math.floor(tonumber(cb.waiting) or 0)
  local cap = tonumber(cb.cap)
  if cap then
    return tr('%d / %d coins back, %d this week (max %d), %d waiting', back, total, week, math.floor(cap), waiting)
  end
  return tr('%d / %d coins back, %d waiting (no weekly limit after the season)', back, total, waiting)
end

-- "Experience 120 / 300" (a source line of the Challenges page)
function PassView.sourceLine(s)
  if type(s) ~= 'table' then return '' end
  return string.format('%s %d / %d', tostring(s.name or s.key or '?'), math.floor(tonumber(s.today) or 0),
    math.floor(tonumber(s.cap) or 0))
end

-- a challenge row: text, progress text, percent
function PassView.challenge(c)
  if type(c) ~= 'table' then return '', '', 0 end
  local target = math.max(1, tonumber(c.target) or 1)
  local progress = math.min(target, tonumber(c.progress) or 0)
  if c.done then return tostring(c.text or ''), 'Done', 100 end
  return tostring(c.text or ''), string.format('%d / %d', progress, target), math.floor(progress * 100 / target)
end

-- the weekly list as shown: the weekly challenges, then the Realm War set (state.realmwar, sent only while the war is
-- on, O864); a list the server did not send is left out
function PassView.weeklyRows(state)
  local out = { list = {} }
  if type(state) ~= 'table' then return out end
  for _, k in ipairs({ 'weekly', 'realmwar' }) do
    local part = type(state[k]) == 'table' and state[k] or nil
    if part and type(part.list) == 'table' then
      for _, c in ipairs(part.list) do
        if type(c) == 'table' then out.list[#out.list + 1] = c end
      end
    end
  end
  return out
end

-- the tier rows of a season arrive in parts: cache = {season, total, rows = {[tier] = row}}; returns the cache and
-- true once every tier is there
PassView.MAX_TIERS = 1000 -- far above any season (seasonpass_config.lua maxTier)
function PassView.mergeTiers(cache, msg)
  if type(msg) ~= 'table' then return cache, false end
  if not cache or cache.season ~= msg.season then
    -- at most MAX_TIERS: the loop below runs to `total` (1e308 froze the client; tests/opcode_fuzz_test.lua)
    local total = math.floor(tonumber(msg.total) or 0)
    cache = { season = msg.season, total = math.max(0, math.min(total, PassView.MAX_TIERS)), rows = {} }
  end
  for _, r in ipairs(type(msg.rows) == 'table' and msg.rows or {}) do
    if type(r) == 'table' and tonumber(r.tier) then cache.rows[tonumber(r.tier)] = r end
  end
  local complete = cache.total > 0
  for t = 1, cache.total do
    if not cache.rows[t] then complete = false end
  end
  return cache, complete
end

return PassView
