-- Season powers section of the Season window (O873 item 10): pure logic (no client API), used by season.lua and tested
-- by seasonpowers_test.lua. The server's state carries powers = [{key, name, target, targetName, bonus, text}] only while
-- the powers are on (server season_powers.lua windowRows, texts already in the player's language); without it, or with
-- an empty list, the section is hidden.
local function tr(s, ...) local g = (rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr) if g then return g(s, ...) end if select('#', ...) > 0 then return string.format(s, ...) end return s end -- i18n (client_chaos_locale)

SeasonPowers = {}

-- the powers of a state, cleaned: rows with a name, the bonus a whole number of 0 or more, at most 6 rows
function SeasonPowers.rows(state)
  local out = {}
  local list = type(state) == 'table' and type(state.powers) == 'table' and state.powers or {}
  for _, p in ipairs(list) do
    if type(p) == 'table' and type(p.name) == 'string' and p.name ~= '' then
      out[#out + 1] = { key = tostring(p.key or ''), name = p.name,
                        targetName = type(p.targetName) == 'string' and p.targetName or '',
                        bonus = math.max(0, math.floor(tonumber(p.bonus) or 0)),
                        text = type(p.text) == 'string' and p.text or '' }
      if #out >= 6 then break end
    end
  end
  return out
end

-- one line of a row: "Stormcall (energy, +6%): text"
function SeasonPowers.line(row)
  return tr('%s (%s, +%d%%): %s', row.name, row.targetName, row.bonus, row.text)
end

-- the section text, or nil when it is hidden (the feature is off or the list is empty)
function SeasonPowers.text(state)
  local rows = SeasonPowers.rows(state)
  if #rows == 0 then return nil end
  local lines = { tr('Season powers:') }
  for _, r in ipairs(rows) do lines[#lines + 1] = SeasonPowers.line(r) end
  return table.concat(lines, '\n')
end
