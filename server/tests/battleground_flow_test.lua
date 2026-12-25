-- Run from the server/ folder: luajit tests/battleground_flow_test.lua (mocked engine; CI runs it with LuaJIT and Lua 5.3)
-- The runtime of the battleground (battleground.lua with arena_season.lua): queue refusals, a party and solos forming a
-- 5v5 after the fill time, the runtime map, the preparation (no damage, kept in the base), a capture and the score,
-- the death catch, the graveyard and the respawn wave, the enemy base wards, level normalisation, an AFK deserter,
-- the end (season rating, honor, weekly first win, leaderboard, summary), the release, the vendor, a logout deserter
-- and a staff stop.
if not (ChaosTimezone and ChaosTimezone.date) then -- the game clock on Brasilia time (O439)
	dofile("data/scripts/chaos/timezone_core.lua")
end

local n = 0
setmetatable(_G, {__index = function(t, k)
  if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
end})
local unpack = table.unpack or unpack

local fails, count = 0, 0
local function check(cond, name)
  count = count + 1
  if not cond then fails = fails + 1; print("FAIL: " .. name) end
end
local function eq(a, b, name) check(a == b, name .. " (got " .. tostring(a) .. ", want " .. tostring(b) .. ")") end

-- ---------------------------------------------------------------- engine mock
local events, globals, talks = {}, {}, {}
function CreatureEvent(name) local o = {name = name}; function o:type() end; function o:register() events[name] = o end; return o end
function GlobalEvent(name) local o = {}; function o:interval() end; function o:register() globals[name] = o end; return o end
function TalkAction(w) local o = {}; function o:separator() end; function o:register() talks[w] = o end; return o end
local callbacks = {}
EventCallback = setmetatable({register = function() end}, {__newindex = function(_, k, v) callbacks[k] = v end})

