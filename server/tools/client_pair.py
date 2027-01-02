#!/usr/bin/env python3
"""The client pair guard (server/README.md "Client pair guard").

The install steps that write items.otb nodes pointing at client ids of a newer sprite pair (client/MANIFEST.md "Pair 55",
"Pair 56") must not run before the players' client has that pair: the items would show as unknown things. The server
records the pair the SHIPPED client is on, in config.lua:

    chaosClientPair = 54

The owner raises it when a pair ships (client update published). A step that needs pair N reads it with `allows()` and
skips its rows (printing why) while the record is lower than N or missing; it runs normally once the record is N or more.
Nothing is ever removed by a skip, and a second run changes nothing.

usage: python3 -I client_pair.py show SERVER_DIR                 prints `chaosClientPair=N` (N = `missing` without the key)
       python3 -I client_pair.py set SERVER_DIR N [--force] [--dry-run]
              writes the key into SERVER_DIR/config.lua (appended when missing, a trailing comment is kept); N is 1..999;
              lowering the record needs --force (a lower record only holds back steps, but the rule is: it follows the client)
SERVER_DIR is the folder with config.lua; the install tools take the data folder (SERVER_DIR/data) and use its parent.
       python3 -I client_pair.py assets
              prints PAIR_ASSETS, the pair on the private branch windows-assets (the Windows package's client ships it;
              tools/windows/prepare_server.sh records it in the package's own config.lua)
       python3 -I client_pair.py assets-md5 | assets-commit
              the md5 of that pair's Tibia.dat, and the commit of windows-assets that holds it
       python3 -I client_pair.py assets-ref EVENT
              what the CI job "Live sprite pair" checks out for a GitHub event: the commit above on a pull request, so a pair
              published for one pull request does not turn the others red; the tip of windows-assets on every other event
       python3 -I client_pair.py assets-check TIBIA.DAT
              fails when the file is not the declared pair (client/MANIFEST.md "Publishing a new pair")
Also: chaos-ctl.sh client-pair [show | set N] on the VPS (README "Client pair guard").
"""
import hashlib
import os
import re
import sys

KEY = 'chaosClientPair'
LINE = re.compile(r'^(?P<lead>[ \t]*%s[ \t]*=[ \t]*)(?P<value>[^\r\n]*?)(?P<tail>[ \t]*--[^\r\n]*)?(?P<eol>\r?)$' % KEY, re.M)
COMMENT = ' -- Cinders of Chaos: the client sprite pair the shipped client is on (server/README.md "Client pair guard")'

# the client pair each guarded install step needs (client/MANIFEST.md); tools import these instead of repeating numbers
PAIR_PICKUPS = 55   # the Ember portal, health and mana globe looks (install_pickups.py)
PAIR_FIST = 56      # the fist weapon redraws and the three new fist weapons (install_fist_weapons.py)
PAIR_W800 = 56      # the 34 weapons above level 800 (install_weapons800.py)
PAIR_RELIC = 58     # the 65 pieces of the five relic sets (install_relic_sets.py)
PAIR_TEMPLE = 60    # the 39 pieces of the temple tileset (install_temple_art.py)
PAIR_ORBS = 63      # the ten orbs that get their own client item (install_orbs.py `look`; the other eight are redrawn in place)
PAIR_RECOLOUR = 69  # the 35 hue shifted monster outfits 3371-3405 (install_monster_recolour.py, step `monsterrecolour`)
PAIR_DONOR = 70     # the 28 polished creature outfits 3406-3433 of the donor client (install_monster_donor_looks.py, step `monsterdonorlooks`)
PAIR_PURCHASED = 71 # the 77 purchased creature outfits 3434-3510 (install_monster_wst_looks.py, step `monsterwstlooks`)
PAIR_FUN = 72       # the 12 fun costumes 3511-3522, the new Dusk Moth 3523 and the round Rune Seal 3524 (install_outfits.py, install_fun_looks.py,
                    # install_auras.py; data/lib/chaos_fun_costumes.lua reads the same record, O566)
PAIR_CREATURE = 73  # the 3 boss outfits 3527-3529 made from creature packs (O608, after O605; install_monster_creature_looks.py, step
                    # `monstercreaturelooks`)
PAIR_SWAP = 73      # the look swaps of O619: 24 monsters leave a look that fails the stock bar for a better one already in the pair (O610 audit;
                    # install_monster_swap_looks.py, step `monsterswaplooks`); no new outfit, so it rides with pair 73
PAIR_DECOR = 74     # the four animated decor flames 44560-44563 (O623, install_decor_flames.py, step `decorflames`); the torch 44544 of pair 60
                    # is animated in place and needs no step. pair 74 is on windows-assets since 2026-11-18 (O647)

PAIR_MALGRATH = 74  # Malgrath, the Drowned Crown (O637): outfit 3530 and its eight attack effects 5326-5333 (gen_malgrath_boss.py; the lair and the
                    # boss only exist from this pair: install_monster_malgrath_look.py, step `monstermalgrathlook`, bosslair_config.lua,
                    # data/lib/chaos_malgrath_fx.lua). pair 74 is on windows-assets since 2026-11-18 (O647)
