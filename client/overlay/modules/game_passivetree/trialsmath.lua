-- Vocation Trials panel maths (no client API, tested by trialsmath_test.lua). `state` is the server's trialState
-- (server/data/scripts/chaos/trials_core.lua clientState): {supported, trial, story, level, tier (cleared), tokens, maxTokens,
-- currency ('conquest' while merged, O871), switchTokens, repeatTokens, switchGold, running, tiers = [{name, minLevel, cleared, problem, time, lives, bossHealth}],
-- pairs = [{pair, tier (difficulty name), locked, held (0/1/2), clear = {can, why}, nodes = [{id, name, lore, lines = [{text, good}], can, why,
-- switch, needsSpellEvents}]}]}.
local function tr(s, ...) local g = (rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr) if g then return g(s, ...) end if select('#', ...) > 0 then return string.format(s, ...) end return s end -- i18n (client_chaos_locale)
TrialsMath = {}

local GOOD, BAD, DIM, HELD = '#5fb35a', '#f07a66', '#9b8c77', '#e3c04f'
TrialsMath.GOOD, TrialsMath.BAD, TrialsMath.DIM, TrialsMath.HELD = GOOD, BAD, DIM, HELD
TrialsMath.MAX_LINES = 5

local function lnum(text) local c = rawget(_G, 'ChaosLocale') if c and c.localize then return c.localize(text) end return text end
function TrialsMath.gold(n)
  local s = tostring(math.floor(tonumber(n) or 0))
  local out = s:reverse():gsub('(%d%d%d)', '%1,'):reverse()
  return lnum((out:gsub('^,', '')))
end

-- shorten a text to `max` characters (the cards have fixed boxes)
function TrialsMath.fit(text, max)
  text = tostring(text or '')
  if #text <= max then
    return text
  end
  return text:sub(1, math.max(1, max - 3)) .. '...'
end

-- O871 phase 2: while the Trial Tokens are merged into Conquest Tokens the state says currency = 'conquest', tokens is the Conquest
-- balance, switchTokens what a switch costs (10) and repeatTokens what a repeat clear pays
local function conquest(state)
  return type(state) == 'table' and state.currency == 'conquest'
end
TrialsMath.conquest = conquest
local function cost(state)
  return math.max(1, math.floor(tonumber(state.switchTokens) or 1))
end

function TrialsMath.tokensLine(state)
  if conquest(state) then
    return tr('Conquest Tokens: %d     Changing a held node costs %d tokens and %s gold',
      state.tokens or 0, cost(state), TrialsMath.gold(state.switchGold))
  end
  return tr('Trial Tokens: %d / %d     Changing a held node costs 1 token and %s gold',
    state.tokens or 0, state.maxTokens or 10, TrialsMath.gold(state.switchGold))
end

-- the "needs" line of a switch the wallet cannot pay
local function needsText(state)
  if conquest(state) then
    return tr('Needs %d Conquest Tokens', cost(state))
  end
  return tr('Needs a Trial Token')
end

function TrialsMath.lockText(tierName)
  return tr('Locked: clear on %s', tostring(tierName))
end

function TrialsMath.lockTooltip(state, entry)
  return tr('Clear %s on %s to open this pair of nodes.', tostring(state.trial), tostring(entry.tier))
end

-- what a node card shows for `side` (1 or 2) of `entry`: {action, enabled, status, statusColor, tooltip}
function TrialsMath.card(state, entry, side)
  local node = entry.nodes[side]
  if state.running then
    return {action = entry.held == side and tr('Held') or tr('In a trial'), enabled = false,
      status = entry.locked and TrialsMath.lockText(entry.tier) or tr('Not during a trial'), statusColor = DIM,
      tooltip = tr('Nodes cannot be changed while a trial runs.')}
  end
  if entry.locked then
    return {action = tr('Locked'), enabled = false, status = TrialsMath.lockText(entry.tier), statusColor = DIM,
      tooltip = TrialsMath.lockTooltip(state, entry)}
  end
  if entry.held == side then
    return {action = tr('Held'), enabled = false, status = tr('Held'), statusColor = HELD,
      tooltip = conquest(state) and tr('You hold this node. Pick the other one to change (%d Conquest Tokens and gold).', cost(state))
        or tr('You hold this node. Pick the other one to change (1 Trial Token and gold).')}
  end
  if (entry.held or 0) == 0 then
    return {action = tr('Choose'), enabled = node.can == true, status = node.can and tr('Free to choose') or tostring(node.why or ''),
      statusColor = node.can and GOOD or BAD, tooltip = tr('The first choice of a pair is free. Choosing one locks the other.')}
  end
  local can = node.can == true
  local heldName = tostring(entry.nodes[entry.held] and entry.nodes[entry.held].name or '?')
  if conquest(state) then
    return {action = tr('Switch'), enabled = can, status = can and tr('%d tokens + gold', cost(state)) or needsText(state),
      statusColor = can and HELD or BAD,
      tooltip = tr('Replaces %s. Costs %d Conquest Tokens and %s gold.', heldName, cost(state), TrialsMath.gold(state.switchGold))}
  end
  return {action = tr('Switch'), enabled = can, status = can and tr('1 token + gold') or needsText(state),
    statusColor = can and HELD or BAD,
    tooltip = tr('Replaces %s. Costs 1 Trial Token and %s gold.', heldName, TrialsMath.gold(state.switchGold))}
