-- Pure helpers of the scheduled mini-event HUD (O829; no client API), tested by minieventmath_test.lua.
-- Server: server/data/scripts/chaos/minievents.lua, opcode 251 action "mini":
--   {kind, name, phase = announce|open|running|reward, time (seconds to the next phase), top = [{name, score}],
--    joined, score, rank, idle, unit = points|kills|gathered|rounds, place, left (champions alive; players still in),
--    arena (an arena game, O1349: joined only while open), round, out}
local function tr(s, ...) local g = (rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr) if g then return g(s, ...) end if select('#', ...) > 0 then return string.format(s, ...) end return s end -- i18n (client_chaos_locale)
MiniEventMath = {}

local COLORS = {
  emberrush = '#ec8233', champion = '#f07a66', gathering = '#5fb35a', ffa = '#b48cff', surge = '#5c93d9',
  survival = '#a9a3b0', safetiles = '#57c49a', firerain = '#e8635c'
}

function MiniEventMath.color(kind)
  return COLORS[kind] or '#e3c04f'
end

-- the event's name in the player's language (the server sends the English name, a key of pt_br.lua)
function MiniEventMath.title(d)
  d = type(d) == 'table' and d or {}
  return tr(tostring(d.name or 'Mini-event'))
end

-- 725 -> "12:05"
function MiniEventMath.clock(seconds)
  seconds = math.max(0, math.floor(tonumber(seconds) or 0))
  return string.format('%d:%02d', math.floor(seconds / 60), seconds % 60)
end

-- the line under the title: what the clock counts to
function MiniEventMath.phaseLine(d, left)
  d = type(d) == 'table' and d or {}
  local c = MiniEventMath.clock(left)
  if d.phase == 'announce' then return tr('Starts in %s', c) end
  if d.phase == 'open' then return tr('Join now - it starts in %s', c) end
  if d.phase == 'running' then return tr('Ends in %s', c) end
  if d.phase == 'reward' then return tr('Counting the rewards...') end
  return ''
end

function MiniEventMath.unitText(unit)
  if unit == 'kills' then return tr('kills') end
  if unit == 'gathered' then return tr('gathered') end
  if unit == 'rounds' then return tr('rounds') end
  return tr('points')
end

-- "Where: Dragon Scar", "Champions left: 3", or nil
function MiniEventMath.placeLine(d)
  d = type(d) == 'table' and d or {}
  if d.kind == 'champion' and tonumber(d.left) then return tr('Champions left: %d', tonumber(d.left)) end
  if d.arena then
    if tonumber(d.round) and tonumber(d.left) then return tr('Round %d - still in: %d', tonumber(d.round), tonumber(d.left)) end
    return nil
  end
  if d.place and d.place ~= '' then return tr('Where: %s', tostring(d.place)) end
  return nil
end

-- "1. Ann - 12", at most 3 rows; entries that are no table are left out
function MiniEventMath.topLines(top)
  local out = {}
  for _, e in ipairs(type(top) == 'table' and top or {}) do
    if type(e) == 'table' and #out < 3 then
      out[#out + 1] = string.format('%d. %s - %d', #out + 1, tostring(e.name or '?'), tonumber(e.score) or 0)
    end
  end
  return out
end

-- the player's own line and its colour
function MiniEventMath.youLine(d)
  d = type(d) == 'table' and d or {}
  if d.kind == 'surge' then return tr('Every gather gives double profession experience.'), '#5c93d9' end
  if not d.joined then
    if d.arena then
      if d.phase == 'open' then return tr('Press Join in a protection zone.'), '#b5a68e' end
      return d.phase == 'running' and tr('The door is closed.') or tr('The door opens for one minute.'), '#b5a68e'
    end
    return tr('Not joined: press Join or walk in.'), '#b5a68e'
  end
  local line = tr('You: %d %s', tonumber(d.score) or 0, MiniEventMath.unitText(d.unit))
  if tonumber(d.rank) then line = line .. ' ' .. tr('(rank %d)', tonumber(d.rank)) end
  if d.out then return line .. ' - ' .. tr('out'), '#b5a68e' end
  if d.idle and d.phase == 'running' then return line .. ' - ' .. tr('idle: act to keep counting'), '#ec8233' end
  return line, '#f0e4d0'
end

-- the Join button: shown while one can join and has not
function MiniEventMath.showJoin(d)
  d = type(d) == 'table' and d or {}
  return not d.joined and d.kind ~= 'surge' and (d.phase == 'open' or (d.phase == 'running' and not d.arena))
end
