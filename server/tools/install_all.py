#!/usr/bin/env python3
"""Install everything of Cinders of Chaos into a stock base server folder, in the order of server/README.md "Install".

usage: python3 -I server/tools/install_all.py SERVER_DIR [--dry-run] [--no-sql] [--skip STEP,...] [--only STEP,...]
                                              [--db NAME] [--db-host HOST] [--db-port PORT] [--db-user USER]
                                              [--mysql PATH] [--world DIR] [--quiet | --verbose]

SERVER_DIR is the base server folder: the one with config.lua and data/ (only the towns and worldtexts steps read and
change the map .otbm: the names of its towns, the texts of its signs and books). Its map may also be a map master (the
owner's edited installed map, tools/map_master.py install, README "Map master"): every map step then finds its work in
place, and contentareas keeps a placed area the owner edited by hand.
Restore marker (O337): a file <map>.otbm.restore next to the map (empty; `touch` makes it) makes the run copy <map>.otbm.bak (the base
map before the first content install) over the map before the first step, so every map step runs on a fresh map: the way to install a
placed plan whose tiles changed (install_content_areas.py refuses it otherwise). The marker is removed after a run with no failed step.
A map master has no use for it (the master holds the old plan: server/README.md "Hunt annexes (O337)").

Steps, in this order (each one is idempotent on its own; a second run of the whole script changes nothing):
  files        copy server/data from this repo into SERVER_DIR/data: scripts/chaos/**, lib/chaos_*.lua,
               monster/monsters/chaos/**/*.xml, monster/lua/chaos/**/*.lua, spells/chaos/** (the source folder
               register_spells.py reads), the two run time tables of the spell upgrades spells/forms.csv and
               spells/awakened.csv (O686 phase 8) and patchnotes/*.md (+ index.txt). Only new or different files are written;
               files in SERVER_DIR/data/scripts/chaos that the repo no longer has are listed, never deleted.
  lib          data/lib/lib.lua loads chaos_unique_items.lua (data/items/README.md, "Install" 1)
  monsternames tools/patch_base_monster_names.py Chaos names of the base monsters (data/monster/base_monster_names.csv,
               keyed by the sha256 of the old name): registrations, monster files, spawns, raids, scripts, a few outfit and
               mount names (README "Base monster names"; before lategame and spawns, which name monsters by the new names)
  goblindemon  tools/patch_base_goblin_demon.py the base quest copy "Demon (Goblin)" (its file says "Demon") becomes "Goblin Demon":
               registration, file name and description, spawns and raids, so bounty, bestiary and pace stop taking its 34 spawns for the
               level 137 Demon (O1048; README "Monster loot audit (O1046)"; after monsternames, before every reader of monster names)
  weapontypes  tools/patch_stock_weapon_types.py  a stock weapon is the kind its name says (O500, owner 2026-11-11: "The item counts as an
               axe, but it is not."): weaponType in items.xml for the ids of data/items/stock_weapon_types.csv (the Twin Hooks become a
               sword, the Dawnforged Great Axe an axe, the Skull Crusher a club, the scythes and sickles swords, the glaive and trident
               axes; the polearms and a few odd names are kept on purpose); README "Stock weapon types (O500)"; before every step that
               reads a weapon type: vocations, weapons, the equip rules, the weapon growth and the survey
  vocations    tools/add_vocations.py            the classes (README "Install" 5b, docs/CLASSES.md)
               tools/patch_base_classes.py       the base server's vocation checks (NPCs, quests, familiars, ...) know
                                                 the classes (README "Install" 5b, docs/CLASSES.md "Base scripts")
  events       tools/patch_base_events.py        experience / loot / siege / login hooks (README "Install" 4)
               tools/patch_season_events.py      season isolation hooks (when the tool exists)
               tools/patch_help_itemlinks.py     no item links in the Help channel (when the tool exists)
               tools/patch_drops_channel.py      the Drops channel of the server drop feed (O260, when the tool exists)
               tools/patch_report_chat.py        public channel lines for player reports (when the tool exists)
               tools/patch_shadow_mute.py        shadow mute hook in the public channels (when the tool exists)
               tools/patch_help_ai.py            the Help channel assistant's hook in help.lua (when the tool exists)
               tools/patch_tester_filters.py     tester bots out of highscores, top 3 statues, !online
               tools/patch_market.py             the stock market item opens the Chaos market (when the tool exists)
               tools/patch_base_spellbook.py     the stock spellbook item opens the Spellbook window (when the tool exists)
               tools/patch_base_npcs.py          the base NPC library: replies as lists of lines, blessing cost tags,
                                                 talkState comparisons in the NPC scripts; npc.lua loads
                                                 data/lib/chaos_marriage.lua and the priest script Lynda.lua gets the
                                                 marriage hooks (O935, README "Marriage (O935)")
  basecrafting tools/patch_base_crafting.py       the base crafting script (opcode 91, tables 38820-38826): table check,
                                                 one pending craft per player, gold and materials taken before the item
                                                 is made, refund when it cannot be added (README "Base crafting script")
  basecraftingui tools/patch_base_crafting_ui.py  the base crafting script talks to the client's Crafting Table window:
                                                 messages instead of popups, material names, item tooltips (README
                                                 "Crafting Table window"; needs the basecrafting step first)
  basecraftingbonus tools/patch_base_crafting_bonus.py  crafted equipment rolls a Chaos rarity and item level, potions
                                                 and runes may give extra pieces, by the crafting skill (README
                                                 "Crafting bonus"; needs basecrafting and basecraftingui first)
  baserecipes  tools/patch_base_recipes.py       the base crafting books: the Seraphic and Dawnforged sets take their own
                                                 charged stones and emblems, the Myst amulet and ring recipes make them,
                                                 the late boss trophies and the Runic Stone Shard make the stones and
                                                 emblems at the crafting table, the materials say what they are for
                                                 (items.xml) (README "Base crafting recipes")
  weapons      tools/two_handed.py               two-handed attack speed (README "Weapon styles")
  lategame     tools/late_game.py                experience stages in config.lua + late game spawns (README "Install" 5)
  crafting     tools/install_crafting.py         crafting orb items and the reroll guard (README "Crafting")
  orbs         tools/install_orbs.py             crafting orbs v2 items, orb renames in the base files (README "Crafting orbs v2")
  darktiles    tools/install_dark_tiles.py       the dark tile set in items.otb / items.xml (README "Dark tile set")
  outfits      tools/install_outfits.py          the Ninja / Samurai class outfits in outfits.xml (docs/CLASSES.md); the six drawn
               wings of pair 78 in wings.xml only from chaosClientPair 78 (README "Drawn wings (O581 phase 2)")
  auras        tools/install_auras.py            the Chaos auras in auras.xml (data/XML/chaos_auras.csv, written by
               client/tools/sprites/import_vfx.py; spells/README_FX.md "Animated pack effects"; the pair 33 head
               accessories and capes and, in outfits, the pair 33 wings only while ChaosPack33.PAIR33 is on; README
               "Pair 33 cosmetics")
  donoritems   tools/install_donor_items.py      the items imported from donor B art in items.otb / items.xml (server ids
               40000..; nothing to do while data/items/donor_items.csv is absent or empty)
  packitems    tools/install_pack_items.py       the pack items (new looks of the rune-stone orbs and ore pieces, creature
               products, food, corpses, trees, grounds, water, shores, lake objects) in items.otb / items.xml and the
               products in Grimgan's shop (README "Pack items and monsters")
  fistweapons  tools/install_fist_weapons.py     the Monk line's fist weapons in items.otb / items.xml, their Monk-only equip
               entries in movements.xml and the weapon dealers' / Grimgan's shops (README "Fist weapons"); the rows of
               client pair 56 (new looks of ten claws, three new weapons) wait for config.lua chaosClientPair >= 56
               (README "Client pair guard"; before it the claws keep their donor looks and a warning is printed)
  weapons800   tools/install_weapons800.py       the 34 weapons above level 800 (nine bows, four crossbows, nine wands, nine rods, a
               two-handed sword, axe and maul; client pair 56, client ids 44412-44445, server ids 48412-48445) in items.otb /
               items.xml, their equip entries in movements.xml and weapon entries in weapons.xml (README "Weapons above level
               800"; after vocations; waits for config.lua chaosClientPair >= 56, README "Client pair guard"; nothing is sold)
  relicsets    tools/install_relic_sets.py       the five relic sets (65 pieces: helmet, chest, legs, boots, shield, spellbook, sword, axe,
               hammer, bow, wand or rod, ring and amulet of Venomcoil, Hoarglass, Kilnforged, Halogild and Deepdirge; client pair
               58, client ids 44446-44510, server ids 48446-48510) in items.otb / items.xml, their equip entries in movements.xml
               and weapon entries in weapons.xml (README "Relic sets (pair 58)"; after vocations; waits for config.lua
               chaosClientPair >= 58, README "Client pair guard"; nothing is sold; drops: ChaosGearSets.PAIR58)
  templeart    tools/install_temple_art.py       the temple tileset (39 pieces: marble floors, gilded borders and corners, mosaic,
               carpet, blood stains, walls, pillars, statue pedestals, torch; client pair 60, client ids 44511-44549, server ids
               48511-48549, names "temple ...") in items.otb / items.xml for the map editor (README "Temple tileset (pair 60)";
               waits for config.lua chaosClientPair >= 60, README "Client pair guard"; nothing is sold or dropped)
  decorflames  tools/install_decor_flames.py     the four animated decor flames (flame brazier, campfire, candle, cold spirit; O623; client pair 74,
               client ids 44560-44563, server ids 48560-48563) in items.otb / items.xml for the map editor (README "Decor flames
               (pair 74)"; waits for config.lua chaosClientPair >= 74, README "Client pair guard"; nothing is sold or dropped)
  cliffart     tools/install_cliff_art.py        the 42 cliff pieces of our own drawn by code (rock faces and lip pieces, stone and earth;
               O746; client pair 83, client ids 44564-44605, server ids 48564-48605) in items.otb / items.xml for the area planner
               and the map editor (README "Plateaus and cliffs (O744)"; waits for config.lua chaosClientPair >= 83)
  xmasdecor    tools/install_xmas_decor.py       the 658 Christmas decor items of a purchased decoration pack (presents, trees, garlands,
               string lights that twinkle, wreaths, wall pieces, arches; O792; client pair 93, client ids 44606-45263, server ids
               48606-49263) in items.otb / items.xml for the seasonal city layer (data/scripts/chaos/xmas_decor.lua) and the map
               editor (README "Christmas decor (O792)"; waits for config.lua chaosClientPair >= 93)
  ruinedheaven tools/install_ruined_heaven.py     the 115 ruined heaven pieces of the Sky continent drawn by code (sky grounds,
               their border pieces, the void edge, broken pillars, a headless angel, blood, walls; O857; client pair 97, client ids
               45264-45378, server ids 49264-49378) in items.otb / items.xml for the area generator and the map editor (README
               "Ruined heaven (O857)"; waits for config.lua chaosClientPair >= 97)
  libraryrealms tools/install_library_realms.py  the 118 Sky and Hell floors and decoration chosen from the owner's sprite
               library (sky marble, gold, cloud floors, ivory walls, a fountain; lava, its cobble edges, bone, gore, dead trees,
               tombs, pyres; O863; client pair 98, client ids 45379-45496, server ids 49379-49496) in items.otb / items.xml for the
               area generator's themes sky_heaven and hell_pit and the map editor (README "Library realms (O863)"; waits for
               config.lua chaosClientPair >= 98)
  itempacks    tools/install_item_packs.py      the 535 animated item icons of 21 purchased item packs (staffs, swords, bows, axes,
               crossbows, packs, spellbooks, maces, tools, armour, legs, shields, boots, hats, necklaces, rings, helmets, four
               sets; O866; client pair 100, client ids 45497-46031, server ids 49497-50031) in items.otb / items.xml with the
               gear numbers of data/items/item_packs_gear.csv (level, classes, set stats, wands, container sizes; O867) and
               their movements.xml / weapons.xml rows; the animated ones get FLAG_ANIMATION from data/items/item_wire_packs.csv
               (README "Item packs (O866)", "Pack items in loot and uniques (O867)"; waits for config.lua chaosClientPair >= 100)
  librarynature tools/install_library_nature.py  the 204 swamp, water, lava and fire pieces chosen from the owner's sprite
               library (bog, moss, mud, slime and bog water with their edges, black and green water, lily pads, a boardwalk,
               magma and ember crusts, ash, the lava, lava falls, braziers, flames, banners; O880; client pair 103, client ids
               46032-46235, server ids 50032-50235) in items.otb / items.xml for the area generator's themes swamp_bog and
               lava_field and the map editor; the animated ones get FLAG_ANIMATION from data/items/item_wire_nature.csv (README
               "Library nature (O880)"; waits for config.lua chaosClientPair >= 103)
  skykit       tools/install_sky_kit.py          the 131 pieces of a purchased sky island kit recoloured to the ruined heaven
               (grounds, the sky void, three 19 piece edge sets, marble cliffs, props, ruined props and cloud rafts; O885; client
               pair 104, client ids 46232-46386, server ids 50232-50386) in items.otb / items.xml for the area generator's sky
               themes and the map editor; the animated ones get FLAG_ANIMATION from data/items/item_wire_skykit.csv (README "Sky
               island kit (O885)"; waits for config.lua chaosClientPair >= 104)
  cryptkit     tools/install_crypt_kit.py       the 115 crypt kit pieces of our own (grave earth, cobble, flagstones and blood
               floors with their borders, stone and ossuary walls, doors, a reaper statue, sarcophagi, bones, sigils, candles
               that flicker; O886; client pair 105, client ids 46387-46501, server ids 50387-50501) in items.otb / items.xml for
               the crypt hunts of the area generator, the crypt doors and the map editor; the lit ones get FLAG_ANIMATION from
               data/items/item_wire_crypt.csv (README "Crypt kit (O886)"; waits for config.lua chaosClientPair >= 105)
  voidlip      tools/install_void_lip.py        the 72 void lips of the sky floors drawn by code (12 border pieces in the planner's
               order for each of the five ruined heaven floors and the heaven marble; O906; client pair 107, client ids
               46502-46573, server ids 50502-50573) in items.otb / items.xml for the area generator's sky themes at pair 107
               (README "Void lips of the sky floors (O906)"; waits for config.lua chaosClientPair >= 107)
  looticons    tools/install_loot_icons.py      the 196 item icons of the owner's free packs (58 club bases with the sets' numbers
               at their level, loot materials, magic relics, scrolls; O908; client pair 108, client ids 46574-46769, server ids
               50574-50769) in items.otb / items.xml and the club entries of movements.xml / weapons.xml (README "Free packs
               of pair 108 (O908)"; waits for config.lua chaosClientPair >= 108)
  packtiles    tools/install_pack_tiles.py      the 123 pack tiles of the owner's 16 px tile packs (four grounds with their 12
               border pieces each, trees, boulders, crystals, ruins, mushrooms; O910; client pair 110, client ids 46770-46892,
               server ids 50770-50892) in items.otb / items.xml for the map editor brushes (README "Pack tiles of pair 110
               (O910)"; waits for config.lua chaosClientPair >= 110)
  packdecor2   tools/install_pack_decor2.py     the 97 undead and cursed land decorations of the owner's 16 px packs (the bone
               colossus in parts, animated dead trees, gravestones, the giant eye, maw walls, pustule rocks; O911; client pair
               111, client ids 46893-46989, server ids 50893-50989) in items.otb / items.xml, blocking, light and the animation
               flag (README "Undead and cursed decor of pair 111 (O911)"; after packtiles of O910 when that step is there,
               else after looticons; waits for config.lua chaosClientPair >= 111)
  packdecor3   tools/install_pack_decor3.py     the 123 cave, swamp, seabed, winter and desert decorations of client pair 112
               (O912; client ids 47300-47422, server ids 51300-51422; blocking, light, the animation flag) in items.otb /
               items.xml; right after packdecor2 (O911), else packtiles (O910), else looticons (README "Cave, swamp, seabed,
               winter and desert decor of pair 112 (O912)"; waits for config.lua chaosClientPair >= 112)
  looticons2   tools/install_loot_icons2.py     the 576 item icons of client pair 113 (O914; client ids 47423-47998, server
               ids 51423-51998: staffs, sigils, undead and demon loot, bones, crafting materials, gems, armour, potions,
               coins) in items.otb / items.xml, plain pickupable items; right after packdecor3 (O912), else packdecor2, else
               looticons (README "Fire effects and item icons of pair 113 (O914)"; waits for config.lua chaosClientPair >= 113)
  packdecor4   tools/install_pack_decor4.py     the 219 decorations of seven object packs of client pair 114 (O915; client ids
               48200-48418, server ids 52200-52418: flesh horrors, bones and graves, swamp huts and totems, glowing cave
               crystals, chests, cauldrons, chapel pieces; blocking, light, the animation flag) in items.otb / items.xml;
               right after looticons2 (O914), else packdecor3, else looticons (README "Decor of seven object packs of pair
               114 (O915)"; waits for config.lua chaosClientPair >= 114)
  librarywaterfalls tools/install_library_waterfalls.py  the 64 pieces of the six waterfall sets of the owner's sprite library,
               client pair 116 (O942; client ids 48419-48482, server ids 52419-52482: falls that block, lips, foam, rocks,
               pool water) in items.otb / items.xml; right after packdecor4; the animated ones get FLAG_ANIMATION from
               data/items/item_wire_waterfalls.csv (README "Library waterfalls (O942)"; waits for config.lua chaosClientPair >= 116)
  treejewels   tools/install_tree_jewels.py      the twelve tree jewels 60401-60412 (copies of pair 113 gem icons of
               looticons2, no new sprite) in items.otb / items.xml; after librarywaterfalls; a jewel whose icon is
               missing is skipped with a warning and never drops (README "Tree jewels (O949)")
  themeitems   tools/install_theme_items.py      the themed set pieces and grounds of client pair things_custom24 in
               items.otb / items.xml (server ids 36660..36903; no stats, shops or loot; used since
               ChaosThemeArt.PAIR24 is on, 2026-10-13; README "Themed sets, auras and grounds")
  ownerdecor   tools/install_owner_decor.py      the owner's decoration items of client pair 26 (45 plants, the waypoint seal)
               in items.otb / items.xml (server ids 36940..36985; used only once ChaosOwnerArt.PAIR26 is on; README
               "Owner art (pair 26)")
  assetsdecor  tools/install_assets_decor.py     the catacomb kit items of the pair 27 trial (sarcophagi, hatches, portal ring)
               in items.otb / items.xml (server ids 36986..36994; used only once ChaosAssetsArt.PAIR27 is on)
  gearsets     tools/install_gear_sets.py        the seven equipment sets of client pair 28 (448 pieces, server ids
               36995..37442) and three later-tier sets that copy the looks of three of them (192 pieces, server ids
               52000..52191, gear beyond level 1000; plus 3 extra Rimewraith legs, 52192..52194) in items.otb / items.xml, their equip entries in movements.xml and
               weapon entries in weapons.xml (levels, classes, stats; after vocations, whose class names the lists use);
               dropped only once ChaosGearSets.PAIR28 is on (README "Equipment sets (pair 28)", "Gear beyond level 1000")
  pack30items  tools/install_pack30_items.py     the third-party pack art items of client pair 30 (weapons, flasks, corpses,
               grounds, decoration, buildings, animated objects; server ids 37443..39999, overflow 40113..) from
               data/items/pack30_*.csv in items.otb / items.xml (nothing while no manifest exists; used only once
               ChaosPack30Art.PAIR30 is on; README "Pack art (pair 30)")
  pack33items  tools/install_pack33_items.py     the harvest kit items of client pair 33 (514 grounds, borders, walls, props,
               event-mechanic states and the boss corpse; server ids 41093..41607, decay of the timed states) from
               data/items/pack33_kit.csv in items.otb / items.xml (used only once ChaosHarvestArt.PAIR33 is on; README
               "Haunted Harvest")
  harvestevent tools/install_harvest_event.py    the Haunted Harvest's items (hollow candy, sexton's key, ritual candle,
               hollow charm: copies of stock items, server ids 41620..41623) in items.otb / items.xml and Widow Hessa
               in data/npc (README "Haunted Harvest")
  waystoneitems tools/install_waystone_items.py  the Waystone Tier VII-XXV items (copies of the base tablets' nodes, server ids
               41951..41969, monster level 1700-3500; O666 added XVI-XXV) in items.otb / items.xml (README "Waystone tiers")
  cursedchest  tools/install_cursed_chest.py     the Cursed Chest's looks (copies of the Sealed Coffer chest's node with client ids
               38642..38644, server ids 32281..32283; a chest rolls only 32281, one tile since pair 53, the others are legacy) in
               items.otb / items.xml (README "Cursed Chest")
  rewardchest  tools/install_reward_chest.py    the Reward Chest's own looks (copies of the stock reward chest 21584's node: client id
               38758 / server id 32311, one tile, the look every reward chest wears since pair 53; client id 38657 / server id 32310,
               the retired 2 x 2 look of pair 45; server id 32312 "sealed coffer", client id 38657 again, the rift's Sealed Coffer, O315)
               in items.otb / items.xml (README "Reward chests"; before rewardchests)
  decor48items tools/install_decor48_items.py    the 352 ice, swamp, lava and cave decoration items of client pair 48 (props of a
               donor pair, "source B") in items.otb / items.xml (server ids 42759..43110 = client id + 4000, from
               data/items/decor48_items.csv; used by the map studio kits and map makers; README "Decoration of pair 48")
  decor49items tools/install_decor49_items.py    the 87 celestial and cursed decoration items of client pair 49 (marble, crystals,
               clouds, rune circles; dead trees, graves, bones, altars, pumpkins) in items.otb / items.xml (server ids
               43111..43197 = client id + 4000, from data/items/decor49_items.csv; README "Decoration of pair 49")
  pair50items  tools/install_pair50_items.py     the 5198 ground, wall, stairs, decoration and corpse items of client pair 50 (two
               purchased sprite sources, "source G" and "source F") in items.otb / items.xml, with the floor changes of the stairs
               and holes (server ids 43198..48395 = client id + 4000, from data/items/pair50_items.csv; the ladders get their
               use from data/scripts/chaos/pair50_items.lua; README "Pair 50 items"; install only with a client on pair 50)
  world        tools/install_world.py           a world of tools/world_gen.py in place of the base map (new map plan phase 1, README
               "Installing a generated world (new map phase 1)"): runs only with --world DIR (or the environment variable
               CHAOS_WORLD_DIR); without one the base map stays and the step says so (--only world without one fails).
               The map, spawn and house files, the manifest and the world's NPC and quest files into data/, config.lua
               mapName, the marker data/world/chaos_world.json, replaced files to SERVER_DIR/world-backups/; refused when
               the map tile audit, the house audit, the map's own structure or an instance grid says no. After the item
               steps (the audits read the server's items.otb). While the map is a generated world (the marker names
               config.lua's mapName, or this run installs one) the steps of OLD_MAP_STEPS, which patch base map
               positions, are skipped with a WARNING each, and lategame writes the experience stages only
  gems         tools/install_gems.py             the gems and the Orb of Sockets in items.otb / items.xml, the orb's own look of
               pair 38, client 38641 (README "Gems and sockets")
  salvage      tools/install_salvage.py          the salvage Rune Shard in items.otb / items.xml (README "Salvage")
  omens        tools/install_omens.py            the Omen Fragment and Omen Key in items.otb / items.xml (README "Rifts", Omens)
  ascended     tools/install_ascended.py         the Ascended Shards, Sigil and Relic in items.otb / items.xml (README "Ascended
               Omens and the Cinderheart")
  factions     tools/install_factions.py         the faction tokens in items.otb / items.xml and the four faction NPCs in data/npc
               (README "Factions")
  pouches      tools/install_pouches.py          the five store pouches (Loot Bag, Orbs, Rift Key, Gem, Rune Bag) in items.otb / items.xml and their move hook in Player:onMoveItem
               (README "Store pouches")
  storefood    tools/install_store_food.py       the Everfull Ration (the store's infinite food) in items.otb / items.xml
               (README "Store pouches and the Everfull Ration")
  depot        tools/patch_base_depot.py         the retired depot: the old depot boxes pickupable in items.otb and named "depot tab n"
               in items.xml, the locker hook (the depot moves into the stash) and the move hook in Player:onMoveItem
               (README "Depot (retired)")
  starterbackpack tools/patch_starter_backpack.py  starter backpack (newplayer_config.lua common.backpackId, 1988) gets
               containerSize = backpackSlots (50) in items.xml
  charms       tools/install_charms.py           the charms and the charm shard in items.otb / items.xml (README "Charms")
  craftlayer   tools/install_craftlayer.py       the essences and socket runes of the Recipe Cube in items.otb / items.xml
               (README "Deterministic crafting (O870)")
  trophies     tools/install_trophies.py         the boss trophy items 60301-60342 (stock looks of the hideout trophies) in
               items.otb / items.xml (README "Boss trophies (O932)")
  professions  tools/install_professions.py      the profession materials and gathering nodes in items.otb / items.xml, the
               Material Broker in data/npc and the hooks in the stock pick / sickle / skinning / fishing scripts
               (README "Professions")
  gamble       tools/install_gamble.py           the Gambler NPC in data/npc (README "The Gambler")
  candlemarks  tools/install_candlemarks.py      Osric the Chandler (the Candlemark shop NPC) in data/npc (README "Candlemarks")
  idlekick     tools/patch_base_idle_kick.py     config.lua kickIdlePlayerAfterMinutes = 1440: idle characters stay online and earn
               Candlemarks (the stock 15 kicks them after 16 minutes; README "Candlemarks")
  baserain     tools/patch_base_rain.py          config.lua weatherRain = false: the base weather's rain (an effect per player every 100 ms) is
               off; the Chaos weather (weather.lua, client game_chaosweather) replaces it (README "Weather on the client (O208)")
  baseraids    tools/patch_base_raids.py         the Thais orc raid's three single spawns name monsters that do not exist ("Cant create
               monster Orc Armor"): they name the Orc Leader (README "Base raid fixes"; after monsternames)
  loginoutfit  tools/patch_base_login_outfit.py  creaturescripts/scripts/login.lua: no outfit window at a character's first login; it comes
               later, once, as an introduction (intros.lua; README "Quiet first login (O761)")
  loginlook    tools/patch_base_login_look.py    creaturescripts/scripts/login.lua: the look stored at a logout comes back only when the saved
               look cannot be worn (a ship look); a death left an older session's look there (README "The chosen look survives a relog (O822)")
  premiumxp    tools/patch_premium_xp.py         events/scripts/player.lua: the stock premium x1.5 experience on green stamina is off, the low
               stamina x0.5 stays; free to play, no experience sold (README "Free to play store (O868)")
  widespellids tools/patch_wide_spell_ids.py     config.lua chaosWideSpellIds = false when the key is missing (the owner's value is kept): 16-bit spell
               ids on the wire for a client that asks, engine src-patch 0079 (README "Wide spell ids")
  shopprices   tools/patch_shop_prices.py        modules.lua ShopModule.requestTrade: the trade window gets 0, not -1 (sent as 4294967295), for "not sold" /
               "not bought": no buy or sell click on an item the NPC does not trade (README "NPC trade windows")
  castport     tools/patch_cast_port.py          config.lua castPort = 7179: the live cast for the admin app on 127.0.0.1 only
               (engine src-patch 0064, chaos-ctl.sh cast; README "Live spectator")
  occupiedprices tools/patch_occupied_prices.py  modules.lua ShopModule: an NPC in an occupied town charges 1.25x and pays 0.75x
               (ChaosInvasion.npcPrice; invasion_config.lua occupation; README "Invasions and world events")
  servicenpcs  tools/install_service_npcs.py    the five service NPCs (stash keeper, pocket boss NPC, banker, house broker, services
               clerk) and their shared dialogue in data/npc (README "Service NPCs")
  pinnacle     tools/install_pinnacle.py         the Keeper of the Pinnacle NPC (opens the arenas of the four Ascended pinnacle bosses) in
               data/npc (README "Pinnacle bosses (O667)"; the bosses' monsters come with the `monsters` step)
  apothecary   tools/install_apothecary.py      Veyra the Apothecary, the hub's supplies seller (potions, runes, rope, shovel,
               torch, backpack), in data/npc (README "The Apothecary"; before runes, potions and itemprices)
  conquest     tools/install_conquest.py         the Conquest vendor NPC in data/npc (README "Conquest Tokens, the Conquest
               vendor and bad-luck protection")
  supports     tools/install_supports.py         the spell support runes in items.otb / items.xml and the spell-library hook (scripts/chaos/SUPPORTS.md)
  monsters     tools/register_monsters.py        every folder under data/monster/monsters/chaos (world bosses, goblin, ...)
  monsterrecolour tools/install_monster_recolour.py  35 hunt monsters wear a hue shifted copy of their outfit (client pair 69, outfits
               3371-3405, data/monster/monster_recolour_looks.csv): their installed files and the installed bounty pool get the new
               look; waits for config.lua chaosClientPair >= 69, README "Client pair guard" and "Monster recolours (O531)"; after
               monsters (and the file copy), nothing else is touched
  debuffs      tools/patch_debuff_durations.py   monster debuffs (slow, outfit, drunk, strength) last at most 10 s
  corpses      tools/patch_corpse_decay.py       every corpse (all its decay stages) stays at most 5 min (items.xml durations)
  lootbag      tools/patch_monster_corpses.py    item 6068 becomes the loot bag every monster leaves instead of its body: name, slots,
               lasts seconds then nothing (items.xml), and the items.otb node of 6068 draws client item 19202, a plain leather
               pouch, instead of the stock dark horned lump (O565; one client id attribute, items.otb.bak keeps the original; the
               rule is engine src-patch 0089 and scripts/chaos/corpse_bag.lua, an EMPTY bag goes in `emptySeconds` through
               scripts/chaos/corpse_empty.lua, the numbers scripts/chaos/corpse_config.lua; README "Loot bag instead of corpses";
               after corpses); also turns the stock skinning script (obsidian knife) off, the professions' Flaying hook in it
               still runs
  spawns       tools/patch_base_spawns.py        spawn density and respawn of the loaded map's spawn file from
               tools/spawn_tuning.json: dead monster lines of monsters.xml, glitched spawntimes, the 300-600 band's
               respawn, entries on blocking tiles moved, spawns added in thin areas (README "Spawn density and
               respawn"; after monsters, which it reads)
  spawnfields  tools/patch_spawn_fields.py       the burning fire fields under nine base spawn entries in fire lairs become
               the small fire without damage, on the map: no monster is immune to fire since C7, so the start could not
               place them ("Couldn't spawn monster", README "Spawns on fire fields"; with --dry-run it reads the real
               map and writes nothing)
  worldscripts tools/patch_world_base_scripts.py  on a generated world: the base global events whose scripts name base map
               positions (yasir.lua, the Wrath of the Emperor spy holes, ...) and the base raids that spawn at base
               map positions (raids.xml, O1059) commented out with a marker, and
               patch_base_spawns.py --registry-only (monsters.xml dead wrong-case lines); on the base map the events come
               back (O988, README "Base scripts on a generated world (O988)")
  tileguards   tools/patch_base_tile_guards.py   the base global events griffinclawFlower.lua, yasir.lua and spyHoles.lua skip
               a missing tile (Tile(pos) nil on a generated world: "attempt to index a nil value" in the server log); on
               the base map they work as before (README "Whole-world walk fixes (O988)"; after worldscripts)
  spells       tools/retire_cure_spells.py       the stock cure (status cleansing) spells, Hawkeye, Bulwark,
                                                 Windrunner and the three light spells go; their ids are free
                                                 (C6, 2026-10-20; the light spells 2026-10-28)
               tools/patch_spell_cap.py          the 15-spell cap: classes leave the stock spells they no longer
                                                 have, stock spells no class keeps are retired (docs/CLASSES.md
                                                 "Spell cap", 2026-10-20)
                                                 Both keep a spell a monster names (base or Chaos monster, e.g. "arc
                                                 bolt", "dread") in a monster-only form instead (tools/monster_spells.py:
                                                 "###chaos" words, needlearn, no vocation, no spellid) and bring back
                                                 such a spell an earlier run commented out (README "Monster spells")
               tools/patch_spell_ids.py          base spells with a spellid over 255 (or used twice) get their own id
                                                 below 256 (README "Spell ids below 256"); before register_spells.py,
                                                 so the O982 ids 256-444 meet no stock id (O1000)
               tools/register_spells.py          the Chaos spells (README "Install" 3)
               CLASS HOOK: every tools/install_class_*.py (sorted), called as `install_class_X.py DATA_DIR [--dry-run]`;
               the class lines (Necromancer / Monk / Templar) put their own spell or data installers there
               tools/rename_spells.py --sql      Chaos names of the stock spells and runes (+ the player_spells UPDATEs)
               tools/patch_spell_timings.py      cooldowns, group cooldowns, levels and mana of base attack spells from
                                                 data/spells/spell_timings.csv (no attack group lock over 2 s; spells
                                                 README "Rotations", "Level 8 spells", "Mana runway")
               tools/patch_aoe_damage.py         area damage of the base attack spells = the single-target hit of their
                                                 tier (Glacier Fan, Cinder Fan, Rime Breath, Searing Gust, Earthrend,
                                                 Sanctum Burst, Radiant Shard; spells README "Area damage is uniform")
               tools/patch_mystic_stock_fx.py    Mystic line effects in the base Bewitching Hex and Arcane Ripple
                                                 scripts (spells/README_FX.md "Mystic line effects")
               tools/patch_stock_spell_inputs.py the flat base spells Kindling Spark and Bewitching Hex read the level
                                                 and the magic level (the old number for a typical caster at the level
                                                 the spell is learned; spells README "Spell scaling (O468)")
               tools/patch_free_spells.py        every spell and rune free: no premium flag in spells.xml or the
                                                 revscripts, no premium test in the NPC spell teachers (README
                                                 "Free spells")
               tools/monster_spells.py           every monster spell name is a spell of spells.xml or a built-in
                                                 (a warning per unknown name; README "Monster spells")
  archery      tools/patch_base_archery.py       bows and crossbows fire without ammunition (attack, hit chance and missile of
               their band), quivers become off-hand equipment (items.xml, items.otb, movements.xml; engine src-patch
               0023), the base slot tables know the second ring slot (moot since 0058), the might rings are marked, the base
               rarity script keeps both rings of a ring slot swap and clears a hand the base two-handed swap emptied,
               the base two-handed swap keeps a quiver, arrows and bolts leave
               loot, shops and quest rewards, the conjure spells go (README "Infinite arrows and quivers"; after
               vocations, which still reads the launchers' ammo type, and after spells)
  throwables   tools/patch_base_throwables.py    the stackable throwing weapons (spear, throwing star, royal spear, ...;
               data/lib/chaos_throwables.lua) leave monster loot, NPC shops and script rewards (README "Throwing weapons";
               after archery, whose functions it uses)
  weapongrowth tools/patch_stock_weapon_growth.py  the stock weapons grow with the level (O472, README "Weapon growth (O472)"): attack
               and element damage of a sword, axe, club, bow or crossbow, min and max of a wand or rod, of a level above 100,
               times the weapon growth a(level) (items.xml, weapons.xml; the numbers before are kept in a comment, so a second
               run changes nothing and survey_base_weapons.py still reads the stock snapshot; after archery, whose launcher
               attack it grows; O673: a sword, axe or club keeps its total and has at most 35% of it as element damage, the
               rest is the physical attack a weapon spell reads, tools/stock_weapon_physical.py, README "Physical attack of
               the melee weapons (O673)")
  uniqueequip  tools/install_unique_equip.py     the uniques with an equip rule of their own (chaos_items.xml equipLevel /
               equipLines: the second round's archetype uniques) get it: their base items' Equip entries in
               movements.xml check the looser rule and a movement script holds each copy to its own (unique or
               stock; README "Unique equip rules"; after vocations and archery)
  itemnames    tools/patch_base_item_names.py    Chaos names of the base items with names of another world, by id
               (data/items/base_item_names.csv): items.xml, the monsters' loot by old name becomes loot by
               id, other mentions in the base data renamed (README "Base item names"; after archery)
  starinlay    tools/patch_star_inlay.py         the base star stones (Star Inlay Stone, Common .. Legendary stones, Star Extractor):
               the stone keeps the rolled Chaos text of the piece, a worn piece is refused, the extractor removes
               the "Refined by" line, the descriptions in items.xml name the five sets (README "Star inlay stones";
               after itemnames)
  basemonsters tools/patch_base_monsters.py      load warnings of the base monsters: speed spells below -1000 clamped, loot
               names with their article by item id, unknown races mapped, fire and physical immunity -> 30% resistance
               (README "Base server start warnings"; after itemnames)
  monsterresists tools/patch_monster_resists.py  the resistance data of the monsters: a normal monster's element percents at most 40,
               a boss's at most 75, an immunity to a damage type becomes that number, the flat 30 on seven types is thinned to
               three (chosen by a hash of the name), weaknesses stay (README "Monster defence (O462)"; after basemonsters)
  monsterflat  tools/patch_monster_flat_defence.py  the flat armour and defence of the monster files, which the engine takes off a weapon
               hit before any Lua: the XML armor and defense (Lua monster.defenses) of a monster of level L are lowered to the cap of L, the
               largest value whose mean bite of both together is at most 10% of the median auto attack roll of the level (a boss 20%; a
               value under the cap is never raised); config monster_defence_config.lua flatShare / flatRollCurve, bounty_pool.lua for the
               level (README "Flat armour, weapon spells and the Monk's fist (O505)"; after monsterresists, and so after files)
  baselooks    tools/patch_base_looks.py         pair 30 sheet looks and pair 33 kit looks on matching base monsters (rows of family
               "base" of client/tools/sprites/monster_looks/picks.csv; README "Pack 30 monsters in the hunts")
  monsterdonorlooks tools/install_monster_donor_looks.py  28 hunt monsters wear a polished creature outfit of the donor client (client pair
               70, outfits 3406-3433, data/monster/monster_donor_looks.csv): their installed files (ours and the base server's, XML and Lua)
               and the installed bounty pool get the new look; waits for config.lua chaosClientPair >= 70, README "Client pair guard" and
               "Donor monster looks (O538)"; after baselooks
  monsterwstlooks tools/install_monster_wst_looks.py  79 hunt monsters wear a creature outfit made from the purchased packs (client pair 71,
               outfits 3434-3510, data/monster/monster_wst_looks.csv); two of them (Bonepicker, Wan Sentry) leave their donor look for it; the
               installed files and the installed bounty pool get the new look; waits for config.lua chaosClientPair >= 71, README "Client
               pair guard" and "Purchased monster looks (O540)"; after monsterdonorlooks
  funlooks     tools/install_fun_looks.py        the Dusk Moth pet wears its new moth outfit 3523 in place of the stock look 213 (client pair 72, O566;
               the installed monster file; the fun costumes' outfits.xml lines come with the `outfits` step, the round Rune Seal with `auras`);
               waits for config.lua chaosClientPair >= 72, README "Client pair guard" and "Fun costumes (O566)"; after monsterwstlooks
  monstercreaturelooks tools/install_monster_creature_looks.py  three bosses (the Rotmother, Vhoss the Hexmaw, Talath) wear a 4x4 or 5x5
               creature outfit made from three creature packs, Ascended Talath wears Talath's (O608, after O605; O1029; client pair 73, outfits 3527-3529, data/monster/
               monster_creature_looks.csv); the installed files get the new look (and a row of the installed bounty pool, were a
               hunt monster on the map); waits for config.lua chaosClientPair >= 73, README "Client pair guard" and "Creature pack
               looks (O608)"; after funlooks
  monsterswaplooks tools/install_monster_swap_looks.py  24 monsters (the donor B first set 1530-1550 and the two of the third donor set with
               no outline) wear a better look already in the pair (O619, after the O610 look audit; outfits of pair 50, data/monster/
               monster_o619_looks.csv); the installed files, the installed bounty pool and the quest and trial tables that name an old look
               get the new one; waits for config.lua chaosClientPair >= 73, README "Client pair guard" and "Look swaps (O619)"; after
               monstercreaturelooks
  monstermalgrathlook tools/install_monster_malgrath_look.py  Malgrath, the Drowned Crown (O637, an arena boss in its own lair) and Ascended Malgrath (O1029) wear the 7x7 outfit
               3530 in place of the stock look its repository file keeps (client pair 74, data/monster/monster_malgrath_looks.csv); the
               installed monster files get the new look; waits for config.lua chaosClientPair >= 74, README "Client pair guard" and
               "Malgrath, the Drowned Crown (O637)"; after monsterswaplooks
  monsterpixellablooks tools/install_monster_pixellab_looks.py  24 hunt monsters (Lesser Fire Devil, Novice of the Cult, Hunter, ... Thornhex
               Crone) wear the original monsters made with PixelLab (O640; client pair 74, outfits 3531-3554, data/monster/
               monster_pixellab_looks.csv); the installed files and the installed bounty pool get the new look; waits for config.lua
               chaosClientPair >= 74, README "Client pair guard" and "PixelLab monsters (O640)"; after monstermalgrathlook
  monsterdrivelooks tools/install_monster_drive_looks.py  28 hunt monsters (Paladin's Apparition, ... Saltkin Pincher, Dawn Strayer, ...
               Infernal Phantom) wear the outfits of our PixelLab redraws and two character packs (O726, O729; client pair 81, outfits
               3561-3588, data/monster/
               monster_drive_looks.csv); the installed files and the installed bounty pool get the new look; waits for config.lua
               chaosClientPair >= 81, README "Client pair guard" and "Drive characters as hunt monsters (O726)"; after monsterpixellablooks
  monsterrelooklooks tools/install_monster_relook_looks.py  Banshee, Werelion and Leaf Golem wear our PixelLab outfits 3744-3746, White
               Lion the stock look 1041, Hellhound the stock look 3280 (O768; client pair 86, data/monster/monster_relook_looks.csv);
               the installed files and the installed bounty pool get the new look; waits for config.lua chaosClientPair >= 86, README
               "Client pair guard" and "Monster looks that match the name (O768)"; after monsterdrivelooks
  gnometeleports tools/patch_gnome_teleports.py  the gnome city and warzone teleports of the base server open to every character
  annihilatorsolo tools/patch_annihilator_solo.py  the Annihilator lever lets one to four players in (demons scale with the team)
  astrodoor    tools/patch_astro_door.py           the Astro tower door (action id 13690) lets everybody through; its hall is a hunt spawn
  huntroofs    tools/patch_hunt_roofs.py           the roofs of the Bone Slicer / Bone Warrior hunt next to the Astro tower (floors 5 and 6,
               x 31575-31607, y 32996-33029) become the clean rusty tin roof of the pair 33 kit (items 41477-41487, install step
               pack33items; one tile down and right of the old pieces, the red tile fill stays as the cover): the 2x2 wooden
               frames, stone ledge spikes and oriel windows go (README "Hunt roofs"; after astrodoor; with --dry-run it reads
               the real map and writes nothing)
  absorbceiling tools/patch_absorb_ceiling.py    the base absorb event limits the summed absorb storages to 75 percent per
               type (README "Absorb ceiling"; matches engine patch 0049)
  absorbplayer tools/patch_base_absorb_player.py the base absorb event returns a player's hit unchanged while the player defence layer
               is on: the layer applies the same storages first (README "Player defence (O464)"; after absorbceiling)
  armourlayer  tools/patch_base_armor_percent.py config.lua armorPercentMax = 0: the engine's armour share of a player is off, the player
               defence layer works the armour out by hit size (README "Player defence (O464)")
  cheststorage tools/patch_base_chest_storage.py base quest chest uid 37121 (also a ship's storage) keeps its looted mark in
               storage 7101090 (README "Quest audit fixes (O1038)")
  openpotions  tools/patch_open_potions.py       every class drinks every health, mana and spirit potion: the vocation lists
               of the base potions.lua and the class words of the Look texts go, the level gates stay (README "Open
               potions"; after the vocations step)
  badges       tools/patch_badges.py             the badge slot (engine 0058, client 0113): the badges get slot type "badge";
               the deck, ship, belt and gloves slots are retired: Player:onMoveItem refuses them, a carried deck
               holds the cards (using a card carried anywhere puts it in a deck and turns it on: README "Cards and decks"), a
               carried ship sails, the items.xml descriptions say so (a card: where it goes);
               the boss loot's Fury catalyst [3] typo is fixed; the death loss takes the badge slot; the armorsmith no
               longer crafts belts and gloves; the 16 legendary card checks ask ChaosCards.holds (the weapon decides, not
               four lists of stock item ids) (README "Badge slot", "Cards and decks"; after itemnames)
  prizes       tools/patch_prizes.py             the base scripts give prizes into the backpack, else the Purse, else
               the ground, never an inventory slot: the roulettes (no retired item in their pools, nil guards), the
               task rewards, the crafting script, the ship NPC (README "Prizes into the backpack"; after badges and
               basecrafting)
  roulette     tools/patch_roulette.py           the prize pools of the five roulettes from chaos/boss_roulette_config.lua and
               chaos/roulette_{exercise,premium,crystal}_config.lua (matched by the script's actionId): crafting orbs,
               sockets, gold scaled to the level, a unique chest, and each one's theme (badges and two cards; exercise
               chests of the winner's class; at most a fifth of cosmetics; the Tower Defense units); no deck, ship, boat,
               retired chest or fixed Moist gear; the crystal scripts are named the Crystal Roulette; a spin is worth its
               token (README "Boss Roulette", "Roulette prizes against token drops"; after prizes)
  jewelry      tools/patch_base_jewelry.py       rings and necklaces are permanent equipment: the worn id's stats on the
               unworn id, no transformation, duration or charges (items.xml), a DeEquip entry for each such ring
               (movements.xml); the consumables of data/lib/chaos_jewelry.lua stay as they are; the 29 loot bases
               show their own looks of pair 35, client 38612-38640 (items.otb; run the tool by hand with
               --stock-looks for a client on pair 34); three uniques get own bases 41640-41642 (items.otb,
               items.xml, movements.xml) (README "Rings and necklaces as gear"; after archery, badges and prizes)
  migrations   tools/patch_base_migrations.py    the engine's database migrations add a column or change a table only
               when it is not there yet (a fresh database from schema.sql already has them; README "Base server
               start warnings")
  towns        tools/patch_base_towns.py         Chaos names of the map's towns by town id (tools/base_towns.csv), in the
               towns node of the .otbm; <map>.otbm.bak keeps the original (README "Town names")
  npcnames     tools/patch_base_npc_names.py     Chaos names of the base NPCs (data/npc/base_npc_names.csv, keyed by the
               sha256 of the old name): the NPC files and their shown names, the NPC spawn entries, Game.createNpc
               names (README "Base NPC names"; after towns, monsternames and itemnames)
  tasknpc      tools/patch_task_npc.py           the task NPC (Mermod) takes a bare task name or "normal / daily <name>"
                                                 in any case; task kills count by type name, any case, and each party
                                                 member counts their own task (README "Task NPC names")
  runes        tools/install_rune_supply.py      no conjuring: the conjure spells of spells.xml commented out (runes, blank
               rune, food, enchanted spear and staff), every NPC sells each rune at the price of
               data/lib/chaos_rune_supply.lua, the vendors (Raloth, Isora) sell every rune, the rune recipe loader in the
               general crafting file (README "Rune supply"; after npcnames)
  potions      tools/install_potions.py          no empty potion flasks (the base potion scripts, NPC sales, deposit texts),
               the Everfull health and mana potions in items.otb / items.xml, sold by every potion seller through the
               ShopModule hook (README "Potions"; after runes, before itemprices)
  pickups      tools/install_pickups.py          the health globe, mana globe and ember (ground pickups) in items.otb / items.xml,
               never pickupable or moveable (README "Ground pickups and globes"); skipped with a warning while config.lua
               chaosClientPair is below 55 or missing (README "Client pair guard")
  itemprices   tools/install_item_prices.py      the item price table (data/lib/chaos_item_prices_data.lua): the Loot Buyer NPC
               in data/npc, every NPC's sell price of a priced item set to the table, NPC buy prices below twice the
               sell price raised, then every ask raised to the most any NPC pays for that item (no gold loop, O821;
               README "Item prices"; after packitems, fistweapons and runes, which write shop entries too)
  worldtexts   tools/patch_base_texts.py         the old world's names in NPC dialogue and keywords, travel, the quest log,
               raids, achievements, item descriptions, script messages and the map's signs and books
               (data/npc/base_world_names.csv + the NPC and monster lists; README "Base world texts"; after npcnames)
  npccurrency  tools/patch_npc_currency.py       the NPCs that trade for something other than gold (the azure NPC, the town
               coin NPCs, the sweets and token NPCs) announce their currency to the trade window on opcode 113, the
               azure NPC names our classes and where the coins drop, ServerOpcodes move off the monster bar's 125
               (README "NPC currencies"; after worldtexts)
  npclooks     tools/install_npc_looks.py        new looks of the base NPCs (O1035, owner 2026-12-16 "Pode trocar os looks dos NPCs"): the
               look line of each NPC file named in data/npc/npc_looks.csv becomes a player outfit that moves while it stands,
               in colours of its own in its town; no NPC on a hunt monster's look, an item or a hard-leaning stock look; a file
               on another look is listed and left (README "NPC looks (O1035)"; after npcnames, which gives the names it reads)
  waypoints    tools/patch_base_waypoints.py     the owner's request of 2026-11-03 (README "Waypoints for everyone (O386)"): the base
               waypoint script (scripts/customs/waypoints/waypoint.lua) asks data/scripts/chaos/waypoints_core.lua which
               waypoints are open; waypoints_config.lua unlockAll = true opens every one for every character (after
               worldtexts, which renames the script's town names)
  servername   tools/patch_base_server_name.py   the base server's own name in whole strings of its data: the welcome text
               over the first temple, the web login service's console banner, config.lua's serverName while it is
               the base value (tools/base_server_texts.csv, keyed by the sha256 of the old string; README "Server
               name"; after worldtexts)
  houses       tools/patch_base_houses.py        Chaos street names of the houses by house id (tools/base_house_names.csv)
               in the map's house file (README "Base houses")
  rewardchests tools/patch_reward_chests.py     the quest chests already on the map become the reward chest of rift_config.lua
               (32311): the planned areas' (chest 1740 or 21584 with an action id of 47960-47999) so the contentareas step
               sees its placed areas unchanged; the base server's own quest chests and quest boxes (the base quest system's
               action ids and quest unique ids); every placed 32310 moves to 32311, README "Reward chests"; right before
               contentareas)
  contentareas tools/install_content_areas.py   the planned content hunts (tools/areaplan/plans/, the imported ones too: tools/area_import.py, O335) into the map at their
               origins, their spawns and chest scripts; the teleport room of Cinderhold grows by copies of its alcove
               modules on floor 6, the display monsters beside each new teleport go into the spawn file, and
               data/lib/chaos_hunt_places.lua tells hunt_teleports.lua where each teleport leads (README "Hunt
               teleports"); with tools/hall_hunts.csv the hall is ordered by level (z 7 levels 1-500, z 6 500-1000, z 5
               1000+), the base quests move to their own hall with their rewards, the daily/weekly reward chests of the
               plaza go and the low-level hunts are added, the ways back from the hunts and quests follow their
               teleports and the ground floor's wings get ground under every tile (README "Hall order"; re-run over
               an earlier hall it repairs that one: rewards left in the old alcoves, lost quest teleports, holes, stray
               teleports left on the quest hall's carpet);
               also the fixed areas of tools/areaplan/chronicle/ (the Ashen Chronicle's two chapter
               areas, the Capital Memorial's plaza) and tools/areaplan/rooms/ (the Idle Hall, README "Idle Hall") and, only while
               ChaosHarvestArt.PAIR33 is on, tools/areaplan/events/ (the Haunted Harvest's two areas) at
               their origins, without a teleport (their runtime portals are in the capital; after houses, before poi, which then sees the new spawns; with --dry-run it reads the
               real map and writes nothing)
  apexhunts    tools/install_apex_hunts.py       the ten hunt monsters of levels 2100-2500 (O763; client pair 84, outfits 3734-3743) take packs of the
               lower monsters of the six O759 hall hunts by data/monster/apex_hunt_swaps.csv (the plans' spawn blocks, names only) and
               get their rows and spawn counts in the installed bounty pool; waits for config.lua chaosClientPair >= 84, README
               "Client pair guard" and "Hunt monsters above level 2000 (O763)"; right after contentareas
  ownermonsters tools/install_owner_monsters.py   the owner's own hunt monsters (O841: the Ghoul Shaman, client pair 94, outfit 3747) take
               the packs of data/monster/owner_hunt_swaps.csv (the Rimeshroud Revenant's in Hushbone Barrows; the plans' spawn blocks,
               names only), wear their outfit and get their rows and spawn counts in the installed bounty pool; waits for config.lua
               chaosClientPair >= 94, README "Client pair guard" and "Ghoul Shaman (O841)"; right after apexhunts
  obliquemonsters tools/install_monster_oblique_looks.py  eleven monsters (Fury, Elite Ice Witch, ... Plague Warbringer and the world bosses
               Kaelgor and Nyxareth) wear their outfits drawn at the game's angle (O847; client pair 96, outfits 3748-3758, data/monster/
               monster_oblique_looks.csv) over every earlier look (recolour, look swap, the owner's 3747); the installed files and the
               installed bounty pool get the new look; waits for config.lua chaosClientPair >= 96, README "Client pair guard" and
               "Oblique monster looks (O847)"; right after ownermonsters
  realmwarbosses tools/install_monster_realmwar_looks.py  the Fallen Seraph, the Lord of the Pit and the Chaos Angel on outfits 3759-3761 (O864), only at chaosClientPair >= 99
  packmonsters tools/install_pack_monsters.py    the pack hunt monsters (O909: the Riftshard Golem and the Hollowgaze Horror, client pair 109,
               outfits 3762-3763) take the packs of data/monster/pack_hunt_swaps.csv (the Siege Behemoth's in Dreadcoffer Vaults, the
               Ironmask Warbreaker's in Worldscar Abyss; the plans' spawn blocks, names only), wear their outfits and get their rows and
               spawn counts in the installed bounty pool; waits for config.lua chaosClientPair >= 109, README "Client pair guard" and
               "Pack monsters (O909)"; right after realmwarbosses
  bananamonsters tools/install_banana_monsters.py  the O948 hunt monsters (the Crimson Lich and the Stormguard, client pair 118,
               outfits 3764-3765) take the packs of data/monster/banana_hunt_swaps.csv (the Acid Hydra's in Shroudhallow Tomb, the Wan
               Sentry's in Vespergloom Halls; the plans' spawn blocks, names only), wear their outfits and get their rows and spawn
               counts in the installed bounty pool; waits for config.lua chaosClientPair >= 118, README "Client pair guard" and
               "Crimson Lich and Stormguard (O948)"; right after packmonsters
  campaignbossart tools/install_campaign_boss_art.py  the seven act bosses of the campaign (O966) wear their own outfits 3766-3772
               (client pair 120, data/monster/monster_campaign_looks.csv) over their stand-in boss looks; only the files of the act
               bosses' names move; waits for config.lua chaosClientPair >= 120, README "Client pair guard" and "Act bosses of the
               campaign (O966)"; right after bananamonsters
  monsterdonor2looks tools/install_monster_donor2_looks.py  seventeen hunt monsters (O1062) wear the recoloured outfits 3779-3795
               of a second donated client (data/monster/monster_donor2_looks.csv) over their old looks; waits for config.lua
               chaosClientPair >= 122, README "Client pair guard" and "Donor monsters of pair 122 (O1062)"; right after campaignbossart
  importrooms  tools/install_import_rooms.py     the imported rooms of tools/areaplan/import_rooms/ (O791: cuts of a donated map, tools/area_import.py
               room mode) into the map at their origins, byte for byte through the map write guard, and their boss spawn
               blocks (tagged chaosroom) into the spawn file; todo / done / update, a room partly on the map is refused
               (README "Imported rooms (O791)"; after apexhunts, before mapfixes; with --dry-run it reads the real map and
               writes nothing)
  realmfrontier tools/install_realm_frontier.py  the 9 Realm War Frontier zones (O864, tools/areaplan/realm_frontier/: each zone in a sky and
               a hell version of one layout) into the map, the version of the zone owner state (data/chaos_realmwar_frontier.json),
               through the map write guard, their spawn blocks tagged chaosfrontier. SKIPPED unless asked by --only
               realmfrontier; the tool then also needs realmwar_config.lua enabled = true and chaosClientPair >= 98 (right
               after importrooms; with --dry-run it reads the real map and writes nothing; the weekly swap is
               install_realm_frontier.py DATA_DIR --swap --write)
  realmwar     tools/install_realmwar.py        the Herald of the Frontier NPC files of the Realm War (O864); inert while realmwar_config.lua says enabled = false
  ashrite      tools/install_ashrite.py         Vesk the Ash Tinker, the pedlar NPC files of the Ashen Rite (O922); inert while ashrite_config.lua says enabled = false
  carnaval     tools/install_carnaval.py        King Momo and the Ember Reveler, the NPC files of the Ember Carnival (O923); placed only while the carnival is open
  easter       tools/install_easter.py          Ovidia the Egg Keeper, the exchange NPC files of Ember Easter (O924); placed only while the Easter window is open
  aniversario  tools/install_aniversario.py     Celebrant Ilwen, the NPC files of the Cinders Anniversary (O925); placed only while the anniversary week is open
  wanderingpaths tools/install_wandering_paths.py the Pathwarden, the guide NPC files of the Wandering Paths (O964); placed at startup (the campaign world's spot, else Cinderhold's hub)
  mapfixes     tools/patch_map_fixes.py          the owner's map report of 2026-10-21 (README "Map fixes"): the broken
               teleports of tools/teleport_fixes.csv get their destination or go, the black void round the teleport
               hall becomes deep water with its shore borders and ground under its walls, and the portal gallery at
               Cinderhold's temple is built (temple_portals_config.lua; after contentareas, before poi; with --dry-run
               it reads the real map and writes nothing)
  questshowcase tools/patch_quest_showcase.py  the owner's answer of 2026-11-02 (README "Quest hall showcase (O361)"): the
               rewards on show in the quest hall's alcoves match what each quest gives (tools/quest_showcase.json: an
               item swapped, an item added, the boss-loot quests' sign text; after mapfixes, before poi; with --dry-run
               it reads the real map and writes nothing)
  decorflamesmap tools/patch_decor_flames_map.py the owner's answer of 2026-11-28 ("Pode escolher", README "Decor flames on the
               map (O788)"): the animated decor flames of pair 74 on the map, tools/decor_flames_map.csv (braziers by
               temple, depot and bank doors, camp fires, candles on altars and counters, cold spirit flames in the ice
               temple and a crypt; a still coal basin, candelabrum or campfire swapped in place or the flame put on top);
               refused when a tile is not what the row expects; only the listed tiles change (map write guard); waits
               for chaosClientPair >= 74 like decorflames (after questshowcase, before poi; with --dry-run it reads the
               real map and writes nothing)
  auditfixes   tools/patch_map_audit_fixes.py    the map audit of 2026-12-16 (README "Map audit fixes (O1043)"): the rows of
               tools/map_audit_fixes.csv, each drawn on the map first: shop signs with the shop's name on the walls of four
               shops, a closed door a ramp landed on opened, invisible blockers over a walkway two ramps land on taken off,
               four street lamps on the Isle of Hush; house tiles are rewritten in place; refused when a tile is not what
               the row expects; only the listed tiles change (map write guard); a base map step (after decorflamesmap,
               before xmascheck; with --dry-run it reads the real map and writes nothing)
  fixhouses    tools/fix_houses.py --write       the safe fixes of the house audit (README "House audit (O513)", fixer O742, run
               by the install since O1043): the protection zone flag on the house tiles that lack it, a PvP flag cleared on
               a house tile; only tile flags change (map write guard); the findings for a human are listed, never touched
               (after auditfixes; with --dry-run it reads the real map and writes nothing)
  xmascheck    tools/check_xmas_decor.py         read only (O792, README "Christmas decor (O792)"): the rows of the seasonal Christmas
               decor of Cinderhold (data/scripts/chaos/xmas_decor_config.lua) against the installed map: no door, teleport, floor
               change, house tile or spawn under or next to a floor piece, a blocking piece only against a wall and never cutting
               the walk, a wall piece on a wall of its side with the street in front, nothing in a keepClear box or next to a place
               a script names; a refused row is a WARNING (the layer checks each tile again at runtime); writes nothing; waits for
               chaosClientPair >= 93 (after fixhouses, the last map writer)
  placemarks   tools/gen_place_marks.py          the place marks of the roulettes and the forge (O889, owner 2026-12-06 "faça o
               recomendado", README "Place labels and marks (O889)"): the items of the map with an action id of
               place_marks_config.lua `find` (roulette levers, crafting tables) -> data/lib/chaos_place_marks_found.lua; an
               action id not on the map gets no mark and a WARNING; read only on the map (after xmascheck, the last map writer
               before it; with --dry-run it reads the real map and writes nothing)
  deadholes    tools/patch_dead_holes.py         the owner's report of 2026-10-26 ("this hole leads nowhere", README "Dead holes (O264)"): the
               floor changes of the base map whose landing has no walkable ground (tools/dead_holes.csv, found by
               tools/check_dead_holes.py) lose their item or turn into plain ground; one that has a tile below now is
               kept (after mapfixes, before poi; with --dry-run it reads the real map and writes nothing)
  huntgates    tools/patch_hunt_gates.py         the tester's report of 2026-10-29 (README "Hunt bands (O333)"): the stock
               portals (teleports, holes, stairs) in reach of a base hunt's arrival whose far side has monsters far above
               the hunt's band (tools/hunt_gates.csv, found by tools/audit_hunt_bands.py) lose their item or turn into
               plain ground (after deadholes, before poi; with --dry-run it reads the real map and writes nothing)
  huntannexes  tools/patch_hunt_annexes.py       the owner's answer of 2026-10-30 ("expanda o mapa deles", README "Hunt annexes (O337)"): the portal
               into the annex cave (areaplan/annexes/, placed by contentareas) of each of the five rare high level base hunts
               (Emerald Mage, Scaledrake, deathrattle, Blackblade, fangclaw), tools/hunt_annexes.json (after huntgates, before poi;
               with --dry-run it reads the real map and writes nothing)
  waystonetrim tools/patch_waystone_trim.py      the owner's answer of 2026-10-30 (README "Spawn fills of the waystone maps and the late game areas (O337)"):
               the necks in front of the dead-end lobes of waystone maps 9 and 12 get a bush, a palm or a wall
               (tools/waystone_trim.json), so their full sweep is under 300 s (after huntannexes, before poi; with --dry-run it
               reads the real map and writes nothing)
  lavaedges    tools/patch_lava_edges.py         the owner's report of 2026-10-28 ("some hunts have wrong floors", README "Lava edge strips (O288)"): the
               lava edge items 5840-5843 the old lava decoration kit laid on the placed lava hunts' floors are taken off
               (after deadholes, before poi; with --dry-run it reads the real map and writes nothing)
  cryptfloors  tools/patch_crypt_floors.py       the owner's report of 2026-10-28 (README "Crypt floor (O288)"): the catacomb hunts' corridors
               (Hollow Crypt, Bonechoir Catacomb, Bonewright Galleries, Graveknell Catacombs, Lanternless Catacombs) lose
               the stain patch ground 12237 for the crypt ground 13189 (after lavaedges, before poi; with --dry-run it
               reads the real map and writes nothing)
  startchest   tools/patch_start_chest.py         the owner's request of 2026-10-27 (README "Starter chest removed"): the base starter chest
               ("Collect First Items!", action id 33735) is cut off the map and scripts/customs/actions/first_chest.lua is
               renamed to *.chaos-off; the Chaos new-player kit gives the class kit at the first login (after deadholes,
               before poi; with --dry-run it reads the real map and writes nothing)
  templetidy   tools/patch_temple_tidy.py        the owner's request of 2026-11-03 (README "Temple tidy (O386)"): Cinderhold's
               temple loses the base map's items of temple_portals_config.lua `tidy` (the second purple teleport to the
               teleport room, its pillar, the leaves and broom of the east side room) and the floating texts of the
               base script messages_text.lua at the tidied spots (after startchest, before poi; with --dry-run it reads
               the real map and writes nothing)
  hubnpcs      tools/patch_hub_npcs.py           the stalls of the hub (the market of Cinderhold's teleport room,
               npc_booths_config.lua) cleared of the base server's NPCs: their spawn file entries on the stall tiles
               go, by position; the Chaos NPCs stand there from startup (README "Hub NPC booths"; before poi)
  poi          tools/gen_poi.py                  the points of interest of the map markers (temples, depots, crafting tables,
               service NPCs, hunting areas, boss places) from the installed map, items, NPCs and spawn data into
               data/chaos_poi.lua (README "Map markers"; after towns, npcnames and worldtexts, which rename what it reads)
  autoloot     data/talkactions/talkactions.xml: the stock XML "!autoloot" line is commented out, so autoloot.lua's own
               talkaction runs and the window refreshes (README "Install" 7)
  commands     tools/install_commands.py         the players' spoken "!" commands of the base server commented out (every one is in the
               client's menu now; README "Player commands: the menu"); the base /pos made staff only
  autosave     tools/patch_base_save.py          the hourly autosave runs Game.saveIncremental (engine src-patch 0026: players
               in small batches over several ticks, only the changed houses) and keeps the game state (a closed server
               stays closed); the warnings stay; the logout writes the outfit columns and the skill history row only
               when they changed (README "Autosave in steps"; after commands, which also edits login.lua)
  stalls       tools/patch_base_stalls.py        the base expedition scripts announce a new NPC or boss to the players on its
               island from the list of players online instead of a scan of every tile of the island (627,000 tiles,
               0.6-0.9 s of frozen game loop at each spawn time; same players, sounds, marks and broadcasts); the base
               upgrade-slot check keeps the slots it parsed per item description and runs at login, at once on an
               equip move and once a second per player in 12 groups instead of every 100 ms, and adds and
               removes each slot bonus under one condition id, forgetting the bonus of an emptied slot (README
               "Game loop stalls"); the base extended opcode script reads and pushes the ancestral points at most
               once every 2 s per player instead of a database read for every request a client sends (README
               "Stress test")
  bossrooms    tools/patch_base_bossrooms.py     the base lever boss rooms and the step-in miniboss rooms (several in one file):
               the lever (or entry tile) is locked while a group is inside, a time limit (the room's own kick time, at
               most 30 minutes) with warnings and a countdown, everyone out to the room's exit and its monsters removed
               at the end, an empty room frees up after 2 minutes, a login inside a closed room goes to its exit (README
               "Instance limits")
  eventrooms   tools/patch_base_eventrooms.py    the base tower defence as a boss room: locked while a group's run is on
               (its entrance tile sends a refused player back), a time limit of its own (20 minutes) with warnings,
               everyone out and the monsters removed at the end, the script's own state reset, its own end (won, lost)
               closes the room (README "Instance limits"). The soul pit is not wired here any more (O488, step soulpit)
  soulpit      tools/patch_remove_soulpit.py     the base soul pit and its items are removed from the game (O488, README "Soul
               pit removed"): the three soulpit_system scripts become stubs that register nothing, the pit's +3% experience
               per monster leaves Player:onGainExperience, the soul cores and the exalted core leave every monster's loot,
               Iletrya's waystone device step no longer asks for exalted cores, the exalted core recipe and the dust / sliver
               drop go, the descriptions of the items say "No longer used.". Runs after eventrooms (and the two waystone steps
               behind it), so a server that had the pit wired by the older eventrooms ends in the same state as a
               fresh one. The items players own are deleted by server/sql/chaos_zz_soulpit_removal.sql (the step `sql`)
  removedecks  tools/patch_remove_decks.py       the three deck items leave the base data (O570, README "Deck of Cards (O570)"): a
               deck is cut out of every monster's loot, of the NPC trade lists and of the reward and list lines of the scripts.
               The Deck of Cards (cards.lua) replaced them; a deck a character still carries or keeps in a depot is emptied
               into the Deck at login. Runs right after the soul pit step (the same kind of cut), before sql
  dungeonentry tools/patch_base_dungeon.py       the base dungeon entry tile (step-in, item 26702) opens the Chaos dungeon
               window instead of the base modal window, so every dungeon entry goes through the queue (one run per
               box, the time cap and warnings); the modal run with its box scan and fixed timer never starts (README
               "Instance limits")
  dungeonbossgate tools/patch_dungeon_boss_gate.py the base boss step tile of the Master of the Elements dungeon (aid 63457)
               asks the queue run first: before the unlock a refusal with the percent needed, the boss made by the
               run at the unlock, once, at the dungeon's level; outside a run the stock script (README "dungeons",
               O183 seen in a client)
  waystonehideout tools/patch_waystone_hideout.py  the base waystone device (tier_maps.lua, item 29624, action id 42707)
               works in the owner's own hideout as well as in a house, and the texts say so (the refusal, the "no space"
               message, the six Waystone Tier descriptions in items.xml); the hideout has the device built in (README
               "Hideouts", "Waystone device")
  waystonebosses tools/patch_waystone_bosses.py  the Waystone III Frostreaver room's entrance off its tar tile, and the
               tier V / VI pillar bosses keep a share of a hit away from their pillar instead of nothing (README
               "Waystone tiers")
  exercise     tools/patch_exercise_weapons.py   the exercise (training) weapons: one melee weapon for every melee class,
                                                 a fist weapon for the Monk line (items.otb looks), data/scripts/chaos/exercise_training.lua owns the
                                                 21 item ids (their stock lines in actions.xml are commented out), item
                                                 descriptions, the exercise axe and club chests leave the NPC shop lists
                                                 (README "Training weapons"; after runes, before itemprices)
  meleeskill   tools/patch_melee_skill.py        one melee skill on equipment: items.xml items with a sword, axe or club
                                                 number get all three at the highest, a rolled melee modifier raises all
                                                 three skills (base_rarity.lua; README "Melee and Ranged on equipment";
                                                 runs right before sql, after every step that adds items)
  skillstages  tools/patch_skill_stages.py       skill and magic level training x5 from level 101: the stage multipliers
                                                 of the base scripts/customs/skills/skills_stages.lua from 101 up times
                                                 the factor of data/scripts/chaos/skill_stages_config.lua (owner
                                                 2026-10-24; README "Skill stages x5"; right after meleeskill)
  bankpayments tools/patch_bank_payments.py      every gold price is paid from the carried coins and then the bank:
               lib.lua and npc/lib/npc.lua load data/lib/chaos_pay.lua (Player.getTotalMoney / removeTotalMoney), the
               scripts that checked and took the carried coins only (NPC travel, horses, outfits, blessings, table shops,
               the crafting table, ...) use them (README "Gold payments: carried coins, then the bank"; late: after
               every step that writes a removeMoney into a script)
  jsonguards   tools/patch_base_json_guards.py   the base extended opcode handlers (store, tasks, upgrades, inspect, character
               stats, waystone device) accept only a JSON object: valid JSON that is not one was a Lua error per packet
               (README "Engine hardening (sanitizers, fuzzing)"; late: after the steps that patch the same files)
  opcodeinputs tools/patch_base_opcode_inputs.py  the base opcode handlers check what a modified client sends: the store's
               coin gift (whole amounts, conditional debit), highscores paging and filter, inspect of hidden players,
               character stats, upgrades, tasks, item fusion (README "Opcode input audit (O252)"; right after jsonguards)
  fusionlist   tools/patch_base_fusion_allowlist.py  item fusion (opcode 67) fuses only the client ids of
               data/scripts/chaos/item_fusion_config.lua, else "invalid_item"; no list, no fusion (README "Item fusion
               allowlist (O310)"; right after opcodeinputs)
  fusionplain  tools/patch_base_fusion_plain.py  item fusion (opcode 67) takes only plain copies: the base script asks
               data/scripts/chaos/item_fusion_core.lua for the three copies instead of player:removeItem, so a unique, a set
               piece or a rolled copy of the same base is never taken; no core, no fusion (README "Item fusion allowlist
               (O310)", Plain copies only (O544); right after fusionlist)
  itemwire     tools/patch_item_wire.py          the items.otb nodes of data/items/item_wire.csv write the bytes the client pair
               reads (FLAG_ANIMATION only on a dat thing with more than one phase, group splash / fluid where the dat says so;
               README "Item wire bytes"; after every step that writes item nodes)
  idleloops    tools/install_idle_loops.py       the server nodes of the 24 idle loops of pair 92 (data/items/item_wire_idle.csv) get
               FLAG_ANIMATION once config.lua chaosClientPair is 92 or more, and lose it below (client_pair.PAIR_IDLE_LOOPS; README
               "Idle loops (pair 92)", O787; right after itemwire)
  runepotionwire tools/install_idle_loops.py     the same for the 36 runes and 12 Everfull potions animated in pair 95
               (data/items/item_wire_runes.csv, client_pair.PAIR_RUNE_POTION; README "Animated runes and potions (pair 95)", O846)
  artrestorewire tools/install_idle_loops.py     the same for the 146 animated art_items pieces (shores, water, ...) that pair 102
               puts back (data/items/item_wire_restore.csv, client_pair.PAIR_ART_RESTORE; blank and still in pairs 51-101;
               README "Restored art items (pair 102)", O879)
  naturewire   tools/install_idle_loops.py       the same for the 109 animated library nature pieces of pair 103
               (data/items/item_wire_nature.csv, client_pair.PAIR_LIBRARY_NATURE; README "Library nature (O880)")
  skykitwire   tools/install_idle_loops.py       the same for the 18 animated sky island kit pieces of pair 104
               (data/items/item_wire_skykit.csv, client_pair.PAIR_SKY_KIT; README "Sky island kit (O885)")
  waterfallswire tools/install_idle_loops.py     the same for the 64 animated library waterfall pieces of pair 116
               (data/items/item_wire_waterfalls.csv, client_pair.PAIR_WATERFALLS; README "Library waterfalls (O942)")
  equiprules   tools/install_equip_rules.py      data/lib/chaos_equip_rules.lua: the level, magic level and class list each item is
               held to, read from the installed movements.xml and weapons.xml; the item tooltip names those classes (O490, README
               "Equip rules in the tooltip (O490)"; nothing about who can wear what changes; after every step that writes
               movements.xml or weapons.xml)
  lootexplosion tools/patch_loot_explosion.py    Player:onMoveItem asks ChaosLootExplosion.onMoveItem first: the loose loot of a kill (the loot
               explosion, O669, README "Loot explosion (O669)") is taken only by its killer and party until the owner time ran out
               (after the steps that edit events/scripts/player.lua)
  sql          server/sql/chaos.sql, then every other server/sql/*.sql (sorted), then the rename_spells UPDATEs, against
               the game database (CREATE TABLE IF NOT EXISTS / plain UPDATEs, safe to repeat)

--dry-run runs every step on a temporary copy of SERVER_DIR (config.lua and data/ without *.otbm, logs/, reports/) and
reports what would change (the monster look steps, LOOK_STEPS, write on that copy as in a real run: each reads the look the one
before it wrote, O1055); SERVER_DIR and the database are not touched (the SQL step only lists its files; the towns
and worldtexts steps read the real map and only report).
--quiet prints only the step lines and the changed files, --verbose every line of the tools' own output (else 15 per step).

Database: name, host, port and user default to config.lua's mysqlDatabase / mysqlHost / mysqlPort / mysqlUser. A value
written as os.getenv("NAME") or "default" (server/tools/prod_config.py writes them that way) is read from the environment.
The password comes from the environment variable CHAOS_DB_PASS, else MYSQL_PWD, else config.lua's mysqlPass. It is handed to
the mysql client through a temporary option file (mode 0600), never on the command line.

The report lists, per step, the files that changed (compared by content; the map .otbm by size and modification time,
so the towns, worldtexts and contentareas steps count it) and the tool's own output. Exit status 0 when
every step succeeded, 1 otherwise (the run stops at the first failed step: later steps build on earlier ones).
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_SERVER = os.path.dirname(HERE)
REPO_DATA = os.path.join(REPO_SERVER, 'data')
SQL_DIR = os.path.join(REPO_SERVER, 'sql')

STEPS = ['files', 'lib', 'monsternames', 'vocations', 'events', 'basecrafting', 'basecraftingui', 'basecraftingbonus', 'weapons', 'lategame', 'crafting', 'orbs', 'darktiles', 'gems', 'salvage', 'omens', 'ascended', 'factions', 'pouches', 'storefood', 'depot', 'charms', 'professions', 'gamble', 'supports', 'outfits', 'auras', 'donoritems', 'packitems', 'fistweapons', 'monsters', 'spawns', 'spells', 'archery', 'throwables', 'uniqueequip', 'itemnames', 'towns', 'npcnames', 'worldtexts', 'houses', 'poi', 'autoloot', 'commands', 'autosave', 'stalls', 'sql']

# folders copied from the repo's server/data into SERVER_DIR/data: (repo sub-folder, file filter, recursive)
COPY = [
    ('scripts/chaos', None, True),
    ('lib', lambda name: name.startswith('chaos_') and name.endswith('.lua'), False),
    ('monster/monsters/chaos', lambda name: name.endswith('.xml'), True),
    ('monster/lua/chaos', lambda name: name.endswith('.lua'), True),
    ('spells/chaos', None, True),
    # the two tables the spell upgrades read at run time (chaos_spell_forms.lua, chaos_spell_awakening.lua; O686 phase 8: they were never copied)
    ('spells', lambda name: name in ('forms.csv', 'awakened.csv'), False),
    ('patchnotes', lambda name: name.endswith('.md') or name == 'index.txt', False),
]
# repo files whose `enabled = ...` line is the owner's switch on the server (chaos-ctl.sh beta-mode, the admin app): a copy
# keeps the installed value instead of resetting it to the repo's (server/README.md "Beta test mode")
KEEP_SWITCH = {
    'scripts/chaos/beta_mode_config.lua': re.compile(r'^(\s*enabled\s*=\s*)(true|false)', re.M),
}


def keep_switch(rel_key, src_text, dst_text):
    """src_text with the switch of dst_text (the installed file), when this file has one."""
    pat = KEEP_SWITCH.get(rel_key)
    if not pat or dst_text is None:
        return src_text
    old = pat.search(dst_text)
    if not old:
        return src_text
    return pat.sub(lambda m: m.group(1) + old.group(2), src_text, count=1)


# never copied, wherever they are (editor and Python leftovers)
IGNORE = re.compile(r'(^|/)(__pycache__|\.DS_Store)(/|$)|\.pyc$|~$|\.swp$|\.orig$|\.rej$')

LIB_LINE = "dofile('data/lib/chaos_unique_items.lua')"
LIB_MARK = '-- Chaos unique items (server/tools/install_all.py, data/items/README.md)'
AUTOLOOT_RE = re.compile(r'^([ \t]*)(<talkaction\s+words="!autoloot"[^>]*/>)[ \t]*$', re.M)
AUTOLOOT_MARK = 'Chaos: autoloot.lua registers !autoloot (server/tools/install_all.py)'

# hashed for the change report; the map's backup and temporary copies, logs and reports are skipped. The map itself
# (towns, worldtexts, contentareas change it) is large: it is compared by size and modification time, not hashed
# (its tools write it only when it changes), so "towns - 1 file(s) changed" names the map
SKIP_HASH = re.compile(r'\.otbm(\.bak|\.tmp)$|(^|/)(logs|reports)/')
MAP_FILE = re.compile(r'\.otbm$')


# ------------------------------------------------------------------------------------------------ helpers
def say(text=''):
    print(text, flush=True)


# sha1 of a file by (path, size, modification time): the report below hashes every file of data/ after every step (about
# 100 times); a file untouched since the last look is not read again. A file written in the last two seconds is hashed
# again next time, so a rewrite in the same clock tick (same size) cannot hide behind the cached value.
_DIGESTS = {}
_RACY_NS = 2 * 10 ** 9


def cached_digest(path):
    st = os.stat(path)
    hit = _DIGESTS.get(path)
    if hit and hit[0] == st.st_size and hit[1] == st.st_mtime_ns:
        return hit[2]
    value = digest(path)
    if time.time_ns() - st.st_mtime_ns > _RACY_NS:
        _DIGESTS[path] = (st.st_size, st.st_mtime_ns, value)
    else:
        _DIGESTS.pop(path, None)
    return value


def snapshot(server):
    """relative path -> sha1 of config.lua and every file under data/ (the map: size and mtime; no logs, reports)"""
    out = {}
    cfg = os.path.join(server, 'config.lua')
    if os.path.isfile(cfg):
        out['config.lua'] = cached_digest(cfg)
    data = os.path.join(server, 'data')
    for root, dirs, files in os.walk(data):
        dirs.sort()
        for name in files:
            path = os.path.join(root, name)
            rel = os.path.relpath(path, server).replace(os.sep, '/')
            if SKIP_HASH.search(rel) or os.path.islink(path):
                continue
            if MAP_FILE.search(rel):
                st = os.stat(path)
                out[rel] = 'map %d %d' % (st.st_size, st.st_mtime_ns)
                continue
            out[rel] = cached_digest(path)
    return out


def digest(path):
    h = hashlib.sha1()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def fmt_seconds(sec):
    return '%.1f s' % sec if sec < 100 else '%d s' % round(sec)


def time_report(times, t_snap, total, top=8):
    """the wall time: the total, the first look at the files, the change reports, and the slowest steps (a step is its
    tool; the report after it is counted apart)"""
    steps = sum(t[1] for t in times)
    reports = sum(t[2] for t in times)
    slow = sorted(times, key=lambda t: -t[1])[:top]
    lines = ['Time: %s in all; steps %s, change reports %s (%d), first look %s' % (
        fmt_seconds(total), fmt_seconds(steps), fmt_seconds(reports), len(times), fmt_seconds(t_snap))]
    lines.append('Slowest steps: ' + ', '.join('%s %s' % (t[0], fmt_seconds(t[1])) for t in slow if t[1] >= 0.05))
    return '\n'.join(lines)


def diff(before, after):
    added = sorted(k for k in after if k not in before)
    removed = sorted(k for k in before if k not in after)
    changed = sorted(k for k in after if k in before and before[k] != after[k])
    return added, changed, removed


def run_tool(args, label):
    """runs a repo tool with this interpreter in isolated mode; returns (ok, output lines)"""
    cmd = [sys.executable, '-I'] + args
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    lines = [line for line in proc.stdout.splitlines() if line.strip()]
    if proc.returncode != 0:
        lines.append('%s exited with status %d' % (label, proc.returncode))
    return proc.returncode == 0, lines


def read(path):
    with open(path, encoding='utf-8', errors='surrogateescape') as f:
        return f.read()


def write(path, text):
    with open(path, 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
        f.write(text)


# ------------------------------------------------------------------------------------------------ steps
def step_files(server, data, ctx):
    sys.path.insert(0, HERE)
    import new_spells
    filters = new_spells.server_filters(new_spells.disabled_lines())
    lines, warn = [], []
    copied = same = 0
    for sub, keep, recursive in COPY:
        src_root = os.path.join(REPO_DATA, *sub.split('/'))
        if not os.path.isdir(src_root):
            continue
        dst_root = os.path.join(data, *sub.split('/'))
        n_new = n_upd = 0
        for root, dirs, files in os.walk(src_root):
            dirs.sort()
            if not recursive:
                dirs[:] = []
            for name in sorted(files):
                src = os.path.join(root, name)
                rel = os.path.relpath(src, src_root).replace(os.sep, '/')
                if IGNORE.search(rel) or (keep and not keep(name)):
                    continue
                dst = os.path.join(dst_root, *rel.split('/'))
                key = sub + '/' + rel
                if key in KEEP_SWITCH or key in filters:
                    text = (filters[key](read(src)) if key in filters else
                            keep_switch(key, read(src), read(dst) if os.path.isfile(dst) else None))
                    if os.path.isfile(dst) and read(dst) == text:
                        same += 1
                        continue
                    n_upd += 1 if os.path.isfile(dst) else 0
                    n_new += 0 if os.path.isfile(dst) else 1
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    write(dst, text)
                    copied += 1
                    continue
                if os.path.isfile(dst) and digest(dst) == digest(src):
                    same += 1
                    continue
                if os.path.isfile(dst):
                    n_upd += 1
                else:
                    n_new += 1
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copyfile(src, dst)
                copied += 1
        if n_new or n_upd:
            lines.append('data/%s: %d new, %d updated' % (sub, n_new, n_upd))
    # patchnotes: the server lists the folder with io.popen when it can, else it reads index.txt
    notes = os.path.join(data, 'patchnotes')
    if os.path.isdir(notes) and not os.path.isfile(os.path.join(REPO_DATA, 'patchnotes', 'index.txt')):
        index = ''.join(n + '\n' for n in sorted(os.listdir(notes)) if n.endswith('.md'))
        path = os.path.join(notes, 'index.txt')
        if not os.path.isfile(path) or read(path) != index:
            write(path, index)
            lines.append('data/patchnotes/index.txt written')
    # scripts the repo no longer has (renamed or removed modules) would still load: list them
    repo_scripts = os.path.join(REPO_DATA, 'scripts', 'chaos')
    dst_scripts = os.path.join(data, 'scripts', 'chaos')
    for root, dirs, files in os.walk(dst_scripts):
        for name in files:
            rel = os.path.relpath(os.path.join(root, name), dst_scripts)
            if name.endswith('.lua') and not os.path.isfile(os.path.join(repo_scripts, rel)):
                warn.append('data/scripts/chaos/%s is not in the repo (old module?): check it, delete it by hand' % rel)
    lines.append('%d file(s) written, %d already up to date' % (copied, same))
    return True, lines, warn


def step_lib(server, data, ctx):
    path = os.path.join(data, 'lib', 'lib.lua')
    if not os.path.isfile(path):
        return False, ['missing ' + path], []
    text = read(path)
    if LIB_LINE in text or LIB_LINE.replace("'", '"') in text:
        return True, ['lib.lua already loads chaos_unique_items.lua'], []
    sep = '' if text.endswith('\n') or text == '' else '\n'
    write(path, text + sep + LIB_MARK + '\n' + LIB_LINE + '\n')
    return True, ['lib.lua: added ' + LIB_LINE], []


def step_monsternames(server, data, ctx):
    return tool_result(run_tool([tool('patch_base_monster_names.py'), data], 'patch_base_monster_names.py'))


def step_weapontypes(server, data, ctx):
    args = [tool('patch_stock_weapon_types.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'patch_stock_weapon_types.py'))


STEPS.insert(STEPS.index('monsternames') + 1, 'weapontypes')  # O500: before vocations (which reads the weapon types) and every later reader


def step_goblindemon(server, data, ctx):
    args = [tool('patch_base_goblin_demon.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'patch_base_goblin_demon.py'))


STEPS.insert(STEPS.index('monsternames') + 1, 'goblindemon')  # O1048: right after the base names, before every reader of a monster name


def step_vocations(server, data, ctx):
    ok, lines = run_tool([tool('add_vocations.py'), data], 'add_vocations.py')
    if ok and os.path.isfile(tool('patch_base_classes.py')):
        ok2, more = run_tool([tool('patch_base_classes.py'), data], 'patch_base_classes.py')
        ok, lines = ok2, lines + more
    return tool_result((ok, lines))


def step_events(server, data, ctx):
    # --enable-spell-events: the cooldown / mana-cost reductions run through the engine's spell events (engine patch
    # 0008); without that patch the engine only warns about the four unknown events and the Lua fallbacks apply
    ok, lines = run_tool([tool('patch_base_events.py'), data, '--enable-spell-events'], 'patch_base_events.py')
    if ok and os.path.isfile(tool('patch_season_events.py')):
        ok2, more = run_tool([tool('patch_season_events.py'), data], 'patch_season_events.py')
        ok, lines = ok2, lines + more
    if ok and os.path.isfile(tool('patch_market.py')):
        ok4, more = run_tool([tool('patch_market.py'), data], 'patch_market.py')
        ok, lines = ok4, lines + more
    if ok and os.path.isfile(tool('patch_base_spellbook.py')):
        ok7, more = run_tool([tool('patch_base_spellbook.py'), data], 'patch_base_spellbook.py')
        ok, lines = ok7, lines + more
    if ok and os.path.isfile(tool('patch_help_itemlinks.py')):
        ok3, more = run_tool([tool('patch_help_itemlinks.py'), data], 'patch_help_itemlinks.py')
        ok, lines = ok3, lines + more
    if ok and os.path.isfile(tool('patch_drops_channel.py')):
        ok11, more = run_tool([tool('patch_drops_channel.py'), data], 'patch_drops_channel.py')
        ok, lines = ok11, lines + more
    if ok and os.path.isfile(tool('patch_report_chat.py')):
        ok6, more = run_tool([tool('patch_report_chat.py'), data], 'patch_report_chat.py')
        ok, lines = ok6, lines + more
    if ok and os.path.isfile(tool('patch_shadow_mute.py')):
        ok8, more = run_tool([tool('patch_shadow_mute.py'), data], 'patch_shadow_mute.py')
        ok, lines = ok8, lines + more
    if ok and os.path.isfile(tool('patch_help_ai.py')):
        ok9, more = run_tool([tool('patch_help_ai.py'), data], 'patch_help_ai.py')
        ok, lines = ok9, lines + more
    if ok and os.path.isfile(tool('patch_tester_filters.py')):
        ok10, more = run_tool([tool('patch_tester_filters.py'), data], 'patch_tester_filters.py')
        ok, lines = ok10, lines + more
    if ok:
        ok5, more = run_tool([tool('patch_base_npcs.py'), data], 'patch_base_npcs.py')
        ok, lines = ok5, lines + more
    return tool_result((ok, lines))


def step_basecrafting(server, data, ctx):
    return tool_result(run_tool([tool('patch_base_crafting.py'), data], 'patch_base_crafting.py'))


def step_basecraftingui(server, data, ctx):
    return tool_result(run_tool([tool('patch_base_crafting_ui.py'), data], 'patch_base_crafting_ui.py'))


def step_basecraftingbonus(server, data, ctx):
    return tool_result(run_tool([tool('patch_base_crafting_bonus.py'), data], 'patch_base_crafting_bonus.py'))


def step_baserecipes(server, data, ctx):
    args = [tool('patch_base_recipes.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_base_recipes.py'))


STEPS.insert(STEPS.index('basecraftingbonus') + 1, 'baserecipes')  # the boss material recipes of the crafting books


def step_weapons(server, data, ctx):
    return tool_result(run_tool([tool('two_handed.py'), data], 'two_handed.py'))


def step_lategame(server, data, ctx):
    args = [tool('late_game.py'), data, '--config', os.path.join(server, 'config.lua')]
    if generated_world_active(server, ctx):
        # a generated world: the experience stages only; the spawn rows of late_game_spawns.csv are base map positions
        empty = os.path.join(ctx['tmp'], 'late_game_spawns_none.csv')
        with open(empty, 'w', encoding='utf-8') as f:
            f.write('centerx,centery,centerz,x,y,z,replaces,monster\n')
        # and a spawn file of its own in the temporary folder: an empty row list on a real spawn file would give the
        # marked entries their old monsters back (late_game.py syncs the file to the CSV)
        spawn = os.path.join(ctx['tmp'], 'late_game_spawn_none.xml')
        with open(spawn, 'w', encoding='utf-8') as f:
            f.write('<?xml version="1.0"?>\n<spawns>\n</spawns>\n')
        res = run_tool(args + ['--csv', empty, '--spawn', spawn], 'late_game.py')
        return res[0], res[1], ['lategame: the experience stages only; the late game spawn rows are base map positions (phase 3)']
    return tool_result(run_tool(args, 'late_game.py'))


def step_crafting(server, data, ctx):
    return tool_result(run_tool([tool('install_crafting.py'), data], 'install_crafting.py'))


def step_orbs(server, data, ctx):
    return tool_result(run_tool([tool('install_orbs.py'), data], 'install_orbs.py'))


def step_darktiles(server, data, ctx):
    return tool_result(run_tool([tool('install_dark_tiles.py'), data], 'install_dark_tiles.py'))


def step_outfits(server, data, ctx):
    return tool_result(run_tool([tool('install_outfits.py'), data], 'install_outfits.py'))


def step_auras(server, data, ctx):
    return tool_result(run_tool([tool('install_auras.py'), data], 'install_auras.py'))


def step_donoritems(server, data, ctx):
    return tool_result(run_tool([tool('install_donor_items.py'), data], 'install_donor_items.py'))


def step_packitems(server, data, ctx):
    return tool_result(run_tool([tool('install_pack_items.py'), data], 'install_pack_items.py'))


def step_fistweapons(server, data, ctx):
    return tool_result_warn(run_tool([tool('install_fist_weapons.py'), data], 'install_fist_weapons.py'))  # pair guard warnings


def step_themeitems(server, data, ctx):
    return tool_result(run_tool([tool('install_theme_items.py'), data], 'install_theme_items.py'))


STEPS.insert(STEPS.index('fistweapons') + 1, 'themeitems')  # after the fist weapons (client ids appended after theirs)


def step_weapons800(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 56) is in the tool; its warning reaches the report
    return tool_result_warn(run_tool([tool('install_weapons800.py'), data], 'install_weapons800.py'))


STEPS.insert(STEPS.index('fistweapons') + 1, 'weapons800')  # right after the fist weapons (client ids appended after theirs, pair 56)


def step_relicsets(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 58) is in the tool; its warning reaches the report
    return tool_result_warn(run_tool([tool('install_relic_sets.py'), data], 'install_relic_sets.py'))


STEPS.insert(STEPS.index('weapons800') + 1, 'relicsets')  # right after the weapons above 800 (client ids appended after theirs, pair 58)


def step_templeart(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 60) is in the tool; its warning reaches the report
    return tool_result_warn(run_tool([tool('install_temple_art.py'), data], 'install_temple_art.py'))


STEPS.insert(STEPS.index('relicsets') + 1, 'templeart')  # right after the relic sets (client ids appended after theirs, pair 60)


def step_decorflames(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 74) is in the tool; its warning reaches the report
    return tool_result_warn(run_tool([tool('install_decor_flames.py'), data], 'install_decor_flames.py'))


STEPS.insert(STEPS.index('templeart') + 1, 'decorflames')  # right after the temple tileset (client ids 44560-44563 appended to pair 74)


def step_cliffart(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 83) is in the tool; its warning reaches the report
    return tool_result_warn(run_tool([tool('install_cliff_art.py'), data], 'install_cliff_art.py'))


STEPS.insert(STEPS.index('decorflames') + 1, 'cliffart')  # right after the decor flames (client ids 44564-44605 appended to pair 83)


def step_xmasdecor(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 93) is in the tool; its warning reaches the report
    args = [tool('install_xmas_decor.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'install_xmas_decor.py'))


STEPS.insert(STEPS.index('cliffart') + 1, 'xmasdecor')  # right after the cliff pieces (client ids 44606-45263 appended to pair 93)


def step_ruinedheaven(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 97) is in the tool; its warning reaches the report
    args = [tool('install_ruined_heaven.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'install_ruined_heaven.py'))


STEPS.insert(STEPS.index('xmasdecor') + 1, 'ruinedheaven')  # right after the Christmas decor (client ids 45264-45378 appended to pair 97)


def step_libraryrealms(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 98) is in the tool; its warning reaches the report
    args = [tool('install_library_realms.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'install_library_realms.py'))


STEPS.insert(STEPS.index('ruinedheaven') + 1, 'libraryrealms')  # right after the ruined heaven (client ids 45379-45496 appended to pair 98)


def step_itempacks(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 100) is in the tool; its warning reaches the report
    args = [tool('install_item_packs.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'install_item_packs.py'))


STEPS.insert(STEPS.index('libraryrealms') + 1, 'itempacks')  # right after the library realms (client ids 45497-46031 appended to pair 100)


def step_librarynature(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 103) is in the tool; its warning reaches the report
    args = [tool('install_library_nature.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'install_library_nature.py'))


STEPS.insert(STEPS.index('itempacks') + 1, 'librarynature')  # right after the item packs (client ids 46032-46235 appended to pair 103)


def step_skykit(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 104) is in the tool; its warning reaches the report
    args = [tool('install_sky_kit.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'install_sky_kit.py'))


STEPS.insert(STEPS.index('librarynature') + 1, 'skykit')  # right after the library nature (client ids 46232-46386 appended to pair 104)


def step_cryptkit(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 105) is in the tool; its warning reaches the report
    args = [tool('install_crypt_kit.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'install_crypt_kit.py'))


STEPS.insert(STEPS.index('skykit') + 1, 'cryptkit')  # right after the sky island kit (client ids 46387-46501 appended to pair 105)


def step_voidlip(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 107) is in the tool; its warning reaches the report
    args = [tool('install_void_lip.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'install_void_lip.py'))


STEPS.insert(STEPS.index('cryptkit') + 1, 'voidlip')  # right after the crypt kit (client ids 46502-46573 appended to pair 107)


def step_looticons(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 108) is in the tool; its warning reaches the report
    args = [tool('install_loot_icons.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'install_loot_icons.py'))


STEPS.insert(STEPS.index('voidlip') + 1, 'looticons')  # right after the void lips (client ids 46574-46769 appended to pair 108)


def step_packtiles(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 110) is in the tool; its warning reaches the report
    args = [tool('install_pack_tiles.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'install_pack_tiles.py'))


STEPS.insert(STEPS.index('looticons') + 1, 'packtiles')  # right after the loot icons (client ids 46770-46892 appended to pair 110)
def step_packdecor2(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 111) is in the tool; its warning reaches the report
    args = [tool('install_pack_decor2.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'install_pack_decor2.py'))


# right after the pack tiles of O910 (client ids 46770-46892, pair 110) when that step is there, else after the loot icons
# (client ids 46893-46989 appended to pair 111)
STEPS.insert(STEPS.index('packtiles' if 'packtiles' in STEPS else 'looticons') + 1, 'packdecor2')


def step_ownerdecor(server, data, ctx):
    return tool_result(run_tool([tool('install_owner_decor.py'), data], 'install_owner_decor.py'))


STEPS.insert(STEPS.index('themeitems') + 1, 'ownerdecor')  # after the themed items (client ids of pair 26 after pair 25's)


def step_assetsdecor(server, data, ctx):
    return tool_result(run_tool([tool('install_assets_decor.py'), data], 'install_assets_decor.py'))


STEPS.insert(STEPS.index('ownerdecor') + 1, 'assetsdecor')  # after the owner decoration (client ids of pair 27 after 26's)


def step_gearsets(server, data, ctx):
    return tool_result(run_tool([tool('install_gear_sets.py'), data], 'install_gear_sets.py'))


STEPS.insert(STEPS.index('assetsdecor') + 1, 'gearsets')  # after the catacomb kit (client ids of pair 28 after 27's)


def step_pack30items(server, data, ctx):
    return tool_result(run_tool([tool('install_pack30_items.py'), data], 'install_pack30_items.py'))


STEPS.insert(STEPS.index('gearsets') + 1, 'pack30items')  # after the equipment sets (client ids of pair 30 after 29's)


def step_pack33items(server, data, ctx):
    return tool_result(run_tool([tool('install_pack33_items.py'), data], 'install_pack33_items.py'))


STEPS.insert(STEPS.index('pack30items') + 1, 'pack33items')  # after pair 30's items (the kit's client ids after pair 32's)


def step_harvestevent(server, data, ctx):
    return tool_result(run_tool([tool('install_harvest_event.py'), data], 'install_harvest_event.py'))


STEPS.insert(STEPS.index('pack33items') + 1, 'harvestevent')  # the event's items (stock looks) and its NPC


def step_waystoneitems(server, data, ctx):
    return tool_result(run_tool([tool('install_waystone_items.py'), data], 'install_waystone_items.py'))


STEPS.insert(STEPS.index('harvestevent') + 1, 'waystoneitems')  # the tier VII-XV items (base tablet looks)


def step_cursedchest(server, data, ctx):
    return tool_result(run_tool([tool('install_cursed_chest.py'), data], 'install_cursed_chest.py'))


STEPS.insert(STEPS.index('waystoneitems') + 1, 'cursedchest')  # the chest's own looks (pair 43); the config falls back to 12664 without them


def step_rewardchest(server, data, ctx):
    return tool_result(run_tool([tool('install_reward_chest.py'), data], 'install_reward_chest.py'))


STEPS.insert(STEPS.index('cursedchest') + 1, 'rewardchest')  # the reward chest's own look (pair 45); the configs fall back to 21584 without it


def step_decor48items(server, data, ctx):
    return tool_result(run_tool([tool('install_decor48_items.py'), data], 'install_decor48_items.py'))


STEPS.insert(STEPS.index('rewardchest') + 1, 'decor48items')  # the pair 48 decoration (client ids after pair 47's chest)


def step_decor49items(server, data, ctx):
    return tool_result(run_tool([tool('install_decor49_items.py'), data], 'install_decor49_items.py'))


STEPS.insert(STEPS.index('decor48items') + 1, 'decor49items')  # the pair 49 decoration (celestial and cursed biomes; needs a client on pair 49)


def step_pair50items(server, data, ctx):
    return tool_result(run_tool([tool('install_pair50_items.py'), data], 'install_pair50_items.py'))


STEPS.insert(STEPS.index('decor49items') + 1, 'pair50items')  # the pair 50 ground, walls, stairs, decoration, corpses (needs a client on pair 50)


def step_world(server, data, ctx):
    # a world of world_gen.py in place of the base map (new map plan phase 1, README "Installing a generated world (new map
    # phase 1)"): only with --world DIR (or CHAOS_WORLD_DIR); --only world without a folder fails. After every step that
    # writes items.otb (the audits read the server's items), before the steps that read the map or its spawn file
    wdir = ctx.get('world_dir')
    if not wdir:
        if 'world' in ctx.get('only', ()):
            return False, ['--only world needs the world folder: --world DIR (or the environment variable CHAOS_WORLD_DIR)'], []
        return True, ['skipped: no --world DIR (nor CHAOS_WORLD_DIR): the base map stays'], []
    args = [tool('install_world.py'), ctx['server'], '--world', wdir] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'install_world.py'))


STEPS.insert(STEPS.index('pair50items') + 1, 'world')  # after the item steps (items.otb complete for the audits), before monsters and spawns

# the steps that patch positions, ids or spawn entries of the base map (or place content at them). While the installed map
# is a generated world (install_world.py's marker data/world/chaos_world.json names the mapName of config.lua), or a run
# installs one (--world), each is skipped with a WARNING: phase 3 of the new map plan redoes them for the new world
# (server/data/world_coords_inventory.csv lists the positions, tools/ci/check_world_coords.py)
OLD_MAP_STEPS = {
    'spawns': 'tools/spawn_tuning.json moves and removes spawn entries at base map positions',
    'spawnfields': 'nine base spawn entries in fire lairs, by position',
    'huntroofs': 'roof pieces of a base hunt at x 31575-31607, y 32996-33029',
    'towns': 'base town names by base town id (tools/base_towns.csv)',
    'houses': 'base street names by base house id (tools/base_house_names.csv)',
    'rewardchests': 'quest chests of the base map and the placed areas, by position',
    'contentareas': 'planned areas placed into the map with hall portals at base map positions',
    'apexhunts': 'packs of six base hall hunts in the spawn file',
    'ownermonsters': 'packs of a base hunt (Hushbone Barrows) in the spawn file',
    'packmonsters': 'packs of two base hunts in the spawn file',
    'bananamonsters': 'packs of two base hunts in the spawn file',
    'importrooms': 'imported rooms with teleports to base map positions',
    'realmfrontier': 'the Realm War Frontier zones and their portals on the base map',
    'mapfixes': 'teleport fixes of tools/teleport_fixes.csv at base map positions',
    'deadholes': 'floor changes of tools/dead_holes.csv at base map positions',
    'startchest': 'the base starter chest at its base map position',
    'templetidy': "Cinderhold's temple on the base map",
    'lavaedges': 'lava edge strips of base hunts',
    'cryptfloors': 'corridors of base catacomb hunts',
    'huntgates': 'stock portals of base hunts (tools/hunt_gates.csv)',
    'huntannexes': 'portals into the hunt annexes next to base hunts',
    'waystonetrim': 'spawn fills of the base waystone maps',
    'questshowcase': 'the quest hall showcase of the base map',
    'decorflamesmap': 'flames of tools/decor_flames_map.csv at base map positions',
    'auditfixes': 'signs, a door, blockers and lamps of tools/map_audit_fixes.csv at base map positions',
    'xmascheck': "Cinderhold's Christmas decor rows (xmas_decor_config.lua) against the map",
    'hubnpcs': "the stalls of Cinderhold's teleport room (npc_booths_config.lua)",
    'poi': 'hunt marks from bestiary_spawns.lua of the base map (data/chaos_poi.lua keeps the old marks)',
}


def generated_world_active(target, ctx):
    """the world id while the map is (or this run makes it) a generated world, else None"""
    sys.path.insert(0, HERE)
    import install_world
    if ctx.get('world_dir'):
        try:
            return install_world.find_world(ctx['world_dir'])['id']
        except install_world.WorldError:
            return os.path.basename(os.path.normpath(ctx['world_dir']))
    m = install_world.installed_world(target)
    return m.get('world') if m else None


def step_gems(server, data, ctx):
    return tool_result(run_tool([tool('install_gems.py'), data], 'install_gems.py'))


def step_salvage(server, data, ctx):
    return tool_result(run_tool([tool('install_salvage.py'), data], 'install_salvage.py'))


def step_omens(server, data, ctx):
    return tool_result(run_tool([tool('install_omens.py'), data], 'install_omens.py'))


def step_ascended(server, data, ctx):
    return tool_result(run_tool([tool('install_ascended.py'), data], 'install_ascended.py'))


def step_factions(server, data, ctx):
    return tool_result(run_tool([tool('install_factions.py'), data], 'install_factions.py'))


def step_pouches(server, data, ctx):
    return tool_result(run_tool([tool('install_pouches.py'), data], 'install_pouches.py'))


def step_storefood(server, data, ctx):
    return tool_result(run_tool([tool('install_store_food.py'), data], 'install_store_food.py'))


def step_depot(server, data, ctx):
    return tool_result(run_tool([tool('patch_base_depot.py'), data], 'patch_base_depot.py'))


def step_starterbackpack(server, data, ctx):
    return tool_result(run_tool([tool('patch_starter_backpack.py'), data], 'patch_starter_backpack.py'))


STEPS.insert(STEPS.index('depot') + 1, 'starterbackpack')


def step_charms(server, data, ctx):
    return tool_result(run_tool([tool('install_charms.py'), data], 'install_charms.py'))


def step_craftlayer(server, data, ctx):
    # O870: the essences and socket runes (copies of stock nodes, no new sprite); a missing source node is a warning
    args = [tool('install_craftlayer.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'install_craftlayer.py'))


STEPS.insert(STEPS.index('charms') + 1, 'craftlayer')  # after the charms (stock looks, ids 60001-60038)


def step_trophies(server, data, ctx):
    # O932: the boss trophies (copies of the hideout trophy decorations' stock nodes, no new sprite); a missing source
    # node is a warning
    args = [tool('install_trophies.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'install_trophies.py'))


STEPS.insert(STEPS.index('craftlayer') + 1, 'trophies')  # after the crafting layer (stock looks, ids 60301-60342)


def step_professions(server, data, ctx):
    return tool_result(run_tool([tool('install_professions.py'), data], 'install_professions.py'))


def step_gamble(server, data, ctx):
    return tool_result(run_tool([tool('install_gamble.py'), data], 'install_gamble.py'))


def step_conquest(server, data, ctx):
    return tool_result(run_tool([tool('install_conquest.py'), data], 'install_conquest.py'))


STEPS.insert(STEPS.index('gamble') + 1, 'conquest')  # the Conquest vendor NPC, next to the Gambler's step


def step_candlemarks(server, data, ctx):
    return tool_result(run_tool([tool('install_candlemarks.py'), data], 'install_candlemarks.py'))


STEPS.insert(STEPS.index('gamble') + 1, 'candlemarks')  # the Candlemark shop NPC, right after the Gambler's step


def step_servicenpcs(server, data, ctx):
    return tool_result(run_tool([tool('install_service_npcs.py'), data], 'install_service_npcs.py'))


STEPS.insert(STEPS.index('candlemarks') + 1, 'servicenpcs')  # the service NPCs (their stalls in the hub), after Osric


def step_pinnacle(server, data, ctx):
    return tool_result(run_tool([tool('install_pinnacle.py'), data], 'install_pinnacle.py'))


STEPS.insert(STEPS.index('servicenpcs') + 1, 'pinnacle')  # the Keeper of the Pinnacle NPC (O667), after the service NPCs


def step_apothecary(server, data, ctx):
    return tool_result(run_tool([tool('install_apothecary.py'), data], 'install_apothecary.py'))


STEPS.insert(STEPS.index('servicenpcs') + 1, 'apothecary')  # Veyra the Apothecary (hub supplies), before runes / potions / itemprices read the shops


def step_idlekick(server, data, ctx):
    return tool_result(run_tool([tool('patch_base_idle_kick.py'), server], 'patch_base_idle_kick.py'))


STEPS.insert(STEPS.index('candlemarks') + 1, 'idlekick')  # config.lua: idle characters stay online (Candlemarks)


def step_baserain(server, data, ctx):
    return tool_result(run_tool([tool('patch_base_rain.py'), server], 'patch_base_rain.py'))


STEPS.insert(STEPS.index('idlekick') + 1, 'baserain')  # config.lua: the base weather's rain off (the Chaos weather replaces it)


def step_baseraids(server, data, ctx):
    args = [tool('patch_base_raids.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_base_raids.py'))


STEPS.insert(STEPS.index('baserain') + 1, 'baseraids')  # raids that name a monster the server does not have


def step_loginoutfit(server, data, ctx):
    args = [tool('patch_base_login_outfit.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_base_login_outfit.py'))


STEPS.insert(STEPS.index('baseraids') + 1, 'loginoutfit')  # login.lua: the first login opens no outfit window (O761)


def step_loginlook(server, data, ctx):
    args = [tool('patch_base_login_look.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_base_login_look.py'))


STEPS.insert(STEPS.index('loginoutfit') + 1, 'loginlook')  # login.lua: the stored look only for a look that cannot be worn (O822)


def step_premiumxp(server, data, ctx):
    args = [tool('patch_premium_xp.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_premium_xp.py'))


STEPS.insert(STEPS.index('loginlook') + 1, 'premiumxp')  # player.lua: no premium experience bonus (O868, free to play)


def step_shopprices(server, data, ctx):
    return tool_result(run_tool([tool('patch_shop_prices.py'), server], 'patch_shop_prices.py'))


def step_widespellids(server, data, ctx):
    return tool_result(run_tool([tool('patch_wide_spell_ids.py'), server], 'patch_wide_spell_ids.py'))


STEPS.insert(STEPS.index('baseraids') + 1, 'widespellids')  # config.lua: chaosWideSpellIds = false is written once, never overwritten


STEPS.insert(STEPS.index('widespellids') + 1, 'shopprices')  # modules.lua: the trade window prices -1 as 0


def step_castport(server, data, ctx):
    return tool_result(run_tool([tool('patch_cast_port.py'), server], 'patch_cast_port.py'))


STEPS.insert(STEPS.index('shopprices') + 1, 'castport')  # config.lua: the live cast port (127.0.0.1 only)


def step_occupiedprices(server, data, ctx):
    return tool_result(run_tool([tool('patch_occupied_prices.py'), server], 'patch_occupied_prices.py'))


STEPS.insert(STEPS.index('castport') + 1, 'occupiedprices')  # modules.lua: occupied town shops 1.25x / 0.75x


def step_supports(server, data, ctx):
    return tool_result(run_tool([tool('install_supports.py'), data], 'install_supports.py'))


def step_monsters(server, data, ctx):
    xml = os.path.join(data, 'monster', 'monsters.xml')
    root = os.path.join(data, 'monster', 'monsters', 'chaos')
    if not os.path.isfile(xml):
        return False, ['missing ' + xml], []
    lines = []
    for folder, dirs, files in os.walk(root):
        dirs.sort()
        if not any(f.endswith('.xml') for f in files):
            continue
        ok, out = run_tool([tool('register_monsters.py'), xml, folder], 'register_monsters.py')
        rel = os.path.relpath(folder, data).replace(os.sep, '/')
        lines += ['%s: %s' % (rel, line) for line in out]
        if not ok:
            return False, lines, []
    return True, lines, []


def step_debuffs(server, data, ctx):
    return tool_result(run_tool([tool('patch_debuff_durations.py'), data], 'patch_debuff_durations.py'))


STEPS.insert(STEPS.index('monsters') + 1, 'debuffs')  # after the Chaos monsters are registered (base and Chaos files)


def look_dry_flag(data, ctx):
    """The --dry-run flag of a look step (LOOK_STEPS, O1055). The look steps rewrite one another's work: baselooks puts the committed
    look back, then every later map moves it on. With --dry-run on each of them a later step met the look an earlier one only
    reported, and the dry run of an installed server stopped where the real run passes (monsterdonorlooks: Banshee on 3744 of
    pair 86, Infernal Phantom on 3588 of pair 81). So in a dry run they write: DATA_DIR is then the throwaway copy of
    make_dry_copy, and the change report counts their files as it counts a real run's. A dry run on the real folder keeps the flag,
    and so does a copy whose look folders lead out of it (look_links_out: make_dry_copy keeps symbolic links)."""
    if not ctx['dry']:
        return []
    real = os.path.realpath(os.path.join(ctx['server'], 'data'))
    if os.path.realpath(data) == real:
        return ['--dry-run']
    if 'look_links_out' not in ctx:
        ctx['look_links_out'] = look_links_out(data)
        if ctx['look_links_out']:
            say('    WARNING: the dry copy links out of itself (%s): the look steps only report, as before O1055, and a later one'
                ' may stop on a look an earlier one did not write' % ', '.join(ctx['look_links_out'][:3]))
    return ['--dry-run'] if ctx['look_links_out'] else []


LOOK_FOLDERS = ('monster', 'scripts', 'lib')   # what the look steps write: monster files, scripts/chaos/bounty_pool.lua


def look_links_out(data):
    """the paths (relative to data) under LOOK_FOLDERS that are symbolic links resolving outside data: a step that writes through
    one would write the real server's file"""
    root = os.path.realpath(data)
    out = []
    for top in LOOK_FOLDERS:
        start = os.path.join(data, top)
        cands = [start] if os.path.lexists(start) else []
        if os.path.isdir(start) and not os.path.islink(start):
            for dp, dn, fs in os.walk(start):
                cands += [os.path.join(dp, n) for n in dn + fs]
        for c in cands:
            if os.path.islink(c):
                r = os.path.realpath(c)
                if r != root and not r.startswith(root + os.sep):
                    out.append(os.path.relpath(c, data).replace(os.sep, '/'))
    return sorted(out)