end

-- the Clear button of a pair (gives the pair up: no node held, same price as a switch): {enabled, status, tooltip}
function TrialsMath.clearCard(state, entry)
  local held = entry.held or 0
  if state.running then
    return {enabled = false, tooltip = tr('Nodes cannot be changed while a trial runs.')}
  end
  if entry.locked then
    return {enabled = false, tooltip = TrialsMath.lockTooltip(state, entry)}
  end
  if held == 0 then
    return {enabled = false, tooltip = tr('No node of this pair is held.')}
  end
  local can = entry.clear == nil or entry.clear.can == true
  local node = entry.nodes[held]
  local tip
  if conquest(state) then
    tip = tr('Gives up %s and leaves the pair empty. Costs %d Conquest Tokens and %s gold.', tostring(node and node.name or '?'),
      cost(state), TrialsMath.gold(state.switchGold))
  else
    tip = tr('Gives up %s and leaves the pair empty. Costs 1 Trial Token and %s gold.', tostring(node and node.name or '?'),
      TrialsMath.gold(state.switchGold))
  end
  if not can then
    tip = tip .. '\n' .. needsText(state)
  end
  return {enabled = can, tooltip = tip}
end

-- confirmation text before giving a pair up
function TrialsMath.clearConfirmText(state, entry)
  local node = entry.nodes[entry.held or 0]
  if conquest(state) then
    return tr('Give up %s and leave this pair empty? It costs %d Conquest Tokens and %s gold coins. You can choose a node of the pair again later, which costs tokens again.',
      tostring(node and node.name or '?'), cost(state), TrialsMath.gold(state.switchGold))
  end
  return tr('Give up %s and leave this pair empty? It costs 1 Trial Token and %s gold coins. You can choose a node of the pair again later, which costs a token again.',
    tostring(node and node.name or '?'), TrialsMath.gold(state.switchGold))
end

-- the Enter button of tier i
function TrialsMath.tierButton(state, i)
  local t = state.tiers[i]
  local text = 'Enter ' .. t.name
  if t.cleared then
    text = text .. ' (cleared)'
  end
  local tip = tr('%s: level %d, %d minutes, %d lives, guardian about %s health.', t.name, t.minLevel,
    math.floor((t.time or 0) / 60), t.lives or 0, TrialsMath.gold(t.bossHealth))
  if state.running then
    return {text = text, enabled = false, tooltip = tr('A trial is running.')}
  end
  if t.problem then
    tip = tip .. '\n' .. t.problem
  elseif t.cleared and conquest(state) then
    tip = tr('%s\nCleared: another clear gives %d Conquest Tokens.', tip, tonumber(state.repeatTokens) or 10)
  elseif t.cleared then
    tip = tr('%s\nCleared: another clear gives a Trial Token.', tip)
  else
    tip = tr('%s\nThe first clear opens a pair of nodes.', tip)
  end
  return {text = text, enabled = t.problem == nil, tooltip = tip}
end

