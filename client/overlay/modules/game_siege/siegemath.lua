-- Pure helpers of the guild siege HUD and window (no client API; tested by siegemath_test.lua).
local function tr(s, ...) local g = (rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr) if g then return g(s, ...) end if select('#', ...) > 0 then return string.format(s, ...) end return s end -- i18n (client_chaos_locale)
SiegeMath = {}

-- 725 -> "12:05"
function SiegeMath.clock(seconds)
  seconds = math.max(0, math.floor(tonumber(seconds) or 0))
  return string.format('%d:%02d', math.floor(seconds / 60), seconds % 60)
end

-- time until the next siege: "2d 3h", "5h 12m", "12m 30s"
function SiegeMath.countdown(seconds)
  seconds = math.max(0, math.floor(tonumber(seconds) or 0))
  local d, h = math.floor(seconds / 86400), math.floor(seconds % 86400 / 3600)
  local m, s = math.floor(seconds % 3600 / 60), seconds % 60
  if d > 0 then return string.format('%dd %dh', d, h) end
  if h > 0 then return string.format('%dh %02dm', h, m) end
  return string.format('%dm %02ds', m, s)
end

-- teams sorted by score (then kills, then name), the original table untouched
function SiegeMath.sorted(teams)
  local list = {}
  for _, t in ipairs(type(teams) == 'table' and teams or {}) do
    if type(t) == 'table' then list[#list + 1] = t end -- an entry that is no table is left out
  end
  table.sort(list, function(a, b)
    local sa, sb = tonumber(a.score) or 0, tonumber(b.score) or 0
    if sa ~= sb then return sa > sb end
    local ka, kb = tonumber(a.kills) or 0, tonumber(b.kills) or 0
    if ka ~= kb then return ka > kb end
    return tostring(a.name) < tostring(b.name)
  end)
  return list
end

-- the obelisk line and its colour
function SiegeMath.holder(data)
  data = type(data) == 'table' and data or {}
  if data.phase == 'gather' then return tr('Gates open in %s', SiegeMath.clock(data.left)), '#f0e4d0' end
  if data.phase == 'ending' then return tr('The siege is over'), '#9b8c77' end
  if data.holder and data.holder ~= '' then
    return tr('Obelisk: %s', tostring(data.holder)), type(data.holderColor) == 'string' and data.holderColor ~= '' and data.holderColor or '#e3c04f'
  end
  if data.contested then return tr('Obelisk: contested'), '#ec8233' end
  return tr('Obelisk: neutral'), '#9b8c77'
end

function SiegeMath.title(data)
  data = type(data) == 'table' and data or {}
  if data.phase == 'gather' then return tr('Guild Siege - gathering') end
  if data.phase == 'ending' then
    local r = type(data.result) == 'table' and data.result or {}
    if r.winner and r.winner ~= '' then return r.winner .. ' wins!' end
    return tr('Siege over')
  end
  if (tonumber(data.brackets) or 1) > 1 then return tr('Guild Siege - arena %s', tostring(data.bracket)) end
  return tr('Guild Siege')
end

-- the guild box of the window: its first line (your guild, or that you have none) and the line under it (why you cannot
-- sign up, or what to do once signed up). The server's reason for a character without a guild is the same sentence as
-- the first line: it is left out instead of showing twice (UI tour 2026-12-10).
function SiegeMath.guildLines(data)
  data = type(data) == 'table' and data or {}
  local first
  if data.guild and data.guild ~= '' then
    local members = tonumber(data.members) or 0
    first = tr('%s - %d member%s%s', tostring(data.guild), members, members == 1 and '' or 's',
      data.signed and tr(', signed up') or '')
  else
    first = tr('You are not in a guild.')
  end
  local reason = ''
  if data.signed then
    reason = tr('Members enter through the portals next to the temples when it starts.')
  elseif not data.canJoin then
    reason = type(data.joinReason) == 'string' and data.joinReason or ''
    local plain = reason:gsub('^%s+', ''):gsub('%s+$', ''):lower()
    if plain == first:lower() or plain == ('You are not in a guild.'):lower() and not (data.guild and data.guild ~= '') then
      reason = ''
    end
  end
  return first, reason
end

function SiegeMath.youText(you)
  if type(you) ~= 'table' then return '' end
  return tr('You: %d kills, %d downed, %d points', tonumber(you.kills) or 0, tonumber(you.deaths) or 0, tonumber(you.points) or 0)
end