PAIR_PIXELLAB = 74  # the 24 PixelLab monsters 3531-3554 (O640, gen_pixellab_monsters.py; install_monster_pixellab_looks.py, step
                    # `monsterpixellablooks`: 24 hunt monsters wear them). pair 74 is on windows-assets since 2026-11-18 (O647)

PAIR_FOOTFX = 75    # the 20 footprint effects 5334-5353 (O649, gen_footprint_fx.py): the effect footprint cosmetics (cosmetics_config.lua `pair = 75`,
                    # data/lib/chaos_footprint_fx_ids.lua `on`) are offered only from this pair. pair 75 is on windows-assets since 2026-11-18 (O649)

PAIR_AWAKENFX = 76  # the awakened spell look kit (O711, gen_awakened_fx.py): 40 effects 5354-5393 and 8 projectiles (blank ids 43 47 52, donor ids
                    # 147-151 rebuilt); data/lib/chaos_awakened_fx.lua answers only from this pair, an awakened cast asks it through data/lib/chaos_awakened_look.lua (O711). On windows-assets

PAIR_AWAKENFX_HEADINGS = 77   # the awakened kit's line and wave heading north, south and west (O711 follow-up, gen_awakened_fx.py): 48 effects
                    # 5394-5441 appended after the kit; data/lib/chaos_awakened_fx.lua answers a heading only from this pair, below it a line or
                    # wave that does not face east keeps the single (awakened_look_config.lua eastOnly). On windows-assets since 2026-11-22 (PAIR_ASSETS 77);
                    # the client sees it once chaosClientPair is 77.

PAIR_DRAWN_WINGS = 78   # the six code-drawn wings of O581 phase 2 (gen_drawn_wings_new.py build-new): outfits 3555-3560 appended to pair 77, wings.xml ids
                    # 122-127. data/lib/chaos_drawn_wings.lua (the store offers) and install_outfits.py (the wings.xml lines) act only from this pair.
                    # On windows-assets (8433cf2, 2026-11-22, owner approved): PAIR_ASSETS 78

# the pair on windows-assets (things/things-1098.tar.xz.partNN) and the md5 of its Tibia.dat. The Windows package ships
# this pair in its own client, so its server records it (prepare_server.sh) and the guarded steps install; the package
# job stops when the archive's dat has another md5. Raise both with every windows-assets pair push (client/MANIFEST.md).
PAIR_WINGS_REDRAWN = 79   # pair 78 with the 117 code-drawn wings looks redrawn (O714 mirrored face-on pair, O714c side views in profile;
                    # gen_drawn_wings.py apply --new --keep-painted). No new ids: no server gate. On windows-assets (c01d1eb, 2026-11-23,
                    # owner approved): PAIR_ASSETS 79

PAIR_DRIVE_MONSTERS = 81   # pair 80 (O724 painted wings sides, O725b effect 3036 recentred; neither on windows-assets) plus ten hunt monster outfits
                    # 3561-3570 from 8-direction character packs (O726, gen_drive_monsters.py; install_monster_drive_looks.py, step
                    # `monsterdrivelooks`: ten hunt monsters wear them). Now 28 outfits 3561-3588 (O728, O729) on top of the 24 O640 looks
                    # redrawn at the game's angle (O728 relook). On windows-assets (2026-11-23, owner approved "pode mandar tudo"): PAIR_ASSETS 81

PAIR_WST_MORE = 82   # pair 81 (or the O734 fixes on it, same counts) plus the effects of the purchased 32 px effect sets not yet in a
                    # pair, appended at 5442.. (O735, gen_wst_more_fx.py; data/lib/chaos_wst_more_fx.lua sends nothing below 82).
                    # Pair 82 = pair 81 + the O734 fixes (fix_pack_fx.py) + this step. Built 2026-11-23, owner approved "pode publicar":
                    # PAIR_ASSETS 82

PAIR_MISSILE_U16 = 83   # the first pair that may carry missile ids above 255 (O737, owner 2026-11-23 "Pode fazer o patch do motor"): pair 81 uses
                    # all 253 one-byte missiles and pair 82 keeps 253. Engine src-patch 0094 and client base patch 0208 send a u16 id to a
                    # client that asked; data/lib/chaos_wide_missiles.lua hands a script an id above 255 only from this pair (C.PAIR), and the
                    # import tool that appends a missile must start at 256 (254 stays CONST_ANI_WEAPONTYPE). No such missile yet.

PAIR_CLIFF = 83     # the 42 cliff pieces of our own drawn by code (O746, gen_cliff_art.py build on pair 82): items 44564-44605, server ids
                    # 48564-48605 (install_cliff_art.py, step `cliffart`); the area planner draws plateaus with them only when the compile
                    # is told this pair (plan field plateaus.pair or compile_plan(client_pair=...)). Rides with PAIR_MISSILE_U16 in pair 83.
                    # Not built yet: waits for the pair 83 build and the owner's approval.

PAIR_WST_WEAR = 83  # the purchased wings, head pieces and capes (O747, client/tools/sprites/gen_wst_wear.py build on the cliff-built pair 82):
                    # 73 drawn wings looks get the pack art in place, Plasma Fly Wings is look 3589 (wings.xml id 128), the 66 head pieces
                    # and 78 capes are looks 3590-3733 (cosmetics of the kinds head / cape, data/lib/chaos_wst_wear.lua M.on); client base
                    # patches 0209 (levitation) and 0210 (the head and cape layer). Rides with PAIR_CLIFF in pair 83, on windows-assets 4be8c608.

