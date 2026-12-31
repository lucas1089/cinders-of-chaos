-- TEST ONLY: never ship this file. It is not under server/data, so install_all.py never copies it.
-- The helper of the tester bots (server/tools/testers.py; server/README.md "Tester bots"). chaos-ctl.sh testers start
-- copies it to data/scripts/zz_tester_helper.lua (and tester_helper_core.lua to zz_tester_helper_core.lua);
-- testers stop and cleanup remove both.
--
-- SAFETY: every action below runs ONLY for a character that has BOTH the tester storage 7102900 = 1 AND a name
-- "Tester Xxx" (ChaosTesterHelperCore.eligible). No other character is ever targeted, moved, given anything or read.
-- The helper never heals and never prevents a death: testers take real damage and really die.
--
-- What it does for a tester:
--   * targets: a tester without a target gets the nearest monster within 5 tiles as its target and faces it (the bots
--     do not parse the map); with chase on the bot walks to it
--   * supplies once (storage +1): a backpack, the plain weapon of its class kit (ChaosTestKit, no unique roll), stock
--     health and mana potions and some gold, so the potion and shop paths run
--   * its hunt spot: the first login position (storage +2/+3/+4, testers.py setup puts it on a hunt)
--   * "!tester town | depot | shop | hunt | info" (the bot says it): teleports to the temple, next to a depot locker,
--     next to an NPC of the town, back to the hunt spot; each answer is a text line
--     "[tester-helper] <kind> <json>" with the client ids and positions the bot needs (its own creature id, the potion
--     client ids, the locker, the NPC's name)
--   * "!tester spellquest <state | reset | set | kill | trial | leave | complete>": the line spell quests of the tester (the
--     checks of tools/tester_checks.py spell_quest; the staff command /spellquest is closed to testers)
--   * "!tester waystone <1-15> [loot]" and "!tester riftrun <layout | loot>": a waystone run of that tier on the device's own
--     functions, a real rift run opened as a player does; the facts the checks waystone_run, rift_layout and content_rewards
--     assert (both clean up: the map is put back, the rift closed); "!tester party" also reports the shared experience, "!tester party kill" adds a real shared kill and a solo kill; "!tester unique" wears a unique and
--     measures its passive on a real hit
--   * "!tester bag": tops the potions up (O1010: and the Everfull flasks of the model's tier the level may drink, as the login does; `full` when the backpack refused a stack) and reports the backpack (O584: it removes nothing; "bag wipe" is the last resort); "!tester shop Loot Buyer" goes to that trader; "!tester give item | orb KEY | gem | rune | charm | card" gives the crafting checks their items
--   * "!tester gold [to N]" (O658): the bank balance and the gold in the backpack; `to N` is the TEST ONLY top-up of the bank (3,000,000 a call, 16,000,000 a
--     bot) that the gear-up of tester_checks.py counts as a fallback when a bot cannot pay for its potions and basic pieces; "bag" also reports the potions held
--   * "!tester auction expire offer ID | order ID" (O815, v52, TEST ONLY, closed test mode): the bot's own active offer or buy order of the
--     testers' book (realm 900000001) expires now; the market's own sweep (market_config.lua sweepSeconds) then returns the item or the escrow
--   * "!tester count [ID ...]" (O805, v49): gold, bank, free capacity, backpack slots and item counts, read only; the bots read it before and
--     after a trade window between two testers and a market buy
--   * "!tester path <kind> [N] | npc <name> | pos X Y Z" (O589): the way on foot to a map mark, an NPC or a position, the engine's own
--     pathfinding (Creature:getPathTo) as directions the bot walks; the helper's teleport (`enter`) stays only as the fallback
--     when there is no path, and the bot's report counts it
--   * O803: "!tester path toward X Y Z" (one leg of a long walk), "!tester hunt here | where" (the spot the bot walked to is its hunt spot;
--     where its spot is), "!tester explore [RANGE] | regions" (the places round the bot it may walk to, the map's places by region) and
--     "!tester tile X Y Z" (what a tile is: a refused step, a landing). None of them moves a character. v58 (O840 follow-up): a `toward`
--     goal on another floor answers the floor change on the way (`via` with `how`, as `path pos`), or one more leg on this floor while
--     the goal is beyond the floor change search (`flat`: the distance on the map, the floors left out)
--   * O806 (v49): "!tester npcs [list [PAGE] | wallet]" (every NPC on the map a page at a time; the bot's own gold, experience and place
--     for a trip's and a quest reward's before and after). Nothing moves, nothing is given
--   * "!tester dungeon [state | path | close]" (O589, closed test mode): the dungeons as a person sees them (ChaosDungeons.probe), the
--     path to the guide's goal inside a run and the close of the testers' own run; the walk and the fights are the bot's own
--   * "!tester siege [state | start | path | portal | close]", "!tester guildboss [state | path | hall | close]" (O592, closed test mode): the
--     guild siege and the weekly guild boss as a person sees them (ChaosSiege.probe, ChaosGuildBoss.probe), the TEST ONLY start of the testers'
--     own siege, the path on foot to the portal, the stone or the next goal inside, the step next to a portal (the hall) when there is no
--     path, and the close of the testers' own run; the walk, the fights, the donation and the summon are the bot's own
--   * "!tester rift [state | key [tier] | path | close]" (O592): a rift opened and walked like a person's (the key into the backpack where the
--     bot stands, in a protection zone; what the screen shows inside; the path on foot to the guardian or the nearest pack monster; the close)
--   * "!tester tower [state | path | close]", "!tester descent [state | path | close | sigil]", "!tester trial [state | path | close]" (O595): the
--     Infinity Tower, the Ember Descent and the Vocation Trials as a
--     person sees them (ChaosTowerRun.probe, ChaosDescent.probe, ChaosTrials.probe: the level rule, how a run is paid, the floor or room, the monsters, the guide),
--     the path on foot to the guide's goal and the close of the bot's own run; `descent sigil` gives an Ember Sigil when the free descent of
--     the day is used. The window's requests (enter, start, pick a boon, Continue, Next floor now) and the fights are the bot's own
--   * "!tester ascended [state | sigil [kind] | path | close]", "!tester omen [state | key [kind] | path | close]" (O599): the Ascended Omen
--     arenas and the Omen Key arenas as a person sees them (ChaosAscended.probe, ChaosRift.probe); `sigil` / `key` is the TEST ONLY grant
--     (a tester only, logged), the path on foot to the guide's goal inside and the close of the bot's own run; the bot uses the sigil or
--     key itself and fights the boss itself
--   * "!tester pinnacle [state | set [boss] | path | close]" (O678): the four Ascended pinnacle bosses as a person sees them (ChaosPinnacle.probe: the
--     fragments held, inside a fight the boss's health, the clock, the guide); `set` is the TEST ONLY grant of a whole set of fragments (a tester
--     only, logged: the top content that drops them is hours of play), the Keeper's window opens the fight (the bot presses Open itself), `path` is
--     the engine's path to the guide's goal inside, `close` the bot's own way out
--   * "!tester gear [state | set]" (O681): the helmet, armour, legs and weapon of the equipment sets that fit the bot's class and level (`state` reads,
--     `set` is the TEST ONLY grant of a Rare piece of item level = the level for each slot, worn at once, a tester only, logged, never inside a pinnacle
--     fight): the gear the pinnacle checks need, which the Gambler's stock and a bot's own drops do not give at level 1900 to 2500
--   * v31 (O683): `!tester pinnacle state` inside a fight also answers `danger` (ms to the first pending mark, its names, whether the bot stands on it) and
--     `tally` (telegraphs fired, players they could have hit, those standing on a marked tile at the hit: the share of marks taken), and the guide says
--     `hold` when the walk would end on or next to a pending mark (the bot stays and fights until the hit)
--   * v32 (O684): in a pinnacle fight `danger.steps` is the way the server planned to the safe tile the bot's dodge names ((dx, dy) from the bot's
--     tile, at most 12), and the bots of a party get different tiles and ways (ChaosBossMech.dangerFor with the player's id: no two take one goal)
--   * "!tester bounty [state | where NAME | path]" (O599): the bounty board as a person sees it (ChaosBounty.probe: the contracts held, the ones a
--     hunt mark lists, "where does monster X spawn" from the hunt marks) and the path on foot to the contract's monster or hunt
--   * "!tester mainquest [state]" (O599): the open step of the main quest, its condition, progress, where to go and what a bot can play of it
--     (ChaosMainQuest.probe); the bot walks, talks and kills itself
--   * "!tester nemesis [state | born | appear | path | close]", "!tester daily", "!tester chronicle", "!tester vael [state | enter | path | close]",
--     "!tester goblin [state | spawn | path | close]", "!tester invasion [state | path]" (O650): the Nemesis, the daily reward, the Ashen Chronicle,
--     Vael Ashmourn, the treasure goblin and the invasions as a person sees them (ChaosNemesis.probe, ChaosDaily.probe, ChaosChronicle.probe,
--     ChaosMainQuestBoss.probe, ChaosTreasureGoblin.probe, ChaosInvasion.probe); `nemesis born | appear`, `vael enter` and `goblin spawn` are the
--     TEST ONLY grants (a tester only, logged), `path` the way on foot to the guide's goal, `close` the end of the bot's own run; the fights and the
--     claim are the bot's own
--   * "!tester found" (O653): what the bot's own drops can do (read only): the orbs, whetstones, sockets orbs, gems, runes, charms and cards in its
--     backpack, the pieces it could wear with a score that knows sets, uniques and jewelry (H.chaseScore), what it wears. Nothing is given or moved;
--     the crafting, the socketing and the wearing are the bot's own packets (tester_checks.py craft_found, gear_chase)
--   * "!tester ascend [state | proof | path | close]", "!tester gather [state | path]" (O655): the Ascendant Oracle's quest (stage, Proof of Strength,
--     the Trial, the Choice and the class lock: ChaosAscensionQuest.probe) and the gathering with a pick or a sickle (the tools carried, the nearest node
--     that is ready for the bot: ChaosProfessions.probe) as a person sees them; `ascend proof` is the TEST ONLY credit of the proof (a tester only,
--     logged), `path` the way on foot to the guardian inside the trial / next to the node, `ascend close` the end of the bot's own trial. The talk with
--     the Oracle (the modal windows), the fight, the choice, the use of the node and the buying of a tool are the bot's own
--   * "!tester dummy [state | path | give | clear]", "!tester mount [state | give | clear]", "!tester task [state | where NAME | path]", and "!tester gather
--     corpse | water" (O657): the exercise weapon and the nearest training dummy (ChaosExercise.probe), the mount and the speed, the Bestiary's kill tasks
--     with the monster to hunt (ChaosBestiary.probe) and the nearest fresh corpse for the knife / fishable water for the rod; `dummy give` and `mount give`
--     are TEST ONLY grants (a tester only, logged), `clear` takes them back. The use of the weapon, the mount toggle (0xD4), the walk and the fight are
--     the bot's own
--   * "!tester explode [state | run | set | bag | join NAME]" (O669; O678: `set` puts a set piece among the loot, `bag` leaves a bag with a set piece and a Legendary on the tile) (O669): the loot explosion (loot_explosion.lua): `run` puts a loot bag of the bot's own on its tile with known
--     loot and explodes it by the real rule, `state` reads what lies within 4 tiles (owner, ring, tiles, the bag) and whether a stranger would be
--     refused; Loot all is the bot's own packet (opcode 230 `lootall`; tester_checks.py loot_explosion). TEST ONLY, a tester only
--   * "!tester journey [state | jump | hall] [keep ID] [skip ID,ID]" (O654): the levelling journey on foot: the next hunt of the level from the
--     teleport room (hunt_teleports.lua ports, the window of progression_config.lua), the temple's great teleport, the stairs of the hall, the town
--     portal beside the bot, the depot locker and the nearest monster, as a person sees them; the walk is `path pos`, the steps onto a teleport are
--     the bot's; `jump` / `hall` are the TEST ONLY teleports of the counted fallback
--   * "!tester pvp [state | path]", "!tester boss [state | spawn | path | close] [NAME]" (O652): PvP among the testers (ChaosTesters.pvpProbe: the PvP place,
--     the foe the rules allow, the hits a rule cancelled, the arena, battleground and Marches views, the season rows of testers: 0) and the tester
--     copy of a key boss (ChaosTestersBoss.probe: the copy, its telegraph marks and the safe tile, the kills, the boss points, the boards: no
--     tester); `boss spawn` is the TEST ONLY grant (a tester only, logged, only while no player is near); inside a PvP place the helper's loop aims
--     a tester without a target at a foe tester (ChaosTesters.pvpFoe: both testers, the switch on, one place, the place's own rule), never at a player
--   * "!tester raid [state | path | portal | close]" (O588, closed test mode): the raid as a person sees it (position, entrance, the next
--     goal and what to do there), the path on foot to the entrance (the engine's own pathfinding), the step next to the entrance
--     portal when there is none (the bot walks the last step into it itself) and the close of the testers' own raid; the walk,
--     the fights, the potions and the loot are the bot's own (tester_checks.py closed_raid)
--   * "!tester wager [state | path AID | go AID | piece ID]" (O816, v53): the roulette levers (a wide scan round the temple, kept), the tokens the
--     bot carries, the spins recorded by the wrap of ChaosPrizes.rouletteReward (testers only: the prize shown on the tile, the gives, the gold
--     and items before and after), the way to a lever, the TEST ONLY step next to it (`go`, logged) and a Gambler piece's item levels read back
--   * "!tester realmwar [state | source KIND LEVEL]" (O864, v57, TEST ONLY): the bot's Realm War week and, in the closed test mode, one content
--     source credited through ChaosRealmWar.onSource with the state before and after (tester_checks.py closed_realmwar); "realm war off" while
--     realmwar_config.lua enabled = false
--   * "!tester paths [state | path | mon | camp | expire offer | expire path | hold | release]" (O964, v60): the Wandering Paths as the closed check
--     wandering_paths reads them (offer storages, gold, prices' config numbers, the running path, the monsters' health multiplier, the guide and
--     the path to the nearest monster of the path); `expire`, `hold`, `release` are TEST ONLY and closed test mode only; "wandering paths off"
--     while wandering_paths_config.lua enabled = false; v61: the running path names its arrival (`entry`) and box, and out of the area the
--     guide and `paths path` lead back to the arrival (the server ends the path for a member out of it for leaveSeconds); v63 (O971): the guide
--     goes to the nearest monster of the whole area on the bot's floor (the arrival is the hunt's camp, no spawn within 8 tiles of it) and
--     the running path counts the monsters of its area (areaMon, floorMon, sightMon); v64 (O973): when the engine finds no way to the guide's
--     monster, `paths path` tries the next monsters of the bot's floor (in sight first, then the nearer, H.PATHS_TRIES), then one leg of the walk
--     toward the goal (as `path toward`); the answer says which (`retarget`, `leg`) and the path search's misses (`tried`)
--     v65 (O975): before those legs, the route of the map itself (H.routeFind: a search over the tiles of the path's box to the nearest
--     monster of the floor by walking, or to the arrival) and the engine walks a short leg of it (`route`, `leg`): the engine's own search
--     gives up about 6 steps out, the camp of a planned hunt is 30-60 steps from its spawns
--   * v70 (O983 b): `found` names the container id the backpack is open under (`bagCid`, -1: open nowhere; the engine's own search,
--     so a backpack of the same type is not taken for it); the hit of the health event lands at most share x maxHealth (the hit cap's
--     health part, hitcap_core.lua H.cutHealth), so a drained mana shield is no longer counted in the ceiling of the health
--   * v68 (O985): "!tester campaign [state | seal | open | go X Y Z]": the campaign world of the whole-world walk (tester_worldwalk.py);
--     seal / open / go are TEST ONLY (closed test mode): the act gates for the bot, a step to a region's start
--   * v71 (O986): "!tester optin [state | probe NAME | ask on|off | fight [SECONDS] | skull | clear | reset]": PvP by choice outside a PvP place
--     (pvp_optin.lua: the guard's rule between two testers, the waiting change, the cooldown; fight, skull, clear and reset TEST ONLY, closed
--     test mode only; tester_checks.py closed_pvp_optin)
--   * v72 (O986 b): `optin state` reads the fight as pvp_optin.lua does now: hasCondition(CONDITION_INFIGHT), any id (a fight's condition
--     is CONDITIONID_DEFAULT; getCondition without an id asked CONDITIONID_COMBAT and never saw one)
--   * v73 (O990): a tester with a boss copy of its own is aimed at the copy within BOSS_AIM tiles, before the nearest monster (live run
--     48918307807: the helper aimed a level 1800 Elementalist at the hunt pack round its copy of Caelith, the copy never hurt in 342 s)
--   * v74 (O991): every getPathTo of the helper's path answers passes a search distance (H.searchDist: the goal's distance + 8, at least
--     12): with 0 the engine stops after 100 closed nodes and a 10 tile leg on open ground was "no path" (live run 48937350021)
--   * v77 (O1053): "!tester foes": the monsters in view (name, id, health percent, distance, resistances of the monster type, whether it
--     targets the tester) and the tester's own conditions (poison, fire, ...): what a player sees and knows from the bestiary; `tile` names
--     the item a person clicks there (`use`: client id, stack: a door, a crate). Nothing moves
--   * v78: `info` names the strongest stock potion the tester carries and its level drinks (H.STOCK_POTIONS: strong, great, ultimate,
--     supreme), not only the plain health and mana potion: the story walk buys Veyra's tier of its level (tester_worldwalk.py POTION_TIERS)
--   * v79: `!tester campaign act N` (N = 0..6, Prologue..Act VI, TEST ONLY, closed test mode): marks every campaign act before N done
--     (acts and bosses bitmasks, prior act waypoints, finished/step/kills cleared) so a story bot starts at act N
--   * v94 (O1182): `dungeon` names the mechanism of a generated dungeon (`run.mech`: kind, done, need, optional, gaveWay) and its next piece in the
--     guide (mode `use` with the client id and the place in the stack, `stand` at a seal; `reach`: how near `dungeon path` leads)
--   * v75 (O992): "!tester boss back": a tester that fled its copy's fight to the temple goes back to a free tile by its own copy, the arena
--     made quiet first (ChaosTestersBoss.testerBack, TEST ONLY, logged; live run 48955050691: the walk from the temple never reached the copy)
--   * v67 (O981 b): "!tester boss state NAME" / "boss spawn NAME": the copy of the boss of that name, the act bosses of the campaign too
--     (testers_boss_config.lua actBosses, asked by name only); the answer's `layer` names an act boss copy's effect layer: the fight phase,
--     the outfit shader set now and the one of the phase, and every layer the server set in order ("phase:id", campaign_bosses.lua)
--     v66 (O977): every way `paths path` gives inside the area keeps to it by the server's own test (wandering_paths_core.lua P.inArea
--     through P.areaTest, the route and each engine leg), and `paths camp` (TEST ONLY, closed) is the retreat at low health of a bot that
--     holds a path: to the path's arrival (P.camp), answer kind "camp"; the temple flee (`town`) left the area and ended the path
--   * v54 (O823): `mount give` writes no storage key of the engine's reserved range (the current mount, 10002011: the engine refused
--     it with a log line each time); it tames the mount and names its client id (`look`) for the bot's outfit packet
--   * once a minute it counts the testers in game; the server console gets "[tester-helper] testers online: N" when
--     the count changed, and every 5 minutes anyway
--   * anomalies (one console line each, "[tester-anomaly] <json>", testers.py report reads the server log): a hit taken
--     or dealt far above the level, one hit from full health to death, a negative or absurd experience gain, an item
--     with an impossible count or attribute in the tester's backpack (checked once a minute)
-- Assumed engine API (TFS 1.4.2): CreatureEvent login/logout/healthchange/death, EventCallback onGainExperience,
-- TalkAction, addEvent, Game.getSpectators, Creature:setTarget/setDirection/teleportTo,
-- Player:getStorageValue/setStorageValue/addItem/getBankBalance/setBankBalance, ItemType:getClientId, Tile.
if not ChaosTesterHelperCore or not ChaosTesterHelperCore.eligible then
	dofile("data/scripts/zz_tester_helper_core.lua")
end
local H = ChaosTesterHelperCore

local STORE = H.STORAGE
local GROUPS, STEP_MS, RANGE = 4, 500, 5
local BOSS_AIM = 7 -- O695: tiles from the boss of its fight within which a tester is aimed at it (a spell reaches 7; the guide's fight reach is 5)
local SUPPLIES = {{7618, 100}, {7620, 100}} -- stock health / mana potion
local GOLD = 20000 -- into the bank: NPC purchases pay from it (Chaos.pay)
local LOCKERS = {2589, 2590, 2591, 2592} -- depot_config.lua lockerIds
local HUNT_CHECK = 7 -- tiles round the hunt spot checked for monsters above the tester's level
local SEARCH = 30 -- tiles around the temple for an NPC
local NPC_REACH = 4 -- tiles round an NPC that `enter npc` looks for a free one
local HALL_SEARCH = 30 -- tiles around the temple for the Guild Hall Portal
local LOCKER_SEARCH = 45 -- tiles around the temple for a depot locker (its floor and the ones above and below)
-- NPCs with a trade window, tried first by "shop": the NPC nearest the temple may only talk
local TRADERS = {"Material Broker", "Loot Buyer", "Wandering Merchant"}

-- chaos-ctl.sh reads this line: a server that still runs an older copy (no "v" or another number in its "running" line)
-- counts as "helper not loaded", so `testers start` restarts it. Raise it with every change of the helper files.
HELPER_VERSION = 110
TesterHelper = TesterHelper or {ids = {}, step = 0, hits = {}, loginAt = {}}
local T = TesterHelper
T.hits, T.loginAt, T.guard = T.hits or {}, T.loginAt or {}, T.guard or {} -- a reload keeps the table of an older version
T.supply = T.supply or {} -- tester name -> what `supplies` gave a story bot: {gold, kitGold, health, mana, kit, weapon} (the answer `info` carries it)
T.hot = T.hot or {} -- O802: hunt cells where a monster far above a tester was seen or killed one (H.rememberHot)
T.seq = T.seq or {} -- player id -> the number of the bot's newest numbered command ("!tester <cmd> #N"): the answers carry it (O579)

local function storageOf(player)
	local ok, v = pcall(function() return player:getStorageValue(STORE) end)
	return ok and v or nil
end

-- THE guard: every function below starts with it
local function eligible(creature)
	if not creature or not creature:isPlayer() then
		return false
	end
	return H.eligible(creature:getName(), storageOf(creature))
end
T.eligible = eligible

local function anomaly(rule, data)
	data.rule = rule
	data.t = os.time()
	print(H.ANOMALY .. " " .. H.json(data))
end

local function tell(player, kind, data)
	data = data or {}
	local seq = T.seq[player:getId()]
	if seq and data.seq == nil then
		data.seq = seq -- the bot matches an answer to its command by this number, a late answer is never the next one's
	end
	player:sendTextMessage(MESSAGE_INFO_DESCR, H.encode(kind, data))
end

local function posOf(p)
	return {x = p.x, y = p.y, z = p.z}
end

-- O681: the Everfull potions of the tier the survival model plans with (survival_balance_config.lua potionTier 4: the supreme health and mana potion)
local POTION_TIER = 4
local function tierPotions()
	local out = {}
	for _, e in ipairs(ChaosPotionsConfig and ChaosPotionsConfig.everfull or {}) do
		if e.tier == POTION_TIER and (e.line == "health" or e.line == "mana") then
			out[e.line] = e
		end
	end
	return out
end

-- O1303: the weapon in the hand now (not what the helper meant to give): {id, name, unique}; id 0 with empty hands
function T.hand(player)
	for _, s in ipairs({CONST_SLOT_LEFT, CONST_SLOT_RIGHT}) do
		local held = player:getSlotItem(s)
		if held and H.HAND_WEAPON_TYPES[ItemType(held:getId()):getWeaponType()] then
			return {id = held:getId(), name = held:getName(), unique = held:getCustomAttribute("chaos_unique") ~= nil}
		end
	end
	return {id = 0, unique = false}
end

-- O1307: the set of the act (H.ACT_KITS) as the bot wears it now: {act, rows = {{slot, id, name, id worn now, why}}}; nil when the run gives none
function T.kitNow(player)
	local kit = (T.supply[player:getName()] or {}).set
	if not kit then
		return nil
	end
	local rows = {}
	for i, r in ipairs(kit.rows) do
		local item = player:getSlotItem(T.KIT_SLOTS[r[1]])
		rows[i] = {r[1], r[2], r[3], item and item:getId() or 0, r[4]}
	end
	return {act = kit.act, why = kit.why, rows = rows}
end

-- how many of an item the player carries, a locked one too: the Everfull flasks are locked, and engine patch 0009 leaves a locked item out of
-- getItemCount without the third argument. Run 52664176438: the Act I bots never saw their flasks, and drank nothing once the bought potions were gone
function T.carried(player, id)
	local ok, n = pcall(function() return player:getItemCount(id, -1, true) end)
	return ok and tonumber(n) or 0
end

local function info(player)
	local voc = player:getVocation()
	local data = {cid = player:getId(), level = player:getLevel(), voc = voc and voc:getId() or nil, pos = posOf(player:getPosition()), -- O685: the class changes in a run (ascension)
		potions = {health = 0, mana = 0}}
	-- O681 / O823: the potion it drinks is one it carries: the Everfull flask of the highest tier its level may drink (tier 4, the
	-- model's, when it holds it), else a stock potion it holds, else none (0: the bot drinks nothing; a client id of a potion it does
	-- not carry made the engine answer "Sorry, not possible.")
	local function count(id)
		local ok, n = pcall(function() return player:getItemCount(id) end)
		return ok and tonumber(n) or 0
	end
	local ever = ChaosPotionsConfig and ChaosPotionsConfig.everfull or {}
	for line, stock in pairs(H.STOCK_POTIONS) do
		local id
		if H.storyWalk() then
			id = H.storyPotion(line, ever, function(i) return T.carried(player, i) end, player:getLevel(), stock)
		else
			id = H.pickPotion(line, H.riftCombatOnly() and {} or ever, count, player:getLevel(), stock)
			if not id and not H.riftCombatOnly() then -- the kit's own locked flask is weaker than a stock potion of the level: the last resort
				id = H.pickPotion(line, ever, function(i) return T.carried(player, i) end, player:getLevel(), nil)
			end
		end
		local it = id and ItemType(id)
		data.potions[line] = it and it:getClientId() or 0
		if line == "health" and id then
			data.potions.health_level = H.potionLevel(id, ever) -- O1266: what it heals goes by the potion it holds, not by its own level
		end
	end
	for _, e in ipairs(ever) do
		if (e.tier or 1) <= 1 then -- the starting flasks; the O245 tiers share their key
			local it = ItemType(e.id)
			data.potions["everfull_" .. e.key] = it and it:getClientId() or 0
		end
	end
	-- live run 2026-12-10 (v59): the nearest monster in view, the id the monster bar's query names (game_monsterbar asks for its target)
	local here, best, bestD = player:getPosition(), nil, nil
	local okS, seen = pcall(Game.getSpectators, here, false, false, 7, 7, 5, 5)
	for _, c in ipairs(okS and seen or {}) do
		local okM, isM = pcall(function() return c:isMonster() and not c:getMaster() end)
		if okM and isM then
			local cp = c:getPosition()
			local d = math.max(math.abs(cp.x - here.x), math.abs(cp.y - here.y))
			if cp.z == here.z and (not bestD or d < bestD) then
				best, bestD = c:getId(), d
			end
		end
	end
	data.monster = best
	data.supply = T.supply[player:getName()]
	local okH, hand = pcall(T.hand, player)
	data.hand = okH and hand or nil
	local okS2, set = pcall(T.kitNow, player)
	data.set = okS2 and set or nil
	tell(player, "info", data)
end

local function temple(player)
	local town = player:getTown()
	return town and town:getTemplePosition() or player:getPosition()
end

-- a free tile next to `center`: the four straight neighbours first, then the corners, then two tiles out; never a
-- floor change or a teleport (the tester would land elsewhere). With `npc`: only a tile where that NPC is the one that
-- answers (no other NPC within talk range as near or nearer: data/lib/chaos_npc_focus.lua lets only the nearest answer)
local RINGS = {{0, -1}, {1, 0}, {0, 1}, {-1, 0}, {-1, -1}, {1, -1}, {1, 1}, {-1, 1}}
for ring = 2, 4 do -- two tiles out, then three and four (a crowd round a stall: `enter npc` asks for four)
	for dx = -ring, ring do
		for dy = -ring, ring do
			if math.max(math.abs(dx), math.abs(dy)) == ring then
				RINGS[#RINGS + 1] = {dx, dy}
			end
		end
	end
end
T.RINGS = RINGS

local function nearestNpc(npc, p)
	local mine = math.max(math.abs(npc:getPosition().x - p.x), math.abs(npc:getPosition().y - p.y))
	for _, c in ipairs(Game.getSpectators(p, false, false, 3, 3, 3, 3) or {}) do
		if c:isNpc() and c:getId() ~= npc:getId() then
			local o = c:getPosition()
			if o.z == p.z and math.max(math.abs(o.x - p.x), math.abs(o.y - p.y)) <= mine then
				return false
			end
		end
	end
	return true
end

-- O800: a house tile refuses a creature that is not invited (HouseTile::queryAdd: PLAYERISNOTINVITED, even for a teleport,
-- which skips every other rule of the tile): the helper's teleport next to a locker of a house beside the temple was refused
-- (live run 2026-11-29: 103 "the teleport next to the locker was refused"). A tester stands on no house tile
local function houseTile(tile)
	if TILESTATE_HOUSE and tile:hasFlag(TILESTATE_HOUSE) then
		return true
	end
	if tile.getHouse then
		local ok, house = pcall(function() return tile:getHouse() end)
		return ok and house ~= nil
	end
	return false
end

-- every free tile next to `center` in the order of RINGS (freeNear is the first of them)
local function freeTiles(center, npc, reach)
	local out = {}
	for _, d in ipairs(RINGS) do
		if math.max(math.abs(d[1]), math.abs(d[2])) <= (reach or 2) then
			local p = Position(center.x + d[1], center.y + d[2], center.z)
			local tile = Tile(p)
			if tile and tile:getGround() and not tile:hasFlag(TILESTATE_BLOCKSOLID) and not tile:getTopCreature()
				and not tile:hasFlag(TILESTATE_FLOORCHANGE) and not tile:hasFlag(TILESTATE_TELEPORT)
				and not houseTile(tile) and (not npc or nearestNpc(npc, p)) then
				out[#out + 1] = p
			end
		end
	end
	return out
end

local function freeNear(center, npc, reach)
	return freeTiles(center, npc, reach)[1]
end

-- did the teleport put the tester on the tile? (a tile that refuses it leaves the tester where it was, far from the
-- locker or the NPC it is to use: the bot's "There is no way.")
local function landed(player, spot)
	local here = player:getPosition()
	return here.x == spot.x and here.y == spot.y and here.z == spot.z
end

-- the nearest locker round the temple with a free tile next to it: {pos, id, stackpos, spot}
local function findLocker(origin)
	local found = {}
	for dz = -1, 1 do -- the depot is often a floor up or down from the temple
		for dx = -LOCKER_SEARCH, LOCKER_SEARCH do
			for dy = -LOCKER_SEARCH, LOCKER_SEARCH do
				local z = origin.z + dz
				local tile = z >= 0 and z <= 15 and Tile(Position(origin.x + dx, origin.y + dy, z))
				if tile then
					for _, id in ipairs(LOCKERS) do
						local item = tile:getItemById(id)
						if item then
							local ok, index = pcall(function() return tile:getThingIndex(item) end)
							found[#found + 1] = {pos = tile:getPosition(), id = id,
								d = math.max(math.abs(dx), math.abs(dy)) + 10 * math.abs(dz),
								stackpos = ok and type(index) == "number" and index >= 0 and index or 1}
						end
					end
				end
			end
		end
	end
	table.sort(found, function(x, y) return x.d < y.d end)
	local out = {}
	for _, l in ipairs(found) do
		l.spots = freeTiles(l.pos, nil, 1) -- next to it: a locker opens from an adjacent tile
		l.spot = l.spots[1]
		if l.spot then
			out[#out + 1] = l
		end
	end
	return out
end

local function findNpc(origin)
	local best, bestD
	for _, c in ipairs(Game.getSpectators(origin, false, false, SEARCH, SEARCH, SEARCH, SEARCH)) do
		if c:isNpc() then
			local p = c:getPosition()
			local d = math.max(math.abs(p.x - origin.x), math.abs(p.y - origin.y))
			if not bestD or d < bestD then
				best, bestD = c, d
			end
		end
	end
	return best
end

local function huntPos(player)
	local x, y, z = player:getStorageValue(STORE + 2), player:getStorageValue(STORE + 3), player:getStorageValue(STORE + 4)
	if x > 0 and y > 0 and z >= 0 then
		return Position(x, y, z)
	end
	return nil
end

-- ---------------------------------------------------------------- the commands
local commands = {}

function commands.info(player)
	info(player)
end

-- the monsters within H.FOE_RANGE on the tester's floor, nearest first
function T.foeRows(player)
	local here = player:getPosition()
	local rows = {}
	local okS, seen = pcall(Game.getSpectators, here, false, false, H.FOE_RANGE, H.FOE_RANGE, H.FOE_RANGE, H.FOE_RANGE)
	for _, c in ipairs(okS and seen or {}) do
		local ok, row = pcall(function()
			if not c:isMonster() or c:getMaster() then
				return nil
			end
			local cp = c:getPosition()
			if cp.z ~= here.z then
				return nil
			end
			local mt = c:getType()
			local tgt = c:getTarget()
			return H.foeRow({name = c:getName(), id = c:getId(), hp = c:getHealth(), max = c:getMaxHealth(), x = cp.x, y = cp.y, z = cp.z,
				elements = mt and mt.getElementList and mt:getElementList() or {}, target = tgt and tgt:getId() or nil,
				unseen = H.storyWalk() and not player:canSeeCreature(c) or nil, -- O1266 (v101): invisible, a person has nothing to click
				level = Chaos and Chaos.monsterHuntingLevel and Chaos.monsterHuntingLevel(c, 0) or nil}, here, player:getId())
		end)
		if ok and row then
			rows[#rows + 1] = row
		end
	end
	table.sort(rows, function(a, b) return a.dist < b.dist or (a.dist == b.dist and a.id < b.id) end)
	return rows
end

-- the potion tiers a story bot buys (tester_worldwalk.py POTION_TIERS)
T.storyPotions = {health = {7618, 7588, 7591, 8473, 26031}, mana = {7620, 7589, 7590, 26029}}

-- O1053: "!tester foes": those monsters and its own conditions
function commands.foes(player)
	local rows = T.foeRows(player)
	local conds = {}
	for _, name in ipairs(H.FOE_CONDITIONS) do
		local ct = _G["CONDITION_" .. name:upper()]
		local okC, has = pcall(function() return ct and player:getCondition(ct) ~= nil end)
		if okC and has then
			conds[#conds + 1] = name
		end
	end
	local out = {foes = rows, conds = conds, hp = player:getHealth(), max = player:getMaxHealth(), v = HELPER_VERSION}
	if H.storyWalk() then -- O1266 (v99): what it aims at, the damage it dealt so far and what it holds, for the record of each retreat
		local aim = player:getTarget()
		out.aim = aim and aim:getId() or nil
		local function has(ct) -- apart from conds: those are what the bot cures
			local okC, on = pcall(function() return ct and player:getCondition(ct) ~= nil end)
			return okC and on == true
		end
		out.shield, out.slow = has(CONDITION_MANASHIELD), has(CONDITION_PARALYZE)
		for _, r in ipairs(rows) do
			local m = Monster(r.id)
			if m then
				m:registerEvent("TesterHelperDealt") -- an area spell hits more than the target the loop aimed at
			end
		end
		local row = T.dealt and T.dealt[player:getId()]
		out.dealt = row and row.other + row.boss or 0
		out.stock = H.stockRow(function(id) return player:getItemCount(id) end, T.storyPotions.health, T.storyPotions.mana, player:getMoney() + player:getBankBalance())
	end
	tell(player, "foes", out)
end

-- O1190 (v95): "!tester xp": the experience bonuses the bot plays under, read and never changed: the stage of its level, the events of
-- the day and the Weekend Ritual with their experience multiplier, and what its own monster kills gave since the server started: `base` (the
-- kill with no bonus, ChaosXpCap.baseOf) beside `got` (after every bonus). Two matrices of one commit ran at 49 and 31 levels an hour, and
-- no report could say whether the kills or the experience of a kill made the difference
T.xpGain = T.xpGain or {} -- player guid -> {kills, base, got}
local xpEntered = {} -- player id -> the experience as the chain started (this call only)

function T.xpEnter(player, source, exp)
	if source and source:isMonster() then
		xpEntered[player:getId()] = exp
	end
	return exp
end

function T.xpGot(player, source, exp, rawExp)
	local pid = player:getId()
	local entered = xpEntered[pid]
	xpEntered[pid] = nil
	if not source or not source:isMonster() or (tonumber(exp) or 0) <= 0 or not H.eligible(player:getName(), storageOf(player)) then
		return exp
	end
	local base
	if ChaosXpCap and ChaosXpCap.baseOf then
		local ok, b = pcall(ChaosXpCap.baseOf, player, source, rawExp, entered)
		base = ok and tonumber(b) or nil
	end
	local g = T.xpGain[player:getGuid()] or {kills = 0, base = 0, got = 0}
	T.xpGain[player:getGuid()] = g
	if base and base > 0 then -- a kill whose base is unknown is in neither sum: the ratio stays true
		g.kills, g.base, g.got = g.kills + 1, g.base + base, g.got + exp
		local okN, name = pcall(function() return source:getName():lower() end)
		if okN then -- O1300 (v102): the kills by monster
			g.by = g.by or {}
			g.by[name] = (g.by[name] or 0) + 1
		end
	end
	return exp
end

if EventCallback and not TesterXpGainCb then
	TesterXpGainCb = true
	local first = EventCallback
	first.onGainExperience = function(self, source, exp, rawExp)
		return TesterHelper.xpEnter(self, source, exp)
	end
	first:register(-998)
	local final = EventCallback
	final.onGainExperience = function(self, source, exp, rawExp)
		return TesterHelper.xpGot(self, source, exp, rawExp)
	end
	final:register(1500) -- after every bonus, the cap and the hunt tracker (1000), before the party share (2000)
end

function commands.xp(player)
	local out = {v = HELPER_VERSION, level = player:getLevel(), events = {}}
	local okS, stage = pcall(function() return Game.getExperienceStage(player:getLevel()) end)
	out.stage = okS and tonumber(stage) or nil
	local okE, list = pcall(function() return ChaosEvents.active() end)
	for _, e in ipairs(okE and type(list) == "table" and list or {}) do
		out.events[#out.events + 1] = {name = tostring(e.name or e.id), xp = tonumber(e.bonus and e.bonus.xp) or 1}
	end
	local okW, mults = pcall(function() return ChaosWeekend.window().active and ChaosWeekend.mults(player) end)
	if okW and mults then
		out.events[#out.events + 1] = {name = "Weekend Ritual", xp = tonumber(mults.xp) or 1}
	end
	local g = T.xpGain[player:getGuid()] or {}
	out.kills, out.base, out.got = g.kills or 0, math.floor(g.base or 0), math.floor(g.got or 0)
	out.by = H.storyWalk() and g.by or nil
	tell(player, "xp", out)
end

function commands.town(player)
	player:teleportTo(temple(player))
	tell(player, "town", {pos = posOf(player:getPosition())})
end

-- the wild monsters within `radius` tiles of a position on its floor: {{name, hunting level}}
local function monstersNear(pos, radius)
	local near = {}
	for _, c in ipairs(Game.getSpectators(pos, false, false, radius, radius, radius, radius) or {}) do
		if c:isMonster() and not c:getMaster() then
			near[#near + 1] = {c:getName(), Chaos.monsterHuntingLevel(c, 0)}
		end
	end
	return near
end

-- a hunt for this level that has no monster above it (O580): the marks of H.huntCandidates (the hunts whose band is at or
-- under the level, rule of tester_core.safe_hunts) with a free tile and no monster within HUNT_CLEAR tiles above the
-- level (the same margin as H.hotSpot), the first one of at most HUNT_TRIES. Live run 2026-11-15: 314 of 522 town visits
-- ended in "hunt spot too high: <monster> level N" and the bot stayed in the temple for the rest of the hour, because the
-- spot setup chose (the pool level of the spawn file) was not what the live monsters were (their own level).
local HUNT_CLEAR, HUNT_TRIES = 12, 60
-- O800: `mode` "easier" looks at the bands of a lower level (H.huntLevel); `avoid` is the spot the bot leaves (move: another one);
-- a candidate must hold a monster to fight within HUNT_CHECK tiles (H.spotState "ok"), not only no monster above the level
local function safeHunt(player, mode, avoid)
	local level = player:getLevel()
	local tries = 0
	local seed = (player.getGuid and player:getGuid() or player:getId()) + (mode == "move" and os.time() or 0)
	for _, m in ipairs(H.huntCandidates(ChaosPoi and ChaosPoi.all, H.huntLevel(level, mode), seed)) do
		tries = tries + 1
		if tries > HUNT_TRIES then
			break
		end
		local spot = freeNear(Position(m.x, m.y, m.z), nil, 3)
		local far = not avoid or spot == nil or spot.z ~= avoid.z or math.max(math.abs(spot.x - avoid.x), math.abs(spot.y - avoid.y)) > HUNT_CHECK
		local seen = spot and H.hotSpot(level, monstersNear(spot, HUNT_CLEAR))
		if seen then
			H.rememberHot(T.hot, spot, seen[2], os.time())
		end
		-- O802: and no monster far above the level seen or killing a tester there within the memory (it may be dead or away now)
		if spot and far and not seen and not H.rememberedHot(T.hot, spot, level, os.time())
			and H.spotState(level, monstersNear(spot, HUNT_CHECK)) == "ok" then
			return spot, m
		end
	end
	return nil
end

local function setHuntPos(player, p)
	player:setStorageValue(STORE + 2, p.x)
	player:setStorageValue(STORE + 3, p.y)
	player:setStorageValue(STORE + 4, p.z)
end

function commands.hunt(player, arg)
	local mode = H.parseHunt(arg)
	if not mode then
		tell(player, "hunt", {err = "hunt takes nothing, move or easier"})
		return
	end
	if mode == "here" then
		-- O803: the bot walked to a hunt (the hall's teleports, its own steps): where it stands is its hunt spot from now on. No teleport
		local here = player:getPosition()
		local state, hot = H.spotState(player:getLevel(), monstersNear(here, HUNT_CHECK))
		setHuntPos(player, here)
		tell(player, "hunt", {pos = posOf(here), here = true, state = state, hot = hot and {n = tostring(hot[1]), l = hot[2]} or nil})
		return
	end
	local p = huntPos(player)
	if mode == "where" then
		-- O803: the bot's hunt spot and how far it is, for a walk back (no teleport)
		local here = player:getPosition()
		local d = p and p.z == here.z and math.max(math.abs(p.x - here.x), math.abs(p.y - here.y)) or nil
		tell(player, "hunt", {pos = posOf(here), spot = p and posOf(p) or nil, dist = d, where = true})
		return
	end
	if not p then
		tell(player, "hunt", {err = "no hunt spot"})
		return
	end
	local state, hot = H.spotState(player:getLevel(), monstersNear(p, HUNT_CHECK))
	if state == "hot" then
		H.rememberHot(T.hot, p, hot[2], os.time())
	else
		local remembered, lv = H.rememberedHot(T.hot, p, player:getLevel(), os.time())
		if remembered then
			state, hot = "hot", {"a monster seen here before", lv} -- O802: away or dead at this look, back later
		end
	end
	local moved
	if state ~= "ok" or mode ~= "spot" then
		-- the spot is above the bot (setup chose it from the pool levels, the monsters here are what they are), empty (O800: nothing
		-- to fight), or the bot asks for another (move) or a lower one (easier): a hunt of its level with monsters, kept as its spot
		-- from now on; none: a hot spot keeps the bot in the temple (the report shows it), an empty or a fine one is kept
		local spot, mark = safeHunt(player, mode, mode == "move" and p or nil)
		if spot then
			moved = {from = hot and hot[1] or nil, level = hot and hot[2] or nil, to = mark.n, why = state ~= "ok" and state or mode}
			p = spot
			setHuntPos(player, p)
		elseif state == "hot" then
			tell(player, "hunt", {err = "hunt spot too high: " .. hot[1] .. " level " .. hot[2]})
			return
		end
	end
	player:teleportTo(p)
	tell(player, "hunt", {pos = posOf(player:getPosition()), moved = moved, empty = (not moved and state == "empty") or nil})
end

-- O800: the tiles next to the nearest lockers are tried in turn, at most DEPOT_TRIES teleports: a tile the game refuses (a house
-- tile, a tile a step-in event moves the player off) is not the end of the visit when the next tile or locker takes the bot
local DEPOT_TRIES = 8
function commands.depot(player)
	local lockers = findLocker(temple(player))
	if #lockers == 0 then
		tell(player, "depot", {err = "no depot locker near the temple"})
		return
	end
	local tries = 0
	for _, locker in ipairs(lockers) do
		for _, spot in ipairs(locker.spots) do
			if tries >= DEPOT_TRIES then
				break
			end
			tries = tries + 1
			player:teleportTo(spot)
			if landed(player, spot) then
				local it = ItemType(locker.id)
				tell(player, "depot", {pos = posOf(player:getPosition()), locker = posOf(locker.pos), clientId = it:getClientId(),
					stackpos = locker.stackpos, tries = tries > 1 and tries or nil})
				return
			end
		end
	end
	tell(player, "depot", {err = "the teleport next to the locker was refused", pos = posOf(player:getPosition()), tries = tries})
end

local function findTrader(origin)
	for _, name in ipairs(TRADERS) do
		local npc = Creature(name)
		if npc and npc:isNpc() and freeNear(npc:getPosition(), npc) then
			return npc
		end
	end
	return findNpc(origin)
end

function commands.shop(player, arg)
	local want = H.parseShop(arg) -- `shop Loot Buyer`: that trader (the sell trip of the bag keeping, O584)
	local npc = want and Creature(want)
	if not (npc and npc:isNpc() and freeNear(npc:getPosition(), npc)) then
		if want then
			tell(player, "shop", {err = "no free tile next to " .. want})
			return
		end
		npc = nil
	end
	npc = npc or findTrader(temple(player))
	local spot = npc and freeNear(npc:getPosition(), npc)
	if not spot then
		tell(player, "shop", {err = "no NPC near the temple"})
		return
	end
	player:teleportTo(spot)
	if not landed(player, spot) then
		tell(player, "shop", {err = "the teleport next to the NPC was refused", pos = posOf(player:getPosition())})
		return
	end
	tell(player, "shop", {pos = posOf(player:getPosition()), npc = npc:getName(), npcPos = posOf(npc:getPosition())})
end

local function marks()
	return ChaosPoi and ChaosPoi.all or {}
end

-- the counts of the places `enter` knows (map marks by kind)
function commands.places(player)
	tell(player, "places", {counts = H.placeCounts(marks())})
end

-- TEST ONLY: bring this tester to a place, or give it a rift key. Only the tester itself moves and receives; an NPC
-- target must be an NPC (a player's name is refused)
function commands.enter(player, arg)
	local place = H.parsePlace(arg)
	if not place then
		tell(player, "enter", {err = "unknown place", arg = tostring(arg)})
		return
	end
	if place.kind == "rift" then
		local rift, cfg = ChaosRift, ChaosRiftConfig
		if not (rift and rift.giveKey and cfg and cfg.key) then
			tell(player, "enter", {kind = "rift", err = "no rifts on this server"})
			return
		end
		local inbox = rift.giveKey(player, {tier = place.tier, mods = {}}, "Tester key")
		local it = ItemType(cfg.key.itemId)
		-- the key is read back and taken again: one key per check filled the testers' bags over a long run
		local key = player:getItemById(cfg.key.itemId, true)
		local held = key ~= nil
		local bagFull = false
		if key then
			pcall(key.remove, key, 1)
		elseif inbox == true then
			-- a full bag: RF.giveKey sends the key to the inbox (live run 2026-11-01); taken from there again
			bagFull = true
			pcall(function()
				for _, i in ipairs(player:getInbox():getItems(true) or {}) do
					if i:getId() == cfg.key.itemId then
						i:remove(1)
						break
					end
				end
			end)
		else
			-- a full bag: player:addItem puts the key on the ground under the player (the engine's rule, no bug)
			local tile = Tile(player:getPosition())
			local dropped = tile and tile:getItemById(cfg.key.itemId)
			if dropped then
				bagFull = true
				pcall(dropped.remove, dropped)
			end
		end
		-- a rift is opened in a protection zone: a bot that walked to one (O592) stays; otherwise the temple, counted as a teleport
		local okZone, inZone = pcall(function()
			local tile = Tile(player:getPosition())
			return tile ~= nil and tile:hasFlag(TILESTATE_PROTECTIONZONE)
		end)
		local teleported = not (okZone and inZone)
		if teleported then
			player:teleportTo(temple(player))
		end
		tell(player, "enter", {kind = "rift", tier = place.tier, keyClientId = it and it:getClientId() or 0, held = held,
			bagFull = bagFull or nil, pos = posOf(player:getPosition()), teleported = teleported})
		return
	end
	if place.kind == "npc" then
		local npc = Creature(place.name)
		if not npc or not npc:isNpc() then
			tell(player, "enter", {kind = "npc", err = "no such NPC", name = place.name})
			return
		end
		-- four tiles out: an NPC with a stall in the hub (Archivist Odrenna's trial question counts within her range) has the
		-- 24 tiles round it taken by the other testers at times (live run 2026-11-15: 4 checks read "not in the game")
		local spot = freeNear(npc:getPosition(), nil, NPC_REACH)
		if not spot then
			tell(player, "enter", {kind = "npc", err = "no free tile", name = place.name, crowd = true,
				npcPos = posOf(npc:getPosition())})
			return
		end
		player:teleportTo(spot)
		tell(player, "enter", {kind = "npc", npc = npc:getName(), npcPos = posOf(npc:getPosition()),
			pos = posOf(player:getPosition())})
		return
	end
	local mark, count = H.pickMark(marks(), place.kind, place.n)
	local spot = mark and freeNear(Position(mark.x, mark.y, mark.z))
	if not spot then
		tell(player, "enter", {kind = place.kind, err = mark and "no free tile" or "no such place", count = count})
		return
	end
	player:teleportTo(spot)
	tell(player, "enter", {kind = place.kind, name = mark.n, count = count, pos = posOf(player:getPosition())})
end

-- !tester spellquest <state | reset | set | kill | trial | leave | complete> (H.parseSpellQuest): the line spell quests
-- (spellquest.lua) for the tester itself, on the same code the game runs: the same storages as the staff's /spellquest, a
-- credited death through ChaosSpellQuest.credit, the trial question through ChaosSpellQuest.enterTrial (needs Archivist
-- Odrenna within range: `!tester enter npc Archivist Odrenna` first), the reward through ChaosSpellQuest.complete.
-- Answers {quest, step, code, kills, fragments, need = {kills, fragments, level}, spell, learned, ...}.
-- a trial run of the tester that is not over: trials.lua finish marks it over at once and takes the player out (and
-- drops the run) in a later event, so a run still listed right after a leave is not running any more
local function trialRunning(player)
	local tr = ChaosTrials and ChaosTrials.runs and ChaosTrials.runs[player:getId()]
	return tr ~= nil and not tr.over
end

local function spellQuestState(player, extra)
	local S, Q = ChaosSpellQuest, ChaosSpellQuestCore
	local n, step, code = S.current(player)
	local data = {level = player:getLevel(), quest = n, step = step, code = code}
	local idx = Q.lineOf(player:getVocation():getId())
	if n and idx then
		local k = Q.keys(n)
		local qc = Q.quest(n)
		data.kills, data.fragments = Q.count0(player:getStorageValue(k.kills)), Q.count0(player:getStorageValue(k.fragments))
		data.pity = Q.count0(player:getStorageValue(k.pity))
		data.need = {kills = qc.kills, fragments = qc.fragments, level = qc.level}
		data.spell = Q.spellName(idx, n)
		data.learned = data.spell and player:hasLearnedSpell(data.spell) and true or false
	end
	for key, v in pairs(extra or {}) do
		data[key] = v
	end
	return data
end

function commands.spellquest(player, arg)
	local S, Q = ChaosSpellQuest, ChaosSpellQuestCore
	if not (S and Q and S.credit and S.complete and S.enterTrial) then
		tell(player, "spellquest", {err = "no spell quest system"})
		return
	end
	local a, why = H.parseSpellQuest(arg)
	if not a then
		tell(player, "spellquest", {err = why})
		return
	end
	local idx = Q.lineOf(player:getVocation():getId())
	if not idx then
		tell(player, "spellquest", {err = "no class line", code = "noline"})
		return
	end
	if a.sub == "state" then
		tell(player, "spellquest", spellQuestState(player))
	elseif a.sub == "reset" then
		for n = 1, Q.count() do
			for _, key in pairs(Q.keys(n)) do
				player:setStorageValue(key, -1)
			end
		end
		S.sync(player)
		tell(player, "spellquest", spellQuestState(player))
	elseif a.sub == "set" then
		if not Q.quest(a.quest) then
			tell(player, "spellquest", {err = "no such quest", quest = a.quest})
			return
		end
		local k = Q.keys(a.quest)
		local out = Q.applySet({mask = player:getStorageValue(k.lines), pity = player:getStorageValue(k.pity)}, idx, a.quest,
			a.step, a.kills, a.fragments)
		player:setStorageValue(k.step, out.step)
		player:setStorageValue(k.kills, out.kills)
		player:setStorageValue(k.fragments, out.fragments)
		player:setStorageValue(k.pity, out.pity)
		player:setStorageValue(k.lines, out.mask)
		player:setStorageValue(k.cooldown, 0)
		S.sync(player)
		tell(player, "spellquest", spellQuestState(player))
	elseif a.sub == "kill" then
		local weight, counted = 0, 0
		local fragments = {}
		for _ = 1, a.n do
			local before = spellQuestState(player)
			local w = S.credit(player, {boss = a.boss, monsterLevel = player:getLevel(), hunt = true, tier = "normal"})
			if w > 0 then
				counted = counted + 1
				weight = weight + w
			end
			local after = spellQuestState(player)
			if after.quest == before.quest and (after.fragments or 0) > (before.fragments or 0) then
				fragments[#fragments + 1] = after.fragments
			end
		end
		tell(player, "spellquest", spellQuestState(player, {counted = counted, weight = weight, rolled = #fragments}))
	elseif a.sub == "trial" then
		-- near before the entry: a trial that opens takes the tester into its chamber, away from Odrenna
		local near = S.archivistNear(player) ~= nil
		-- the bot comes from its hunt: the fight mark of its last hit outlives the teleport (live run 2026-11-01: "You
		-- cannot enter a trial in combat"). The rule is the game's own; the tester only waits it out at once
		if CONDITION_INFIGHT and not player:isPzLocked() then
			player:removeCondition(CONDITION_INFIGHT)
		end
		local ok, text = S.enterTrial(player)
		local running = trialRunning(player)
		tell(player, "spellquest", spellQuestState(player, {entered = ok and true or false, text = text, running = running,
			near = near}))
	elseif a.sub == "leave" then
		local left = ChaosTrials and ChaosTrials.leave and ChaosTrials.leave(player) or false
		tell(player, "spellquest", spellQuestState(player, {left = left, running = trialRunning(player)}))
	elseif a.sub == "complete" then
		local n, step, code = S.current(player)
		if code ~= "ok" or step ~= Q.STEP.TRIAL then
			tell(player, "spellquest", spellQuestState(player, {err = "the quest is not on its trial step"}))
			return
		end
		local spell = Q.spellName(idx, n)
		local gold = player:getBankBalance()
		local lines = S.complete(player, n)
		tell(player, "spellquest", spellQuestState(player, {completed = n, taught = spell,
			taughtKnown = player:hasLearnedSpell(spell) and true or false, gold = player:getBankBalance() - gold, lines = #lines}))
	end
end

-- O805: `!tester count [ID ...]`: gold, bank, available space and item counts (H.parseCount); nothing changes
function commands.count(player, arg)
	local ids, usage = H.parseCount(arg)
	if not ids then
		tell(player, "count", {err = usage})
		return
	end
	local okM, money = pcall(function() return player:getMoney() end)
	local n = {}
	for _, id in ipairs(ids) do
		local okC, c = pcall(function() return player:getItemCount(id) end)
		-- Only a successful lookup can confirm an empty stack.
		if not okC or not tonumber(c) then
			tell(player, "count", {err = "item count unavailable"})
			return
		end
		n[#n + 1] = {id = id, n = tonumber(c)}
	end
	-- Read-only: the bag command also grants supplies, unsuitable on a story walk.
	local bag = player:getSlotItem(CONST_SLOT_BACKPACK)
	tell(player, "count", {money = okM and tonumber(money) or 0, bank = player:getBankBalance(), n = n, purse = T.purseTold(player), dear = T.dearTold(player),
		free = player:getFreeCapacity(), slots = bag and bag:getCapacity() - bag:getSize() or 0})
end

T.commands = commands

local talk = TalkAction("!tester")
function talk.onSay(player, words, param)
	if not eligible(player) or not T.present() then
		return true -- a player's words are left alone (and a stopped helper does nothing)
	end
	local cmd, arg, seq = H.parseCommand(param)
	T.seq[player:getId()] = seq -- nil for a command with no number: its answers carry none
	if not cmd or not commands[cmd] then
		tell(player, "error", {err = "unknown command", param = tostring(param)})
		return false
	end
	if H.ownGold() then -- O1311: the one lock of a run on its own gold
		local p = T.purse[player:getName()]
		local allowed, why = H.ownGoldAllows(cmd, arg, p ~= nil and p.kills > p.began)
		if p and cmd == "town" then
			p.flees = p.flees + (allowed and 1 or 0)
		end
		if not allowed then
			if p then
				p.refused[cmd] = (p.refused[cmd] or 0) + 1
			end
			print("[tester-helper] " .. player:getName() .. ": " .. why)
			tell(player, "error", {err = why, cmd = cmd})
			return false
		end
	end
	local ok, err = pcall(commands[cmd], player, arg)
	if not ok then
		print("[tester-helper] " .. cmd .. ": " .. tostring(err))
		tell(player, "error", {err = tostring(err), cmd = cmd})
	end
	return false
end
talk:separator(" ")
talk:register()

-- the supplies a tester keeps: id -> number (SUPPLIES)
local WANT = {}
for _, s in ipairs(SUPPLIES) do
	WANT[s[1]] = s[2]
end

local WANT_SUPPLY = {}
for id in pairs(WANT) do
	WANT_SUPPLY[id] = true
end

-- the Everfull flasks of the model's potion tier (POTION_TIER; they never empty, one a character): -> {line = client id}, the reasons of
-- the lines not held. O1010: `levelled` gives only a flask the character's level may drink (the login and `bag`); the gear-up gives both
local function giveFlasks(player, levelled)
	local flasks, flaskWhy = {}, {}
	for line, e in pairs(tierPotions()) do
		if not levelled or (tonumber(e.level) or 0) <= player:getLevel() then
			local okC, n = pcall(function() return player:getItemCount(e.id, -1, true) end)
			local added
			if okC and (n or 0) == 0 then
				local okA, got = pcall(function() return player:addItem(e.id, 1) end)
				added = okA and got ~= nil and got ~= false
				okC, n = pcall(function() return player:getItemCount(e.id, -1, true) end)
			end
			if okC and (n or 0) > 0 then
				local it = ItemType(e.id)
				flasks[line] = it and it:getClientId() or nil
			end
			if not flasks[line] then
				flaskWhy[#flaskWhy + 1] = line .. " " .. tostring(e.id) .. " count " .. tostring(n) .. (added == false and ", addItem refused" or "")
			end
		end
	end
	return flasks, flaskWhy
end

function H.riftCombatOnly()
	return os.getenv and os.getenv("LT_MODE") == "checks" and os.getenv("LT_ONLY") == "rift_combat"
end

-- potions topped up to their number when under half of it (a tester dies about thirty times an hour and loses some).
-- O1010: also the Everfull flasks of the model's tier the level may drink (live world walk ltww6: the shield bots held stock mana
-- potions only, about 850 mana each against about 800 damage a second, and ran out in 9 to 135 minutes); -> the stacks really added
-- (a full backpack refuses them: ltww6 counted 166 "topped" restocks that put nothing in) and the stacks refused
local function topUp(player)
	if H.riftCombatOnly() or H.realCap() then -- O1340: every `bag` ends here
		return 0, 0
	end
	pcall(giveFlasks, player, true)
	local bag = player:getSlotItem(CONST_SLOT_BACKPACK)
	if not bag then
		return 0, 0
	end
	local held = {}
	for id in pairs(WANT) do
		held[id] = player:getItemCount(id)
	end
	local _, add = H.bagPlan({}, WANT, held)
	local added, refused = 0, 0
	for _, a in ipairs(add) do
		local got = bag:addItem(a.id, a.count)
		if got ~= nil and got ~= false then
			added = added + 1
		else
			refused = refused + 1
		end
	end
	return added, refused
end

-- O584: `!tester bag` keeps the drops. It tops the potions up and REPORTS the backpack (the slots, what each is worth to the Loot
-- Buyer, a piece better than the worn one, the junk to drop); the bot sells, wears and drops by the game's own packets.
-- `!tester bag wipe` is the old emptying of the loot, the last resort when the bot could not keep the bag open (a counted failure).
local BAG_SLOTS = { -- ItemType:getSlotPosition() bit -> CONST_SLOT_*; the hands stay as they are (the tester's weapon)
	{1, CONST_SLOT_HEAD}, {2, CONST_SLOT_NECKLACE}, {8, CONST_SLOT_ARMOR}, {64, CONST_SLOT_LEGS},
	{128, CONST_SLOT_FEET}, {256, CONST_SLOT_RING},
}
local COINS = {[2148] = true, [2152] = true, [2160] = true}

local function bagSlotOf(itemType)
	local bits = itemType:getSlotPosition() or 0
	for _, e in ipairs(BAG_SLOTS) do
		if math.floor(bits / e[1]) % 2 == 1 then
			return e[2]
		end
	end
	return nil
end

local function pieceScore(item, itemType)
	local function num(f)
		local ok, v = pcall(f)
		return ok and tonumber(v) or 0
	end
	local ilvl = 0
	if ChaosCrafting and ChaosCrafting.levelOf then
		ilvl = num(function() return ChaosCrafting.levelOf(item) end)
	end
	return num(function() return itemType:getArmor() end) * 10 + num(function() return itemType:getDefense() end) * 4
		+ num(function() return itemType:getAttack() end) * 2 + ilvl
end

local function priceInfo(item)
	local P = ChaosItemPrices
	if not (P and P.basePrice) then
		return 0, false
	end
	local okP, price = pcall(P.basePrice, item:getId())
	local blocked = false
	if P.saleBlock then
		local okB, why = pcall(P.saleBlock, item)
		blocked = okB and why and true or false
	end
	return okP and tonumber(price) or 0, blocked
end

local function bagRows(player, bag)
	local rows = {}
	for i = 0, bag:getSize() - 1 do
		local item = bag:getItem(i)
		if item then
			local it = ItemType(item:getId())
			local price, blocked = priceInfo(item)
			local slot = bagSlotOf(it)
			local okW, weight = pcall(function() return item:getWeight() end)
			rows[#rows + 1] = {i = i, id = item:getId(), clientId = it:getClientId(), count = item:getCount(),
				price = price, blocked = blocked, container = item:isContainer(), slot = slot,
				score = slot and pieceScore(item, it) or 0, weight = okW and tonumber(weight) or nil}
		end
	end
	local ctx = {want = WANT_SUPPLY, currency = COINS}
	for _, r in ipairs(rows) do
		r.kind = H.itemKind(r, ctx)
	end
	return rows
end

local function wornScores(player)
	local worn = {}
	for _, e in ipairs(BAG_SLOTS) do
		local item = player:getSlotItem(e[2])
		worn[e[2]] = item and pieceScore(item, ItemType(item:getId())) or 0
	end
	return worn
end

function commands.bag(player, arg)
	local mode = H.parseBag(arg)
	local bag = player:getSlotItem(CONST_SLOT_BACKPACK)
	if not mode then
		tell(player, "bag", {err = "bag takes nothing or wipe"})
		return
	end
	if not bag then
		tell(player, "bag", {err = "no backpack"})
		return
	end
	if mode == "wipe" then
		local list, rows = {}, {}
		for _, item in ipairs(bag:getItems() or {}) do
			list[#list + 1] = {id = item:getId(), count = item:getCount()}
			rows[#rows + 1] = item
		end
		local remove = H.bagPlan(list, WANT, {})
		for _, i in ipairs(remove) do
			rows[i]:remove()
		end
		local ok, added, refusedAdd = pcall(topUp, player)
		tell(player, "bag", {wiped = #remove, topped = ok and added or 0, full = ok and (refusedAdd or 0) > 0 or nil})
		return
	end
	local ok, added, refusedAdd = pcall(topUp, player)
	local rows = bagRows(player, bag)
	local report = H.bagReport(rows, wornScores(player), bag:getCapacity(), nil)
	report.topped = ok and added or 0
	report.full = ok and (refusedAdd or 0) > 0 or nil -- O1010: a potion stack the full backpack refused
	report.pos = posOf(player:getPosition())
	report.bagClientId = ItemType(bag:getId()):getClientId()
	report.gold = player:getMoney()
	local okC, free = pcall(function() return player:getFreeCapacity() end)
	report.free = okC and tonumber(free) or nil -- O840: the free capacity (the engine's unit, 1/100 oz): a purchase over it is refused
	local okP, hp, mp = pcall(function() return player:getItemCount(7618), player:getItemCount(7620) end)
	report.potions = okP and {health = hp, mana = mp} or nil -- O658: the gear-up buys what it is short of
	tell(player, "bag", report)
end

-- O584: `!tester give item | orb <key> [n] | gem | rune | charm | card`: what the crafting checks (tester_checks.py check_craft_*) work
-- on. The item is marked with a custom attribute so its backpack slot is found again; the answer names the slot, the ids and the
-- backpack's client id (to open it as container 0). Plain items: no rarity, no unique roll.
local function slotOfMarked(bag, mark)
	for i = 0, bag:getSize() - 1 do
		local item = bag:getItem(i)
		if item then
			local ok, v = pcall(function() return item:getCustomAttribute("tester_give") end)
			if ok and v == mark then
				return i, item
			end
		end
	end
	return nil
end

local giveSeq = 0

function commands.give(player, arg)
	local g = H.parseGive(arg)
	if not g then
		tell(player, "give", {err = "give takes item | orb <key> [n] | gem | rune | charm | card"})
		return
	end
	local bag = player:getSlotItem(CONST_SLOT_BACKPACK)
	if not bag then
		tell(player, "give", {err = "no backpack"})
		return
	end
	local ok, ans = pcall(function()
		local id, count, item
		if g.what == "item" then
			local K = ChaosTestKit
			local kit = K and K.kits and K.kindFor and K.kits[K.kindFor(player:getVocation():getId())]
			id = kit and kit.slots and (kit.slots[CONST_SLOT_LEFT] or kit.slots[CONST_SLOT_RIGHT])
			if not id then
				return {err = "no kit item for this class"}
			end
			local level = math.max(1, math.min(150, player:getLevel()))
			item = ChaosCrafting.createItem(id, 0, level)
		elseif g.what == "orb" then
			local orb = ChaosCrafting.orbByKey and ChaosCrafting.orbByKey[g.key]
			if not orb then
				return {err = "no orb " .. tostring(g.key)}
			end
			id, count = orb.id, g.n
		elseif g.what == "gem" then
			id, count = ChaosGems.gemId(1, 1), g.n
		elseif g.what == "rune" then
			id, count = ChaosSupports.runeId(1, 1), g.n
		elseif g.what == "charm" then
			local CH, CC, cfg = ChaosCharms, ChaosCharmsCore, ChaosCharmsConfig
			if not (CH and CH.makeItem and CC and cfg) then
				return {err = "the charm system is not loaded"}
			end
			item = CH.makeItem(CC.rollCharm(cfg, {shape = "small", rarity = 3, ilvl = 100}))
		else
			local cards = ChaosCardsCore and ChaosCardsCore.cardIds and ChaosCardsCore.cardIds()
			id, count = cards and cards[1], 1
			if not id then
				return {err = "the card system is not loaded"}
			end
		end
		if not item then
			item = Game.createItem(id, count or 1)
			if not item then
				return {err = "the item could not be made"}
			end
		end
		id = item:getId()
		local stackable = ItemType(id):isStackable()
		giveSeq = giveSeq + 1
		local mark = "m" .. giveSeq .. "_" .. tostring(player:getId())
		if not stackable then
			item:setCustomAttribute("tester_give", mark) -- a stack merges: it is found by its id instead
		end
		local rc = player:addItemEx(item, false)
		if rc ~= nil and rc ~= RETURNVALUE_NOERROR then
			return {err = "no room for the item"}
		end
		local index, put
		if stackable then
			for i = 0, bag:getSize() - 1 do
				local c = bag:getItem(i)
				if c and c:getId() == id then
					index, put = i, c
					break
				end
			end
		else
			index, put = slotOfMarked(bag, mark)
		end
		if not index then
			return {err = "the item went somewhere else than the backpack"}
		end
		local it = ItemType(put:getId())
		return {what = g.what, key = g.key, id = put:getId(), clientId = it:getClientId(), index = index, path = tostring(index),
			count = put:getCount(), bagClientId = ItemType(bag:getId()):getClientId(), level = player:getLevel()}
	end)
	tell(player, "give", ok and ans or {err = tostring(ans):sub(1, 120)})
end

-- ---------------------------------------------------------------- O582 closed test mode
-- "!tester closed": the facts the closed-mode checks read, about the tester that asks and the deployed rules: the switch, the
-- guards of every closed system (a tester against a player is refused, testers together only with the mode on), the tester's
-- guild and its side, its market realm, its arena queue and match. Reads only; nothing is changed.
function commands.closed(player)
	local K = ChaosTestersCore
	local data = {loaded = K ~= nil, on = K and K.closedOn() or false, guards = H.closedGuards(K), realm = K and K.REALM or 0}
	-- O840: every value of guildOf (id, name): `ChaosGuild and ChaosGuild.guildOf(player)` kept the id only, the name came as nil and
	-- the side with it (a tester guild read as "guild None ... side None")
	local okG, gid, gname = false, nil, nil
	if ChaosGuild and ChaosGuild.guildOf then
		okG, gid, gname = pcall(ChaosGuild.guildOf, player)
	end
	if okG and gid and gid ~= 0 then
		data.guild = {id = gid, name = gname, level = player:getGuildLevel(), side = ChaosTesters and ChaosTesters.guildSide and ChaosTesters.guildSide(gid, gname) or nil}
	end
	if ChaosBazaar and ChaosBazaar.lockOf then
		local okB, row = pcall(ChaosBazaar.lockOf, player:getGuid())
		data.bazaar = {locked = okB and row ~= nil or false} -- a listing of the character locks it (bazaar.lua)
	end
	if ChaosArena then
		data.arena = {queued = ChaosArena.isQueued(player) and true or false, inMatch = ChaosArena.isInside(player) and true or false}
	end
	if ChaosBattleground then
		data.battleground = {queued = ChaosBattleground.isQueued(player) and true or false,
			inMatch = ChaosBattleground.isInside(player) and true or false}
	end
	if ChaosPvpZone then
		data.pvp = {inside = ChaosPvpZone.isInside(player) and true or false}
	end
	tell(player, "closed", data)
end

-- ---------------------------------------------------------------- O589 the way on foot
-- the engine's own pathfinding from the tester to a position, as directions 0-7 the bot walks (a player's auto walk). minD / maxD:
-- how near to the target the walk may end (0, 1: on it or next to it; 1, 3: within reach of a monster). nil + the reason when the
-- engine has no call, no path (a wall, another floor) or an empty one
local function pathTo(player, pos, minD, maxD)
	if player:getPosition().z ~= pos.z then
		return nil, "another floor"
	end
	local ok, path = pcall(function()
		-- O991 (v74): a search distance, else the engine gives up after 100 closed nodes (H.searchDist)
		return player:getPathTo(Position(pos.x, pos.y, pos.z), minD or 0, maxD or 1, true, true, H.searchDist(posOf(player:getPosition()), pos))
	end)
	local dirs = ok and H.pathDirections(path) or {}
	if #dirs == 0 then
		return nil, "no path"
	end
	return dirs
end

-- ---------------------------------------------------------------- O840 the way to another floor
-- the facts of one tile for H.floorCandidates: a stair or a hole (the floor change flag), a ladder or a grate on it (with its client id and
-- place in the stack: the use packet), the ground (a rope spot). Read once per 32 x 32 block and kept: the map does not change.
T.floorCache = T.floorCache or {}
local FLOOR_BLOCK = 32

local function floorFacts(x, y, z)
	if x < 1 or y < 1 or z < 0 or z > 15 then
		return nil
	end
	local tile = Tile(Position(x, y, z))
	if not tile then
		return nil
	end
	local info
	local okF, change = pcall(function() return tile:hasFlag(TILESTATE_FLOORCHANGE) end)
	if okF and change then
		local okD, down = pcall(function() return TILESTATE_FLOORCHANGE_DOWN and tile:hasFlag(TILESTATE_FLOORCHANGE_DOWN) end)
		info = {change = (okD and down) and "down" or "up"}
	end
	local okG, ground = pcall(function() return tile:getGround() end)
	if okG and (type(ground) == "userdata" or type(ground) == "table") then
		local okI, gid = pcall(function() return ground:getId() end)
		if okI and gid and H.FLOOR.rope[gid] then
			local it = ItemType(gid)
			info = info or {}
			info.ground, info.cid, info.stack = gid, it and it:getClientId() or 0, 0
		end
	end
	local okL, items = pcall(function() return tile:getItems() end)
	for _, item in ipairs(okL and items or {}) do
		local okI, id = pcall(function() return item:getId() end)
		if okI and id and (H.FLOOR.ladder[id] or H.FLOOR.grate[id]) then
			local it = ItemType(id)
			local okS, index = pcall(function() return tile:getThingIndex(item) end)
			info = info or {}
			info.use, info.cid, info.stack = id, it and it:getClientId() or 0, okS and index or 1
			break
		end
	end
	return info
end

local function floorBlock(bx, by, z)
	local key = bx .. ":" .. by .. ":" .. z
	local block = T.floorCache[key]
	if block == nil then
		block = {}
		for x = bx * FLOOR_BLOCK, bx * FLOOR_BLOCK + FLOOR_BLOCK - 1 do
			for y = by * FLOOR_BLOCK, by * FLOOR_BLOCK + FLOOR_BLOCK - 1 do
				local f = floorFacts(x, y, z)
				if f then
					block[x .. "," .. y] = f
				end
			end
		end
		T.floorCache[key] = block
	end
	return block
end

local function floorTileAt(x, y, z)
	return floorBlock(math.floor(x / FLOOR_BLOCK), math.floor(y / FLOOR_BLOCK), z)[x .. "," .. y]
end

-- the walk to the nearest floor change toward dest, with the engine's path to it: dirs, via (H.floorVia) or nil
local function floorWay(player, here, dest)
	if type(ropeSpots) == "table" then
		for _, id in ipairs(ropeSpots) do
			H.FLOOR.rope[id] = true
		end
	end
	local okR, ropes = pcall(function() return player:getItemCount(H.FLOOR.ropeTool) end)
	local hasRope = okR and (ropes or 0) > 0
	local list = H.floorCandidates(floorTileAt, here, dest, H.FLOOR.radius, hasRope)
	for i, c in ipairs(list) do
		if i > H.FLOOR.tries then
			break
		end
		local dirs = {}
		if math.max(math.abs(c.x - here.x), math.abs(c.y - here.y)) > 1 then
			dirs = pathTo(player, Position(c.x, c.y, c.z), 0, 1)
		end
		if dirs then
			local walkEnd = H.pathEnd(here, dirs)
			if math.max(math.abs(c.x - walkEnd.x), math.abs(c.y - walkEnd.y)) <= 1 and not (c.how == "step" and not H.dirTo(walkEnd, c)) then
				-- Cache the map geometry, not the use packet. A creature or item
				-- can change the ladder's stack position between visits.
				local info = c.info
				if c.how == "use" then
					info = floorFacts(c.x, c.y, c.z)
					if not info or info.use ~= c.info.use then
						return nil
					end
				end
				local extra = {clientId = info.cid, stack = info.stack}
				if c.how == "rope" then
					local it = ItemType(H.FLOOR.ropeTool)
					extra.tool = it and it:getClientId() or 0
				end
				return dirs, H.floorVia(c, walkEnd, extra)
			end
		end
	end
	return nil
end

-- "!tester path <kind> [N] | npc <name> | pos X Y Z": the mark (the n-th of its kind, as `enter` takes it), the NPC or the position;
-- `here` when the tester stands next to it already. Nothing moves.
function commands.path(player, arg)
	local place, usage = H.parsePath(arg)
	if not place then
		tell(player, "path", {err = usage})
		return
	end
	local dest, name
	if place.kind == "near" then
		-- O800: the wander of a person: a free tile two to four steps away with a path to it (never a blind step into a wall)
		local here = player:getPosition()
		local pick = {}
		for _, d in ipairs(RINGS) do
			local r = math.max(math.abs(d[1]), math.abs(d[2]))
			if r >= 2 and r <= 4 then
				local p = Position(here.x + d[1], here.y + d[2], here.z)
				local tile = Tile(p)
				if tile and tile:getGround() and not tile:hasFlag(TILESTATE_BLOCKSOLID) and not tile:getTopCreature()
					and not tile:hasFlag(TILESTATE_FLOORCHANGE) and not tile:hasFlag(TILESTATE_TELEPORT) and not houseTile(tile) then
					pick[#pick + 1] = p
				end
			end
		end
		local start = #pick > 0 and math.random(#pick) or 1
		for i = 0, math.min(#pick, 6) - 1 do
			local p = pick[(start - 1 + i) % #pick + 1]
			local dirs = pathTo(player, p, 0, 0)
			if dirs and #dirs <= 8 then
				tell(player, "path", H.pathAnswer(posOf(here), posOf(p), dirs, {name = "near"}))
				return
			end
		end
		tell(player, "path", H.pathAnswer(posOf(here), posOf(here), {}, {err = "no free tile near", name = "near"}))
		return
	end
	if place.kind == "toward" then
		-- O803: one leg of a long walk: the goal itself when it is near, else a free tile about H.TOWARD.leg tiles on the way with a path to it
		local here = player:getPosition()
		local goal = {x = place.x, y = place.y, z = place.z}
		local leg, flat = goal, nil
		if here.z ~= goal.z then
			-- O840 follow-up (v58): a goal on another floor: the walk to the nearest floor change toward it, as `path pos` does (via:
			-- what the bot does there); none in reach and the goal still far: one more leg on this floor toward the goal's x, y
			local fdirs, via = floorWay(player, posOf(here), goal)
			if via then
				tell(player, "path", H.pathAnswer(posOf(here), goal, fdirs, {name = "toward", via = via}))
				return
			end
			leg = H.towardFlat(posOf(here), goal, H.FLOOR.radius)
			if not leg then
				tell(player, "path", H.pathAnswer(posOf(here), goal, {}, {err = "another floor", name = "toward"}))
				return
			end
			flat = math.max(math.abs(goal.x - here.x), math.abs(goal.y - here.y))
		end
		local seed = (player.getGuid and player:getGuid() or player:getId()) + os.time()
		for i, c in ipairs(H.towardCandidates(posOf(here), leg, seed)) do
			if i > 8 then
				break
			end
			local tile = Tile(Position(c.x, c.y, c.z))
			if tile and tile:getGround() and not tile:hasFlag(TILESTATE_BLOCKSOLID) and not tile:hasFlag(TILESTATE_TELEPORT)
				and not tile:hasFlag(TILESTATE_FLOORCHANGE) and not houseTile(tile) then
				local near = c.x == leg.x and c.y == leg.y
				local dirs = pathTo(player, Position(c.x, c.y, c.z), 0, near and 1 or 0)
				if dirs then
					tell(player, "path", H.pathAnswer(posOf(here), goal, dirs, {name = "toward", via = c, flat = flat}))
					return
				end
			end
		end
		tell(player, "path", H.pathAnswer(posOf(here), goal, {}, {err = "no path", name = "toward"}))
		return
	end
	if place.kind == "pos" then
		dest = {x = place.x, y = place.y, z = place.z}
	elseif place.kind == "npc" then
		local npc = Creature(place.name)
		if not npc or not npc:isNpc() then
			tell(player, "path", {err = "no such NPC", name = place.name})
			return
		end
		dest, name = posOf(npc:getPosition()), npc:getName()
	else
		local mark, count = H.pickMark(marks(), place.kind, place.n)
		if not mark then
			tell(player, "path", {err = "no such place", kind = place.kind, count = count})
			return
		end
		dest, name = {x = mark.x, y = mark.y, z = mark.z}, mark.n
	end
	local here = posOf(player:getPosition())
	if here.z == dest.z and math.max(math.abs(here.x - dest.x), math.abs(here.y - dest.y)) <= 1 then
		tell(player, "path", H.pathAnswer(here, dest, {}, {here = true, name = name}))
		return
	end
	if here.z ~= dest.z then
		-- O840: a goal on another floor: the walk to the nearest stair, hole, ladder, grate or rope spot toward it (via: what the bot does there)
		local fdirs, via = floorWay(player, here, dest)
		if via then
			tell(player, "path", H.pathAnswer(here, dest, fdirs, {name = name, via = via}))
			return
		end
	end
	local dirs, why = pathTo(player, dest, 0, 1)
	if not dirs and place.kind == "npc" and why == "no path" then
		-- O823: a shopkeeper behind its counter has no free tile next to it: a person talks to it across the counter (the NPC
		-- library hears within H.NPC_TALK tiles in sight). The bot stands there already, or walks to a tile in talk range
		local d = math.max(math.abs(here.x - dest.x), math.abs(here.y - dest.y))
		local okS, sight = pcall(function() return player:getPosition():isSightClear(Position(dest.x, dest.y, dest.z), true) end)
		if d <= H.NPC_TALK and (not okS or sight) then
			tell(player, "path", H.pathAnswer(here, dest, {}, {here = true, name = name, across = true}))
			return
		end
		dirs, why = pathTo(player, dest, 0, H.NPC_TALK)
	end
	if not dirs then
		tell(player, "path", H.pathAnswer(here, dest, {}, {err = why, name = name}))
		return
	end
	tell(player, "path", H.pathAnswer(here, dest, dirs, {name = name}))
end

-- ---------------------------------------------------------------- O589 the dungeons in closed test mode
-- "!tester dungeon [state | path | close]": reads ChaosDungeons.probe (what a person sees of the dungeons); `path` is the way on foot to
-- the guide's goal inside a run (the nearest monster or the boss: within reach of it); `close` ends the testers' own run of the
-- asker so the dungeon is free. Nothing here queues, moves inside or fights.
function commands.dungeon(player, arg)
	local what, usage = H.parseDungeon(arg)
	if not what then
		tell(player, "dungeon", {err = usage})
		return
	end
	local D = ChaosDungeons
	if not (D and D.probe) then
		tell(player, "dungeon", {err = "no dungeon system"})
		return
	end
	if what == "close" then
		local closed = D.testerClose and D.testerClose(player) or false
		tell(player, "dungeon", H.dungeonAnswer(D.probe(player), {closed = closed and true or false}))
		return
	end
	local probe = D.probe(player)
	if type(what) == "table" then -- O651: the TEST ONLY unlocked difficulty (a person earns it by clearing the one before)
		local got, why = nil, "no dungeon system"
		if D.testerUnlock then
			got, why = D.testerUnlock(player, what.id, what.difficulty)
		end
		tell(player, "dungeon", H.dungeonAnswer(D.probe(player), got and {unlocked = got} or {err = why}))
		return
	end
	if what == "weekly" then -- O651: the Weekly Challenge as a person sees it: the week, the theme, the boards (no tester on them)
		local WCH = ChaosWeeklyChallenge
		if not (WCH and WCH.probe) then
			tell(player, "dungeon", H.dungeonAnswer(probe, {err = "no weekly challenge"}))
			return
		end
		tell(player, "dungeon", H.dungeonAnswer(probe, {weekly = H.cutValue(WCH.probe(player), 2)}))
		return
	end
	if what == "path" then
		local goal = probe.guide and probe.guide.goal
		if not probe.inside or not goal then
			tell(player, "dungeon", H.dungeonAnswer(probe, {err = probe.inside and "no goal" or "not inside a dungeon run"}))
			return
		end
		local here = posOf(player:getPosition())
		local dirs, why = pathTo(player, goal, 1, probe.guide.reach or 3)
		if not dirs then
			tell(player, "dungeon", H.dungeonAnswer(probe, {err = why}))
			return
		end
		tell(player, "dungeon", H.dungeonAnswer(probe, {path = dirs, dist = here.z == goal.z and math.max(math.abs(here.x - goal.x),
			math.abs(here.y - goal.y)) or nil}))
		return
	end
	tell(player, "dungeon", H.dungeonAnswer(probe))
end

-- ---------------------------------------------------------------- O588 the raid in closed test mode
-- "!tester raid [state | path | portal | close]": reads ChaosRaid.probe (what a person sees of the raid); `path` is the way on foot to
-- a tile next to the entrance portal (Creature:getPathTo, the engine's own pathfinding: the bot walks it step by step); `portal` puts
-- the tester on a free tile next to the portal, as `enter` does for an NPC or a locker (when no path is found; the bot steps onto
-- the portal itself and starts the raid from its window); `close` ends the testers' own empty raid so the slot is free. Nothing
-- here opens, moves inside or fights.
function commands.raid(player, arg)
	local what, usage = H.parseRaid(arg)
	if not what then
		tell(player, "raid", {err = usage})
		return
	end
	local R = ChaosRaid
	if not (R and R.probe) then
		tell(player, "raid", {err = "no raid system"})
		return
	end
	if what == "close" then
		local closed = R.testerClose and R.testerClose(player) or false
		tell(player, "raid", H.raidAnswer(R.probe(player), {closed = closed and true or false}))
		return
	end
	if what == "path" then
		local probe = R.probe(player)
		local portal = probe.portal
		if probe.inside or not portal then
			tell(player, "raid", {err = probe.inside and "already inside the raid" or "no raid portal"})
			return
		end
		local ok, path = pcall(function()
			return player:getPathTo(Position(portal.x, portal.y, portal.z), 0, 1, true, true, H.searchDist(posOf(player:getPosition()), portal))
		end)
		local dirs = ok and H.pathDirections(path) or {}
		if #dirs == 0 then
			tell(player, "raid", {err = "no path to the raid portal"})
			return
		end
		tell(player, "raid", H.raidAnswer(probe, {path = dirs}))
		return
	end
	if what == "portal" then
		local probe = R.probe(player)
		local portal = probe.portal
		if probe.inside then
			tell(player, "raid", {err = "already inside the raid"})
			return
		end
		local spot = portal and freeNear(Position(portal.x, portal.y, portal.z), nil, 1)
		if not spot then
			tell(player, "raid", {err = "no free tile next to the raid portal"})
			return
		end
		player:teleportTo(spot)
		if not landed(player, spot) then
			tell(player, "raid", {err = "the teleport next to the raid portal was refused"})
			return
		end
	end
	tell(player, "raid", H.raidAnswer(R.probe(player)))
end

-- ---------------------------------------------------------------- O592 the siege, the guild boss and the rift
-- the way on foot to the guide's goal of a probe (mode "walk" with a goal): the answer to merge, or nil + the reason
local function goalPath(player, probe)
	local g = probe.guide
	if type(g) ~= "table" or g.mode ~= "walk" or type(g.goal) ~= "table" then
		return nil, "no goal"
	end
	local here = posOf(player:getPosition())
	local reach = type(g.reach) == "table" and g.reach or {1, 3}
	if here.z == g.goal.z and math.max(math.abs(here.x - g.goal.x), math.abs(here.y - g.goal.y)) <= math.max(reach[2] or 0, 0)
		and (reach[2] or 0) > 0 then
		return H.pathAnswer(here, g.goal, {}, {here = true})
	end
	local dirs, why = pathTo(player, g.goal, reach[1] or 0, reach[2] or 1)
	if not dirs then
		return nil, why
	end
	return H.pathAnswer(here, g.goal, dirs, nil)
end

-- the way on foot to the nearest pack monster of a rift, or to the guardian, by the steps it takes and not by the straight line: the
-- monster nearest by the straight line is often behind a wall, and another one is nearest a few steps on, so a bot walked to and fro
-- (live run 51289617880: 1690 steps, 12 kills). The stairs to another floor are searched the same way (v87: the engine's search gave the
-- Mystic of run 51306742281 no path 101 times). nil when the run is not known here or nothing can be reached on this floor
local function riftHuntPath(player, probe)
	local run = ChaosRift.runOf and ChaosRift.runOf[player:getId()]
	local g = probe.guide
	if not run or type(g) ~= "table" or (g.area ~= "pack" and g.area ~= "boss" and g.area ~= "stairs") then
		return nil
	end
	local here, goals = posOf(player:getPosition()), {}
	if g.area == "stairs" and type(g.goal) == "table" and g.goal.z == here.z then
		goals[g.goal.x .. "," .. g.goal.y] = true
	end
	for mid in pairs(g.area == "boss" and run.bossIds or g.area == "pack" and run.aliveIds or {}) do
		local m = Monster(mid)
		local at = m and m:getPosition()
		if at and at.z == here.z then
			goals[at.x .. "," .. at.y] = true
		end
	end
	if not next(goals) then
		return nil
	end
	local dirs, goal = H.walkSearch(here, function(x, y)
		local tile = Tile(Position(x, y, here.z))
		return tile and tile:getGround() and not tile:hasFlag(TILESTATE_BLOCKSOLID) and not tile:hasFlag(TILESTATE_FLOORCHANGE)
			and not tile:hasFlag(TILESTATE_TELEPORT)
	end, function(x, y) return goals[x .. "," .. y] end)
	if not dirs then
		return nil
	end
	goal.z = here.z
	return H.pathAnswer(here, goal, dirs, nil)
end

-- the way on foot to a fixed tile (a portal, the stone): next to it
local function tilePath(player, dest)
	local here = posOf(player:getPosition())
	if here.z == dest.z and math.max(math.abs(here.x - dest.x), math.abs(here.y - dest.y)) <= 1 then
		return H.pathAnswer(here, dest, {}, {here = true})
	end
	local dirs, why = pathTo(player, dest, 0, 1)
	if not dirs then
		return nil, why
	end
	return H.pathAnswer(here, dest, dirs, nil)
end

-- a free tile next to a portal, the bot put there when no path is found (the bot steps onto the portal itself)
local function stepNext(player, dest)
	local spot = freeNear(Position(dest.x, dest.y, dest.z), nil, 1)
	if not spot then
		return nil, "no free tile next to the portal"
	end
	player:teleportTo(spot)
	if not landed(player, spot) then
		return nil, "the teleport next to the portal was refused"
	end
	return true
end

-- "!tester siege [state | start | path | portal | close]": reads ChaosSiege.probe (what a person sees of the siege). `start` is the TEST ONLY
-- start of the testers' own siege of the two tester guilds (never the weekly schedule's, only with the switch on, never ahead of players:
-- ChaosSiege.startTester asks); `path` the way on foot to the portal, or inside to the gate or the obelisk; `portal` the step next to the
-- portal when there is no path; `close` ends the testers' own siege (standings and rewards, nothing stored)
function commands.siege(player, arg)
	local what, usage = H.parseSiege(arg)
	if not what then
		tell(player, "siege", {err = usage})
		return
	end
	local S = ChaosSiege
	if not (S and S.probe and S.startTester) then
		tell(player, "siege", {err = "no siege system"})
		return
	end
	if what == "start" then
		local started, why = S.startTester()
		tell(player, "siege", H.siegeAnswer(S.probe(player), {started = started and true or false,
			why = (not started) and tostring(why):sub(1, 90) or nil}))
		return
	end
	if what == "close" then
		local closed = S.testerClose and S.testerClose(player) or false
		tell(player, "siege", H.siegeAnswer(S.probe(player), {closed = closed and true or false}))
		return
	end
	local probe = S.probe(player)
	if what == "path" then
		local got, why
		if probe.inside then
			got, why = goalPath(player, probe)
		elseif probe.portal then
			got, why = tilePath(player, probe.portal)
		else
			why = probe.running and "no siege portal" or "no siege running"
		end
		tell(player, "siege", H.siegeAnswer(probe, got or {err = why}))
		return
	end
	if what == "portal" then
		if probe.inside or not probe.portal then
			tell(player, "siege", H.siegeAnswer(probe, {err = probe.inside and "already inside the siege" or "no siege portal"}))
			return
		end
		local done, why = stepNext(player, probe.portal)
		tell(player, "siege", H.siegeAnswer(S.probe(player), done and {} or {err = why}))
		return
	end
	tell(player, "siege", H.siegeAnswer(probe))
end

-- the Guild Hall Portal next to a temple (a forcefield with the hall's action id, cityportals.lua): the nearest one on the temple's floor
local function hallPortalNear(origin)
	local cfg = Chaos.guildConfig and Chaos.guildConfig.hall
	if not (cfg and cfg.ids and cfg.aid) then
		return nil
	end
	-- O1216: a world with a portal court has one, there
	local court = ChaosCityPortals and ChaosCityPortals.inCourt and ChaosCityPortals.inCourt()
	if court then
		return court.guildhall
	end
	local best, bd
	for dx = -HALL_SEARCH, HALL_SEARCH do
		for dy = -HALL_SEARCH, HALL_SEARCH do
			local tile = Tile(Position(origin.x + dx, origin.y + dy, origin.z))
			local item = tile and tile:getItemById(cfg.ids.portal)
			if item and item:getActionId() == cfg.aid.enter then
				local d = math.max(math.abs(dx), math.abs(dy))
				if not bd or d < bd then
					best, bd = {x = origin.x + dx, y = origin.y + dy, z = origin.z}, d
				end
			end
		end
	end
	return best
end

-- "!tester guildboss [state | path | hall | close]": reads ChaosGuildBoss.probe. `path` is the way on foot to the guild hall portal (outside),
-- to the Summoning Stone (in the hall) or to the guide's goal (in the arena); `hall` brings the tester into its hall as the portal does
-- (when there is no path); `close` ends the testers' own run. The window requests (buy the hall, feed the stone, summon) are the bot's own.
function commands.guildboss(player, arg)
	local what, usage = H.parseGuildBoss(arg)
	if not what then
		tell(player, "guildboss", {err = usage})
		return
	end
	local B = ChaosGuildBoss
	if not (B and B.probe) then
		tell(player, "guildboss", {err = "no guild boss system"})
		return
	end
	if what == "close" then
		local closed = B.testerClose and B.testerClose(player) or false
		tell(player, "guildboss", H.guildBossAnswer(B.probe(player), {closed = closed and true or false}))
		return
	end
	local probe = B.probe(player)
	if what == "path" then
		local got, why
		if probe.inside then
			got, why = goalPath(player, probe)
		elseif probe.hasHall and probe.inHall and probe.stone then
			got, why = tilePath(player, probe.stone)
			if got then
				got.target = "stone"
			end
		elseif probe.hasHall then
			local portal = hallPortalNear(temple(player))
			if portal then
				got, why = tilePath(player, portal)
				if got then
					got.target = "hall"
				end
			else
				why = "no guild hall portal near the temple"
			end
		else
			why = "the guild has no hall"
		end
		tell(player, "guildboss", H.guildBossAnswer(probe, got or {err = why}))
		return
	end
	if what == "hall" then
		local G = ChaosGuild
		if probe.inside or not probe.hasHall then
			tell(player, "guildboss", H.guildBossAnswer(probe, {err = probe.inside and "already inside the arena" or "the guild has no hall"}))
			return
		end
		local entered = G and G.enterHall and G.enterHall(player, true) or false
		tell(player, "guildboss", H.guildBossAnswer(B.probe(player), entered and {} or {err = "the hall could not be entered"}))
		return
	end
	tell(player, "guildboss", H.guildBossAnswer(probe))
end

-- "!tester rift [state | key [tier] | greater [g] | seal | fail | path | close]": reads ChaosRift.probe. `key` puts a key into the backpack where the bot stands (the
-- highest tier its level opens when none is named): it must be in a protection zone, as a player opening a rift must; the bot uses the key
-- itself. `path` is the way on foot to the guide's goal inside (the guardian, else the nearest pack monster of the floor); `close` ends the
-- bot's own run and takes a refunded key out of the backpack again.
function commands.rift(player, arg)
	local want, usage = H.parseRift(arg)
	if not want then
		tell(player, "rift", {err = usage})
		return
	end
	local RF, cfg, R = ChaosRift, ChaosRiftConfig, ChaosRiftCore
	if not (RF and RF.probe and RF.giveKey and cfg and cfg.key and R) then
		tell(player, "rift", {err = "no rifts on this server"})
		return
	end
	local function tierOf()
		return H.riftTierFor(player:getLevel(), cfg.maxTier or 15, function(t) return R.tierInfo(cfg, t).minLevel end)
	end
	if want.what == "close" then
		local closed = RF.testerClose and RF.testerClose(player) or false
		for _ = 1, 5 do -- the refunded key (a run whose guardian lived) is no loot of the bot's: out again
			local key = player:getItemById(cfg.key.itemId, true)
			if not key then
				break
			end
			pcall(key.remove, key, 1)
		end
		tell(player, "rift", H.riftAnswer(RF.probe(player), {closed = closed and true or false, tier = tierOf()}))
		return
	end
	local probe = RF.probe(player)
	if want.what == "key" then
		local tier = want.tier or tierOf()
		if not tier then
			tell(player, "rift", H.riftAnswer(probe, {err = "level too low for a rift", level = player:getLevel()}))
			return
		end
		if probe.inside then
			tell(player, "rift", H.riftAnswer(probe, {err = "already inside a rift"}))
			return
		end
		if not probe.pz then
			tell(player, "rift", H.riftAnswer(probe, {err = "not in a protection zone", tier = tier}))
			return
		end
		local inbox = RF.giveKey(player, {tier = tier, mods = {}}, "Tester key")
		local key = player:getItemById(cfg.key.itemId, true)
		local it = ItemType(cfg.key.itemId)
		tell(player, "rift", H.riftAnswer(RF.probe(player), {tier = tier, held = key ~= nil, keyClientId = it and it:getClientId() or 0,
			bagFull = (key == nil and inbox == true) or nil}))
		return
	end
	if want.what == "greater" then -- O671: a Greater Rift Key (tier 15 + g), used by the bot like any key
		if probe.inside then
			tell(player, "rift", H.riftAnswer(probe, {err = "already inside a rift"}))
			return
		end
		if not probe.pz then
			tell(player, "rift", H.riftAnswer(probe, {err = "not in a protection zone", greater = want.greater}))
			return
		end
		local shown, inbox
		if RF.testerGreaterKey then -- two results: no `a and f()` here, it keeps one
			shown, inbox = RF.testerGreaterKey(player, want.greater)
		end
		if not shown then
			tell(player, "rift", H.riftAnswer(probe, {err = tostring(inbox or "no Greater Rift on this server")}))
			return
		end
		local key = player:getItemById(cfg.key.itemId, true)
		local it = ItemType(cfg.key.itemId)
		tell(player, "rift", H.riftAnswer(RF.probe(player), {tier = shown, greater = want.greater, held = key ~= nil, keyClientId = it and it:getClientId() or 0,
			bagFull = (key == nil and inbox == true) or nil}))
		return
	end
	if want.what == "seal" then
		local ok, why = false, "no such helper"
		if RF.testerSeal then
			local run = RF.runOf and RF.runOf[player:getId()]
			if run and H.riftCombatOnly() then run.testerSealUsed = true end
			ok, why = RF.testerSeal(player)
		end
		tell(player, "rift", H.riftAnswer(RF.probe(player), ok and {sealing = true} or {err = tostring(why)}))
		return
	end
	if want.what == "fail" then
		local ok = RF.testerFail and RF.testerFail(player) or false
		tell(player, "rift", H.riftAnswer(RF.probe(player), ok and {failed = true} or {err = "not inside a running rift"}))
		return
	end
	if want.what == "path" then
		local got, why
		if probe.inside then
			got = riftHuntPath(player, probe)
			if not got then
				got, why = goalPath(player, probe)
			end
		else
			why = "not inside a rift"
		end
		tell(player, "rift", H.riftAnswer(probe, got or {err = why}))
		return
	end
	local itk = ItemType(cfg.key.itemId)
	local run = RF.runOf and RF.runOf[player:getId()]
	if run and H.riftCombatOnly() then
		H.riftWatch(run)
	end
	local combat = run and H.riftCombatOnly() and os.getenv("LT_WORLD") == "campaign" and {
		limit = run.limit, livesMax = run.livesMax, deaths = run.deaths, hits = run.testerHits, seal = run.testerSealUsed} or nil
	tell(player, "rift", H.riftAnswer(probe, {tier = tierOf(), keyClientId = itk and itk:getClientId() or 0, combat = combat})) -- O671: the key the bag holds is used by its client id
end

-- ---------------------------------------------------------------- O651 the pocket bosses
-- "!tester pocket [state | path | close]": reads ChaosPocketBoss.probe (the Boss Spawns window's pocket rows with their charges and boss points, the
-- arenas free against the ones kept for the players; inside the run, the boss and the guide); `path` is the engine's path to the boss; `close` is
-- the bot's own Leave button. The window's `pocketEnter` and the fight are the bot's own.
function commands.pocket(player, arg)
	local what, usage = H.parsePocket(arg)
	if not what then
		tell(player, "pocket", {err = usage})
		return
	end
	local PB = ChaosPocketBoss
	if not (PB and PB.probe) then
		tell(player, "pocket", {err = "no pocket boss system"})
		return
	end
	if what == "close" then
		local closed = PB.testerClose and PB.testerClose(player) or false
		tell(player, "pocket", H.pocketAnswer(PB.probe(player), {closed = closed and true or false}))
		return
	end
	local probe = PB.probe(player)
	if what == "path" then
		local got, why
		if probe.inside then
			got, why = goalPath(player, probe)
		else
			why = "not inside a pocket"
		end
		tell(player, "pocket", H.pocketAnswer(probe, got or {err = why}))
		return
	end
	tell(player, "pocket", H.pocketAnswer(probe))
end

-- ---------------------------------------------------------------- O651 the waystone maps walked
-- "!tester wsmap [state | enter [tier] | path | close]": reads ChaosWaystoneTiers.probe (whether a map of the band is free, inside the run, the
-- level of the monsters against the tier, the guide); `enter` is the TEST ONLY stand-in of the base device's pads and teleport (a plain run on a
-- free map, the bot on its arrival tile: a tester only, logged); `path` the engine's path to the guide's goal; `close` the bot's own way out.
function commands.wsmap(player, arg)
	local want, usage = H.parseWsMap(arg)
	if not want then
		tell(player, "wsmap", {err = usage})
		return
	end
	local WT = ChaosWaystoneTiers
	if not (WT and WT.probe and WT.testerEnter) then
		tell(player, "wsmap", {err = "no waystone system"})
		return
	end
	if want.what == "close" then
		local closed = WT.testerClose(player)
		tell(player, "wsmap", H.wsmapAnswer(WT.probe(player), {closed = closed and true or false}))
		return
	end
	if want.what == "enter" then
		local got, why = WT.testerEnter(player, want.tier)
		if not got then
			tell(player, "wsmap", H.wsmapAnswer(WT.probe(player), {err = why}))
			return
		end
		tell(player, "wsmap", H.wsmapAnswer(WT.probe(player), {entered = true, map = got.map, tier = got.tier}))
		return
	end
	local probe = WT.probe(player)
	if want.what == "path" then
		local got, why
		if probe.inside then
			got, why = goalPath(player, probe)
		else
			why = "not inside a waystone map"
		end
		tell(player, "wsmap", H.wsmapAnswer(probe, got or {err = why}))
		return
	end
	tell(player, "wsmap", H.wsmapAnswer(probe))
end

-- ---------------------------------------------------------------- O666 the waystone endgame (closed mode)
-- "!tester wsendgame": reads ChaosWaystoneEndgame.probe (tiers, the band bosses' monster types loaded, the corruption pool, the asker's atlas,
-- the onRunCleared hook). Nothing is changed.
function commands.wsendgame(player, arg)
	local EG = ChaosWaystoneEndgame
	if not (EG and EG.probe) then
		tell(player, "wsendgame", {err = "no waystone endgame"})
		return
	end
	local ok, got = pcall(EG.probe, player)
	tell(player, "wsendgame", ok and got or {err = tostring(got)})
end

-- ---------------------------------------------------------------- O595 the Infinity Tower and the Ember Descent
-- "!tester tower [state | path | close]": reads ChaosTowerRun.probe; `path` is the engine's path to the guide's goal (the nearest monster of the
-- floor, within reach of it); `close` is the Leave button without the countdown. Nothing here enters, moves inside or fights.
function commands.tower(player, arg)
	local what, usage = H.parseTower(arg)
	if not what then
		tell(player, "tower", {err = usage})
		return
	end
	local TR = ChaosTowerRun
	if not (TR and TR.probe) then
		tell(player, "tower", {err = "no tower system"})
		return
	end
	if what == "close" then
		local closed = TR.testerClose and TR.testerClose(player) or false
		tell(player, "tower", H.towerAnswer(TR.probe(player), {closed = closed and true or false}))
		return
	end
	local probe = TR.probe(player)
	if what == "path" then
		local got, why
		if probe.inside then
			got, why = goalPath(player, probe)
		else
			why = "not inside the tower"
		end
		tell(player, "tower", H.towerAnswer(probe, got or {err = why}))
		return
	end
	tell(player, "tower", H.towerAnswer(probe))
end

-- "!tester trial [state | path | close | clear [N]]" (`clear` O685, TEST ONLY: the cleared tier of a family whose trial is a puzzle the bots do not play): reads ChaosTrials.probe (the family of the vocation, the next tier and its stages, inside the stage, the
-- kills, the lives, the guardian); `path` and `close` as for the tower (`close` is the Leave button: a failed run with no cooldown)
function commands.trial(player, arg)
	local what, usage = H.parseTrial(arg)
	if not what then
		tell(player, "trial", {err = usage})
		return
	end
	local TT = ChaosTrials
	if not (TT and TT.probe) then
		tell(player, "trial", {err = "no trial system"})
		return
	end
	if what == "clear" then
		-- O685, TEST ONLY: the cleared tier of the family whose trial the bots cannot play (seals, marks), through the trials' own storage, logged
		local n = select(2, H.parseTrial(arg))
		local tier, why = nil, "no trial system"
		if TT.testerClear then
			tier, why = TT.testerClear(player, n)
		end
		if tier then
			print(string.format("[tester-helper] trial clear: %s tier %d (TEST ONLY)", player:getName(), tier))
		end
		tell(player, "trial", H.trialAnswer(TT.probe(player), tier and {set = tier} or {err = why or "refused"}))
		return
	end
	if what == "close" then
		local closed = TT.testerClose and TT.testerClose(player) or false
		tell(player, "trial", H.trialAnswer(TT.probe(player), {closed = closed and true or false}))
		return
	end
	local probe = TT.probe(player)
	if what == "path" then
		local got, why
		if probe.inside then
			got, why = goalPath(player, probe)
		else
			why = "not inside a trial"
		end
		tell(player, "trial", H.trialAnswer(probe, got or {err = why}))
		return
	end
	tell(player, "trial", H.trialAnswer(probe))
end

-- "!tester descent [state | path | close | sigil]": reads ChaosDescent.probe; `path` and `close` as for the tower; `sigil` puts an Ember Sigil
-- into the bag (outside a run only: the bot pays a second run of the day with it, as a player who bought or forged one does)
function commands.descent(player, arg)
	local what, usage = H.parseDescent(arg)
	if not what then
		tell(player, "descent", {err = usage})
		return
	end
	local D = ChaosDescent
	if not (D and D.probe) then
		tell(player, "descent", {err = "no descent system"})
		return
	end
	if what == "close" then
		local closed = D.testerClose and D.testerClose(player) or false
		tell(player, "descent", H.descentAnswer(D.probe(player), {closed = closed and true or false}))
		return
	end
	local probe = D.probe(player)
	if what == "sigil" then
		if probe.inside then
			tell(player, "descent", H.descentAnswer(probe, {err = "already inside the descent"}))
			return
		end
		local given = D.testerSigil and D.testerSigil(player) or false
		tell(player, "descent", H.descentAnswer(D.probe(player), {given = given and true or false, err = (not given) and "the sigil could not be made" or nil}))
		return
	end
	if what == "path" then
		local got, why
		if probe.inside then
			got, why = goalPath(player, probe)
		else
			why = "not inside the descent"
		end
		tell(player, "descent", H.descentAnswer(probe, got or {err = why}))
		return
	end
	tell(player, "descent", H.descentAnswer(probe))
end

-- ---------------------------------------------------------------- O599 the Ascended arenas and the Omen arenas
-- "!tester ascended [state | sigil [kind] | path | close]": reads ChaosAscended.probe; `sigil` is the TEST ONLY grant of a sigil (the highest
-- Omen the level opens, or the named kind; a tester only, logged; the bot uses it itself in a protection zone); `path` the engine's path to
-- the guide's goal inside; `close` the bot's own run (the sigil is spent, as when the time runs out).
function commands.ascended(player, arg)
	local want, usage = H.parseAscended(arg)
	if not want then
		tell(player, "ascended", {err = usage})
		return
	end
	local A = ChaosAscended
	if not (A and A.probe) then
		tell(player, "ascended", {err = "no ascended system"})
		return
	end
	if want.what == "close" then
		local closed = A.testerClose and A.testerClose(player) or false
		tell(player, "ascended", H.ascendedAnswer(A.probe(player), {closed = closed and true or false}))
		return
	end
	local probe = A.probe(player)
	if want.what == "sigil" then
		if probe.inside then
			tell(player, "ascended", H.ascendedAnswer(probe, {err = "already inside an arena"}))
			return
		end
		local inbox, kind = nil, nil
		if A.testerSigil then
			inbox, kind = A.testerSigil(player, want.kind)
		end
		if inbox == nil then
			tell(player, "ascended", H.ascendedAnswer(probe, {err = kind or "the sigil could not be made"}))
			return
		end
		tell(player, "ascended", H.ascendedAnswer(A.probe(player), {given = true, kind = kind, bagFull = inbox == true or nil}))
		return
	end
	if want.what == "path" then
		local got, why
		if probe.inside then
			got, why = goalPath(player, probe)
		else
			why = "not inside an arena"
		end
		tell(player, "ascended", H.ascendedAnswer(probe, got or {err = why}))
		return
	end
	tell(player, "ascended", H.ascendedAnswer(probe))
end

-- "!tester omen [state | key [kind] | path | close]": the omen arena is a rift slot, so it reads ChaosRift.probe (`run.omen` names the
-- kind); `key` is the TEST ONLY grant of an Omen Key (a tester only, logged; used by the bot itself in a protection zone); `close` ends the
-- bot's own run and takes a refunded key out of the backpack again.
function commands.omen(player, arg)
	local want, usage = H.parseOmen(arg)
	if not want then
		tell(player, "omen", {err = usage})
		return
	end
	local RF, cfg = ChaosRift, ChaosRiftConfig
	if not (RF and RF.probe and RF.testerOmenKey and cfg and cfg.omen) then
		tell(player, "omen", {err = "no omen arenas on this server"})
		return
	end
	local function held()
		return player:getItemById(cfg.omen.key.id, true)
	end
	if want.what == "close" then
		local closed = RF.testerClose and RF.testerClose(player) or false
		for _ = 1, 5 do
			local key = held()
			if not key then
				break
			end
			pcall(key.remove, key, 1)
		end
		tell(player, "omen", H.omenAnswer(RF.probe(player), {closed = closed and true or false}))
		return
	end
	local probe = RF.probe(player)
	if want.what == "key" then
		if probe.inside then
			tell(player, "omen", H.omenAnswer(probe, {err = "already inside a run"}))
			return
		end
		if not probe.pz then
			tell(player, "omen", H.omenAnswer(probe, {err = "not in a protection zone"}))
			return
		end
		local kind, why = RF.testerOmenKey(player, want.kind)
		if not kind then
			tell(player, "omen", H.omenAnswer(probe, {err = why}))
			return
		end
		local key = held()
		local it = ItemType(cfg.omen.key.id)
		tell(player, "omen", H.omenAnswer(RF.probe(player), {kind = kind, held = key ~= nil, keyClientId = it and it:getClientId() or 0,
			bagFull = key == nil or nil}))
		return
	end
	if want.what == "path" then
		local got, why
		if probe.inside then
			got, why = goalPath(player, probe)
		else
			why = "not inside an omen arena"
		end
		tell(player, "omen", H.omenAnswer(probe, got or {err = why}))
		return
	end
	tell(player, "omen", H.omenAnswer(probe, {level = player:getLevel(), minLevel = cfg.omen.minLevel}))
end

-- ---------------------------------------------------------------- O678 the pinnacle bosses
-- "!tester pinnacle [state | set [boss] | path | close]": reads ChaosPinnacle.probe; `set` is the TEST ONLY grant of a whole set of fragments (the highest
-- boss the level opens, or the named one; a tester only, logged); `path` the engine's path to the guide's goal inside the arena; `close` the bot's own
-- way out (the set stays spent, as when a person leaves). The Keeper's Open button is the bot's own.
function commands.pinnacle(player, arg)
	local want, usage = H.parsePinnacle(arg)
	if not want then
		tell(player, "pinnacle", {err = usage})
		return
	end
	local PN = ChaosPinnacle
	if not (PN and PN.probe) then
		tell(player, "pinnacle", {err = "no pinnacle system"})
		return
	end
	if want.what == "close" then
		local closed = PN.testerClose and PN.testerClose(player) or false
		tell(player, "pinnacle", H.pinnacleAnswer(PN.probe(player), {closed = closed and true or false}))
		return
	end
	local probe = PN.probe(player)
	if want.what == "set" then
		if probe.inside then
			tell(player, "pinnacle", H.pinnacleAnswer(probe, {err = "already inside a fight"}))
			return
		end
		local kind, why = nil, nil
		if PN.testerSet then
			kind, why = PN.testerSet(player, want.kind)
		end
		if not kind then
			tell(player, "pinnacle", H.pinnacleAnswer(probe, {err = why or "the set could not be made"}))
			return
		end
		tell(player, "pinnacle", H.pinnacleAnswer(PN.probe(player), {given = true, kind = kind}))
		return
	end
	if want.what == "path" then
		local got, why
		if probe.inside then
			got, why = goalPath(player, probe)
		else
			why = "not inside a pinnacle fight"
		end
		tell(player, "pinnacle", H.pinnacleAnswer(probe, got or {err = why}))
		return
	end
	-- O695: the damage tally of this tester. O697: `late*` is the same tally taken at the LAST event of the boss's chain (after every other event), and
	-- `ledger` the boss's own health fall against what the last event saw (boss wide, the same for every tester of the fight)
	local row = H.dealtRow(T.dealt, player:getId())
	local late = H.dealtRow(T.dealtLate, player:getId())
	row.late, row.lateHits, row.lateSummon, row.lateDot = late.boss, late.bossHits, late.summon, late.dot
	row.lateSrc, row.lateElem = late.src, late.elem -- O700: the final damage by origin and by damage type
	row.lateSrcN = late.srcN -- O706: the hits of each origin (v42)
	tell(player, "pinnacle", H.pinnacleAnswer(probe, {dealt = row, ledger = H.ledgerRow(T.bossLedger)}))
end

-- ---------------------------------------------------------------- O681 the gear of the level
-- "!tester gear [state | set]": the pieces of the equipment sets (ChaosGearSets.items.pieces) that fit the bot's class and level (H.gearPlan). `state`
-- reads what is worn and the plan. `set` is the TEST ONLY grant of the pinnacle checks (a tester only, one console line, never inside a fight): a Rare
-- piece of item level = the level for each slot of the plan, worn at once (the old piece goes to the backpack; a piece the Equip event refuses is
-- removed and the old one stays). The model's median class wears "the level's set gear" (survival_model.py, install_gear_sets.py CURVES).
local GEAR_SLOTS = {helmet = CONST_SLOT_HEAD, armor = CONST_SLOT_ARMOR, legs = CONST_SLOT_LEGS, weapon = CONST_SLOT_LEFT}
local GEAR_ORDER = {"helmet", "armor", "legs", "weapon"}
local GEAR_RARITY = 3 -- Rare: the drop the model's gear step prices (class_dps_model.py step_gear)

local function gearWorn(player)
	local worn = {}
	for _, name in ipairs(GEAR_ORDER) do
		local item = player:getSlotItem(GEAR_SLOTS[name])
		if item then
			local il = 0
			pcall(function() il = ChaosCrafting.levelOf(item) or 0 end)
			worn[name] = {id = item:getId(), il = il}
		end
	end
	return worn
end

-- "!tester loadout [cards ELEMENT | support KEY,KEY WORDS;WORDS]" (O685, TEST ONLY): what a well-built player of the level carries besides gear.
--   cards ELEMENT      the cards of the best set of the class: per spell family the character casts that has a card of the element, one card (up to
--                      the 5 slots), put in the Deck (the Deck opened: the main quest step is the player's) and turned on by the cards' own toggle
--   support KEY,KEY W  a Mythic rune of each support key socketed (ChaosSupports.socket, the window's own rule: the kind of the spell, the slots) into each
--                      spell whose words are named; a rune that does not fit is taken away again
-- An unknown subcommand answers the state: the cards that are on and the runes of the spells that carry one.
local function loadoutState(player)
	local out = {cards = {}, supports = {}}
	local C = ChaosCardsConfig
	if C and C.cards then
		for id, c in pairs(C.cards) do
			if c.storage and player:getStorageValue(c.storage) == 1 and c.kind ~= "legendary" then
				out.cards[#out.cards + 1] = {id = id, spell = c.spell, element = c.element}
			end
		end
		table.sort(out.cards, function(a, b) return a.id < b.id end)
	end
	local S = ChaosSupports
	if S and S.catalog and S.read then
		for id, info in pairs(S.catalog()) do
			local ok, sock = pcall(S.read, player, id)
			if ok and sock then
				local runes = {}
				for _, r in ipairs(sock.runes or {}) do
					if r and r > 0 then
						runes[#runes + 1] = r
					end
				end
				if #runes > 0 then
					out.supports[#out.supports + 1] = {spell = info.name, words = info.words, runes = runes}
				end
			end
		end
		table.sort(out.supports, function(a, b) return a.words < b.words end)
	end
	return out
end

local function loadoutCards(player, element)
	local C, D, S = ChaosCardsConfig, ChaosCardDeck, ChaosSupports
	if not (C and C.cards and D and D.add and ChaosCards and ChaosCards.toggle) then
		return {err = "no cards system"}
	end
	local voc, level = player:getVocation():getId(), player:getLevel()
	-- O689: a convert line is cast by the classes of ChaosCardsConfig.lineClasses (ChaosCardsCore.castsLine); the Frostfall Rune line is no
	-- attack spell of ChaosSupports.spellInfo and every class casts it, so the old spellInfo test never picked it (4 of 5 O685 bots had 2 cards)
	local Core = ChaosCardsCore
	local className = Core and Core.classNameOf and Core.classNameOf(voc)
	local function castable(card)
		if className and Core.castsLine and C.lineClasses then
			return Core.castsLine(className, card)
		end
		if not (S and S.spellInfo) then
			return false
		end
		for _, sp in ipairs(card.spells or {}) do
			local info = S.spellInfo(sp[2])
			if info and info.level <= level and (info.vocations[voc] or next(info.vocations) == nil) then
				return true
			end
		end
		return false
	end
	local byFamily, order = {}, {}
	for id, c in pairs(C.cards) do
		if c.kind == "convert" and c.element == element and castable(c) and not byFamily[c.family] then
			byFamily[c.family] = id
			order[#order + 1] = c.family
		end
	end
	table.sort(order)
	if D.unlock then
		D.unlock(player)
	end
	local picked = {}
	for _, f in ipairs(order) do
		if #picked < (C.maxActive or 5) then
			picked[#picked + 1] = byFamily[f]
		end
	end
	-- the cards that are on and not wanted go off first (a card per convert line: the highest card on decides the line's element)
	for id, c in pairs(C.cards) do
		if c.kind ~= "legendary" and c.storage and player:getStorageValue(c.storage) == 1 then
			local keep = false
			for _, w in ipairs(picked) do
				keep = keep or w == id
			end
			if not keep then
				ChaosCards.toggle(player, id)
			end
		end
	end
	local on = {}
	for _, id in ipairs(picked) do
		D.add(player, id, 1)
		if player:getStorageValue(C.cards[id].storage) ~= 1 then
			ChaosCards.toggle(player, id)
		end
		if player:getStorageValue(C.cards[id].storage) == 1 then
			on[#on + 1] = {id = id, spell = C.cards[id].spell}
		end
	end
	return {element = element, cards = on, set = #on >= ((C.sets and C.sets.need) or 3)}
end

local function loadoutSupports(player, keys, wordsList)
	local S = ChaosSupports
	local SC = S and (S.config or ChaosSupportsConfig)
	if not (S and S.catalog and S.socket and S.runeId and SC and SC.supports) then
		return {err = "no supports system"}
	end
	local idx = {}
	for i, t in ipairs(SC.supports) do
		idx[t.key] = i
	end
	local byWords = {}
	for _, info in pairs(S.catalog()) do
		byWords[info.words] = info
	end
	local out, capWas = {}, player:getCapacity()
	player:setCapacity(capWas + 1000000)
	for _, words in ipairs(wordsList) do
		local info = byWords[words]
		local row = {words = words, name = info and info.name, kind = info and info.kind, put = {}, refused = {}}
		out[#out + 1] = row
		if info then
			for _, key in ipairs(keys) do
				local typ = idx[key]
				if typ then
					local rune = S.runeId(typ, SC.levels or 5)
					local item = player:addItem(rune, 1)
					local ok, why
					if item then
						ok, why = S.socket(player, info.id, rune)
						if not ok then
							player:removeItem(rune, 1)
						end
					else
						why = "no room"
					end
					if ok then
						row.put[#row.put + 1] = key
					else
						row.refused[#row.refused + 1] = key .. ": " .. tostring(why):sub(1, 50)
					end
				end
			end
		end
	end
	player:setCapacity(capWas)
	return {supports = out}
end

function commands.loadout(player, arg)
	if ChaosPinnacle and ChaosPinnacle.isInside and ChaosPinnacle.isInside(player) then
		tell(player, "loadout", {err = "not inside a fight"})
		return
	end
	local sub, rest = tostring(arg or ""):match("^%s*(%a*)%s*(.-)%s*$")
	local ok, got
	if sub == "cards" and rest ~= "" then
		ok, got = pcall(loadoutCards, player, rest:sub(1, 1):upper() .. rest:sub(2):lower())
	elseif sub == "support" and rest ~= "" then
		local keys, words = rest:match("^([%w,]+)%s+(.+)$")
		if not keys then
			tell(player, "loadout", {err = "usage: loadout support KEY,KEY WORDS;WORDS"})
			return
		end
		local list, kl = {}, {}
		for w in words:gmatch("[^;]+") do
			list[#list + 1] = w:match("^%s*(.-)%s*$")
		end
		for k in keys:gmatch("[^,]+") do
			kl[#kl + 1] = k
		end
		ok, got = pcall(loadoutSupports, player, kl, list)
	else
		ok, got = true, nil
	end
	if not ok then
		tell(player, "loadout", {err = "loadout failed: " .. tostring(got):sub(1, 80)})
		return
	end
	if got and not got.err then
		print(string.format("[tester-helper] loadout %s: %s (TEST ONLY)", player:getName(), tostring(sub)))
	end
	local state = loadoutState(player)
	for k, v in pairs(got or {}) do
		state[k] = v
	end
	tell(player, "loadout", state)
end

-- ---------------------------------------------------------------- O693 the rest of the gear, food and the buff (TEST ONLY)
-- "!tester gear extras [R] | growth | orbs | gems [WORDS;WORDS]", "!tester food", "!tester buffs [state | learn]": what a character of the level wears,
-- carries and keeps up besides the four pieces of `gear set`. Every step is the game's own function on a piece or a spell, called by the helper (the grant
-- is the fallback, a counted one on the bot's side); none runs for a character that is not a tester, outside the closed test mode or inside a fight.
local GEAR_WORN = {
	{"head", CONST_SLOT_HEAD}, {"armor", CONST_SLOT_ARMOR}, {"legs", CONST_SLOT_LEGS}, {"feet", CONST_SLOT_FEET}, {"weapon", CONST_SLOT_LEFT},
	{"offhand", CONST_SLOT_RIGHT}, {"amulet", CONST_SLOT_NECKLACE}, {"ring", CONST_SLOT_RING}}
local EXTRA_SLOTS = {boots = CONST_SLOT_FEET, amulet = CONST_SLOT_NECKLACE, ring = CONST_SLOT_RING, offhand = CONST_SLOT_RIGHT,
	ranged = CONST_SLOT_LEFT, weapon1h = CONST_SLOT_LEFT}
local EXTRA_ORDER = {"weapon1h", "ranged", "boots", "amulet", "ring", "offhand"}

local function closedOn()
	local K = ChaosTestersCore
	local ok, on = pcall(function() return K and K.closedOn and K.closedOn() end)
	return ok and on and true or false
end

-- F3, disposable test server only. Drive the real pickup, offer and pick.
-- The fixture supplies a season, a qualifying kill underfoot and two orb
-- offers. Nothing writes the season tables, the pack and reward are real.
function commands.altar(player, arg)
	local function reply(data) tell(player, "altar", data) end
	if not closedOn() or not Chaos.isTester(player) then return reply({err = "closed tester only"}) end
	local X, cfg, S = ChaosAltar, ChaosAltarConfig, ChaosSeason
	if not X or not cfg or not cfg.enabled then return reply({err = "altar disabled"}) end
	local guid, pid = player:getGuid(), player:getId()
	local st = cfg.storage
	local function state()
		local data = {pending = X.pending[pid] ~= nil, seconds = player:getStorageValue(st.base + st.orbUntil) - os.time(),
			chance = player:getStorageValue(st.base + st.orbChance)}
		for _, pack in pairs(X.packs) do
			if pack.pid == pid and pack.guid == guid then data.key, data.count = pack.key, pack.count end
		end
		return data
	end
	if arg == "state" then return reply(state()) end
	if arg ~= "light" then return reply({err = "use light or state"}) end
	local before = state()
	if before.pending or before.key or before.seconds > 0 then return reply({err = "need a fresh tester"}) end
	for _, p in ipairs(Game.getPlayers()) do
		if not Chaos.isTester(p) then return reply({err = "testers only"}) end
	end
	local pos = player:getPosition()
	if not S or not S.rows or not S.rowAt or not ChaosPickups or ChaosPickups.blocked(player) then
		return reply({err = "need season and pickups at a hunting ground"})
	end
	local offers = {}
	for _, c in ipairs(cfg.choices) do
		if c.reward.kind == "orbs" then offers[#offers + 1] = c end
	end
	if #offers ~= 2 then return reply({err = "expected two orb offers"}) end
	local r, n = cfg.offer.radius, 0
	for _, c in ipairs(Game.getSpectators(pos, false, false, r, r, r, r)) do
		local m = c.getMonster and c:getMonster()
		if m and not m:getMaster() and m:getHealth() > 0 and not X.markOf[m:getId()] then n = n + 1 end
	end
	if n < cfg.offer.packMin then return reply({err = "no pack", nearby = n}) end
	-- One synchronous engine event. Restore even on an error, before answering
	-- the bot. No change to the deployed switch, season dates or drop rates.
	local row, at, ov, odds, choices = S.rows[guid], S.rowAt[guid], S.ov, cfg.spawn.oneIn, cfg.choices
	local now = os.time()
	local ok, err = pcall(function()
		S.ov = {[1] = {start = now - 60, finish = now + 60}}
		S.rows[guid], S.rowAt[guid] = {season = 1}, now
		cfg.spawn.oneIn, cfg.choices = 1, offers
		assert(X.active(player), "season 1 not eligible")
		X.onKill({getId = function() return -1 end, getMaster = function() end,
			getMaxHealth = function() return cfg.spawn.minMonsterHealth end},
			{getCorpseOwner = function() return pid end, getPosition = function() return pos end})
	end)
	S.rows[guid], S.rowAt[guid], S.ov, cfg.spawn.oneIn, cfg.choices = row, at, ov, odds, choices
	if not ok then return reply({err = tostring(err)}) end
	return reply(state())
end

-- true when the step may not run (the answer says why): the closed test mode is off, or the tester is inside a pinnacle fight
local function gearRefused(player, kind, extra)
	local why
	if not closedOn() then
		why = "closed test mode is off"
	elseif ChaosPinnacle and ChaosPinnacle.isInside and ChaosPinnacle.isInside(player) then
		why = "not inside a fight"
	end
	if why then
		local out = {err = why}
		for k, v in pairs(extra or {}) do
			out[k] = v
		end
		tell(player, kind, out)
		return true
	end
	return false
end

local function twoHandedItem(item)
	local ok, v = pcall(function() return ItemType(item:getId()):getSlotPosition() end)
	local bit = SLOTP_TWO_HAND or 2048
	return ok and math.floor((tonumber(v) or 0) / bit) % 2 == 1
end

-- one piece of the plan into a slot (the body of the `gear set` loop): the piece at this level and rarity worn already -> "worn"; else a new piece
-- through ChaosCrafting.createItem, the old one into the backpack (a two-handed weapon also empties the off hand); "ok", or the reason
local function grantPiece(player, bag, slot, p, rarity, level, emptyOffHand)
	local ok, why = pcall(function()
		local old = player:getSlotItem(slot)
		if old and old:getId() == p.id then
			local il, rar = 0, rarity
			pcall(function() il = ChaosCrafting.levelOf(old) or 0 end)
			pcall(function() rar = ChaosCrafting.rarityOf(old) or rar end)
			if il >= level and rar == rarity then
				return "worn" -- the piece of the plan, at this level and rarity, is on already
			end
		end
		local item
		if ChaosCrafting and ChaosCrafting.createItem then
			item = ChaosCrafting.createItem(p.id, rarity, level)
		else
			item = Game.createItem(p.id, 1)
		end
		if not item then
			return "the piece could not be made (item " .. tostring(p.id) .. " unknown)" -- O695: Game.createItem found no such item
		end
		if emptyOffHand then
			local off = player:getSlotItem(CONST_SLOT_RIGHT)
			if off and off:moveTo(bag) == false then
				item:remove()
				return "the off hand could not be emptied"
			end
		end
		if old and old:moveTo(bag) == false then
			item:remove()
			return "the worn piece could not be put away"
		end
		local rv = player:addItemEx(item, false, slot)
		if rv ~= RETURNVALUE_NOERROR then
			item:remove()
			if old and not player:getSlotItem(slot) then
				local c = old:clone()
				if player:addItemEx(c, false, slot) == RETURNVALUE_NOERROR then
					old:remove()
				else
					c:remove()
				end
			end
			return "refused (" .. tostring(rv) .. ")"
		end
		return "ok"
	end)
	return ok and why or tostring(why)
end

local function refreshMods(player)
	if ChaosItemMods and ChaosItemMods.refresh then
		pcall(ChaosItemMods.refresh, player, true)
	end
end

-- gear extras [R]: boots, amulet, ring, the off hand (shield, spellbook or quiver), the bow / crossbow / wand / rod of a class that has none in `gear set`
local function gearExtras(player, want, pieces, className, level)
	local quivers = ChaosArchery and ChaosArchery.config and ChaosArchery.config.quivers
	local plan = H.gearExtrasPlan(pieces, className, level, quivers)
	local base = H.gearPlan(pieces, className, level)
	local bag = player:getSlotItem(CONST_SLOT_BACKPACK)
	if not bag then
		tell(player, "gear", {err = "no backpack", level = level})
		return
	end
	local rarity = want.rarity or GEAR_RARITY
	local capWas = player:getCapacity()
	player:setCapacity(capWas + 10000000)
	local given, refused, skipped, ids = {}, {}, {}, {}
	local launcher = plan.ranged and (plan.ranged.kind == "bow" or plan.ranged.kind == "crossbow")
	for _, name in ipairs(EXTRA_ORDER) do
		local p = plan[name]
		local skip
		if p and name == "weapon1h" then
			local left = player:getSlotItem(CONST_SLOT_LEFT)
			if not (left and twoHandedItem(left)) then
				skip = "the weapon in hand is one-handed"
			end
		elseif p and name == "ranged" and base.weapon then
			skip = "the class has its weapon in gear set"
		elseif p and name == "offhand" and p.kind ~= "quiver" then
			local left = player:getSlotItem(CONST_SLOT_LEFT)
			if left and twoHandedItem(left) then
				skip = "a two-handed weapon is in hand"
			end
		end
		if p and skip then
			skipped[#skipped + 1] = {slot = name, why = skip}
		elseif p then
			local why = grantPiece(player, bag, EXTRA_SLOTS[name], p, rarity, level, false)
			if why == "ok" or why == "worn" then
				given[#given + 1] = name
				ids[name] = p.id
			else
				refused[#refused + 1] = {slot = name, why = tostring(why):sub(1, 60)}
			end
		end
	end
	player:setCapacity(capWas)
	refreshMods(player)
	print(string.format("[tester-helper] gear extras for %s (level %d, %s): %s%s (TEST ONLY)", player:getName(), level, className, table.concat(given, ","),
		#refused > 0 and (" refused " .. #refused) or ""))
	tell(player, "gear", {what = "extras", level = level, class = className, given = given, refused = refused, skipped = skipped, ids = ids,
		launcher = launcher and true or false, rarity = rarity})
end

-- gear growth: the weapon touch the game gives a weapon on every read and move (ChaosCrafting.upgradeItem -> growWeapon: the attack moves by the growth
-- of the item type once, the mark "chaos_wgrow" says it did); a worn weapon the helper made was touched by the equip already, this makes sure
local function gearGrowth(player, level)
	local C = ChaosCrafting
	if not (C and C.upgradeItem) then
		tell(player, "gear", {err = "no crafting system"})
		return
	end
	local rows = {}
	for _, e in ipairs(GEAR_WORN) do
		local item = player:getSlotItem(e[2])
		if item and (e[1] == "weapon" or e[1] == "offhand") then
			local attack = 0
			if ITEM_ATTRIBUTE_ATTACK then
				local okA, a = pcall(function() return item:getAttribute(ITEM_ATTRIBUTE_ATTACK) end)
				attack = okA and tonumber(a) or 0
			end
			if attack > 0 then
				local okT, changed = pcall(C.upgradeItem, item)
				local mark
				pcall(function() mark = item:getCustomAttribute(C.GROWN or "chaos_wgrow") end)
				local after = attack
				pcall(function() after = item:getAttribute(ITEM_ATTRIBUTE_ATTACK) end)
				rows[#rows + 1] = {slot = e[1], id = item:getId(), attack = after, touched = okT and changed and true or false, grown = mark ~= nil}
			end
		end
	end
	refreshMods(player)
	print(string.format("[tester-helper] gear growth for %s (level %d): %d weapon(s) (TEST ONLY)", player:getName(), level, #rows))
	tell(player, "gear", {what = "growth", level = level, weapons = rows})
end

-- gear orbs: the bench results of a geared character, through the orbs' own apply (ChaosCrafting.apply): Whetstones to H.ORB_PLAN.quality, one Orb of
-- Tempering and the Ember Orbs of H.ORB_PLAN on the worn pieces. A refusal (corrupted, nothing to raise) is counted, not an error.
local function gearOrbs(player, level)
	local C = ChaosCrafting
	if not (C and C.apply and C.orbByKey and C.orbByKey.whetstone and C.orbByKey.tempering and C.orbByKey.ember) then
		tell(player, "gear", {err = "no crafting orbs"})
		return
	end
	local plan = H.ORB_PLAN
	local applied = {whetstone = 0, tempering = 0, ember = 0}
	local refused = {}
	local pieces = {}
	for _, e in ipairs(GEAR_WORN) do
		local item = player:getSlotItem(e[2])
		if item then
			local row = {slot = e[1], id = item:getId()}
			local function use(key)
				local ok, res = C.apply(key, item)
				if ok then
					applied[key] = applied[key] + 1
				elseif #refused < 6 then
					refused[#refused + 1] = e[1] .. " " .. key .. ": " .. tostring(res):sub(1, 40)
				end
				return ok
			end
			local tries = 0
			while C.qualityOf and (C.qualityOf(item) or 0) < plan.quality and tries < plan.quality + 5 do
				tries = tries + 1
				if not use("whetstone") then
					break
				end
			end
			for _ = 1, plan.tempering do
				use("tempering")
			end
			local embers = plan.ember[e[1]] or 0
			for _ = 1, embers do
				use("ember")
			end
			row.quality = C.qualityOf and C.qualityOf(item) or nil
			pieces[#pieces + 1] = row
		end
	end
	refreshMods(player)
	print(string.format("[tester-helper] gear orbs for %s (level %d): %d whetstones, %d tempering, %d ember (TEST ONLY)", player:getName(), level,
		applied.whetstone, applied.tempering, applied.ember))
	tell(player, "gear", {what = "orbs", level = level, applied = applied, pieces = pieces, refused = refused})
end

-- the attack spells of the class (the named words, else every attack spell its vocation casts at its level), as {element = ...} rows
local function gemSpells(player, words)
	local S = ChaosSupports
	local out = {}
	if not (S and S.catalog) then
		return out
	end
	local voc, level = player:getVocation():getId(), player:getLevel()
	local want = {}
	for _, w in ipairs(words or {}) do
		want[w] = true
	end
	local named = next(want) ~= nil
	for _, info in pairs(S.catalog()) do
		if named then
			if info.words and want[tostring(info.words):lower()] then
				out[#out + 1] = {element = info.element}
			end
		elseif (info.kind == "single" or info.kind == "area") and (tonumber(info.level) or 0) <= level
			and (info.vocations and (info.vocations[voc] or next(info.vocations) == nil)) then
			out[#out + 1] = {element = info.element}
		end
	end
	return out
end

-- gear gems [WORDS;WORDS]: every worn piece gets its sockets (the most the item may have: H's note; the Orb of Sockets costs 25 coins) and the gems of
-- H.gemPlan at the best tier a drop of the level can be, through the gems' own socket rule (ChaosGems.socket: the gem is a real item, the socket is
-- filled by the game's function and the description is written again)
local function gearGems(player, want, level)
	local G = ChaosGems
	if not (G and G.socket and G.setCount and G.maxSockets and G.config and G.levelWeights and G.groupOf and G.gemId) then
		tell(player, "gear", {err = "no gems system"})
		return
	end
	local tier = H.gemTier(G.levelWeights(level))
	local element = H.gemElement(gemSpells(player, want.words))
	local capWas = player:getCapacity()
	player:setCapacity(capWas + 10000000)
	local pieces, socketed, refused = {}, 0, {}
	for _, e in ipairs(GEAR_WORN) do
		local item = player:getSlotItem(e[2])
		local max = item and G.maxSockets(item) or 0
		if item and max > 0 then
			local group = G.groupOf(item)
			if G.count(item) < max then
				G.setCount(item, max)
				pcall(G.writeDescription, item)
			end
			local plan = H.gemPlan(G.config.types, group, element, max)
			local names = {}
			for i = 1, max do
				if G.gemAt(item, i) == 0 and plan[i] then
					local gemId = G.gemId(plan[i], tier)
					local gem = player:addItem(gemId, 1)
					local ok, why = false, "no room"
					if gem then
						ok, why = G.socket(player, gem, item)
						if not ok then
							player:removeItem(gemId, 1)
						end
					end
					if ok then
						socketed = socketed + 1
					elseif #refused < 6 then
						refused[#refused + 1] = e[1] .. ": " .. tostring(why):sub(1, 50)
					end
				end
				local id = G.gemAt(item, i)
				if id > 0 then
					names[#names + 1] = G.gemName(id)
				end
			end
			pieces[#pieces + 1] = {slot = e[1], id = item:getId(), group = group, sockets = max, gems = names}
		end
	end
	player:setCapacity(capWas)
	refreshMods(player)
	print(string.format("[tester-helper] gear gems for %s (level %d, %s tier %d): %d gems (TEST ONLY)", player:getName(), level, tostring(element), tier, socketed))
	tell(player, "gear", {what = "gems", level = level, element = element, tier = tier, socketed = socketed, pieces = pieces, refused = refused})
end

-- the dispatch of the O693 steps of `!tester gear`; true when `want` was one of them
local function gearMore(player, want, pieces, className, level)
	if want.what ~= "extras" and want.what ~= "growth" and want.what ~= "orbs" and want.what ~= "gems" then
		return false
	end
	if gearRefused(player, "gear", {level = level, what = want.what}) then
		return true
	end
	local ok, err = pcall(function()
		if want.what == "extras" then
			gearExtras(player, want, pieces, className, level)
		elseif want.what == "growth" then
			gearGrowth(player, level)
		elseif want.what == "orbs" then
			gearOrbs(player, level)
		else
			gearGems(player, want, level)
		end
	end)
	if not ok then
		tell(player, "gear", {err = "gear " .. want.what .. " failed: " .. tostring(err):sub(1, 80), what = want.what})
	end
	return true
end

-- "!tester food": the Everfull Ration of the store (the store's own service puts it in the backpack: ChaosStoreFood.give) and its bites until "You are
-- full." (ChaosStoreFoodCore.bite: the ration's own rule; player:feed gives the regeneration). The Action of the ration cannot be called from Lua, so the
-- helper makes the same bites. Ownership, one ration a character, the cap of 1,200 s are the rule's.
function commands.food(player)
	if gearRefused(player, "food") then
		return
	end
	local F, K, C = ChaosStoreFood, ChaosStoreFoodCore, ChaosStoreFoodConfig
	if not (F and K and C and F.installed and F.installed() and F.owned and F.give and player.feed) then
		tell(player, "food", {err = "no ration system"})
		return
	end
	local gave
	if not F.owned(player) then
		local capWas = player:getCapacity()
		player:setCapacity(capWas + 10000)
		gave = F.give(player)
		player:setCapacity(capWas)
		if not gave then
			tell(player, "food", {err = "the ration could not be given"})
			return
		end
	end
	local bites = 0
	while bites < 30 do
		local cond = player:getCondition(CONDITION_REGENERATION, CONDITIONID_DEFAULT)
		local r = K.bite(C, {ticksMs = cond and cond:getTicks() or 0})
		if not r.ok then
			break
		end
		player:feed(r.seconds)
		bites = bites + 1
	end
	local cond = player:getCondition(CONDITION_REGENERATION, CONDITIONID_DEFAULT)
	local seconds = cond and math.floor(cond:getTicks() / 1000) or 0
	print(string.format("[tester-helper] food for %s: %d bites, %d s of regeneration (TEST ONLY)", player:getName(), bites, seconds))
	tell(player, "food", {gave = gave, bites = bites, seconds = seconds, item = C.item and C.item.id or nil})
end

-- "!tester buffs [state | learn]": the level 800 buff of the class's line (quest 2 of the line spell quests: Ironbound Oath, Unblinking Gaze, Veil of
-- Whispers, Shroud of Knives, Dirge of the Legion, Lotus Stance, Mantle of Dawn; 20 s, a cooldown of 90 s). `learn` teaches the spell (the quest is long
-- and the bots do not play it: a TEST ONLY grant); the bot casts it by its words before the fight and again when the cooldown is over.
function commands.buffs(player, arg)
	local Q = ChaosSpellQuestCore
	local sub = tostring(arg or ""):lower():match("^%s*(%a*)%s*$")
	if sub == nil or (sub ~= "" and sub ~= "state" and sub ~= "learn") then
		tell(player, "buffs", {err = "usage: buffs [state | learn]"})
		return
	end
	if sub == "learn" and gearRefused(player, "buffs") then
		return
	end
	if not (Q and Q.lineOf) then
		tell(player, "buffs", {err = "no spell quest system"})
		return
	end
	local idx, line = Q.lineOf(player:getVocation():getId())
	local name = line and line.spells and line.spells[2]
	if not (idx and name and H.isBuffSpell(name)) then
		tell(player, "buffs", {err = "no buff spell for the class", code = "noline"})
		return
	end
	local learned = player:hasLearnedSpell(name) and true or false
	if sub == "learn" then
		if not learned then
			player:learnSpell(name)
			learned = player:hasLearnedSpell(name) and true or false
			print(string.format("[tester-helper] buffs for %s: learned %s (TEST ONLY)", player:getName(), name))
		end
	end
	tell(player, "buffs", {spell = name, learned = learned, level = player:getLevel(), line = line.key})
end

function commands.gear(player, arg)
	local want, usage = H.parseGear(arg)
	if not want then
		tell(player, "gear", {err = usage})
		return
	end
	local G = ChaosGearSets
	local pieces = G and G.items and G.items.pieces
	if type(pieces) ~= "table" then
		tell(player, "gear", {err = "no equipment sets"})
		return
	end
	local level = player:getLevel()
	local className = player:getVocation():getName()
	local plan = H.gearPlan(pieces, className, level)
	local base = {level = level, class = className}
	if want.what == "state" then
		tell(player, "gear", H.gearAnswer(plan, gearWorn(player), base))
		return
	end
	if ChaosPinnacle and ChaosPinnacle.isInside and ChaosPinnacle.isInside(player) then
		tell(player, "gear", H.gearAnswer(plan, gearWorn(player), {err = "not inside a fight", level = level}))
		return
	end
	if gearMore(player, want, pieces, className, level) then
		return
	end
	local bag = player:getSlotItem(CONST_SLOT_BACKPACK)
	if not bag then
		tell(player, "gear", H.gearAnswer(plan, gearWorn(player), {err = "no backpack", level = level}))
		return
	end
	local capWas = player:getCapacity()
	player:setCapacity(capWas + 10000000) -- a piece of the level is heavy: the move is not refused for the weight
	local given, refused = {}, {}
	local ranked = H.gearRanked(pieces, className, level)
	for _, name in ipairs(GEAR_ORDER) do
		local p = plan[name]
		local slot = GEAR_SLOTS[name]
		if p then
			local why = grantPiece(player, bag, slot, p, want.rarity or GEAR_RARITY, level, name == "weapon" and p.fit == "2")
			-- O695: the best piece is an item this server does not have (the first party video: helmet and armour "could not be made"): the next best piece
			-- of the slot is tried, in order, and the slot is told with the id of the piece that was worn
			local tried, firstWhy = 1, why
			for _, alt in ipairs(ranked[name] or {}) do
				if why == "ok" or why == "worn" or not tostring(why):find("could not be made", 1, true) then
					break
				end
				if alt.id ~= p.id then
					tried = tried + 1
					why = grantPiece(player, bag, slot, alt, want.rarity or GEAR_RARITY, level, name == "weapon" and alt.fit == "2")
				end
			end
			if why == "ok" or why == "worn" then
				given[#given + 1] = name
				if tried > 1 then
					print(string.format("[tester-helper] gear set for %s: %s worn after %d tries (TEST ONLY)", player:getName(), name, tried))
				end
			else
				if tried > 1 and tostring(firstWhy):find("could not be made", 1, true) then
					why = tostring(firstWhy) .. " +" .. (tried - 1) .. " more" -- the best piece's id, and how many others failed too
				end
				refused[#refused + 1] = {slot = name, why = tostring(why):sub(1, 60)}
			end
		end
	end
	local flasks, flaskWhy = {}, {}
	if not H.riftCombatOnly() then -- v88: the F5 rift gives the gear only, its potions stay the ordinary stock
		flasks, flaskWhy = giveFlasks(player, false)
	end
	player:setCapacity(capWas)
	print(string.format("[tester-helper] gear set for %s (level %d, %s): %s%s%s", player:getName(), level, className, table.concat(given, ","),
		#refused > 0 and (" refused " .. #refused) or "", flasks.health and (" + everfull tier " .. POTION_TIER .. " potions") or ""))
	tell(player, "gear", H.gearAnswer(plan, gearWorn(player), {level = level, class = className, given = given, refused = refused,
		potions = flasks.health and {health = flasks.health, mana = flasks.mana} or nil, flaskWhy = #flaskWhy > 0 and table.concat(flaskWhy, "; "):sub(1, 90) or nil}))
end

-- ---------------------------------------------------------------- O599 the bounty board
-- "!tester bounty [state | where NAME | path]": reads ChaosBounty.probe (the contracts held, the ones a hunt mark lists, "where does monster X
-- spawn"); `path` is the engine's path to the guide's goal (the monster of the contract in sight, else its hunt). Nothing here accepts, moves
-- or fights: the window's `accept` / `abandon` and the kills are the bot's own.
function commands.bounty(player, arg)
	local want, usage = H.parseBounty(arg)
	if not want then
		tell(player, "bounty", {err = usage})
		return
	end
	local B = ChaosBounty
	if not (B and B.probe) then
		tell(player, "bounty", {err = "no bounty system"})
		return
	end
	local probe = B.probe(player, want.name)
	if want.what == "path" then
		local got, why = goalPath(player, probe)
		tell(player, "bounty", H.bountyAnswer(probe, got or {err = why}))
		return
	end
	tell(player, "bounty", H.bountyAnswer(probe))
end

-- ---------------------------------------------------------------- O599 the main quest
-- "!tester mainquest [state]": reads ChaosMainQuest.probe (the open step, its condition, progress, where to go, what a bot can play of it). The
-- bot walks (`path npc NAME`, `path pos X Y Z`), talks, kills and reads the progress itself; the quest credits the steps by play
function commands.mainquest(player, arg)
	local what, usage = H.parseMainQuest(arg)
	if not what then
		tell(player, "mainquest", {err = usage})
		return
	end
	local W = ChaosMainQuest
	if not (W and W.probe) then
		tell(player, "mainquest", {err = "no main quest system"})
		return
	end
	tell(player, "mainquest", H.mainQuestAnswer(W.probe(player)))
end

-- ---------------------------------------------------------------- O650 the Nemesis, the daily, the Chronicle, Vael, the goblin, the invasions
-- "!tester nemesis [state | born | appear | path | close]": reads ChaosNemesis.probe. `born` is the TEST ONLY birth (the type of a regular monster in
-- sight, the dice skipped), `appear` the TEST ONLY call (the warning and the arrival of a kill's roll), `path` the engine's path to its Nemesis,
-- `close` takes it and its record away. The fight is the bot's own.
function commands.nemesis(player, arg)
	local what, usage = H.parseNemesis(arg)
	if not what then
		tell(player, "nemesis", {err = usage})
		return
	end
	local NE = ChaosNemesis
	if not (NE and NE.probe) then
		tell(player, "nemesis", {err = "no nemesis system"})
		return
	end
	if what == "close" then
		local closed = NE.testerClose and NE.testerClose(player) or false
		tell(player, "nemesis", H.cutAnswer(NE.probe(player), {closed = closed and true or false}))
	elseif what == "born" or what == "appear" then
		local fn = what == "born" and NE.testerBorn or NE.testerAppear
		local ok, why = nil, "no such grant"
		if fn then
			ok, why = fn(player)
		end
		tell(player, "nemesis", H.cutAnswer(NE.probe(player), ok and {[what] = true} or {err = tostring(why or "refused")}))
	elseif what == "path" then
		local probe = NE.probe(player)
		local got, why = goalPath(player, probe)
		tell(player, "nemesis", H.cutAnswer(probe, got or {err = why}))
	else
		tell(player, "nemesis", H.cutAnswer(NE.probe(player)))
	end
end

-- "!tester daily [state]": reads ChaosDaily.probe: the daily of the account (taken, slot, `value` for the window's own "calim", the reward and how
-- many of it the bot holds). Nothing is claimed here: the claim is the window's request, sent by the bot.
function commands.daily(player, arg)
	local what, usage = H.parseDaily(arg)
	if not what then
		tell(player, "daily", {err = usage})
		return
	end
	local DY = ChaosDaily
	if not (DY and DY.probe) then
		tell(player, "daily", {err = "no daily system"})
		return
	end
	tell(player, "daily", H.cutAnswer(DY.probe(player)))
end

-- "!tester chronicle [state]": reads ChaosChronicle.probe: the season, the open chapter, `counted` (would an event of the bot enter the chapter:
-- false) and `testersListed` (testers in the books: 0). The window's `open` is the bot's own request.
function commands.chronicle(player, arg)
	local what, usage = H.parseChronicle(arg)
	if not what then
		tell(player, "chronicle", {err = usage})
		return
	end
	local X = ChaosChronicle
	if not (X and X.probe) then
		tell(player, "chronicle", {err = "no chronicle system"})
		return
	end
	tell(player, "chronicle", H.cutAnswer(X.probe(player)))
end

-- "!tester vael [state | enter | path | close]": reads ChaosMainQuestBoss.probe (the Trials' probe of the run with the door's facts). `enter` is
-- the TEST ONLY door of Vael's spell trial (a tester from level 500, logged: the quest step and the resistances left out), `path` the engine's
-- path to the guide's goal inside, `close` the Leave button. The fight is the bot's own.
function commands.vael(player, arg)
	local what, usage = H.parseVael(arg)
	if not what then
		tell(player, "vael", {err = usage})
		return
	end
	local B = ChaosMainQuestBoss
	if not (B and B.probe and B.testerEnter) then
		tell(player, "vael", {err = "no main quest boss"})
		return
	end
	local function answer(probe, extra)
		local out = H.trialAnswer(probe, extra)
		out.won, out.tries, out.door = probe.won, probe.tries, probe.door and tostring(probe.door):sub(1, 40) or nil
		return out
	end
	if what == "close" then
		local closed = ChaosTrials and ChaosTrials.testerClose and ChaosTrials.testerClose(player) or false
		tell(player, "vael", answer(B.probe(player), {closed = closed and true or false}))
	elseif what == "enter" then
		local probe = B.probe(player)
		if probe.inside then
			tell(player, "vael", answer(probe, {err = "already inside a trial"}))
			return
		end
		local ok, why = B.testerEnter(player)
		tell(player, "vael", answer(B.probe(player), ok and {entered = true} or {err = tostring(why or "refused"):sub(1, 90)}))
	elseif what == "path" then
		local probe = B.probe(player)
		local got, why
		if probe.inside then
			got, why = goalPath(player, probe)
		else
			why = "not inside the trial"
		end
		tell(player, "vael", answer(probe, got or {err = why}))
	else
		tell(player, "vael", answer(B.probe(player)))
	end
end

-- "!tester goblin [state | spawn | path | close]": reads ChaosTreasureGoblin.probe. `spawn` is a goblin of the bot's own (TEST ONLY, logged, only while
-- no player is near: only the testers can hurt it), `path` the engine's path to it, `close` takes it away. A goblin of the world is the players'.
function commands.goblin(player, arg)
	local what, usage = H.parseGoblin(arg)
	if not what then
		tell(player, "goblin", {err = usage})
		return
	end
	local TG = ChaosTreasureGoblin
	if not (TG and TG.probe and TG.testerSpawn) then
		tell(player, "goblin", {err = "no treasure goblin system"})
		return
	end
	if what == "close" then
		tell(player, "goblin", H.cutAnswer(TG.probe(player), {closed = TG.testerClose(player) and true or false}))
	elseif what == "spawn" then
		local m, why = TG.testerSpawn(player)
		tell(player, "goblin", H.cutAnswer(TG.probe(player), m and {spawned = true} or {err = tostring(why or "refused")}))
	elseif what == "path" then
		local probe = TG.probe(player)
		local got, why = goalPath(player, probe)
		tell(player, "goblin", H.cutAnswer(probe, got or {err = why}))
	else
		tell(player, "goblin", H.cutAnswer(TG.probe(player)))
	end
end

-- "!tester explode [state | run | pouch | rarity]" (O669, loot_explosion.lua testerRun / testerProbe; pouch / rarity: O749, T.o749Run below): `run` puts a loot bag of the bot's own on its tile
-- with known loot and explodes it by the real rule (gold in one stack, the items on free tiles within 2, owned by the bot); `state` reads what lies
-- within 4 tiles (the owner, the farthest ring, the tiles, what is left in a bag) and whether a stranger would be refused. The bot then asks Loot all
-- by opcode 230 and reads `state` again. TEST ONLY, a tester only, as every command of this file.
function commands.explode(player, arg)
	local what, usage = H.parseExplode(arg)
	local who = usage
	if not what then
		tell(player, "explode", {err = usage})
		return
	end
	local LE = ChaosLootExplosion
	if not (LE and LE.testerRun and LE.testerProbe and LE.testerJoin) then
		tell(player, "explode", {err = "no loot explosion"})
		return
	end
	if what == "pouch" or what == "rarity" then
		local pid = player:getId()
		T.o749Run(player, what, function(r)
			local p = Player(pid)
			if p then
				tell(p, "explode", r)
			end
		end)
		return
	end
	if what == "run" or what == "set" or what == "bag" then
		local r, why = LE.testerRun(player, what ~= "run" and what or nil)
		tell(player, "explode", r or {err = tostring(why or "refused")})
	elseif what == "join" then
		local r, why = LE.testerJoin(player, who)
		tell(player, "explode", r or {err = tostring(why or "refused")})
	else
		tell(player, "explode", LE.testerProbe(player))
	end
end

-- "!tester invasion [state | path]": reads ChaosInvasion.probe (the phase, the area and its target point, the invader nearest, `credited`: false for a
-- tester, the hits of the bot that were cancelled) and the path on foot to the guide's goal. A tester's hits on an invader are cancelled
-- (the invasion is the players'): the bot walks there and proves the rule.
function commands.invasion(player, arg)
	local what, usage = H.parseInvasion(arg)
	if not what then
		tell(player, "invasion", {err = usage})
		return
	end
	local V = ChaosInvasion
	if not (V and V.probe) then
		tell(player, "invasion", {err = "no invasion system"})
		return
	end
	local probe = V.probe(player)
	if what == "path" then
		local got, why = goalPath(player, probe)
		tell(player, "invasion", H.cutAnswer(probe, got or {err = why}))
	else
		tell(player, "invasion", H.cutAnswer(probe))
	end
end

-- ---------------------------------------------------------------- O654 the levelling journey on foot
-- "!tester journey [state | jump | hall] [keep ID] [skip ID,ID]": what a person sees on the way from the temple to the next hunt of the level
-- (H.journeyPick, the hunts of the teleport room): the hunt to go to, the temple's great teleport (`gate`), the stairs of the hall's floors,
-- the town portal beside the bot (`portal`), the depot locker next to the temple and the nearest monster. Nothing moves in `state`; the
-- walk is `!tester path pos X Y Z`. `jump` (the hunt's arrival) and `hall` (the hub next to the gate) are the TEST ONLY teleports of the
-- fallback the bot counts when the walk fails; a tester only, as every command of this file.
T.journeyCache = T.journeyCache or {}

-- the facts of a tile the journey looks for (H.journeyFind): a teleport's destination, a floor change, the action id of the town portal
local function journeyTile(x, y, z, withAid)
	if x < 1 or y < 1 or z < 0 or z > 15 then
		return nil
	end
	local tile = Tile(Position(x, y, z))
	if not tile then
		return nil
	end
	local info
	if ITEM_TYPE_TELEPORT then
		local tp = tile:getItemByType(ITEM_TYPE_TELEPORT)
		if tp and tp.getDestination then
			local ok, d = pcall(tp.getDestination, tp)
			if ok and d then
				info = {dest = posOf(d)}
			end
		end
	end
	if tile:hasFlag(TILESTATE_FLOORCHANGE) then
		info = info or {}
		info.change = (TILESTATE_FLOORCHANGE_DOWN and tile:hasFlag(TILESTATE_FLOORCHANGE_DOWN)) and "down" or "up"
	end
	if withAid then
		for _, item in ipairs(tile:getItems() or {}) do
			if item:getActionId() == H.PORTAL_AID then
				info = info or {}
				info.aid = H.PORTAL_AID
				break
			end
		end
	end
	return info
end

local function journeyKey(kind, p)
	return kind .. ":" .. p.x .. "," .. p.y .. "," .. p.z
end

local function journeyProbe(player, opts)
	local J = H.JOURNEY
	local ppos = player:getPosition()
	local pos, level, tpl = posOf(ppos), player:getLevel(), posOf(temple(player))
	local zone = H.journeyZone(pos, tpl)
	local ports = ChaosHuntTeleports and ChaosHuntTeleports.ports and ChaosHuntTeleports.ports() or {}
	local seed = player.getGuid and player:getGuid() or player:getId()
	local probe = {level = level, pos = pos, zone = zone, pick = H.journeyPick(ports, level, {keep = opts.keep, skip = opts.skip, seed = seed, near = opts.near})}
	probe.stay = probe.pick and probe.pick.stay or nil
	probe.above = probe.pick and probe.pick.above or nil
	local tile = Tile(ppos)
	probe.pz = tile ~= nil and tile:hasFlag(TILESTATE_PROTECTIONZONE) or false
	local cache = T.journeyCache
	if zone == "temple" then
		local key = journeyKey("gate", tpl)
		if cache[key] == nil then
			local found = H.journeyFind(journeyTile, tpl, 14, H.journeyIsGate)
			cache[key] = found and {x = found.x, y = found.y, z = found.z} or false
		end
		probe.gate = cache[key] or nil
		key = journeyKey("locker", tpl)
		if cache[key] == nil then
			local l = findLocker(Position(tpl.x, tpl.y, tpl.z))[1]
			local it = l and ItemType(l.id)
			cache[key] = l and {x = l.pos.x, y = l.pos.y, z = l.pos.z, cid = it and it:getClientId() or 0, sp = l.stackpos, spot = posOf(l.spot)} or false
		end
		probe.locker = cache[key] or nil
	elseif zone == "hall" then
		local key = "stairs:" .. pos.z
		if cache[key] == nil then
			local up = H.journeyFind(journeyTile, pos, 40, function(i) return H.journeyIsStairs(i, "up") end)
			local down = H.journeyFind(journeyTile, pos, 40, function(i) return H.journeyIsStairs(i, "down") end)
			cache[key] = {up = up and {x = up.x, y = up.y, z = up.z} or nil, down = down and {x = down.x, y = down.y, z = down.z} or nil}
		end
		probe.stairs = cache[key]
	end
	local near = H.journeyFind(function(x, y, z) return journeyTile(x, y, z, true) end, pos, 4, H.journeyIsPortal)
	probe.portal = near and {x = near.x, y = near.y, z = near.z} or nil
	-- O1266 (v100): the tester's own open pair, both sides (the return portal beside the temple has another action id)
	local pair = ChaosTownPortal and ChaosTownPortal.pairs and player.getGuid and ChaosTownPortal.pairs[player:getGuid()]
	probe.town = pair and {field = pair.field, back = pair.back} or nil
	if zone == "other" then
		local list, around = {}, 0
		for _, c in ipairs(Game.getSpectators(ppos, false, false, J.sight, J.sight, J.sight, J.sight) or {}) do
			if c:isMonster() and not c:getMaster() then
				list[#list + 1] = {pos = c:getPosition(), health = c:getHealth(), owned = false, id = c:getId(), c = c}
			end
		end
		local best = H.nearest(ppos, list, J.sight)
		if best then
			local p = best.pos
			probe.monster = {name = best.c:getName(), level = Chaos.monsterHuntingLevel(best.c, 0), x = p.x, y = p.y, z = p.z,
				dist = math.max(math.abs(p.x - pos.x), math.abs(p.y - pos.y))}
		end
		for _, m in ipairs(list) do
			if m.pos.z == pos.z and math.max(math.abs(m.pos.x - pos.x), math.abs(m.pos.y - pos.y)) <= J.crowd then
				around = around + 1
			end
		end
		probe.crowd = around
		local hot = H.hotSpot(level, monstersNear(ppos, J.crowd))
		probe.hot = hot and {n = tostring(hot[1]), l = hot[2]} or nil
	end
	return probe
end

function commands.journey(player, arg)
	local opts, usage = H.parseJourney(arg)
	if not opts then
		tell(player, "journey", {err = usage})
		return
	end
	local probe = journeyProbe(player, opts)
	if opts.what == "jump" or opts.what == "hall" then
		local target = opts.what == "hall" and H.HALL_DOOR or (probe.pick and not probe.pick.above and probe.pick.a)
		if not target then
			local why = (probe.pick and not probe.pick.above) and "the hunt has no known arrival (a base hunt: its teleport leads there by the map)"
				or "no hunt the level may enter"
			tell(player, "journey", H.journeyAnswer(probe, {err = why}))
			return
		end
		local spot = freeNear(Position(target.x, target.y, target.z), nil, 3)
		if not spot then
			tell(player, "journey", H.journeyAnswer(probe, {err = "no free tile at the " .. (opts.what == "hall" and "hall" or "hunt")}))
			return
		end
		player:teleportTo(spot)
		if not landed(player, spot) then
			tell(player, "journey", H.journeyAnswer(probe, {err = "the teleport was refused"}))
			return
		end
		tell(player, "journey", H.journeyAnswer(journeyProbe(player, opts), {jumped = opts.what}))
		return
	end
	tell(player, "journey", H.journeyAnswer(probe))
end

-- ---------------------------------------------------------------- O803 exploring for bugs
-- "!tester explore [RANGE] | regions": what a person standing here could walk to next: the map marks round the bot (H.exploreMarks; a hunt mark
-- with a monster far above the bot's level is marked hot), the teleports and stairs within H.EXPLORE.gates tiles (where a teleport leads, hot
-- when a monster far above the level stands there), the NPCs in sight, and the bot's own tile (ground, protection zone). `regions`: the map's
-- places by region (H.exploreRegions), once per run. Nothing moves.
local function gatesNear(player, level)
	local out, pos = {}, player:getPosition()
	local r = H.EXPLORE.gates
	for dx = -r, r do
		for dy = -r, r do
			if #out >= H.EXPLORE.gatesMax then
				return out
			end
			local info = journeyTile(pos.x + dx, pos.y + dy, pos.z)
			if info and (info.dest or info.change) then
				local g = {x = pos.x + dx, y = pos.y + dy, z = pos.z, dest = info.dest, change = info.change}
				if info.dest then
					local okH, hot = pcall(function() return H.hotSpot(level, monstersNear(Position(info.dest.x, info.dest.y, info.dest.z), HUNT_CLEAR)) end)
					g.hot = okH and hot ~= nil or nil
				end
				out[#out + 1] = g
			end
		end
	end
	return out
end

function commands.explore(player, arg)
	local opts, usage = H.parseExplore(arg)
	if not opts then
		tell(player, "explore", {err = usage})
		return
	end
	if opts.what == "regions" then
		tell(player, "explore", {regions = H.exploreRegions(marks())})
		return
	end
	local pos, level = player:getPosition(), player:getLevel()
	local list = H.exploreMarks(marks(), posOf(pos), opts.range)
	local hunts = 0
	for _, m in ipairs(list) do
		if m.k == "hunt" and hunts < 10 then
			hunts = hunts + 1
			m.hot = H.hotSpot(level, monstersNear(Position(m.x, m.y, m.z), HUNT_CHECK)) ~= nil or nil
		end
	end
	local npcs = {}
	for _, c in ipairs(Game.getSpectators(pos, false, false, 10, 10, 8, 8) or {}) do
		if c:isNpc() and #npcs < H.EXPLORE.npcs then
			npcs[#npcs + 1] = {n = c:getName(), x = c:getPosition().x, y = c:getPosition().y, z = c:getPosition().z}
		end
	end
	local tile = Tile(pos)
	tell(player, "explore", {pos = posOf(pos), level = level, marks = list, gates = gatesNear(player, level), npcs = npcs,
		ground = tile ~= nil and tile:getGround() ~= nil, pz = tile ~= nil and tile:hasFlag(TILESTATE_PROTECTIONZONE) or false})
end

-- O1053: the item a person clicks on a tile (its top thing that is an item: a door, a crate, a lever): client id and stack position
local function topUse(tile)
	local ok, got = pcall(function()
		local it = tile:getTopDownItem() or tile:getTopTopItem() or tile:getGround()
		if not it then
			return nil
		end
		local t = ItemType(it:getId())
		return {cid = t and t:getClientId() or 0, stack = tile:getThingIndex(it) or 0, id = it:getId()}
	end)
	return ok and got or nil
end


-- "!tester tile X Y Z": the facts of one tile, for the bot's verdict on a refused step or a landing (a creature in the way is no bug, a wall
-- the engine path led into is). Within 30 tiles of the bot only. Nothing moves
function commands.tile(player, arg)
	local p, usage = H.parseTile(arg)
	if not p then
		tell(player, "tile", {err = usage})
		return
	end
	local here = player:getPosition()
	if math.abs(p.z - here.z) > 1 or math.max(math.abs(p.x - here.x), math.abs(p.y - here.y)) > 30 then
		tell(player, "tile", {err = "too far", x = p.x, y = p.y, z = p.z})
		return
	end
	local tile = Tile(Position(p.x, p.y, p.z))
	if not tile then
		tell(player, "tile", {x = p.x, y = p.y, z = p.z, none = true, ground = false})
		return
	end
	local info = journeyTile(p.x, p.y, p.z) or {}
	-- run 50917783128: the kind of the creature on the tile; a player in a protection zone is walked through (Player::canWalkthrough)
	local top = tile:getTopCreature()
	local who = top and ((top:isPlayer() and "player") or (top:isNpc() and "npc") or "monster") or nil
	tell(player, "tile", {pos = posOf(here), x = p.x, y = p.y, z = p.z, ground = tile:getGround() ~= nil, solid = tile:hasFlag(TILESTATE_BLOCKSOLID) or false,
		creature = top ~= nil, who = who, house = houseTile(tile), pz = tile:hasFlag(TILESTATE_PROTECTIONZONE) or false,
		depot = (TILESTATE_DEPOT ~= nil and tile:hasFlag(TILESTATE_DEPOT)) or false,
		dest = info.dest, change = info.change, use = topUse(tile)})
end

-- O806 "!tester npcs [list [PAGE] | wallet]": the map's NPCs (Game.getNpcs when the engine has it, else the NPCs round every map mark,
-- where the towns, stalls and quest givers stand), a page at a time; `wallet` is the bot's own gold, experience and place. Nothing moves
local function allNpcs()
	local out, seen = {}, {}
	local function add(c)
		local ok, id = pcall(function() return c:getId() end)
		if ok and id and not seen[id] and c:isNpc() then
			seen[id] = true
			local p = c:getPosition()
			out[#out + 1] = {n = c:getName(), x = p.x, y = p.y, z = p.z}
		end
	end
	if Game.getNpcs then
		local ok, list = pcall(Game.getNpcs)
		if ok and type(list) == "table" then
			for _, c in ipairs(list) do add(c) end
			return out
		end
	end
	for _, m in ipairs(marks()) do
		if type(m) == "table" and tonumber(m.x) and tonumber(m.y) and tonumber(m.z) then
			for _, c in ipairs(Game.getSpectators(Position(m.x, m.y, m.z), false, false, 12, 12, 10, 10) or {}) do
				add(c)
			end
		end
	end
	return out
end

function commands.npcs(player, arg)
	local o, usage = H.parseNpcs(arg)
	if not o then
		tell(player, "npcs", {err = usage})
		return
	end
	local pos = player:getPosition()
	if o.what == "wallet" then
		local okM, money = pcall(function() return player:getMoney() end)
		local okE, exp = pcall(function() return player:getExperience() end)
		local tile = Tile(pos)
		tell(player, "npcs", {wallet = true, bank = player:getBankBalance(), money = okM and money or 0, exp = okE and exp or 0,
			level = player:getLevel(), pos = posOf(pos), ground = tile ~= nil and tile:getGround() ~= nil})
		return
	end
	local list, pages, total = H.npcPage(allNpcs(), o.page)
	tell(player, "npcs", {npcs = list, page = o.page, pages = pages, total = total, pos = posOf(pos)})
end

-- O807: "!tester house [mine | free [N] | look ID | leave]" (H.parseHouse): the facts a person sees of its own house and of the free houses of its
-- town, for the bots that buy one at the broker (Halvard Deedkeeper, the base's !buyhouse rules), walk in through its door, put a guest on its
-- list ("aleta sio"), put an item down and take it back, sleep in its bed and leave it (!leavehouse). `look ID` tells whether the bot stands in
-- that house and whether it has an owner (never who). `leave` is TEST ONLY: the bot's own house given back when its own !leavehouse failed (the
-- bot counts it as a finding and a fallback). Assumed engine API (TFS 1.4.2): Game.getHouses, House:getId/getName/getTown/getExitPosition/
-- getRent/getOwnerGuid/setOwnerGuid/getTiles/getDoors/getBeds/getAccessList/getTileCount, Player:getHouse, Tile:getHouse/getItems/getThingIndex.
local function houseFacts(house, player, full)
	local okE, e = pcall(function() return house:getExitPosition() end)
	local entry = okE and e and posOf(e) or nil
	local okT, town = pcall(function() return house:getTown() end)
	local out = {id = house:getId(), name = house:getName(), town = okT and town and town:getId() or nil, entry = entry,
		owned = (house:getOwnerGuid() or 0) > 0}
	local tiles, me = {}, player:getPosition()
	for _, tile in ipairs(house:getTiles() or {}) do
		local p = tile:getPosition()
		local top = tile:getTopCreature()
		tiles[#tiles + 1] = {x = p.x, y = p.y, z = p.z, free = tile:getGround() ~= nil and not tile:hasFlag(TILESTATE_BLOCKSOLID)
			and (top == nil or top:getId() == player:getId())}
		if p.x == me.x and p.y == me.y and p.z == me.z then
			out.inside = true
		end
	end
	out.tiles = #tiles
	out.inside = out.inside or false
	out.pos = posOf(me)
	out.spot = H.insideTile(tiles, entry)
	out.doors = {}
	for _, door in ipairs(house:getDoors() or {}) do
		local p = door:getPosition()
		local tile = Tile(p)
		local okS, sp = pcall(function() return tile:getThingIndex(door) end)
		out.doors[#out.doors + 1] = {x = p.x, y = p.y, z = p.z, cid = ItemType(door:getId()):getClientId(), sp = okS and sp or 1,
			open = tile ~= nil and not tile:hasFlag(TILESTATE_BLOCKSOLID)}
	end
	if not full then
		return out
	end
	out.beds = {}
	for _, bed in ipairs(house.getBeds and house:getBeds() or {}) do
		local p = bed:getPosition()
		local okS, sp = pcall(function() return Tile(p):getThingIndex(bed) end)
		out.beds[#out.beds + 1] = {x = p.x, y = p.y, z = p.z, cid = ItemType(bed:getId()):getClientId(), sp = okS and sp or 1}
	end
	local okG, list = pcall(function() return house:getAccessList(GUEST_LIST or 0x100) end)
	out.guests = H.houseGuests(okG and list or "")
	out.items = {}
	for _, tile in ipairs(house:getTiles() or {}) do
		for _, item in ipairs(tile:getItems() or {}) do
			local it = ItemType(item:getId())
			if #out.items < H.HOUSE_ITEMS and it:isMovable() then
				local p = item:getPosition()
				local okS, sp = pcall(function() return tile:getThingIndex(item) end)
				out.items[#out.items + 1] = {id = item:getId(), cid = it:getClientId(), x = p.x, y = p.y, z = p.z, sp = okS and sp or 1}
			end
		end
	end
	local okR, rent = pcall(function() return house:getRent() end)
	out.rent = okR and rent or nil
	local okP, period = pcall(function() return configManager.getString(configKeys.HOUSE_RENT_PERIOD) end)
	out.period = okP and period or nil
	local okQ, q = pcall(function() return db.storeQuery("SELECT `paid` FROM `houses` WHERE `id` = " .. string.format("%d", house:getId())) end)
	if okQ and q then
		out.paid = result.getNumber(q, "paid")
		result.free(q)
	end
	return out
end

local function ownHouse(player)
	local ok, house = pcall(function() return player:getHouse() end)
	return ok and house or nil
end

function commands.house(player, arg)
	local h, usage = H.parseHouse(arg)
	if not h then
		tell(player, "house", {err = usage})
		return
	end
	if h.what == "mine" then
		local house = ownHouse(player)
		tell(player, "house", house and houseFacts(house, player, true) or {none = true})
		return
	elseif h.what == "leave" then
		local house = ownHouse(player)
		if not house or house:getOwnerGuid() ~= player:getGuid() then
			tell(player, "house", {none = true})
			return
		end
		house:setOwnerGuid(0) -- TEST ONLY: the tester's own house back to the pool (its items go to the tester's inbox, as at a leave)
		tell(player, "house", {left = true, id = house:getId()})
		return
	end
	local houses = Game.getHouses and Game.getHouses() or {}
	if h.what == "look" then
		for _, house in ipairs(houses) do
			if house:getId() == h.id then
				tell(player, "house", houseFacts(house, player, false))
				return
			end
		end
		tell(player, "house", {err = "no such house", id = h.id})
		return
	end
	local okP, perSqm = pcall(function() return configManager.getNumber(configKeys.HOUSE_PRICE) end)
	perSqm = okP and tonumber(perSqm) or nil
	if not perSqm or perSqm < 0 then
		tell(player, "house", {houses = {}, off = true})
		return
	end
	local rows = {}
	for _, house in ipairs(houses) do
		local okE, e = pcall(function() return house:getExitPosition() end)
		local okT, town = pcall(function() return house:getTown() end)
		rows[#rows + 1] = {id = house:getId(), name = house:getName(), owner = house:getOwnerGuid(), town = okT and town and town:getId() or nil,
			entry = okE and e and posOf(e) or nil, tiles = house:getTileCount()}
	end
	local okW, townId = pcall(function() return player:getTown():getId() end)
	tell(player, "house", {houses = H.freeHouses(rows, okW and townId or nil, posOf(player:getPosition()), h.n, perSqm == 0 and 1000 or perSqm)})
end


-- O815 (v52): `!tester auction expire offer ID | order ID` (H.parseAuction), TEST ONLY: the tester's own active offer / buy order of the testers'
-- book expires now (expires = now), nothing else; the market's sweep (its own globalevent) closes it and gives the item or the escrow back
function commands.auction(player, arg)
	local a, usage = H.parseAuction(arg)
	if not a then
		tell(player, "auction", {err = usage})
		return
	end
	if not closedOn() then
		tell(player, "auction", {err = "closed test mode is off", kind = a.kind, id = a.id})
		return
	end
	local realm = ChaosMarketCore and ChaosMarketCore.TESTER_REALM or 900000001
	local tbl, who = "chaos_market_offers", "seller_id"
	if a.kind == "order" then
		tbl, who = "chaos_market_orders", "buyer_id"
	end
	local t = os.time()
	local where = string.format("`id` = %d AND `%s` = %d AND `realm` = %d AND `state` = 0", a.id, who, player:getGuid(), realm)
	local rows = Chaos.select(string.format("SELECT `id` FROM `%s` WHERE %s", tbl, where), {{"id", "n"}})
	if #rows ~= 1 then
		tell(player, "auction", {err = "not an active " .. a.kind .. " of this tester in the testers' book", kind = a.kind, id = a.id})
		return
	end
	db.query(string.format("UPDATE `%s` SET `expires` = %d WHERE %s AND `expires` > %d", tbl, t, where, t))
	print(string.format("[tester-helper] %s: %s %d of the testers' book expires now (TEST ONLY)", player:getName(), a.kind, a.id))
	tell(player, "auction", {what = "expire", kind = a.kind, id = a.id, at = t, sweep = 60})
end

-- "!tester pvp [state | path]": reads ChaosTesters.pvpProbe (O652): the PvP place the bot stands in, the closed switch, the foe the rules allow (a tester
-- in a place, the nearest in sight or the nearest a system lists), the hits a rule cancelled (on a player, outside a place, the switch off), the
-- arena / battleground / Marches views and `seasonListed` (testers with a row in the season ratings: 0). `path` is the engine's path to the guide's goal.
local pvpAimNow -- set where pvpAim is defined (phase 8c: `pvp aim` aims the bot at the foe tester at once, even when it has a monster as target)
function commands.pvp(player, arg)
	local what, usage = H.parsePvp(arg)
	if not what then
		tell(player, "pvp", {err = usage})
		return
	end
	local X = ChaosTesters
	if not (X and X.pvpProbe) then
		tell(player, "pvp", {err = "no PvP rules for the testers"})
		return
	end
	if what == "aim" then
		local aimed = pvpAimNow and pvpAimNow(player) or false
		tell(player, "pvp", H.cutAnswer(X.pvpProbe(player), {aimed = aimed}))
		return
	end
	local probe = X.pvpProbe(player)
	if what == "path" then
		local got, why = goalPath(player, probe)
		tell(player, "pvp", H.cutAnswer(probe, got or {err = why}))
	else
		tell(player, "pvp", H.cutAnswer(probe))
	end
end

-- "!tester boss [state | spawn | path | close | back] [NAME]": reads ChaosTestersBoss.probe (O652; NAME, O981 b: that boss, an act boss too).
-- `spawn` is a copy of a key boss for the bot (TEST ONLY, logged,
-- only while no player is near and no lair's boss spawn is near: only the testers can hurt it, no board, no kill row), `path` the engine's path to
-- it, `close` takes it away. `state` gives its telegraph marks and, when the bot stands in one, the safe tile (guide `dodge`).
function commands.boss(player, arg)
	local what, usage, which = H.parseBoss(arg)
	if not what then
		tell(player, "boss", {err = usage})
		return
	end
	local B = ChaosTestersBoss
	if not (B and B.probe and B.testerSpawn) then
		tell(player, "boss", {err = "no tester boss system"})
		return
	end
	if what == "close" then
		tell(player, "boss", H.cutAnswer(B.probe(player), {closed = B.testerClose(player) and true or false}))
	elseif what == "spawn" then
		local m, why = B.testerSpawn(player, which)
		tell(player, "boss", H.cutAnswer(B.probe(player, which), m and {spawned = true} or {err = tostring(why or "refused")}))
	elseif what == "back" then
		-- O992: back to its own copy after a flee (TEST ONLY, testers_boss.lua B.testerBack)
		local spot, why
		if B.testerBack then
			spot, why = B.testerBack(player)
		else
			why = "no boss back"
		end
		tell(player, "boss", H.cutAnswer(B.probe(player), spot and {back = true} or {err = tostring(why or "refused")}))
	elseif what == "path" then
		local probe = B.probe(player)
		local got, why = goalPath(player, probe)
		tell(player, "boss", H.cutAnswer(probe, got or {err = why}))
	else
		tell(player, "boss", H.cutAnswer(B.probe(player, which)))
	end
end

-- ---------------------------------------------------------------- O655 the class ascension and the gathering
-- "!tester ascend [state | proof | path | close]": reads ChaosAscensionQuest.probe (the stage, the proof, the trial, the choices with the class lock,
-- inside the trial the guardian and `guide`). `proof` is the TEST ONLY credit of the Proof of Strength through its own rule (a tester only, logged: a
-- rare monster does not come when a check asks), `path` the engine's path to the guardian inside, `close` the end of the bot's own trial. The talk
-- with the Oracle, the modal windows, the fight and the choice are the bot's own.
function commands.ascend(player, arg)
	local what, usage = H.parseAscend(arg)
	if not what then
		tell(player, "ascend", {err = usage})
		return
	end
	local A = ChaosAscensionQuest
	if not (A and A.probe) then
		tell(player, "ascend", {err = "no ascension quest"})
		return
	end
	if what == "close" then
		local closedNow = A.testerClose(player) and true or false -- the close first: the record shows the bot outside
		tell(player, "ascend", H.cutAnswer(A.probe(player), {closed = closedNow}))
	elseif what == "proof" then
		local ok, why = A.testerProof(player)
		tell(player, "ascend", H.cutAnswer(A.probe(player), ok and {proofed = true} or {err = tostring(why or "refused")}))
	elseif what == "path" then
		local probe = A.probe(player)
		local got, why = goalPath(player, probe)
		tell(player, "ascend", H.cutAnswer(probe, got or {err = why}))
	else
		tell(player, "ascend", H.cutAnswer(A.probe(player)))
	end
end

-- "!tester gather [state | path]": reads ChaosProfessions.probe (the tools, the materials held, the nearest ready node and `guide`) and the engine's path to
-- the node's tile. The use, the channel and the wait are the bot's own.
function commands.gather(player, arg)
	local what, usage = H.parseGather(arg)
	if not what then
		tell(player, "gather", {err = usage})
		return
	end
	local P = ChaosProfessions
	if not (P and P.probe) then
		tell(player, "gather", {err = "no professions"})
		return
	end
	local probe = P.probe(player)
	-- O840: the free capacity and each tool's weight (1/100 oz): a tool over the free capacity is refused by the broker
	local okC, free = pcall(function() return player:getFreeCapacity() end)
	probe.cap = okC and tonumber(free) or nil
	for _, b in ipairs(type(probe.buy) == "table" and probe.buy or {}) do
		local okW, w = pcall(function() return ItemType(b.id):getWeight() end)
		b.w = okW and tonumber(w) or nil
	end
	if what == "corpse" or what == "water" then
		-- O657: the way on foot to the nearest fresh corpse (the knife) or the nearest fishable water (the rod): the guide of that tool answers
		probe.guide = what == "corpse" and probe.flayGuide or probe.angleGuide
		local got, why = goalPath(player, probe)
		tell(player, "gather", H.cutAnswer(probe, got or {err = why}))
	elseif what == "path" then
		local got, why = goalPath(player, probe)
		tell(player, "gather", H.cutAnswer(probe, got or {err = why}))
	else
		tell(player, "gather", H.cutAnswer(probe))
	end
end

-- O810 "!tester craft [state | path] [CATEGORY] | count ID": the nearest base crafting table (its category, client id and stack place for the
-- use packet), the crafting skills, the gold; `path` the way on foot next to the table; `count` the bot's count of one item (a craft's product).
-- Reads only: the use of the table, the recipe list and the craft are the bot's own packets (opcode 91).
local function craftTileItems(x, y, z)
	local tile = Tile(Position(x, y, z))
	local out = {}
	for _, it in ipairs(tile and tile:getItems() or {}) do
		local okA, aid = pcall(function() return it:getActionId() end)
		if okA and H.CRAFT_AIDS[aid] then
			local itype = ItemType(it:getId())
			out[#out + 1] = {aid = aid, id = it:getId(), clientId = itype and itype:getClientId() or 0, stackpos = tile:getThingIndex(it)}
		end
	end
	local ground = tile and tile:getGround()
	if ground then
		local okA, aid = pcall(function() return ground:getActionId() end)
		if okA and H.CRAFT_AIDS[aid] then
			local itype = ItemType(ground:getId())
			out[#out + 1] = {aid = aid, id = ground:getId(), clientId = itype and itype:getClientId() or 0, stackpos = 0}
		end
	end
	return out
end

function commands.craft(player, arg)
	local q, usage = H.parseCraft(arg)
	if not q then
		tell(player, "craft", {err = usage})
		return
	end
	if q.what == "count" then
		tell(player, "craft", {id = q.id, count = player:getItemCount(q.id)})
		return
	end
	local here = posOf(player:getPosition())
	local out = {pos = here, level = player:getLevel(), money = player:getMoney(), bank = player.getBankBalance and player:getBankBalance() or nil,
		skills = {}, cat = q.cat}
	for cat, id in pairs(H.CRAFT_SKILLS) do
		local ok, v = pcall(function() return player:getEffectiveSkillLevel(id) end)
		if not ok then
			ok, v = pcall(function() return player:getSkillLevel(id) end)
		end
		out.skills[cat] = ok and tonumber(v) or nil
	end
	local t = H.craftScan(here, H.CRAFT_REACH, craftTileItems, q.cat)
	if t then
		out.table = t
		out.guide = t.d <= 1 and {mode = "use", goal = t.pos, why = "next to the " .. t.cat .. " table"}
			or {mode = "walk", goal = t.pos, reach = {1, 1}, why = "to the nearest " .. t.cat .. " table"}
	else
		out.guide = {mode = "wait", why = "no " .. (q.cat or "crafting") .. " table within " .. H.CRAFT_REACH .. " tiles (the crafting hall: path craft)"}
	end
	if q.what == "path" then
		local got, why = goalPath(player, out)
		tell(player, "craft", H.cutAnswer(out, got or {err = why}))
	else
		tell(player, "craft", H.cutAnswer(out))
	end
end

-- ---------------------------------------------------------------- O816 the roulettes and the Gambler (tester_wager.py)
-- "!tester wager [state | path AID | go AID | piece ID]" (helper v53): the levers of the roulettes (a wide scan round the temple, a slice per tick, kept
-- for the run), the tokens of each roulette the bot carries, the spins the wrap below recorded for it (drained by `state`), the way on foot to a
-- lever, the TEST ONLY step next to a lever (`go`, counted by the bot as a fallback, logged) and the item levels of a Gambler piece read back. The
-- lever, the spin and the Gambler's window are the bot's own packets; nothing here gives or takes an item or gold.
T.levers = T.levers or {} -- action id -> {aid, title, pos, clientId, stackpos}
T.spins = T.spins or {} -- player guid -> spin records not read yet
T.leverScan = T.leverScan or nil -- the running wide scan {s = H.wagerScanStart(...), at = os.time()}

local function leverItems(x, y, z)
	local tile = Tile(Position(x, y, z))
	if not tile then
		return nil
	end
	local out
	for _, it in ipairs(tile:getItems() or {}) do
		local okA, aid = pcall(function() return it:getActionId() end)
		if okA and H.ROULETTE_AIDS[aid] then
			local itype = ItemType(it:getId())
			out = out or {}
			out[#out + 1] = {aid = aid, id = it:getId(), clientId = itype and itype:getClientId() or 0, stackpos = tile:getThingIndex(it)}
		end
	end
	return out
end

local function leverScanTick()
	local sc = T.leverScan
	if not sc or sc.s.done then
		return
	end
	local ok, err = pcall(H.wagerScanStep, sc.s, H.WAGER_SCAN.perTick, leverItems, T.levers)
	if not ok then
		print("[tester-helper] O816 lever scan: " .. tostring(err))
		sc.s.done = true
		return
	end
	if sc.s.done then
		local n = 0
		for _ in pairs(T.levers) do
			n = n + 1
		end
		print("[tester-helper] O816 lever scan: " .. n .. " roulette lever(s) in " .. sc.s.tiles .. " tiles")
		return
	end
	addEvent(leverScanTick, H.WAGER_SCAN.tickMs)
end

-- the scan starts at the first `wager` of a tester and again after `retry` seconds when it found nothing
local function leverScanEnsure(player)
	local sc = T.leverScan
	if sc and (not sc.s.done or next(T.levers) ~= nil or os.time() - sc.at < H.WAGER_SCAN.retry) then
		return
	end
	local c = temple(player)
	T.leverScan = {s = H.wagerScanStart({x = c.x, y = c.y, z = c.z}), at = os.time()}
	addEvent(leverScanTick, H.WAGER_SCAN.tickMs)
end

local function heldCount(player)
	local n = 0
	local bp = player:getSlotItem(CONST_SLOT_BACKPACK)
	if bp and bp:isContainer() then
		local ok, c = pcall(function() return bp:getItemHoldingCount() end)
		n = n + (ok and tonumber(c) or 0)
	end
	local okI, inbox = pcall(function() return player:getStoreInbox() end)
	if okI and inbox then
		local ok, c = pcall(function() return inbox:getItemHoldingCount() end)
		n = n + (ok and tonumber(c) or 0)
	end
	return n
end

-- the wrap of the roulettes' reward (prizes.lua): a tester's spin is recorded, everyone else's reward runs as it is. Wrapped again after a reload of
-- prizes.lua (its functions are new then).
local function wrapPrizes()
	local P = ChaosPrizes
	if not (P and P.rouletteReward and P.give) or P.rouletteReward == T.rewardWrap then
		return
	end
	local origReward, origGive = P.rouletteReward, P.give
	T.giveWrap = function(player, id, count, charges)
		local where = origGive(player, id, count, charges)
		local c = T.capture
		if c and player and player.getId and player:getId() == c.pid then
			c.gives[#c.gives + 1] = {id = id, n = count, where = where}
		end
		return where
	end
	T.rewardWrap = function(playerId, config, position, label, drawn)
		local player = Player(playerId)
		if not (player and eligible(player)) then
			return origReward(playerId, config, position, label, drawn)
		end
		local aid = tonumber(config and config.actionId)
		local pool = ChaosRoulettePools and aid and ChaosRoulettePools[aid] or nil
		local shown
		local okT, thing = pcall(function() local tile = position and Tile(position); return tile and tile:getTopVisibleThing() end)
		if okT and thing and thing.isItem and thing:isItem() then
			shown = {id = thing:getId(), count = thing:getCount()}
		end
		if type(drawn) == "table" then -- the server's own draw (roulette_belt.lua): what the spin pays, whatever lies on the tile
			shown = {id = drawn.itemId, count = drawn.count}
		end
		local entry = shown and pool and ChaosPrizesCore and ChaosPrizesCore.entryOf(pool, shown.id) or nil
		local v = {t = os.time(), aid = aid, title = pool and pool.title or tostring(label), shown = shown, kind = entry and entry.kind or nil,
			level = player:getLevel(), money0 = player:getMoney(), held0 = heldCount(player)}
		T.capture = {pid = player:getId(), gives = {}}
		local ok, ret = pcall(origReward, playerId, config, position, label, drawn)
		v.gives, T.capture = T.capture.gives, nil
		v.ok, v.err = ok and ret and true or false, not ok and tostring(ret) or nil
		v.money1, v.held1 = player:getMoney(), heldCount(player)
		local guid = player:getGuid()
		T.spins[guid] = H.pushSpin(T.spins[guid] or {}, H.spinRecord(v))
		if not ok then
			print("[tester-helper] O816 roulette reward: " .. tostring(ret))
			return false
		end
		return ret
	end
	P.give, P.rouletteReward = T.giveWrap, T.rewardWrap
end
pcall(wrapPrizes)

local function tokensOf(player)
	local out = {}
	for aid, title in pairs(H.ROULETTE_AIDS) do
		local cfg = ChaosRoulettePools and ChaosRoulettePools[aid]
		if cfg and cfg.token and out[title] == nil then
			out[title] = {token = cfg.token, need = cfg.tokenCount or 1, n = player:getItemCount(cfg.token)}
		end
	end
	return out
end

local function piecesOf(player, id)
	local out = {}
	local function look(item)
		if item and item:getId() == id and #out < 12 then
			local C = ChaosCrafting
			local okL, il = pcall(function() return C and C.levelOf and C.levelOf(item) end)
			local okR, r = pcall(function() return C and C.rarityOf and C.rarityOf(item) end)
			local okN, rn = pcall(function() return C and C.rarityName and okR and r and r > 0 and C.rarityName(r) end)
			out[#out + 1] = {il = okL and tonumber(il) or nil, r = okR and tonumber(r) or nil, rn = okN and rn or nil}
		end
	end
	local function walk(c)
		local ok, items = pcall(function() return c:getItems(true) end)
		for _, item in ipairs(ok and items or {}) do
			look(item)
		end
	end
	local bp = player:getSlotItem(CONST_SLOT_BACKPACK)
	if bp and bp:isContainer() then
		walk(bp)
	end
	for _, f in ipairs({"getStoreInbox", "getInbox"}) do
		local ok, c = pcall(function() return player[f](player) end)
		if ok and c then
			walk(c)
		end
	end
	return out
end

function commands.wager(player, arg)
	local q, usage = H.parseWager(arg)
	if not q then
		tell(player, "wager", {err = usage})
		return
	end
	pcall(wrapPrizes)
	if q.what == "piece" then
		tell(player, "wager", {id = q.id, pieces = piecesOf(player, q.id)})
		return
	end
	leverScanEnsure(player)
	local here = posOf(player:getPosition())
	if q.what == "path" or q.what == "go" then
		local l = T.levers[q.aid]
		if not l then
			tell(player, "wager", {err = "no lever of " .. q.aid .. " known", scan = T.leverScan and not T.leverScan.s.done or nil})
			return
		end
		if q.what == "go" then
			local spot = freeNear(l.pos, nil, 2)
			if not spot then
				tell(player, "wager", {err = "no free tile next to the lever", lever = l})
				return
			end
			player:teleportTo(spot)
			print("[tester-helper] TEST ONLY: " .. player:getName() .. " put next to the " .. l.title .. " roulette lever (no walk got there)")
			tell(player, "wager", {go = true, lever = l, pos = posOf(player:getPosition()), landed = landed(player, spot)})
			return
		end
		local got, why = tilePath(player, l.pos)
		tell(player, "wager", H.cutAnswer({lever = l, pos = here}, got or {err = why}))
		return
	end
	local guid = player:getGuid()
	local spins, rest = {}, {}
	for i, r in ipairs(T.spins[guid] or {}) do -- at most 10 a read: the answer stays one short text message
		if i <= 10 then
			spins[#spins + 1] = r
		else
			rest[#rest + 1] = r
		end
	end
	T.spins[guid] = #rest > 0 and rest or nil
	local levers = {}
	for _, l in pairs(T.levers) do
		levers[#levers + 1] = l
	end
	table.sort(levers, function(a, b) return a.aid < b.aid end)
	tell(player, "wager", {v = HELPER_VERSION, pos = here, level = player:getLevel(), money = player:getMoney(),
		bank = player.getBankBalance and player:getBankBalance() or nil, tokens = tokensOf(player), levers = levers,
		nearest = H.nearestLever(T.levers, here), scan = T.leverScan and not T.leverScan.s.done or nil,
		wrapped = ChaosPrizes and ChaosPrizes.rouletteReward == T.rewardWrap or false, spins = spins})
end

-- ---------------------------------------------------------------- O657 the exercise dummy, the mount and the kill task
-- "!tester dummy [state | path | give | clear]": ChaosExercise.probe (the weapon, the dummy, the skill and its tries, `guide`), the engine's path next to the
-- dummy; `give` / `clear` are the TEST ONLY weapon (a tester only, logged). The use of the weapon on the dummy is the bot's own packet.
function commands.dummy(player, arg)
	local what, usage = H.parseDummy(arg)
	if not what then
		tell(player, "dummy", {err = usage})
		return
	end
	local E = ChaosExercise
	if not (E and E.probe and E.testerGive) then
		tell(player, "dummy", {err = "no exercise weapons"})
		return
	end
	if what == "give" then
		local ok, why = E.testerGive(player)
		tell(player, "dummy", H.cutAnswer(E.probe(player), ok and {granted = true} or {err = tostring(why or "refused")}))
	elseif what == "clear" then
		local n = E.testerClear(player)
		tell(player, "dummy", H.cutAnswer(E.probe(player), {cleared = n}))
	elseif what == "path" then
		local probe = E.probe(player)
		local got, why = goalPath(player, probe)
		tell(player, "dummy", H.cutAnswer(probe, got or {err = why}))
	else
		tell(player, "dummy", H.cutAnswer(E.probe(player)))
	end
end

-- "!tester task [state | where NAME | path]": ChaosBestiary.probe (the kill tasks held, the monster to hunt, the guide); `where NAME` is the bounty
-- board's "where does it spawn" (ChaosBounty.probe), `path` the engine's path to the guide's goal. Nothing here accepts, moves or fights.
function commands.task(player, arg)
	local want, usage = H.parseTask(arg)
	if not want then
		tell(player, "task", {err = usage})
		return
	end
	local X = ChaosBestiary
	if not (X and X.probe) then
		tell(player, "task", {err = "no bestiary"})
		return
	end
	if want.what == "where" then
		local B = ChaosBounty
		local probe = B and B.probe and B.probe(player, want.name)
		tell(player, "task", H.bountyAnswer({where = probe and probe.where, pos = player:getPosition(), level = player:getLevel()}))
		return
	end
	local probe = X.probe(player)
	if want.what == "path" then
		local got, why = goalPath(player, probe)
		tell(player, "task", H.cutAnswer(probe, got or {err = why}))
		return
	end
	tell(player, "task", H.cutAnswer(probe))
end

-- "!tester mount [state | give | clear]": the mount as a person sees it: mounted or not (the outfit's mount), the speed, the base speed, whether the
-- tile is a protection zone (a mount is refused there), the mount given. `give` is a TEST ONLY mount (the cheapest free one of the store's list:
-- Player:addMount, set as the current mount; a tester only, logged), `clear` dismounts and takes the given mount back. The toggle is the bot's own
-- packet (0xD4), the same a click on the mount button sends.
local mountGiven = {}
-- O660: this engine (TFS 1.4.2) has Player:addMount / removeMount / hasMount and no setCurrentMount / getCurrentMount / toggleMount in Lua; the
-- current mount is the player storage the engine reads itself (const.h PSTRG_MOUNTS_CURRENTMOUNT = PSTRG_RESERVED_RANGE_START + 2001 + 10)
-- O823: Lua may read that key but never write it (luaPlayerSetStorageValue: "Accessing reserved range", 311 log lines a run): the helper
-- only tames the mount; the engine sets the current mount itself when the bot sends the outfit packet (0xD3) with the mount's client id
-- (`look` in the answer; Game::playerChangeOutfit), and clears it at removeMount (Player::untameMount)
local MOUNT_CURRENT = 10002011
local function mountState(player)
	local tile = Tile(player:getPosition())
	local out = {pz = tile ~= nil and tile:hasFlag(TILESTATE_PROTECTIONZONE) or false, level = player:getLevel()}
	local okO, outfit = pcall(function() return player:getOutfit() end)
	out.lookMount = okO and type(outfit) == "table" and tonumber(outfit.lookMount) or 0
	out.mounted = out.lookMount ~= 0
	out.speed = player:getSpeed()
	local okB, base = pcall(function() return player:getBaseSpeed() end)
	out.baseSpeed = okB and base or nil
	local okC, cur = pcall(function() return player:getStorageValue(MOUNT_CURRENT) end)
	out.current = okC and tonumber(cur) or nil
	out.granted = mountGiven[player:getId()]
	-- O832: a fight moves the speed by itself (the out-of-combat speed of the charms goes at the first hit and comes back after it), so the
	-- bot reads the fight state with the speed: a speed that moved with it is not the mount's
	local okF, fight = pcall(function()
		if Chaos and Chaos.inCombat then
			return Chaos.inCombat(player)
		end
		return player:isPzLocked() or player:hasCondition(CONDITION_INFIGHT)
	end)
	out.inFight = okF and fight and true or false
	return out
end

function commands.mount(player, arg)
	local what, usage = H.parseMount(arg)
	if not what then
		tell(player, "mount", {err = usage})
		return
	end
	if what == "give" then
		local okS, shop = pcall(dofile, "data/scripts/chaos/shop_cosmetics.lua")
		local pick = H.pickMount(okS and type(shop) == "table" and shop.mounts or nil)
		if not pick then
			tell(player, "mount", {err = "no mount in the store's list"})
			return
		end
		local ok, err = pcall(function()
			if not player:hasMount(pick.id) then
				player:addMount(pick.id)
			end
		end)
		if not ok then
			tell(player, "mount", {err = "the engine refused the mount: " .. tostring(err):gsub("^.-:%d+: ", ""):sub(1, 80)}) -- O660: the words of the error, not the script path
			return
		end
		mountGiven[player:getId()] = pick.id
		print(string.format("[tester-helper] %s: TEST ONLY mount %d (%s) given", player:getName(), pick.id, pick.name))
		tell(player, "mount", H.cutAnswer(mountState(player), {name = pick.name, look = tonumber(pick.clientid) or nil}))
	elseif what == "clear" then
		local id = mountGiven[player:getId()]
		pcall(function() player:toggleMount(false) end)
		if id then
			pcall(function() player:removeMount(id) end)
			mountGiven[player:getId()] = nil
		end
		tell(player, "mount", H.cutAnswer(mountState(player), {cleared = id and true or false}))
	else
		tell(player, "mount", H.cutAnswer(mountState(player)))
	end
end

-- ---------------------------------------------------------------- O86 / O110 probes: summons, party, cursed chest
-- plain tables for H.targetKind / H.summonAnomalies
local function sideOf(c)
	if not c then
		return nil
	end
	local t = {id = c:getId(), isPlayer = c:isPlayer()}
	if not t.isPlayer then
		local m = c.getMaster and c:getMaster()
		if m and m:isPlayer() then
			t.ownerId = m:getId()
			c = m
		end
	end
	local party = c.getParty and c:getParty()
	local leader = party and party.getLeader and party:getLeader()
	if leader then
		t.partyLeaderId = leader:getId()
	end
	return t
end

local function summonSnapshot(player)
	local owner = sideOf(player)
	local snap = {who = player:getName(), ownerTarget = H.targetKind(owner, sideOf(player:getTarget())), summons = {}}
	for _, sm in ipairs(player:getSummons() or {}) do
		local row = {name = sm:getName(), id = sm:getId(), target = H.targetKind(owner, sideOf(sm:getTarget()))}
		local list = sm.getTargetList and sm:getTargetList() or {}
		row.listed = #list
		local allies = 0
		for _, c in ipairs(list) do
			-- the owner's side only: another player outside the party is an opponent in PvP (stock), not an ally
			local kind = H.targetKind(owner, sideOf(c))
			if kind == "owner" or kind == "ally" or kind == "summon" then
				allies = allies + 1
			end
		end
		row.listedAllies = allies
		snap.summons[#snap.summons + 1] = row
	end
	return snap
end

-- !tester pet: the first pet species of pets_config.lua for the tester (ChaosPets.grant, source "staff", quiet), so the
-- pets check has a pet to call out; a pet the tester owns already stays as it is
function commands.pet(player)
	local P, cfg = ChaosPets, ChaosPetsConfig
	local first = cfg and cfg.species and cfg.species[1]
	if not (P and P.grant and P.owns and first) then
		tell(player, "pet", {err = "no pet system"})
		return
	end
	local had = P.owns(player, first.key)
	local ok, why = true, nil
	if not had then
		local okCall, res, msg = pcall(P.grant, player, first.key, "staff", true)
		ok, why = okCall and res ~= false, okCall and msg or res
	end
	-- the live pet (pets.lua P.live: its creature id, or why it rests) and the cooldowns: the check tells "did not
	-- come out" from a rule of the game (pz, a zone, other summons, the death or call cooldown)
	local live = P.live and P.live[player:getId()]
	local pc = live and live.cid and Creature(live.cid)
	local cool = P.cool and P.cool[player:getGuid()] or {}
	local now = os.time()
	tell(player, "pet", {key = first.key, had = had, owns = P.owns(player, first.key), err = (not ok) and tostring(why) or nil,
		live = live and live.species or nil, cid = (pc and not pc:isRemoved()) and live.cid or nil,
		rest = live and live.rest or nil, summonLeft = math.max(0, (tonumber(cool.summon) or 0) - now),
		deathLeft = math.max(0, (tonumber(cool.death) or 0) - now)})
end

function commands.summons(player)
	local snap = summonSnapshot(player)
	snap.count = #snap.summons
	tell(player, "summons", snap)
end

-- the game's Party:onShareExperience lives in the events state (data/events/scripts/party.lua), not in this one: its
-- file is loaded here once in a sandbox (its Party methods go to a table of their own, nothing of this state changes).
-- Before, `party:onShareExperience` was nil here and every live party_xp check read "pays None" (live run 2026-11-01)
local shareFn
local function shareFunction()
	if shareFn ~= nil then
		return shareFn or nil
	end
	shareFn = false
	local env = setmetatable({Party = {}}, {__index = _G})
	local chunk
	if setfenv then
		chunk = loadfile("data/events/scripts/party.lua")
		if chunk then
			setfenv(chunk, env)
		end
	else
		chunk = loadfile("data/events/scripts/party.lua", "t", env)
	end
	if chunk and pcall(chunk) and type(env.Party.onShareExperience) == "function" then
		shareFn = env.Party.onShareExperience
	end
	return shareFn or nil
end

-- the shared experience of the party (O110 party XP): the switch, the engine's verdict, the rules of party_xp_core.lua on
-- the members' facts, the class lines, and what the game's own Party:onShareExperience pays for 1000 experience
local function partyShare(party, data)
	local leader = party:getLeader()
	local okA, active = pcall(function() return party:isSharedExperienceActive() end)
	local okE, enabled = pcall(function() return party:isSharedExperienceEnabled() end)
	data.shareActive, data.shareEnabled = okA and active == true, okE and enabled == true
	local KX = ChaosPartyXpCore
	if not (KX and leader) then
		return
	end
	local function facts(p)
		local pos = p:getPosition()
		local line
		pcall(function() line = p:getVocation():getBase():getId() end)
		return {name = p:getName(), level = p:getLevel(), pos = {x = pos.x, y = pos.y, z = pos.z}, line = line,
			fighting = p:getCondition(CONDITION_INFIGHT, CONDITIONID_DEFAULT) ~= nil}
	end
	local lf, members, all = facts(leader), {}, {}
	all[1] = lf
	-- the engine's own gate of the switch (Game::playerEnableSharedPartyExperience): in a fight outside a protection zone
	local okZ, pz = pcall(function()
		local t = Tile(leader:getPosition())
		return t ~= nil and t:hasFlag(TILESTATE_PROTECTIONZONE)
	end)
	data.leaderPz = okZ and pz == true
	data.leaderBlocked = lf.fighting and not data.leaderPz
	for _, m in ipairs(party:getMembers()) do
		local f = facts(m)
		members[#members + 1], all[#all + 1] = f, f
	end
	-- the rules without the engine's verdict: who fails which one
	local diag = KX.diagnose({active = true, enabled = false, leader = lf, members = members})
	data.problems, data.levels = {}, {}
	for _, p in ipairs(diag.problems or {}) do
		data.problems[#data.problems + 1] = {name = p.name, kind = p.kind}
	end
	local highest = 0
	for _, f in ipairs(all) do
		data.levels[#data.levels + 1] = f.level
		highest = math.max(highest, f.level)
	end
	data.minLevel = KX.minLevel(highest)
	data.lines = KX.lineCount(all)
	data.bonusPct = KX.bonusPercent(data.lines)
	local fn = party.onShareExperience or shareFunction()
	local okS, share = pcall(function() return fn(party, 1000) end)
	if okS then
		data.shareOf1000 = tonumber(share)
	end
end

-- one kill by the leader on the engine's own death path (Creature::onDeath: a party with the share on and working pays
-- through Party:shareExperience, else the attacker alone): a monster made next to the leader and hit by the leader
-- down to 0. The engine runs the death on its next creature check, so the gains are read KILL_READ_MS later.
-- done({leader, partner (experience gained), active, enabled (after the hits), dead, hp, hpLeft, pz, err})
local KILL_MONSTER, KILL_HITS, KILL_READ_MS, KILL_ROUNDS, KILL_STREET = "Demon", 20, 1500, 3, 20
local function hitDown(lid, id, out)
	for _ = 1, KILL_HITS do
		local mon = Monster(id)
		if not mon or mon:getHealth() <= 0 then
			return
		end
		-- twenty times the health left plus one, capped below 2^31 (max health x 10 of a level-scaled monster overflowed): a class that deals a fraction of a physical hit rounds a hit of 3 down to 0 and left the Demon at 2 health after the party kill (Unity live check, phase 30: Beastmaster)
		local hp = math.min((mon:getHealth() + 1) * 20, 2000000000)
		local okH, err = pcall(doTargetCombatHealth, lid, mon, COMBAT_PHYSICALDAMAGE, -hp, -hp, CONST_ME_NONE)
		if not okH then
			out.hitErr = tostring(err)
			return
		end
	end
end

-- experience per test monster and player: the bots go on hunting during a kill, so the change of their experience
-- also held other kills (live run 2026-11-01: a solo kill paid the partner 157408, the leader 6 times a solo kill).
-- The last callback (after every Chaos bonus) adds what the watched monster gives. {[monster id] = {[player id] = exp}}
TesterXpWatch = TesterXpWatch or {}
-- damage per player (summons count for their master) on a watched kill monster: without the share the engine pays
-- every attacker its damage share, so a partner that hit the test monster earns from it (live run 2026-11-03: 26)
TesterKillHits = TesterKillHits or {}
if EventCallback and not TesterXpWatchCb then
	TesterXpWatchCb = true
	local xpCb = EventCallback
	xpCb.onGainExperience = function(self, source, exp, rawExp)
		local w = source and TesterXpWatch[source:getId()]
		if w then
			local id = self:getId()
			w[id] = (w[id] or 0) + exp
		end
		return exp
	end
	xpCb:register(1000)
end

local function oneKill(leader, partner, done)
	local spot = freeNear(leader:getPosition(), nil, 3)
	local out = {leader = 0, partner = 0, dead = false}
	if not spot then
		out.err = "no free tile next to the leader"
		return done(out)
	end
	local tile = Tile(leader:getPosition())
	out.pz = tile and tile:hasFlag(TILESTATE_PROTECTIONZONE) or false
	local lid, pid = leader:getId(), partner:getId()
	local xl, xp = leader:getExperience(), partner:getExperience()
	local okM, m = pcall(Game.createMonster, KILL_MONSTER, spot, false, true)
	if not okM or not m then
		out.err = "the monster could not be made"
		return done(out)
	end
	local id = m:getId()
	out.hp = m:getHealth()
	TesterXpWatch[id] = {}
	TesterKillHits[id] = {}
	m:registerEvent("TesterHelperKillHits")
	hitDown(lid, id, out)
	local party = leader:getParty()
	out.active = party and party:isSharedExperienceActive() == true
	out.enabled = party and party:isSharedExperienceEnabled() == true
	local rounds = 0
	local function read()
		local left = Monster(id)
		-- a monster whose health a Chaos script set after it was made (level scaling) is hit down again
		if left and left:getHealth() > 0 and rounds < KILL_ROUNDS and Player(lid) then
			rounds = rounds + 1
			hitDown(lid, id, out)
			return addEvent(read, KILL_READ_MS)
		end
		out.dead = left == nil
		out.rounds = rounds + 1
		if left then
			out.hpLeft = left:getHealth()
			left:remove()
		end
		local watched = TesterXpWatch[id]
		TesterXpWatch[id] = nil
		local hits = TesterKillHits[id] or {}
		TesterKillHits[id] = nil
		out.partnerHit = (hits[pid] or 0) > 0
		local l, p = Player(lid), Player(pid)
		if not l or not p then
			out.err = "the leader or the partner left the game"
			return done(out)
		end
		-- the whole change too, to tell the other kills of the bots apart in the answer
		out.leaderAll, out.partnerAll = l:getExperience() - xl, p:getExperience() - xp
		if TesterXpWatchCb and watched then
			out.leader, out.partner, out.fromMonster = watched[lid] or 0, watched[pid] or 0, true
		else
			out.leader, out.partner = out.leaderAll, out.partnerAll
		end
		done(out)
	end
	addEvent(read, KILL_READ_MS)
end

-- the nearest free tile outside a protection zone round the leader (the temple's street), else nil
local function outsidePz(center, reach)
	for r = 1, reach do
		for dx = -r, r do
			for dy = -r, r do
				if math.max(math.abs(dx), math.abs(dy)) == r then
					local p = Position(center.x + dx, center.y + dy, center.z)
					local t = Tile(p)
					if t and t:getGround() and not t:hasFlag(TILESTATE_PROTECTIONZONE) and not t:hasFlag(TILESTATE_BLOCKSOLID)
						and not t:hasFlag(TILESTATE_FLOORCHANGE) and not t:hasFlag(TILESTATE_TELEPORT) and not t:getTopCreature()
						and freeNear(p, nil, 3) then
						return p
					end
				end
			end
		end
	end
	return nil
end

-- "party kill": the leader's real shared kill against a solo kill (O110 party XP). A leader in a protection zone (no
-- hunt spot it may use) steps out of it first; the partner, a tester too, is put next to the leader (range). One
-- kill with the share as the leader set it, then the share off and one solo kill; the switch is put back. The checks
-- compare both gains with what Party:onShareExperience pays (shareOf1000). done(kill)
local function sharedKill(player, party, done)
	if party:getLeader() ~= player or #party:getMembers() ~= 1 then
		return done({err = "not the leader of a party of 2"})
	end
	local partner = party:getMembers()[1]
	if not eligible(partner) then
		return done({err = "the partner is no tester"})
	end
	-- no kill in a protection zone: a leader in the temple (no hunt spot it may use) steps out to the street next to it
	local tile = Tile(player:getPosition())
	if tile and tile:hasFlag(TILESTATE_PROTECTIONZONE) then
		local street = outsidePz(player:getPosition(), KILL_STREET)
		if street then
			player:teleportTo(street)
		end
	end
	local spot = freeNear(player:getPosition(), nil, 2)
	if spot then
		partner:teleportTo(spot)
	end
	local lid, pid = player:getId(), partner:getId()
	-- both members active for the engine (Party ticksMap: damage to a hostile monster in the last pzLocked ms): one hit
	-- of a tenth of its health by each on a second monster, removed again before it dies (bots in the temple never hit
	-- anything; a hit of 1 was taken by the armour and counted 0 points)
	local wspot = freeNear(player:getPosition(), nil, 3)
	local okW, w = pcall(Game.createMonster, KILL_MONSTER, wspot or player:getPosition(), false, true)
	if okW and w then
		local hit = math.max(1, math.floor(w:getHealth() / 10))
		pcall(doTargetCombatHealth, lid, w, COMBAT_PHYSICALDAMAGE, -hit, -hit, CONST_ME_NONE)
		pcall(doTargetCombatHealth, pid, w, COMBAT_PHYSICALDAMAGE, -hit, -hit, CONST_ME_NONE)
		w:remove()
	end
	local was = party:isSharedExperienceActive() == true
	local kill = {monster = KILL_MONSTER}
	oneKill(player, partner, function(shared)
		kill.shared = shared
		local l, p = Player(lid), Player(pid)
		local pa = l and l:getParty()
		if not (l and p and pa) then
			kill.err = "the party broke up during the kill"
			return done(kill)
		end
		pa:setSharedExperience(false)
		-- the solo kill: the partner waits in its temple (a protection zone). Next to the leader its bot hit the monster
		-- itself and earned its own damage share (live run 2026-11-01: "a solo kill paid the partner 31 experience")
		local town = p:getTown()
		if town then
			p:teleportTo(town:getTemplePosition())
		end
		oneKill(l, p, function(solo)
			solo.partnerAway = town ~= nil
			kill.solo = solo
			local l2 = Player(lid)
			local pa2 = l2 and l2:getParty()
			if pa2 then
				pa2:setSharedExperience(was)
			end
			done(kill)
		end)
	end)
end

function commands.party(player, arg)
	local party = player:getParty()
	-- "leave": out through Party:removeMember; the client's leave packet is refused in a fight
	-- (Game::playerLeaveParty checks CONDITION_INFIGHT), and hunting bots are always in one
	if party and (arg or ""):lower() == "leave" then
		pcall(party.removeMember, party, player)
		party = player:getParty()
	end
	local data = {size = 0, members = {}}
	if party then
		local leader = party:getLeader()
		data.leader = leader and leader:getName() or nil
		data.size = #party:getMembers() + 1
		for _, m in ipairs(party:getMembers()) do
			data.members[#data.members + 1] = m:getName()
		end
		pcall(partyShare, party, data)
		if (arg or ""):lower() == "kill" then
			-- the answer comes after both kills (about 3 s)
			local pid = player:getId()
			-- its own kind with the kill alone: the party answer and the kill in one line was too long and never came
			local function answer(kill)
				local p = Player(pid)
				if p then
					tell(p, "partykill", kill)
				end
			end
			local ok, err = pcall(sharedKill, player, party, function(kill)
				local okA, errA = pcall(answer, kill)
				if not okA then
					print("[tester-helper] party kill: " .. tostring(errA))
				end
			end)
			if not ok then
				answer({err = tostring(err)})
			end
			return
		end
	end
	tell(player, "party", data)
end

local function ownChests(player)
	local out = {}
	local CC = ChaosCursedChest
	for _, ch in pairs(CC and CC.chests or {}) do
		if ch.ownerId == player:getGuid() then
			out[#out + 1] = ch
		end
	end
	return out
end

local function chestItemOf(ch)
	local tile = Tile(Position(ch.pos.x, ch.pos.y, ch.pos.z))
	return tile and tile:getItemById(ch.itemId)
end

-- !tester chest [spawn | use | state | abort]: a cursed chest next to the tester; use opens it (the horde starts), abort
-- ends the event and removes the chest. Answers {state, left (chests of the tester still known), monsters, horde, made}
-- and, while the chest stands, its tile {cx, cy, cz}: a client check then looks at that tile only, not at every
-- item that showed up near the tester (a corpse of the hunt spot is no chest).
function commands.chest(player, arg)
	local CC = ChaosCursedChest
	if not CC or not CC.spawnChest then
		tell(player, "chest", {err = "no cursed chest system"})
		return
	end
	local what = (arg or "spawn"):lower()
	local mine = ownChests(player)
	local ch = mine[1]
	if what == "spawn" then
		if not ch then
			local C, Kc = ChaosCursedChestConfig, ChaosCursedChestCore
			local level = Kc.areaLevel(C, player:getLevel(), player:getLevel())
			local function spawnAt(center)
				return CC.spawnChest(player, center, {name = "Tester Monster",
					pool = Kc.buildPool(C, "Rotworm", {"Rotworm"}, level, {}), gear = {}, monsterLevel = level, tier = "normal"})
			end
			ch = spawnAt(player:getPosition())
			if not ch then
				-- the rift and spell quest checks leave the tester in the temple: the chest goes to its hunt spot
				local tile = Tile(player:getPosition())
				local spot = tile and tile:hasFlag(TILESTATE_PROTECTIONZONE) and huntPos(player)
				if spot then
					player:teleportTo(spot)
					ch = spawnAt(player:getPosition())
				end
			end
			if not ch then
				-- no usable tile within the game's radius of the tester (a corridor, a doorway, tiles taken by the chests of the
				-- other testers on the same hunt spot: cursedchest.lua placeFor): the nearest free tile up to four away is the
				-- centre of the search instead. The chest then stands a few tiles from the tester, as a kill's would.
				local tile = Tile(player:getPosition())
				if not (tile and tile:hasFlag(TILESTATE_PROTECTIONZONE)) then
					for _, d in ipairs(T.RINGS) do
						local near = Position(player:getPosition().x + d[1], player:getPosition().y + d[2], player:getPosition().z)
						if math.max(math.abs(d[1]), math.abs(d[2])) >= 3 then
							ch = spawnAt(near)
							if ch then
								break
							end
						end
					end
				end
			end
			if ch then
				ch.level = level
			else
				local tile = Tile(player:getPosition())
				if tile and tile:hasFlag(TILESTATE_PROTECTIONZONE) then
					-- the game puts no chest in a protection zone (cursedchest.lua usableTile): the temple after a death
					tell(player, "chest", {err = "the tester stands in a protection zone: no chest there by design"})
				else
					-- before this answer the check read state "none" and called it a failure of the chest (live run 2026-11-15)
					tell(player, "chest", {err = "no tile for a chest near the tester (the game's own rule: not walkable, a house, a protection zone, taken)",
						pos = posOf(player:getPosition())})
				end
				return
			end
		end
	elseif what == "use" and ch then
		local item = chestItemOf(ch)
		if item then
			CC.use(player, item)
		end
	elseif what == "abort" and ch then
		if ch.state == "running" then
			CC.failEvent(ch, "gone")
		else
			local item = chestItemOf(ch)
			if item then
				item:remove()
			end
			CC.chests[ch.key] = nil
		end
	end
	mine = ownChests(player)
	ch = mine[1]
	local monsters = 0
	for _ in pairs(CC.tagged or {}) do
		monsters = monsters + 1
	end
	tell(player, "chest", {state = ch and ch.state or "none", left = #mine, monsters = monsters,
		horde = ch and ch.ev and ch.ev.horde or 0, made = ch and ch.ev and ch.ev.made or 0,
		cx = ch and ch.pos.x or nil, cy = ch and ch.pos.y or nil, cz = ch and ch.pos.z or nil})
end

-- ---------------------------------------------------------------- O110: waystone runs, rift layouts, content rewards
local CORPSE = 1988 -- a plain backpack stands in for a corpse

-- the items of a container, deep: {id, count, rarity}
local function itemsOf(container)
	local out = {}
	local ok, list = pcall(function() return container:getItems(true) end)
	for _, it in ipairs(ok and list or {}) do
		local row = {id = it:getId(), count = it:getCount()}
		local okR, r = pcall(function() return it:getCustomAttribute("rarity") end)
		row.rarity = okR and tonumber(r) or nil
		out[#out + 1] = row
	end
	return out
end

-- a monster as the content rewards see it (name, place, id); there is no real monster, so nothing in the world is spawned
local function standIn(name, pos, id)
	return {isMonster = function() return true end, isPlayer = function() return false end,
		getMaster = function() return nil end, getName = function() return name end,
		getPosition = function() return pos end, getId = function() return id end}
end

-- one kill of a stand-in boss through the game's own ChaosContentRewards.onKill into a backpack on the tester's tile;
-- the items it holds, or nil and the reason. The backpack is removed.
local function standInKill(player, monster, ctx)
	local CR, L = ChaosContentRewards, ChaosLoot
	if not (CR and CR.onKill and L and L.addToCorpse) then
		return nil, "no content rewards or loot system"
	end
	local corpse = Game.createItem(CORPSE, 1, player:getPosition())
	if not corpse then
		return nil, "no corpse"
	end
	ctx.monster, ctx.player, ctx.itemFind = monster, player, 1
	local ok, paid = pcall(CR.onKill, monster, corpse, player, ctx, L, {})
	local items = itemsOf(corpse)
	pcall(function() corpse:remove() end)
	return items, nil, ok and paid == true
end

local function countOf(items, id)
	local n = 0
	for _, it in ipairs(items) do
		if it.id == id then
			n = n + (it.count or 1)
		end
	end
	return n
end

local function areaOf(m)
	local cx, cy = math.floor((m.from.x + m.to.x) / 2), math.floor((m.from.y + m.to.y) / 2)
	local hx, hy = math.ceil(math.abs(m.to.x - m.from.x) / 2), math.ceil(math.abs(m.to.y - m.from.y) / 2)
	return Position(cx, cy, m.from.z), hx, hy
end

-- the creatures of a waystone map: onlyPlayers or monsters of the tier lists (no summons)
local function spectatorsOf(m, onlyPlayers)
	local centre, hx, hy = areaOf(m)
	local ok, list = pcall(Game.getSpectators, centre, false, onlyPlayers, hx, hx, hy, hy)
	return ok and list or {}
end

-- !tester waystone <tier> [loot]: a run of that tier on the game's own code, as the device runs it (tier_maps.lua): a
-- Rare waystone is written (WM.write), used (WM.choose) and taken (WM.take), the run starts (WT.startRun) on a map of the
-- tier's band; then it is read back: the item, the take, the run's modifiers, the level and health of the map's monsters
-- in range. With "loot" a stand-in boss of the map dies through ChaosContentRewards.onKill. The tester is not moved and
-- the pads, the teleport and the map's own device are not walked (base code); the map is put back as it was.
local function waystoneRun(player, arg)
	local WT, WM = ChaosWaystoneTiers, ChaosWaystoneMods
	local WK, KK = ChaosWaystoneModsCore, ChaosWaystoneTiersCore
	if not (WT and WM and WK and KK and WT.startRun and WM.take and WM.write and WM.config) then
		return {err = "no waystone system"}
	end
	local opts, bad = H.parseWaystone(arg)
	if not opts then
		return {err = bad}
	end
	local cfg, mcfg, t = WT.config, WM.config, opts.tier
	local tierRow = cfg.tiers[t]
	local mapIdx
	for _, bt in ipairs(KK.baseTiersOf(cfg, t)) do
		for i, m in ipairs(cfg.maps) do
			if mapIdx == nil and m.tier == bt and not KK.isRetired(cfg, m.from) then
				mapIdx = i
			end
		end
	end
	if not (tierRow and mapIdx) then
		return {err = "no map for tier " .. t}
	end
	local m = cfg.maps[mapIdx]
	if WM.runOf(mapIdx) or #spectatorsOf(m, true) > 0 then
		return {err = "map in use", map = mapIdx}
	end
	local sid = tierRow.item
	local ws = WK.roll(mcfg, t, "Rare", math.random)
	local item = player:addItem(sid, 1)
	-- a full bag puts the new item on the ground (addItem drops it): the device then finds no waystone on the tester
	local okTop, carried = pcall(function()
		local top = item and item:getTopParent()
		return top ~= nil and top.isPlayer ~= nil and top:isPlayer()
	end)
	if not (item and okTop and carried) then
		if item then
			pcall(item.remove, item)
		end
		return {err = "no room for the waystone (the bag is full)"}
	end
	WM.write(item, ws)
	local rd = WM.read(item) or {mods = {}}
	local ans = {tier = t, tierLevel = tierRow.level, map = mapIdx, nrolled = #ws.mods,
		held = {tier = rd.tier, mods = #rd.mods, rarity = WK.rarityName(mcfg, WK.rarityOf(mcfg, rd.mods)),
			expectRarity = WK.rarityName(mcfg, WK.rarityOf(mcfg, ws.mods))}}
	local before = player:getItemCount(sid)
	WM.choose(player, item)
	local ok, mods = WM.take(player, sid)
	ans.take = {ok = ok == true, mods = #(mods or {}), before = before, after = player:getItemCount(sid)}
	if not ok then
		return ans
	end
	-- the map's monsters that went through the init event: their health and level before the run
	local before_ = {}
	for _, c in ipairs(spectatorsOf(m, false)) do
		if #before_ < 8 and c:isMonster() and not c:getMaster() and WT.applied[c:getId()] then
			local e = WT.entryOf(c)
			if e and not e.boss then
				local mon = WM.mon and WM.mon[c:getId()]
				before_[#before_ + 1] = {c = c, id = c:getId(), name = c:getName(), max = c:getMaxHealth(),
					level = WT.applied[c:getId()], hp = mon and mon.hp or 1}
			end
		end
	end
	local prior = WT.active[mapIdx]
	local okRun, n = pcall(WT.startRun, {fromPos = m.from}, sid, mods)
	ans.rescaled = okRun and n or nil
	if not okRun then
		ans.err = "startRun: " .. tostring(n)
	end
	local run = WM.runs and WM.runs[mapIdx]
	ans.run = {active = WT.active[mapIdx], live = run ~= nil}
	if run then
		ans.run.tier, ans.run.mods = run.tier, #run.mods
		ans.run.seconds = (run.untilAt or 0) - os.time()
		ans.run.fxHealth = run.fx and run.fx.health or nil
		ans.run.bonus = run.bonus
	end
	ans.monsters = {}
	for _, b in ipairs(before_) do
		local row = {name = b.name, levelBefore = b.level, level = WT.applied[b.id]}
		local okM, max2 = pcall(function() return b.c:getMaxHealth() end)
		if okM and b.max > 0 then
			row.ratio = max2 / b.max
			local f = KK.scale(cfg, b.level, tierRow.level)
			row.expectRatio = f.health * ((run and run.fx and run.fx.health or 1) / b.hp)
		end
		local e = WT.entryOf(b.c)
		row.expectLevel = e and KK.level(cfg, e) or nil
		ans.monsters[#ans.monsters + 1] = row
	end
	if opts.loot then
		local centre = areaOf(m)
		local boss = standIn(cfg.bosses[m.tier] or "", centre, 2000000000)
		local e = WT.entryOf(boss)
		local CR = ChaosContentRewards
		if not (e and e.boss and CR and CR.config) then
			ans.loot = {err = "the stand-in boss is not a boss of the map"}
		else
			local c = CR.config.waystone
			local items, why, paid = standInKill(player, boss, {tier = "boss", orbLevel = tierRow.level})
			if not items then
				ans.loot = {err = why}
			else
				local allowed = {}
				for _, r in ipairs(c.boss.rarity) do
					allowed[r[1]] = true
				end
				local pieces, badRarity = 0, 0
				for _, it in ipairs(items) do
					if it.rarity and allowed[it.rarity] then
						pieces = pieces + 1
					elseif it.rarity and it.rarity < 5 then
						badRarity = badRarity + 1
					end
				end
				local orbs = {}
				for _, o in ipairs(c.boss.orbs) do
					if o.chance >= 100 then
						orbs[#orbs + 1] = {id = o.id, name = o.name, min = o.min, count = countOf(items, o.id)}
					end
				end
				ans.loot = {paid = paid == true, items = #items, pieces = pieces,
					minPieces = math.floor(c.boss.pieces.base + c.boss.pieces.perTier * (t - 1)), badRarity = badRarity,
					orbs = orbs, waystones = countOf(items, sid), minWaystones = c.boss.waystones.same}
			end
		end
	end
	-- the map back as it was: the run ends, the monsters go to the level they had (the band's first tier, or the last run's)
	pcall(WM.finish, mapIdx)
	local back = prior or (KK.defaultTier(cfg, mapIdx) or 1)
	pcall(WT.startRun, {fromPos = m.from}, cfg.tiers[back].item, {})
	WT.active[mapIdx] = prior
	pcall(WM.finish, mapIdx)
	return ans
end

function commands.waystone(player, arg)
	local ok, ans = pcall(waystoneRun, player, arg)
	tell(player, "waystone", ok and ans or {err = tostring(ans):sub(1, 120)})
end

-- !tester riftrun <layout | loot>: a rift of the highest tier the tester may open, opened as a player does (a tier key
-- into the backpack, ChaosRift.open in the temple's protection zone), then read: the layout of the run (kind, floors,
-- walkable cells, arrival, guardian, a sample of tiles on the ground), or (loot) the guardian's reward through
-- ChaosContentRewards.onKill with a stand-in guardian; then the run is closed (RF.interrupt: the key comes back).
local function riftRun(player, arg)
	local RF, cfg, RL = ChaosRift, ChaosRiftConfig, ChaosRiftLayout
	local R = ChaosRiftCore
	if not (RF and RF.open and RF.giveKey and cfg and cfg.key and R and RL and RF.runOf and RF.interrupt) then
		return {err = "no rifts on this server"}
	end
	local what, bad = H.parseRiftRun(arg)
	if not what then
		return {err = bad}
	end
	if RF.runOf[player:getId()] then
		return {err = "already inside a rift"}
	end
	local tier = H.riftTierFor(player:getLevel(), cfg.maxTier or 15, function(t) return R.tierInfo(cfg, t).minLevel end)
	if not tier then
		return {err = "level too low for a rift", level = player:getLevel()}
	end
	player:teleportTo(temple(player))
	RF.giveKey(player, {tier = tier, mods = {}}, "Tester key")
	local key = player:getItemById(cfg.key.itemId, true)
	if not key then
		return {err = "no key in the backpack"}
	end
	-- ready slots of the tier's band before the open: with none, RF.findReady takes another band by design (a full pool)
	local wantBand = RL.band(cfg, tier)
	local readyOfBand = 0
	for _, st in pairs(RF.slots or {}) do
		if st.state == "ready" and st.band == wantBand then
			readyOfBand = readyOfBand + 1
		end
	end
	local okOpen, opened = pcall(RF.open, player, key)
	local run = RF.runOf[player:getId()]
	if not (okOpen and opened and run and run.L) then
		return {err = "the rift did not open (a slot is busy or being built)", busy = true, tier = tier}
	end
	local ans = {tier = tier, theme = run.L.theme, kind = run.L.kind}
	local okRead, errRead = pcall(function()
		if what == "layout" then
			local L = run.L
			local lay = cfg.layout
			ans.band, ans.bandExpected, ans.readyOfBand = L.band, (RL.band(cfg, tier)), readyOfBand
			ans.floors, ans.side, ans.walkable, ans.route = #L.floors, L.side, L.walkable, L.route
			local th = lay.themes[L.theme]
			ans.kinds, ans.floorCounts = {}, {}
			for _, k in ipairs(th and th.kinds or {}) do
				ans.kinds[#ans.kinds + 1] = k[1]
			end
			for _, f in ipairs(th and th.floors or {}) do
				ans.floorCounts[#ans.floorCounts + 1] = f[1]
			end
			local bal = dofile("data/scripts/chaos/rift_layout_balance_config.lua")
			ans.limits = {walkableMin = bal.limits.walkableMin[L.band], walkableMax = bal.limits.walkableMax[L.band]}
			ans.startWalk = RL.isFloor(L, L.start.x, L.start.y, L.start.z)
			ans.bossWalk = RL.isFloor(L, L.bossSpawn.x, L.bossSpawn.y, L.bossSpawn.z)
			ans.mouthWalk = RL.isFloor(L, L.arenaStart.x, L.arenaStart.y, L.arenaStart.z)
			local p = player:getPosition()
			ans.playerWalk = RL.isFloor(L, p.x, p.y, p.z)
			-- 40 walkable cells spread over the whole list: each must be a tile with a ground that does not block
			local n, bare, blocked = 0, 0, 0
			local total = #L.walkKeys
			for i = 1, 40 do
				local k = L.walkKeys[math.max(1, math.floor(i * total / 40))]
				local x, y, z = RL.unkey(k)
				local tile = Tile(Position(x, y, z))
				n = n + 1
				if not tile or not tile:getGround() then
					bare = bare + 1
				elseif tile:hasFlag(TILESTATE_BLOCKSOLID) then
					blocked = blocked + 1
				end
			end
			ans.sample = {n = n, bare = bare, blocked = blocked}
		else
			local CRC = ChaosContentRewards
			if not (CRC and CRC.config) then
				ans.loot = {err = "no content rewards"}
				return
			end
			local gid = 2000000001
			RF.bossDead[gid] = true
			local items, why, paid = standInKill(player, standIn("Rift Guardian", player:getPosition(), gid),
				{tier = "boss", orbLevel = player:getLevel()})
			RF.bossDead[gid] = nil
			if not items then
				ans.loot = {err = why}
				return
			end
			local g = CRC.config.rift.guardian
			local ids, orbs = {}, 0
			for _, o in ipairs(CRC.config.rift.orbs) do
				ids[o.id] = true
			end
			for _, it in ipairs(items) do
				if ids[it.id] then
					orbs = orbs + (it.count or 1)
				end
			end
			-- the burst is (base + perTier x the run's tier) x the run's quantity (RF.contentOf): both as the game reads them
			local info = RF.contentOf and RF.contentOf(standIn("Rift Guardian", player:getPosition(), gid), player) or {}
			local runTier, quantity = info.tier or tier, info.quantity or 1
			ans.loot = {paid = paid == true, items = #items, orbs = orbs, runTier = runTier, quantity = quantity,
				minOrbs = math.floor((g.orbs.base + g.orbs.perTier * runTier) * quantity)}
		end
	end)
	if not okRead then
		ans.err = "read: " .. tostring(errRead):sub(1, 100)
	end
	-- out again, whatever happened
	pcall(RF.interrupt, run)
	ans.after = {inRun = RF.runOf[player:getId()] ~= nil, slotFree = RF.runs[run.slot] ~= run}
	return ans
end

-- ---------------------------------------------------------------- O278 unique passives, live
-- "!tester unique": a real unique copy (custom attribute chaos_unique) of an item whose passive is a damage multiplier
-- with no state to build (UNIQUE_FAMILIES) and works for the tester's class line goes into an empty slot. A plain hit to settle the
-- class's per-hit state, then one hit of a tenth of a fresh monster's health before it is worn, one on a second fresh monster after; the multiplier the game's
-- own rule gave the second hit is caught. Item and monsters are removed again.
-- O473: a passive's bonus is raw percent of the damage pool now, its price stays a multiplier. Every monster has ChaosPassiveDealt
-- from its spawn, so the pool asks ChaosUniquePassivesCore.dealtSplit first and ChaosUPDealt only applies the multiplier it kept:
-- ChaosUniquePassivesCore.dealt is not called on such a hit. Caught are the split (raw, mult) and the pool factor of the hit
-- before and of the hit after (ChaosDamagePool.part, primary part): m = mult x pool after / pool before. A hit no pool pass saw
-- (the old way) still answers through ChaosUniquePassivesCore.dealt.
-- Answers {id, family, line, slot, active = {families}, m, raw, mult, crit, lostBefore, lostAfter, hit} or {err}
local UNIQUE_FAMILIES = {critrule = true, opener = true, lowlife = true, overflow = true}
local SLOT_OF = { -- ItemType:getSlotPosition() bit -> CONST_SLOT_*; hands are left alone (the tester's weapon)
	{1, CONST_SLOT_HEAD}, {2, CONST_SLOT_NECKLACE}, {8, CONST_SLOT_ARMOR}, {64, CONST_SLOT_LEGS},
	{128, CONST_SLOT_FEET}, {256, CONST_SLOT_RING},
}

local function freeSlotOf(player, id)
	local it = ItemType(id)
	local bits = it and it:getSlotPosition() or 0
	for _, s in ipairs(SLOT_OF) do
		if math.floor(bits / s[1]) % 2 == 1 and not player:getSlotItem(s[2]) then
			return s[2]
		end
	end
	return nil
end

local function probeHit(player, spot, capture)
	local okM, m = pcall(Game.createMonster, KILL_MONSTER, spot, false, true)
	if not okM or not m then
		return nil
	end
	pcall(Chaos.registerOnce, m, "ChaosUPDealt")
	local before = m:getHealth()
	local d = math.max(1, math.floor(m:getMaxHealth() / 10))
	capture.m, capture.crit, capture.raw, capture.mult, capture.pool = nil, nil, nil, nil, nil
	pcall(doTargetCombatHealth, player:getId(), m, COMBAT_ENERGYDAMAGE, -d, -d, CONST_ME_NONE)
	local lost = before - m:getHealth()
	m:remove()
	return lost, d
end

function commands.unique(player)
	local UP, C, CFG = ChaosUniquePassives, ChaosUniquePassivesCore, ChaosUniquePassivesConfig
	if not (UP and UP.refresh and C and C.dealt and CFG and CFG.passives) then
		return tell(player, "unique", {err = "no unique passives on this server"})
	end
	local voc = player:getVocation()
	local line = ChaosClasses and ChaosClasses.lineKey and voc and ChaosClasses.lineKey(voc:getId())
	if not line then
		return tell(player, "unique", {err = "no class line"})
	end
	local cands = {}
	local ids = {}
	for id in pairs(CFG.passives) do
		ids[#ids + 1] = id
	end
	table.sort(ids)
	for _, id in ipairs(ids) do
		local e = C.entry(CFG, id)
		if e and UNIQUE_FAMILIES[e.family] and C.worksFor(CFG, e, line) and freeSlotOf(player, id) then
			cands[#cands + 1] = e
		end
	end
	if #cands == 0 then
		return tell(player, "unique", {err = "no free slot for a unique of the " .. line .. " line"})
	end
	local tile = Tile(player:getPosition())
	if tile and tile:hasFlag(TILESTATE_PROTECTIONZONE) then
		local street = outsidePz(player:getPosition(), KILL_STREET)
		if street then
			player:teleportTo(street)
		end
	end
	local spot = freeNear(player:getPosition(), nil, 3)
	if not spot then
		return tell(player, "unique", {err = "no free tile next to the tester"})
	end
	local capture = {}
	local real, realSplit = C.dealt, C.dealtSplit
	local POOL = ChaosDamagePool
	local realPart = POOL and POOL.part
	C.dealt = function(cfg, S, act, ctx)
		local m = real(cfg, S, act, ctx)
		capture.m, capture.crit = m, ctx and ctx.crit
		return m
	end
	if realSplit then
		C.dealtSplit = function(cfg, S, act, ctx)
			local raw, mult, list = realSplit(cfg, S, act, ctx)
			capture.raw, capture.mult, capture.crit = raw, mult, ctx and ctx.crit
			return raw, mult, list
		end
	end
	if realPart then
		POOL.part = function(hit, combatType, which, treeRaw)
			local factor, sum, list = realPart(hit, combatType, which, treeRaw)
			if which == "primary" and hit and hit.attacker and hit.attacker.getId and hit.attacker:getId() == player:getId() then
				capture.pool = factor
			end
			return factor, sum, list
		end
	end
	local out = {line = line}
	local capWas
	local ok, err = pcall(function()
		-- the first hit of a character reads other than the ones after it for classes with state per hit (Beastmaster 159 then 87, Thief 234 then 304 in the Unity live check of phase 30:
		-- the plain hit twice, the passive explained the third exactly): the baseline is a second plain hit on a fresh monster
		out.lostFirst, out.hit = probeHit(player, spot, capture)
		out.lostBefore = probeHit(player, spot, capture)
		local poolBefore = capture.pool
		-- the first candidate the slot takes (the engine refuses some for the class or a slot rule: live run 2026-11-01)
		local pick, slot, refused = nil, nil, {}
		for _, e in ipairs(cands) do
			local sl = freeSlotOf(player, e.id)
			local item = sl and Game.createItem(e.id, 1)
			if item then
				item:setCustomAttribute("chaos_unique", 1)
				local rv = player:addItemEx(item, false, sl)
				if rv == RETURNVALUE_NOTENOUGHCAPACITY and not capWas then
					-- the potions and loot fill the capacity (the engine's rule takes no flag): the capacity is raised for
					-- the probe and put back at the end (live run 2026-11-01: half the bots, code 21; the inventory can
					-- weigh more than the capacity already, so the item's weight alone was not enough)
					capWas = player:getCapacity()
					player:setCapacity(capWas + 10000000)
					rv = player:addItemEx(item, false, sl)
				end
				if rv == RETURNVALUE_NOERROR then
					pick, slot = e, sl
					break
				end
				refused[#refused + 1] = e.id .. ":" .. tostring(rv)
				if #refused >= 12 then
					break
				end
			end
		end
		if not pick then
			out.err = "no unique went into its slot (" .. table.concat(refused, " ") .. ")"
			return
		end
		out.id, out.family, out.slot, out.tried = pick.id, pick.family, slot, #refused + 1
		local st = UP.refresh(player)
		out.active = {}
		for _, e in ipairs(st and st.act or {}) do
			out.active[#out.active + 1] = e.family
		end
		out.lostAfter = probeHit(player, spot, capture)
		out.m, out.crit = capture.m, capture.crit
		if out.m == nil and capture.mult ~= nil then
			-- the pool way: the multiplier the event applied times what the passive's raw percent moved the pool's factor
			local before, after = poolBefore or 1, capture.pool or 1
			out.m = capture.mult * (before > 0 and after / before or 1)
			out.raw, out.mult = capture.raw, capture.mult
		end
		local worn = player:getSlotItem(slot)
		if worn and worn:getId() == pick.id then
			worn:remove()
		end
		UP.refresh(player)
	end)
	C.dealt, C.dealtSplit = real, realSplit
	if realPart then
		POOL.part = realPart
	end
	if capWas then
		player:setCapacity(capWas)
	end
	if not ok then
		out.err = tostring(err)
	end
	tell(player, "unique", out)
end

-- two fist weapons (engine patch 0087, O360): a Monk-line bot puts one in each hand through the engine's own slot rule
-- (addItemEx runs Player::queryAdd and the Equip event), hits a Demon next to it with the auto attack and counts the
-- melee hits and the off-hand strikes (physical, ORIGIN_NONE) it deals; any other class must be refused the fist weapon.
-- Answer kind "fists": {able (Monk line), left, right (return codes; 0 = worn), melee, off, meleeSum, offSum, gated (off-hand
-- strikes the attack rate gate refused), small (melee hits too small for a strike), err}
local FIST_IDS, FIST_WATCH_MS = {36656, 36657}, 10000
-- a melee hit under this many points may bring an off-hand strike of 0 (O580, see the health event below)
local FIST_TINY_HIT = 4
-- monster id -> {player id, counts}; a global, so the doTargetCombat wrapper below (made once) sees it after a reload
TesterFistWatch = TesterFistWatch or {}
local fistWatch = TesterFistWatch
-- the off-hand strikes are capped at ChaosAttackRate.limits.offhand / fistOffhand a second per player (O426, 1.5): a hit the
-- gate refused brings no strike by rule (live run 2026-11-15: "14 melee hits but 11 off-hand strikes"). The gate is wrapped
-- once (a flag on the table itself, so a reload does not wrap it twice) and counts its refusals for a probe in progress.
local function countGate()
	local R = ChaosAttackRate
	if type(R) ~= "table" or type(R.gate) ~= "function" or R.testerGateWrapped then
		return
	end
	R.testerGateWrapped = true
	local realGate = R.gate
	R.gate = function(pid, key, ...)
		local allowed = realGate(pid, key, ...)
		if not allowed and (key == "offhand" or key == "fistOffhand") then
			for _, w in pairs(TesterFistWatch) do
				if w.pid == pid then
					w.gated = w.gated + 1
				end
			end
		end
		return allowed
	end
end

local fistEvent = CreatureEvent("TesterHelperDualFist")
function fistEvent.onHealthChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	local w = fistWatch[creature:getId()]
	if w and attacker and attacker:getId() == w.pid and primaryType ~= COMBAT_HEALING then
		local dmg = math.abs(primaryDamage) + math.abs(secondaryDamage)
		if origin == ORIGIN_MELEE then
			w.melee, w.meleeSum = w.melee + 1, w.meleeSum + dmg
			-- a hit this small can round its off-hand strike to 0 after the class's cut (ChaosClasses.offhandDamage floors
			-- hit x share x ratio + 0.5; the Thief's main hit is cut by 1 / (1 + share x ratio) first): no strike is no bug
			if dmg < FIST_TINY_HIT then
				w.small = w.small + 1
			end
		end
	end
	-- the probe's Demon never dies: a kill would pay experience to the bot's party (live run 2026-11-01: party_xp read
	-- the share of a Monk's probe kill; the monster level scaling can undo a raised maximum health)
	if w and creature:getHealth() - (math.abs(primaryDamage) + math.abs(secondaryDamage)) < creature:getMaxHealth() / 2 then
		Chaos.heal(creature, creature:getMaxHealth() - creature:getHealth()) -- O682: a one-argument addHealth heals nothing on this engine
	end
	return primaryDamage, primaryType, secondaryDamage, secondaryType
end
fistEvent:type("healthchange")
fistEvent:register()

-- the off-hand strike is ORIGIN_NONE, and the engine runs no onHealthChange event for that origin (Game::combatChangeHealth:
-- it stops scripted hits from recursing; live run 2026-11-01: 0 strikes seen though the strike was dealt), so the strikes
-- are counted where the script deals them: a physical ORIGIN_NONE doTargetCombat from the bot on its probe Demon
if type(doTargetCombat) == "function" and not TesterFistWrapped then
	TesterFistWrapped = true
	local realCombat = doTargetCombat
	-- the arguments go on exactly as given: an explicit nil origin would be read as ORIGIN_NONE, not the default
	-- (live run 2026-11-01: every unique_passive probe hit lost its health events)
	doTargetCombat = function(...)
		local cid, target, ctype, min, _, _, origin = ...
		local ok, tid = pcall(function() return target and target:getId() end)
		local w = ok and tid and fistWatch[tid]
		if w and origin == ORIGIN_NONE and ctype == COMBAT_PHYSICALDAMAGE then
			local okC, pid = pcall(function() return type(cid) == "number" and cid or cid:getId() end)
			if okC and pid == w.pid then
				w.off, w.offSum = w.off + 1, w.offSum + math.abs(tonumber(min) or 0)
			end
		end
		return realCombat(...)
	end
end

-- one probe for both dual wields: spec = {kind (the answer kind), ids (the item of each hand), able (this class may hold
-- both), event (the class's combat event on the target)}. The hands are emptied (the items go back after); the probe
-- items carry the custom attribute tester_probe, so only they are taken off again.
local function dualProbe(player, spec)
	local out = {able = spec.able}
	local hands = {CONST_SLOT_LEFT, CONST_SLOT_RIGHT}
	local held = {}
	for i, slot in ipairs(hands) do
		held[i] = player:getSlotItem(slot)
	end
	local capWas = player:getCapacity()
	player:setCapacity(capWas + 10000000)
	local bag = player:getSlotItem(CONST_SLOT_BACKPACK)
	local function probeItem(item)
		local ok, v = pcall(function() return item:getCustomAttribute("tester_probe") end)
		return ok and v ~= nil
	end
	local function restore()
		for _, slot in ipairs(hands) do
			local worn = player:getSlotItem(slot)
			if worn and probeItem(worn) then
				worn:remove()
			end
		end
		for i, slot in ipairs(hands) do
			local top = held[i] and held[i]:getTopParent()
			-- only an item that left its hand (a failed move leaves it worn) and is still on the player
			if not player:getSlotItem(slot) and top and top.isPlayer and top:isPlayer() and top:getId() == player:getId() then
				if player:addItemEx(held[i]:clone(), false, slot) == RETURNVALUE_NOERROR then
					held[i]:remove()
				end
			end
		end
		player:setCapacity(capWas)
	end
	for i in ipairs(hands) do
		if held[i] and (not bag or held[i]:moveTo(bag) == false) then
			restore()
			out.err = "could not empty the hands"
			return tell(player, spec.kind, out)
		end
	end
	local function wear(i)
		local item = Game.createItem(spec.ids[i], 1)
		if not item then
			return nil
		end
		item:setCustomAttribute("tester_probe", 1)
		local rv = player:addItemEx(item, false, hands[i])
		if rv ~= RETURNVALUE_NOERROR then
			item:remove()
		end
		return rv
	end
	out.left = wear(1)
	if not spec.able then
		-- a class that may not hold both: the second item must be refused in the shield hand (fist weapons: in the weapon
		-- hand already, as no other class wears one at all)
		if spec.kind == "blades" then
			out.right = wear(2)
		end
		restore()
		return tell(player, spec.kind, out)
	end
	out.right = wear(2)
	if out.left ~= RETURNVALUE_NOERROR or out.right ~= RETURNVALUE_NOERROR then
		restore()
		return tell(player, spec.kind, out)
	end
	local tile = Tile(player:getPosition())
	if tile and tile:hasFlag(TILESTATE_PROTECTIONZONE) then
		local street = outsidePz(player:getPosition(), KILL_STREET)
		if street then
			player:teleportTo(street)
		end
	end
	-- next to the tester when a tile is free (a melee hit needs it adjacent), else within 3: the Demon walks in
	local spot = freeNear(player:getPosition(), nil, 1) or freeNear(player:getPosition(), nil, 3)
	local okM, m
	if spot then
		okM, m = pcall(Game.createMonster, KILL_MONSTER, spot, false, true)
	end
	if not okM or not m then
		restore()
		out.err = "no Demon next to the tester"
		return tell(player, spec.kind, out)
	end
	local w = {pid = player:getId(), melee = 0, off = 0, meleeSum = 0, offSum = 0, gated = 0, small = 0}
	pcall(countGate)
	fistWatch[m:getId()] = w
	m:registerEvent("TesterHelperDualFist")
	pcall(function() m:setMaxHealth(10000000) Chaos.heal(m, 10000000) end)
	-- player:setTarget skips the onTargetCombat callback a client attack runs, which registers the class's combat event
	-- on the target (monk_combat.lua, thief_combat.lua); without it the hits are the engine's bare ones (live run
	-- 2026-11-01)
	if Chaos and Chaos.registerOnce then
		Chaos.registerOnce(m, spec.event)
	else
		m:registerEvent(spec.event)
	end
	player:setTarget(m)
	local pid, mid = player:getId(), m:getId()
	addEvent(function()
		local p, mon = Player(pid), Creature(mid)
		fistWatch[mid] = nil
		if mon then
			mon:remove()
		end
		if not p then
			return
		end
		out.melee, out.off, out.meleeSum, out.offSum = w.melee, w.off, w.meleeSum, w.offSum
		out.gated, out.small = w.gated, w.small
		restore()
		tell(p, spec.kind, out)
	end, FIST_WATCH_MS)
end

function commands.fists(player)
	local voc = player:getVocation()
	local monk = ChaosMonk and ChaosMonk.isMonkLine and voc and ChaosMonk.isMonkLine(voc:getId()) or false
	-- the best pair the bot's level may wield (O580: the fixed pair of level 150 and 300 was refused below them, code 33)
	local ids = H.fistPair(player:getLevel(), ChaosFistWeapons and ChaosFistWeapons.items, FIST_IDS)
	dualProbe(player, {kind = "fists", ids = ids, able = monk, event = "ChaosMonkCombat"})
end

-- the Thief and Ninja dual wield (src-patch 0002, thief_combat.lua): a dagger in each hand; every melee hit of the main
-- hand brings an off-hand strike. Every other class (the Samurai too) must be refused the dagger in the shield hand.
-- Answer kind "blades": {able, left, right, melee, off, meleeSum, offSum, err}
local BLADE_IDS = {2379, 2379}

function commands.blades(player)
	local voc = player:getVocation()
	local able = ChaosClasses and ChaosClasses.isDualWielder and voc and ChaosClasses.isDualWielder(voc:getId()) or false
	dualProbe(player, {kind = "blades", ids = BLADE_IDS, able = able, event = "ChaosThiefCombat"})
end

function commands.riftrun(player, arg)
	local ok, ans = pcall(riftRun, player, arg)
	tell(player, "riftrun", ok and ans or {err = tostring(ans):sub(1, 120)})
end

-- ---------------------------------------------------------------- login: supplies once, hunt spot, info
local BACKPACK = 1988

-- a story bot starts as a new character does: the kit of newplayer.lua (ChaosNewPlayer.giveKit, the game's own list). testers.py
-- writes a past `lastlogin`, so the kit of a first login never came. Before the plain backpack: the kit brings its own
function T.starterKit(player)
	local NP = rawget(_G, "ChaosNewPlayer")
	if not NP or not NP.giveKit then
		return false, "no ChaosNewPlayer.giveKit"
	end
	local ok, given, why = pcall(NP.giveKit, player)
	if not ok or not given then
		return false, tostring(ok and why or given)
	end
	return true
end

-- a story bot of Act I starts at level 15 (LT_STORY_ACT 1). A player of that level has the weapon of retention_loot.lua's first unique (their
-- 150th kill); the game leaves tester bots out of it. The game's own rule and list choose it here: firstUniqueStep on the last kill, pickUnique.
-- -> {id, name, atk, worn, why}, nil in any other run
function T.firstUnique(player, bag)
	if not H.storyWalk() or os.getenv("LT_STORY_ACT") ~= "1" then
		return nil
	end
	local C, cfg = rawget(_G, "RetentionLootCore"), rawget(_G, "ChaosRetentionLootConfig")
	if not C or not cfg or not cfg.firstUnique or not ChaosUniqueByName or not ChaosMakeUnique then
		return {why = "no first unique on this server"}
	end
	if H.ownGold() then -- only at the kill that earns it (T.countKill): the prologue's kills are in the game's counter
		player:setStorageValue(cfg.firstUnique.storage, H.PROLOGUE_KILLS)
		return {later = tonumber(cfg.firstUnique.kills) or 150, from = H.PROLOGUE_KILLS}
	end
	if C.firstUniqueStep(cfg, (tonumber(cfg.firstUnique.kills) or 150) - 1, player:getLevel(), false) ~= "give" then
		return {why = "the rule gives none at level " .. player:getLevel()}
	end
	return T.handUnique(player, bag, C, cfg)
end

-- the piece the game's list gives this character, made and put in its hand. `late`: in the middle of a hunt, where a full bag may refuse the old
-- weapon: it is left behind then, as a player leaves it in the corpse, but only for a piece
-- that fits without it: the weights are read before anything moves, for a bot may carry more than it can after a lost level, and then the
-- engine gives nothing back into its hand either
function T.handUnique(player, bag, C, cfg, late)
	local entry = C.pickUnique(cfg, player:getVocation():getName(), player:getLevel(), ChaosUniqueByName)
	local item = entry and Game.createItem(entry.id, 1)
	if not item then
		return {why = "no first unique for the class"}
	end
	ChaosMakeUnique(item)
	local out = {id = entry.id, name = entry.name, atk = item:getAttribute(ITEM_ATTRIBUTE_ATTACK)}
	local slot, old = CONST_SLOT_LEFT, nil -- the hand of the kit's weapon, else the left one
	for _, s in ipairs({CONST_SLOT_LEFT, CONST_SLOT_RIGHT}) do
		local held = player:getSlotItem(s)
		if held and H.HAND_WEAPON_TYPES[ItemType(held:getId()):getWeaponType()] then
			slot, old = s, held
			break
		end
	end
	if late and old then -- O1327
		-- the engine's own count, the store bag with it. It says 0 at the limit and at any weight over it: how much over is not known then, and
		-- even a lighter piece may be refused, so the old weapon stays
		local free = player:getFreeCapacity()
		if free <= 0 or item:getWeight() > free + old:getWeight() then
			out.why = "too heavy, the old weapon stayed in the hand"
			return out
		end
	end
	local stays = old and (not bag or old:moveTo(bag) == false)
	local spare -- the old weapon while the piece is tried without it
	if stays and late then
		spare = old:clone()
		old:remove()
		stays = false
	end
	if stays then
		out.why = "the kit weapon stayed in the hand"
	else
		local rv = player:addItemEx(item, false, slot)
		if rv == RETURNVALUE_NOTENOUGHCAPACITY and late and old and not spare then -- O1327: at the weight a player carries, the old weapon stays behind for it
			spare = old:clone()
			old:remove()
			rv = player:addItemEx(item, false, slot)
		end
		out.worn = rv == RETURNVALUE_NOERROR
		out.left = out.worn and spare ~= nil or nil
		if not out.worn then
			if spare and player:addItemEx(spare, false, slot) ~= RETURNVALUE_NOERROR and bag then -- back in the hand, before the piece may fill the bag
				bag:addItemEx(spare)
			end
			out.why = "not worn: " .. tostring(rv)
		end
	end
	if not out.worn and bag then
		bag:addItemEx(item)
	end
	return out
end

-- O1308 (only with LT_OWN_GOLD): the gold every script gives or takes (the ledger of `paths`, T.wrapGold) and the Everfull drinks, counted a bot. The
-- NPCs run in a Lua state of their own: what they pay and take is read by the bot from its purse (tester_worldwalk.py own_potions)
T.purse = {}
-- what a player wears: {{id, name}} from the head down
function T.wornNow(player)
	local out = {}
	for slot = 1, 10 do
		local item = player.getSlotItem and player:getSlotItem(slot)
		if item and slot ~= CONST_SLOT_BACKPACK then
			out[#out + 1] = {item:getId(), item.getName and item:getName() or "?"}
		end
	end
	return out
end

function T.purseOpen(player)
	local name = player:getName()
	T.ledgers[name] = {rows = {}}
	T.wrapGold(rawget(_G, "Player"))
	T.purse[name] = {start = player:getMoney() + player:getBankBalance(), flask = {health = 0, mana = 0}, bought = {health = 0, mana = 0}, at = os.time(), kills = H.PROLOGUE_KILLS, began = H.PROLOGUE_KILLS, wore = T.wornNow(player),
		flees = 0, refused = {}, odd = {}, came = {health = {}, mana = {}}, went = {health = {}, mana = {}}, blind = {health = 0, mana = 0}, gone = {}, drinkers = {}}
	T.wrapPotions({Player = rawget(_G, "Player"), Container = rawget(_G, "Container"), Item = rawget(_G, "Item")})
	T.unsourced(player, T.purse[name])
	T.flaskWatch(player, T.purse[name])
	addEvent(T.purseTick, T.PURSE_TICK, name)
	T.watchKills()
	if T.purseWatched or not (ChaosPotions and ChaosPotions.amount) then
		return
	end
	T.purseWatched = true
	local amount = ChaosPotions.amount -- called once a line of every drink the server allowed; only the Everfull's names its tier (potions.lua)
	function ChaosPotions.amount(who, target, kind, roll, level, tier, ...)
		local p = T.purse[who:getName()]
		local row = p and (tier and p.flask or p.bought)
		if row and row[kind] then
			row[kind] = row[kind] + 1
		end
		if p and not tier then
			p.drinkers[T.scriptOf()] = true
		end
		return amount(who, target, kind, roll, level, tier, ...)
	end
end

-- the game's first unique for a bot on its own gold. retention_loot.lua counts every kill whose corpse is the character's in RL.finish and leaves
-- testers out; the same call counts here, on the game's own storage, by its own rule (firstUniqueStep) and list (pickUnique)
function T.watchKills()
	local RL = rawget(_G, "ChaosRetentionLoot")
	if T.killsWatched or not RL or not RL.finish then
		return
	end
	T.killsWatched = true
	local finish = RL.finish
	function RL.finish(state, monster, owner, ...)
		finish(state, monster, owner, ...)
		local p = state and owner and T.purse[owner:getName()]
		if p then
			local ok, err = pcall(T.countKill, owner, p)
			if not ok then
				p.first = {why = tostring(err)}
				print("[tester-helper] first unique of " .. owner:getName() .. ": " .. tostring(err))
			end
		end
	end
end

function T.countKill(player, p)
	p.kills = p.kills + 1
	if p.first then -- given, or failed: never a second try, so a failure cannot pass as a later kill's piece
		return
	end
	local C, cfg = RetentionLootCore, ChaosRetentionLootConfig
	local storage = cfg.firstUnique.storage
	local action, raw = C.firstUniqueStep(cfg, player:getStorageValue(storage), player:getLevel(), false)
	if action == "count" then
		player:setStorageValue(storage, raw)
	elseif action == "give" then
		player:setStorageValue(storage, raw) -- the game's counter ends here, whatever becomes of the piece
		local ok, got = pcall(T.handUnique, player, player:getSlotItem(CONST_SLOT_BACKPACK), C, cfg, true)
		p.first = ok and got or {why = tostring(got)}
		p.first.kill, p.first.secs, p.first.level = p.kills, os.time() - p.at, player:getLevel()
	else
		p.first = {why = "the rule gives none at level " .. player:getLevel()}
	end
end

-- O1311: what came in and no script of the game accounts for. An entry and an exit are two numbers: every script that puts potions in or takes them out is
-- written down as it does so (T.wrapPotions; the gold: T.wrapGold), so 20 in from nowhere show although 20 were sold before the next look. An entry with no game
-- script (`blind`, the ledger's "engine": the helper too, by design) is told at once. The rest is the bag against that book, every PURSE_TICK and at every
-- read: more than the book is an entry from nowhere (`odd`), less an exit no script made (`gone`). Not seen: an entry and an exit of the same size that both
-- pass every script by, inside one PURSE_TICK
T.PURSE_TICK, T.ODD_MAX = 1000, 12
function T.oddly(player, p, what, n)
	print(string.format("[tester-helper] %s: %d %s came in from no known source", player:getName(), n, what == "gold" and what or what .. " potions"))
	for i = #p.odd, T.ODD_MAX - 2, -1 do -- a long list: the later ones into the last row of their kind
		if p.odd[i] and p.odd[i][1] == what then
			p.odd[i][2] = p.odd[i][2] + n
			return
		end
	end
	p.odd[#p.odd + 1] = {what, n, os.time() - p.at, player:getLevel()}
end

-- O1315: every Everfull flask of the game's table by its id and tier (not one that waits in the inbox). A character has the two of tier 1, one of health and one of
-- mana, and the bot buys none: any more, from the first look on, is told once with its tier (`flask_odd`) and counts as no pass, whatever gave it. A look counts only
-- when every id was read; the statement is measured (`flask_ok`) only when the last look was read and shows both. Else `flask_why` says what is missing, never a zero
function T.flaskPair()
	local pair, lines = {}, {}
	local cfg = rawget(_G, "ChaosPotionsConfig")
	for _, e in ipairs(type(cfg) == "table" and cfg.everfull or {}) do
		if e.tier == 1 and (e.line == "health" or e.line == "mana") and not lines[e.line] then
			pair[e.id], lines[e.line] = 1, true
		end
	end
	return lines.health and lines.mana and pair or nil
end

function T.flaskRead(player)
	local held = {}
	for _, e in ipairs(ChaosPotionsConfig.everfull) do
		local ok, n = pcall(function() return player:getItemCount(e.id, -1, true) end)
		if not ok or type(n) ~= "number" then
			return nil, e.id
		end
		held[e.id] = n
	end
	return held
end

function T.flaskWatch(player, p)
	p.flasks, p.flaskOdd, p.flaskMost = p.flasks or {}, p.flaskOdd or {}, p.flaskMost or {}
	local pair = T.flaskPair()
	if not pair then
		p.flaskWhy = "the game's table does not name both flasks of tier 1"
		return
	end
	local held, failed = T.flaskRead(player)
	if not held then
		p.flaskWhy = "the count of item " .. failed .. " failed"
		return
	end
	p.flasks, p.flaskWhy = {}, nil
	for _, e in ipairs(ChaosPotionsConfig.everfull) do
		local n, most = held[e.id], p.flaskMost[e.id] or pair[e.id] or 0
		if n > most then
			p.flaskOdd[#p.flaskOdd + 1] = {e.id, e.line or e.key, e.tier or 1, n - most, os.time() - p.at, player:getLevel()}
			print(string.format("[tester-helper] %s: %d Everfull flask(s) of item %d, tier %d, more than it should have", player:getName(), n - most, e.id, e.tier or 1))
		end
		p.flaskMost[e.id] = math.max(n, most)
		p.flasks[e.id] = {n = n, line = e.line or e.key, tier = e.tier or 1}
		if pair[e.id] and n < 1 then
			p.flaskWhy = "the bag does not show the " .. e.line .. " flask, item " .. e.id
		end
	end
end

function T.unsourced(player, p)
	local rows = (T.ledgers[player:getName()] or {}).rows or {}
	local net, now = 0, {health = 0, mana = 0, gold = player:getMoney() + player:getBankBalance()}
	for _, r in pairs(rows) do
		net = net + r.gain - r.loss
	end
	local due, blind = {gold = net}, {gold = rows.engine and rows.engine.gain or 0}
	for _, line in ipairs({"health", "mana"}) do
		for _, id in ipairs(T.storyPotions[line]) do
			now[line] = now[line] + (tonumber(player:getItemCount(id)) or 0)
		end
		blind[line] = p.blind[line]
		due[line] = blind[line] - p.bought[line]
		for _, n in pairs(p.came[line]) do
			due[line] = due[line] + n
		end
		for src, n in pairs(p.went[line]) do -- the drink's own removal is `bought`
			due[line] = due[line] - (p.drinkers[src] and 0 or n)
		end
	end
	for _, what in ipairs({"health", "mana", "gold"}) do
		if p.seen then
			local more = (now[what] - p.seen[what]) - (due[what] - p.due[what])
			local odd = blind[what] - p.blindSeen[what] + math.max(0, more)
			if odd > 0 then
				T.oddly(player, p, what, odd)
			end
			if more < 0 then
				p.gone[what] = (p.gone[what] or 0) - more
			end
		end
	end
	p.seen, p.due, p.blindSeen = now, due, blind
end

function T.purseTick(name)
	local p = T.purse[name]
	if not p then
		return
	end
	local player = Player(name)
	if player then
		local ok, err = pcall(function() T.unsourced(player, p) T.flaskWatch(player, p) end)
		if not ok then
			print("[tester-helper] purse of " .. name .. ": " .. tostring(err))
		end
	end
	addEvent(T.purseTick, T.PURSE_TICK, name)
end

-- the balance, what made it, the potions and the first unique, all of one moment (`at`): the last one told is the report's
function T.purseTold(player)
	local name = player:getName()
	local p = T.purse[name]
	if not p then
		return nil
	end
	local by = {}
	for _, r in ipairs(H.ledgerRows((T.ledgers[name] or {}).rows)) do
		by[#by + 1] = {r.s, r.gain, r.loss}
	end
	local out = H.stockRow(function(id) return player:getItemCount(id) end, T.storyPotions.health, T.storyPotions.mana, player:getMoney() + player:getBankBalance())
	local cfg = rawget(_G, "ChaosRetentionLootConfig")
	T.unsourced(player, p)
	T.flaskWatch(player, p)
	out.flasks, out.flask_odd, out.flask_ok, out.flask_why = {}, p.flaskOdd, p.flaskWhy == nil, p.flaskWhy
	for id, f in pairs(p.flasks) do
		if f.n > 0 then
			out.flasks[#out.flasks + 1] = {id, f.line, f.tier, f.n}
		end
	end
	table.sort(out.flasks, function(a, b) return a[1] < b[1] end)
	out.cache = (T.ledgers[name] or {}).cache or {}
	out.wore, out.worn = p.wore, T.wornNow(player) -- O1344: at the start and now
	out.odd, out.refused, out.flees, out.came, out.went, out.gone = p.odd, p.refused, p.flees, {}, {}, p.gone
	for _, line in ipairs({"health", "mana"}) do
		for src, n in pairs(p.came[line]) do
			out.came[#out.came + 1] = {line, src, n}
		end
		for src, n in pairs(p.went[line]) do
			if not p.drinkers[src] then
				out.went[#out.went + 1] = {line, src, n}
			end
		end
	end
	out.start, out.by, out.flask, out.bought, out.at, out.first = p.start, by, p.flask, p.bought, os.time(), {kills = p.kills, need = cfg and cfg.firstUnique and cfg.firstUnique.kills or 150}
	for k, v in pairs(p.first or {}) do
		out.first[k] = v
	end
	return out
end

-- O1308: "!tester purse": T.purseTold; nothing changes
function commands.purse(player)
	tell(player, "purse", T.purseTold(player) or {err = "not a run on its own gold"})
end

-- the carried pieces the Loot Buyer pays more than DEAR_FROM for, dearest first: {{name, rarity, item level, gold}}; nil without a purse
T.DEAR_FROM, T.DEAR_MAX = 5000, 12
function T.dearTold(player)
	local P = ChaosItemPrices
	if not T.purse[player:getName()] or not (P and P.carried and P.sellPrice) then
		return nil
	end
	local out = {}
	for _, item in ipairs(P.carried(player)) do
		local gold = P.saleBlock(item) and 0 or P.sellPrice(item)
		if gold > T.DEAR_FROM then
			local info = P.instanceInfo(item)
			out[#out + 1] = {ItemType(item:getId()):getName(), ChaosRarity.name(info.rarity) or "no rarity", info.ilvl or 0, gold}
		end
	end
	table.sort(out, function(a, b) return a[4] > b[4] end)
	for i = #out, T.DEAR_MAX + 1, -1 do
		out[i] = nil
	end
	return out
end

T.KIT_SLOTS = {weapon = CONST_SLOT_LEFT, offhand = CONST_SLOT_RIGHT, helmet = CONST_SLOT_HEAD, armor = CONST_SLOT_ARMOR, legs = CONST_SLOT_LEGS,
	boots = CONST_SLOT_FEET}

-- O1307: a story bot of Acts II to VI wears the fixed set of its act and class (H.ACT_KITS) in place of the starter kit's pieces.
-- -> {act, rows = {{slot, id, name, why not worn}}, why}, nil in any other run
function T.actKit(player, bag, act)
	act = act or H.kitAct()
	if not act then
		return nil
	end
	local class = player:getVocation():getName()
	local out = {act = act, rows = {}}
	local rows = H.ACT_KITS[act][class]
	if not rows then
		out.why = "no set for a " .. tostring(class)
		return out
	end
	local okR, rules = pcall(dofile, "data/lib/chaos_equip_rules.lua")
	for _, slot in ipairs({CONST_SLOT_LEFT, CONST_SLOT_RIGHT}) do -- a two-handed starter weapon or a shield would refuse the new pair
		local old = player:getSlotItem(slot)
		if old then
			old:remove()
		end
	end
	for i, r in ipairs(rows) do
		local slot, id, name = T.KIT_SLOTS[r[1]], r[2], r[5]
		local why = H.kitRefused(okR and rules or nil, id, class, player:getLevel())
		if not why then
			local old = player:getSlotItem(slot)
			if old then
				old:remove()
			end
			why = grantPiece(player, bag, slot, {id = id}, 0, r[4], false)
		end
		out.rows[i] = {r[1], id, name, why ~= "ok" and why or nil}
	end
	return out
end

-- O1311: the kit's Everfull flasks from the inbox into the backpack, where a new player has them. testers.py writes a past `lastlogin`, so potions.lua gives them
-- at the login, before the bot has a backpack, and the engine refuses them everywhere but in the inbox: no bot ever had one to drink. -> the flasks it carries now
function T.flasksToBag(player, bag)
	local PT, n = rawget(_G, "ChaosPotions"), 0
	if not PT or not PT.everfullItems then
		return nil
	end
	for _, x in ipairs(PT.everfullItems(player)) do
		if T.carried(player, x.id) == 0 and bag and x.item:remove() then -- made again: moveTo refuses an item of a closed inbox
			PT.give(player, x.id, bag)
		end
		n = n + (T.carried(player, x.id) > 0 and 1 or 0)
	end
	if n < 2 then
		print("[tester-helper] " .. player:getName() .. " carries " .. n .. " of 2 Everfull flasks")
	end
	return n
end

-- O1343: the bag, the gold and the hand of a staged scenario (H.staged), once the kit is on: the kit's potions and coins go, the class's first unique comes
-- into the hand without its 150 kills. -> what the bot really has then, for the report
function T.stage(player, bag, S)
	for _, ids in pairs(T.storyPotions) do
		for _, id in ipairs(ids) do
			local n = player:getItemCount(id)
			if n > 0 then
				player:removeItem(id, n)
			end
		end
	end
	if player:getMoney() > 0 then
		player:removeMoney(player:getMoney())
	end
	player:setBankBalance(S.gold)
	for _, row in ipairs({S.health, S.mana}) do
		local left = row[2]
		while left > 0 do
			bag:addItem(row[1], math.min(100, left))
			left = left - 100
		end
	end
	local C, cfg = rawget(_G, "RetentionLootCore"), rawget(_G, "ChaosRetentionLootConfig")
	local weapon, set
	if S.kit then
		local old = player:getSlotItem(CONST_SLOT_LEFT)
		if old then
			old:moveTo(bag) -- the kit's wand goes to the bag as in the other scenarios: they sell it, so the gold stays the same
		end
		set = T.actKit(player, bag, S.kit) -- its own weapon, so no unique
	else
		weapon = T.handUnique(player, bag, C, cfg, true)
	end
	player:setStorageValue(cfg.firstUnique.storage, tonumber(cfg.firstUnique.doneValue) or 1000000)
	local out = {level = player:getLevel(), gold = player:getMoney() + player:getBankBalance(), health = player:getItemCount(S.health[1]), mana = player:getItemCount(S.mana[1]), magic = player:getMagicLevel(), worn = {}, ids = {}}
	for slot = 1, 10 do
		local item = player:getSlotItem(slot)
		if item then
			out.worn[#out.worn + 1], out.ids[#out.ids + 1] = item:getName(), item:getId()
		end
	end
	return out, weapon, set
end

local function supplies(player)
	if player:getStorageValue(STORE + 1) == 1 then
		return
	end
	local story, gold, supply = H.storyWalk(), GOLD, nil
	if story then
		local before = player:getMoney()
		local okK, whyK = T.starterKit(player)
		if not okK then
			print("[tester-helper] starter kit of " .. player:getName() .. " failed: " .. tostring(whyK))
		end
		-- the kit's own gold counts in the test gold: a story bot never starts with more than before the kit
		local kitGold = math.max(0, player:getMoney() - before)
		gold = H.ownGold() and 0 or math.max(0, GOLD - kitGold)
		supply = {kit = okK, kitGold = kitGold, gold = gold, health = H.ownGold() and 0 or SUPPLIES[1][2], mana = H.ownGold() and 0 or SUPPLIES[2][2]}
		T.supply[player:getName()] = supply
	end
	local bag = player:getSlotItem(CONST_SLOT_BACKPACK)
	if not bag then
		bag = player:addItem(BACKPACK, 1, false, 1, CONST_SLOT_BACKPACK)
	end
	-- F5 buys a level-appropriate weapon at the Gambler. The Mystic kit wand requires level 250.
	-- A story bot wears the starter kit above, never the staff's.
	local K = not H.riftCombatOnly() and not story and ChaosTestKit
	local kit = K and K.kits and K.kindFor and K.kits[K.kindFor(player:getVocation():getId())]
	for _, slot in ipairs({CONST_SLOT_LEFT, CONST_SLOT_RIGHT}) do
		local id = kit and kit.slots and kit.slots[slot]
		if id and not player:getSlotItem(slot) then
			player:addItem(id, 1, false, 1, slot) -- the plain item: no ChaosMakeUnique
		end
	end
	if supply then
		local okF, flasks = pcall(T.flasksToBag, player, bag)
		supply.flasks = okF and flasks or nil
		if not okF then
			print("[tester-helper] the flasks of " .. player:getName() .. ": " .. tostring(flasks))
		end
		local okW, weapon = pcall(T.firstUnique, player, bag)
		supply.weapon = okW and weapon or not okW and {why = tostring(weapon)} or nil
		local okS, set = pcall(T.actKit, player, bag)
		supply.set = okS and set or not okS and {act = H.kitAct(), rows = {}, why = tostring(set)} or nil
	end
	for _, s in ipairs(H.ownGold() and {} or SUPPLIES) do
		if bag then
			bag:addItem(s[1], s[2])
		else
			player:addItem(s[1], s[2])
		end
	end
	if player.setBankBalance then
		player:setBankBalance(player:getBankBalance() + gold)
	end
	local staged = H.staged()
	if staged then
		local ok, has, weapon, set = pcall(T.stage, player, bag, staged)
		supply.staged = ok and has or {why = tostring(has)}
		supply.weapon = ok and (weapon or not staged.kit and supply.weapon) or nil
		supply.set = ok and set or supply.set
	end
	if H.ownGold() then
		T.purseOpen(player)
	end
	if staged and supply.weapon and supply.weapon.worn then -- counted as given: T.countKill gives no second one
		local p = T.purse[player:getName()]
		p.kills, p.began, p.first = 150, 150, {id = supply.weapon.id, name = supply.weapon.name, atk = supply.weapon.atk, worn = true, kill = 150, secs = 0, level = player:getLevel()}
	end
	player:setStorageValue(STORE + 1, 1)
end

-- a bot that logs in on ground above its level (a relog loop at a deadly spot: 509 of the 3241 deaths of the live run of
-- 2026-11-15 came within 5 s of the login) goes to the temple at once, outside the protection zones only. The bot then
-- walks back to a hunt of its level through `!tester hunt` (safeHunt), as a player's town portal would take it.
local function loginGuard(id)
	local p = Player(id)
	if not p or not eligible(p) then
		return
	end
	local tile = Tile(p:getPosition())
	if tile and tile:hasFlag(TILESTATE_PROTECTIONZONE) then
		return
	end
	local hot = H.hotSpot(p:getLevel(), monstersNear(p:getPosition(), HUNT_CHECK + 3))
	if hot then
		H.rememberHot(T.hot, p:getPosition(), hot[2], os.time())
		print(string.format("[tester-helper] %s logged in next to %s (level %s) at level %d: sent to the temple",
			p:getName(), tostring(hot[1]), tostring(hot[2]), p:getLevel()))
		p:teleportTo(temple(p))
	end
end

local login = CreatureEvent("TesterHelperLogin")
function login.onLogin(player)
	if not eligible(player) then
		return true
	end
	player:registerEvent("TesterHelperHealth")
	player:registerEvent("TesterHelperDeath")
	T.ids[player:getId()] = true
	T.hits[player:getId()] = nil
	T.guard[player:getId()] = nil
	T.loginAt[player:getId()] = os.time()
	if not huntPos(player) then
		local p = player:getPosition()
		player:setStorageValue(STORE + 2, p.x)
		player:setStorageValue(STORE + 3, p.y)
		player:setStorageValue(STORE + 4, p.z)
	end
	-- A continuous walk keeps the ordinary first kit only. A natural respawn
	-- must not refill the bag or move the character to another temple.
	local route = os.getenv and os.getenv("LT_MODE") == "worldwalk" and os.getenv("LT_ONLY")
	pcall(supplies, player)
	local id = player:getId()
	-- A revived F5 tester stays in the same run with the remaining stock.
	if not H.riftCombatOnly() and route ~= "foot" and not H.storyWalk() then
		pcall(topUp, player)
		addEvent(function() pcall(loginGuard, id) end, 300)
	end
	addEvent(function()
		local p = Player(id)
		if p and eligible(p) then
			info(p)
		end
	end, 1500)
	return true
end
login:type("login")
login:register()

local logout = CreatureEvent("TesterHelperLogout")
function logout.onLogout(player)
	T.ids[player:getId()] = nil
	T.guard[player:getId()] = nil
	T.seq[player:getId()] = nil
	T.hits[player:getId()] = nil
	T.loginAt[player:getId()] = nil
	return true
end
logout:type("logout")
logout:register()

-- ---------------------------------------------------------------- anomalies
-- O1240: `!tester campaign guard on` (closed test mode only): no hit takes health or mana from this tester until `guard off`, a
-- logout or the closed mode off. Only the second look of the world walk at a skipped place uses it (tester_worldwalk.recheck_skips)
function T.guarded(creature, primaryType)
	return T.guard[creature:getId()] == true and primaryType ~= COMBAT_HEALING and eligible(creature) and closedOn()
end
-- O1240: `!tester campaign clear`, for a guarded tester only: the monsters on its floor within 9 x 7 tiles leave the map without a kill
-- (no loot, no experience; their spawns bring them back). A boss, a summon and a hunt of a real player on the screen stay as they are
function T.clearRound(player)
	local seen, gone = Game.getSpectators(player:getPosition(), false, false, 9, 9, 7, 7) or {}, 0
	for _, c in ipairs(seen) do
		if c:isPlayer() and not eligible(c) then
			return 0
		end
	end
	for _, c in ipairs(seen) do
		local mt = c:isMonster() and not c:getMaster() and c:getType()
		if mt and not mt:isBoss() and c:remove() then
			gone = gone + 1
		end
	end
	return gone
end
do -- the file is at the 200 locals a Lua chunk may have
	local guardMana = CreatureEvent("TesterHelperGuardMana")
	function guardMana.onManaChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
		if T.guarded(creature, primaryType) then
			return 0, primaryType, 0, secondaryType
		end
		return primaryDamage, primaryType, secondaryDamage, secondaryType
	end
	guardMana:type("manachange")
	guardMana:register()
end

local health = CreatureEvent("TesterHelperHealth")
function health.onHealthChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	if T.guarded(creature, primaryType) then
		return 0, primaryType, 0, secondaryType
	end
	if primaryType ~= COMBAT_HEALING and eligible(creature) then
		local raw = H.damageOf(primaryDamage, primaryType, secondaryDamage, secondaryType)
		-- O970: this event runs before the hit cap events (RF.capLast moves them last): record what lands after the cap
		local okCap, share, pool = pcall(function()
			if not (attacker and ChaosHitCap and ChaosHitCapCore) then
				return nil
			end
			-- O983 (v70): the health part of a hit is at most share x maxHealth (hitcap_core.lua H.cutHealth), shield up or not
			local poolH = ChaosHitCapCore.pool(creature:getMaxHealth(), 0, false)
			return ChaosHitCap.shareOf(attacker, creature), poolH
		end)
		local dmg = okCap and H.landed(raw, share, pool) or raw
		local hit = {kind = "taken", damage = dmg, health = creature:getHealth(), maxHealth = creature:getMaxHealth(),
			level = creature:getLevel(), raw = raw > dmg and raw or nil}
		local id = creature:getId()
		T.hits[id] = T.hits[id] or {}
		H.pushHit(T.hits[id], os.time(), {damage = dmg, raw = raw, by = attacker and attacker:getName() or "?",
			hp = creature:getHealth()})
		local rule = H.hitAnomaly(hit)
		if rule then
			hit.who = creature:getName()
			hit.by = attacker and attacker:getName() or "?"
			hit.byLevel = attacker and attacker.getMonsterLevel and attacker:getMonsterLevel() or nil
			anomaly(rule, hit)
		end
	end
	return primaryDamage, primaryType, secondaryDamage, secondaryType
end
health:type("healthchange")
health:register()

-- O697: where a hit came from (H.hitKind): the attacker, the master of a summon, whether that is a tester, the origin of a damage over time
local function hitKindOf(creature, attacker, origin)
	if not attacker then
		return H.hitKind(nil)
	end
	local p, summon = attacker, false
	if not p:isPlayer() and p.getMaster and p:getMaster() then
		p, summon = p:getMaster(), true
	end
	local cond = rawget(_G, "ORIGIN_CONDITION")
	return H.hitKind({attacker = true, self = attacker:getId() == creature:getId(), tester = p:isPlayer() and eligible(p) and true or false, summon = summon,
		dot = cond ~= nil and origin == cond})
end

-- Only direct weapon and spell hits on this solo run's own monsters. The run survives a relog.
function H.riftHit(run, id, origin, damage)
	if not run or run.state ~= "running" or run.size ~= 1 or not origin or damage <= 0 then return end
	local phase = run.bossIds and run.bossIds[id] and "boss" or run.aliveIds and run.aliveIds[id] and "pack"
	-- O359: the Mystic's wand uses origin 5 even when the engine exports no Lua constant.
	local weapon = origin == ORIGIN_MELEE or origin == ORIGIN_RANGED or origin == (ORIGIN_WAND or 5)
	local kind = origin == ORIGIN_SPELL and "Spell" or weapon and "Weapon"
	if phase and kind then
		local key = phase .. kind
		run.testerHits = run.testerHits or {}
		run.testerHits[key] = (run.testerHits[key] or 0) + damage
	end
end

-- v89: the damage event on every monster of the run, once each. The bot clicks its own target, so the aim of the loop no longer puts it there
function H.riftWatch(run)
	run.testerWatched = run.testerWatched or {}
	for _, ids in ipairs({run.aliveIds or {}, run.bossIds or {}}) do
		for id in pairs(ids) do
			local m = not run.testerWatched[id] and Monster(id)
			if m then
				m:registerEvent("TesterHelperDealt")
				run.testerWatched[id] = true
			end
		end
	end
end

-- on monsters a tester hits: damage dealt by a tester (or its summon)
local dealt = CreatureEvent("TesterHelperDealt")
function dealt.onHealthChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	if primaryType ~= COMBAT_HEALING and attacker then
		local p = attacker
		if not p:isPlayer() and p:getMaster() then
			p = p:getMaster()
		end
		if eligible(p) then
			local dmg = H.damageOf(primaryDamage, primaryType, secondaryDamage, secondaryType)
			if dmg > 0 and p:isPlayer() then -- O695: the tally the party fight's report reads
				if p == attacker and ChaosRift and ChaosRift.runOf and ChaosRift.runOf[p:getId()] and H.riftCombatOnly() then
					H.riftHit(ChaosRift.runOf[p:getId()], creature:getId(), origin, dmg)
				end
				local PNb = ChaosPinnacle
				local okB, isBoss = pcall(function() return PNb and PNb.isBoss and PNb.isBoss(creature) end)
				T.dealt = T.dealt or {}
				H.dealtAdd(T.dealt, p:getId(), okB and isBoss and true or false, dmg, hitKindOf(creature, attacker, origin))
			end
			local hit = {kind = "dealt", damage = dmg, level = p:getLevel()}
			local rule = H.hitAnomaly(hit)
			if rule then
				hit.who = p:getName()
				hit.target = creature:getName()
				anomaly(rule, hit)
			end
		end
	end
	return primaryDamage, primaryType, secondaryDamage, secondaryType
end
dealt:type("healthchange")
dealt:register()

-- O697: the boss's LAST event. The events a hit's first attacker registers on a monster (the passive tree's damage pool, gems, supports, charms, item
-- powers, the weapon style ...) run in the order they were registered, so TesterHelperDealt, put on the boss when a tester first aims at it, sees a hit
-- BEFORE them: the party video (O689) counted 4.25M of the 10.13M the boss lost. This event is taken off the boss and put on again at every round of
-- the loop (carryBoss), which puts it behind them: what it reads is the damage of the chain, from anyone (an attacker that is no tester, no attacker at
-- all, the boss itself), and the loop reads the boss's health, so a fall that no event saw shows as lost minus seen (H.ledgerNew). TEST ONLY: it
-- changes no number of the hit.
local dealtLate = CreatureEvent("TesterHelperDealtLate")
function dealtLate.onHealthChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	pcall(function()
		local dmg = H.damageOf(primaryDamage, primaryType, secondaryDamage, secondaryType)
		if dmg <= 0 then
			return
		end
		local L = T.bossLedger
		if not L or L.boss ~= creature:getId() then
			L = H.ledgerNew(creature:getId())
			T.bossLedger = L
		end
		local kind = hitKindOf(creature, attacker, origin)
		local landed = H.ledgerHit(L, creature:getHealth(), dmg, kind)
		if landed > 0 and (kind == "player" or kind == "summon" or kind == "dot") then
			local p = attacker
			if not p:isPlayer() then
				p = p:getMaster()
			end
			T.dealtLate = T.dealtLate or {}
			-- O700: the same hit by origin and by damage type (shares of the final damage: the report says where the boss's health went)
			local src = H.originName(origin, {spell = rawget(_G, "ORIGIN_SPELL"), melee = rawget(_G, "ORIGIN_MELEE"), ranged = rawget(_G, "ORIGIN_RANGED"),
				cond = rawget(_G, "ORIGIN_CONDITION"), none = rawget(_G, "ORIGIN_NONE")})
			local names = {}
			for _, n in ipairs({"physical", "energy", "earth", "fire", "ice", "holy", "death", "drown"}) do
				local v = rawget(_G, "COMBAT_" .. n:upper() .. "DAMAGE")
				if v ~= nil then
					names[v] = n
				end
			end
			local parts = H.damageParts(primaryDamage, primaryType, secondaryDamage, secondaryType, names)
			local sum = 0
			for _, v in pairs(parts) do
				sum = sum + v
			end
			if sum > 0 and landed < sum then -- the hit was cut to the health left: the parts keep their shares of what landed
				for n, v in pairs(parts) do
					parts[n] = v * landed / sum
				end
			end
			H.dealtAdd(T.dealtLate, p:getId(), true, landed, kind, src, parts)
		end
	end)
	return primaryDamage, primaryType, secondaryDamage, secondaryType
end
dealtLate:type("healthchange")
dealtLate:register()

-- the boss of a fight carries both damage events, the late one last, and the ledger reads its health (O697)
local function carryBoss(boss)
	boss:registerEvent("TesterHelperDealt")
	pcall(function() boss:unregisterEvent("TesterHelperDealtLate") end)
	boss:registerEvent("TesterHelperDealtLate")
	local L = T.bossLedger
	if not L or L.boss ~= boss:getId() then
		L = H.ledgerNew(boss:getId())
		T.bossLedger = L
	end
	H.ledgerSample(L, boss:getHealth())
end

-- on the party kill check's monster: who hit it (TesterKillHits)
local killHits = CreatureEvent("TesterHelperKillHits")
function killHits.onHealthChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	local w = TesterKillHits[creature:getId()]
	if w and attacker and primaryType ~= COMBAT_HEALING then
		local p = attacker
		if not p:isPlayer() and p:getMaster() then
			p = p:getMaster()
		end
		if p:isPlayer() then
			w[p:getId()] = (w[p:getId()] or 0) + math.abs(primaryDamage or 0) + math.abs(secondaryDamage or 0)
		end
	end
	return primaryDamage, primaryType, secondaryDamage, secondaryType
end
killHits:type("healthchange")
killHits:register()

-- what a story bot had when it died: worn gear, health before the last hit, mana, every potion kind, the monsters round it, who hit
-- it and where. The engine runs this event before it drops the loot, so the gear is still worn
T.SLOT_NAMES = {"head", "necklace", "backpack", "armor", "right hand", "left hand", "legs", "feet", "ring", "ammo"}

function T.deathScene(player, hits, now)
	local out = {pos = posOf(player:getPosition()), mana = player:getMana(), maxMana = player:getMaxMana(), worn = {}, potions = {},
		by = H.hitsBy(hits, now), near = 0, onMe = 0}
	local last = hits and hits[#hits]
	out.health = last and last.hp or nil
	for slot, name in ipairs(T.SLOT_NAMES) do
		local item = player:getSlotItem(slot)
		if item then
			out.worn[#out.worn + 1] = {slot = name, id = item:getId(), name = ItemType(item:getId()):getName()}
		end
	end
	local function potion(id)
		local n = T.carried(player, id)
		if n > 0 then
			out.potions[#out.potions + 1] = {id = id, name = ItemType(id):getName(), n = n}
		end
	end
	for _, line in ipairs({"health", "mana"}) do
		for _, row in ipairs(H.STOCK_POTIONS[line]) do
			potion(row[1])
		end
	end
	for _, e in ipairs(ChaosPotionsConfig and ChaosPotionsConfig.everfull or {}) do
		potion(e.id)
	end
	local rows, names = T.foeRows(player), {}
	for _, f in ipairs(rows) do
		out.near = out.near + (f.dist <= 2 and 1 or 0)
		out.onMe = out.onMe + (f.onMe and 1 or 0)
		names[f.name] = (names[f.name] or 0) + 1
	end
	out.foes, out.foeNames = #rows, names
	return out
end

local death = CreatureEvent("TesterHelperDeath")
function death.onDeath(creature, corpse, killer, mostDamageKiller)
	if eligible(creature) then
		local id = creature:getId()
		local started = T.loginAt[id]
		local rec = H.deathRecord(T.hits[id], os.time(), {who = creature:getName(),
			level = creature:getLevel(), killer = killer and killer:getName() or "?", maxHealth = creature:getMaxHealth(),
			secsOnline = started and os.time() - started or nil})
		if H.storyWalk() then
			local okS, scene = pcall(T.deathScene, creature, T.hits[id], os.time())
			if okS then
				for k, v in pairs(scene) do
					rec[k] = v
				end
			else
				rec.sceneError = tostring(scene):sub(1, 120)
			end
			creature:sendTextMessage(MESSAGE_INFO_DESCR, H.encode("death", rec)) -- no command number: it answers none
		end
		print("[tester-event] " .. H.json(rec))
		T.hits[id] = nil
		-- O802: a monster far above the tester killed it: its hunt spot is hot for the next look (safeHunt, `hunt`)
		local k = killer or mostDamageKiller
		if k and k.isMonster and k:isMonster() and not k:getMaster() then
			local lv = Chaos.monsterHuntingLevel(k, 0)
			if H.hotSpot(creature:getLevel(), {{k:getName(), lv}}) then
				H.rememberHot(T.hot, creature:getPosition(), lv, os.time())
				local hp, at = huntPos(creature), creature:getPosition()
				if hp and hp.z == at.z and math.max(math.abs(hp.x - at.x), math.abs(hp.y - at.y)) <= 2 * H.HOT_CELL then
					H.rememberHot(T.hot, hp, lv, os.time())
				end
			end
		end
	end
	return true
end
death:type("death")
death:register()

local xp = EventCallback
xp.onGainExperience = function(self, source, exp, rawExp)
	if eligible(self) then
		local rule = H.xpAnomaly(self:getLevel(), exp)
		if rule then
			anomaly(rule, {who = self:getName(), level = self:getLevel(), gained = exp,
				source = source and source:getName() or "?"})
		end
	end
	return exp
end
xp:register(999)

local function scanItems(player)
	local seen = 0
	local function walk(container, depth)
		for i = 0, container:getSize() - 1 do
			local item = container:getItem(i)
			if item then
				seen = seen + 1
				local it = ItemType(item:getId())
				local attrs = {}
				for _, key in ipairs({"attack", "defense", "armor", "extradefense", "hitchance"}) do
					local ok, v = pcall(function() return item:getAttribute(key) end)
					if ok and type(v) == "number" then
						attrs[key] = v
					end
				end
				local rule = H.itemAnomaly({count = item:getCount(), stackable = it:isStackable(), attrs = attrs})
				if rule then
					anomaly(rule, {who = player:getName(), item = it:getName(), id = item:getId(), count = item:getCount()})
				end
				if depth < 3 and item:isContainer() then
					walk(item, depth + 1)
				end
			end
			if seen > 500 then
				return
			end
		end
	end
	local bp = player:getSlotItem(CONST_SLOT_BACKPACK)
	if bp and bp:isContainer() then
		walk(bp, 0)
	end
end

-- ---------------------------------------------------------------- targets
local function nearestMonster(player)
	local pos = player:getPosition()
	local list, story = {}, H.storyWalk()
	for _, c in ipairs(Game.getSpectators(pos, false, false, RANGE, RANGE, RANGE, RANGE)) do
		if c:isMonster() and not (story and not player:canSeeCreature(c)) then -- O1266 (v101): the engine drops an invisible target
			list[#list + 1] = {pos = c:getPosition(), health = c:getHealth(), owned = c:getMaster() ~= nil, id = c:getId(), c = c}
		end
	end
	local best = H.nearest(pos, list, RANGE)
	return best and best.c
end

-- O652: inside a PvP place a tester without a target aims at a foe tester (ChaosTesters.pvpFoe: both testers, the closed switch on, one place, the
-- place's own rule: the other team, nobody protected), never at a player and never outside a place. player:setTarget skips the callbacks, so this
-- is the bot's own rule; the server's guard (testers.lua) still cancels any hit the rules refuse.
local function pvpAim(player)
	local X = ChaosTesters
	if not (X and X.pvpFoe and X.pvpPlace and X.pvpPlace(player)) then
		return
	end
	local pos = player:getPosition()
	local list = {}
	for _, c in ipairs(Game.getSpectators(pos, false, true, RANGE, RANGE, RANGE, RANGE)) do
		if c:isPlayer() and c:getId() ~= player:getId() then
			local ok, foe = pcall(X.pvpFoe, player, c)
			list[#list + 1] = {pos = c:getPosition(), tester = eligible(c) and true or false, foe = ok and foe == true, health = c:getHealth(), id = c:getId(), c = c}
		end
	end
	local pick = H.pvpTarget(pos, list, RANGE)
	if pick then
		player:setTarget(pick.c)
		player:setDirection(H.directionTo(pos, pick.pos))
		return true
	end
	return false
end

-- phase 8c: `!tester pvp aim`: a bot inside a PvP place takes the foe tester as its target even when it aims at a monster of the zone (the Marches hold monsters:
-- a spell cast at a monster is no PvP hit). -> true when a foe was picked
pvpAimNow = function(player)
	local cur = player:getTarget()
	if cur and cur:isPlayer() then
		return true
	end
	local X = ChaosTesters
	if not (X and X.pvpFoe and X.pvpPlace and X.pvpPlace(player)) then
		return false
	end
	local ok, picked = pcall(pvpAim, player)
	return ok and picked == true
end

-- one round of the loop. Returns true when the loop ends (the helper file is gone)
local function stepBody()
	T.step = T.step + 1
	local g = T.step % GROUPS
	for id in pairs(T.ids) do
		if id % GROUPS == g then
			local player = Player(id)
			if not player or not eligible(player) then
				T.ids[id] = nil -- gone, or not a tester: never acted on
			else
				local addUp = false
				if ChaosPinnacle and ChaosPinnacle.priorityTarget then
					-- O681: inside a pinnacle fight the add that shields, empowers or channels comes before the boss ("Break them!"), as a person aims
					local okP, add = pcall(ChaosPinnacle.priorityTarget, player)
					addUp = okP and add and true or false
					local cur = player:getTarget()
					if okP and add and (not cur or cur:getId() ~= add:getId()) then
						add:registerEvent("TesterHelperDealt")
						player:setTarget(add)
						player:setDirection(H.directionTo(player:getPosition(), add:getPosition()))
					end
				end
				if not addUp then
					-- O695: inside a pinnacle fight a person hits the boss, not the nearest monster; the loop aimed at the nearest one and kept it (an add of
					-- a phase, a stray) until it died. The boss also carries the damage event, so the tally sees every hit on it, an area spell included
					local PNa = ChaosPinnacle
					if PNa and PNa.bossOf then
						local okB, boss = pcall(PNa.bossOf, player)
						if okB and boss then
							pcall(carryBoss, boss)
							local cur = player:getTarget()
							if (not cur or cur:getId() ~= boss:getId()) and H.withinReach(player:getPosition(), boss:getPosition(), BOSS_AIM) then
								player:setTarget(boss)
								player:setDirection(H.directionTo(player:getPosition(), boss:getPosition()))
							end
						end
					end
				end
				if not addUp then
					-- O990: a tester with a boss copy of its own (`!tester boss spawn`) hits the copy, not the nearest monster: live run
					-- 48918307807 aimed a level 1800 Elementalist at the hunt pack round the copy for 342 s and the copy was never hurt
					local TBc = rawget(_G, "ChaosTestersBoss")
					if TBc and TBc.copyOf then
						local okC, cid = pcall(TBc.copyOf, player)
						local copy = okC and cid and Monster(cid) or nil
						if copy then
							local cur = player:getTarget()
							if (not cur or cur:getId() ~= copy:getId()) and H.withinReach(player:getPosition(), copy:getPosition(), BOSS_AIM) then
								copy:registerEvent("TesterHelperDealt")
								player:setTarget(copy)
								player:setDirection(H.directionTo(player:getPosition(), copy:getPosition()))
							end
						end
					end
				end
				if not player:getTarget() then
					pcall(pvpAim, player) -- O652: a foe tester inside a PvP place first
				end
				if not player:getTarget() then
					local monster = nearestMonster(player)
					if monster then
						monster:registerEvent("TesterHelperDealt")
						player:setTarget(monster)
						player:setDirection(H.directionTo(player:getPosition(), monster:getPosition()))
					end
				end
				-- O86: a summon that targets its owner or an ally, or an owner stuck with its own summon
				if player.getSummons and #(player:getSummons() or {}) > 0 then
					local okS, snap = pcall(summonSnapshot, player)
					if okS then
						T.seen = T.seen or {}
						for _, a in ipairs(H.summonAnomalies(snap, os.time(), T.seen)) do
							anomaly(a.rule, {who = a.who, summon = a.summon, kind = a.kind, level = player:getLevel()})
						end
					end
				end
				if T.step % 120 == g then -- every minute
					pcall(scanItems, player)
				end
			end
		end
	end
	if T.step % 120 == 0 then -- once a minute: the testers in game, on the server console
		local n = 0
		for _ in pairs(T.ids) do
			n = n + 1
		end
		local line = H.onlineLine(n, T.lastOnline, T.step / 120)
		if line then
			print(line)
		end
		T.lastOnline = n
	end
	-- testers stop removed this file: the loop ends (the server restart drops the rest of the helper)
	if T.step % 20 == 0 and not T.present() then
		T.started = false
		print("[tester-helper] stopped: " .. T.FILE .. " is gone")
		return true
	end
	return false
end

-- The loop is a timer: an error in a round (a monster that left, a player that logged out between two lines) must neither
-- throw into the engine as "Lua Script Error ... in a timer event" nor end the loop for every tester (O579). A round that
-- fails is printed once a minute at most and the next round runs.
local function step()
	local ok, stopped = pcall(stepBody)
	if not ok then
		local now = os.time()
		if not T.lastStepError or now - T.lastStepError >= 60 then
			T.lastStepError = now
			print("[tester-helper] error in the loop: " .. tostring(stopped))
		end
		stopped = false
	end
	if not stopped then
		addEvent(step, STEP_MS)
	end
end
T.step_fn = step

-- ---------------------------------------------------------------- O653 what the bot's own drops can do
-- "!tester found": reads the backpack and the worn gear (never gives or moves anything). Orbs by key (ChaosCrafting.orbByKey), gems, runes, charms,
-- cards, and the pieces with their set, unique and jewelry facts; H.foundReport scores them (H.chaseScore knows sets). The crafting window, the
-- use-with of a gem and the move to a worn slot are the bot's own packets.
local function flag(f)
	local ok, v = pcall(f)
	return ok and v and true or false
end

local function foundRows(player, bag)
	local orbOf = {}
	for key, orb in pairs((ChaosCrafting and ChaosCrafting.orbByKey) or {}) do
		if type(orb) == "table" and orb.id then
			orbOf[orb.id] = key
		end
	end
	local cardOf = {}
	local okC, cards = pcall(function() return ChaosCardsCore and ChaosCardsCore.cardIds and ChaosCardsCore.cardIds() end)
	for _, id in ipairs(okC and cards or {}) do
		cardOf[id] = true
	end
	local rows = {}
	for i = 0, bag:getSize() - 1 do
		local item = bag:getItem(i)
		if item then
			local id = item:getId()
			local it = ItemType(id)
			local slot = bagSlotOf(it)
			local row = {i = i, id = id, cid = it:getClientId(), n = item:getCount(), slot = slot, orb = orbOf[id],
				gem = flag(function() return ChaosGems and ChaosGems.isGem and ChaosGems.isGem(id) end),
				rune = flag(function() return ChaosSupports and ChaosSupports.isRune and ChaosSupports.isRune(id) end),
				charm = flag(function() return ChaosCharms and ChaosCharms.isCharm and ChaosCharms.isCharm(item) end),
				card = cardOf[id] or nil}
			if slot then
				row.score = pieceScore(item, it)
				local okS, set = pcall(function() return ChaosItemSets and ChaosItemSets.pieceOf and ChaosItemSets.pieceOf(item) end)
				row.set = okS and set and set.key or nil
				row.unique = flag(function() return item:getCustomAttribute("chaos_unique") ~= nil end)
				row.jewelry = slot == CONST_SLOT_NECKLACE or slot == CONST_SLOT_RING
			end
			rows[#rows + 1] = row
		end
	end
	return rows
end

-- O662: the weapon rows of the backpack and of the hands (read only; the weapon type 4 is a shield, 7 an ammunition, 0 no weapon)
local function handRow(item)
	local it = ItemType(item:getId())
	local wt = it:getWeaponType() or 0
	if not H.HAND_WEAPON_TYPES[wt] then
		return nil
	end
	local bits = it:getSlotPosition() or 0
	local ilvl = 0
	if ChaosCrafting and ChaosCrafting.levelOf then
		local ok, v = pcall(function() return ChaosCrafting.levelOf(item) end)
		ilvl = ok and tonumber(v) or 0
	end
	local atk = H.storyWalk() and tonumber(item:getAttribute(ITEM_ATTRIBUTE_ATTACK)) or 0 -- v101: a unique's own attack, not its base item's
	return {id = item:getId(), cid = it:getClientId(), wt = wt, il = ilvl, sc = pieceScore(item, it), two = math.floor(bits / 2048) % 2 == 1,
		atk = atk > 0 and atk or nil}
end

function H.handRows(bag)
	local rows = {}
	for i = 0, bag:getSize() - 1 do
		local item = bag:getItem(i)
		local row = item and handRow(item)
		if row then
			row.i = i
			rows[#rows + 1] = row
		end
	end
	return rows
end

function H.handWorn(player)
	local worn = {}
	for _, slot in ipairs({CONST_SLOT_LEFT, CONST_SLOT_RIGHT}) do
		local item = player:getSlotItem(slot)
		local row = item and handRow(item)
		if row then
			row.s = slot
			worn[#worn + 1] = row
		end
	end
	return worn
end

function commands.found(player, arg)
	local what, usage = H.parseFound(arg)
	if not what then
		tell(player, "found", {err = usage})
		return
	end
	local bag = player:getSlotItem(CONST_SLOT_BACKPACK)
	if not bag then
		tell(player, "found", {err = "no backpack"})
		return
	end
	local worn, state = {}, {sets = {}, size = {}}
	for _, e in ipairs(BAG_SLOTS) do
		local item = player:getSlotItem(e[2])
		if item then
			local okS, set = pcall(function() return ChaosItemSets and ChaosItemSets.pieceOf and ChaosItemSets.pieceOf(item) end)
			worn[e[2]] = {id = item:getId(), score = pieceScore(item, ItemType(item:getId())), set = okS and set and set.key or nil,
				unique = flag(function() return item:getCustomAttribute("chaos_unique") ~= nil end) or nil}
		end
	end
	local okT, st = pcall(function() return ChaosItemSets and ChaosItemSets.stateOf and ChaosItemSets.stateOf(player) end)
	for key, v in pairs(okT and st and st.sets or {}) do
		state.sets[key] = v.count or 0
	end
	for _, set in pairs((ChaosItemSets and ChaosItemSets.sets) or {}) do
		if type(set) == "table" and set.key and type(set.pieces) == "table" then
			state.size[set.key] = #set.pieces
		end
	end
	local report = H.foundReport(foundRows(player, bag), worn, state)
	report.bagClientId = ItemType(bag:getId()):getClientId()
	report.level = player:getLevel()
	-- O983 (v70): where THIS backpack is open, by the engine's own search of the open containers (player:getContainerId: the same
	-- container, not one of the same item type), -1 when it is open nowhere. Live run 8: three weapons answered "Sorry, not possible."
	-- three times each: the bot dragged from container 0 while its backpack was open under another id (or a backpack of the same type
	-- was container 0), and its "open" use on a backpack open elsewhere closed it (the engine toggles a container on use)
	local okC, bagCid = pcall(function() return player:getContainerId(bag) end)
	bagCid = okC and tonumber(bagCid) or nil
	report.bagCid = bagCid
	if bagCid ~= nil then
		report.bagOpen = bagCid == 0
	else
		local okB, bagOpen = pcall(function() local c = player:getContainerById(0); return c ~= nil and c:getId() == bag:getId() end)
		report.bagOpen = okB and bagOpen or false -- O662: the move packet names the backpack as container 0: only when it is open does a drag onto a slot find the item
	end
	local okH, hands = pcall(function() return H.handReport(H.handRows(bag), H.handWorn(player)) end) -- O662: the weapons, so the bot can wear what it bought
	report.hands = okH and hands or nil
	tell(player, "found", report)
end

-- O658: `!tester gold [to N]`: the bank balance and the gold in the backpack; `to N` is the TEST ONLY top-up of the bank (H.goldPlan) that the bot
-- counts as a fallback when it cannot pay for the potions and the basic pieces of its gear-up
T.gold = T.gold or {} -- bot name -> gold granted since the helper loaded (a reload starts the allowance again)
function commands.gold(player, arg)
	local g, usage = H.parseGold(arg)
	if not g then
		tell(player, "gold", {err = usage})
		return
	end
	local name = player:getName()
	local bank = player:getBankBalance()
	local okM, money = pcall(function() return player:getMoney() end)
	local data = {bank = bank, money = okM and money or 0, level = player:getLevel(), total = T.gold[name] or 0}
	if g.to then
		local give, why = H.goldPlan(bank, g.to, T.gold[name] or 0)
		if give > 0 then
			player:setBankBalance(bank + give)
			T.gold[name] = (T.gold[name] or 0) + give
			data.bank, data.total = bank + give, T.gold[name]
		end
		data.granted, data.refused = give, why
	end
	tell(player, "gold", data)
end

-- O686 phase 8 (the live pass of the spell upgrades, TEST ONLY): `!tester spellup state | log [clear] | h | forms | combos | clear | rank SPELL RANK | seals [N]` (O871 phase 2: one Seal counter).
-- It reads the rank state of the bot, grants a rank or Seals (the TEST ONLY fallbacks the bot counts), measures the monster health factor H on two
-- fresh copies of a monster nearby (switch off, then on) and returns the log of the factors the hooks of ChaosPassiveDealt applied to the bot's
-- hits. The log comes from wrappers of ChaosSpellRanks.hitFactor, ChaosSpellCombos.hitFactor, ChaosSpellAwakening.hitFactor and ChaosCombatLog.spellHook
-- put on at the first `spellup`; they pass every argument and result through and only count for tester characters.
-- O686 phase 8b (helper v42): the same log keeps a hit on another player apart (the spell id negative); `sig [clear]` is the record of the awakened signatures
-- (per spell: the casts and their own damage, the plan and its cap, what the signature dealt, the actions run, the casts and runs in PvP), `fstat [clear]`
-- the record of the Forms (the hits before the Forms, with their main factors, what the planner added), `pick SPELL F1 F2` writes the Forms straight into the
-- spell's state, `awk [SPELL]` reads the awakened slots, `class NAME` changes the vocation on the game's own path, `source waystone TIER [first] | rift G
-- [fail] | pinnacle` runs the Seal credit of a content (TEST ONLY: the bot as the only player, no map, run or fight played; the pinnacle kill is the real one).
-- O686 phase 8c (helper v43): `pvp aim` (the foe tester as the target at once), `spellup mana` (mana to the top), `spellup mob clear`, the `casts` the server ran in `log` and
-- `fstat`, the plan at an uptime of 1 in an `fstat` row, the rows of hits on a player first in `log`.
-- O686 phase 8d (helper v44): `rank SPELL RANK [PERCENT]` (SP into the rank, for the window's bar), `hurt [PERCENT]` (health down, so a heal or a leech has something to heal),
-- `ally NAME` (the bot stands beside a player: the reflect of a heal needs an ally within 4 sqm), `pack [N]` (a pack of the nearest kind of monster around the bot, for the share of a
-- signature that lands); `sig` rows carry the damage that LANDED (the target's health taken), the leech
-- and the reflect (planned, asked, landed, allies healed).
T.spellup = T.spellup or {log = {}, wrapped = false}
local SU = T.spellup
SU.lastRow, SU.fires = SU.lastRow or {}, SU.fires or {} -- the combo row that just fired, per bot; the fires of a bot {row id, target id, ms}
SU.casts = SU.casts or {} -- bot id -> {spell id -> casts the server ran} (phase 8c)
SU.mobs = SU.mobs or {} -- bot id -> the ids of the Rats of its last `mob` (phase 8c)
SU.samples = SU.samples or {} -- TEST ONLY, latest precast per bot and spell since log clear
SU.heals = SU.heals or {} -- bot id -> {spell id -> {heals, health given}} (F2)
local function nowMs()
	return os.mtime and os.mtime() or os.time() * 1000
end

-- phase 8b: a hit on another player (not a heal) is PvP: its numbers go to the cell of the negative spell id, so the log tells the two apart
local function suPvp(attacker, creature, ctype)
	return ctype ~= COMBAT_HEALING and creature ~= nil and creature ~= attacker and creature.isPlayer ~= nil and creature:isPlayer() == true
end

local function suCell(pid, sid, pvp)
	local byP = SU.log[pid]
	if not byP then
		byP = {}
		SU.log[pid] = byP
	end
	sid = sid or 0
	if pvp then
		sid = -sid
	end
	local e = byP[sid]
	if not e then
		e = {rank = {0, 0}, combo = {0, 0, 0}, awake = {0, 0, 9, 0}, hit = {0, 0, 0}} -- awake: n, sum, lowest, highest factor
		byP[sid] = e
	end
	return e
end

-- phase 8b: the signature record and the Forms' gain record. Wrappers again, they pass every argument and result through.
--   sig: per bot and spell id: casts of the awakened spell (and the cast's own damage, the sum of the cast's hits as the Forms' hit buffer holds them),
--   the plan the real planner made (planned output, the cap), the actions run (by name), the amounts the signature asked of ChaosSpellForms.ops
--   (dealHit / dealHeal / addShield are the signature's own calls: the Forms use their local ones), and the casts and runs in PvP (must be none);
--   fstat: per bot and spell id: the casts a Form acted on, the hits before the Forms (sum, and with the Forms' main factors) and what the planner
--   planned on top of them (hits, dots, bursts and grounds at the enemies near, times the uptime of the kind)
T.sig, T.fstat = T.sig or {}, T.fstat or {}
local function suSigCell(pid, sid)
	local byP = T.sig[pid]
	if not byP then
		byP = {}
		T.sig[pid] = byP
	end
	local c = byP[sid]
	if not c then
		c = {casts = 0, own = 0, planned = 0, limit = 0, dmg = 0, heal = 0, shield = 0, hits = 0, ops = {}, pvpCasts = 0, pvpRuns = 0, pvpAmt = 0, minScale = 1,
			pulses = 0, land = 0, leechPlan = 0, leechAsk = 0, leechLand = 0, reflPlan = 0, reflAsk = 0, reflLand = 0, reflN = 0, dead = 0}
		byP[sid] = c
	end
	return c
end

local function suFsCell(pid, sid)
	local byP = T.fstat[pid]
	if not byP then
		byP = {}
		T.fstat[pid] = byP
	end
	local c = byP[sid]
	if not c then
		c = {casts = 0, orig = 0, adj = 0, extra = 0, full = 0, hits = 0, kinds = ""}
		byP[sid] = c
	end
	return c
end

-- the targets a planned action of a Form reaches: a burst or a ground at the enemies of the cast near its place
local function suActionTargets(a, cast, FC)
	if a.t == "burst" or a.t == "ground" then
		local n = 0
		for _, f in ipairs(cast.foes or {}) do
			if a.pos and f.pos and FC.dist and FC.dist(a.pos, f.pos) <= (a.radius or 1) then
				n = n + 1
			end
		end
		return math.max(1, math.min(n, 12))
	end
	return 1
end

local function suWrap2()
	local R = rawget(_G, "ChaosSpellRanks")
	local FE, FC = rawget(_G, "ChaosSpellForms"), rawget(_G, "ChaosSpellFormsCore")
	local A, AC = rawget(_G, "ChaosSpellAwakening"), rawget(_G, "ChaosSpellAwakeningCore")
	-- who acts: FE.active(player, spell) runs just before the planner and the hit factor of the same player and spell
	if FE and FE.active and FC then
		local origActive = FE.active
		FE.active = function(player, spellId, ...)
			T.fsLast = {player and player.getId and player:getId() or 0, spellId, player}
			return origActive(player, spellId, ...)
		end
		if FC.hitFactor then
			local origHF = FC.hitFactor
			FC.hitFactor = function(specs, hit, ...)
				local f = origHF(specs, hit, ...)
				local who = T.fsLast
				if who and who[3] and #(specs or {}) > 0 and eligible(who[3]) and not hit.player and hit.amount then
					local c = suFsCell(who[1], who[2])
					c.orig, c.adj = c.orig + hit.amount, c.adj + hit.amount * f
				end
				return f
			end
		end
		if FC.planAll then
			local origPlan = FC.planAll
			FC.planAll = function(specs, cast, ...)
				local plan = origPlan(specs, cast, ...)
				local who = T.fsLast
				if who and who[3] and #(specs or {}) > 0 and eligible(who[3]) and not cast.pvp and not cast.heal then
					local c = suFsCell(who[1], who[2])
					c.casts = c.casts + 1
					local kinds = {}
					for _, s in ipairs(specs) do
						kinds[#kinds + 1] = tostring(s.kind or "?")
					end
					c.kinds = table.concat(kinds, "+")
					for _, a in ipairs(plan and plan.actions or {}) do
						local amt, up = tonumber(a.amount) or 0, tonumber(a.up) or 1
						local n = suActionTargets(a, cast, FC)
						local full = 0 -- the same at an uptime of 1 (phase 8c: the Rats of the check never die or move away, the planner's `up` discounts for packs that do)
						if a.t == "hit" then
							c.extra, full = c.extra + amt * up, amt
						elseif a.t == "dot" then
							c.extra, full = c.extra + amt * (a.ticks or 1) * up, amt * (a.ticks or 1)
						elseif a.t == "burst" then
							c.extra, full = c.extra + amt * n * up, amt * n
						elseif a.t == "ground" then
							c.extra, full = c.extra + amt * n * (a.seconds or 1) * up, amt * n * (a.seconds or 1)
						end
						c.full = c.full + full
					end
				end
				return plan
			end
		end
	end
	if AC and AC.plan then
		local origPlan = AC.plan
		AC.plan = function(spec, cast, cfg, ...)
			local out = origPlan(spec, cast, cfg, ...)
			local pid = cast and cast.caster and cast.caster.id
			local p = pid and Player(pid)
			if out and p and cast.spellId and eligible(p) and not cast.pvp then
				local c = suSigCell(pid, cast.spellId)
				c.planned, c.limit = c.planned + (out.planned or 0), c.limit + (out.limit or 0)
				c.minScale = math.min(c.minScale, out.scaled or 1)
				for _, a in ipairs(out.actions or {}) do
					if a.op == "pulse" then
						c.pulses = c.pulses + (a.pulses or 0)
					elseif a.op == "leech" then
						c.leechPlan = c.leechPlan + (a.amount or 0)
					elseif a.op == "reflect" then
						c.reflPlan = c.reflPlan + (a.amount or 0) * #(a.targets or {})
					end
				end
			end
			return out
		end
	end
	if A and A.onCast then
		local origCast = A.onCast
		A.onCast = function(player, b, info, ...)
			if player and eligible(player) and b and b.spellId and info and A.isAwakened and A.isAwakened(player, b.spellId) then
				local c = suSigCell(player:getId(), b.spellId)
				local total = 0
				for _, h in ipairs(info.hits or {}) do
					total = total + (tonumber(h.amount) or 0)
				end
				if info.pvp then
					c.pvpCasts = c.pvpCasts + 1
				else
					c.casts, c.own = c.casts + 1, c.own + total
				end
				T.sigCast = {pid = player:getId(), spell = b.spellId, pvp = info.pvp == true}
			end
			local ok, err = pcall(origCast, player, b, info, ...)
			T.sigCast = nil
			if not ok then
				error(err, 0)
			end
			return err
		end
	end
	if A and A.run then
		local origRun = A.run
		A.run = function(player, spec, a, info, serial, spellId, ...)
			local cast = T.sigCast
			if cast and a and cast.pid == (player and player.getId and player:getId()) then
				local c = suSigCell(cast.pid, cast.spell)
				c.ops[a.op] = (c.ops[a.op] or 0) + 1
				if cast.pvp then
					c.pvpRuns = c.pvpRuns + 1
				end
			end
			T.sigOp = a and a.op or nil -- phase 8d: the leech and the reflect heal inside this call (the heals below are told apart by it)
			local ok, err = pcall(origRun, player, spec, a, info, serial, spellId, ...)
			T.sigOp = nil
			if not ok then
				error(err, 0)
			end
			return err
		end
	end
	local ops = FE and FE.ops
	if ops and R and R.castSpell then
		local function cellOf(player)
			local sid = player and player.getId and eligible(player) and R.castSpell(player)
			return sid and suSigCell(player:getId(), sid) or nil
		end
		local od = ops.dealHit
		ops.dealHit = function(player, target, ctype, amount, ...)
			local c = cellOf(player)
			local before
			if c then
				local n = math.floor(math.abs(tonumber(amount) or 0))
				c.dmg, c.hits = c.dmg + n, c.hits + 1
				if target and target.isPlayer and target:isPlayer() then
					c.pvpAmt = c.pvpAmt + n
				end
				before = target and target.getHealth and target:getHealth() or nil
				if before and before <= 0 then
					c.dead = c.dead + n -- asked of a target that was already dead (the hit is not made)
				end
			end
			local res = od(player, target, ctype, amount, ...)
			if c and before and target.getHealth then
				local okH, after = pcall(target.getHealth, target)
				if okH and tonumber(after) then
					c.land = c.land + math.max(0, before - after) -- phase 8d: what the hit took from the target (armour, resistance and overkill are in it)
				end
			end
			return res
		end
		local oh = ops.dealHeal
		ops.dealHeal = function(player, target, amount, ...)
			local c = cellOf(player)
			local n = math.floor(math.abs(tonumber(amount) or 0))
			local before
			if c then
				c.heal = c.heal + n
				before = target and target.getHealth and target:getHealth() or nil
			end
			local res = oh(player, target, amount, ...)
			if c and before and T.sigOp then
				local okH, after = pcall(target.getHealth, target)
				local got = okH and tonumber(after) and math.max(0, after - before) or 0
				if T.sigOp == "leech" then
					c.leechAsk, c.leechLand = c.leechAsk + n, c.leechLand + got
				elseif T.sigOp == "reflect" then
					c.reflAsk, c.reflLand, c.reflN = c.reflAsk + n, c.reflLand + got, c.reflN + 1
				end
			end
			return res
		end
		local os_ = ops.addShield
		ops.addShield = function(target, amount, secs, ...)
			-- the shield is given to a player the signature names; the owner is the cast's bot (T.sigCast is nil for a later pulse, the shield is instant)
			local cast = T.sigCast
			if cast then
				local c = suSigCell(cast.pid, cast.spell)
				c.shield = math.max(c.shield, math.floor(tonumber(amount) or 0))
			end
			return os_(target, amount, secs, ...)
		end
	end
end

local function suWrap()
	if SU.wrapped then
		return
	end
	SU.wrapped = true
	pcall(suWrap2)
	local R = rawget(_G, "ChaosSpellRanks")
	if R and R.hitFactor and R.castSpell then
		local orig = R.hitFactor
		R.hitFactor = function(attacker, creature, origin, ctype, ...)
			local f = orig(attacker, creature, origin, ctype, ...)
			if ctype and ctype ~= COMBAT_NONE and origin == ORIGIN_SPELL and eligible(attacker) then
				local sid = R.castSpell(attacker)
				if sid then
					local c = suCell(attacker:getId(), sid, suPvp(attacker, creature, ctype)).rank
					c[1], c[2] = c[1] + 1, c[2] + f
				end
			end
			return f
		end
	end
	local C = rawget(_G, "ChaosSpellCombos")
	if C and C.announce then
		local origA = C.announce -- the row that fired is known here, just before the hit factor returns
		C.announce = function(player, row, ...)
			if player and row and eligible(player) then
				SU.lastRow[player:getId()] = row.id
			end
			return origA(player, row, ...)
		end
	end
	if C and C.hitFactor and R and R.castSpell then
		local orig = C.hitFactor
		C.hitFactor = function(attacker, creature, origin, primaryType, ...)
			local f = orig(attacker, creature, origin, primaryType, ...)
			if f ~= 1 and eligible(attacker) then
				local pid = attacker:getId()
				local c = suCell(pid, R.castSpell(attacker), suPvp(attacker, creature, primaryType)).combo
				c[1], c[2], c[3] = c[1] + 1, c[2] + f, math.max(c[3], f)
				local row = SU.lastRow[pid]
				SU.lastRow[pid] = nil
				if row then
					local list = SU.fires[pid] or {}
					SU.fires[pid] = list
					list[#list + 1] = {row, creature and creature.getId and creature:getId() or 0, nowMs()}
					while #list > 60 do
						table.remove(list, 1)
					end
				end
			end
			return f
		end
	end
	local A = rawget(_G, "ChaosSpellAwakening")
	if A and A.hitFactor and R and R.castSpell then
		local orig = A.hitFactor
		A.hitFactor = function(attacker, creature, origin, primaryType, ...)
			local f = orig(attacker, creature, origin, primaryType, ...)
			if f ~= 1 and eligible(attacker) then
				local c = suCell(attacker:getId(), R.castSpell(attacker), suPvp(attacker, creature, primaryType)).awake
				c[1], c[2], c[3], c[4] = c[1] + 1, c[2] + f, math.min(c[3], f), math.max(c[4], f)
			end
			return f
		end
	end
	-- phase 8c: the casts the server really ran (the cast event of engine patch 0008: after the mana was paid), per bot and spell id; the bot only knows it said the words
	local SE = rawget(_G, "ChaosSpellEvents")
	if SE and SE.set then
		-- The dash can move the caster before "cast". Snapshot here, then mark
		-- acceptance separately. Grave Hand may hit after the cast callback.
		SE.set("precast", "zz_tester_helper_su", function(player, _, id)
			if not id or not player or not eligible(player) then return end
			local pid, sample = player:getId()
			if id == 257 or id == 364 then
				local p, target = player:getPosition(), player:getTarget()
				local q = target and target:getPosition()
				sample = {bot = {p.x, p.y, p.z}, dir = player:getDirection(), target = target and target:getId() or 0,
					pos = q and {q.x, q.y, q.z}, damage = 0}
			elseif id >= 264 and id <= 444 and (id - 264) % 9 == 0 then -- last slot of each new block
				sample = {hp = player:getHealth(), max = player:getMaxHealth(), restored = 0}
			end
			if sample then
				SU.samples[pid] = SU.samples[pid] or {}
				SU.samples[pid][tostring(id)] = sample
			end
		end)
		SE.set("cast", "zz_tester_helper_su", function(player, _, id)
			if player and id and eligible(player) then
				local byP = SU.casts[player:getId()]
				if not byP then
					byP = {}
					SU.casts[player:getId()] = byP
				end
				byP[id] = (byP[id] or 0) + 1
				local sample = (SU.samples[player:getId()] or {})[tostring(id)]
				if sample then sample.accepted = true end
			end
		end)
	end
	local CL = rawget(_G, "ChaosCombatLog")
	if CL and CL.spellHook then
		local orig = CL.spellHook
		CL.spellHook = function(owner, summon, creature, amount, spellId, ...)
			if spellId and eligible(owner) then
				local sample = (SU.samples[owner:getId()] or {})[tostring(spellId)]
				if sample and sample.target == creature:getId() and not summon and amount > 0 then
					sample.damage = sample.damage + amount
				end
				local c = suCell(owner:getId(), spellId, suPvp(owner, creature)).hit
				c[1], c[2], c[3] = c[1] + 1, c[2] + (tonumber(amount) or 0), math.max(c[3], tonumber(amount) or 0)
			end
			return orig(owner, summon, creature, amount, spellId, ...)
		end
		-- F2: the health a new heal really gave, per bot and spell id (CL.healSpellHook: the effective heal, overheal left out); `log` sends it
		-- as `heals` (live run 51024520874: 417 read no rise on the bot's health with monsters hitting it, nothing told the heal from no heal)
		local origHeal = CL.healSpellHook
		CL.healSpellHook = function(healer, ally, eff, spellId, ...)
			if spellId and eligible(healer) then
				local sample = (SU.samples[healer:getId()] or {})[tostring(spellId)]
				if sample and sample.restored and ally:getId() == healer:getId() and eff > 0 then
					sample.restored = sample.restored + eff
				end
				local byP = SU.heals[healer:getId()]
				if not byP then
					byP = {}
					SU.heals[healer:getId()] = byP
				end
				local e = byP[spellId] or {0, 0}
				e[1], e[2] = e[1] + 1, e[2] + (tonumber(eff) or 0)
				byP[spellId] = e
			end
			if origHeal then
				return origHeal(healer, ally, eff, spellId, ...)
			end
		end
	end
end

-- a spell of the bot's book: the awakening's own question (a spell without needlearn is known by class and level, hasLearnedSpell is false for it)
local function suKnows(player, m)
	local AW = rawget(_G, "ChaosSpellAwakening")
	if AW and AW.knows then
		return AW.knows(player, m)
	end
	return player:hasLearnedSpell(m.name) == true
end

local function suStatus(player)
	local R, cfg = rawget(_G, "ChaosSpellRanks"), rawget(_G, "ChaosSpellRanksConfig")
	local st = R and R.players and R.players[player:getId()]
	local level = player:getLevel()
	local data = {level = level, on = cfg and cfg.enabled == true, track = cfg and cfg.track == true, earn = cfg and cfg.testersEarn == true,
		hf = Chaos.healthFactor(level), loaded = st ~= nil, exp = player:getExperience()}
	local acfg = rawget(_G, "ChaosSpellAwakeningConfig")
	if type(acfg) == "table" then
		data.sealEarn = acfg.testersEarn == true -- O840: tester characters earn Seals only when the awakening config says so
	end
	local Pc = rawget(_G, "ChaosSpellRanksCore")
	data.ref = Pc and cfg and Pc.refXp and math.floor(Pc.refXp(level, cfg)) or nil -- the experience an hour the ranks' kill value is measured against
	local list, total = {}, 0
	if st then
		for sid, sp in pairs(st.sp) do
			if sp > 0 then
				list[#list + 1] = {sid, st.rank[sid] or 0, math.floor(sp * 10000 + 0.5) / 10000}
				total = total + sp
			end
		end
		table.sort(list, function(a, b) return a[3] > b[3] end)
		while #list > 12 do
			list[#list] = nil
		end
	end
	data.spells, data.sp = list, math.floor(total * 10000 + 0.5) / 10000
	local FM = rawget(_G, "ChaosSpellForms")
	if FM and FM.picksOf then
		data.forms = FM.picksOf(player)
	end
	local AW = rawget(_G, "ChaosSpellAwakening")
	if AW and AW.seals then
		local sl = AW.seals(player)
		data.seals, data.slots = sl, AW.slots(player) -- O871 phase 2: one number
	end
	data.state = R and R.state and R.state(player).s or nil
	return data
end

-- the monster health factor, live: two fresh copies of the nearest monster, the switch off for the first and on for the second
local function suHealth(player)
	local cfg, PC = rawget(_G, "ChaosSpellRanksConfig"), rawget(_G, "ChaosPace")
	if not cfg or not PC or not PC.apply then
		return {err = "no spell ranks or no pace layer"}
	end
	local pos = player:getPosition()
	local pick
	for _, c in ipairs(Game.getSpectators(pos, false, false, 7, 7, 7, 7) or {}) do
		if c:isMonster() and not c:getMaster() then
			pick = c
			break
		end
	end
	if not pick then
		return {err = "no monster within 7 tiles"}
	end
	local name, was = pick:getName(), cfg.enabled
	local made = {}
	local out = {name = name, pos = posOf(pick:getPosition())}
	local ok, err = pcall(function()
		for _, on in ipairs({false, true}) do
			cfg.enabled = on
			local m = Game.createMonster(name, pick:getPosition(), true, true)
			if not m then
				error("no monster made")
			end
			made[#made + 1] = m
			PC.apply(m, true)
			local level = PC.levelOf and PC.levelOf(m) or nil
			out[on and "on" or "off"] = m:getMaxHealth()
			out.level = out.level or level
			if on then
				out.hf = Chaos.healthFactor(out.level)
			end
		end
	end)
	cfg.enabled = was
	for _, m in ipairs(made) do
		m:remove()
	end
	if not ok then
		out.err = tostring(err)
	end
	return out
end

-- F2: the rain spells whose drops are drawn on their disc with no tile sure (AttackKit, spell_shapes_core.lua S.rain): the lane fills the disc
local RAIN_DRAWN = {[287] = true}
local RAIN_LOOKS = 20000 -- Tile reads a rain spot search may take in one call (the game thread waits for it)

-- a TEST ONLY Rat of the lane stays on its tile (a delayed spell of radius 0 lands where it stood); pcall: an engine without the call
local function suPin(m)
	pcall(function()
		m:setMaxHealth(5000000)
		m:setHealth(5000000)
		if m.setMovementBlocked then
			m:setMovementBlocked(true)
		end
		-- no speed: no step of its own and no push by another monster (live run 51434296857: a blocked Rat stood one tile off, 364 missed)
		if m.changeSpeed and m.getSpeed then
			m:changeSpeed(-m:getSpeed())
		end
	end)
end

-- F2 only. A cardinal melee target with four clear steps behind it for leaps.
-- Search outwards from the hunt, including when the hunt itself is in a PZ.
-- `spell`: the id of the new spell the Rat is for; a rain spell (12 drops on distinct random tiles of its disc) takes a spot whose disc
-- round the target has at most drops - 1 tiles without a Rat and fills the rest with pinned Rats: no draw misses them all (live run
-- 51024520874: 287 hit nothing on 2 of 3 bots with one Rat; 8 Rats still missed 2.8% of casts, a corridor up to 45%).
-- `moved`: the bot was teleported; the engine's stair-hop delay pacifies it for about 2 s after a teleport, and an attack spell said
-- in that time is refused as exhausted.
function SU.lane(player, rat, spell)
	local redirects = 0
	local here = player:getPosition()
	local looks = 0 -- Tile reads of this call: a rain spot search stops at RAIN_LOOKS
	local function free(p, origin)
		looks = looks + 1
		local t = Tile(p)
		return t and t:getGround() and not houseTile(t) and not t:hasFlag(TILESTATE_PROTECTIONZONE)
			and not t:hasFlag(TILESTATE_BLOCKSOLID) and not t:hasFlag(TILESTATE_TELEPORT)
			and not t:hasFlag(TILESTATE_MAGICFIELD) and not t:hasFlag(TILESTATE_FLOORCHANGE) and (origin or not t:getTopCreature())
	end
	-- F2: a rain spell's drops are distinct tiles of its disc (spell_shapes_core.lua S.rain); with a Rat on all but drops - 1 of them
	-- one drop always lands on a Rat. `rain`: the Rats the disc must hold, nil for any other spell. Only RAIN_DRAWN: 320 sweeps every
	-- tile of its disc from the target and 323 drops its first meteor on the target (_mysticline.lua ML.spiral, ML.meteorTiles)
	local N = rawget(_G, "ChaosNewSpells")
	local spec = spell and RAIN_DRAWN[spell] and N and N.byId and N.byId[spell]
	local rain, radius
	if spec and spec.shape == "rain" and spec.radius and spec.drops then
		radius = spec.radius
		local n = 0
		for dy = -radius, radius do
			for dx = -radius, radius do
				if dx * dx + dy * dy <= radius * radius + radius then n = n + 1 end
			end
		end
		rain = math.max(1, n - spec.drops + 1)
	end
	local function rainFill(q, bx, by)
		local out = {}
		for dy = -radius, radius do
			for dx = -radius, radius do
				local t = Position(q.x + dx, q.y + dy, q.z)
				if dx * dx + dy * dy <= radius * radius + radius and (t.x ~= bx or t.y ~= by) and free(t) then
					out[#out + 1] = t
				end
			end
		end
		return out
	end
	local best -- the rain spot with the most open tiles, taken when no spot is sure: {x, y, i, n}
	local function stage(x, y, need, only)
		local p = Position(x, y, here.z)
		local origin = x == here.x and y == here.y
		if not free(p, origin) then return end
		for i = only or 1, only or 4 do
			local d, clear = RINGS[i], true
			for n = 1, 5 do
				if not free(Position(x + n * d[1], y + n * d[2], here.z)) then
					clear = false
					break
				end
			end
			local q = Position(x + d[1], y + d[2], here.z)
			local fill = clear and rain and rainFill(q, x, y) or nil
			if fill and #fill < need then
				if not best or #fill > best[4] then best = {x, y, i, #fill} end
				clear = false -- F2: too few open tiles round this target: a drop could miss every Rat; the next spot
			end
			if clear and (origin or player:teleportTo(p, false)) then
				local actual = player:getPosition()
				if actual.x ~= x or actual.y ~= y or actual.z ~= here.z then return {err = "lane redirected"} end
				if not rat then return {ready = true, moved = not origin} end
				local m = Game.createMonster("Rat", q, false, false)
				if not m then return {err = "Rat spawn failed"} end
				local born = m:getPosition()
				if born.x ~= q.x or born.y ~= q.y or born.z ~= q.z then
					m:remove()
					redirects = redirects + 1
					if redirects >= 3 then return {err = "Rat redirected three times"} end
					return -- next origin in the bounded search
				end
				local id = player:getId()
				SU.mobs[id] = SU.mobs[id] or {}
				table.insert(SU.mobs[id], m:getId())
				suPin(m)
				local pack = 0
				for _, t in ipairs(fill or {}) do
					if pack + 1 >= rain then break end -- enough Rats: no draw misses them all
					if t.x ~= q.x or t.y ~= q.y then
						local e = Game.createMonster("Rat", t, false, false)
						if e then
							table.insert(SU.mobs[id], e:getId())
							suPin(e)
							pack = pack + 1
						end
					end
				end
				player:setDirection(H.directionTo(p, q))
				player:setTarget(m)
				local target = player:getTarget()
				local sure = nil
				if rain then sure = pack + 1 >= rain end
				return {ready = target and target:getId() == m:getId() or false, mob = 1, pack = pack, moved = not origin, sure = sure}
			end
		end
	end
	for r = 0, 32 do
		for dx = -r, r do
			for dy = -r, r do
				if math.max(math.abs(dx), math.abs(dy)) == r then
					local result = stage(here.x + dx, here.y + dy, rain or 0)
					if result then return result end
					if rain and looks > RAIN_LOOKS then
						break
					end
				end
			end
			if rain and looks > RAIN_LOOKS then break end
		end
		if rain and looks > RAIN_LOOKS then break end
	end
	if best then -- no sure rain spot within reach: the most open one (`sure` false in the answer)
		local result = stage(best[1], best[2], 0, best[3])
		if result then return result end
	end
	return {err = "no open lane outside protection"}
end

function SU.inFront(player)
	local m, p = player:getTarget(), player:getPosition()
	local d = RINGS[player:getDirection() + 1]
	local q = m and m:getPosition()
	local rats = SU.mobs[player:getId()]
	return q and rats and rats[1] == m:getId() and d and player:getDirection() < 4
		and q.z == p.z and q.x == p.x + d[1] and q.y == p.y + d[2] or false
end

-- Use the same timer and narrowed kind as the live aura think.
function SU.auras(other)
	local N, X = ChaosNewSpells, ChaosClassAuras
	if not other or not eligible(other) or not N or not X then return {err = "aura state unavailable"} end
	local kinds, active = {}, {}
	for _, spec in ipairs(N.ofKind("aura")) do
		kinds[tostring(spec.id)] = X.auraKey(spec)
		if other:getCondition(CONDITION_ATTRIBUTES, CONDITIONID_COMBAT, N.subOf(spec.id)) then
			active[#active + 1] = spec.id
		end
	end
	return {kinds = kinds, active = active}
end

function commands.spellup(player, arg)
	if arg == "line" then
		tell(player, "spellup", {aligned = SU.inFront(player)})
		return
	end
	local candidate = arg and arg:match("^auras (.+)$")
	if candidate then
		tell(player, "spellup", SU.auras(Player(candidate)))
		return
	end
	local w, usage = H.parseSpellup(arg)
	if not w then
		tell(player, "spellup", {err = usage})
		return
	end
	suWrap()
	local R, cfg, P = rawget(_G, "ChaosSpellRanks"), rawget(_G, "ChaosSpellRanksConfig"), rawget(_G, "ChaosSpellRanksCore")
	if not (R and cfg and P and R.players) then
		tell(player, "spellup", {err = "no spell ranks"})
		return
	end
	local pid = player:getId()
	local st = R.players[pid]
	local k = cfg.storage
	if w.what == "state" then
		tell(player, "spellup", H.cutAnswer(suStatus(player)))
	elseif w.what == "h" then
		tell(player, "spellup", H.cutAnswer(suHealth(player)))
	elseif w.what == "combos" then
		-- the spells of the bot's book: id, name, the element of the hit ("" for none) and 1 for a heal (the element reactions and the class combos of
		-- spell_combos_config.lua pick their pairs from it)
		local FM, rows = rawget(_G, "ChaosSpellForms"), {}
		for sid, m in pairs(R.catalog or {}) do
			if suKnows(player, m) then
				local el = not m.heal and FM and FM.element and FM.element(sid) or ""
				rows[#rows + 1] = {sid, m.name, el, m.heal and 1 or 0}
			end
		end
		table.sort(rows, function(x, y) return x[1] < y[1] end)
		while #rows > 70 do
			rows[#rows] = nil
		end
		local CB, SE = rawget(_G, "ChaosSpellCombos"), rawget(_G, "ChaosSpellEvents")
		local cs = CB and CB.states and CB.states[player:getId()]
		tell(player, "spellup", {spells = rows, combos = CB and CB.on and CB.on() or false, ring = cs and cs.ring and #cs.ring or -1, events = SE and SE.live or false})
	elseif w.what == "forms" then
		-- the spells of the bot that have Forms (forms.csv): id, name, heal, and the kind of each of the four picks
		local FM, rows = rawget(_G, "ChaosSpellForms"), {}
		for sid, m in pairs(R.catalog or {}) do
			local entry = FM and FM.entry and FM.entry(sid)
			if entry and suKnows(player, m) then
				local kinds = {}
				for _, tier in ipairs({1, 2}) do
					for pick = 1, 2 do
						kinds[#kinds + 1] = entry[tier] and entry[tier][pick] and entry[tier][pick].kind or "?"
					end
				end
				local row = {sid, m.name, m.heal and 1 or 0, kinds}
				local AWE = rawget(_G, "ChaosSpellAwakening")
				local spec = AWE and AWE.entry and AWE.entry(sid)
				if spec and spec.parts then -- phase 8b: the kinds of the awakened signature of the spell, "PULSE+MARK"
					local names = {}
					for _, part in ipairs(spec.parts) do
						names[#names + 1] = part.kind
					end
					row[5] = table.concat(names, "+")
				end
				rows[#rows + 1] = row
			end
		end
		table.sort(rows, function(a, b) return a[1] < b[1] end)
		while #rows > 40 do
			rows[#rows] = nil
		end
		tell(player, "spellup", {forms = rows})
	elseif w.what == "log" then
		local rows = {}
		for sid, e in pairs(SU.log[pid] or {}) do
			rows[#rows + 1] = {sid, e.rank[1], e.rank[1] > 0 and e.rank[2] / e.rank[1] or 0, e.combo[1], e.combo[1] > 0 and e.combo[2] / e.combo[1] or 0,
				e.combo[3], e.awake[1], e.awake[1] > 0 and e.awake[2] / e.awake[1] or 0, e.hit[1], e.hit[2], e.hit[3],
				e.awake[1] > 0 and e.awake[3] or 0, e.awake[4]}
		end
		-- phase 8c: the rows of hits on a player (a negative spell id) come first and are never cut: the combat log does not credit a hit on a player to the spell
		-- (hit count 0), so sorted by that count they went last and fell off the end of the list
		table.sort(rows, function(a, b)
			if (a[1] < 0) ~= (b[1] < 0) then
				return a[1] < 0
			end
			return math.max(a[9], a[2]) > math.max(b[9], b[2])
		end)
		while #rows > 60 do -- F2: 14 rows cut the hits of a class's later new spells (an advanced class casts up to 18)
			rows[#rows] = nil
		end
		local fires = {}
		for _, f in ipairs(SU.fires[pid] or {}) do
			fires[#fires + 1] = f
		end
		while #fires > 30 do
			table.remove(fires, 1)
		end
		local casts = {}
		for sid, n in pairs(SU.casts[pid] or {}) do
			casts[#casts + 1] = {sid, n}
		end
		table.sort(casts, function(a, b) return a[1] < b[1] end) -- F2: no cut (one row a spell id): 20 rows hid the new spells 256+ behind the old ids
		local heals = {}
		for sid, e in pairs(SU.heals[pid] or {}) do
			heals[#heals + 1] = {sid, e[1], math.floor(e[2])}
		end
		table.sort(heals, function(a, b) return a[1] < b[1] end)
		for _, sample in pairs(SU.samples[pid] or {}) do
			if sample.target and not sample.readBot then
				local p, m = player:getPosition(), Creature(sample.target)
				local q = m and m:getPosition()
				sample.readBot, sample.readPos = {p.x, p.y, p.z}, q and {q.x, q.y, q.z}
			end
		end
		if w.clear then
			SU.samples[pid] = nil
			SU.log[pid], SU.fires[pid], SU.casts[pid], SU.heals[pid] = {}, {}, {}, {}
		end
		tell(player, "spellup", {log = rows, fires = fires, casts = casts, heals = heals, samples = SU.samples[pid], cleared = w.clear or nil})
	elseif w.what == "rank" then
		local m = R.catalog and R.catalog[w.spell]
		if not st or not m then
			tell(player, "spellup", {err = "no such ranked spell or the bot is not loaded"})
			return
		end
		st.sp[w.spell], st.rank[w.spell], st.dirty[w.spell] = P.spForRank(w.rank, m.scale, cfg), w.rank, true
		if w.pct and w.pct > 0 and w.rank < (cfg.maxRank or 20) then -- phase 8d: part of the way to the next rank (the bar of the window)
			st.sp[w.spell] = st.sp[w.spell] + (P.spForRank(w.rank + 1, m.scale, cfg) - st.sp[w.spell]) * w.pct / 100
		end
		local _, f1, f2, aw = P.unpack(player:getStorageValue(k.rankBase + w.spell))
		player:setStorageValue(k.rankBase + w.spell, P.pack(w.rank, f1, f2, aw))
		R.flush(player, st)
		tell(player, "spellup", {granted = {w.spell, w.rank}, name = m.name})
	elseif w.what == "hurt" then
		-- phase 8d, TEST ONLY: health down to PERCENT of the maximum (a heal, a leech or a reflect then has something to heal)
		local want = math.max(1, math.floor(player:getMaxHealth() * w.pct / 100))
		-- Physical damage can drain mana or energy instead. Set only the
		-- fixture HP, without changing either shield or healing a lower bot.
		if player:getHealth() > want then
			player:setHealth(want)
		end
		tell(player, "spellup", {hurt = player:getHealth(), max = player:getMaxHealth()})
	elseif w.what == "pack" then
		-- phase 8d, TEST ONLY: a pack of the kind of monster that stands nearest (a monster of the hunt the bot is at), N of them around the bot with the health the game gives them,
		-- the first one the bot's target; `mob clear` removes them (the signature of an awakened spell is measured on a pack that dies, not on Rats that never do)
		local pick
		for _, c in ipairs(Game.getSpectators(player:getPosition(), false, false, 7, 7, 7, 7) or {}) do
			if c:isMonster() and not c:getMaster() and c:getName() ~= "Rat" then
				pick = c
				break
			end
		end
		local name = pick and pick:getName() or KILL_MONSTER -- none near: the kill check's monster
		SU.mobs[pid] = SU.mobs[pid] or {}
		local made, hp = 0, 0
		for _ = 1, w.n do
			local spot = freeNear(player:getPosition(), nil, 3) or player:getPosition()
			local ok, m = pcall(Game.createMonster, name, spot, true, true)
			if ok and m then
				made = made + 1
				SU.mobs[pid][#SU.mobs[pid] + 1] = m:getId()
				hp = m:getMaxHealth()
				if made == 1 then
					player:setTarget(m)
				end
			end
		end
		-- the pack is of the hunt's level and the bot's gear is what it is: for the 12 s of the cast the bot's health is topped up every 0.2 s (TEST ONLY), so it lives through the pack
		-- that a real hunter with a heal rule and potions lives through (a death ends the measurement, not the pack)
		local function keep(left)
			local p = Player(pid)
			if not p then
				return
			end
			local miss = p:getMaxHealth() - p:getHealth()
			if miss > 0 then
				pcall(Chaos.heal, p, miss)
			end
			if left > 1 then
				addEvent(keep, 200, left - 1)
			end
		end
		keep(60)
		tell(player, "spellup", {pack = made, name = name, hp = hp})
	elseif w.what == "ally" then
		-- phase 8d, TEST ONLY: the bot stands beside the named player (a free tile within 2 sqm)
		local other = Player(w.name)
		if not other or other:getId() == pid then
			tell(player, "spellup", {err = "no such player online"})
			return
		end
		local spot = freeNear(other:getPosition(), nil, 2)
		if spot then
			player:teleportTo(spot)
		end
		local a, b = player:getPosition(), other:getPosition()
		tell(player, "spellup", {ally = other:getName(), moved = spot ~= nil, dist = math.max(math.abs(a.x - b.x), math.abs(a.y - b.y)), sameFloor = a.z == b.z})
	elseif w.what == "mana" then
		-- phase 8c, TEST ONLY: mana to the top, so a check that casts a big spell four times is not stopped by "not enough mana" (the bot's rotation and its heal spend it
		-- between the casts, and a cast that the server refuses leaves no trace: the formgain check read 4 casts said and none run)
		local gave = player:getMaxMana() - player:getMana()
		if gave > 0 then
			player:addMana(gave)
		end
		tell(player, "spellup", {mana = player:getMana(), max = player:getMaxMana(), gave = math.max(0, gave)})
	elseif w.what == "health" then
		-- F2, TEST ONLY: health to the top before a probed cast (the new spells check stands at the hunt with its heals held; live run 50880851331: L737 / L741 died)
		local gave = Chaos.heal(player, player:getMaxHealth() - player:getHealth())
		tell(player, "spellup", {health = player:getHealth(), max = player:getMaxHealth(), gave = gave or 0})
	elseif w.what == "chi" then
		-- F2, TEST ONLY: the Monk line's chi to the top, so a finisher (394 Seven Point Strike) is cast and not refused for no chi
		local M = rawget(_G, "ChaosMonk")
		if not (M and M.addChi) then
			pcall(dofile, "data/scripts/chaos/monk_chi_core.lua")
			M = rawget(_G, "ChaosMonk")
		end
		if not (M and M.addChi) then
			tell(player, "spellup", {err = "no monk chi"})
			return
		end
		tell(player, "spellup", {chi = M.addChi(player, 99)})
	elseif w.what == "lane" then
		tell(player, "spellup", SU.lane(player, w.rat, w.spell))
	elseif w.what == "mob" then
		-- three Rats beside the bot (a monster of the hunt would kill a bot of its own gear), for the casts of a combo that need a target: the helper's
		-- own loop aims the bot at them. Made with Game.createMonster and left as they are
		-- phase 8c: `mob clear` removes the Rats of the earlier `mob` of this bot, and the new ones carry 5,000,000 health: the formgain check casts a spell 20 times and a Rat of 200,000
		-- died in the second variant (the later variants then hit nothing and read as a lost gain)
		local name = "Rat"
		local made = 0
		if w.clear then -- `mob clear`: the Rats of the earlier `mob` go (nothing new is made)
			for _, old in ipairs(SU.mobs[pid] or {}) do
				local m = Creature(old)
				if m then
					m:remove()
				end
			end
			SU.mobs[pid] = {}
			tell(player, "spellup", {mob = 0, cleared = true})
			return
		end
		SU.mobs[pid] = SU.mobs[pid] or {}
		for _ = 1, 3 do
			local ok, m = pcall(Game.createMonster, name, player:getPosition(), true, true)
			if ok and m then
				made = made + 1
				SU.mobs[pid][#SU.mobs[pid] + 1] = m:getId()
				pcall(function() -- they must live through two casts 2 s apart, and the first one is the bot's target (a hook or a trap needs one)
					m:setMaxHealth(5000000)
					m:setHealth(5000000)
					if made == 1 then
						player:setTarget(m)
					end
				end)
			end
		end
		tell(player, "spellup", {mob = made, name = name})
	elseif w.what == "sig" then
		-- phase 8b: per spell {id, casts, own (the casts' damage), planned, cap, damage the signature dealt, heal, biggest shield, hits, "op=n,..", PvP casts,
		-- PvP runs, PvP amount, lowest scale, pulses planned}; phase 8d, after them: the damage that landed (health taken), the leech planned / asked / landed, the
		-- reflect planned / asked / landed / allies healed, the damage asked of a target already dead
		local rows = {}
		for sid, c in pairs(T.sig[pid] or {}) do
			local names = {}
			for k, v in pairs(c.ops) do
				names[#names + 1] = k .. "=" .. v
			end
			table.sort(names)
			rows[#rows + 1] = {sid, c.casts, c.own, c.planned, c.limit, c.dmg, c.heal, c.shield, c.hits, table.concat(names, ","), c.pvpCasts, c.pvpRuns, c.pvpAmt,
				math.floor(c.minScale * 1000) / 1000, c.pulses, c.land, c.leechPlan, c.leechAsk, c.leechLand, c.reflPlan, c.reflAsk, c.reflLand, c.reflN, c.dead}
		end
		table.sort(rows, function(a, b) return a[1] < b[1] end)
		while #rows > 12 do
			rows[#rows] = nil
		end
		local AW = rawget(_G, "ChaosSpellAwakening")
		local wins, marks = 0, 0
		if AW then
			wins = #(AW.windows and AW.windows[pid] or {})
			for _, m in pairs(AW.marks or {}) do
				if m.owner == pid then
					marks = marks + 1
				end
			end
		end
		if w.clear then
			T.sig[pid] = {}
		end
		tell(player, "spellup", {sig = rows, windows = wins, marks = marks, cleared = w.clear or nil})
	elseif w.what == "fstat" then
		-- per spell a Form acted on: {id, casts, hits before the Forms, the same with the Forms' main factors, what the planner added, kinds, hits landed
		-- (the combat log), the damage they landed, what the planner added at an uptime of 1}
		local rows = {}
		for sid, c in pairs(T.fstat[pid] or {}) do
			local hit = (SU.log[pid] and SU.log[pid][sid] and SU.log[pid][sid].hit) or {0, 0, 0}
			rows[#rows + 1] = {sid, c.casts, math.floor(c.orig), math.floor(c.adj), math.floor(c.extra), c.kinds, hit[1], hit[2], math.floor(c.full)}
		end
		table.sort(rows, function(a, b) return a[1] < b[1] end)
		while #rows > 10 do
			rows[#rows] = nil
		end
		local casts = {}
		for sid, n in pairs(SU.casts[pid] or {}) do
			casts[#casts + 1] = {sid, n}
		end
		table.sort(casts, function(a, b) return a[1] < b[1] end)
		while #casts > 20 do
			casts[#casts] = nil
		end
		if w.clear then
			T.fstat[pid] = {}
			if SU.log[pid] then
				SU.log[pid] = {}
			end
			SU.casts[pid] = {}
		end
		tell(player, "spellup", {fstat = rows, casts = casts, cleared = w.clear or nil})
	elseif w.what == "pick" then
		-- TEST ONLY: the Forms written into the spell's packed state (no price, no window); the rank stays as it is
		local m = R.catalog and R.catalog[w.spell]
		if not st or not m then
			tell(player, "spellup", {err = "no such ranked spell or the bot is not loaded"})
			return
		end
		local rank, _, _, aw = P.unpack(player:getStorageValue(k.rankBase + w.spell))
		player:setStorageValue(k.rankBase + w.spell, P.pack(rank, w.f1, w.f2, aw))
		tell(player, "spellup", {picked = {w.spell, rank, w.f1, w.f2}, name = m.name})
	elseif w.what == "awk" then
		-- the awakened slots (or one spell): id, name, rank, Form I, Form II, awakened bit, known by class (the awakening's own question), rank in the
		-- ranks table of the server
		local AW = rawget(_G, "ChaosSpellAwakening")
		local list = {}
		if w.spell then
			list[1] = w.spell
		elseif AW and AW.slots then
			for _, id in ipairs(AW.slots(player)) do
				if id > 0 then
					list[#list + 1] = id
				end
			end
		end
		local rows = {}
		for _, sid in ipairs(list) do
			local m = R.catalog and R.catalog[sid]
			local rank, f1, f2, aw = P.unpack(player:getStorageValue(k.rankBase + sid))
			rows[#rows + 1] = {sid, m and m.name or "?", rank, f1, f2, aw and 1 or 0, (m and suKnows(player, m)) and 1 or 0, st and st.rank[sid] or -1}
		end
		local seals = AW and AW.seals and AW.seals(player) or 0
		local voc = player.getVocation and player:getVocation()
		tell(player, "spellup", {awk = rows, slots = AW and AW.slots and AW.slots(player) or {}, seals = seals,
			voc = voc and voc:getId() or 0, vocName = voc and voc.getName and voc:getName() or "?"})
	elseif w.what == "class" then
		-- TEST ONLY: the vocation changed on the game's own path (what the Oracle and the store call)
		local voc, C = w.voc and Vocation(w.voc) or nil, rawget(_G, "ChaosClasses")
		if w.name then
			for id = 1, 60 do
				local v = Vocation(id)
				if v and tostring(v:getName()):lower() == w.name then
					voc = v
					break
				end
			end
		end
		if not voc or not C or not C.applyVocation then
			tell(player, "spellup", {err = "no such vocation or no class system"})
			return
		end
		local before = player:getVocation():getId()
		local ok, err = pcall(C.applyVocation, player, voc)
		print(string.format("[tester-helper] class change %d -> %d of %s (TEST ONLY, spellup class)", before, voc:getId(), player:getName()))
		tell(player, "spellup", {class = {before, player:getVocation():getId()}, ok = ok, err = (not ok) and tostring(err):sub(1, 90) or nil, name = voc:getName()})
	elseif w.what == "source" then
		-- TEST ONLY: the Seal credit of a content, run by the content's own credit function with the bot as its only player (the map, the run or
		-- the fight themselves are not played): waystone = ChaosWaystoneEndgame.creditFirstClear / creditSeals of a map boss's death, rift = RF.greaterSettle
		-- of a Greater Rift run, pinnacle = the kill of the bot's own pinnacle boss (the arena the bot stands in, the real death event)
		local AW = rawget(_G, "ChaosSpellAwakening")
		if not (AW and AW.seals) then
			tell(player, "spellup", {err = "no awakening"})
			return
		end
		local function triple()
			return AW.seals(player) -- O871 phase 2: one number
		end
		local before, out = triple(), {source = w.kind}
		if w.kind == "waystone" then
			local E, WA = rawget(_G, "ChaosWaystoneEndgame"), rawget(_G, "ChaosWaystoneAtlas")
			if not (E and E.creditFirstClear and E.creditSeals and WA and WA.playersInMap) then
				tell(player, "spellup", {err = "no waystone endgame"})
				return
			end
			local fake, orig = 99999, WA.playersInMap
			WA.playersInMap = function(map)
				if map == fake then
					return {player}
				end
				return orig(map)
			end
			local ok, err = pcall(function()
				local firsts
				if w.first then
					local _, f = E.creditFirstClear(fake, w.tier)
					firsts = f
					out.firstPaid = f and f[pid] == true
				end
				out.credited = E.creditSeals(fake, w.tier, firsts)
			end)
			WA.playersInMap = orig
			if not ok then
				out.err = tostring(err):sub(1, 90)
			end
			out.tier = w.tier
		elseif w.kind == "rift" then
			local RF, cfg, RC = rawget(_G, "ChaosRift"), rawget(_G, "ChaosRiftConfig"), rawget(_G, "ChaosRiftCore")
			if not (RF and RF.greaterSettle and cfg and RC and RC.greaterKey) then
				tell(player, "spellup", {err = "no greater rift"})
				return
			end
			local run = {settled = false, greater = w.g, key = RC.greaterKey(cfg, w.g, math.random, false), players = {[pid] = {id = pid, guid = player:getGuid(), name = player:getName()}}, startTime = os.time() - 900,
				limit = 1200, finishers = {}, size = 1, openerGuid = -1}
			local ok, res = pcall(RF.greaterSettle, run, not w.fail)
			out.shown = RC.shownTier(cfg, run.key)
			out.ok = not w.fail
			if not ok then
				out.err = tostring(res):sub(1, 90)
			end
		else
			local PN = rawget(_G, "ChaosPinnacle")
			local boss = PN and PN.bossOf and PN.bossOf(player)
			if not boss and PN and PN.enter and PN.testerSet and not (PN.isInside and PN.isInside(player)) then
				-- not inside yet: a whole set (TEST ONLY, the highest boss the level opens) and the Keeper's own Open call; the boss comes a few seconds later
				local key, why = PN.testerSet(player)
				if not key then
					tell(player, "spellup", {err = tostring(why or "no set"):sub(1, 90)})
					return
				end
				local okE, whyE = PN.enter(player, key)
				out.entered, out.key, out.waiting = okE == true, key, okE == true
				if not okE then
					out.err = tostring(whyE or "refused"):sub(1, 90)
				end
				out.before, out.after = before, triple()
				tell(player, "spellup", out)
				return
			end
			if not boss then
				if PN and PN.isInside and PN.isInside(player) then
					out.waiting = true -- inside the arena, the boss has not come yet
					out.before, out.after = before, triple()
					tell(player, "spellup", out)
					return
				end
				tell(player, "spellup", {err = "not inside a pinnacle fight with a boss"})
				return
			end
			local hp = boss:getHealth()
			pcall(boss.setHealth, boss, math.min(hp, 100))
			local ok, err = pcall(doTargetCombatHealth, player:getId(), boss, COMBAT_PHYSICALDAMAGE, -5000, -5000, CONST_ME_NONE)
			out.boss = boss:getName()
			out.hit = ok
			if not ok then
				out.err = tostring(err):sub(1, 90)
			end
			out.pending = true -- the death event runs success() in an addEvent: the Seals arrive a moment later; the check reads them again
		end
		out.before, out.after = before, triple()
		print(string.format("[tester-helper] seal source %s for %s (TEST ONLY)", w.kind, player:getName()))
		tell(player, "spellup", out)
	elseif w.what == "near" then
		-- the SP of the spell just under the cost of its next rank (a rank-up on the next kill that credits it)
		local m = R.catalog and R.catalog[w.spell]
		if not st or not m then
			tell(player, "spellup", {err = "no such ranked spell or the bot is not loaded"})
			return
		end
		local rank, into, nextCost = P.rankOf(st.sp[w.spell] or 0, m.scale, cfg)
		if nextCost <= 0 then
			tell(player, "spellup", {err = "the spell is at the top rank"})
			return
		end
		st.sp[w.spell] = (st.sp[w.spell] or 0) + (nextCost - into) - 0.0005
		st.dirty[w.spell] = true
		R.flush(player, st)
		tell(player, "spellup", {near = {w.spell, rank, math.floor(st.sp[w.spell] * 10000 + 0.5) / 10000}, name = m.name})
	elseif w.what == "seals" then
		if w.count then
			player:setStorageValue(k.seals, w.count)
		end
		tell(player, "spellup", {seals = math.max(0, player:getStorageValue(k.seals))})
	else -- clear: ranks, picks, awakening, Seals back to nothing
		if st then
			for sid in pairs(R.catalog or {}) do
				st.sp[sid], st.rank[sid], st.dirty[sid] = 0, 0, true
				player:setStorageValue(k.rankBase + sid, 0)
			end
			R.flush(player, st)
		end
		for _, key in ipairs({k.awakened, k.formChanges, k.lastPickAt, k.lastPickWhat, k.seals, k.sealWaystone, k.sealRift, k.sealPinnacle}) do
			player:setStorageValue(key, 0)
		end
		for i = 0, 9 do
			player:setStorageValue(k.awakenedSlots + i, 0)
		end
		SU.samples[pid] = nil
		SU.log[pid], SU.fires[pid], T.sig[pid], T.fstat[pid], SU.casts[pid], SU.heals[pid] = {}, {}, {}, {}, {}, {}
		tell(player, "spellup", {cleared = true})
	end
end

-- ---------------------------------------------------------------- O749 the best drops fly past the auto steps
-- "!tester explode pouch | rarity" (owner 2026-11-24, "Híbrido"): a real kill (a Demon next to the bot, hit down by the bot on the engine's death path, so
-- the whole onDropLoot chain runs: the auto seller, the pouches, the base autoloot, the Rarity Autoloot, the explosion) with three marked swords put
-- into its loot bag at index 1.5 (after the loot layer, before every auto step): a Legendary, a Rare and a Common. `pouch`: the bot carries a Loot Bag
-- with its default rules (everything) and the default loot filter routes (O869: Rare explodes, Common is autolooted). `rarity`: the loot filter's
-- Rare row set to Autoloot (O869, the lean loot chain: the Rarity Autoloot store unlock of before is free and part of the filter). 4 s later the answer says where each sword is: ground (it flew, owned by the bot), pouch, backpack, bag (still in
-- the loot bag) or gone; then the marked swords are removed and the bot's state is put back (the Loot Bag made for the run, the unlock, the rules,
-- the loot filter settings). TEST ONLY, a tester only, as every command of this file.
T.o749 = T.o749 or {} -- player id -> {done = bool}: the next kill of this bot gets the three swords
T.O749_MARK = "tester_o749"
T.O749_SWORDS = {{key = "leg", rarity = 5}, {key = "rare", rarity = 4}, {key = "com", rarity = 1}}
if not T.o749Cb then
	T.o749Cb = true
	local o749cb = EventCallback
	o749cb.onDropLoot = function(self, corpse)
		local ok, err = pcall(function()
			local owner = corpse and corpse.getCorpseOwner and Player(corpse:getCorpseOwner())
			local want = owner and T.o749[owner:getId()]
			if not want or want.done then
				return
			end
			want.done = true
			want.corpsePos = corpse:getPosition()
			for _, sw in ipairs(T.O749_SWORDS) do
				local it = corpse:addItem(2376, 1)
				if it then
					it:setCustomAttribute("rarity", sw.rarity)
					it:setCustomAttribute(T.O749_MARK, sw.key)
				end
			end
		end)
		if not ok then
			print("[tester-helper] O749 swords: " .. tostring(err))
		end
	end
	o749cb:register(1.5)
end

-- where each marked sword is: {leg = "ground" | "pouch" | "backpack" | "bag" | nil, ...}; the marked swords are removed
local function o749Find(player, at)
	local where, found = {}, {}
	local PO = ChaosPouches
	local lootPouch = PO and PO.carried and PO.carried(player).loot or nil
	local function mark(item)
		local okM, v = pcall(function() return item:getCustomAttribute(T.O749_MARK) end)
		return okM and v or nil
	end
	local function walk(container, place, depth)
		local okI, items = pcall(function() return container:getItems() end)
		for _, it in ipairs(okI and items or {}) do
			local m = mark(it)
			if m then
				where[m] = place
				found[#found + 1] = it
			elseif it:isContainer() and depth < 4 then
				walk(it, (lootPouch and it == lootPouch) and "pouch" or place, depth + 1)
			end
		end
	end
	for slot = CONST_SLOT_FIRST or 1, CONST_SLOT_LAST or 10 do
		local it = player:getSlotItem(slot)
		if it and it:isContainer() then
			walk(it, (lootPouch and it == lootPouch) and "pouch" or "backpack", 0)
		end
	end
	local okP, purse = pcall(function() return player:getStoreInbox() end)
	if okP and purse then
		walk(purse, "backpack", 0)
	end
	if lootPouch then
		walk(lootPouch, "pouch", 0)
	end
	if at then
		for dx = -4, 4 do
			for dy = -4, 4 do
				local tile = Tile(Position(at.x + dx, at.y + dy, at.z))
				for _, it in ipairs(tile and tile:getItems() or {}) do
					local m = mark(it)
					if m then
						local info = ChaosLootExplosion and ChaosLootExplosion.infoOf and ChaosLootExplosion.infoOf(it)
						where[m] = (info and info.owner == player:getId()) and "ground" or "ground_other"
						found[#found + 1] = it
					elseif it:isContainer() then
						walk(it, "bag", 3)
					end
				end
			end
		end
	end
	for _, it in ipairs(found) do
		pcall(function() it:remove() end)
	end
	return where
end

function T.o749Run(player, mode, done)
	local ST = Chaos.storage
	local pcfg = ChaosPouchesConfig
	local PO = ChaosPouches
	local LF = ChaosLootFilter
	local lcfg = ChaosLootFilterConfig
	if not (ChaosLootExplosion and ChaosLootExplosion.mustExplodeItem and PO and PO.create and pcfg and ST and LF and LF.packRoutes
		and lcfg and lcfg.routeStorage) then
		return done({err = "no loot explosion, pouches or loot filter routes (an engine before O869)"})
	end
	local pid = player:getId()
	local saved = {routes = player:getStorageValue(lcfg.routeStorage), filter = player:getStorageValue(ST.lootFilter),
		rules = player:getStorageValue(pcfg.storage.lootRules)}
	local made
	if mode == "pouch" then
		if not PO.carried(player).loot then
			made = PO.create(player, "loot")
			if not made or player:addItemEx(made) ~= (RETURNVALUE_NOERROR or 0) then
				return done({err = "no room for a Loot Bag in the backpack"})
			end
		end
		player:setStorageValue(pcfg.storage.lootRules, -1) -- the defaults: everything
		player:setStorageValue(lcfg.routeStorage, LF.packRoutes({common = "loot", rare = "explode"})) -- explicit Common loot, Rare explodes
	else
		-- O869: the Rare row to Autoloot (free for everyone, the old Rarity Autoloot)
		player:setStorageValue(lcfg.routeStorage, LF.packRoutes({rare = "loot"}))
	end
	local function restore()
		local p = Player(pid)
		if not p then
			return
		end
		p:setStorageValue(lcfg.routeStorage, saved.routes)
		p:setStorageValue(ST.lootFilter, saved.filter)
		p:setStorageValue(pcfg.storage.lootRules, saved.rules)
		if made then
			pcall(function() made:remove() end)
		end
	end
	local out = {mode = mode}
	local okR, routes = pcall(LF.unpackRoutes, player:getStorageValue(lcfg.routeStorage))
	out.rareRoute = okR and routes and routes.rare or nil -- "explode" for pouch (the default), "loot" for rarity
	local tile = Tile(player:getPosition())
	if tile and tile:hasFlag(TILESTATE_PROTECTIONZONE) then
		local street = outsidePz(player:getPosition(), KILL_STREET)
		if street then
			player:teleportTo(street)
		end
	end
	local spot = freeNear(player:getPosition(), nil, 2)
	if not spot then
		restore()
		return done({err = "no free tile next to the bot"})
	end
	local okM, m = pcall(Game.createMonster, KILL_MONSTER, spot, false, true)
	if not okM or not m then
		restore()
		return done({err = "the monster could not be made"})
	end
	local mid = m:getId()
	T.o749[pid] = {done = false}
	hitDown(pid, mid, out)
	local rounds = 0
	local function read()
		local p = Player(pid)
		local left = Monster(mid)
		if left and left:getHealth() > 0 and rounds < KILL_ROUNDS and p then
			rounds = rounds + 1
			hitDown(pid, mid, out)
			return addEvent(read, KILL_READ_MS)
		end
		if left then
			left:remove()
		end
		local want = T.o749[pid]
		T.o749[pid] = nil
		if not p then
			return
		end
		if not want or not want.done then
			restore()
			return done({err = "the kill gave no loot bag of the bot's (the monster did not die, or another player owns it)", mode = mode})
		end
		-- the flight: the last item leaves after at most 14 x 80 ms and flies at most 1.5 s
		addEvent(function()
			local p2 = Player(pid)
			if not p2 then
				return
			end
			local w = o749Find(p2, want.corpsePos)
			out.leg, out.rare, out.com = w.leg, w.rare, w.com
			local pouch = PO.carried(p2).loot
			out.pouch = pouch ~= nil
			out.pouchFree = pouch and (pouch:getCapacity() - pouch:getSize()) or 0
			local bp = p2:getSlotItem(CONST_SLOT_BACKPACK)
			out.bpFree = bp and bp:isContainer() and (bp:getCapacity() - bp:getSize()) or 0
			out.unlocked = true -- O869: the whole filter is free (kept for an old check)
			restore()
			done(out)
		end, 3500)
	end
	addEvent(read, KILL_READ_MS)
end

-- "!tester realmwar [state | source KIND LEVEL]" (O864 phase 7, helper v57, TEST ONLY): the bot's Realm War week (realmwar.lua W.stateOf) and,
-- in the closed test mode, one content source credited through ChaosRealmWar.onSource (the call a rift, Greater Rift, Descent, waystone,
-- pinnacle or invasion makes), with the state before and after and the war day and week of now. A tester row is never in the score.
-- While realmwar_config.lua enabled = false: {err = "realm war off"} and nothing runs.
local function rwState(W, player)
	local P = W.stateOf(player)
	local e = P.e or {}
	return {side = P.rec and P.rec.side or "", week = e.week, day = e.day, points = e.points, capPts = e.capPts, dayAct = e.dayAct,
		carry = e.carry, fieldWins = e.fieldWins, tester = P.tester and true or false}
end

function commands.realmwar(player, arg)
	local w, usage = H.parseRealmwar(arg)
	if not w then
		tell(player, "realmwar", {err = usage})
		return
	end
	local W = rawget(_G, "ChaosRealmWar")
	if not (W and W.on and W.stateOf and W.cfg) or not W.on() then
		tell(player, "realmwar", {err = "realm war off", on = false, v = HELPER_VERSION})
		return
	end
	local K, cfg = ChaosRealmWarCore, W.cfg
	local t = os.time()
	local now = {day = K.day(t, cfg), week = K.week(t, cfg), frozen = K.frozen(t, cfg) and true or false}
	local out = {v = HELPER_VERSION, on = true, closed = closedOn(), level = player:getLevel(), minLevel = cfg.minLevel,
		minContentLevel = cfg.minContentLevel, now = now}
	local okMc, mc = pcall(function() return Chaos.isMultiClient and Chaos.isMultiClient(player) end)
	out.multiClient = okMc and mc and true or false
	out.state = rwState(W, player)
	if w.what == "source" then
		if not out.closed then
			out.err = "closed test mode is off"
		else
			out.kind, out.arg = w.kind, w.level
			out.before = out.state
			out.gained = W.onSource(player, w.kind, w.level)
			out.state = rwState(W, player)
			print(string.format("[tester-helper] realmwar source %s %s for %s: +%d (TEST ONLY)", w.kind, tostring(w.level), player:getName(),
				out.gained or 0))
		end
	end
	tell(player, "realmwar", H.cutAnswer(out))
end

-- "!tester optin [state | probe NAME | ask on|off | fight [SECONDS] | skull | clear | reset]" (O986, helper v68): PvP by choice outside a PvP place,
-- read by tester_checks.py closed_pvp_optin (H.parseOptin says what each word does). The bot's own flips go through opcode 105 (`set`, as the PvP
-- button). `probe` asks the guard's rule between two testers (pvp_optin.lua X.guard, quiet: no hit, no notice); the testers' own guard
-- (testers.lua: a tester never hurts a tester outside a PvP place) still holds every real hit. TEST ONLY, closed test mode only, logged: fight,
-- skull, clear, reset.
T.optinSkull = T.optinSkull or {} -- bot name -> true while the helper's own white skull is on it (`clear` takes only that one off)
local function optinState(X, player)
	local okSk, sk = pcall(function() return player:getSkull() end)
	local okPz, pz = pcall(function() return player:isPzLocked() end)
	local cfg = Chaos.pvpOptInConfig or {}
	local st = cfg.storage or {}
	local changedAt = math.max(0, tonumber(player:getStorageValue(st.changedAt or 0)) or 0)
	local pend = X.pending[player:getId()]
	local t = os.time()
	local cd = 0
	if changedAt > 0 then
		cd = math.max(0, changedAt + (cfg.cooldown or 0) - t)
	end
	return {on = X.isOn(player) and true or false, shows = X.shows(player) and true or false, place = X.place(player),
		pending = pend and (pend.want and "on" or "off") or nil, left = pend and math.max(0, pend.at - t) or nil, cd = cd,
		delay = cfg.delay, cooldown = cfg.cooldown, inFight = player:hasCondition(CONDITION_INFIGHT) and true or false,
		skull = okSk and sk or nil, pzLocked = okPz and pz or false, mirror = player:getStorageValue(st.mirror or 0),
		helperSkull = T.optinSkull[player:getName()] and true or false}
end

function commands.optin(player, arg)
	local o, usage = H.parseOptin(arg)
	if not o then
		tell(player, "optin", {err = usage})
		return
	end
	local X = rawget(_G, "ChaosPvpOptIn")
	if not (X and X.enabled and X.guard and X.reset) or not X.enabled() then
		tell(player, "optin", {err = H.OPTIN_OFF, v = HELPER_VERSION})
		return
	end
	local out = {v = HELPER_VERSION, closed = closedOn(), what = o.what}
	if o.what == "probe" then
		local other = Player(o.name)
		if not other then
			out.err = "no such tester online"
		elseif not (Chaos.isTester and Chaos.isTester(other)) or not (Chaos.isTester and Chaos.isTester(player)) then
			out.err = "not two testers"
		else
			local code, why = X.guard(player, other, true)
			local back, backWhy = X.guard(other, player, true)
			out.name = other:getName()
			out.allowed, out.why = code == RETURNVALUE_NOERROR, why
			out.back, out.backWhy = back == RETURNVALUE_NOERROR, backWhy
			out.other = optinState(X, other)
		end
	elseif o.what == "ask" then
		local ok, key = X.ask(player, o.want)
		out.ok, out.key, out.want = ok and true or false, key, o.want and "on" or "off"
	elseif o.what ~= "state" then
		if not out.closed then
			out.err = "closed test mode is off"
		elseif o.what == "fight" then
			local c = Condition(CONDITION_INFIGHT, CONDITIONID_DEFAULT)
			c:setTicks(o.secs * 1000)
			player:addCondition(c)
			out.secs = o.secs
		elseif o.what == "skull" then
			local okSk, sk = pcall(function() return player:getSkull() end)
			if okSk and sk ~= SKULL_NONE and not T.optinSkull[player:getName()] then
				out.err = "the bot carries a skull of its own"
			else
				player:setSkull(SKULL_WHITE)
				T.optinSkull[player:getName()] = true
			end
		elseif o.what == "clear" then
			if T.optinSkull[player:getName()] then
				player:setSkull(SKULL_NONE)
				T.optinSkull[player:getName()] = nil
			end
			if not player:isPzLocked() then
				player:removeCondition(CONDITION_INFIGHT, CONDITIONID_DEFAULT)
			end
		elseif o.what == "reset" then
			X.reset(player)
		end
		if not out.err then
			print(string.format("[tester-helper] optin %s for %s (TEST ONLY)", o.what, player:getName()))
		end
	end
	out.state = optinState(X, player)
	tell(player, "optin", H.cutAnswer(out))
end

-- "!tester paths [state | path | mon | expire offer | expire path | hold | release]" (O964, helper v60): the Wandering Paths as the closed check
-- wandering_paths of tester_checks.py reads them. The window's requests (offer, buy, enter, leave on opcode 100) are the bot's own; this reads
-- the offer storages, the gold, the config numbers, the running path and the monsters round the bot, and gives the guide and the engine path to
-- the nearest monster of the path's area. TEST ONLY, closed test mode only, logged: `expire offer` (the offer lapses now), `expire path` (the
-- running path ends at the next tick, as at its 30 minutes), `hold` (the bot's bank and carried gold parked here: the "not enough gold"
-- refusal) and `release` (given back). While wandering_paths_config.lua enabled = false: {err = "wandering paths off"} and nothing runs.
T.pathsHeld = T.pathsHeld or {} -- bot name -> gold parked by `paths hold`
local PATHS_HUNT, PATHS_LIMIT
local function pathsSession(X, player)
	local sid = X.memberOf and X.memberOf[player:getId()]
	return sid and X.sessions and X.sessions[sid] or nil
end

local function pathsGold(player)
	local okT, total = pcall(function() return ChaosPay and ChaosPay.total and ChaosPay.total(player) end)
	if okT and tonumber(total) then
		return tonumber(total)
	end
	local okM, money = pcall(function() return player:getMoney() end)
	return (okM and money or 0) + (player:getBankBalance() or 0)
end

local function pathsProbe(X, cfg, P, player)
	if not PATHS_HUNT then
		local okH, hg = pcall(dofile, "data/scripts/chaos/hunt_gold_config.lua")
		PATHS_HUNT = okH and type(hg) == "table" and hg.hunting or {}
		local okL, bc = pcall(dofile, "data/scripts/chaos/gold_faucets_balance_config.lua")
		PATHS_LIMIT = okL and type(bc) == "table" and bc.limit or 1.5
	end
	local S = cfg.storage
	local function get(k)
		return math.max(0, tonumber(player:getStorageValue(S[k])) or 0)
	end
	local level = player:getLevel()
	local store = {active = get("active"), seed = get("seed"), offerUntil = get("offerUntil"), level = get("level"), bits = get("bits"),
		rerolls = get("rerolls"), entered = get("entered"), walked = get("walked")}
	local o = cfg.options
	local out = {v = HELPER_VERSION, on = true, closed = closedOn(), level = level, minLevel = cfg.minLevel, now = os.time(),
		money = pathsGold(player), bank = player:getBankBalance(), held = T.pathsHeld[player:getName()] or 0, store = store,
		cfg = {minutes = cfg.minutes, offerMinutes = cfg.offerMinutes, leaveSeconds = cfg.leaveSeconds, round = cfg.round,
			window = cfg.window, widenStep = cfg.widenStep, widenMax = cfg.widenMax, minHuntLevel = cfg.minHuntLevel, maxMods = cfg.maxMods,
			caps = {q = cfg.bonusCap.quantity, r = cfg.bonusCap.rarity, e = cfg.bonusCap.experience}, limit = PATHS_LIMIT,
			opts = {raise = {minutes = o.raise.minutes}, addmod = {minutes = o.addmod.minutes}, harder = {minutes = o.harder.minutes},
				reroll = {minutes = o.reroll.minutes, grow = o.reroll.grow, max = o.reroll.max}}},
		curve = P.hunting(PATHS_HUNT, store.level > 0 and store.level or level), curveNow = P.hunting(PATHS_HUNT, level),
		-- a loot event of the calendar pays more gold in every hunt (Loot Frenzy, Friday): the check does not judge the gold then (O1134)
		lootEvent = ChaosEvents and ChaosEvents.bonus and ChaosEvents.bonus("loot") or 1,
		pos = posOf(player:getPosition())}
	local s = pathsSession(X, player)
	local here = player:getPosition()
	local inside = false
	if s then
		inside = P.inArea(s.area, posOf(here)) and true or false
		local fake = {isMonster = function() return true end}
		local okX, xm = pcall(X.expMult, player, fake)
		out.session = {id = s.id, leader = s.leader == player:getId(), startedAt = s.startedAt, endsAt = s.endsAt, want = P.seconds(cfg, s.fx),
			kills = s.kills, members = P.memberCount(s), hunt = s.path.hunt and s.path.hunt.name or "", huntLevel = s.path.hunt and s.path.hunt.level,
			mods = #s.path.mods, health = s.fx.health, boss = s.fx.boss or 1, speed = s.fx.speed or 0, bonus = {q = s.bonus.quantity,
			r = s.bonus.rarity, e = s.bonus.experience}, expMult = okX and xm or nil, inArea = inside, coffer = s.fx.coffer and true or false,
			cofferAt = s.cofferAt, cofferGold = P.cofferGold(cfg, PATHS_HUNT, s.path.level),
			entry = s.path.hunt and s.path.hunt.at and posOf(s.path.hunt.at) or nil, box = s.area}
	end
	out.inside = inside
	local near, counts, list
	if inside then
		-- O971 (v63): every monster of the path's area (its box round the arrival, every floor of it), not only the 8 x 6 window: the arrival
		-- is the hunt's protection zone camp, its spawns 10-40 tiles in
		local b = s.area
		local cx, cy = math.floor((b.x1 + b.x2) / 2), math.floor((b.y1 + b.y2) / 2)
		local rx, ry = math.ceil((b.x2 - b.x1) / 2) + 1, math.ceil((b.y2 - b.y1) / 2) + 1
		list = {}
		for z = math.max(0, b.z1), math.min(15, b.z2) do
			local okS, specs = pcall(Game.getSpectators, Position(cx, cy, z), false, false, rx, rx, ry, ry)
			for _, c in ipairs(okS and specs or {}) do
				if c:isMonster() and not c:getMaster() and P.inArea(b, posOf(c:getPosition())) then
					list[#list + 1] = {pos = posOf(c:getPosition())}
				end
			end
		end
		near, counts = H.pathsNearest(posOf(here), list, {8, 6})
		out.session.areaMon, out.session.floorMon, out.session.sightMon = counts.area, counts.floor, counts.sight
	end
	out.guide = H.pathsGuide({inside = inside, pos = posOf(here), monster = near, counts = counts,
		entry = (s and not inside) and out.session.entry or nil})
	return out, list
end

-- O973 (v64): no way to the guide's goal (the engine's path search gives up on a far goal or one behind a wall): the next monsters of the
-- bot's floor in the order H.pathsCandidates gives, then one leg of the walk toward the goal (as `path toward`). -> answer or nil, why
local function pathsDetour(player, probe, list, inside)
	local g = probe.guide
	if type(g) ~= "table" or type(g.goal) ~= "table" then
		return nil, "no goal"
	end
	local here = posOf(player:getPosition())
	local reach = type(g.reach) == "table" and g.reach or {1, H.PATHS_REACH - 1}
	local tried = 1
	if g.area == "pack" then
		for _, p in ipairs(H.pathsCandidates(here, list, {8, 6}, H.PATHS_TRIES)) do
			if not (p.x == g.goal.x and p.y == g.goal.y and p.z == g.goal.z) then
				if math.max(math.abs(p.x - here.x), math.abs(p.y - here.y)) <= (reach[2] or 1) then
					return H.pathAnswer(here, p, {}, {here = true, retarget = true, tried = tried})
				end
				tried = tried + 1
				local dirs = pathTo(player, p, reach[1] or 0, reach[2] or 1)
				if dirs and H.pathStays(here, dirs, inside) then -- O977: never a way out of the path's area
					return H.pathAnswer(here, p, dirs, {retarget = true, tried = tried})
				end
			end
		end
	end
	-- v65 (O975): the map's own route (H.routeFind) to the nearest monster of the floor by walking, or to the arrival, and the engine walks a
	-- short leg of it: its own search stops about 6 steps out (100 closed nodes), the camp of a planned hunt is 30-60 steps from its spawns
	local goals = {g.goal}
	if g.area == "pack" then
		goals = {}
		for _, m in ipairs(list or {}) do
			if type(m) == "table" and type(m.pos) == "table" and m.pos.z == here.z then
				goals[#goals + 1] = m.pos
			end
		end
	end
	-- O977: the route keeps to the path's area by the server's own test (P.inArea through P.areaTest), not a box of its own
	local box = inside or (type(probe.session) == "table" and probe.session.box) or nil
	local route, reached = H.routeFind(here, goals, reach, function(x, y)
		local tile = Tile(Position(x, y, here.z))
		return tile ~= nil and tile:getGround() ~= nil and not tile:hasFlag(TILESTATE_BLOCKSOLID) and not tile:hasFlag(TILESTATE_TELEPORT)
			and not tile:hasFlag(TILESTATE_FLOORCHANGE) and not houseTile(tile)
	end, box, H.ROUTE.max)
	if route and #route == 0 then
		return H.pathAnswer(here, reached, {}, {here = true, route = 0, tried = tried})
	elseif route then
		for _, i in ipairs(H.routeLegs(#route)) do
			tried = tried + 1
			local dirs = pathTo(player, route[i], 0, 0)
			if dirs and H.pathStays(here, dirs, inside) then
				return H.pathAnswer(here, reached, dirs, {route = #route, leg = route[i], tried = tried,
					retarget = (reached.x ~= g.goal.x or reached.y ~= g.goal.y) or nil})
			end
		end
	end
	local seed = (player.getGuid and player:getGuid() or player:getId()) + os.time()
	for i, c in ipairs(H.towardCandidates(here, g.goal, seed)) do
		if i > 8 then
			break
		end
		local tile = Tile(Position(c.x, c.y, c.z))
		if tile and tile:getGround() and not tile:hasFlag(TILESTATE_BLOCKSOLID) and not tile:hasFlag(TILESTATE_TELEPORT)
			and not tile:hasFlag(TILESTATE_FLOORCHANGE) and not houseTile(tile) and H.routeInside(inside, c.x, c.y) then
			tried = tried + 1
			local dirs = pathTo(player, c, 0, (c.x == g.goal.x and c.y == g.goal.y) and 1 or 0)
			if dirs and H.pathStays(here, dirs, inside) then
				return H.pathAnswer(here, g.goal, dirs, {leg = c, tried = tried})
			end
		end
	end
	return nil, string.format("no path (%d tried)", tried)
end

-- O1134 (v92): the path's monsters a bot has read are named again while they live, wherever the bot went (live run 2026-12-25: a Ranger read
-- seven, and none stood within 8 tiles of it after the path's end). bot name -> {sid, ids}; another path forgets the ones before
T.pathsRead = T.pathsRead or {}
local function pathsMonsters(X, player)
	local okS, specs = pcall(Game.getSpectators, player:getPosition(), false, false, 8, 8, 6, 6)
	local rows, listed = {}, {}
	local read = T.pathsRead[player:getName()] or {ids = {}}
	local function add(c)
		local id = c:getId()
		if #rows >= 16 or listed[id] then
			return
		end
		listed[id] = true
		local tag = X.mon and X.mon[id]
		rows[#rows + 1] = {id = id, name = c:getName(), max = c:getMaxHealth(), hp = tag and tag.hp or nil, sid = tag and tag.sid or nil,
			elite = tag and tag.elite or nil}
		if tag and tag.sid then
			if read.sid ~= tag.sid then
				read.sid, read.ids = tag.sid, {}
			end
			read.ids[#read.ids + 1] = id
		end
	end
	local before = {}
	for _, id in ipairs(read.ids) do
		local m = #before < 12 and Monster(id) or nil
		if m and m:getHealth() > 0 then
			before[#before + 1] = m
		end
	end
	read.ids = {}
	for _, m in ipairs(before) do
		add(m)
		if not (X.mon and X.mon[m:getId()]) then
			read.ids[#read.ids + 1] = m:getId()
		end
	end
	for _, c in ipairs(okS and specs or {}) do
		if c:isMonster() and not c:getMaster() then
			add(c)
		end
	end
	T.pathsRead[player:getName()] = read
	return rows
end

-- O1134 (v91): the gold ledger of `paths ledger on | off`. Every script pays through the bank balance or the carried coins, so the three engine
-- methods are wrapped once (TEST ONLY; a bot without an open ledger passes straight through) and the caller's file names the source. The
-- treasure goblin's hoard reaches the bank as the coins of any corpse, so its size is read where the goblin fills its corpse
T.ledgers = T.ledgers or {} -- bot name -> {rows = {}, goblin = gold}
do -- its own block: the file is near Lua's limit of 200 locals
local COINS = {[2148] = 1, [2152] = 100, [2160] = 10000}

local function callers()
	local out = {}
	for level = 3, 14 do
		local info = debug and debug.getinfo and debug.getinfo(level, "S")
		if not info then
			break
		end
		if info.source and info.source:sub(1, 1) == "@" then
			out[#out + 1] = info.source
		end
	end
	return out
end

local function ledgerOf(player)
	if next(T.ledgers) == nil then
		return nil
	end
	local ok, name = pcall(function() return player:getName() end)
	return ok and T.ledgers[name] or nil
end

local function coinsIn(corpse)
	local sum = 0
	for _, item in ipairs(corpse:getItems() or {}) do
		sum = sum + (COINS[item:getId()] or 0) * item:getCount()
	end
	return sum
end

-- the game script that runs now, for a book of the purse
function T.scriptOf()
	return H.goldSource(callers())
end

-- The one way this helper stands between a script and the engine: the arguments and the answers go through as they came and as many as came
-- (item:remove(nil) is "remove 0", item:remove() is all of it; one nil is not no answer). `look(...)` reads what is there before the call, nil = nobody
-- to write for; `note(seen)` reads it again after the call, a failed one too, and writes the difference: never the amount that was asked for
function T.through(old, look, note)
	local function done(seen, n, ok, ...)
		note(seen)
		if not ok then
			error((...), 0)
		end
		return (table.unpack or unpack)({...}, 1, n - 1)
	end
	local function counted(seen, ...)
		return done(seen, select("#", ...), ...)
	end
	return function(...)
		local seen = look(...)
		if seen == nil then
			return old(...)
		end
		return counted(seen, pcall(old, ...))
	end
end

-- O1311: the potions a script puts into a bot's bag or takes out of it, by the script's file; an entry with no file but the helper's ("engine") goes to `blind`.
-- The count of the two lines before and after the call says how many: a move inside the bag or a change of kind within a line is neither
function T.wrapPotions(classes)
	T.potionLine = {}
	for line, ids in pairs(T.storyPotions) do
		for _, id in ipairs(ids) do
			T.potionLine[id] = line
		end
	end
	T.potionWraps = T.potionWraps or {}
	local W, busy = T.potionWraps, false
	local function owner(thing)
		local ok, top = pcall(function() return thing:isPlayer() and thing end)
		if not ok or not top then
			ok, top = pcall(function() return thing:getTopParent() end)
		end
		local okN, name = pcall(function() return ok and top and top:isPlayer() and top:getName() end)
		if okN and name and T.purse[name] then
			return top, name
		end
	end
	local function held(who)
		local out = {health = 0, mana = 0}
		for id, line in pairs(T.potionLine) do
			out[line] = out[line] + (tonumber(who:getItemCount(id)) or 0)
		end
		return out
	end
	-- `ids(self, a)`: the potion ids the call may move; `ends(self, a)`: the two things whose owner may gain or lose
	local function wrap(class, key, ids, ends)
		local old = type(classes[class]) == "table" and classes[class][key]
		if type(old) ~= "function" or old == W[class .. key] then
			return
		end
		W[class .. key] = T.through(old, function(self, a)
			if busy or next(T.purse) == nil then
				return nil
			end
			local okI, one, two = pcall(ids, self, a)
			local sides = {}
			if okI and (T.potionLine[one] or T.potionLine[two]) then
				local x, y = ends(self, a)
				for _, thing in ipairs({x or false, y or false}) do
					local who, name = owner(thing)
					if who and not (sides[1] and sides[1].name == name) then
						sides[#sides + 1] = {who = who, name = name, had = held(who)}
					end
				end
			end
			if #sides == 0 then
				return nil
			end
			sides.src, busy = T.scriptOf(), true
			return sides
		end, function(sides)
			local src = sides.src
			busy = false
			for _, side in ipairs(sides) do
				local p, has = T.purse[side.name], held(side.who)
				for line, had in pairs(side.had) do
					local n = has[line] - had
					if n > 0 and src == "engine" then
						p.blind[line] = p.blind[line] + n
					elseif n ~= 0 then
						local book = n > 0 and p.came[line] or p.went[line]
						book[src] = (book[src] or 0) + math.abs(n)
					end
				end
			end
		end)
		classes[class][key] = W[class .. key]
	end
	local function named(id) return type(id) == "string" and ItemType(id):getId() or id end
	local function given(_, id) return named(id) end
	local function item(_, it) return it:getId() end
	local function itself(self) return self:getId() end
	local function into(self) return self end
	for _, class in ipairs({"Player", "Container"}) do
		wrap(class, "addItem", given, into)
		wrap(class, "addItemEx", item, into)
	end
	wrap("Player", "removeItem", given, into)
	wrap("Item", "remove", itself, into)
	wrap("Item", "moveTo", itself, function(self, to) return self, to end)
	wrap("Item", "transform", function(self, id) return self:getId(), named(id) end, into)
end

function T.wrapGold(class, goblin)
	T.goldWraps = T.goldWraps or {}
	local W = T.goldWraps
	local function gold(player)
		return player:getMoney() + player:getBankBalance()
	end
	if type(class) == "table" then
		for _, key in ipairs({"setBankBalance", "addMoney", "removeMoney"}) do
			local old = class[key]
			if type(old) == "function" and old ~= W[key] then
				W[key] = T.through(old, function(self)
					local led = ledgerOf(self)
					if not led or led.busy then -- one of these inside another is one payment
						return nil
					end
					local seen = {led = led, who = self, src = H.goldSource(callers()), had = gold(self)}
					led.busy = true
					return seen
				end, function(seen)
					seen.led.busy = nil
					local has = gold(seen.who)
					H.ledgerAdd(seen.led.rows, seen.src, has - seen.had)
					if seen.src == "embercache" and has > seen.had then -- O1341: each payment with its second, the gold after it and the level
						seen.led.cache = seen.led.cache or {}
						seen.led.cache[#seen.led.cache + 1] = {os.time(), has - seen.had, has, seen.who:getLevel()}
					end
				end)
				class[key] = W[key]
			end
		end
	end
	if type(goblin) == "table" and type(goblin.fillCorpse) == "function" and goblin.fillCorpse ~= W.fillCorpse then
		W.fillCorpse = T.through(goblin.fillCorpse, function(corpse, _, owner)
			local led = owner and ledgerOf(owner)
			local ok, had = pcall(coinsIn, corpse)
			return led and ok and {led = led, corpse = corpse, had = had} or nil
		end, function(seen)
			local ok, has = pcall(coinsIn, seen.corpse)
			if ok then
				seen.led.goblin = (seen.led.goblin or 0) + math.max(0, has - seen.had)
			end
		end)
		goblin.fillCorpse = W.fillCorpse
	end
end
end

function commands.paths(player, arg)
	local want, usage = H.parsePaths(arg)
	if not want then
		tell(player, "paths", {err = usage})
		return
	end
	local X, cfg, P = rawget(_G, "ChaosWanderingPaths"), rawget(_G, "ChaosWanderingPathsConfig"), rawget(_G, "ChaosWanderingPathsCore")
	if not (X and cfg and P and X.sessions) then
		tell(player, "paths", {err = "no wandering paths system", v = HELPER_VERSION})
		return
	end
	if cfg.enabled == false then
		tell(player, "paths", {err = H.PATHS_OFF, on = false, v = HELPER_VERSION})
		return
	end
	local name = player:getName()
	if H.pathsTestOnly(want.what) and not closedOn() then
		tell(player, want.what == "camp" and "camp" or "paths", H.cutAnswer((pathsProbe(X, cfg, P, player)), {err = "closed test mode is off"}))
		return
	end
	local extra = {}
	if want.what == "expire" and want.kind == "offer" then
		player:setStorageValue(cfg.storage.offerUntil, os.time() - 1)
		extra.expired = "offer"
		print(string.format("[tester-helper] paths expire offer for %s (TEST ONLY)", name))
	elseif want.what == "expire" then
		local s = pathsSession(X, player)
		if s then
			s.endsAt = os.time()
			extra.expired = "path"
			print(string.format("[tester-helper] paths expire path %s for %s (TEST ONLY)", tostring(s.id), name))
		else
			extra.err = "no path runs"
		end
	elseif want.what == "hold" then
		local bank = player:getBankBalance() or 0
		local okM, money = pcall(function() return player:getMoney() end)
		money = okM and tonumber(money) or 0
		if money > 0 then
			player:removeMoney(money)
		end
		player:setBankBalance(0)
		T.pathsHeld[name] = (T.pathsHeld[name] or 0) + bank + money
		extra.parked = bank + money
		print(string.format("[tester-helper] paths hold %d gold of %s (TEST ONLY)", bank + money, name))
	elseif want.what == "release" then
		local held = T.pathsHeld[name] or 0
		if held > 0 then
			player:setBankBalance((player:getBankBalance() or 0) + held)
		end
		T.pathsHeld[name] = nil
		extra.released = held
	elseif want.what == "mon" then
		extra.mon = pathsMonsters(X, player)
	elseif want.what == "ledger" and want.kind == "on" then
		T.wrapGold(rawget(_G, "Player"), rawget(_G, "ChaosTreasureGoblin"))
		T.ledgers[name] = {rows = {}, goblin = 0}
		extra.ledger = {on = true}
	elseif want.what == "ledger" then
		local led = T.ledgers[name]
		T.ledgers[name] = nil
		extra.ledger = {rows = led and H.ledgerRows(led.rows) or nil, goblin = led and led.goblin or nil}
	elseif want.what == "camp" then
		-- v66 (O977, TEST ONLY): the retreat of a bot at low health that holds a path: to the path's arrival (its camp, inside the area by
		-- P.camp), never to the temple. The flee of the bots was the helper's `town` teleport: live run 2026-12-11 (fifth), a Mystic at 9 %
		-- health 20 s into the path went to the temple, stayed out of the area for leaveSeconds and the server ended the path ("left")
		local s = pathsSession(X, player)
		local at = s and P.camp(s)
		if not s then
			extra.err = "no path runs"
		elseif not P.inArea(s.area, posOf(player:getPosition())) then
			extra.err = "out of the path's area"
		elseif not at then
			extra.err = "the path has no camp in its area"
		else
			player:teleportTo(Position(at.x, at.y, at.z))
			extra.camp = posOf(player:getPosition())
			print(string.format("[tester-helper] paths camp %s to %d,%d,%d (TEST ONLY: the retreat at low health)", name, at.x, at.y, at.z))
		end
		tell(player, "camp", H.cutAnswer({v = HELPER_VERSION, inside = s and P.inArea(s.area, posOf(player:getPosition())) or false}, extra))
		return
	end
	local probe, list = pathsProbe(X, cfg, P, player)
	if want.what == "path" then
		local got, why
		if probe.session then -- v61: out of the area the way back to the arrival
			-- v66 (O977): inside the area every way the bot is given keeps to it, by the server's own area test
			local here = posOf(player:getPosition())
			local inside = probe.inside and type(probe.session.box) == "table" and P.areaTest(probe.session.box, here.z) or nil
			got, why = goalPath(player, probe)
			if got and not H.pathStays(here, got.path, inside) then
				got, why = nil, "the way leaves the path's area"
			end
			if not got and why ~= "no goal" and why ~= "another floor" then
				got, why = pathsDetour(player, probe, list, inside) -- v64 (O973)
			end
		else
			why = "not on a path"
		end
		for k, v in pairs(got or {err = why}) do
			extra[k] = v
		end
	end
	local out = H.cutAnswer(probe, extra)
	if extra.mon then
		out.mon = extra.mon
	end
	tell(player, "paths", out)
end

T.FILE = "data/scripts/zz_tester_helper.lua"
function T.present()
	local f = io.open(T.FILE, "r")
	if f then
		f:close()
		return true
	end
	return false
end

-- the loop starts once, when the script loads (server start, or a reload of the scripts)
if not T.started then
	T.started = true
	addEvent(step, STEP_MS)
end
print("[tester-helper] running v" .. HELPER_VERSION .. " (TEST ONLY: chaos-ctl.sh testers stop removes data/scripts/zz_tester_helper*.lua)")

-- a /reload of the scripts while testers are online: pick them up again
for _, p in ipairs(Game.getPlayers and Game.getPlayers() or {}) do
	if eligible(p) then
		T.ids[p:getId()] = true
		p:registerEvent("TesterHelperHealth")
		p:registerEvent("TesterHelperDeath")
	end
end

-- O985 (v68, v79): `!tester campaign [state | seal | open | go X Y Z | act N | guard on|off | clear]`, the campaign world of the whole-world walk (tester_worldwalk.py).
-- state: the map, whether the campaign data runs (ChaosCampaign.active), the bot's act bits and its "finished" mark; seal / open: that mark off / on
-- (campaign_config.lua storage +4, the account cache of campaign.lua dropped), so the walk sees an act gate refuse and then let through;
-- go: the TEST ONLY step to a free tile within 3 of a place (the start of a bot's region), counted by the bot as a fallback; act N (N = 0..6:
-- Prologue..Act VI): marks every campaign act before N done (acts/bosses bits, prior act waypoints, finished/step/kills cleared) so a story bot
-- starts at act N; guard (v97): see T.guarded; clear (v98): see T.clearRound. seal, open, go, act, guard and clear only in the closed test mode; nothing is answered as live content while the map has no campaign
function commands.campaign(player, arg)
	local want, usage = H.parseCampaign(arg)
	if not want then
		tell(player, "campaign", {err = usage})
		return
	end
	local X = rawget(_G, "ChaosCampaign")
	local cfg = X and X.config
	local st = cfg and cfg.storage
	local okM, mapName = pcall(function() return configManager.getString(configKeys.MAP_NAME) end)
	local function state(extra)
		local d = {map = okM and mapName or nil, v = HELPER_VERSION, pos = posOf(player:getPosition()),
			active = (X and X.active and X.active()) and true or false,
			home = H.ownGold() and posOf(temple(player)) or nil} -- O1311: where the server wakes it after a death
		if st then
			d.acts = math.max(0, tonumber(player:getStorageValue(st.base + st.acts)) or 0)
			d.finished = math.max(0, tonumber(player:getStorageValue(st.base + st.finished)) or 0)
			if st.bosses then
				d.bosses = math.max(0, tonumber(player:getStorageValue(st.base + st.bosses)) or 0)
			end
			if X.questsOn and X.questsOn() then
				d.quests = true
				d.step = math.max(0, tonumber(player:getStorageValue(st.base + st.step)) or 0)
				d.kills = math.max(0, tonumber(player:getStorageValue(st.base + st.kills)) or 0)
			end
		end
		for k, v in pairs(extra or {}) do
			d[k] = v
		end
		return d
	end
	if not (X and X.active and X.active() and st) then
		tell(player, "campaign", state({err = H.CAMPAIGN_OFF}))
		return
	end
	if H.campaignTestOnly(want.what) and not closedOn() then
		tell(player, "campaign", state({err = "closed test mode is off"}))
		return
	end
	if want.what == "seal" or want.what == "open" then
		player:setStorageValue(st.base + st.finished, want.what == "open" and 1 or 0)
		-- O1201: the act bits too. Live run 52102122908: with `finished` alone the server sent the bots back out of the Confins 2 to 5
		player:setStorageValue(st.base + st.acts, want.what == "open" and H.campaignAllActs(X.idx) or 0)
		-- the account cache holds the answer (the saved rows of the account may still say finished until the next save)
		if X.accounts then
			X.accounts[player:getAccountId()] = {done = want.what == "open", at = os.time()}
		end
		print(string.format("[tester-helper] campaign %s for %s (TEST ONLY)", want.what, player:getName()))
		tell(player, "campaign", state({did = want.what}))
		return
	end
	if want.what == "guard" then
		T.guard[player:getId()] = want.on or nil
		if want.on then
			player:registerEvent("TesterHelperGuardMana")
		else
			player:unregisterEvent("TesterHelperGuardMana")
		end
		print(string.format("[tester-helper] campaign guard %s for %s (TEST ONLY)", want.on and "on" or "off", player:getName()))
		tell(player, "campaign", state({did = "guard", guard = want.on}))
		return
	end
	if want.what == "clear" then
		if not T.guard[player:getId()] then
			tell(player, "campaign", state({err = "guard is off"}))
			return
		end
		tell(player, "campaign", state({did = "clear", cleared = T.clearRound(player)}))
		return
	end
	if want.what == "reach" then
		player:setStorageValue(st.base + st.acts, H.campaignReach(player:getLevel(), X.idx))
		print(string.format("[tester-helper] campaign reach for %s, level %d (TEST ONLY)", player:getName(), player:getLevel()))
		tell(player, "campaign", state({did = "reach"}))
		return
	end
	if want.what == "act" then
		local plan, why
		if H.staged() and want.act == 1 then -- O1343
			plan, why = H.stagedPlan(X.idx, cfg)
		else
			plan, why = H.campaignActPlan(want.act, X.idx, cfg)
		end
		if not plan then
			tell(player, "campaign", state({err = why, act = want.act}))
			return
		end
		player:setStorageValue(st.base + st.acts, plan.acts)
		for off, val in pairs(plan.waypoints) do
			player:setStorageValue(st.base + off, val)
		end
		player:setStorageValue(st.base + st.finished, plan.finished)
		if st.bosses then
			player:setStorageValue(st.base + st.bosses, plan.bosses)
		end
		player:setStorageValue(st.base + st.step, plan.step)
		player:setStorageValue(st.base + st.kills, plan.kills)
		-- drop the account skip cache so X.questSkip never jumps past act N on the next watch tick
		if X.accounts then
			X.accounts[player:getAccountId()] = {done = false, at = os.time()}
		end
		if X.sent then
			X.sent[player:getId()] = nil
		end
		if X.holds then
			X.holds[player:getId()] = nil
		end
		if X.refresh then
			pcall(X.refresh, player, true)
		end
		if ChaosPoi and ChaosPoi.sendMarks then
			pcall(ChaosPoi.sendMarks, player)
		end
		print(string.format("[tester-helper] campaign act %d (acts=%d) for %s (TEST ONLY)", plan.act, plan.acts, player:getName()))
		tell(player, "campaign", state({did = "act", act = plan.act}))
		return
	end
	if want.what == "go" then
		local spot = freeNear(Position(want.x, want.y, want.z), nil, 3)
		if not spot then
			tell(player, "campaign", state({err = "no free tile there", at = {x = want.x, y = want.y, z = want.z}}))
			return
		end
		player:teleportTo(spot)
		if not landed(player, spot) then
			tell(player, "campaign", state({err = "the teleport was refused", at = posOf(spot)}))
			return
		end
		print(string.format("[tester-helper] campaign go %d,%d,%d for %s (TEST ONLY)", spot.x, spot.y, spot.z, player:getName()))
		tell(player, "campaign", state({did = "go"}))
		return
	end
	tell(player, "campaign", state())
end