LOOK_STEPS = ('monsterrecolour', 'baselooks', 'monsterdonorlooks', 'monsterwstlooks', 'funlooks', 'monstercreaturelooks',
              'monsterswaplooks', 'monstermalgrathlook', 'monsterpixellablooks', 'monsterdrivelooks', 'monsterrelooklooks',
              'obliquemonsters', 'realmwarbosses', 'campaignbossart', 'monsterdonor2looks')


def step_monsterrecolour(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 69) is in the tool; its warning reaches the report
    args = [tool('install_monster_recolour.py'), data] + look_dry_flag(data, ctx)
    return tool_result_warn(run_tool(args, 'install_monster_recolour.py'))


STEPS.insert(STEPS.index('monsters') + 1, 'monsterrecolour')  # right after the file copy and the registration (pair 69: the copies' outfit ids)


def step_corpses(server, data, ctx):
    return tool_result(run_tool([tool('patch_corpse_decay.py'), data], 'patch_corpse_decay.py'))


STEPS.insert(STEPS.index('sql'), 'corpses')  # late: after every step that adds corpse items to items.xml


def step_lootbag(server, data, ctx):
    return tool_result(run_tool([tool('patch_monster_corpses.py'), data], 'patch_monster_corpses.py'))


STEPS.insert(STEPS.index('corpses') + 1, 'lootbag')  # after corpses: the bag's own decay wins over the 5 minute scaling


