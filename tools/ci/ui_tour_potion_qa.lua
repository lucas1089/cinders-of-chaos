-- QA fixture for the disposable server only. The helper, spells and item actions use production paths.
local pos = Position(916, 914, 7)
local cases = {}
local built = false

local function shield(p)
  return p:hasCondition(CONDITION_MANASHIELD)
end

local function sample(s, p, event)
  local hp, mana, ward, at = p:getHealth(), p:getMana(), shield(p), os.mtime()
  if event or hp ~= s.hp or mana ~= s.mana or ward ~= s.ward then
    print(("POTQA %s %d %s hp=%d mana=%d shield=%s soulward=%s"):format(
      s.name, at - (s.first or s.armed or at), event or "sample", hp, mana, tostring(ward),
      tostring(p:hasCondition(CONDITION_MANASHIELD, 71006))))
    io.flush()
  end
  s.hp, s.mana, s.ward = hp, mana, ward
end

local function tell(p, msg) p:sendTextMessage(MESSAGE_STATUS_CONSOLE_BLUE, msg) end

local function poll(id, s)
  local p = Player(id)
  if not p or cases[id] ~= s then return end
  local now = os.mtime()
  if not s.armed then
    if shield(p) then
      p:addMana(40 - p:getMana())
      s.armed = now
      sample(s, p, "armed")
      tell(p, "POTQA armed")
    elseif now - s.ready > 7000 then
      sample(s, p, "shield_missing")
      tell(p, "POTQA fail shield")
      return
    end
  elseif not s.first and p:getHealth() > s.hp then
    s.first = now
    sample(s, p, "health_used")
    local threshold = math.floor(p:getHealth() * 100 / p:getMaxHealth()) - 2
    tell(p, "POTQA threshold " .. threshold)
    addEvent(function(pid, state)
      local target = Player(pid)
      if not target or cases[pid] ~= state then return end
      sample(state, target, "before_hit")
      doTargetCombatHealth(0, target, COMBAT_ENERGYDAMAGE, -100, -100, CONST_ME_NONE)
      sample(state, target, "after_hit")
    end, 1050, id, s)
  else
    sample(s, p)
  end
  if s.first and now - s.first >= 15000 then
    sample(s, p, "done")
    tell(p, "POTQA done")
    return
  elseif s.armed and not s.first and now - s.armed > 6000 then
    sample(s, p, "no_health_potion")
    tell(p, "POTQA fail potion")
    return
  end
  addEvent(poll, 20, id, s)
end

local trigger = TalkAction("!qapotions")
function trigger.onSay(p, _, name)
  if not p:getName():match("^Tester %a+$") or p:getStorageValue(7102900) ~= 1 then return false end
  local ward = name == "ward_stock" or name == "ward_everfull"
  local ever = name == "ward_everfull" or name == "soul_everfull"
  if not (ward or name == "soul_stock" or name == "soul_everfull") then return false end
  local delay = configManager.getNumber(configKeys.POTION_CHANNEL_DELAY)
  assert(delay == 1000 and configManager.getBoolean(configKeys.COOLDOWN_CHANNELS), "wrong QA potion channel")
  if not built then
    for dy = -6, 6 do
      for dx = -9, 9 do
        local at = Position(pos.x + dx, pos.y + dy, pos.z)
        assert(not Tile(at), "QA field overlaps map")
        Game.createTile(at, true)
        assert(Game.createItem(4526, 1, at))
      end
    end
    built = true
  end
  p:teleportTo(pos)
  p:setVocation(ward and 1 or 23)
  local targetExperience = math.floor(50 * (80 ^ 3 - 6 * 80 ^ 2 + 17 * 80 - 12) / 3)
  if p:getExperience() > targetExperience then p:removeExperience(p:getExperience() - targetExperience, false) end
  p:learnSpell("Ward of the Mind")
  for _, kind in ipairs({CONDITIONID_DEFAULT, CONDITIONID_COMBAT}) do
    p:removeCondition(CONDITION_MANASHIELD, kind, 0, true)
    p:removeCondition(CONDITION_MANASHIELD, kind, 71006, true)
    p:removeCondition(CONDITION_REGENERATION, kind, 72006, true)
    p:removeCondition(CONDITION_REGENERATION, kind, 0, true)
    p:removeCondition(CONDITION_SPELLCOOLDOWN, kind, 44, true)
    p:removeCondition(CONDITION_SPELLCOOLDOWN, kind, 234, true)
  end
  p:setMaxHealth(1000)
  p:setMaxMana(1000)
  p:addHealth("healing", 390 - p:getHealth())
  p:addMana(1000 - p:getMana())
  if not p:getSlotItem(CONST_SLOT_BACKPACK) then p:addItem(1988, 1) end
  local hp, mp = ever and 32085 or 7588, ever and 32086 or 7589
  assert(p:addItem(hp, ever and 1 or 10))
  assert(p:addItem(mp, ever and 1 or 10))
  assert(p:addItem(2273, 10))
  local s = {name = name, ready = os.mtime()}
  cases[p:getId()] = s
  sample(s, p, "ready_delay_" .. delay)
  tell(p, ("POTQA ready %d %d %d"):format(ItemType(hp):getClientId(), ItemType(mp):getClientId(), ItemType(2273):getClientId()))
  addEvent(poll, 20, p:getId(), s)
  return false
end
trigger:separator(" ")
trigger:register()