local queue, clock = {}, 0
function addEvent(fn, delay, ...) queue[#queue + 1] = {fn = fn, args = {...}, due = clock + delay}; return #queue end
local realTime = os.time
local base = ChaosTimezone.time({year = 2026, month = 10, day = 14, hour = 10, min = 0, sec = 0})
os.time = function(t) if t then return realTime(t) end return base + math.floor(clock / 1000) end
local function advance(ms)
  local limit = clock + ms
  local nextTick = (math.floor(clock / 1000) + 1) * 1000
  while true do
    local best
    for i, e in ipairs(queue) do if e.due <= limit and (not best or e.due < queue[best].due) then best = i end end
    local due = best and queue[best].due or math.huge
    if nextTick <= limit and nextTick <= due then
      clock = nextTick; nextTick = nextTick + 1000
      globals.ChaosBgTick.onThink(1000)
    elseif best then
      local e = table.remove(queue, best); clock = e.due; e.fn(unpack(e.args))
    else
      break
    end
  end
  clock = limit
end

json = {encode = function(t) return t end, decode = function(t) return t end}
local function key(p) return p.x .. "," .. p.y .. "," .. p.z end
Position = function(x, y, z) return {x = x, y = y, z = z, sendMagicEffect = function() end} end

local tiles, created = {}, 0
local function newTile(pos)
  local t = {pos = pos, items = {}, pz = false}
  function t:hasFlag(f) return f == TILESTATE_PROTECTIONZONE and self.pz end
  function t:getGround() return self.items[1] end
  function t:getItemById(id) for _, it in ipairs(self.items) do if it.id == id then return it end end end
  function t:getItems() local l = {}; for i = 2, #self.items do l[#l + 1] = self.items[i] end; return l end
  function t:getCreatures() return {} end
  tiles[key(pos)] = t
  return t
end
function Tile(pos) return tiles[key(pos)] end
local storages = {}
Game = {
  createTile = function(pos) created = created + 1; return tiles[key(pos)] or newTile(pos) end,
  createItem = function(id, c, pos)
    local t = tiles[key(pos)]
    local it = {id = id}
    function it:getId() return self.id end
    function it:remove() for i, x in ipairs(t.items) do if x == self then table.remove(t.items, i) break end end end
    t.items[#t.items + 1] = it
    return it
  end,
  getStorageValue = function(k) return storages[k] or -1 end,
  setStorageValue = function(k, v) storages[k] = v end,
  broadcastMessage = function() end
}
function ItemType(id) return {getName = function() return "item " .. id end, getClientId = function() return id end} end

local queries = {}
db = {query = function(q) queries[#queries + 1] = q; return true end, escapeString = function(s) return "'" .. tostring(s) .. "'" end,
  lastInsertId = function() return 77 end, storeQuery = function() return nil end, asyncQuery = function() end}
result = {}

local players, byName = {}, {}
local nextId = 1000
local function newPlayer(name, level, voc, maxHealth)
  nextId = nextId + 1
  local p = {id = nextId, guid = nextId - 1000, name = name, level = level, ip = nextId, voc = voc or 5,
    pos = {x = 100 + nextId % 50, y = 100, z = 7}, health = maxHealth or 3000, maxHealth = maxHealth or 3000, mana = 100,
    maxMana = 100, events = {}, st = {}, msgs = {}, sends = {}, skull = 0, infight = false, secure = false, items = {}}
  newTile(p.pos).pz = true
  function p:getId() return self.id end
  function p:getGuid() return self.guid end
  function p:getName() return self.name end
  function p:getLevel() return self.level end
  function p:getIp() return self.ip end
  function p:getAccountId() return self.guid + 500 end
  function p:getVocation() local v = self.voc; return {getId = function() return v end, getName = function() return "voc" .. v end} end
  function p:getGroup() return {getId = function() return self.staff and 6 or 1 end, getAccess = function() return self.staff or false end} end
  function p:getParty() return self.party end
  function p:getPosition() return Position(self.pos.x, self.pos.y, self.pos.z) end
  function p:teleportTo(pos) self.pos = {x = pos.x, y = pos.y, z = pos.z} end
  function p:sendTextMessage(_, text) self.msgs[#self.msgs + 1] = text end
  function p:sendCancelMessage(text) self.msgs[#self.msgs + 1] = text end
  function p:getHealth() return self.health end
  function p:getMaxHealth() return self.maxHealth end
  function p:setHealth(h) self.health = math.min(h, self.maxHealth) end
  function p:addHealth(a) if type(a) == "number" then self.health = math.min(self.maxHealth, self.health + a) end end
  function p:getMana() return self.mana end
  function p:getMaxMana() return self.maxMana end
  function p:addMana(m) self.mana = math.min(self.maxMana, self.mana + m) end
  function p:registerEvent(e) self.events[e] = true end
  function p:unregisterEvent(e) self.events[e] = nil end
  function p:removeCondition(t) if t == CONDITION_INFIGHT then self.infight = false; self.skull = 0 end end
  function p:hasCondition(t) return t == CONDITION_INFIGHT and self.infight end
  function p:isPzLocked() return false end
  function p:getSkull() return self.skull end
  function p:setSkull(s) self.skull = s end
  function p:setTarget() end
  function p:hasSecureMode() return self.secure end
  function p:getStorageValue(k) return self.st[k] or -1 end
  function p:setStorageValue(k, v) self.st[k] = v end
  function p:getTown() return {getTemplePosition = function() return Position(1, 1, 7) end} end
  function p:isPlayer() return true end
  function p:getMaster() return nil end
  function p:getInbox() return nil end
  function p:getItemCount(id) return self.items[id] or 0 end
  function p:addItem(id, c) self.items[id] = (self.items[id] or 0) + c end
  function p:sendExtendedOpcode() end
  players[p.id] = p
  byName[name] = p
  return p
end
function Player(x) if type(x) == "string" then return byName[x] end return players[x] end
function Game.getPlayers() local l = {}; for _, p in pairs(players) do l[#l + 1] = p end; return l end
local function makeParty(leader, ...)
  local members = {...}
  local pt = {getLeader = function() return leader end, getMembers = function() return members end}
  leader.party = pt
  for _, m in ipairs(members) do m.party = pt end
end
local function lastSend(p, action)
  for i = #p.sends, 1, -1 do if p.sends[i].action == action then return p.sends[i].data end end
end

-- ---------------------------------------------------------------- load
-- the shipped launch is "open" (O463): the flow runs on an example launch; the open state of the season panel is checked below
local LAUNCH = dofile("data/scripts/chaos/launch_core.lua")
LAUNCH.override = {launch = "2031-03-14 18:00"}
dofile("data/scripts/chaos/chaos_constants.lua")
Chaos.sendChunked = function(p, op, payload) p.sends[#p.sends + 1] = payload; return true end
local cosmetics = {}
ChaosCosmetics = {owns = function(acc, k) return cosmetics[acc .. k] == true end,
  grant = function(acc, k) cosmetics[acc .. k] = true; return true end}
local records = {}
ChaosLeaderboard = {record = function(board, who, value, mode) records[#records + 1] = {board, who.name, value, mode} end}
dofile("data/scripts/chaos/arena_season.lua")
dofile("data/scripts/chaos/battleground.lua")
LAUNCH.override = nil
local B, K, cfg, PS = ChaosBattleground, ChaosBattlegroundCore, Chaos.battlegroundConfig, ChaosPvpSeason
eq(ChaosOpcodes.battleground, 200, "opcode registered")
local health, prepare = events.ChaosBgHealth, events.ChaosBgPrepareDeath
local function hit(target, attacker, dmg, typ)
  local p, _, s = health.onHealthChange(target, attacker, dmg, typ or COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE, ORIGIN_MELEE)
  if (typ or COMBAT_PHYSICALDAMAGE) == COMBAT_HEALING then
    target.health = math.min(target.maxHealth, target.health + p)
  else
    target.health = target.health - p - s
  end
  return p + s
end

-- ---------------------------------------------------------------- the queue
local tank = newPlayer("Aldo", 450, 8) -- Juggernaut: tank
local healer = newPlayer("Bea", 470, 10) -- Illusionist: healer
local dps1 = newPlayer("Cato", 460, 5)
makeParty(tank, healer, dps1)
local low = newPlayer("Low", 80, 5)
check(not B.join(low, "dps"), "below level 100 refused")
check(low.msgs[#low.msgs]:find("level 100") ~= nil, "level message")
check(not B.join(healer, "healer"), "a party member cannot queue the party")
tiles[key(dps1.pos)].pz = false
check(not B.join(tank, "tank"), "a member outside a protection zone stops the party")
tiles[key(dps1.pos)].pz = true
local hi = newPlayer("High", 900, 5)
makeParty(tank, healer, hi)
check(not B.join(tank, "tank"), "a member of another level bracket stops the party")
check(tank.msgs[#tank.msgs]:find("bracket") ~= nil, "bracket message")
makeParty(tank, healer, dps1)
check(B.join(tank, "tank"), "the party of three queues")
check(B.isQueued(healer) and B.isQueued(dps1), "the whole party is queued")
eq(B.queued[healer:getId()].members[2].role, "healer", "the Illusionist queues as its main role, healer")
ChaosArena = {isQueued = function(p) return p.name == "Ari" end, isInside = function() return false end}
local ari = newPlayer("Ari", 450, 5)
check(not B.join(ari, "dps"), "refused while in the arena queue")
ChaosArena = nil
local solos = {}
local roles = {13, 19, 5, 5, 3, 3, 11} -- Samurai (tank), Iron Sage (healer), DPS
for i, v in ipairs(roles) do
  solos[i] = newPlayer("Solo" .. i, i == 7 and 300 or 430 + i * 10, v)
  check(B.join(solos[i], nil), "solo " .. i .. " queues")
end
eq(B.queued[solos[1]:getId()].members[1].role, "tank", "a Samurai's main role: tank")
local st = B.stateOf(solos[3])
check(st.queue and st.queue.players == 10 and st.queue.est >= 1, "state: queued, 10 in the group, an estimate")
eq(st.bracket.key, "b2", "bracket b2")
check(st.season and st.season.brackets.bg and st.season.brackets.bg.placementLeft == 5, "season view: 5 placement matches")
check(type(st.season.endsIn) == "number", "set: the season panel counts down to the end")
do -- the launch is open: no epoch, season 1, no end to count down to
  local epoch = cfg.season.epoch
  cfg.season.epoch = nil
  local open = B.stateOf(solos[3])
  eq(open.season.id, 1, "open: season 1")
  eq(open.season.endsIn, nil, "open: no end, no countdown")
  check(open.season.brackets.bg and open.season.brackets.bg.placementLeft == 5, "open: the ratings still work")
  cfg.season.epoch = epoch
end
eq(#st.vendor, #cfg.vendor, "the vendor offers")
check(B.isBusy(solos[1]), "busy for the arena")

-- 10 players: 5v5 only after the fill time
advance(10000)
eq(next(B.matches), nil, "no 5v5 before the fill time")
advance((cfg.fillSeconds - 9) * 1000)
local m = B.matchOf[tank:getId()]
check(m ~= nil, "match started")
eq(m and m.size, 5, "5v5")
eq(#B.queue, 0, "queue empty")
check(created > 1000, "the map was built (" .. created .. " tiles)")
local L = K.layout(cfg, m.slot)
-- the walls: darkstone pieces from their neighbours, never the cave rock piece 5648
do
  local pieces, bad, n = ChaosArenaLook.wallIds(cfg.ids.wall), 0, 0
  for _, t in ipairs(K.footprint(cfg, L)) do
    if t.wall then
      n = n + 1
      local tile, ok = Tile({x = t.x, y = t.y, z = t.z}), false
      for _, it in ipairs(tile and tile.items or {}) do
        if pieces[it.id] then ok = true end
        if it.id == 5648 then ok = false; break end
      end
      if not ok then bad = bad + 1 end
    end
  end
  check(n > 0 and bad == 0, "every wall tile carries its darkstone piece (" .. bad .. " bad)")
end
-- O276: the field wears the shared arena look (arenalook_core.lua), the same for both teams
do
  local AL = ChaosArenaLook
  local room = AL.rooms["battleground" .. m.slot]
  check(room ~= nil and room.look.covers > 0 and room.look.lights > 0, "look: the field has cover and lights")
  local inField = {}
  local spec = K.lookSpec(cfg, L)
  for _, t in ipairs(spec.tiles) do inField[t.x .. "," .. t.y] = true end
  local plain = {}
  for _, t in ipairs(spec.plain) do plain[t.x .. "," .. t.y] = true end
  local solid = {}
  for k in pairs(room.look.blocked) do
    local x, y = k:match("(-?%d+),(-?%d+)")
    x, y = tonumber(x) + room.ox, tonumber(y) + room.oy
    solid[x .. "," .. y] = true
    check(inField[x .. "," .. y], "look: cover stands on the field, never on a wall or in a graveyard")
    check(not plain[x .. "," .. y], "look: nothing solid on a base or a capture circle")
    check(room.look.blocked[AL.key(L.x1 + L.x2 - x - room.ox, L.y1 + L.y2 - y - room.oy)], "look: cover is the same for both teams")
  end
  for _, t in ipairs(K.footprint(cfg, L)) do
    local tile = Tile({x = t.x, y = t.y, z = t.z})
    check(tile and tile:getGround(), "look: every tile has a ground")
    if t.wall or K.graveOf(L, t) then
      check(#tile:getItems() <= 1, "look: a wall or a graveyard tile carries no look piece")
    end
  end
  for team = 1, 2 do
    for _, sp in ipairs(L.spawns[team]) do check(not solid[sp.x .. "," .. sp.y], "look: a spawn tile is free") end
    for _, gs in ipairs(L.graveSpots[team]) do check(not solid[gs.x .. "," .. gs.y], "look: a grave spot is free") end
  end
  for _, b in ipairs(L.braziers) do
    for dx = -cfg.capture.radius, cfg.capture.radius do
      for dy = -cfg.capture.radius, cfg.capture.radius do
        check(not solid[(b.x + dx) .. "," .. (b.y + dy)] or (dx == 0 and dy == 0), "look: the capture circle is open")
      end
    end
  end
  local floorSet = {}
  for _, t in ipairs(spec.tiles) do floorSet[AL.key(t.x, t.y)] = t end
  local blockedAbs = {}
  for k in pairs(solid) do blockedAbs[k] = true end
  for _, p in ipairs(L.pillars) do blockedAbs[AL.key(p.x, p.y)] = true end
  local reach = AL.reachable(floorSet, blockedAbs, L.spawns[1][1])
  check(reach[AL.key(L.spawns[2][1].x, L.spawns[2][1].y)], "look: team 2's spawn is reachable from team 1's")
  for _, b in ipairs(L.braziers) do
    check(reach[AL.key(b.x, b.y)], "look: a well is reachable")
  end
end
eq(m.players[healer:getId()].team, m.players[tank:getId()].team, "the party plays together")
local tanks, heals = {0, 0}, {0, 0}
for _, cid in ipairs(m.order) do
  local e = m.players[cid]
  if e.role == "tank" then tanks[e.team] = tanks[e.team] + 1 end
  if e.role == "healer" then heals[e.team] = heals[e.team] + 1 end
  eq(K.baseOf(L, Player(cid).pos), e.team, "in the own base: " .. e.name)
end
eq(tanks[1], 1, "a tank in team 1"); eq(tanks[2], 1, "a tank in team 2")
eq(heals[1], 1, "a healer in team 1"); eq(heals[2], 1, "a healer in team 2")
check(lastSend(tank, "start") and lastSend(tank, "hud"), "start and HUD sent")
check(tank.events.ChaosBgHealth and tank.st[cfg.storage.inside] == 1, "events on, crash marker set")
local function teamOf(p) return m.players[p:getId()].team end
local mine, theirs = {}, {}
for _, cid in ipairs(m.order) do
  local p = Player(cid)
  if teamOf(p) == teamOf(tank) then mine[#mine + 1] = p else theirs[#theirs + 1] = p end
end
local enemy = theirs[1]

-- preparation: no damage, nobody leaves the base
eq(hit(enemy, tank, 300), 0, "no damage in the preparation")
eq(callbacks.onTargetCombat(tank, enemy), RETURNVALUE_YOUMAYNOTATTACKTHISPLAYER, "no attack in the preparation")
tank.pos = {x = L.center.x, y = L.center.y, z = L.z}
advance(1000)
eq(K.baseOf(L, tank.pos), teamOf(tank), "walked out in the preparation: back in the base")
advance(cfg.prepSeconds * 1000)
eq(m.phase, "fight", "the wells are open")
eq(callbacks.onTargetCombat(tank, enemy), RETURNVALUE_NOERROR, "attack allowed")
eq(callbacks.onTargetCombat(tank, healer), RETURNVALUE_YOUMAYNOTATTACKTHISPLAYER, "no team attack")

-- normalisation: the level 300 solo hits harder, a 470 softer, against the 450 reference
local s7 = solos[7]
local victim = teamOf(s7) == teamOf(tank) and enemy or tank
local before = victim.health
local dealt = hit(victim, s7, 300)
check(dealt > 300, "a level-300 hit is scaled up (" .. dealt .. ")")
victim.health = before
local strong = teamOf(healer) == teamOf(victim) and theirs[2] or healer
if strong.level > victim.level then
  check(hit(victim, strong, 300) < 300 + 1, "a higher level's hit is not scaled up")
  victim.health = victim.maxHealth
end

-- the mana shield (README "Magic Shield"): the level factor reaches the part the mana takes, once
do
  dofile("data/scripts/chaos/manashield.lua")
  local engineHit = dofile("tests/lib/engine_hit.lua")
  local list = {events.ChaosManaShieldMana, health, events.ChaosBgMana}
  local plain = engineHit(list, victim, s7, 300)
  eq(plain, dealt, "no shield: the scaled hit")
  for _, mana in ipairs({0, 1, 100, 5000}) do
    local total, fromMana = engineHit(list, victim, s7, 300, mana)
    eq(total, plain, "mana " .. mana .. ": the same hit, mana and health together")
    eq(fromMana, math.min(mana, plain), "mana " .. mana .. ": the mana part")
  end
  local mate = teamOf(s7) == teamOf(tank) and healer or theirs[1]
  if mate ~= s7 and teamOf(mate) == teamOf(s7) then
    eq(engineHit(list, mate, s7, 300, 5000), 0, "a team mate's hit takes no mana")
  end
  eq(engineHit(list, newPlayer("Bystander", 450, 5), s7, 300, 100), 300, "outside a match: as it is")
  eq(ChaosManaShield.lastError, nil, "no provider fails")
end

-- capture: the near well of team 1 (west); one player stands in it 8 s
local t1 = teamOf(tank) == 1 and tank or enemy
local w = L.braziers[1]
for _, p in ipairs({tank, enemy}) do p.pos = {x = L.spawns[teamOf(p)][1].x, y = L.spawns[teamOf(p)][1].y, z = L.z} end
t1.pos = {x = w.x + 1, y = w.y, z = w.z}
advance(8000)
eq(m.braziers[1].owner, 1, "team 1 holds the West Well")
eq(m.players[t1:getId()].captures, 1, "capture credited")
local sc = m.score[1]
advance(4000)
check(m.score[1] >= sc + 2 * cfg.perTick[1] - cfg.perTick[1], "score ticks for a held well (" .. sc .. " -> " .. m.score[1] .. ")")
check(lastSend(t1, "hud").braziers[1].owner == 1, "HUD shows the owner")
check(#lastSend(t1, "board").rows == 10, "scoreboard has every player")

-- the death catch, the graveyard, the wave
local foe = theirs[3]
foe.pos = {x = L.center.x, y = L.center.y + 3, z = L.z}
local score2 = m.score[teamOf(tank)]
local d2 = hit(foe, tank, 999999)
eq(foe.health, 1, "the lethal hit leaves 1 health")
check(m.players[foe:getId()].down, "downed")
eq(m.players[tank:getId()].kills, 1, "kill credited")
eq(m.score[teamOf(tank)], score2 + cfg.killPoints, "kill points to the team")
advance(100)
eq(K.graveOf(L, foe.pos), teamOf(foe), "in the own graveyard")
eq(hit(foe, tank, 100), 0, "the downed cannot be hit")
eq(hit(tank, foe, 100), 0, "the downed cannot hit")
eq(prepare.onPrepareDeath(theirs[4], tank), false, "the safety net cancels a death")
check(m.players[theirs[4]:getId()].down, "and downs the player")
advance(900)
check(not m.players[foe:getId()].down or lastSend(foe, "hud").respawn ~= nil, "the HUD shows the respawn wave")
advance(cfg.waveSeconds * 1000)
check(not m.players[foe:getId()].down, "back with the wave")
eq(K.baseOf(L, foe.pos), teamOf(foe), "at the base")
eq(foe.health, foe.maxHealth, "healed at the wave")

-- the enemy base wards
tank.pos = {x = L.spawns[teamOf(foe)][1].x, y = L.spawns[teamOf(foe)][1].y, z = L.z}
advance(1000)
eq(K.baseOf(L, tank.pos), teamOf(tank), "thrown back from the enemy base")

-- healing between team mates is scaled too and counted
tank.health = 1000
local healed = hit(tank, healer, 500, COMBAT_HEALING)
check(healed > 0 and m.players[healer:getId()].healing > 0, "healing counted")
eq(hit(tank, newPlayer("Outsider", 450, 5), 500, COMBAT_HEALING), 0, "no healing from outside the match")

-- AFK: one of the other team stands still: warned, then removed as a deserter
local idle = theirs[5]
idle.pos = {x = L.spawns[teamOf(idle)][2].x, y = L.spawns[teamOf(idle)][2].y, z = L.z}
for _, p in ipairs(Game.getPlayers()) do if p ~= idle and m.players[p:getId()] then p.pos.x = p.pos.x end end
local keepMoving
keepMoving = function()
  for _, cid in ipairs(m.order) do
    local p = Player(cid)
    if p ~= idle and B.matchOf[cid] == m and not m.players[cid].down then
      local sp = L.spawns[teamOf(p)][math.floor(clock / 1000) % 2 + 1]
      p.pos = {x = sp.x, y = sp.y, z = sp.z}
    end
  end
end
for i = 1, cfg.afkKickSeconds + 2 do keepMoving(); advance(1000) end
check(m.players[idle:getId()].gone, "the idle player was removed")
check(idle.msgs[#idle.msgs - 1]:find("Deserter") ~= nil or idle.msgs[#idle.msgs]:find("Deserter") ~= nil, "deserter message")
check(not B.matchOf[idle:getId()], "out of the match")
eq(idle.st[cfg.storage.inside], 0, "crash marker cleared")
check(not B.join(idle, nil), "the deserter cannot queue")
check(idle.msgs[#idle.msgs]:find("Deserter") ~= nil, "deserter refusal")
check(not m.players[tank:getId()].gone, "the active ones stay")

-- the end: team 1 at 997, still holding the West Well (4 a tick)
m.score[1], m.score[2] = 997, 400
advance(2000)
eq(m.phase, "done", "1000 reached")
eq(m.winner, 1, "team 1 wins")
local w1 = teamOf(tank) == 1 and tank or enemy
local l1 = teamOf(tank) == 1 and enemy or tank
local e1 = lastSend(w1, "end")
eq(e1.result, "win", "winner told")
check(e1.honor >= cfg.honor.win + cfg.honor.weeklyFirstWin, "win honor + the weekly first win (" .. e1.honor .. ")")
check(e1.firstWin, "first win of the week")
check(e1.season and e1.season.after > e1.season.before, "season rating up")
eq(e1.season.placementLeft, 4, "4 placement matches left")
eq(#e1.rows, 10, "the summary has every player")
eq(lastSend(l1, "end").result, "loss", "loser told")
check(lastSend(l1, "end").honor == cfg.honor.loss + math.min(cfg.honor.killCap, cfg.honor.perKill * (m.players[l1:getId()].kills + m.players[l1:getId()].assists)) + math.min(cfg.honor.captureCap, cfg.honor.perCapture * m.players[l1:getId()].captures), "loss honor")
eq(w1.items[29857], 1, "first win of the week: an Orb of Fate")
eq(B.rowOf(idle:getGuid()).losses, 1, "the deserter got a loss")
eq(B.rowOf(idle:getGuid()).honor, 0, "and no honor")
local idleRow = PS.rowOf(idle:getGuid(), "bg")
check(idleRow.matches == 1 and idleRow.rating < cfg.season.start, "the deserter's season rating went down")
local wins = 0
for _, r in ipairs(records) do if r[1] == "battleground" then wins = wins + 1 end end
eq(wins, 5, "the weekly board counts the five winners")
local savedRatings = 0
for _, q in ipairs(queries) do if q:find("chaos_pvp_ratings") and q:find("INSERT") then savedRatings = savedRatings + 1 end end
eq(savedRatings, 10, "ten season rows saved")
advance(cfg.endDelaySeconds * 1000)
eq(B.matchOf[tank:getId()], nil, "released")
eq(tank.pos.x, 100 + tank.id % 50, "back where the match started")
check(not tank.events.ChaosBgHealth, "events off")
eq(tank.st[cfg.storage.inside], 0, "crash marker cleared")
eq(B.matches[m.slot], nil, "slot free")

-- the vendor
local row = B.rowOf(w1:getGuid())
local honor = row.honor
B.buy(w1, "ghp")
eq(w1.items[7591], 50, "50 great health potions")
eq(row.honor, honor - 60, "60 honor paid")
row.honor = 5000
B.buy(w1, "c_kill")
check(cosmetics[w1:getAccountId() .. "kill_honorbrand"], "the kill effect unlocked for the account")
eq(row.honor, 2000, "3000 honor paid")
check(not B.buy(w1, "c_kill"), "not sold twice")
check(not B.buy(w1, "c_chat"), "not enough honor (2500)")
eq(row.honor, 2000, "nothing paid for a refused offer")
-- O871 phase 4: merged, the vendor charges Conquest Tokens (cost / 20) and Honor is paid as tokens
do
  local KEY = "honor"
  local bal, grants, closed, capLeft = {}, {}, {}, 150
  ChaosCurrencyMerge = {on = function(k) return k == KEY end, rate = function() return 0.05 end,
    convert = function(_, n, up) return up and math.ceil(n * 0.05 - 0.000001) or math.floor(n * 0.05 + 0.000001) end,
    price = function(_, c) return math.ceil(c * 0.05 - 0.000001) end,
    close = function(k, g) closed[#closed + 1] = k .. ":" .. g; return true end}
  ChaosConquest = {balance = function(p) return bal[p:getGuid()] or 0 end,
    grant = function(p, src, n) local g = math.max(0, math.min(n, capLeft)); capLeft = capLeft - g
      bal[p:getGuid()] = (bal[p:getGuid()] or 0) + g; grants[#grants + 1] = {src, g}; return g end,
    spend = function(p, n) local b = bal[p:getGuid()] or 0; if b < n then return false end; bal[p:getGuid()] = b - n; return true end,
    grantGuid = function(guid, n, src) bal[guid] = (bal[guid] or 0) + n; grants[#grants + 1] = {src, n}; return n end}
  bal[w1:getGuid()] = 200
  check(B.buy(w1, "c_chat"), "merged: the 2500 Honor cosmetic for 125 tokens")
  eq(bal[w1:getGuid()], 75, "merged: 125 tokens paid")
  eq(row.honor, 2000, "merged: the honor balance is not touched")
  check(not B.buy(w1, "c_chat"), "merged: not sold twice")
  eq(bal[w1:getGuid()], 75, "merged: nothing paid for a refused offer")
  local before = #grants
  B.addHonor(w1:getGuid(), 1500, true)
  eq(grants[before + 1] and grants[before + 1][2], 75, "merged: the season's 1500 honor pays 75 tokens")
  eq(row.honor, 2000, "merged: no honor balance grows")
  ChaosCurrencyMerge, ChaosConquest = nil, nil
end

-- a logout in a match is a desertion; a staff stop is not rated
for _, p in ipairs(players) do end
local list2 = {}
for i = 1, 10 do list2[i] = newPlayer("Late" .. i, 450, i % 3 == 0 and 8 or 5); check(B.join(list2[i], nil), "late " .. i .. " queues") end
advance((cfg.fillSeconds + cfg.matchmakeSeconds) * 1000)
local m2 = B.matchOf[list2[1]:getId()]
check(m2 ~= nil, "second match")
advance((cfg.prepSeconds + 1) * 1000)
events.ChaosBgLogout.onLogout(list2[2])
check(list2[2].msgs[#list2[2].msgs]:find("Deserter") ~= nil, "a logout in a match: deserter")
local saved = false
for _, q in ipairs(queries) do
  if q:find("chaos_pvp_players") and q:find("%(" .. list2[2]:getGuid() .. ", ") and q:find("'%d+'") then saved = true end
end
check(saved, "the desertion is saved with its log")
check(m2.players[list2[2]:getId()].gone, "gone from the match")
eq(B.stopAll(), 1, "staff stop")
eq(lastSend(list2[1], "end").rated, false, "not rated")
eq(B.rowOf(list2[1]:getGuid()).matches, 0, "no record change")
advance(cfg.endDelaySeconds * 1000)
eq(next(B.matches), nil, "all slots free")

-- a crash during a match: the next login goes back to where it started
local c = newPlayer("Crash", 450, 5)
local home = {x = c.pos.x, y = c.pos.y, z = c.pos.z}
c.st[cfg.storage.inside], c.st[cfg.storage.retX], c.st[cfg.storage.retY], c.st[cfg.storage.retZ] = 1, home.x, home.y, home.z
c.pos = {x = L.center.x, y = L.center.y, z = L.z}
events.ChaosBgLogin.onLogin(c)
eq(c.pos.x, home.x, "crash: back to the start position")
eq(c.st[cfg.storage.inside], 0, "crash marker cleared")

-- ---------------------------------------------------------------- the season glue (arena_season.lua)
local realSelect = Chaos.select
local sid, sStart = PS.current()
-- a character with a 2v2 row of the last season (2300, idle since its middle) and a battleground row of this season
Chaos.select = function(q, cols)
  if q:find("FROM `chaos_pvp_ratings` WHERE `player_id` = 4242") then
    return {{season = sid, bracket = "bg", rating = 1620, rd = 120, matches = 7, wins = 5, losses = 2, draws = 0, peak = 1650, last_match = sStart + 10},
      {season = sid - 1, bracket = "2v2", rating = 2300, rd = 75, matches = 30, wins = 25, losses = 5, draws = 0, peak = 2300,
        last_match = sStart - 28 * 86400}}
  end
  return {}
end
local rows = PS.load(4242, true)
eq(rows.bg.rating, 1620, "this season's row is read as it is")
-- 2300 idle 28 days at the season's end: 2 weeks past the grace = 2240, soft reset: 1500 + 740 / 2 = 1870
eq(rows["2v2"].rating, 1870, "the last season's row: decayed, then softly reset")
eq(rows["2v2"].matches, 0, "placement again")
check(rows["2v2"].rd >= cfg.season.rdReset, "rd back up")
eq(rows["1v1"].rating, cfg.season.start, "a bracket never played starts fresh")
eq(PS.viewOf(4242).bg.tierName, "Kindled", "1620 is Kindled")
-- the season's end: two characters, one placed Infernal (2v2), one not placed; staff skipped
local inserted, granted, tierSet = {}, {}, {}
ChaosCosmetics.grant = function(acc, k) granted[#granted + 1] = acc .. ":" .. k; cosmetics[acc .. k] = true; return true end
ChaosAchievements = {set = function(who, k, v) tierSet[who] = v end}
Chaos.select = function(q)
  if q:find("JOIN `players`") then
    return {{player_id = 7001, bracket = "2v2", rating = 2050, rd = 80, matches = 20, last_match = sStart - 5 * 86400, account_id = 900, group_id = 1},
      {player_id = 7001, bracket = "bg", rating = 1700, rd = 80, matches = 12, last_match = sStart - 86400, account_id = 900, group_id = 1},
      {player_id = 7002, bracket = "1v1", rating = 2400, rd = 80, matches = 3, last_match = sStart - 86400, account_id = 901, group_id = 1},
      {player_id = 7003, bracket = "1v1", rating = 2400, rd = 80, matches = 30, last_match = sStart - 86400, account_id = 902, group_id = 6}}
  end
  return {}
end
local nq = #queries
eq(PS.processSeason(sid - 1), 1, "one character rewarded")
for i = nq + 1, #queries do if queries[i]:find("chaos_pvp_season_rewards") then inserted[#inserted + 1] = queries[i] end end
eq(#inserted, 1, "one reward row")
check(inserted[1]:find("'Infernal %(S" .. (sid - 1) .. "%)'") ~= nil, "the Infernal title of that season")
check(inserted[1]:find("'gold'") ~= nil, "with the gold frame")
eq(#granted, 2, "two cosmetics for Infernal")
eq(granted[1], "900:loot_blazing", "Blazing labels to the account")
eq(tierSet[7001], 5, "achievement stat pvp_season_tier 5")
eq(B.rowOf(7001).honor, cfg.season.tiers[5].honor, "season honor")
Chaos.select = realSelect
ChaosAchievements = nil

-- O652: a tester's result never enters a season board, and a tester takes no season reward
do
  Chaos.testerGuids[7777] = "Tester Zed"
  local before = #queries
  local res = PS.record("1v1", {{{guid = 7777, name = "Tester Zed"}}, {{guid = 7778, name = "Tester Yan"}}}, 1)
  check(type(res) == "table" and next(res) == nil, "O652: a match with a tester gives no season result")
  local wrote = false
  for i = before + 1, #queries do if queries[i]:find("chaos_pvp_ratings", 1, true) then wrote = true end end
  check(not wrote, "O652: no season rating row is written for a tester")
  local mixed = PS.record("1v1", {{{guid = 7777, name = "Tester Zed"}}, {{guid = 4243, name = "Ana"}}}, 1)
  check(next(mixed) == nil, "O652: a tester and a player in one match (never made) is no result either")
  Chaos.select = function(q)
    if q:find("JOIN `players`") then
      return {{player_id = 7777, bracket = "1v1", rating = 2600, rd = 80, matches = 40, last_match = sStart - 86400, account_id = 950, group_id = 1}}
    end
    return {}
  end
  eq(PS.processSeason(sid - 1), 0, "O652: a tester row gets no season reward")
  Chaos.select = realSelect
  check(PS.listedTesters ~= nil, "O652: the probe of the bots asks the season for listed testers")
  Chaos.testerGuids[7777] = nil
end

-- ---------------------------------------------------------------- instance limits (instance_limits.lua)
-- warnings before the match's end, the found teams are told once when every field is in use, the staff list and close
do
  dofile("data/scripts/chaos/instance_limits.lua")
  local function said(p, text) for _, t in ipairs(p.msgs) do if t:find(text, 1, true) then return true end end return false end
  local slots = cfg.grid.slots
  cfg.grid.slots = 1
  local g1, g2 = {}, {}
  for i = 1, 10 do g1[i] = newPlayer("First" .. i, 450, i % 3 == 0 and 8 or 5); check(B.join(g1[i], nil), "limits: first " .. i .. " queues") end
  advance((cfg.fillSeconds + cfg.matchmakeSeconds) * 1000)
  local mm = B.matchOf[g1[1]:getId()]
  check(mm ~= nil, "limits: a match")
  for i = 1, 10 do g2[i] = newPlayer("Second" .. i, 450, i % 3 == 0 and 8 or 5); check(B.join(g2[i], nil), "limits: second " .. i .. " queues") end
  advance((cfg.fillSeconds + cfg.matchmakeSeconds) * 1000)
  check(B.matchOf[g2[1]:getId()] == nil, "limits: no field for the second match")
  check(said(g2[1], "Battleground: All battlefields are busy. Try again in ~"), "limits: told the wait: " .. table.concat(g2[1].msgs, " | "))
  advance((cfg.prepSeconds + 1) * 1000)
  -- O652: the foe rule of the tester bots' targeting (testers.lua X.pvpFoe) and the probe (`!tester pvp`)
  do
    local me = mm.players[g1[1]:getId()]
    local foeP, mateP
    for i = 2, 10 do
      local e = mm.players[g1[i]:getId()]
      if e and e.team ~= me.team then foeP = g1[i] elseif e then mateP = g1[i] end
    end
    check(foeP and mateP and B.foe(g1[1], foeP) and not B.foe(g1[1], mateP), "O652: an enemy of the other team is a foe, a team mate is not")
    check(not B.foe(g1[1], g2[1]) and not B.foe(g2[1], g1[1]), "O652: one waiting in the queue is no foe")
    local pr = B.probe(g1[1])
    check(pr.inMatch and pr.phase == "fight" and #pr.braziers == 3 and #pr.foes >= 1 and pr.team == me.team, "O652: the probe: phase, braziers, foes, team")
    check(pr.braziers[1].x ~= nil and pr.braziers[1].owner ~= nil, "O652: a brazier has a place and an owner")
    local pq = B.probe(g2[1])
    check(pq.queued and not pq.inMatch and pq.queueMembers == 10 and pq.need == 2 * cfg.teamMin, "O652: the queue: members of the realm, the roster a match needs")
  end
  mm.endAt = os.time() + 61
  advance(1000)
  check(said(g1[1], "Battleground: 1 minute left"), "limits: the 1 minute warning")
  local found
  for _, r in ipairs(ChaosInstanceLimits.runs()) do if r.key == "battleground" then found = r end end
  check(found and found.id == mm.id and found.players == 10, "limits: listed")
  check(Chaos.instances.battleground.close(mm.id) and mm.phase == "done", "limits: a staff close stops the match")
  eq(lastSend(g1[1], "end").rated, false, "limits: not rated")
  advance(cfg.endDelaySeconds * 1000 + (cfg.matchmakeSeconds + 1) * 1000)
  check(B.matchOf[g2[1]:getId()] ~= nil, "limits: the waiting teams start when the field frees up")
  cfg.grid.slots = slots
  B.stopAll()
  advance(cfg.endDelaySeconds * 1000)
end

-- ---------------------------------------------------------------- O997: the queue count is the asker's own level bracket
-- live run 49016013793: 5 testers of level 500 (b2) and 5 of level 1000 (b4) queued; no match could start (a match is formed
-- per realm and bracket), yet the probe said 10 of the 10 a match needs
do
  local lo, hi = {}, {}
  for i = 1, 5 do
    lo[i] = newPlayer("Low" .. i, 500, i % 3 == 0 and 8 or 5); check(B.join(lo[i], nil), "O997: low " .. i .. " queues")
    hi[i] = newPlayer("High" .. i, 1000, i % 3 == 0 and 8 or 5); check(B.join(hi[i], nil), "O997: high " .. i .. " queues")
  end
  advance((cfg.fillSeconds + cfg.matchmakeSeconds + 5) * 1000)
  check(B.matchOf[lo[1]:getId()] == nil and B.matchOf[hi[1]:getId()] == nil, "O997: five a bracket form no match")
  local pl, ph = B.probe(lo[1]), B.probe(hi[1])
  eq(pl.queueMembers, 5, "O997: the low bot counts its own bracket only")
  eq(ph.queueMembers, 5, "O997: the high bot counts its own bracket only")
  eq(pl.realmMembers, 10, "O997: the realm count is kept apart")
  eq(pl.bracket, "b2", "O997: the bracket of level 500")
  eq(ph.bracket, "b4", "O997: the bracket of level 1000")
  local idle = newPlayer("Idle", 1000, 5)
  eq(B.probe(idle).queueMembers, 5, "O997: one not queued reads the group it would join")
  for i = 1, 5 do B.leaveQueue(lo[i], true); B.leaveQueue(hi[i], true) end
end

-- ---------------------------------------------------------------- the Frontier Field (O864): a queue that teams by war side
do
  local function said(p, text) for _, t in ipairs(p.msgs) do if t:find(text, 1, true) then return true end end return false end
  local warOn, fieldWins = false, {}
  ChaosRealmWar = {
    cfg = {minLevel = 1500, field = {minSize = 10, size = 10}, sides = {sky = {name = "Heaven"}, hell = {name = "Hell"}}},
    on = function() return warOn end,
    fieldSide = function(p)
      if not warOn then return nil, "off" end
      if p:getLevel() < 1500 then return nil, "level" end
      if not p.rwside then return nil, "side" end
      return p.rwside
    end,
    onFieldMatch = function(teams, winner) fieldWins[#fieldWins + 1] = {teams = teams, winner = winner} return 0 end
  }
  local sky, hell = {}, {}
  for i = 1, 10 do
    sky[i] = newPlayer("FieldS" .. i, 1600, i % 3 == 0 and 8 or 5); sky[i].rwside = "sky"
    hell[i] = newPlayer("FieldH" .. i, 1600, i % 3 == 0 and 8 or 5); hell[i].rwside = "hell"
  end
  -- off: the Field queue refuses, the ordinary queue is untouched
  check(not B.join(sky[1], nil, "field"), "Field: refused while the war is off")
  check(said(sky[1], "Battleground: the Realm War is not open."), "Field: told it is not open")
  eq(B.queued[sky[1]:getId()], nil, "Field: nothing queued while off")
  warOn = true
  -- a party with both sides is refused
  makeParty(sky[1], hell[1])
  check(not B.join(sky[1], nil, "field"), "Field: a party of two sides is refused")
  check(said(sky[1], "Battleground: a party of the Frontier Field fights for one side."), "Field: told why")
  sky[1].party, hell[1].party = nil, nil
  -- no side: refused with the level and side line
  local loner = newPlayer("FieldNone", 1600, 5)
  check(not B.join(loner, nil, "field"), "Field: no side, refused")
  check(said(loner, "Frontier Field is for characters of level 1500"), "Field: the level and side line")
  -- ten a side queue; nine of Hell are not enough
  for i = 1, 10 do check(B.join(sky[i], nil, "field"), "Field: Heaven " .. i .. " queues") end
  for i = 1, 9 do check(B.join(hell[i], nil, "field"), "Field: Hell " .. i .. " queues") end
  check(said(sky[1], "Frontier Field queue for Heaven"), "Field: the queue line names the side")
  eq(B.queued[sky[1]:getId()].side, "sky", "Field: the entry carries the side")
  check(B.queued[sky[1]:getId()].group:find(":field", 1, true) ~= nil, "Field: a queue group of its own")
  advance((cfg.fillSeconds + cfg.matchmakeSeconds) * 1000)
  eq(B.matchOf[sky[1]:getId()], nil, "Field: nine for Hell, no match")
  check(B.join(hell[10], nil, "field"), "Field: the tenth of Hell queues")
  advance((cfg.matchmakeSeconds + 1) * 1000)
  local fm = B.matchOf[sky[1]:getId()]
  check(fm ~= nil, "Field: ten a side start a match")
  if fm then
    eq(fm.field, true, "Field: the match is a Field match")
    eq(fm.size, 10, "Field: 10v10")
    local skyTeam = fm.players[sky[1]:getId()].team
    for i = 1, 10 do
      eq(fm.players[sky[i]:getId()].team, skyTeam, "Field: Heaven " .. i .. " on one team")
      check(fm.players[hell[i]:getId()].team ~= skyTeam, "Field: Hell " .. i .. " on the other")
    end
  end
  -- war turned off while queued: the entries wait, no match starts
  B.stopAll()
  advance(cfg.endDelaySeconds * 1000)
  warOn = false
  local late = {}
  for i = 1, 10 do
    late[#late + 1] = newPlayer("FieldLS" .. i, 1600, 5); late[#late].rwside = "sky"
    late[#late + 1] = newPlayer("FieldLH" .. i, 1600, 5); late[#late].rwside = "hell"
  end
  warOn = true
  for _, p in ipairs(late) do B.join(p, nil, "field") end
  warOn = false
  advance((cfg.fillSeconds + cfg.matchmakeSeconds) * 1000)
  eq(B.matchOf[late[1]:getId()], nil, "Field: no match while the war is off")
  for _, p in ipairs(late) do B.leaveQueue(p, true) end
  ChaosRealmWar = nil
end

print(string.format("battleground_flow_test: %d checks, %d failed", count, fails))
if fails > 0 then os.exit(1) end