def step_spawns(server, data, ctx):
    return tool_result(run_tool([tool('patch_base_spawns.py'), data, '--config', os.path.join(server, 'config.lua')],
                                'patch_base_spawns.py'))


def step_spawnfields(server, data, ctx):
    if ctx['dry']:
        # the dry copy has no map: read the real one, write nothing
        real = os.path.join(ctx['server'], 'data')
        return tool_result(run_tool([tool('patch_spawn_fields.py'), real, '--dry-run'], 'patch_spawn_fields.py'))
    return tool_result(run_tool([tool('patch_spawn_fields.py'), data], 'patch_spawn_fields.py'))


STEPS.insert(STEPS.index('spawns') + 1, 'spawnfields')  # next to the spawns step (map only: no order needs)


def step_worldscripts(server, data, ctx):
    # O988: on a generated world (install_world.py's marker, or this run's --world) the base global events that name base map
    # positions go off (yasir.lua, the spy holes, ...: patch_world_base_scripts.py --off), and monsters.xml loses its dead
    # wrong-case first lines (patch_base_spawns.py --registry-only: step spawns, which does it on the base map, is skipped
    # there). On the base map the events come back (--on)
    gen = generated_world_active(server, ctx)
    dry = ['--dry-run'] if ctx['dry'] else []
    ok, lines = run_tool([tool('patch_world_base_scripts.py'), data, '--off' if gen else '--on'] + dry, 'patch_world_base_scripts.py')
    if not ok or not gen:
        return ok, lines, []
    ok2, more = run_tool([tool('patch_base_spawns.py'), data, '--config', os.path.join(server, 'config.lua'), '--registry-only'] + dry,
                         'patch_base_spawns.py')
    return ok2, lines + more, []