PAIR_APEX_MONSTERS = 84   # the ten hunt monsters of levels 2100-2500 (O763, client/tools/sprites/gen_apex_monsters.py build on pair 83): outfits
                    # 3734-3743, our own PixelLab drawings; the monsters spawn in the six O759 hall hunts only through install_apex_hunts.py
                    # (step `apexhunts`, data/monster/apex_hunt_swaps.csv) from this pair. On windows-assets 7de16763 (2026-11-25, owner approved).

PAIR_DISSOLVE_TAIL = 85   # pair 84 with the 3-phase Bayer dissolve tail cut from the pack effects (O766, client/tools/sprites/fix_dissolve_tail.py
                    # build): the checker grid and dotted rests the O733 / O523 mesh rules left at the end of a one-shot; the same build moves
                    # effect 758 stun_stars over the head (pair_fixes/effect_centre.csv, row of pair 85). Client art only, no server gate.
                    # On windows-assets 3529436c (2026-11-25, owner approved "Pode enviar").

PAIR_RELOOK_MONSTERS = 86   # five hunt monsters that read wrong for their names (O768, owner 2026-11-25): outfits 3744-3746 (Banshee, Werelion,
                    # Leaf Golem; our own PixelLab drawings, client/tools/sprites/gen_relook_monsters.py build on pair 85) and two stock looks
                    # (White Lion 1041, Hellhound 3280); O768b (owner 2026-12-18) adds two stock looks (Wyrm 3348, Rustheap Golem
                    # 3119); data/monster/monster_relook_looks.csv, install step `monsterrelooklooks`.

PAIR_STIPPLE = 88   # pair 87 with the stipple inside the pack effects redrawn solid (O769, owner 2026-11-26 "3 redesenha";
                    # client/tools/sprites/fix_stipple.py build): holes on the Bayer or checker grid filled from their sides, the dim
                    # lattice dots of a faint fringe removed, frames and timing kept. Client art only, no server gate.

PAIR_WINGS_NORTH = 89   # pair 88 with ten code-drawn wings looks redrawn in place (O770, gen_drawn_wings.py apply --only): the north view
                    # (back to the camera) stands as high as the south view (it hung 9-29 px lower over the hips: Vampire 940, Gravecrow
                    # 2141, Gloomgild 2231, Sunforged 2232, Elderleaf 939, Bubble Fairy 2395, the new looks 3555, 3556, 3558, 3559).
PAIR_RELOOK_BODY = 89   # the same pair: outfits 3744-3746 of O768 rewritten in place (gen_relook_monsters.py relook), idle and walk on
                    # the standing picture by the body (the Banshee's idle stood 6 px off its walk). Client art only, no server gate.

PAIR_STIPPLE_LATTICE = 90   # pair 89 with the dither stages O769 missed redrawn (O777, client/tools/sprites/fix_stipple.py build
                    # --stage 2): the 1/16 Bayer stage filled (effect 3896, 719-726) and the glow lattice under half density
                    # re-cut at 0.5 like the imports since O523 (effect 708, 745, 2913). Client art only, no server gate.

PAIR_STIPPLE_GLOW = 91   # pair 90 with the Bayer glows whose density changes within a few pixels requantised (O786,
                    # client/tools/sprites/fix_stipple.py build --stage 3): the local density of the dither quantised to alpha
                    # 0 / 144 / 255, the solid core kept (218 effects and 2 missiles: 3902, 3892, 3945, 4062 and the like).
                    # Client art only, no server gate.

PAIR_IDLE_LOOPS = 92   # pair 91 with the owner's 24 idle loops animated in place (O787, owner 2026-11-28 "Todos a";
                    # client/tools/sprites/gen_idle_loops.py build): same client ids, more than one phase, so their server nodes
                    # need FLAG_ANIMATION from this pair only (data/items/item_wire_idle.csv, install_idle_loops.py, step `idleloops`).
PAIR_XMAS = 93   # pair 92 plus the 658 Christmas decor items of a purchased decoration pack (O792, owner 2026-11-28 "De uma redecorada na
                    # cidade com itens em tema de natal"; client/tools/sprites/gen_xmas_decor.py build): client ids 44606-45263,
                    # server ids 48606-49263 (install_xmas_decor.py, step `xmasdecor`); the seasonal city layer
                    # (data/scripts/chaos/xmas_decor.lua) places them only at chaosClientPair 93 or more.
PAIR_GHOUL = 94   # pair 93 plus the owner's own Ghoul Shaman, outfit 3747 (O841, owner 2026-12-02 "Arte nossa", a walk of 8 frames;
                    # client/tools/sprites/gen_owner_monsters.py build): the monster spawns in Hushbone Barrows and wears the outfit only
                    # from this pair (data/monster/monster_owner_looks.csv, owner_hunt_swaps.csv, install_owner_monsters.py, step `ownermonsters`).
PAIR_RUNE_POTION = 95   # pair 94 with 36 runes and the 12 Everfull potions animated in place from a free 32 px item pack (O846, owner
                    # 2026-12-03 "Podemos usar essas runas e pots"; client/tools/sprites/gen_rune_potion_art.py build): same client ids,
                    # more than one phase, so their server nodes need FLAG_ANIMATION from this pair only
                    # (data/items/item_wire_runes.csv, install_idle_loops.py --table, step `runepotionwire`).
