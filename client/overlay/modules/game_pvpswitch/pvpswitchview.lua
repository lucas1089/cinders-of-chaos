-- Pure helpers of the PvP button (game_pvpswitch; no client API; tested by pvpswitchview_test.lua with luajit and lua5.3).
-- The server's state (server/data/scripts/chaos/pvp_optin_core.lua K.payload): {e, on, p?, left?, cd?}: e 1 while the
-- rule "PvP only by choice" is on, on 1 when the player's PvP is on, p the waiting change (1 on, 0 off) and left its
-- seconds, cd the seconds before the next change may be asked. Every text here is an English key for tr().
PvpSwitchView = {}
local V = PvpSwitchView

V.ON_COLOR = '#e8483c'   -- red: PvP on (the same red as the name plate mark, game_nameplate)
V.OFF_COLOR = '#8fc98f'  -- green: safe
V.WAIT_COLOR = '#e8c15a' -- gold: a change is waiting

local function int(v)
  v = tonumber(v)
  if not v or v ~= v or v < 0 then return 0 end
  return math.floor(v)
end

-- the state as the module keeps it, with the time it came (seconds of the client clock)
function V.parse(data, now)
  if type(data) ~= 'table' then return nil end
  local st = { enabled = tonumber(data.e) == 1, on = tonumber(data.on) == 1, at = tonumber(now) or 0 }
  if data.p ~= nil then
    st.pending = tonumber(data.p) == 1
    st.left = int(data.left)
  end
  st.cd = int(data.cd)
  return st
end

-- seconds left of the waiting change at `now`
function V.leftAt(st, now)
  if not st or st.pending == nil then return 0 end
  return math.max(0, st.left - int((tonumber(now) or 0) - st.at))
end

-- text key, its argument (or nil) and the colour of the button
function V.label(st, now)
  if not st then return 'PvP: OFF', nil, V.OFF_COLOR end
  if st.pending ~= nil then
    return st.pending and 'PvP: ON in %ds' or 'PvP: OFF in %ds', V.leftAt(st, now), V.WAIT_COLOR
  end
  if st.on then return 'PvP: ON', nil, V.ON_COLOR end
  return 'PvP: OFF', nil, V.OFF_COLOR
end

function V.tooltip(st)
  if st and st.pending ~= nil then
    return 'Click to cancel the change. A fight cancels it too.'
  end
  if st and st.on then
    return 'Your PvP is on: players with PvP on can attack you. Click to turn it off (10 s, not in a fight or with a skull).'
  end
  return 'Your PvP is off: no player can attack you outside the PvP places (arena, battleground, siege, Scorched Marches, guild wars). Click to turn it on (10 s).'
end

-- what a click asks: the other state, or (a change waiting) the current one, which takes it back
function V.clickWant(st)
  if not st then return true end
  if st.pending ~= nil then return st.on end
  return not st.on
end

-- the button shows only while the rule is on
function V.visible(st)
  return st ~= nil and st.enabled == true
end

-- the countdown needs a redraw every second
function V.ticking(st)
  return st ~= nil and st.pending ~= nil
end