-- confirmation text before choosing / switching
function TrialsMath.confirmText(state, entry, side)
  local node = entry.nodes[side]
  local lines = {}
  for _, l in ipairs(node.lines or {}) do
    lines[#lines + 1] = (l.good and '+ ' or '- ') .. l.text
  end
  local head
  if (entry.held or 0) == 0 then
    head = tr('Choose %s? The other node of the pair is locked while you hold it.', node.name)
  else
    head = conquest(state) and tr('Switch to %s? It costs %d Conquest Tokens and %s gold coins.', node.name, cost(state),
      TrialsMath.gold(state.switchGold)) or tr('Switch to %s? It costs 1 Trial Token and %s gold coins.', node.name, TrialsMath.gold(state.switchGold))
  end
  return head .. '\n\n' .. table.concat(lines, '\n')
end

-- ------------------------------------------------------------------------------------------------ a trial is open to you (O559)
-- The Trials button of the passive tree shows it (glow, badge, tooltip), the hub menu reads it through trialsAvailableCount()
-- of trials.lua, and a toast tells it once. The rule uses what the server's trialState already holds: a trial is available
-- when the next uncleared difficulty (tier + 1) has its level reached and no run is going; its first clear opens a pair of
-- nodes. A failed run's 60 s cooldown does not take it away (it is still yours, the Enter button says why it waits).
-- Returns the tier index and its entry, or nil.
function TrialsMath.openTier(state)
  if type(state) ~= 'table' or not state.supported or state.running or type(state.tiers) ~= 'table' then
    return nil
  end
  local i = (tonumber(state.tier) or 0) + 1
  local t = state.tiers[i]
  if type(t) ~= 'table' or t.cleared or (tonumber(state.level) or 0) < (tonumber(t.minLevel) or math.huge) then
    return nil
  end
  return i, t
end

-- how many trials are open (the next difficulty only, so 0 or 1; a count so a hub badge can add it to other numbers)
function TrialsMath.availableCount(state)
  return TrialsMath.openTier(state) and 1 or 0
end

-- unlocked pairs of nodes with nothing held that a node can be chosen from (the first choice of a pair is free)
function TrialsMath.pendingPicks(state)
  if type(state) ~= 'table' or not state.supported or state.running or type(state.pairs) ~= 'table' then
    return 0
  end
  local n = 0
  for _, entry in ipairs(state.pairs) do
    if not entry.locked and (entry.held or 0) == 0 then
      for _, node in ipairs(entry.nodes or {}) do
        if node.can then
          n = n + 1
          break
        end
      end
    end
  end
  return n
end

-- the text of the badge on the Trials button: "!" while a trial is open, else nothing
function TrialsMath.badgeText(state)
  return TrialsMath.availableCount(state) > 0 and '!' or ''
end

-- the sentence that says which trial and why ('' when none is open)
function TrialsMath.availableText(state)
  local i, t = TrialsMath.openTier(state)
  if not i then
    return ''
  end
  -- the level is the difficulty's own (Normal 100, ...), not the character's: "Your level (100)" read as a wrong level for a level
  -- 1500 character (seen in a client 2026-11-27, V40)
  return tr('Trial open: %s on %s. It opens at level %d and you have reached it. The first clear opens a pair of special nodes.',
    tostring(state.trial), tostring(t.name), tonumber(t.minLevel) or 0)
end

-- the tooltip of the Trials button: the open trial first, the pairs waiting for a choice, then the plain explanation
function TrialsMath.buttonTooltip(state, base)
  local lines = {}
  local text = TrialsMath.availableText(state)
  if text ~= '' then
    lines[#lines + 1] = text
  end
  local picks = TrialsMath.pendingPicks(state)
  if picks > 0 then
    lines[#lines + 1] = tr('%d open pairs of nodes wait for your choice.', picks)
  end
  lines[#lines + 1] = base
  return table.concat(lines, '\n\n')
end

-- when to ask the server again without the window open: no state yet, or the level just reached the next difficulty
function TrialsMath.needsRefresh(state, level)
  if type(state) ~= 'table' then
    return true
  end
  if not state.supported or state.running or TrialsMath.openTier(state) or type(state.tiers) ~= 'table' then
    return false
  end
  local t = state.tiers[(tonumber(state.tier) or 0) + 1]
  return type(t) == 'table' and not t.cleared and (tonumber(level) or 0) >= (tonumber(t.minLevel) or math.huge)
end

-- the glow of the button: its image colour breathes between white and ember (period PULSE_MS)
TrialsMath.PULSE_MS = 1600
TrialsMath.EMBER = {236, 130, 51} -- ChaosKit accent
function TrialsMath.pulseColor(ms)
  local phase = ((tonumber(ms) or 0) % TrialsMath.PULSE_MS) / TrialsMath.PULSE_MS
  local k = (1 - math.cos(phase * 2 * math.pi)) / 2 -- 0 .. 1 .. 0
  local out = {}
  for i = 1, 3 do
    out[i] = math.floor(255 + (TrialsMath.EMBER[i] - 255) * k + 0.5)
  end
  return string.format('#%02x%02x%02x', out[1], out[2], out[3])
end

-- the toast: once for every new availability. The key names the character, the vocation and the tier, so the same open
-- trial never repeats at the next login, an ascension or the next difficulty is new
function TrialsMath.toastKey(name, state)
  local i = TrialsMath.openTier(state)
  if not i then
    return nil
  end
  return tostring(name or '') .. ':' .. tostring(state.voc or 0) .. ':' .. i
end
function TrialsMath.shouldToast(lastKey, key)
  return key ~= nil and key ~= lastKey
end
function TrialsMath.toastText(state)
  local i, t = TrialsMath.openTier(state)
  if not i then
    return ''
  end
  return tr('%s on %s is open to you. Open the Trials button of the passive tree.', tostring(state.trial), tostring(t.name))
end