PAIR_OBLIQUE_MONSTERS = 96   # pair 95 plus eleven monster outfits drawn at the game's angle, 3748-3758 (O847, owner 2026-12-04 "coloque os novos
                    # monstros no jogo"; client/tools/sprites/gen_oblique_monsters.py build): nine hunt monsters and two world bosses wear
                    # them only from this pair (data/monster/monster_oblique_looks.csv, install_monster_oblique_looks.py, step `obliquemonsters`).
PAIR_RUINED_HEAVEN = 97   # pair 96 plus the 115 ruined heaven pieces of the Sky continent drawn by code (O857, owner 2026-12-04 "um céu
                    # em ruínas"; client/tools/sprites/gen_ruined_heaven.py build): items 45264-45378, server ids 49264-49378 (step
                    # `ruinedheaven`), and the sky_* families of areagen_config.lua `sky` (an area plan lays them only from this pair).
PAIR_LIBRARY_REALMS = 98   # pair 97 plus the Sky and Hell floors and decoration chosen from the owner's sprite library (O863, owner
                    # 2026-12-04 "Aprovado"; client/tools/sprites/gen_library_realms.py build): items 45379-45496, server ids
                    # 49379-49496 (step `libraryrealms`), and the heaven_* / hell_* families of areagen_config.lua `realms` (themes
                    # sky_heaven and hell_pit: an area plan lays them only from this pair).
PAIR_REALM_BOSSES = 99   # pair 98 plus the three Realm War bosses drawn at the game's angle, outfits 3759-3761 (O864, owner 2026-12-05
                    # "Faça a arte dos dois bosses da guerra"; client/tools/sprites/gen_realm_bosses.py build): the Fallen Seraph, the Lord
                    # of the Pit and the Chaos Angel wear them only from this pair (data/monster/monster_realmwar_looks.csv, step `realmwarbosses`).
PAIR_ITEM_PACKS = 100   # pair 99 plus the 535 animated 32 x 32 item icons of 21 purchased item packs (O866, owner 2026-12-05 "Pode
                    # começar o par 100, usa tudo"; client/tools/sprites/gen_item_packs.py build): client ids 45497-46031, server ids
                    # 49497-50031 (install_item_packs.py, step `itempacks`; the phase byte of the 512 animated ones follows
                    # data/items/item_wire_packs.csv); loot and uniques: O867 (data/lib/chaos_item_packs.lua).
PAIR_SLASH = 101   # pair 100 plus the 141 melee slash effects of a purchased slash pack (O878, owner 2026-12-06;
                    # client/tools/sprites/gen_slash_fx.py build): effects 8317-8457, sent on a melee hit only from this pair
                    # (data/lib/chaos_slash_fx.lua, data/scripts/chaos/melee_slash.lua). On windows-assets inside pair 102 (a44596c4).
PAIR_ART_RESTORE = 102   # pair 101 with the 502 art_items pieces pair 51 retired put back (O879, owner 2026-12-06 "Restaura os 502 pra
                    # deixar o editor funcionando"; client/tools/sprites/restore_art_items.py build): client ids 33100-33648, the
                    # grounds, borders, shores, water, docks, trees and stumps of the map editor brushes and the area generator's
                    # water. Server ids stay; the 146 animated ones get FLAG_ANIMATION from this pair only
                    # (data/items/item_wire_restore.csv, install_idle_loops.py --table, step `artrestorewire`). On windows-assets a44596c4.
PAIR_LIBRARY_NATURE = 103   # pair 102 (101 slash effects O878, 102 restored art O879) plus the swamp, water, lava and fire pieces
                    # chosen from the owner's sprite library (O880, owner 2026-12-06 "Pode importar pântano, água, lava e tochas da
                    # biblioteca"; client/tools/sprites/gen_library_nature.py build): items 46032-46235, server ids 50032-50235 (step
                    # `librarynature`; the phase byte of the 109 animated ones follows data/items/item_wire_nature.csv, step
                    # `naturewire`), and the nat_* families of areagen_config.lua `nature` (themes swamp_bog and lava_field: an area
                    # plan lays them only from this pair). Rides in pair 105 (PAIR_ASSETS 105).
PAIR_SKY_KIT = 104          # pair 103 plus a purchased 32 px sky island kit recoloured by code to the ruined heaven (O885;
                    # client/tools/sprites/gen_sky_kit.py build): items 46232-46386, server ids 50232-50386 (step `skykit`; the
                    # phase byte of the 18 animated ones follows data/items/item_wire_skykit.csv, step `skykitwire`), and
                    # areagen_config.lua `skykit` (theme sky_isle; the kit's borders, cliffs, grounds and ruined props in the
                    # themes sky_ruin and sky_heaven: an area plan lays them only from this pair). Rides in pair 105.
PAIR_CRYPT_KIT = 105   # pair 104 plus the crypt tile kit of our own (O886; client/tools/sprites/gen_crypt_kit.py build on the pair 104 dat
                    # 61eb1a1d...): 115 items 46387-46501, server ids 50387-50501 (install_crypt_kit.py, step `cryptkit`; the phase byte
                    # of the six lit pieces follows data/items/item_wire_crypt.csv), the crypt doors (crypt_doors.lua) and the
                    # crypt_* families of areagen_config.lua `cryptkit` (crypt hunts lay them only from this pair).