STEPS.insert(STEPS.index('spawnfields') + 1, 'worldscripts')  # after spawns (its registry fix on the base map); not in OLD_MAP_STEPS


def step_tileguards(server, data, ctx):
    args = [tool('patch_base_tile_guards.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_base_tile_guards.py'))


STEPS.insert(STEPS.index('worldscripts') + 1, 'tileguards')  # next to worldscripts (the same events); runs on every map


def step_spells(server, data, ctx):
    # the stock cure spells go first: their ids belong to the Chaos block now (retire_cure_spells.py)
    ok, lines = run_tool([tool('retire_cure_spells.py'), data], 'retire_cure_spells.py')
    if not ok:
        return False, lines, []
    # the 15-spell cap (patch_spell_cap.py): after add_vocations.py (vocations step), before the tools that renumber,
    # rename and tune the stock spells
    ok, more = run_tool([tool('patch_spell_cap.py'), data], 'patch_spell_cap.py')
    lines += more
    if not ok:
        return False, lines, []
    # O1000: the stock ids over 255 move below 256 first (patch_spell_ids.py), so the O982 ids 256-444 of the Chaos block
    # never meet a stock id (Headsman's Hurl 261, Hallowed Ground 268, Bewitching Hex 391, Arcane Ripple 394) when
    # chaosWideSpellIds is true
    ok, more = run_tool([tool('patch_spell_ids.py'), data], 'patch_spell_ids.py')
    lines += more
    if not ok:
        return False, lines, []
    ok, more = run_tool([tool('register_spells.py'), data], 'register_spells.py')
    lines += more
    if not ok:
        return False, lines, []
    # CLASS HOOK (see the docstring): installers of the class lines, run after the Chaos spell block exists
    for hook in class_hooks():
        ok, more = run_tool([hook, data], os.path.basename(hook))
        lines += ['[%s] %s' % (os.path.basename(hook), line) for line in more]
        if not ok:
            return False, lines, []
    sql_out = os.path.join(ctx['tmp'], 'rename_spells.sql')
    ok, more = run_tool([tool('rename_spells.py'), data, '--sql', sql_out], 'rename_spells.py')
    lines += more
    if ok and os.path.isfile(sql_out):
        ctx['rename_sql'] = sql_out
    if ok:
        ok, more = run_tool([tool('patch_spell_timings.py'), data], 'patch_spell_timings.py')
        lines += more
    if ok:
        ok, more = run_tool([tool('patch_aoe_damage.py'), data], 'patch_aoe_damage.py')
        lines += more
    if ok:
        ok, more = run_tool([tool('patch_mystic_stock_fx.py'), data], 'patch_mystic_stock_fx.py')
        lines += more
    if ok:
        ok, more = run_tool([tool('patch_stock_spell_inputs.py'), data], 'patch_stock_spell_inputs.py')
        lines += more
    if ok:
        ok, more = run_tool([tool('patch_free_spells.py'), data], 'patch_free_spells.py')
        lines += more
    warn = unregistered_spell_fragments(data) + unknown_monster_spells(data)
    return ok, lines, warn