PAIR_SPELLCRAFT3 = 106   # pair 105 plus the spell effects and projectiles of a purchased 32 px spell effect set (O896, owner
                    # 2026-12-06; client/tools/sprites/gen_spellcraft3_fx.py build on the pair 105 dat 0d46d4b6...): effects from
                    # 8458 and missiles from 256 (254 and 255 blank; the 16-bit missiles of PAIR_MISSILE_U16, a one-byte fallback
                    # per element in data/lib/chaos_wide_missiles.lua), sent only from this pair (data/lib/chaos_spellcraft3_fx.lua).
PAIR_VOID_LIP = 107   # pair 106 plus the void lips of the sky floors drawn by code (O906, owner 2026-12-06 "faça o recomendado";
                    # client/tools/sprites/build_pair107.py on the pair 106 dat b884ff29...): 72 items 46502-46573, server ids
                    # 50502-50573 (install_void_lip.py, step `voidlip`; areagen_config.lua `voidlip`: the sky themes lay them only
                    # from this pair), the ruined heaven redrawn in place by the O887 craft rules (gen_ruined_heaven.py recraft) and
                    # the awakened spell kit at 100 ms a phase, its missiles at 83 ms (gen_awakened_fx.py retime).
PAIR_FREE_PACKS = 108   # pair 107 plus the best of the owner's free packs of one vendor (O908, owner 2026-12-06;
                    # client/tools/sprites/build_pair108.py on the pair 107 dat f74a7706...): 13 magic effects 9268-9280
                    # (gen_magic_fx.py, sent only through data/lib/chaos_magic_fx.lua) and 196 item icons 46574-46769, server ids
                    # 50574-50769: club bases, loot materials, relics and scrolls (gen_loot_icons.py, install_loot_icons.py, step
                    # `looticons`). No picture of the packs in git; the shipped client carries them in the encrypted pair (O827).
PAIR_PACK_MONSTERS = 109   # pair 108 plus two hunt monsters from two purchased top-down creature packs (O909, owner 2026-12-07,
                    # accepted with the named exception "low, floating body"; client/tools/sprites/gen_pack_monsters.py build on the
                    # pair 108 dat c5e05677...): outfits 3762-3763, the Riftshard Golem and the Hollowgaze Horror; they spawn and wear
                    # them only from this pair (data/monster/monster_pack_looks.csv, pack_hunt_swaps.csv, install_pack_monsters.py,
                    # step `packmonsters`). No picture of the packs in git; the shipped client carries them in the encrypted pair (O827).
PAIR_PACK_TILES = 110   # pair 109 plus the best of the owner's 16 px tile packs of one vendor (O910, owner 2026-12-07;
                    # gen_pack_tiles.py build on the pair 109 dat 0693e766...): 123 items 46770-46892, server ids 50770-50892,
                    # four grounds with their 12 border pieces each and 63 decorations (install_pack_tiles.py, step `packtiles`;
                    # map editor brushes of the four grounds). No picture of the packs in git (O827 / O904 encrypted pair).
PAIR_PACK_DECOR2 = 111   # pair 110 (O910 pack tiles) plus the top three of the owner's newest packs of one vendor (O911, owner
                    # 2026-12-07; client/tools/sprites/build_pair111.py on the pair 110 dat a245ad70...): eleven smoke effects
                    # 9281-9291 (gen_smoke_fx.py, sent only through data/lib/chaos_smoke_fx.lua) and 97 undead and cursed land
                    # decorations 46893-46989, server ids 50893-50989 (gen_pack_decor2.py, install_pack_decor2.py, step
                    # `packdecor2`). No picture of the packs in git; the shipped client carries them in the encrypted pair (O827).
PAIR_PACK_DECOR3 = 112   # pair 111 (O911) plus the rest of the owner's well-scored tile packs of one vendor (O912, owner
                    # 2026-12-07; client/tools/sprites/gen_pack_decor3.py build on pair 111): 123 cave, swamp, seabed, winter and
                    # desert decorations 47300-47422, server ids 51300-51422 (blank items pad 46990-47299 after the O911 block;
                    # install_pack_decor3.py, step `packdecor3`). No picture of the packs in git; the shipped client carries them
                    # in the encrypted pair (O827).
PAIR_FIRE_LOOT = 113   # pair 112 (O912) plus a fire and an explosion pack and ten item icon packs of one vendor (O914, owner
                    # 2026-12-07; client/tools/sprites/build_pair113.py on the pair 112 dat 614f75ce...): 17 fire, blast and
                    # lightning effects 9292-9308 (gen_fire_fx.py, sent only through data/lib/chaos_fire_fx.lua) and 576 item
                    # icons 47423-47998, server ids 51423-51998 (gen_loot_icons2.py, install_loot_icons2.py, step `looticons2`).
                    # No picture of the packs in git; the shipped client carries them in the encrypted pair (O827).
PAIR_PACK_DECOR4 = 114   # pair 113 (O914) plus the decor of seven object packs of one vendor (O915, owner 2026-12-07;
                    # client/tools/sprites/build_pair114.py on the pair 113 dat): 219 flesh horror, undead, swamp, glowing
                    # cave, chest, cauldron and chapel decorations 48200-48418, server ids 52200-52418 (blank items pad
                    # 47999-48199 after the O914 icons, past the tier 2 gear server ids 52000-52194; gen_pack_decor4.py,
                    # install_pack_decor4.py, step `packdecor4`). No picture of the packs in git; the shipped client carries
                    # them in the encrypted pair (O827).
PAIR_FX_FEET = 115   # pair 114 plus the O908 magic and O911 smoke effects at the player's feet (O917, owner 2026-12-07 "eles tem
                    # que funcionar no pé do jogador. o efeito original está bom"; client/tools/sprites/fx_feet.py build on the
                    # pair 114 dat): 11 of the 24 effects 9268-9291 moved (6 fire effects retired, unused) by whole pixels inside a canvas that follows them,
                    # the art unchanged; their send offsets are rows of data/lib/chaos_fx_send_offsets.lua gated at 115.
PAIR_WATERFALLS = 116   # pair 115 plus the six waterfall sets of the owner's sprite library (O942, owner 2026-12-08 "Pode importar
                    # todos"; client/tools/sprites/gen_library_waterfalls.py build on the pair 115 dat): 64 falls, lips, foam,
                    # rocks and pool waters 48419-48482, server ids 52419-52482 (install_library_waterfalls.py, step
                    # `librarywaterfalls`; FLAG_ANIMATION from data/items/item_wire_waterfalls.csv, step `waterfallswire`).
                    # Volume 013 holds 64 px sprites, halved to 32 px a tile. No picture of the library in git.
PAIR_MONSTER_CRAFT = 117   # pair 116 with seven of our monster outfits rewritten in place by code (O947, owner 2026-12-09 "Pode
                    # arrumar. Veja todos os outros que fizemos também"; client/tools/sprites/fix_monster_craft.py build on the
                    # pair 116 dat): 3734 Rimehide Mauler, 3577 Gazer Spectre, 3561 Paladin's Apparition (dark low-key body,
                    # the accent kept), 3755 Ice Lich, 3752 Lizard Magistrate (stood up into the O728 band), 3760 Lord of the
                    # Pit (the back patch as cracks), 3761 Chaos Angel (dark body). No new id; the sets' `live` take their
                    # pair 116 forms (art_import/*.pair116.*) while PAIR_ASSETS is under this.
PAIR_BANANA_MONSTERS = 118   # pair 117 plus two hunt monsters redrawn from our own O847 monster art (O948, owner 2026-12-09
                    # "Coloca o Crimson Lich e o Stormguard no jogo"; client/tools/sprites/gen_banana_monsters.py build on pair 117):
                    # outfits 3764-3765, the Crimson Lich and the Stormguard; they spawn and wear them only from this pair
                    # (data/monster/monster_banana_looks.csv, banana_hunt_swaps.csv, install_banana_monsters.py, step `bananamonsters`).
PAIR_SLIM = 119      # pair 118 slimmed (O954, owner 2026-12-10 "Sim, sobe o 119"; client/tools/sprites/slim_pair.py): orphan
                    # and duplicate sprite records dropped, every thing and id draws the same; spr -311.5 MB. Nothing gates on it.
PAIR_CAMPAIGN_BOSSES = 120   # pair 119 plus the seven act bosses of the campaign drawn at the game's angle (O966;
                    # client/tools/sprites/gen_campaign_bosses.py build on pair 119): outfits 3766-3772, the Carniçal, Grael, Velkara,
                    # Ithrael, Malchior, Thraxas and Caelith wear them only from this pair (data/monster/monster_campaign_looks.csv,
                    # install_campaign_boss_art.py, step `campaignbossart`).
PAIR_NEW_SPELLS = 121   # pair 120 plus the effects 9309-9756 and the missiles 364-419 of the new spells of every class (O982,
                    # docs/NOVAS_MAGIAS.md 9; drawn by code: client/tools/sprites/gen_new_spell_fx.py, one block of 64 effects and 8
                    # missiles a line, build_pair_new_spells.py on pair 120). data/lib/chaos_new_spell_fx.lua sends them only from this
                    # pair; the line lots fill the blocks, the pair is built once all seven are in. On windows-assets (2026-12-12):
                    # PAIR_ASSETS 121.
PAIR_SPELLCRAFT4 = 122   # pair 121 plus the 288 picked effects of the fourth volume of a purchased 32 px spell effect set (O1002, owner
                    # 2026-12-12 "use as que podem se encaixar"; client/tools/sprites/gen_spellcraft4_fx.py build on the pair 121
                    # dat 4512de89...): effects 9757-10437 and the 16-bit missiles 420-446, sent only from this pair
                    # (data/lib/chaos_spellcraft4_fx.lua; the new spells by data/lib/chaos_new_spell_fx.lua and
                    # chaos_spellcraft4_spell_ids.lua). Built 2026-12-24.
PAIR_OWNER_OUTFITS = 122   # pair 121 plus six player outfits from the owner's outfit sheets of 2026-12-15 (O1026, owner "Importar como
                    # está": the drawn angle kept; client/tools/sprites/gen_owner_outfits.py build after gen_spellcraft4_fx.py build):
                    # outfits 3773-3778, outfits.xml lines and store offers only from this pair (data/lib/chaos_owner_outfits.lua,
                    # install_outfits.py). Built 2026-12-24.