def step_archery(server, data, ctx):
    return tool_result(run_tool([tool('patch_base_archery.py'), data], 'patch_base_archery.py'))


def step_weapongrowth(server, data, ctx):
    args = [tool('patch_stock_weapon_growth.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_stock_weapon_growth.py'))


STEPS.insert(STEPS.index('throwables') + 1, 'weapongrowth')  # O472: after archery (the launchers' attack holds the ammunition) and throwables


def step_throwables(server, data, ctx):
    return tool_result(run_tool([tool('patch_base_throwables.py'), data], 'patch_base_throwables.py'))


def step_uniqueequip(server, data, ctx):
    return tool_result(run_tool([tool('install_unique_equip.py'), data], 'install_unique_equip.py'))


def step_itemnames(server, data, ctx):
    return tool_result(run_tool([tool('patch_base_item_names.py'), data], 'patch_base_item_names.py'))


def step_basemonsters(server, data, ctx):
    return tool_result(run_tool([tool('patch_base_monsters.py'), data], 'patch_base_monsters.py'))


STEPS.insert(STEPS.index('itemnames') + 1, 'basemonsters')  # after itemnames, which turns old loot names into ids


def step_baselooks(server, data, ctx):
    args = [tool('patch_base_looks.py'), data] + look_dry_flag(data, ctx)
    return tool_result(run_tool(args, 'patch_base_looks.py'))