PAIR_IDLE_BREATH = 122   # the idle of 52 of our monster outfits rewritten in place (O1028; client/tools/sprites/fix_idle_breath.py build
                    # after the steps above): the breath of 4 was rest, then one taller picture held three phases (a twitch); now rest,
                    # half, full, half (0, 1, 2, 1 rows). Apex 3734-3743, the drive redraws, the Ghoul Shaman 3747,
                    # 15 PixelLab looks of 3531-3554; and 18 player looks: the class redraws 2060-2063, 2067, 2068 (Templar addons
                    # too) and the fun costumes 3511-3522. No new id; the sets'
                    # `live` take their pair 121 forms (art_import/*.pair121.*, gen_class_redraw.pair121_sheet,
                    # fun_costumes.pair121.sums) while PAIR_ASSETS is under this. Built 2026-12-24.
PAIR_CHEST_LOOKS = 122   # pair 121 plus two chest looks of our own (O1032, redrawn by the Gemini image model from our code chests, owner 2026-12-16 "Mude os baús em si";
                    # client/tools/sprites/gen_chest_looks.py build after the steps above): items 48483 (gilded quest chest) and
                    # 48484 (rune-bound event chest). install_reward_chest.py (step `rewardchest`) gives the reward chest 32311 (the
                    # quest chests) client 48483 and the coffer 32312 and the event reward chest 32313 (rift, Descent) client 48484
                    # only from this pair; below it they keep 38758 / 38657. Built 2026-12-24.
PAIR_FX_FIXES = 122   # the effect, missile and item art defects of the three pair 121 audits fixed by rule in place (O1034;
                    # client/tools/sprites/fix_fx_p122.py build, last step of pair 122): stock-id effects of the pack 36 import
                    # (mesh, cut edges, the pink MAGIC_BLUE, ends at full size), vfx soft alpha, frame times, item loops; no new
                    # id. The other tools' `live` take the fixed forms (fix_fx_p122.fixed_ids). Built 2026-12-24.
PAIR_MEGA5 = 122   # five new spell effects 10438-10442 and the stock missiles 2, 14 and 3 rebuilt in place from the fifth volume of a
                    # purchased 32 px effect set (O1060, owner 2026-12-18 "Trocar"; client/tools/sprites/gen_mega5_fx.py build, last
                    # step of pair 122, on the output of the elemental chests): sent only from this pair (data/lib/chaos_mega5_fx.lua;
                    # the bolts and arrow at (1, 1) through the src-patch 0045 override). Built 2026-12-24.
PAIR_DONOR2 = 122   # pair 122's step 4 plus seventeen hunt monster outfits 3779-3795 of a second donated client, recoloured to our look
                    # (O1062, owner 2026-12-21 "Pode colocar os melhores monstros no jogo, substituindo alguns e mudando as cores deles";
                    # client/tools/sprites/gen_donor2_monsters.py, step 10 of client/MANIFEST.md "Pair 122"); install step
                    # `monsterdonor2looks` moves the seventeen monsters of server/data/monster/monster_donor2_looks.csv. Built 2026-12-24.
PAIR_FORGE_OBJECTS = 123   # pair 122 plus the first lot of objects put together in the Forge (O1075; client/tools/sprites/forge_objects.py
                    # build on pair 122): items from 48490, outfits from 3796, the rows of art_import/forge_objects/objects.json. A later
                    # lot names its own pair there; install step `forgeobjects` reads the pair of each row. Built 2026-12-24.
PAIR_REDRAW = 124   # pair 123 plus three monster outfits redrawn over the poses of our own art (O1135, owner 2026-12-24 "Aprovar os três"):
                    # 3796 Slagborer, 3797 Slagborer Queen, 3798 Vharzul, the lot 124 of art_import/forge_objects/objects.json; install
                    # step `monsterredrawlooks` moves the three of server/data/monster/monster_redraw_looks.csv. Built 2026-12-24.
PAIR_ROT = 125   # pair 124 plus the 135 pieces of the land of rot and the blighted crypt, items from 48613, drawn by code (O1170, owner
                    # 2026-12-26 "Tente reproduzir esses mapas"; client/tools/sprites/gen_rot_realms.py), the lot 125 of
                    # art_import/forge_objects/objects.json. Built 2026-12-26.
PAIR_JEWELRY = 126   # pair 125 plus twenty rings and necklaces drawn again by code, in place, items 38612-38640 (O1241, owner 2026-12-28
                    # "arte do amuleto muito ruim"; client/tools/sprites/gen_jewelry_art.py). No server gate: ids and flags stay.
                    # Built 2026-12-28.
PAIR_GROUND_FIX = 127  # pair 126 plus the redrawn Plague Pit pool (effect 10443) and Caltrop Scatter caltrops (10444), owner
                       # 2026-12-28 (O1252, client/tools/sprites/gen_ground_fix_fx.py). chaos_mega5_fx.lua answers them from 127.
                       # Built 2026-12-28.
PAIR_FREE_ART = 128    # pair 127 plus the freely licensed community art, 338 items from 48748 and three effects from 10445 (O1357, owner 2027-01-02
                       # "Pode"; client/tools/sprites/gen_free_art.py, built by forge_objects.py)