STEPS.insert(STEPS.index('basemonsters') + 1, 'baselooks')  # sheet / kit looks on base monsters (names: monsternames)


def step_monsterdonorlooks(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 70) is in the tool; its warning reaches the report
    args = [tool('install_monster_donor_looks.py'), data] + look_dry_flag(data, ctx)
    return tool_result_warn(run_tool(args, 'install_monster_donor_looks.py'))


STEPS.insert(STEPS.index('baselooks') + 1, 'monsterdonorlooks')  # the donor looks (pair 70) go over the base files after the base looks


def step_monsterwstlooks(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 71) is in the tool; its warning reaches the report
    args = [tool('install_monster_wst_looks.py'), data] + look_dry_flag(data, ctx)
    return tool_result_warn(run_tool(args, 'install_monster_wst_looks.py'))


STEPS.insert(STEPS.index('monsterdonorlooks') + 1, 'monsterwstlooks')  # the purchased looks (pair 71) go over the donor looks


def step_funlooks(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 72) is in the tool; its warning reaches the report
    args = [tool('install_fun_looks.py'), data] + look_dry_flag(data, ctx)
    return tool_result_warn(run_tool(args, 'install_fun_looks.py'))


STEPS.insert(STEPS.index('monsterwstlooks') + 1, 'funlooks')  # the new Dusk Moth look (pair 72)


def step_monstercreaturelooks(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 73) is in the tool; its warning reaches the report
    args = [tool('install_monster_creature_looks.py'), data] + look_dry_flag(data, ctx)
    return tool_result_warn(run_tool(args, 'install_monster_creature_looks.py'))


STEPS.insert(STEPS.index('funlooks') + 1, 'monstercreaturelooks')  # the creature pack looks (pair 73) go over every earlier look


def step_monsterswaplooks(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 73) is in the tool; its warning reaches the report
    args = [tool('install_monster_swap_looks.py'), data] + look_dry_flag(data, ctx)
    return tool_result_warn(run_tool(args, 'install_monster_swap_looks.py'))


STEPS.insert(STEPS.index('monstercreaturelooks') + 1, 'monsterswaplooks')  # the look swaps of O619 (pair 73) go over every earlier look


def step_monstermalgrathlook(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 74) is in the tool; its warning reaches the report
    args = [tool('install_monster_malgrath_look.py'), data] + look_dry_flag(data, ctx)
    return tool_result_warn(run_tool(args, 'install_monster_malgrath_look.py'))


STEPS.insert(STEPS.index('monsterswaplooks') + 1, 'monstermalgrathlook')  # Malgrath's outfit (pair 74) goes after the look swaps


def step_monsterpixellablooks(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 74) is in the tool; its warning reaches the report
    args = [tool('install_monster_pixellab_looks.py'), data] + look_dry_flag(data, ctx)
    return tool_result_warn(run_tool(args, 'install_monster_pixellab_looks.py'))


STEPS.insert(STEPS.index('monstermalgrathlook') + 1, 'monsterpixellablooks')  # the PixelLab monsters (pair 74) go over every earlier look


def step_monsterdrivelooks(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 81) is in the tool; its warning reaches the report
    args = [tool('install_monster_drive_looks.py'), data] + look_dry_flag(data, ctx)
    return tool_result_warn(run_tool(args, 'install_monster_drive_looks.py'))


STEPS.insert(STEPS.index('monsterpixellablooks') + 1, 'monsterdrivelooks')  # the Drive pack monsters (pair 81) go over every earlier look


def step_monsterrelooklooks(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 86) is in the tool; its warning reaches the report
    args = [tool('install_monster_relook_looks.py'), data] + look_dry_flag(data, ctx)
    return tool_result_warn(run_tool(args, 'install_monster_relook_looks.py'))


STEPS.insert(STEPS.index('monsterdrivelooks') + 1, 'monsterrelooklooks')  # O768 (pair 86) goes over every earlier look


def step_monsterresists(server, data, ctx):
    args = [tool('patch_monster_resists.py'), data, '--quiet'] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_monster_resists.py'))


STEPS.insert(STEPS.index('basemonsters') + 1, 'monsterresists')  # resistance caps 40 / 75 in every monster file (O462)


def step_monsterflat(server, data, ctx):
    args = [tool('patch_monster_flat_defence.py'), data, '--quiet'] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_monster_flat_defence.py'))


# the flat armour and defence of every monster file capped by a level rule (O505): right after the resistance caps, the other rule of the
# monster files, and after `files` (it reads the installed bounty_pool.lua and monster_defence_config.lua) and `monsternames`
STEPS.insert(STEPS.index('monsterresists') + 1, 'monsterflat')


def step_gnometeleports(server, data, ctx):
    args = [tool('patch_gnome_teleports.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_gnome_teleports.py'))


STEPS.insert(STEPS.index('basemonsters') + 1, 'gnometeleports')  # the gnome city teleports open to everyone


def step_annihilatorsolo(server, data, ctx):
    args = [tool('patch_annihilator_solo.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_annihilator_solo.py'))


STEPS.insert(STEPS.index('gnometeleports') + 1, 'annihilatorsolo')  # the Annihilator quest soloable


def step_astrodoor(server, data, ctx):
    args = [tool('patch_astro_door.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_astro_door.py'))


STEPS.insert(STEPS.index('annihilatorsolo') + 1, 'astrodoor')  # the Astro tower door open to everyone (a hunt spawn behind it)


def step_huntroofs(server, data, ctx):
    if ctx['dry']:
        # the dry copy has no map: read the real one, write nothing
        real = os.path.join(ctx['server'], 'data')
        mp = ctx.get('dry_map') or tool_map_path(real)
        if not mp:
            return tool_result((False, ['no map in %s/world' % real]))
        # the items come from the dry copy (pack33items has run on it), the map from the real server
        return tool_result(run_tool([tool('patch_hunt_roofs.py'), data, '--dry-run', '--map', mp], 'patch_hunt_roofs.py'))
    return tool_result(run_tool([tool('patch_hunt_roofs.py'), data], 'patch_hunt_roofs.py'))


STEPS.insert(STEPS.index('astrodoor') + 1, 'huntroofs')  # the Bone hunt's roofs by the Astro tower (needs pack33items' roof items)


def step_absorbceiling(server, data, ctx):
    args = [tool('patch_absorb_ceiling.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_absorb_ceiling.py'))


STEPS.insert(STEPS.index('annihilatorsolo') + 1, 'absorbceiling')  # the absorb ceiling (75 percent) in the base event


def step_absorbplayer(server, data, ctx):
    args = [tool('patch_base_absorb_player.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_base_absorb_player.py'))


STEPS.insert(STEPS.index('absorbceiling') + 1, 'absorbplayer')  # the player defence layer takes the absorb (O464): after the ceiling patch


def step_cheststorage(server, data, ctx):
    args = [tool('patch_base_chest_storage.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_base_chest_storage.py'))


STEPS.insert(STEPS.index('absorbplayer') + 1, 'cheststorage')  # the quest chest uid 37121 off the ship storage (O1038)


def step_armourlayer(server, data, ctx):
    args = [tool('patch_base_armor_percent.py'), server] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_base_armor_percent.py'))


STEPS.insert(STEPS.index('absorbplayer') + 1, 'armourlayer')  # config.lua armorPercentMax = 0 (O464)


def step_badges(server, data, ctx):
    args = [tool('patch_badges.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_badges.py'))


def step_openpotions(server, data, ctx):
    args = [tool('patch_open_potions.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_open_potions.py'))


STEPS.insert(STEPS.index('vocations') + 1, 'openpotions')  # every class drinks every potion, after the class lists are added
STEPS.insert(STEPS.index('absorbceiling') + 1, 'badges')  # the badge slot: after itemnames (loot by name)


def step_prizes(server, data, ctx):
    args = [tool('patch_prizes.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_prizes.py'))


STEPS.insert(STEPS.index('badges') + 1, 'prizes')  # after badges (its retired ids) and basecrafting (CraftGuard)


def step_roulette(server, data, ctx):
    args = [tool('patch_roulette.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_roulette.py'))


STEPS.insert(STEPS.index('prizes') + 1, 'roulette')  # the pool after the prizes hook (same roulette script)


def step_jewelry(server, data, ctx):
    args = [tool('patch_base_jewelry.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_base_jewelry.py'))


STEPS.insert(STEPS.index('prizes') + 1, 'jewelry')  # rings and necklaces as gear: after archery (might ring key)


def step_migrations(server, data, ctx):
    return tool_result(run_tool([tool('patch_base_migrations.py'), data], 'patch_base_migrations.py'))


STEPS.insert(STEPS.index('basemonsters') + 1, 'migrations')  # data/migrations/*.lua (no order needs)


def step_towns(server, data, ctx):
    if ctx['dry']:
        # the dry copy has no map: read the real one, write nothing
        real = os.path.join(ctx['server'], 'data')
        return tool_result(run_tool([tool('patch_base_towns.py'), real, '--dry-run'], 'patch_base_towns.py'))
    return tool_result(run_tool([tool('patch_base_towns.py'), data], 'patch_base_towns.py'))


def step_npcnames(server, data, ctx):
    return tool_result(run_tool([tool('patch_base_npc_names.py'), data], 'patch_base_npc_names.py'))


def step_runes(server, data, ctx):
    return tool_result(run_tool([tool('install_rune_supply.py'), data], 'install_rune_supply.py'))


STEPS.insert(STEPS.index('npcnames') + 1, 'runes')  # after npcnames: the vendors by their Chaos names (hash before it)


def step_npccurrency(server, data, ctx):
    args = [tool('patch_npc_currency.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_npc_currency.py'))


STEPS.insert(STEPS.index('worldtexts') + 1, 'npccurrency')  # after the world names: the set names read as they are shown


def step_npclooks(server, data, ctx):
    args = [tool('install_npc_looks.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'install_npc_looks.py'))


STEPS.insert(STEPS.index('npccurrency') + 1, 'npclooks')  # O1035: after npcnames (the Chaos names it reads), next to the NPC steps


def step_tasknpc(server, data, ctx):
    args = [tool('patch_task_npc.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_task_npc.py'))


STEPS.insert(STEPS.index('npcnames') + 1, 'tasknpc')  # the task NPC and its kills (found by their stock lines)


def step_meleeskill(server, data, ctx):
    args = [tool('patch_melee_skill.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_melee_skill.py'))


STEPS.insert(STEPS.index('sql'), 'meleeskill')  # late: after every step that adds items with skills to items.xml


def step_skillstages(server, data, ctx):
    args = [tool('patch_skill_stages.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_skill_stages.py'))


STEPS.insert(STEPS.index('meleeskill') + 1, 'skillstages')  # independent of the others: one base script, no items


def step_itemprices(server, data, ctx):
    return tool_result(run_tool([tool('install_item_prices.py'), data], 'install_item_prices.py'))


STEPS.insert(STEPS.index('runes') + 1, 'itemprices')  # after runes: every NPC shop entry is written by then


def step_exercise(server, data, ctx):
    args = [tool('patch_exercise_weapons.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_exercise_weapons.py'))


STEPS.insert(STEPS.index('itemprices'), 'exercise')  # before itemprices: the NPC shop lists lose the retired chests first


def step_potions(server, data, ctx):
    return tool_result(run_tool([tool('install_potions.py'), data], 'install_potions.py'))


# after runes (shop entries by then), before itemprices (which reads every shop entry)
STEPS.insert(STEPS.index('itemprices'), 'potions')


def step_pickups(server, data, ctx):
    return tool_result_warn(run_tool([tool('install_pickups.py'), data], 'install_pickups.py'))  # client pair guard warning


STEPS.insert(STEPS.index('potions') + 1, 'pickups')  # the globes and the ember: own ids, no shop entries


def step_worldtexts(server, data, ctx):
    if ctx['dry']:
        # the dry copy has no map: the data files on the copy, the map texts read from the real map, nothing written
        ok, lines = run_tool([tool('patch_base_texts.py'), data, '--no-map'], 'patch_base_texts.py')
        if ok:
            real = os.path.join(ctx['server'], 'data')
            ok, more = run_tool([tool('patch_base_texts.py'), real, '--map-only', '--dry-run'], 'patch_base_texts.py')
            lines += more
        return tool_result((ok, lines))
    return tool_result(run_tool([tool('patch_base_texts.py'), data], 'patch_base_texts.py'))


def step_servername(server, data, ctx):
    return tool_result(run_tool([tool('patch_base_server_name.py'), data], 'patch_base_server_name.py'))


STEPS.insert(STEPS.index('worldtexts') + 1, 'servername')  # after worldtexts, which may rename part of a phrase first


def step_waypoints(server, data, ctx):
    return tool_result(run_tool([tool('patch_base_waypoints.py'), data], 'patch_base_waypoints.py'))


STEPS.insert(STEPS.index('worldtexts') + 1, 'waypoints')  # the base waypoint script asks waypoints_core.lua (O386)


def step_houses(server, data, ctx):
    return tool_result(run_tool([tool('patch_base_houses.py'), data], 'patch_base_houses.py'))


def step_poi(server, data, ctx):
    if ctx['dry']:
        # the dry copy has no map: read the real one, write into the copy
        real = os.path.join(ctx['server'], 'data')
        mp = tool_map_path(real)
        if not mp:
            return tool_result((False, ['no map in %s/world' % real]))
        return tool_result(run_tool([tool('gen_poi.py'), server, '--map', mp], 'gen_poi.py'))
    return tool_result(run_tool([tool('gen_poi.py'), server], 'gen_poi.py'))


def step_rewardchests(server, data, ctx):
    if ctx['dry']:
        # the dry copy has no map: read the real one; a changed map goes into the copy's temp folder, where the
        # contentareas step reads it
        real = os.path.join(ctx['server'], 'data')
        mp = tool_map_path(real)
        if not mp:
            return tool_result((False, ['no map in %s/world' % real]))
        out = os.path.join(ctx['tmp'], 'reward_chests.otbm')
        # the new chest item is in the copy's items.otb (the rewardchest step ran on it), not in the real one yet
        ok, lines = run_tool([tool('patch_reward_chests.py'), real, '--dry-run', '--map', mp, '--out', out,
                              '--items-otb', os.path.join(data, 'items', 'items.otb')], 'patch_reward_chests.py')
        if ok and os.path.isfile(out):
            ctx['dry_map'] = out
        return tool_result((ok, lines))
    return tool_result(run_tool([tool('patch_reward_chests.py'), data], 'patch_reward_chests.py'))


def step_contentareas(server, data, ctx):
    if ctx['dry']:
        # the dry copy has no map: read the real one (or the rewardchests step's patched copy), write nothing
        real = os.path.join(ctx['server'], 'data')
        mp = ctx.get('dry_map') or tool_map_path(real)
        if not mp:
            return tool_result((False, ['no map in %s/world' % real]))
        return tool_result_warn(run_tool([tool('install_content_areas.py'), data, '--dry-run', '--map', mp],
                                         'install_content_areas.py'))
    return tool_result_warn(run_tool([tool('install_content_areas.py'), data], 'install_content_areas.py'))


STEPS.insert(STEPS.index('houses') + 1, 'contentareas')  # after houses (map steps), before poi
STEPS.insert(STEPS.index('contentareas'), 'rewardchests')  # right before contentareas (same map, its placed check)


def step_mapfixes(server, data, ctx):
    if ctx['dry']:
        # the dry copy has no map: read the real one, write nothing
        real = os.path.join(ctx['server'], 'data')
        mp = ctx.get('dry_map') or tool_map_path(real)
        if not mp:
            return tool_result((False, ['no map in %s/world' % real]))
        return tool_result(run_tool([tool('patch_map_fixes.py'), real, '--dry-run', '--map', mp], 'patch_map_fixes.py'))
    return tool_result(run_tool([tool('patch_map_fixes.py'), data], 'patch_map_fixes.py'))


STEPS.insert(STEPS.index('contentareas') + 1, 'mapfixes')  # after contentareas (the hall's map), before poi


def step_apexhunts(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 84) is in the tool; its warning reaches the report. The dry copy has no
    # spawn file: read the real one, write nothing
    if ctx['dry']:
        real = os.path.join(ctx['server'], 'data')
        return tool_result_warn(run_tool([tool('install_apex_hunts.py'), real, '--dry-run'], 'install_apex_hunts.py'))
    return tool_result_warn(run_tool([tool('install_apex_hunts.py'), data], 'install_apex_hunts.py'))


STEPS.insert(STEPS.index('contentareas') + 1, 'apexhunts')  # right after contentareas wrote the plans' spawn blocks (O763, pair 84)



def step_importrooms(server, data, ctx):
    if ctx['dry']:
        # the dry copy has no map: read the real one (or a patched copy), write nothing
        real = os.path.join(ctx['server'], 'data')
        mp = ctx.get('dry_map') or tool_map_path(real)
        if not mp:
            return tool_result((False, ['no map in %s/world' % real]))
        return tool_result(run_tool([tool('install_import_rooms.py'), real, '--dry-run', '--map', mp], 'install_import_rooms.py'))
    return tool_result(run_tool([tool('install_import_rooms.py'), data], 'install_import_rooms.py'))


STEPS.insert(STEPS.index('apexhunts') + 1, 'importrooms')  # the imported rooms (O791), after the content areas, before mapfixes


def step_realmfrontier(server, data, ctx):
    # the Realm War Frontier (O864): only when --only names it; the tool's own gates (realmwar_config.lua enabled = true,
    # config.lua chaosClientPair >= 98) say why they skip, the pair's warning reaches the report. Dry run: the real map, no --write
    if 'realmfrontier' not in ctx.get('only', ()):
        return True, ['skipped: runs only with --only realmfrontier (Realm War Frontier, O864)'], []
    if ctx['dry']:
        real = os.path.join(ctx['server'], 'data')
        mp = ctx.get('dry_map') or tool_map_path(real)
        if not mp:
            return tool_result((False, ['no map in %s/world' % real]))
        return tool_result_warn(run_tool([tool('install_realm_frontier.py'), real, '--map', mp], 'install_realm_frontier.py'))
    return tool_result_warn(run_tool([tool('install_realm_frontier.py'), data, '--write'], 'install_realm_frontier.py'))


STEPS.insert(STEPS.index('importrooms') + 1, 'realmfrontier')  # the Realm War Frontier (O864), only with --only realmfrontier


def step_realmwar(server, data, ctx):
    # the Realm War NPC files (O864): inert while realmwar_config.lua says enabled = false (the Herald is placed only when on)
    if ctx['dry']:
        return tool_result(run_tool([tool('install_realmwar.py'), data, '--dry-run'], 'install_realmwar.py'))
    return tool_result(run_tool([tool('install_realmwar.py'), data], 'install_realmwar.py'))


STEPS.insert(STEPS.index('realmfrontier') + 1, 'realmwar')  # the Realm War NPC files (O864), inert while the war is off


def step_ashrite(server, data, ctx):
    # the Ashen Rite's pedlar NPC files (O922): inert while ashrite_config.lua says enabled = false (Vesk is placed only then)
    args = [tool('install_ashrite.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'install_ashrite.py'))


STEPS.insert(STEPS.index('realmwar') + 1, 'ashrite')  # the Ashen Rite pedlar NPC files (O922), inert while the rite is off


def step_carnaval(server, data, ctx):
    # the Ember Carnival's NPC files (O923): King Momo and the Ember Reveler, placed by carnaval.lua only while it is open
    args = [tool('install_carnaval.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'install_carnaval.py'))


STEPS.insert(STEPS.index('ashrite') + 1, 'carnaval')  # the Ember Carnival NPC files (O923)


def step_easter(server, data, ctx):
    # Ember Easter's exchange NPC files (O924): Ovidia is placed by easter_event.lua only while the event is open
    args = [tool('install_easter.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'install_easter.py'))


STEPS.insert(STEPS.index('carnaval') + 1, 'easter')  # Ember Easter's keeper NPC files (O924), placed only in the window


def step_aniversario(server, data, ctx):
    # the Cinders Anniversary's NPC files (O925): Celebrant Ilwen is placed only while the anniversary week is open
    args = [tool('install_aniversario.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'install_aniversario.py'))


STEPS.insert(STEPS.index('easter') + 1, 'aniversario')  # the Cinders Anniversary NPC files (O925)


def step_wanderingpaths(server, data, ctx):
    # the Wandering Paths' guide NPC files (O964): the Pathwarden, placed by wandering_paths.lua at startup
    args = [tool('install_wandering_paths.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'install_wandering_paths.py'))


STEPS.insert(STEPS.index('aniversario') + 1, 'wanderingpaths')  # the Wandering Paths guide NPC files (O964)


def step_ownermonsters(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 94) is in the tool; its warning reaches the report. The dry copy has no
    # spawn file: read the real one, write nothing
    if ctx['dry']:
        real = os.path.join(ctx['server'], 'data')
        return tool_result_warn(run_tool([tool('install_owner_monsters.py'), real, '--dry-run'], 'install_owner_monsters.py'))
    return tool_result_warn(run_tool([tool('install_owner_monsters.py'), data], 'install_owner_monsters.py'))


STEPS.insert(STEPS.index('apexhunts') + 1, 'ownermonsters')  # the owner's monsters (O841, pair 94), after the apex swaps, before importrooms


def step_obliquemonsters(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 96) is in the tool; its warning reaches the report
    args = [tool('install_monster_oblique_looks.py'), data] + look_dry_flag(data, ctx)
    return tool_result_warn(run_tool(args, 'install_monster_oblique_looks.py'))


STEPS.insert(STEPS.index('ownermonsters') + 1, 'obliquemonsters')  # O847 (pair 96), after every step that sets a look of its monsters


def step_realmwarbosses(server, data, ctx):
    # the three Realm War bosses (O864): the client pair guard (config.lua chaosClientPair >= 99) is in the tool
    args = [tool('install_monster_realmwar_looks.py'), data] + look_dry_flag(data, ctx)
    return tool_result_warn(run_tool(args, 'install_monster_realmwar_looks.py'))


STEPS.insert(STEPS.index('obliquemonsters') + 1, 'realmwarbosses')  # O864 (pair 99), the Realm War bosses


def step_packmonsters(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 109) is in the tool; its warning reaches the report. The dry copy has no
    # spawn file: read the real one, write nothing
    if ctx['dry']:
        real = os.path.join(ctx['server'], 'data')
        return tool_result_warn(run_tool([tool('install_pack_monsters.py'), real, '--dry-run'], 'install_pack_monsters.py'))
    return tool_result_warn(run_tool([tool('install_pack_monsters.py'), data], 'install_pack_monsters.py'))


STEPS.insert(STEPS.index('realmwarbosses') + 1, 'packmonsters')  # O909 (pair 109), the pack monsters, after every step that sets a look


def step_bananamonsters(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 118) is in the tool; its warning reaches the report. The dry copy has no
    # spawn file: read the real one, write nothing
    if ctx['dry']:
        real = os.path.join(ctx['server'], 'data')
        return tool_result_warn(run_tool([tool('install_banana_monsters.py'), real, '--dry-run'], 'install_banana_monsters.py'))
    return tool_result_warn(run_tool([tool('install_banana_monsters.py'), data], 'install_banana_monsters.py'))


STEPS.insert(STEPS.index('packmonsters') + 1, 'bananamonsters')  # O948 (pair 118), the Crimson Lich and the Stormguard, after packmonsters


def step_campaignbossart(server, data, ctx):
    # the seven act bosses of the campaign (O966): the client pair guard (config.lua chaosClientPair >= 120) is in the tool
    args = [tool('install_campaign_boss_art.py'), data] + look_dry_flag(data, ctx)
    return tool_result_warn(run_tool(args, 'install_campaign_boss_art.py'))


STEPS.insert(STEPS.index('bananamonsters') + 1, 'campaignbossart')  # O966 (pair 120), the act bosses' own art, after the last look step


def step_monsterdonor2looks(server, data, ctx):
    # seventeen hunt monsters of a second donated client, recoloured (O1062): the client pair guard (chaosClientPair >= 122) is in the tool
    args = [tool('install_monster_donor2_looks.py'), data] + look_dry_flag(data, ctx)
    return tool_result_warn(run_tool(args, 'install_monster_donor2_looks.py'))


STEPS.insert(STEPS.index('campaignbossart') + 1, 'monsterdonor2looks')  # O1062 (pair 122), after the last look step


def step_questshowcase(server, data, ctx):
    if ctx['dry']:
        real = os.path.join(ctx['server'], 'data')
        mp = ctx.get('dry_map') or tool_map_path(real)
        if not mp:
            return tool_result((False, ['no map in %s/world' % real]))
        return tool_result(run_tool([tool('patch_quest_showcase.py'), real, '--dry-run', '--map', mp], 'patch_quest_showcase.py'))
    return tool_result(run_tool([tool('patch_quest_showcase.py'), data], 'patch_quest_showcase.py'))


STEPS.insert(STEPS.index('mapfixes') + 1, 'questshowcase')  # after mapfixes (the quest hall's alcoves moved), before poi


def step_decorflamesmap(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 74) is in the tool; its warning reaches the report
    if ctx['dry']:
        real = os.path.join(ctx['server'], 'data')
        mp = ctx.get('dry_map') or tool_map_path(real)
        if not mp:
            return tool_result((False, ['no map in %s/world' % real]))
        return tool_result_warn(run_tool([tool('patch_decor_flames_map.py'), real, '--dry-run', '--map', mp],
                                         'patch_decor_flames_map.py'))
    return tool_result_warn(run_tool([tool('patch_decor_flames_map.py'), data], 'patch_decor_flames_map.py'))


STEPS.insert(STEPS.index('questshowcase') + 1, 'decorflamesmap')  # after the last map writer before poi (O788)


def step_xmascheck(server, data, ctx):
    # read only: the dry run reads the real map like the real run
    import client_pair
    ok, why = client_pair.allows(data, client_pair.PAIR_XMAS, 'xmascheck')
    if not ok:
        return True, [], [why.split('WARNING: ', 1)[-1]]
    real = os.path.join(ctx['server'], 'data') if ctx['dry'] else data
    mp = (ctx.get('dry_map') if ctx['dry'] else None) or tool_map_path(real)
    if not mp:
        return tool_result((False, ['no map in %s/world' % real]))
    good, lines = run_tool([tool('check_xmas_decor.py'), real, '--quiet', '--map', mp], 'check_xmas_decor.py')
    warn = [l.replace('REFUSED ', 'Christmas decor row refused: ', 1) for l in lines if l.startswith('REFUSED ')]
    if not good and not warn:
        return False, lines, []
    return True, [l for l in lines if not l.startswith('REFUSED ') and 'exited with status' not in l], warn


STEPS.insert(STEPS.index('decorflamesmap') + 1, 'xmascheck')  # read only, after the map writers (O792)


def step_placemarks(server, data, ctx):
    # read only on the map; the dry run reads the real map and writes nothing
    real = os.path.join(ctx['server'], 'data') if ctx['dry'] else data
    mp = (ctx.get('dry_map') if ctx['dry'] else None) or tool_map_path(real)
    if not mp:
        return tool_result((False, ['no map in %s/world' % real]))
    args = [tool('gen_place_marks.py'), data, '--map', mp] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'gen_place_marks.py'))


STEPS.insert(STEPS.index('xmascheck') + 1, 'placemarks')  # O889: after the map writers, reads the map only


def step_auditfixes(server, data, ctx):
    if ctx['dry']:
        # the dry copy has no map: read the real one, write nothing
        real = os.path.join(ctx['server'], 'data')
        mp = ctx.get('dry_map') or tool_map_path(real)
        if not mp:
            return tool_result((False, ['no map in %s/world' % real]))
        return tool_result(run_tool([tool('patch_map_audit_fixes.py'), real, '--dry-run', '--map', mp],
                                    'patch_map_audit_fixes.py'))
    return tool_result(run_tool([tool('patch_map_audit_fixes.py'), data], 'patch_map_audit_fixes.py'))


STEPS.insert(STEPS.index('xmascheck'), 'auditfixes')  # O1043: after decorflamesmap, before the read-only map steps


def step_fixhouses(server, data, ctx):
    # fix_houses.py takes the server folder (config.lua names the map and its house file)
    if ctx['dry']:
        real = os.path.join(ctx['server'], 'data')
        mp = ctx.get('dry_map') or tool_map_path(real)
        if not mp:
            return tool_result((False, ['no map in %s/world' % real]))
        return tool_result(run_tool([tool('fix_houses.py'), ctx['server'], '--dry-run', '--map', mp, '--limit', '5'],
                                    'fix_houses.py'))
    return tool_result(run_tool([tool('fix_houses.py'), server, '--write', '--limit', '5'], 'fix_houses.py'))


STEPS.insert(STEPS.index('auditfixes') + 1, 'fixhouses')  # O1043: after the map writers that touch house tiles


def step_deadholes(server, data, ctx):
    if ctx['dry']:
        # the dry copy has no map: read the real one, write nothing
        real = os.path.join(ctx['server'], 'data')
        mp = ctx.get('dry_map') or tool_map_path(real)
        if not mp:
            return tool_result((False, ['no map in %s/world' % real]))
        return tool_result(run_tool([tool('patch_dead_holes.py'), real, '--dry-run', '--map', mp], 'patch_dead_holes.py'))
    return tool_result(run_tool([tool('patch_dead_holes.py'), data], 'patch_dead_holes.py'))


STEPS.insert(STEPS.index('mapfixes') + 1, 'deadholes')  # after mapfixes (the hall and the earlier fixes), before poi


def step_huntgates(server, data, ctx):
    if ctx['dry']:
        # the dry copy has no map: read the real one, write nothing
        real = os.path.join(ctx['server'], 'data')
        mp = ctx.get('dry_map') or tool_map_path(real)
        if not mp:
            return tool_result((False, ['no map in %s/world' % real]))
        return tool_result(run_tool([tool('patch_hunt_gates.py'), real, '--dry-run', '--map', mp], 'patch_hunt_gates.py'))
    return tool_result(run_tool([tool('patch_hunt_gates.py'), data], 'patch_hunt_gates.py'))


STEPS.insert(STEPS.index('deadholes') + 1, 'huntgates')  # after deadholes (the map's own dead ends), before poi


def step_huntannexes(server, data, ctx):
    if ctx['dry']:
        real = os.path.join(ctx['server'], 'data')
        mp = ctx.get('dry_map') or tool_map_path(real)
        if not mp:
            return tool_result((False, ['no map in %s/world' % real]))
        return tool_result(run_tool([tool('patch_hunt_annexes.py'), real, '--dry-run', '--map', mp], 'patch_hunt_annexes.py'))
    return tool_result(run_tool([tool('patch_hunt_annexes.py'), data], 'patch_hunt_annexes.py'))


STEPS.insert(STEPS.index('huntgates') + 1, 'huntannexes')  # after huntgates (the hunts' own portals), before poi


def step_waystonetrim(server, data, ctx):
    if ctx['dry']:
        real = os.path.join(ctx['server'], 'data')
        mp = ctx.get('dry_map') or tool_map_path(real)
        if not mp:
            return tool_result((False, ['no map in %s/world' % real]))
        return tool_result(run_tool([tool('patch_waystone_trim.py'), real, '--dry-run', '--map', mp], 'patch_waystone_trim.py'))
    return tool_result(run_tool([tool('patch_waystone_trim.py'), data], 'patch_waystone_trim.py'))


STEPS.insert(STEPS.index('huntannexes') + 1, 'waystonetrim')  # after huntannexes (map steps), before poi


def step_lavaedges(server, data, ctx):
    if ctx['dry']:
        # the dry copy has no map: read the real one, write nothing
        real = os.path.join(ctx['server'], 'data')
        mp = ctx.get('dry_map') or tool_map_path(real)
        if not mp:
            return tool_result((False, ['no map in %s/world' % real]))
        return tool_result(run_tool([tool('patch_lava_edges.py'), real, '--dry-run', '--map', mp], 'patch_lava_edges.py'))
    return tool_result(run_tool([tool('patch_lava_edges.py'), data], 'patch_lava_edges.py'))


STEPS.insert(STEPS.index('deadholes') + 1, 'lavaedges')  # after deadholes (map steps), before poi


def step_cryptfloors(server, data, ctx):
    if ctx['dry']:
        real = os.path.join(ctx['server'], 'data')
        mp = ctx.get('dry_map') or tool_map_path(real)
        if not mp:
            return tool_result((False, ['no map in %s/world' % real]))
        return tool_result(run_tool([tool('patch_crypt_floors.py'), real, '--dry-run', '--map', mp], 'patch_crypt_floors.py'))
    return tool_result(run_tool([tool('patch_crypt_floors.py'), data], 'patch_crypt_floors.py'))


STEPS.insert(STEPS.index('lavaedges') + 1, 'cryptfloors')  # after lavaedges (map steps), before poi


def step_startchest(server, data, ctx):
    if ctx['dry']:
        # the dry copy has no map: read the real one, write nothing (the script rename is only listed)
        real = os.path.join(ctx['server'], 'data')
        mp = ctx.get('dry_map') or tool_map_path(real)
        if not mp:
            return tool_result((False, ['no map in %s/world' % real]))
        return tool_result(run_tool([tool('patch_start_chest.py'), data, '--dry-run', '--map', mp], 'patch_start_chest.py'))
    return tool_result(run_tool([tool('patch_start_chest.py'), data], 'patch_start_chest.py'))


STEPS.insert(STEPS.index('deadholes') + 1, 'startchest')  # after deadholes (map steps), before poi


def step_templetidy(server, data, ctx):
    if ctx['dry']:
        # the dry copy has no map: read the real one, write nothing (the floating texts are read from the copy)
        real = os.path.join(ctx['server'], 'data')
        mp = ctx.get('dry_map') or tool_map_path(real)
        if not mp:
            return tool_result((False, ['no map in %s/world' % real]))
        return tool_result(run_tool([tool('patch_temple_tidy.py'), data, '--dry-run', '--map', mp], 'patch_temple_tidy.py'))
    return tool_result(run_tool([tool('patch_temple_tidy.py'), data], 'patch_temple_tidy.py'))


STEPS.insert(STEPS.index('startchest') + 1, 'templetidy')  # after startchest (the chest's floating text), before poi


def step_hubnpcs(server, data, ctx):
    sys.path.insert(0, HERE)
    import late_game
    cfg = os.path.join(server, 'config.lua')
    name = late_game.map_name(open(cfg, encoding='utf-8', errors='surrogateescape').read()) \
        if os.path.isfile(cfg) else None
    if not name:
        return tool_result((False, ['%s: mapName not found' % cfg]))
    spawn = os.path.join(data, 'world', name + '-spawn.xml')
    # with --dry-run, data is the dry copy (it has the spawn file): the change goes there
    return tool_result(run_tool([tool('patch_hub_npcs.py'), data, '--spawn', spawn], 'patch_hub_npcs.py'))


STEPS.insert(STEPS.index('poi'), 'hubnpcs')  # after npcnames and mapfixes, right before poi (which reads the spawns)


def tool_map_path(data_dir):
    sys.path.insert(0, HERE)
    import patch_base_towns
    return patch_base_towns.map_path(data_dir)


RESTORE_SUFFIX = '.restore'


def restore_marker(data):
    """(map path, marker path) when the marker file <map>.otbm.restore exists next to the map, else (None, None). The marker is
    how a plan that changed after it was placed gets its map back (server/README.md "Hunt annexes (O337)", "Restore the map"):
    install_content_areas.py refuses a placed plan whose tiles changed and asks for the map from <map>.otbm.bak"""
    mp = tool_map_path(data)
    if mp and os.path.exists(mp + RESTORE_SUFFIX):
        return mp, mp + RESTORE_SUFFIX
    return None, None


def restore_map(data, dry, log):
    """the marker: <map>.otbm.bak (the base map before the first content install) replaces <map>.otbm, written through a
    temporary file. Returns the marker path to remove after a successful run, or None. Nothing is written in a dry run"""
    mp, marker = restore_marker(data)
    if not marker:
        return None
    bak = mp + '.bak'
    if not os.path.isfile(bak):
        log('restore marker %s found but there is no %s: the map stays; remove the marker' % (marker, bak))
        return None
    if dry:
        log('restore marker found: the map would be restored from %s first' % bak)
        return None
    tmp = mp + '.restore.tmp'
    shutil.copyfile(bak, tmp)
    os.replace(tmp, mp)
    log('restore marker found: %s restored from %s (every map step runs again on it)' % (os.path.basename(mp), os.path.basename(bak)))
    return marker


def step_commands(server, data, ctx):
    return tool_result(run_tool([tool('install_commands.py'), data], 'install_commands.py'))


def step_autosave(server, data, ctx):
    return tool_result(run_tool([tool('patch_base_save.py'), data], 'patch_base_save.py'))


def step_stalls(server, data, ctx):
    return tool_result(run_tool([tool('patch_base_stalls.py'), data], 'patch_base_stalls.py'))


def step_bossrooms(server, data, ctx):
    return tool_result(run_tool([tool('patch_base_bossrooms.py'), data], 'patch_base_bossrooms.py'))


STEPS.insert(STEPS.index('stalls') + 1, 'bossrooms')  # after stalls, before sql


def step_dungeonentry(server, data, ctx):
    return tool_result(run_tool([tool('patch_base_dungeon.py'), data], 'patch_base_dungeon.py'))


STEPS.insert(STEPS.index('bossrooms') + 1, 'dungeonentry')  # after bossrooms, before sql


def step_dungeonbossgate(server, data, ctx):
    args = [tool('patch_dungeon_boss_gate.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_dungeon_boss_gate.py'))


STEPS.insert(STEPS.index('dungeonentry') + 1, 'dungeonbossgate')  # after dungeonentry, before sql


def step_eventrooms(server, data, ctx):
    return tool_result(run_tool([tool('patch_base_eventrooms.py'), data], 'patch_base_eventrooms.py'))


STEPS.insert(STEPS.index('bossrooms') + 1, 'eventrooms')  # after bossrooms, before dungeonentry and sql


def step_waystonehideout(server, data, ctx):
    return tool_result(run_tool([tool('patch_waystone_hideout.py'), data], 'patch_waystone_hideout.py'))


STEPS.insert(STEPS.index('eventrooms') + 1, 'waystonehideout')  # after eventrooms, before dungeonentry and sql


def step_waystonebosses(server, data, ctx):
    return tool_result(run_tool([tool('patch_waystone_bosses.py'), data], 'patch_waystone_bosses.py'))


STEPS.insert(STEPS.index('waystonehideout') + 1, 'waystonebosses')  # after bossrooms (same files, own lines), before sql


def step_soulpit(server, data, ctx):
    return tool_result(run_tool([tool('patch_remove_soulpit.py'), data], 'patch_remove_soulpit.py'))


# O488: after eventrooms (a server whose pit was wired by the older eventrooms ends as a fresh one does), before sql
STEPS.insert(STEPS.index('waystonebosses') + 1, 'soulpit')


def step_removedecks(server, data, ctx):
    return tool_result(run_tool([tool('patch_remove_decks.py'), data], 'patch_remove_decks.py'))


# O570: the decks leave the base data; after soulpit (the same kind of loot cut), before sql
STEPS.insert(STEPS.index('soulpit') + 1, 'removedecks')


def step_bankpayments(server, data, ctx):
    return tool_result(run_tool([tool('patch_bank_payments.py'), data], 'patch_bank_payments.py'))


STEPS.insert(STEPS.index('sql'), 'bankpayments')  # late, right before sql: after every step that writes a removeMoney


def step_starinlay(server, data, ctx):
    args = [tool('patch_star_inlay.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_star_inlay.py'))


STEPS.insert(STEPS.index('itemnames') + 1, 'starinlay')  # after itemnames (the sets' new names); the core comes with `files`


def step_jsonguards(server, data, ctx):
    args = [tool('patch_base_json_guards.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_base_json_guards.py'))


STEPS.insert(STEPS.index('sql'), 'jsonguards')  # late: after events, waystonehideout and the other steps on those files


def step_opcodeinputs(server, data, ctx):
    args = [tool('patch_base_opcode_inputs.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_base_opcode_inputs.py'))


STEPS.insert(STEPS.index('sql'), 'opcodeinputs')  # right after jsonguards: the anchors are lines the class, tester and hideout steps leave alone


def step_fusionlist(server, data, ctx):
    args = [tool('patch_base_fusion_allowlist.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_base_fusion_allowlist.py'))


STEPS.insert(STEPS.index('sql'), 'fusionlist')  # right after opcodeinputs: it anchors on the entry check that step adds


def step_fusionplain(server, data, ctx):
    args = [tool('patch_base_fusion_plain.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_base_fusion_plain.py'))


STEPS.insert(STEPS.index('sql'), 'fusionplain')  # right after fusionlist: the same file, its own anchors


def step_itemwire(server, data, ctx):
    args = [tool('patch_item_wire.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_item_wire.py'))


STEPS.insert(STEPS.index('sql'), 'itemwire')  # last of the item steps: the table fixes the nodes the others wrote (and the base's own)


def step_idleloops(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 92) is in the tool; below it the nodes keep no phase byte
    args = [tool('install_idle_loops.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'install_idle_loops.py'))


STEPS.insert(STEPS.index('itemwire') + 1, 'idleloops')  # right after itemwire: the 24 idle loops follow the pair 92 gate


def step_runepotionwire(server, data, ctx):
    # the same tool on the rune and Everfull potion table of pair 95 (O846); below chaosClientPair 95 no phase byte
    table = os.path.join(os.path.dirname(HERE), 'data', 'items', 'item_wire_runes.csv')
    args = [tool('install_idle_loops.py'), data, '--table', table, '--gate', 'PAIR_RUNE_POTION'] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'install_idle_loops.py'))


STEPS.insert(STEPS.index('idleloops') + 1, 'runepotionwire')  # after itemwire and potions: the runes and Everfull potions of pair 95


def step_artrestorewire(server, data, ctx):
    # the same tool on the art_items pieces put back in pair 102 (O879); below chaosClientPair 102 no phase byte (blank look)
    table = os.path.join(os.path.dirname(HERE), 'data', 'items', 'item_wire_restore.csv')
    args = [tool('install_idle_loops.py'), data, '--table', table, '--gate', 'PAIR_ART_RESTORE'] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'install_idle_loops.py'))


STEPS.insert(STEPS.index('runepotionwire') + 1, 'artrestorewire')  # after itemwire and packitems: the art_items pieces of pair 102


def step_naturewire(server, data, ctx):
    # the same tool on the library nature table of pair 103 (O880); below chaosClientPair 103 no phase byte
    table = os.path.join(os.path.dirname(HERE), 'data', 'items', 'item_wire_nature.csv')
    args = [tool('install_idle_loops.py'), data, '--table', table, '--gate', 'PAIR_LIBRARY_NATURE'] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'install_idle_loops.py'))


STEPS.insert(STEPS.index('artrestorewire') + 1, 'naturewire')  # after artrestorewire: the animated library nature pieces of pair 103


def step_skykitwire(server, data, ctx):
    # the same tool on the sky island kit table of pair 104 (O885); below chaosClientPair 104 no phase byte
    table = os.path.join(os.path.dirname(HERE), 'data', 'items', 'item_wire_skykit.csv')
    args = [tool('install_idle_loops.py'), data, '--table', table, '--gate', 'PAIR_SKY_KIT'] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'install_idle_loops.py'))


STEPS.insert(STEPS.index('naturewire') + 1, 'skykitwire')  # after naturewire: the animated sky island kit pieces of pair 104


def step_waterfallswire(server, data, ctx):
    # the same tool on the library waterfalls table of pair 116 (O942); below chaosClientPair 116 no phase byte
    table = os.path.join(os.path.dirname(HERE), 'data', 'items', 'item_wire_waterfalls.csv')
    args = [tool('install_idle_loops.py'), data, '--table', table, '--gate', 'PAIR_WATERFALLS'] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'install_idle_loops.py'))


STEPS.insert(STEPS.index('skykitwire') + 1, 'waterfallswire')  # after skykitwire: the animated library waterfalls of pair 116


def step_equiprules(server, data, ctx):
    args = [tool('install_equip_rules.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'install_equip_rules.py'))


STEPS.insert(STEPS.index('sql'), 'equiprules')  # after every step that writes movements.xml or weapons.xml (it reads both)


def step_lootexplosion(server, data, ctx):
    args = [tool('patch_loot_explosion.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result(run_tool(args, 'patch_loot_explosion.py'))


STEPS.insert(STEPS.index('sql'), 'lootexplosion')  # O669: the ownership call in Player:onMoveItem, after the steps that edit player.lua


def step_packdecor3(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 112) is in the tool; its warning reaches the report
    args = [tool('install_pack_decor3.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'install_pack_decor3.py'))


# O912: after the O911 decor when it is there, else after the O910 tiles, else after the loot icons of pair 108
STEPS.insert(STEPS.index(next(s for s in ('packdecor2', 'packtiles', 'looticons') if s in STEPS)) + 1, 'packdecor3')


def step_looticons2(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 113) is in the tool; its warning reaches the report
    args = [tool('install_loot_icons2.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'install_loot_icons2.py'))


# O914: after the O912 decor when it is there, else after the O911 decor, else after the loot icons of pair 108
STEPS.insert(STEPS.index(next(s for s in ('packdecor3', 'packdecor2', 'looticons') if s in STEPS)) + 1, 'looticons2')


def step_packdecor4(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 114) is in the tool; its warning reaches the report
    args = [tool('install_pack_decor4.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'install_pack_decor4.py'))


# O915: after the O914 icons when they are there, else after the O912 decor, else after the loot icons of pair 108
STEPS.insert(STEPS.index(next(s for s in ('looticons2', 'packdecor3', 'looticons') if s in STEPS)) + 1, 'packdecor4')


def step_librarywaterfalls(server, data, ctx):
    # the client pair guard (config.lua chaosClientPair >= 116) is in the tool; its warning reaches the report
    args = [tool('install_library_waterfalls.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'install_library_waterfalls.py'))


STEPS.insert(STEPS.index('packdecor4') + 1, 'librarywaterfalls')  # O942: right after the O915 decor (client ids 48419.. of pair 116)


def step_treejewels(server, data, ctx):
    # O949: the tree jewels (copies of pair 113 gem icons of looticons2, no new sprite); a missing source is a warning
    # (that jewel never drops)
    args = [tool('install_tree_jewels.py'), data] + (['--dry-run'] if ctx['dry'] else [])
    return tool_result_warn(run_tool(args, 'install_tree_jewels.py'))


STEPS.insert(STEPS.index('librarywaterfalls') + 1, 'treejewels')  # O949: after looticons2, whose gem icons it copies


def step_autoloot(server, data, ctx):
    path = os.path.join(data, 'talkactions', 'talkactions.xml')
    if not os.path.isfile(path):
        return True, ['no talkactions.xml, nothing to do'], []
    text = read(path)
    new, n = AUTOLOOT_RE.subn(lambda m: '%s<!-- %s: %s -->' % (m.group(1), AUTOLOOT_MARK, m.group(2)), text)
    if not n:
        return True, ['the XML !autoloot talkaction is already off (or not there)'], []
    write(path, new)
    return True, ['talkactions.xml: XML !autoloot commented out'], []


def step_sql(server, data, ctx):
    files = sql_files(ctx)
    if ctx['dry'] or ctx['no_sql']:
        why = 'dry run' if ctx['dry'] else '--no-sql'
        return True, ['(%s) would run against `%s`: %s' % (why, ctx['db'].get('database', '?'),
                                                         ', '.join(os.path.basename(f) for f in files))], []
    db = ctx['db']
    if not db.get('database'):
        return False, ['no database name (config.lua mysqlDatabase or --db)'], []
    mysql = ctx['mysql']
    if not shutil.which(mysql):
        return False, ['mysql client not found (%s); install it or pass --mysql PATH' % mysql], []
    fd, opt = tempfile.mkstemp(prefix='chaos_my_', suffix='.cnf')
    try:
        os.chmod(opt, 0o600)
        with os.fdopen(fd, 'w') as f:
            f.write('[client]\n')
            for key in ('host', 'port', 'user', 'password'):
                if db.get(key) not in (None, ''):
                    f.write('%s="%s"\n' % (key, str(db[key]).replace('\\', '\\\\').replace('"', '\\"')))
        base = [mysql, '--defaults-extra-file=' + opt, '--batch', '--skip-column-names', db['database']]
        before = tables(base)
        if before is None:
            return False, ['cannot connect to the database `%s` (check host, user, CHAOS_DB_PASS)' % db['database']], []
        lines = []
        batch_ok = False
        if len(files) > 1:
            batch = bytearray()
            for path in files:
                with open(path, 'rb') as f:
                    batch.extend(f.read())
                if batch and batch[-1:] != b'\n':
                    batch.extend(b'\n')
            proc = subprocess.run(base, input=bytes(batch), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if proc.returncode == 0:
                lines.extend('%s: ok' % os.path.basename(path) for path in files)
                batch_ok = True
        if not batch_ok:
            for path in files:
                with open(path, 'rb') as f:
                    proc = subprocess.run(base, stdin=f, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                out = proc.stdout.decode('utf-8', 'replace').strip()
                if proc.returncode != 0:
                    return False, lines + ['%s failed: %s' % (os.path.basename(path), out)], []
                lines.append('%s: ok' % os.path.basename(path))
        after = tables(base) or set()
        new = sorted(after - before)
        lines.append('%d new table(s)%s' % (len(new), (': ' + ', '.join(new)) if new else ''))
        ctx['new_tables'] = new
        return True, lines, []
    finally:
        os.unlink(opt)


# ------------------------------------------------------------------------------------------------ step helpers
def tool(name):
    return os.path.join(HERE, name)


def tool_result(res):
    ok, lines = res
    return ok, lines, []


def tool_result_warn(res):
    """like tool_result, but the tool's lines that say `WARNING: ...` (any prefix before it) become the step's warnings:
    the step output shows only its first lines, the warnings are always shown and counted"""
    ok, lines = res
    warn = [l.split('WARNING: ', 1)[1] for l in lines if 'WARNING: ' in l]
    return ok, [l for l in lines if 'WARNING: ' not in l], warn


def class_hooks():
    return sorted(os.path.join(HERE, n) for n in os.listdir(HERE) if re.match(r'install_class_\w+\.py$', n))


def unregistered_spell_fragments(data):
    """spells_*.xml fragments of the class lines whose spells are not in spells.xml yet (no installer ran for them)"""
    src = os.path.join(REPO_DATA, 'spells', 'chaos')
    spells = os.path.join(data, 'spells', 'spells.xml')
    if not os.path.isfile(spells):
        return []
    have = set(re.findall(r'\bwords="([^"]+)"', read(spells)))
    warn = []
    for name in sorted(os.listdir(src)):
        if not re.match(r'spells_\w+\.xml$', name) or name == 'spells_chaos.xml':
            continue
        words = re.findall(r'\bwords="([^"]+)"', read(os.path.join(src, name)))
        missing = [w for w in words if w not in have]
        if missing:
            warn.append('%s: %d of %d spells are not in spells.xml (no installer for this class yet: add '
                        'server/tools/install_class_<name>.py, the class hook of the spells step)'
                        % (name, len(missing), len(words)))
    return warn


def unknown_monster_spells(data):
    """monster attacks and defenses that name a spell spells.xml no longer has (monster_spells.py; the engine prints
    "Unknown spell name" and the monster loses the attack)"""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import monster_spells
    return ['monster spell "%s" is not an instant or rune of spells.xml (%d monster file(s), e.g. %s): '
            'tools/monster_spells.py %s' % (n, len(set(f)), os.path.relpath(sorted(f)[0], data), data)
            for n, f in monster_spells.unknown(data)]


def sql_files(ctx):
    names = sorted(n for n in os.listdir(SQL_DIR) if n.endswith('.sql'))
    files = [os.path.join(SQL_DIR, 'chaos.sql')] if 'chaos.sql' in names else []
    files += [os.path.join(SQL_DIR, n) for n in names if n != 'chaos.sql']
    if ctx.get('rename_sql'):
        files.append(ctx['rename_sql'])
    return files


def tables(base):
    proc = subprocess.run(base + ['-e', 'SHOW TABLES'], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        return None
    return set(proc.stdout.decode('utf-8', 'replace').split())


def config_value(text, key):
    """a config.lua string/number setting; os.getenv("X") or "default" reads the environment"""
    m = re.search(r'^\s*%s\s*=\s*(.+?)\s*(?:--.*)?$' % re.escape(key), text, re.M)
    if not m:
        return None
    expr = m.group(1)
    env = re.match(r'(?:tonumber\(\s*)?os\.getenv\(\s*["\']([^"\']+)["\']\s*\)\s*\)?\s*(?:or\s*(.+))?$', expr)
    if env:
        if os.environ.get(env.group(1)):
            return os.environ[env.group(1)]
        expr = env.group(2) or '""'
    lit = re.match(r'^"([^"]*)"$|^\'([^\']*)\'$|^(\d+)$', expr.strip())
    if not lit:
        return None
    return next(g for g in lit.groups() if g is not None)


def db_settings(server, args):
    cfg = os.path.join(server, 'config.lua')
    text = read(cfg) if os.path.isfile(cfg) else ''
    db = {'host': config_value(text, 'mysqlHost'), 'port': config_value(text, 'mysqlPort'),
          'user': config_value(text, 'mysqlUser'), 'database': config_value(text, 'mysqlDatabase'),
          'password': os.environ.get('CHAOS_DB_PASS') or os.environ.get('MYSQL_PWD') or config_value(text, 'mysqlPass')}
    for key, opt in (('database', '--db'), ('host', '--db-host'), ('port', '--db-port'), ('user', '--db-user')):
        if args.get(opt):
            db[key] = args[opt]
    return db


def make_dry_copy(server, tmp):
    """config.lua + data/ without maps, logs and reports"""
    copy = os.path.join(tmp, 'server')
    os.makedirs(copy)
    shutil.copy2(os.path.join(server, 'config.lua'), os.path.join(copy, 'config.lua'))
    src = os.path.join(server, 'data')

    def ignore(folder, names):
        rel = os.path.relpath(folder, src).replace(os.sep, '/')
        skip = [n for n in names if n.endswith(('.otbm', '.otbm.bak', '.otbm.tmp'))]
        if rel == '.':
            skip += [n for n in names if n in ('logs', 'reports')]
        return skip
    shutil.copytree(src, os.path.join(copy, 'data'), ignore=ignore, symlinks=True)
    return copy


# ------------------------------------------------------------------------------------------------ main
def parse_args(argv):
    args, pos = {}, []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ('--dry-run', '--no-sql', '--quiet', '--verbose'):
            args[a] = True
        elif a in ('--skip', '--only', '--db', '--db-host', '--db-port', '--db-user', '--mysql', '--world'):
            if i + 1 >= len(argv):
                sys.exit('%s needs a value' % a)
            args[a] = argv[i + 1]
            i += 1
        elif a in ('-h', '--help'):
            print(__doc__)
            sys.exit(0)
        elif a.startswith('-'):
            sys.exit('unknown option %s (see --help)' % a)
        else:
            pos.append(a)
        i += 1
    if len(pos) != 1:
        print(__doc__)
        sys.exit(2)
    return pos[0], args


def main(argv):
    server, args = parse_args(argv)
    server = os.path.abspath(server)
    dry = bool(args.get('--dry-run'))
    for need in ('config.lua', 'data'):
        if not os.path.exists(os.path.join(server, need)):
            sys.exit('%s has no %s: pass the base server folder (the one with config.lua and data/)' % (server, need))
    steps = list(STEPS)
    for opt in ('--skip', '--only'):
        if args.get(opt):
            names = [s.strip() for s in args[opt].split(',') if s.strip()]
            bad = [s for s in names if s not in STEPS]
            if bad:
                sys.exit('unknown step(s) %s; steps: %s' % (', '.join(bad), ', '.join(STEPS)))
            steps = [s for s in steps if (s not in names) == (opt == '--skip')]
    only = {s.strip() for s in (args.get('--only') or '').split(',') if s.strip()}

    tmp = tempfile.mkdtemp(prefix='chaos_install_')
    otbm_cache = os.path.join(tmp, 'otbm_cache')
    os.makedirs(otbm_cache, exist_ok=True)
    prev_otbm_cache = os.environ.get('CHAOS_OTBM_CACHE_DIR')
    os.environ['CHAOS_OTBM_CACHE_DIR'] = otbm_cache
    try:
        target = make_dry_copy(server, tmp) if dry else server
        data = os.path.join(target, 'data')
        ctx = {'dry': dry, 'server': server, 'no_sql': bool(args.get('--no-sql')), 'tmp': tmp, 'mysql': args.get('--mysql', 'mysql'),
               'db': db_settings(server, args), 'only': only,
               'world_dir': os.path.abspath(args.get('--world') or os.environ.get('CHAOS_WORLD_DIR') or '') if (args.get('--world') or os.environ.get('CHAOS_WORLD_DIR')) else None}
        say('Cinders of Chaos install%s' % (' (DRY RUN on a temporary copy; nothing is changed)' if dry else ''))
        say('  server:   %s' % server)
        say('  repo:     %s' % REPO_SERVER)
        say('  steps:    %s' % ', '.join(steps))
        hooks = class_hooks()
        say('  class hook installers: %s' % (', '.join(os.path.basename(h) for h in hooks) or 'none yet'))
        say()
        total_changed, warnings, failed = 0, [], None
        quiet = bool(args.get('--quiet'))
        sql_only = steps == ['sql']
        t_start = time.monotonic()
        marker = None if sql_only else restore_map(data, dry, say)
        snap = None if sql_only else snapshot(target)
        t_snap = time.monotonic() - t_start
        times = []  # (step, seconds of the step, seconds of the change report after it)
        gen_skipped = []
        for name in steps:
            fn = globals()['step_' + name]
            t0 = time.monotonic()
            gen = generated_world_active(target, ctx) if name in OLD_MAP_STEPS else None
            if gen:
                # the map is a generated world: this step patches the base map's positions (OLD_MAP_STEPS)
                ok, lines, warn = True, ['skipped: the map is the generated world %s' % gen], \
                    ['%s skipped on the generated world %s: %s' % (name, gen, OLD_MAP_STEPS[name])]
                gen_skipped.append(name)
            else:
                ok, lines, warn = fn(target, data, ctx)
            t1 = time.monotonic()
            if sql_only or quiet:
                added, changed, removed = [], [], []
                n = 0
            else:
                after = snapshot(target)
                added, changed, removed = diff(snap, after)
                snap = after
                n = len(added) + len(changed) + len(removed)
                total_changed += n
            t2 = time.monotonic()
            times.append((name, t1 - t0, t2 - t1))
            say('[%s] %s%s (%s)' % ('ok' if ok else 'FAILED', name,
                                    '' if (name == 'sql' or quiet) else ' - %d file(s) %s' % (n, 'would change' if dry else 'changed'),
                                    fmt_seconds(t1 - t0)))
            if not quiet or not ok:
                limit = len(lines) if args.get('--verbose') or not ok else 15
                for line in lines[:limit]:
                    say('    ' + line)
                if len(lines) > limit:
                    say('    ... %d more line(s) of tool output (--verbose shows them)' % (len(lines) - limit))
            shown = [('+', p) for p in added] + [('~', p) for p in changed] + [('-', p) for p in removed]
            for sign, p in shown[:25]:
                say('    %s %s' % (sign, p))
            if len(shown) > 25:
                say('    ... and %d more' % (len(shown) - 25))
            for w in warn:
                say('    WARNING: ' + w)
            warnings += warn
            if not ok:
                failed = name
                break
        if quiet and not sql_only and snap is not None:
            added, changed, removed = diff(snap, snapshot(target))
            total_changed = len(added) + len(changed) + len(removed)
        say()
        say(time_report(times, t_snap, time.monotonic() - t_start))
        say('Summary: %d file(s) %s%s; %s.' % (total_changed, 'would change' if dry else 'changed',
                                               ', %d new table(s)' % len(ctx.get('new_tables', [])) if 'sql' in steps
                                               and not dry and not ctx['no_sql'] else '',
                                               'FAILED at step "%s"' % failed if failed else 'every step succeeded'))
        if warnings:
            say('%d warning(s), see above.' % len(warnings))
        if gen_skipped:
            say('generated world: %d base map step(s) skipped (%s); phase 3 of the new map plan redoes them'
                % (len(gen_skipped), ', '.join(gen_skipped)))
        if not failed and marker:
            os.remove(marker)
            say('restore marker removed')
        if not failed and not dry:
            say('Next: restart the server (or /reload scripts) and read the console for Lua errors. See docs/LAUNCH.md.')
        return 1 if failed else 0
    finally:
        if prev_otbm_cache is None:
            os.environ.pop('CHAOS_OTBM_CACHE_DIR', None)
        else:
            os.environ['CHAOS_OTBM_CACHE_DIR'] = prev_otbm_cache
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