PAIR_ASSETS = 128
PAIR_ASSETS_DAT_MD5 = 'c887ff794d8056d2d87d340d12e0daa3'
PAIR_ASSETS_COMMIT = 'd64c1661344f1aaa40de56f4937bb2bd8bcb1b3f'   # the commit of windows-assets with this pair; the three change together
ASSETS_BRANCH = 'windows-assets'


def parse(text):
    """the recorded pair of a config.lua text, or None when the key is missing or not a whole number"""
    m = LINE.search(text)
    if not m:
        return None
    v = m.group('value').strip()
    return int(v) if re.fullmatch(r'\d{1,4}', v) else None


def server_dir_of(data_dir):
    """SERVER_DIR of a data folder (the folder holding config.lua)"""
    return os.path.dirname(os.path.abspath(data_dir))


def recorded(data_dir):
    """the pair recorded in the config.lua next to the data folder; None when there is no config.lua or no key"""
    path = os.path.join(server_dir_of(data_dir), 'config.lua')
    if not os.path.isfile(path):
        return None
    with open(path, encoding='utf-8', errors='surrogateescape') as f:
        return parse(f.read())


def allows(data_dir, need, what):
    """(ok, message): ok when the recorded pair is `need` or more. The message says what a skip does and how to lift it."""
    have = recorded(data_dir)
    if have is not None and have >= need:
        return True, '%s: client pair %d recorded (needs %d or newer): installing' % (what, have, need)
    return False, 'WARNING: %s skipped, it needs client pair %d or newer and the recorded pair is %s. %s' % (
        what, need, 'missing' if have is None else str(have), lift_hint(need))


def lift_hint(need):
    """how the owner lifts a skip once the client with pair `need` is published"""
    return ('Once the client update with pair %d is published: admin app, or chaos-ctl.sh client-pair set %d, or '
            'python3 -I server/tools/client_pair.py set SERVER_DIR %d (config.lua %s; README "Client pair guard").'
            % (need, need, need, KEY))


def patch(text, n):
    """(new text, old value text or None when the key was missing)"""
    m = LINE.search(text)
    if not m:
        sep = '' if text.endswith('\n') or text == '' else '\n'
        return text + sep + '%s = %d%s\n' % (KEY, n, COMMENT), None
    new = m.group('lead') + str(n) + (m.group('tail') or '') + m.group('eol')
    return text[:m.start()] + new + text[m.end():], m.group('value').strip()


def assets_ref(event):
    """what CI checks out: the declared commit on a pull request, the published tip on any other event (main must see a difference)"""
    return PAIR_ASSETS_COMMIT if event == 'pull_request' else ASSETS_BRANCH


def assets_check(path):
    """(ok, message): is this Tibia.dat the pair the repository declares?"""
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    if h.hexdigest() == PAIR_ASSETS_DAT_MD5:
        return True, 'Tibia.dat is pair %d, the declared one' % PAIR_ASSETS
    return False, ('Tibia.dat md5 %s is not the declared pair %d (%s). A pair was published and its pull request is not merged, or '
                   'PAIR_ASSETS, PAIR_ASSETS_DAT_MD5 and PAIR_ASSETS_COMMIT of server/tools/client_pair.py do not belong together: '
                   'client/MANIFEST.md "Publishing a new pair"' % (h.hexdigest(), PAIR_ASSETS, PAIR_ASSETS_DAT_MD5))


def main(argv):
    args = list(argv)
    dry = '--dry-run' in args
    force = '--force' in args
    args = [a for a in args if a not in ('--dry-run', '--force')]
    if args == ['assets']:
        print(PAIR_ASSETS)
        return 0
    if args == ['assets-md5']:
        print(PAIR_ASSETS_DAT_MD5)
        return 0
    if args == ['assets-commit']:
        print(PAIR_ASSETS_COMMIT)
        return 0
    if len(args) == 2 and args[0] == 'assets-ref':
        print(assets_ref(args[1]))
        return 0
    if len(args) == 2 and args[0] == 'assets-check':
        ok, message = assets_check(args[1])
        print(message if ok else '::error::' + message)
        return 0 if ok else 1
    if len(args) < 2 or args[0] not in ('show', 'set') or (args[0] == 'show') != (len(args) == 2):
        print(__doc__)
        return 1
    path = os.path.join(args[1], 'config.lua')
    if not os.path.isfile(path):
        print('%s: no config.lua' % args[1])
        return 1
    with open(path, encoding='utf-8', errors='surrogateescape', newline='') as f:
        text = f.read()
    have = parse(text)
    if args[0] == 'show':
        print('%s=%s' % (KEY, 'missing' if have is None else have))
        return 0
    if len(args) != 3 or not re.fullmatch(r'\d{1,3}', args[2]) or not 1 <= int(args[2]) <= 999:
        print('client pair: a whole number from 1 to 999')
        return 1
    n = int(args[2])
    if have is not None and n < have and not force:
        print('config.lua: %s is %d, %d is lower: refused (--force to lower it)' % (KEY, have, n))
        return 1
    new, old = patch(text, n)
    if new == text:
        print('config.lua: %s = %d already' % (KEY, n))
        return 0
    if not dry:
        with open(path, 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
            f.write(new)
    print('config.lua: %s %s -> %d%s' % (KEY, old if old is not None else '(missing)', n, ' (dry run)' if dry else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
