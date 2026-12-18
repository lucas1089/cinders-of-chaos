# Credits

The single list of every third-party source in Cinders of Chaos: engine, website, fonts, art packs and tools.
The game shows it in the Credits window (login screen CREDITS button, System > Credits in game). The website shows it
at `page.php?plugin=chaos&p=credits` (footer link "Créditos / Credits").

Both are generated from this file. After an edit run:

```
python3 -I client/tools/gen_credits.py     # -> client_chaos_credits/credits_data.lua, website credits_data.json
python3 -I tools/ci/check_credits.py       # every pack of the art *sources.csv files is listed here
```

Format, read by `client/tools/gen_credits.py`:

- Only the part between the `credits:begin` and `credits:end` markers is shown. The part after it is internal.
- `## English heading {pt-BR: Título em português}`: one section. The client shows the heading through `tr()`,
  so `client_chaos_locale/pt_br.lua` holds the same pair. `check_credits.py` checks it.
- `- **Name**`: one entry. Its indented lines are `Author:`, `Licence:`, `Credit:` (a line the licence asks us to
  show, shown word for word), `Used for:` and `Source:`. Each is optional. A `Soon:` line keeps the entry here
  but out of the game and the website (its client comes later: the Unity and Android clients, O833).
- A plain paragraph under a heading is shown as the section's note.

Licence notes below are copied from the repository's own records: client/MANIFEST.md, client/BASE.md,
client/fonts-src/*/README.md, website/README.md.

<!-- credits:begin -->

## Cinders of Chaos {pt-BR: Cinders of Chaos}

Game design, world, server systems, client interface, website and original art: the Cinders of Chaos team. The game's
files may not be extracted, decrypted or reused elsewhere: some art is licensed for this game only (Terms of Use).

- **Owner art**
  - Author: the Cinders of Chaos owner (own or commissioned art)
  - Used for: monster looks, wings, decoration and equipment sets
  - Source: the equipment set sheets are the owner's own art, made for us
- **Login artwork**
  - Author: the Cinders of Chaos team
  - Used for: the login screen
- **Owner-supplied outfits**
  - Source: supplied by the owner, source pack unnamed
  - Used for: the moon outfits and the costumes (plush bears, crawling hands, fry box)
- **Owner-supplied spell effects**
  - Source: supplied by the owner (a client's sprite file), origin unknown, source not named
  - Used for: 40 spell effects (frost, fire, lightning and arcane bursts, novas and rings, shield auras, a heal cross, slashes), client pair 68
- **Owner-supplied creature looks**
  - Source: supplied by the owner (a client's sprite file), origin unknown, source not named
  - Used for: 28 monster looks (spirits, beasts, fiends, reptiles, spiders, undead), client pair 70
- **Owner's outfit sheets, 2026-12-15**
  - Source: six outfit contact sheets given by the owner (2026-12-15, "Importar como está"), origin not recorded
  - Used for: six player outfits with two addons and a mounted pose, imported as drawn (outfits 3773-3778, client pair 122, O1026); the art is not in the repository, only in the sprite pair
- **Region music**
  - Author: the Cinders of Chaos team (own work, synthesised by `client/tools/gen_music.py`; no samples)
  - Used for: the music of the login screen, towns, hunting grounds, dungeons and rifts, boss fights and arenas

## Art with required credit {pt-BR: Arte com crédito obrigatório}

- **vinish.dev free VFX**
  - Author: vinish.dev
  - Licence: CC BY 4.0 (credit required, changes allowed)
  - Credit: VFX by vinish.dev (https://vinish.dev/free-vfx), CC BY 4.0, resized and re-timed
  - Used for: the HD effects option of the game (hdfx): procedural effect sheets cut to 32 frames, resized to 64 or 128 px cells and re-timed to our effects (client/tools/sprites/gen_hd_fx.py, O801)
  - Source: https://vinish.dev/free-vfx (sheets at https://vinish-vfx.pages.dev)
- **Will's Pixel Explosions**
  - Author: Will Tice / unTied Games
  - Licence: purchased; the licence asks for credit
  - Credit: Will's Pixel Explosions - Will Tice / unTied Games
- **Super Pixel Effects Gigapack**
  - Author: Will Tice / unTied Games
  - Licence: purchased; the licence asks for credit
  - Credit: Super Pixel Effects Gigapack - Will Tice / unTied Games
- **Abyssal Jelly**
  - Author: elie automata
  - Licence: free pack; commercial use and changes allowed; the licence asks for credit; shipped only inside the game, the files are never shared on their own
  - Credit: Abyssal Jelly - elie automata
  - Used for: the look of the Rotmother, a world boss (client pair 73)
- **Floating Eldritch Organism**
  - Author: elie automata
  - Licence: free pack; commercial use and changes allowed; the licence asks for credit; shipped only inside the game, the files are never shared on their own
  - Credit: Floating Eldritch Organism - elie automata
  - Used for: the look of Vhoss the Hexmaw, a raid boss (client pair 73)
- **Glacial Heart**
  - Author: elie automata
  - Licence: free pack; commercial use and changes allowed; the licence asks for credit; shipped only inside the game, the files are never shared on their own
  - Credit: Glacial Heart - elie automata
  - Used for: the look of Talath, a boss (client pair 73)
- **Abyssal Dreadwolf**
  - Author: elie automata
  - Licence: free pack; commercial use and changes allowed; the licence asks for credit; shipped only inside the game, the files are never shared on their own
  - Credit: Abyssal Dreadwolf - elie automata
  - Used for: the look of the Scourgejaw, a hunt monster (client pair 81)
- **Obsidian Crab Pixel Art**
  - Author: not named in the pack
  - Licence: personal and commercial use allowed; credit optional; shipped only inside the game, the files are never shared on their own
  - Credit: Obsidian Crab Pixel Art
  - Used for: the look of the Saltkin Pincher, a hunt monster (client pair 81)

## Art packs {pt-BR: Pacotes de arte}

Purchased packs. Their licence: use in personal and commercial games, modified or not; no attribution needed; the
assets themselves are never resold or shared. Mega VFX 500 is never used to train machine learning or as a style
reference; its effects are only imported into the game. The owner confirmed (2026-10-15) that the other WsT packs
here (spell, aura, tile and Meadow Monsters packs) have no such clause. The WsT monster packs bought later do: they
are never used for machine-learning training, and neither are the four WsT packs bought in October 2026 (wings, head
accessories, capes and cloaks, the Hollow Harvest Kit), which may not be shared even modified. The MutterPixel Studio packs (bought 2026-10-16 and later) and the
Pocket Cozy Pixels packs may be modified and recoloured, are never used as AI training data or a style reference, and
ask for credit (appreciated, not required). Listed here as thanks.

- **Magic VFX Spells & Impacts**
  - Author: WsT
  - Licence: purchased; credit not required
  - Used for: spell effects; since pair 36 every impact and circle (one colour each) and our procedural hits redrawn with them; since pair 82 (O735, not built yet) the other colours: 172 impacts and 17 circles
- **Auras & Buffs**
  - Author: WsT
  - Licence: purchased; credit not required
  - Used for: auras and buff effects; since pair 36 all 84 auras and states; since pair 82 (O735, not built yet) the other colours: 91 auras and 37 states
- **UI Game Feel**
  - Author: WsT
  - Licence: purchased; credit not required
  - Used for: level up, loot beams and other game feel effects; since pair 36 the level-up effect, the critical, dodge and block pop-ups and the rest of the set; since pair 73 two markers put back (quest marker, skull); since pair 82 (O735, not built yet) the other colours of 39 game feel effects and 14 markers (no text pictures)
- **Projectiles**
  - Author: WsT
  - Licence: purchased; credit not required; no resale, redistribution or sharing of the assets, even modified; never machine-learning training data
  - Used for: missiles; since pair 36 our procedural and the stock element missiles redrawn with them; since pair 41 (Projectiles 32px, the pack's native 32 px renders) the same missiles redrawn from those and three more appended; since pair 42 six more arrows and spears redrawn in place and fifteen more variants in free missile slots; the missiles of the attack spells in the Unity front-art scene (shipped encrypted)
- **Fields & Traps**
  - Author: WsT
  - Licence: purchased; credit not required
  - Used for: field and trap effects (all 31 since pair 36); since pair 82 (O735, not built yet) the other colours: 38 fields and traps
- **Mega VFX 500**
  - Author: WsT
  - Licence: purchased; credit not required
  - Used for: Mystic line spell effects and missiles; since pair 36 every effect (directional ones in eight directions) and the missiles that fit; Vol. 4 of the set (O606, pair 73): 47 effects for events that had no effect of their own (progress, rewards, boss marks, portals, snares, professions) and the boss warning pulse, at the set's own 32 px size (client/tools/sprites/gen_gap_fx.py); the Vol. 4 art is not in the repository, only in the sprite pair; since pair 73 three beams, three markers and the gravity press of a slowed creature put back, and one area burst (a clock face of runes) of Mega VFX 500 Vol. 3 (same author and licence terms as Grid Magic 500); since pair 82 (O735, not built yet, client/tools/sprites/gen_wst_more_fx.py) the rest of Vol. 3 and Vol. 4 at their own 32 px size: 2,058 Vol. 3 effects (134 cones and 100 waves in eight headings, 137 area and 49 tile spells) and 409 Vol. 4 effects (blasts, sigils, feedback, rewards, portals, pings, status, emotes and the rest); the art is not in the repository, only in the sprite pair
- **Pixel Spellcraft VFX**
  - Author: WsT
  - Licence: purchased; credit not required
  - Used for: the first animated spell effects, auras and missiles; since pair 36 also some of our procedural effects redrawn
- **Pixel Spellcraft VFX Vol. 3**
  - Author: WsT
  - Licence: purchased; credit appreciated, not required; no resale, redistribution or sharing of the assets, even modified (they ship only inside the compiled game); never machine-learning training data
  - Used for: since pair 106 (O896, client/tools/sprites/gen_spellcraft3_fx.py) the oblique 32 px renders of the set: 810 effects (auras, magic circles, tile fields, bursts, impacts, status skins and melee hits, the directional ones in eight headings) and 108 projectiles as 16-bit missiles; the art is not in the repository, only in the sprite pair
- **Pixel Spellcraft VFX Vol. 4 v2.0**
  - Author: WsT
  - Licence: purchased; unlimited personal and commercial use, modified or not, no attribution needed (credit appreciated); no resale, redistribution, sublicensing or sharing of the assets, even modified, alone or in another pack, template or generator; never machine-learning training data; provided as is
  - Used for: pair 122 (O1002, client/tools/sprites/gen_spellcraft4_fx.py; prepared, not built yet): the 288 picks of its 500 effects (client/tools/sprites/art_import/spellcraft4v2_select.csv: names, roles and source digests only, no picture) as 681 effects (auras, circles, tile fields, bursts, area spells, impacts, status marks, and melee hits, cones and waves in eight headings) and 27 projectiles as 16-bit missiles; 23 slots of the new spells take one of them; the art is not in the repository, only in the sprite pair
- **Grid Magic 500**
  - Author: WsT
  - Licence: purchased; credit appreciated, not required; no resale, redistribution or sharing of the assets, even modified (they ship only inside the compiled game); never machine-learning training data
  - Used for: since pair 36 (2026-10-22) all its tile spells, fields, area skills and cones (directional ones in eight directions), and our procedural area and hit effects redrawn with its tile spells
- **Anime Ki Auras**
  - Author: WsT
  - Licence: purchased; credit not required
- **Meadow Monsters Vol. 1**
  - Author: WsT
  - Licence: purchased; credit not required
  - Used for: monsters
- **WsT tile kits**
  - Author: WsT
  - Licence: purchased; credit not required
  - Used for: grounds, borders and map objects
- **God Valley Kit (Olympus Sky Island Tileset and Props)**
  - Author: WsT
  - Licence: purchased; unlimited personal and commercial use, modified or not, no attribution needed (credit appreciated); no resale, redistribution, sublicensing or sharing of the assets, even modified, alone or in another pack, template or generator; never machine-learning training data; provided as is
  - Used for: since pair 104 (O885, client/tools/sprites/gen_sky_kit.py) the sky isle of the ruined heaven: 155 items recoloured by code to our palettes (five grounds, the dusk void, the cloud rim and two edge sets, 20 cliff pieces, 34 props, 12 ruined props and two cloud rafts made by code from its pieces, and two lips made by code for the cloud and the meander path (the O857 cloud and marble border shapes recoloured to the ramp of the kit ground they border, 12 pieces each)); the art is not in the repository, only in the sprite pair
- **MutterPixel Studio animated VFX**
  - Author: MutterPixel Studio
  - Licence: purchased; use in games, modified or recoloured; no resale or sharing of the files; never AI training data
  - Credit: Art by MutterPixel Studio
  - Used for: condition auras, element blasts, missiles, level-up and boss fireworks, hit splashes, the loot beams (pair 36)
  - Source: Pixel Loot Beams - Animated VFX, Pixel Status Effects - Animated VFX Pack, Pixel Projectiles - Animated VFX, Pixel Fireworks - Animated VFX, Pixel Blood VFX - Animated VFX, Pixel Explosions - Animated VFX
- **MutterPixel Studio pixel art packs**
  - Author: MutterPixel Studio
  - Licence: purchased; use in games incl. commercial, modified or recoloured; no resale or sharing of the raw files (they ship only inside the compiled game); never AI or NFT training data or a style reference
  - Credit: Art by MutterPixel Studio
  - Used for: monsters, tiles, buildings, decoration, portals, magic effects, the one-tile Reward Chest look
  - Source: Frozen Ruins, Classic Horror Monsters, Trick-or-Treaters, Autumn Graveyard Builder, RPG Magic Shops, Big RPG Portal Gates, Survivor Base, Zombie City, Gothic Buildings, Animated Cult NPCs, Lava Islands, Animated Goblins, Wasteland City Buildings, Castle Throne Room, Dwarven Mountain, Fantasy Wall Decorations, Roman Battle Arenas, Medieval Castle Builder Kit, Ruined Medieval Buildings, Animated Volcano Pack, Pirate Ships Pack, Fantasy Portal Gates, Pixel Icebergs, Cozy Halloween Market, RPG Castle Buildings, Haunted Ghosts, Ghost Town Builder, Zombie Outbreak Response, Desert Campsite, Haunted Manor Builder Kit, Dark Worship Interior, Animated War Beasts 1, Goblin Camp, Wasteland Town Buildings, Mushroom Buildings, Wizard Buildings, Roman Vineyards & Wineries, Orchard Trees Pack, Medieval War Machines, Colossal Ruined Towers, Ancient Pyramid Pack, Desert World Builder Kit, Magic Forest Ancient Ruins & Mystic Flora, Demon Creatures, Magic Effects, Summoning Circles, Haunted Graveyard Builder Kit, Castle Dungeon, Mineshaft Builder Kit, Ruined Village Builder Kit, Ancient & Mysterious Landmarks, Animated Skeleton NPC Pack, Vermin Pro Expansion, Giant Squid Boss, Animated Trees, Medieval War Camp, RPG Guard Buildings, Desert Village Buildings, Roman Temples & Shrines, RPG Weapons, Castle Royal Bedroom, Survivor Characters, Zombie Civilians, Dinosaur Fossil Dig Site, Roman City Builder
- **Pocket Cozy Pixels packs**
  - Author: BloomPixle / Pocket Cozy Pixels
  - Licence: purchased; commercial use and edits allowed; no resale or free sharing of the raw files (they ship only inside the compiled game); no AI image generator or NFT training
  - Credit: Art by Pocket Cozy Pixels
  - Used for: bushes, water tiles, village decoration
  - Source: Cozy Farmhouse Bathroom, Boats & Docks Pack, Forest Bushes & Berry Shrubs, Fishing Village Pack, Forest Builder Packs, Forgotten Forest Ruins, Cozy World Animated Sewer Builder Kit
- **WsT monster packs**
  - Author: WsT
  - Licence: purchased; unlimited personal and commercial use, modified or not, no attribution needed (credit appreciated); no resale, redistribution, sublicensing or sharing of the raw assets, even modified; never machine-learning training data or a style reference
  - Used for: monsters: the Duskmarch Warhost, Gilded Ruin and Rustmire Monsters packs (75 creatures) as the sheet looks of pair 30, and since pair 71 (O540) 70 of them as creature outfits with the default colours drawn in (large ones halved); the art is not in the repository
- **WsT Magic VFX / monster packs**
  - Author: WsT
  - Licence: purchased; credit appreciated, not required; no resale, redistribution or sharing of the assets, even modified (they ship only inside the compiled game); never machine-learning training data
  - Credit: WsT Magic VFX / monster packs (by WsT)
  - Used for: 51 hunting monsters and the new looks of 17 more (2026-10-22); the spell, level-up and game feel effects of pair 36 (the packs listed above)
- **WsT Wings Pack**
  - Author: WsT
  - Licence: purchased; personal and commercial use, modified or not; no attribution needed (credit appreciated); no resale, redistribution or sharing of the assets, even modified; never machine-learning training data
  - Used for: wings cosmetics; since pair 83 (O747, not built yet, client/tools/sprites/gen_wst_wear.py) its oblique 32 px pieces: 73 of our code-drawn wings looks redrawn in place with the pack piece and one new wings look, the wearer lifted by the pack's levitation; the art is not in the repository, only in the sprite pair
- **WsT Head Accessories Pack**
  - Author: WsT
  - Licence: purchased; personal and commercial use, modified or not; no attribution needed (credit appreciated); no resale, redistribution or sharing of the assets, even modified; never machine-learning training data
  - Used for: head accessory cosmetics; since pair 83 (O747, not built yet) 66 of its oblique 32 px pieces on a layer of their own round the body; the art is not in the repository, only in the sprite pair
- **WsT Capes & Cloaks Pack**
  - Author: WsT
  - Licence: purchased; personal and commercial use, modified or not; no attribution needed (credit appreciated); no resale, redistribution or sharing of the assets, even modified; never machine-learning training data
  - Used for: cape cosmetics; since pair 83 (O747, not built yet) 78 of its oblique 32 px pieces on a layer of their own round the body; the art is not in the repository, only in the sprite pair
- **WsT Hollow Harvest Kit**
  - Author: WsT
  - Licence: purchased; personal and commercial use, modified or not; no attribution needed (credit appreciated); no resale, redistribution or sharing of the assets, even modified; never machine-learning training data
  - Used for: harvest farmland and catacomb tiles, decoration, event props and monsters (planned); since pair 71 (O540) 7 of its creatures as creature outfits (a werewolf, a witch, a pumpkin brute, a scarecrow, a ghost, two skeletons); the art is not in the repository
- **500 Christmas Decorations & Gifts**
  - Author: WsT
  - Licence: purchased; use in the game allowed; no redistribution or sharing of the assets, even modified (they ship only inside the compiled game); never machine-learning training data
  - Used for: the Christmas decor of Cinderhold (O792, owner 2026-11-28): since pair 93 all 658 pieces of its 500 designs (presents, trees, garlands, string lights that twinkle, wreaths, snowmen, market stalls, arches) as decor items, placed in the city every December by the seasonal layer; the art is not in the repository, only in the sprite pair
- **32x32 RPG Animated Free Pack v2**
  - Author: Torpil Studio (named by the owner; the pack itself names no author)
  - Licence: free; use and edits in our game allowed, commercial or not; no resale, redistribution or sharing of the sprites, edited or not; no claim of authorship; never machine-learning training data
  - Used for: since pair 95 (O846, owner 2026-12-03) the animated looks of 36 runes and the 12 Everfull potions, four runes recoloured; the art is not in the repository, only in the sprite pair
- **32x32 RPG Animated Item Packs**
  - Author: an independent pixel art seller (21 packs bought by the owner, 2026-12-05)
  - Licence: purchased; use and edits in our game allowed, commercial or not; no resale, redistribution or sharing of the sprites, edited or not; no claim of authorship; never machine-learning training data
  - Used for: since pair 100 (O866, owner 2026-12-05) 535 animated item icons as new items: staffs, swords, bows, axes, crossbows, maces, packs, spellbooks, tools, armour, legs, shields, boots, hats, helmets, necklaces, rings and four matching sets; the art is not in the repository, only in the sprite pair
- **Slashes & Impacts FX Pack**
  - Author: TeraRush (itch.io)
  - Licence: purchased (LICENSE.txt v1.0 of the pack); any number of our own games, free or commercial; edited, recoloured, resized, cropped, combined and retimed; shipped inside the game files players download; never resold, shared or given away as assets on their own, edited or not, nor in another pack, template, tool or asset store; never in NFTs or AI training datasets; no claim of the original artwork; credit appreciated, not required ("FX by TeraRush")
  - Used for: since pair 101 (O878, owner 2026-12-06, client/tools/sprites/gen_slash_fx.py) 63 of its 64 melee effects as the hit of the melee auto attack, by weapon family and element: halved to game size, slashes and thrusts in four headings, 141 effects; the art is not in the repository, only in the sprite pair
- **BANE - HD Status Effect VFX**
  - Licence: purchased; commercial use, modified, recoloured and retimed; no credit needed; no redistribution of the image files, no asset store, never AI training data; every frame comes from a procedural generator program whose code was written with AI help (no image-generation model, no stock art)
  - Used for: the status layer of pair 73 (O597): start, loop and end of 14 statuses drawn on a creature (burn, freeze, shock, poison, curse, root, soak, stun, confusion, haste, blessing, regeneration, shield, fury), scaled to game size; the art is only in the sprite pair, not in the repository
- **UNMAKE - Death, Dissolve & Disintegration VFX**
  - Licence: purchased; commercial use, modified, recoloured and retimed; no credit needed; no redistribution of the image files, no asset store, never AI training data
  - Used for: the ground overlays of five kill dissolves of pair 73 (O597): a pool, broken earth, bones, vapour and rubble, with the pack's body removed; the art is only in the sprite pair, not in the repository
- **Giant Boss Pack 7, Abyssal King (Top-Down)**
  - Licence: purchased; commercial use and modification; credit optional; no resale and no redistribution of the files
  - Used for: Malgrath, the Drowned Crown, an arena boss of pair 74 (O637, client/tools/sprites/gen_malgrath_boss.py): its outfit (idle and walk, the front view in all four directions) and eight attack, arrival and death effects that carry its body; the art is only in the sprite pair, not in the repository
- **Dark Fantasy RPG UI Kit Full Pack**
  - Author: ZSS Game Lab (itch.io)
  - Licence: purchased; personal and commercial use, resized, recoloured and modified; no resale, redistribution or repackaging of the files as standalone assets (credit appreciated); made with AI-assisted workflows and refined by hand
  - Used for: the liquid orb rings, the character plate, the action bar slots, window, panel, button, tab, text field, tooltip and minimap frames (cropped, resized and recoloured by client/tools/import_hud_kit.py; the original files are not in the repository)
- **MORTIS spell VFX pack**
  - Licence: purchased by the owner (LICENSE.txt v1.0 of the pack); unlimited personal and commercial projects; modify, recolour, retime and re-atlas allowed; no credit needed; the image files are never resold or redistributed as an asset pack, never uploaded to an asset store or stock site, never machine-learning training data
  - Used for: three death spells whose old effect did not read at game size: a skull bolt (Marrow Bolt), bone splinters (Bone Shrapnel), a life steal aura (Life Siphon); game size, not HD (client/tools/sprites/gen_spell_vfx.py, O596, trimmed by O600); the art is not in the repository, only in the sprite pair (pair 73)
- **A freely shared potion-throwing pack**
  - Licence: shared freely by its maker; no licence text
  - Used for: throwable potion flasks, projectiles and bursts

## Free assets {pt-BR: Recursos gratuitos}

Free effect, icon, font and sprite packs. Their files name no author, except the AI Sprite Studio pack.

- **FX Pack 1-4**
  - Author: free asset pack
  - Licence: free to use
- **64x64 Explo and Power**
  - Author: free asset pack
  - Licence: free to use
- **500 Bullet 24x24**
  - Author: free asset pack
  - Licence: free to use
- **48x48 Shader Slash**
  - Author: free asset pack
  - Licence: free to use
- **32x32 Shades Effect**
  - Author: free asset pack
  - Licence: free to use
- **Shader Cylinder 64x96**
  - Author: free asset pack
  - Licence: free to use
- **Free Part 1-36**
  - Author: free asset pack
  - Licence: free to use
- **Raven Fantasy Icons**
  - Author: free asset pack
  - Licence: free to use
  - Used for: ring and necklace looks
- **Future Millennium font**
  - Author: free asset pack
  - Licence: free to use
- **Gem set**
  - Author: free asset pack
  - Licence: free to use
  - Used for: the old gem looks in five tiers, used until 2026-11-11; new gem art replaced them and nothing draws this set any more (a client not yet updated still shows it)
- **Text effects set**
  - Author: free asset pack
  - Licence: free to use
  - Used for: status words over creatures
- **Temple tileset**
  - Author: supplied by the owner, source author not recorded
  - Licence: free to use, per the owner (2026-11-06); no licence text came with the file
  - Used for: temple floors, gilded borders, mosaic, carpet, walls, pillars, torch and statue pedestals, placed with the map editor
- **Hunting area maps**
  - Author: RyuKage
  - Licence: free map, shared as free to use; the map files carry no licence text
  - Used for: the terrain of four hunts (Brickhold Depths, Cinderbrick Halls, Rimewind Isle, Dunereach Isle), cut from free community maps
- **Donated map**
  - Author: donated to the owner, author not recorded
  - Licence: given to the owner to use (2026-11-28); no licence text came with the file
  - Used for: the terrain of four hunts (Fernshadow Isle, Sinkmire Rings, Emberwell Grotto, Hushvault Crypts) and of the Molten Altar, Ormathulak's lair; our own monsters, none of the map's
  - Source: mapa doado ao dono (servidor B)
- **Modular Ruins Pack (Ultimate Modular Ruins)**
  - Author: Quaternius
  - Licence: Creative Commons Zero 1.0 (CC0); the licence text is in unity/Client/Assets/Chaos/Resources/Ruins3d/License.txt
  - Used for: the 3D architecture test of the Unity prototype (floors, walls, pillars, torches and props, restyled in code), not in the main game client
  - Source: https://quaternius.com/packs/ultimatemodularruins.html
  - Soon: the Unity client comes later (O833); not shown in the game or on the website yet
- **Ultimate Nature Pack**
  - Author: Quaternius
  - Licence: Creative Commons Zero 1.0 (CC0); the licence text is in unity/Client/Assets/Chaos/Resources/Nature3d/License.txt
  - Used for: the 3D world of the Unity prototype (trees, bushes, rocks, grass and plants on the maps, restyled in code; 28 of the pack's models, the autumn, snow, cactus and palm variants not used), not in the main game client
  - Source: https://quaternius.com/packs/ultimatenature.html
  - Soon: the Unity client comes later (O833); not shown in the game or on the website yet
- **RPG Character Pack**
  - Author: Quaternius
  - Licence: Creative Commons Zero 1.0 (CC0); the licence text is in unity/Client/Assets/Chaos/Resources/Chars3d/License.txt
  - Used for: the fallback 3D characters of the Unity prototype (Warrior, Cleric and Wizard, rigged, idle pose, tinted darker in code; used when the KayKit characters are not in the build), not in the main game client
  - Source: https://quaternius.com/packs/rpgcharacters.html
  - Soon: the Unity client comes later (O833); not shown in the game or on the website yet
- **KayKit Character Pack: Adventurers (1.0)**
  - Author: Kay Lousberg (KayKit)
  - Licence: Creative Commons Zero 1.0 (CC0); the licence text is fetched with the files as unity/Client/Assets/Chaos/Resources/KayKit/LICENSE_Adventurers.txt
  - Used for: the 3D characters of the Unity prototype: the Knight, Barbarian, Mage, Rogue and hooded Rogue models with their weapons and shields stand for the 21 classes and the human monsters, rigged, idle pose, tinted in code. Not stored in the repository: unity/tools/fetch_3d_assets.py downloads it at a pinned commit and checks every file; it ships in the Unity build. Not in the main game client
  - Source: https://github.com/KayKit-Game-Assets/KayKit-Character-Pack-Adventures-1.0
  - Soon: the Unity client comes later (O833); not shown in the game or on the website yet
- **KayKit Character Pack: Skeletons (1.0)**
  - Author: Kay Lousberg (KayKit)
  - Licence: Creative Commons Zero 1.0 (CC0); the licence text is fetched with the files as unity/Client/Assets/Chaos/Resources/KayKit/LICENSE_Skeletons.txt
  - Used for: the dark monsters of the Unity prototype: the skeleton warrior, mage, rogue and minion (with the blade, axe, staff, crossbow and shields) stand for the undead and the other monsters, and for the Lich and the Bone Lord classes; glowing eyes, tinted in code. Not stored in the repository: unity/tools/fetch_3d_assets.py downloads it at a pinned commit and checks every file; it ships in the Unity build. Not in the main game client
  - Source: https://github.com/KayKit-Game-Assets/KayKit-Character-Pack-Skeletons-1.0
  - Soon: the Unity client comes later (O833); not shown in the game or on the website yet
- **AI Sprite Studio**
  - Author: AI Sprite Studio, AI-generated free sample pack (the art is AI-generated and is not claimed to be hand-drawn)
  - Licence: personal and commercial use allowed, no exclusivity; terms at https://aispritestudio.com/terms/
  - Used for: seven monster looks (a crystal tortoise, a purple mage, an orc warrior, an armored berserker, a teal mage, a crowned knight and a sea naga), their colours reduced and used as monsters of the hunts
  - Source: https://aispritestudio.com/terms/
- **Pixel Floating Text & Damage Numbers**
  - Author: free pixel art pack; its files name no author
  - Licence: Creative Commons Zero 1.0 (CC0); the licence text is in client/tools/number_fonts/LICENSE-CC0.txt
  - Used for: the pixel fonts of the floating numbers: damage, critical, healing, mana, poison and burn (the poison and healing colours turned to the game's green and cyan, a lowercase k drawn in each style for short numbers)
- **Pixel Art Magic Sprite Effects and Icons Pack, Mace Pixel Art Game Icons, Free RPG Loot Icons Pixel Art, Magic Artifacts Pixel Art Icons, Scroll Pixel Art Icons**
  - Author: CraftPix.net
  - Licence: free (https://craftpix.net/file-licenses/); use and edits in our game allowed, commercial or not; no attribution required; the files are never resold, redistributed or shipped so that a player can save or export them; never used to train or build any AI
  - Used for: since pair 108 (O908, owner 2026-12-06, client/tools/sprites/gen_magic_fx.py and gen_loot_icons.py) 13 magic effects (an explosion, a sun strike, rising spikes, a fire burst and its flame loop, four fire walls, a golden hand, two lightnings and a dark spiral) and 196 item icons as new items: 58 club bases, 46 loot materials, 44 magic relics and 48 scrolls, recoloured to the game's palette, some mirrored; the art is not in the repository, only in the sprite pair
- **Beholder Monsters Top-Down Pixel Art Sprites, Golem Pixel Art Top-Down Sprite Pack**
  - Author: CraftPix.net
  - Licence: purchased (https://craftpix.net/file-licenses/); use and edits in a commercial game allowed; the source files are never redistributed or shipped so that a player can save or export them; never used with any AI
  - Used for: since pair 109 (O909, owner 2026-12-07, client/tools/sprites/gen_pack_monsters.py) two hunt monsters, the Riftshard Golem and the Hollowgaze Horror: the third colour variant of each pack, four directions, idle and walk; the art is not in the repository, only in the sprite pair
- **Forest Top Down Tileset Pixel Art, Rocky Top Down Tileset Pixel Art for RPG, Glowing Cave Top Down Tileset 2D Pixel Art, Top Down Crystals Pixel Art, Free Top Down Bushes Pixel Art, Free Top Down Ruins Pixel Art, Free Rocks and Stones Top Down Pixel Art, Free Pixel Art Dungeon Objects Asset Pack, Free Pixel Dungeon Props and Objects Asset Pack**
  - Author: CraftPix.net
  - Licence: https://craftpix.net/file-licenses/; use and edits in our game allowed, commercial or not; the files are never resold, redistributed or shipped so that a player can save or export them; never used to train or build any AI
  - Used for: since pair 110 (O910, owner 2026-12-07, client/tools/sprites/gen_pack_tiles.py) four grounds (wildwood grass, trampled earth, deep moss, shadow slate) with their 12 border pieces each, put together from the packs' cells, and 63 decorations as new items: trees, boulders, crystals, cave growths, ruins, a dragon skull, a knight statue, a banner, a specimen jar and a flask, toned to the game's palette, some mirrored; the art is not in the repository, only in the sprite pair
- **Undead Tileset Top Down Pixel Art, Cursed Land Top Down Pixel Art Tileset, Smoke Effect Sprites Pixel Art**
  - Author: CraftPix.net
  - Licence: purchased (https://craftpix.net/file-licenses/); use and edits in a commercial game allowed; the source files are never redistributed or shipped so that a player can save or export them; never used with any AI
  - Used for: since pair 111 (O911, owner 2026-12-07, client/tools/sprites/gen_pack_decor2.py and gen_smoke_fx.py) 97 decorations of an undead land and a cursed land (a crowned bone colossus, gravestones, ribcages, dead trees that sway, a giant root eye, fanged maw walls, tentacle trees, pustule rocks, eyeball stalks) and 11 grey smoke effects (a burst, rising smoke, a ghost, a skull, three rings, a puff, falling smoke, two smoke loops), at their own pixel size; the art is not in the repository, only in the sprite pair

- **Cave Tileset Top Down Pixel Art, Swamp Top-Down Tileset Pixel Art, Seabed Pixel Art Top Down Tileset, Winter Top-Down Pixel Art Tileset for RPG, Desert Tileset Top Down Pixel Art**
  - Author: CraftPix.net
  - Licence: purchased (https://craftpix.net/file-licenses/); use and edits in a commercial game allowed; the source files are never redistributed or shipped so that a player can save or export them; never used with any AI
  - Used for: since pair 112 (O912, owner 2026-12-07, client/tools/sprites/gen_pack_decor3.py) 123 decorations of a cave, a swamp, a seabed, a winter land and a desert (a horned demon skull gate, a giant spider, crystals, stalagmites, lava vents, giant moss trees, a skull-faced tree, skull totems, pitcher plants, swaying bog plants, a giant sea serpent skeleton, a giant octopus, corals, urchins, an ice tree-spirit, frozen trees, ice crystals, snowy ruins, desert serpent skeletons, dead trees and skulls), at their own pixel size; the art is not in the repository, only in the sprite pair

- **Fire Magic Effects Pixel Art, Explosion Sprites Pixel Art, Staff Pixel Art Icons, Sigil Pixel Art Icons, Undead Loot Pixel Art Icons, Demon Loot Pixel Art Icons, Skull and Bone Pixel Art Icons, Crafting Material Pixel Art Icons, Gems Pixel Art Icons, Armor Pixel Art Icons, Potion Pixel Art Icons, Treasure 32x32 Pixel Art Icons**
  - Author: CraftPix.net
  - Licence: purchased (https://craftpix.net/file-licenses/); use and edits in a commercial game allowed; the source files are never redistributed or shipped so that a player can save or export them; never used with any AI
  - Used for: since pair 113 (O914, owner 2026-12-07, client/tools/sprites/gen_fire_fx.py and gen_loot_icons2.py) 17 effects (a fire pillar, a ring of fire, a fire flower, a magma geyser, a lava puddle, a small fire, a fire whirl, a phoenix, plain, two-colour and huge explosions, poison gas and energy bursts and rings, a burning ring and a bolt from the sky), halved to the game's size but the small fire, and 576 item icons as new items: 78 staffs, 48 sigils, 50 undead and 50 demon loot pieces, 48 skulls and bones, 48 crafting materials, 48 gems and ores, 100 armour pieces, 30 potions and 76 coins and treasures; the art is not in the repository, only in the sprite pair

- **Cursed Land Objects Pixel Art, Undead Land Objects Pixel Art, Swamp Objects Pixel Art, Glowing Cave Objects Pixel Art, Treasure 32x32 Pixel Art Icons, Magic Objects Pixel Art Icons, Chapel Tileset Pixel Art**
  - Author: CraftPix.net
  - Licence: purchased (https://craftpix.net/file-licenses/); use and edits in a commercial game allowed; the source files are never redistributed or shipped so that a player can save or export them; never used with any AI
  - Used for: since pair 114 (O915, owner 2026-12-07, client/tools/sprites/gen_pack_decor4.py) 219 decorations at their own pixel size: flesh horrors (claw growths, tooth spires and pits, eggs, eye pods, rune stones, a tentacle maw, a winged horror), undead pieces (a lich throne, a bone dragon, a bone centipede, coffins, graves, web trees, skull piles), swamp witch huts, totems, a cauldron, skull trees, snapping plants and statues, glowing cave crystals, flowers, geysers, pentacles and rune statues, ten treasure chests in four fill states, ten bubbling cauldrons and chapel pieces (statues, pews, stained glass, candles, a candelabra and an altar); the art is not in the repository, only in the sprite pair

## Fonts {pt-BR: Fontes}

SIL Open Font License 1.1. The licence texts ship with the client in `data/fonts/chaos/` and with the website in
`layouts/chaos/assets/fonts/`. The bitmap fonts made from them are named by role, so they carry no Reserved Font Name.

- **Cinzel**
  - Author: Copyright 2020 The Cinzel Project Authors
  - Licence: SIL Open Font License 1.1
  - Used for: the login splash and captions of the client (its window titles until O888); the website's headings, menu and window titles; the titles, tags and the Play label of the game launcher (a weight 700 instance, launcher/assets/fonts/)
  - Source: https://github.com/NDISCOVER/Cinzel
- **Cinzel Decorative**
  - Author: Copyright 2012 Natanael Gama
  - Licence: SIL Open Font License 1.1
  - Used for: the window titles of the client (the bold weight, O888)
  - Source: https://github.com/google/fonts/tree/main/ofl/cinzeldecorative
- **Terminus (TTF)**
  - Author: Copyright 2010 Dimitar Toshkov Zhekov; Copyright 2011-2023 Tilman Blumenbach
  - Licence: SIL Open Font License 1.1
  - Used for: a monospaced client font for chat and terminal numbers, shipped with the client and not loaded yet (O888)
  - Source: https://files.ax86.net/terminus-ttf/
- **Alegreya SC**
  - Author: Copyright 2011 The Alegreya Project Authors, Huerta Tipográfica
  - Licence: SIL Open Font License 1.1
  - Used for: Codex titles and headings, and the title of the RmlUi test window
  - Source: https://github.com/huertatipografica/Alegreya
- **Alegreya Sans**
  - Author: Copyright 2013 The Alegreya Sans Project Authors, Huerta Tipográfica
  - Licence: SIL Open Font License 1.1
  - Used for: text over the game picture, and the text of the RmlUi test window; the website's body text; the text of the game launcher
  - Source: https://github.com/huertatipografica/Alegreya-Sans
- **IM Fell English**
  - Author: Copyright (c) 2010, Igino Marini
  - Licence: SIL Open Font License 1.1
  - Used for: NPC dialogue
  - Source: https://github.com/librefonts/imfellenglish
- **PT Sans**
  - Author: Copyright (c) 2010, ParaType Ltd., with Reserved Font Names "PT Sans" and "ParaType"
  - Licence: SIL Open Font License 1.1
  - Used for: the small interface fonts with the pt-BR letters
  - Source: https://www.paratype.com/public

## Sounds {pt-BR: Sons}

Game sounds (game_chaossound, O238): short picks from four packs and four Freesound recordings, cut, set to mono and
levelled by `client/tools/gen_sfx.py`. All four packs are Creative Commons Zero 1.0 (the licence text in each pack's own
download reads "License: (Creative Commons Zero, CC0)"): no credit is required, and we credit the author anyway. World
sounds (O888: doors, chests, crates, drawers, coffins, levers, animals): one Freesound recording each whose page states
Creative Commons 0, cut, set to mono and levelled by its loudest 50 ms (O1036) by `client/tools/gen_world_sfx.py`
(`client/tools/world_sfx_sources.csv`). Monster sounds
(O891: attack, hurt, death and idle of each monster family): the same way, one Freesound recording each whose page states
Creative Commons 0, by `client/tools/gen_monster_sfx.py` (`client/tools/monster_sfx_sources.csv`). Footsteps (O892: two or
three steps of each ground class): the same way, one Freesound recording each whose page states Creative Commons 0, by
`client/tools/gen_footstep_sfx.py` (`client/tools/footstep_sfx_sources.csv`). The biome ambience loops
(O891, game_chaosambience) and the event sounds (O1036: boss warning, potion, death, quest, NPC trade;
`client/tools/gen_event_sounds.py`) are our own work, synthesised: no recording.

- **Impact Sounds**
  - Author: Kenney (www.kenney.nl)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: hits, critical hits, kills, damage taken, blocks, ice, holy and earth spell sounds, the level up and unique drop sounds
  - Source: https://kenney.nl/assets/impact-sounds
- **RPG Audio**
  - Author: Kenney (www.kenney.nl)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: dodges, physical spell sounds and the rare drop coins
  - Source: https://kenney.nl/assets/rpg-audio
- **Interface Sounds**
  - Author: Kenney (www.kenney.nl)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: healing, goal and window sounds
  - Source: https://kenney.nl/assets/interface-sounds
- **Sci-fi Sounds**
  - Author: Kenney (www.kenney.nl)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: energy spell sounds and the death spell sounds death_2, death_3
  - Source: https://kenney.nl/assets/sci-fi-sounds
- **Fire Magic**
  - Author: qubodup (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: fire spell sound fire_1
  - Source: https://freesound.org/people/qubodup/sounds/442872/
- **Fire - Rpg**
  - Author: colorsCrimsonTears (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: fire spell sound fire_2
  - Source: https://freesound.org/people/colorsCrimsonTears/sounds/563541/
- **Fire 2 - Rpg**
  - Author: colorsCrimsonTears (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: fire spell sound fire_3
  - Source: https://freesound.org/people/colorsCrimsonTears/sounds/563540/
- **Negative Spell Effect**
  - Author: qubodup (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: death spell sound death_1
  - Source: https://freesound.org/people/qubodup/sounds/827664/
- **Wooden door open-close**
  - Author: Ryding (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: world sound door_wood_open_1, door_wood_close_2
  - Source: https://freesound.org/people/Ryding/sounds/125958/
- **Wooden Door Open and Close**
  - Author: IENBA (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: world sound door_wood_open_2
  - Source: https://freesound.org/people/IENBA/sounds/607911/
- **Close Wooden Door**
  - Author: nozefian (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: world sound door_wood_close_1
  - Source: https://freesound.org/people/nozefian/sounds/397917/
- **Metal gate opening**
  - Author: thomasanthony321 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: world sound door_iron_open
  - Source: https://freesound.org/people/thomasanthony321/sounds/682776/
- **JailDoorClose**
  - Author: TurtleLG (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: world sound door_iron_close
  - Source: https://freesound.org/people/TurtleLG/sounds/80449/
- **Stone Slab Door Grinding - Heavy Rock Scrape (Mono)**
  - Author: NahuelMartinez (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: world sound door_stone_open
  - Source: https://freesound.org/people/NahuelMartinez/sounds/844329/
- **Stone slab**
  - Author: Scottrex05 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: world sound door_stone_close
  - Source: https://freesound.org/people/Scottrex05/sounds/593489/
- **Fence Opening**
  - Author: Robo9418 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: world sound door_fence_open
  - Source: https://freesound.org/people/Robo9418/sounds/841832/
- **fence gate shut**
  - Author: shakaharu (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: world sound door_fence_close
  - Source: https://freesound.org/people/shakaharu/sounds/88500/
- **Curtains Opening or Closing 3 Short**
  - Author: RutgerMuller (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: world sound door_curtain
  - Source: https://freesound.org/people/RutgerMuller/sounds/51139/
- **Treasure Chest Open**
  - Author: steprock (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: world sound chest_1
  - Source: https://freesound.org/people/steprock/sounds/771164/
- **Chest Opening**
  - Author: spookymodem (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: world sound chest_2
  - Source: https://freesound.org/people/spookymodem/sounds/202092/
- **Wooden Box: Open / Close 2 (Compilation)**
  - Author: Sheyvan (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: world sound crate_1, crate_2
  - Source: https://freesound.org/people/Sheyvan/sounds/475294/
- **Opening drawer**
  - Author: mpue76 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: world sound drawer_1
  - Source: https://freesound.org/people/mpue76/sounds/541417/
- **Drawer open Mid**
  - Author: HonorHunter (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: world sound drawer_2
  - Source: https://freesound.org/people/HonorHunter/sounds/271659/
- **coffin3**
  - Author: Kneeling (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: world sound coffin_1
  - Source: https://freesound.org/people/Kneeling/sounds/642949/
- **Opening the sarcophagus**
  - Author: Breviceps (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: world sound coffin_2
  - Source: https://freesound.org/people/Breviceps/sounds/457529/
- **lever**
  - Author: Krokulator (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: world sound lever_1
  - Source: https://freesound.org/people/Krokulator/sounds/696746/
- **lever**
  - Author: Mihacappy (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: world sound lever_2
  - Source: https://freesound.org/people/Mihacappy/sounds/828131/
- **Cow Moo**
  - Author: invertedturtle (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: world sound animal_cow
  - Source: https://freesound.org/people/invertedturtle/sounds/546481/
- **Pig Oink**
  - Author: qubodup (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: world sound animal_pig
  - Source: https://freesound.org/people/qubodup/sounds/442906/
- **Sheep baaing 5 - Norwegian sheep expressing itself concisely**
  - Author: michaelperfect (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: world sound animal_sheep
  - Source: https://freesound.org/people/michaelperfect/sounds/710300/
- **chicken sound - clucking**
  - Author: chanyatenn (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: world sound animal_chicken
  - Source: https://freesound.org/people/chanyatenn/sounds/424076/
- **Turkey - Gobble 4 - 96kHz**
  - Author: JarredGibb (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: world sound animal_turkey
  - Source: https://freesound.org/people/JarredGibb/sounds/233126/
- **Bovines - American Bison; Nasal Huffs, Close Perspective**
  - Author: TheKingOfGeeks360 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: world sound animal_bison
  - Source: https://freesound.org/people/TheKingOfGeeks360/sounds/867549/
- **Agressive Bees**
  - Author: dlp_coasters (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: world sound animal_bees
  - Source: https://freesound.org/people/dlp_coasters/sounds/462867/
- **zombie attack.mp3**
  - Author: 3Zander_Games (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound undead_attack
  - Source: https://freesound.org/people/3Zander_Games/sounds/680756/
- **Zombie Groan 0**
  - Author: OwNathan (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound undead_attack_2
  - Source: https://freesound.org/people/OwNathan/sounds/754438/
- **Zombie Pain 5.wav**
  - Author: tonsil5 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound undead_hurt
  - Source: https://freesound.org/people/tonsil5/sounds/555426/
- **Zombie Groan 3**
  - Author: OwNathan (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound undead_hurt_2
  - Source: https://freesound.org/people/OwNathan/sounds/754441/
- **Zombie Death 1.wav**
  - Author: tonsil5 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound undead_death
  - Source: https://freesound.org/people/tonsil5/sounds/555412/
- **Decayed Zombie Death 3**
  - Author: scorpion67890 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound undead_death_2
  - Source: https://freesound.org/people/scorpion67890/sounds/851775/
- **Zombie Growl 5.wav**
  - Author: tonsil5 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound undead_idle
  - Source: https://freesound.org/people/tonsil5/sounds/555417/
- **Ghost Creature Monster Scream SFX 201129_0079.wav**
  - Author: szegvari (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound ghost_attack
  - Source: https://freesound.org/people/szegvari/sounds/546507/
- **synthetic eerie scream 04**
  - Author: rubberduck9999 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound ghost_hurt
  - Source: https://freesound.org/people/rubberduck9999/sounds/676314/
- **Banshee Scream Monster 2**
  - Author: NachtmahrTV (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound ghost_death
  - Source: https://freesound.org/people/NachtmahrTV/sounds/618111/
- **Ghost Moan 1.wav**
  - Author: SirBedlam (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound ghost_idle
  - Source: https://freesound.org/people/SirBedlam/sounds/329519/
- **Beast Snarling**
  - Author: Christopherderp (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound beast_attack
  - Source: https://freesound.org/people/Christopherderp/sounds/342204/
- **bark yelp dog small int.flac**
  - Author: kyles (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound beast_hurt
  - Source: https://freesound.org/people/kyles/sounds/452180/
- **Dog death cry - video game quality / bad-ish quality**
  - Author: greyfeather (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound beast_death
  - Source: https://freesound.org/people/greyfeather/sounds/724927/
- **Beast growl**
  - Author: Tesseract31246 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sounds beast_idle, beast_idle_2, beast_idle_3
  - Source: https://freesound.org/people/Tesseract31246/sounds/796440/
- **Insect Animal Growl Chitter**
  - Author: SecureSubset (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound insect_attack
  - Source: https://freesound.org/people/SecureSubset/sounds/800277/
- **Insect**
  - Author: NoisyRedFox (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound insect_hurt
  - Source: https://freesound.org/people/NoisyRedFox/sounds/760564/
- **Beetle Squark5.wav**
  - Author: warrenXG (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound insect_hurt_2
  - Source: https://freesound.org/people/warrenXG/sounds/502211/
- **squished.mp3**
  - Author: FairCashew (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound insect_death
  - Source: https://freesound.org/people/FairCashew/sounds/686363/
- **Insect chittering.wav**
  - Author: guitar_paul1 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound insect_idle
  - Source: https://freesound.org/people/guitar_paul1/sounds/417299/
- **Demon Growl for Halloween Spooky Creepy Scary Monster Ghoul Ghost Sounds**
  - Author: Voices_Of_Marz (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound demon_attack
  - Source: https://freesound.org/people/Voices_Of_Marz/sounds/444445/
- **DemonGrowl.wav**
  - Author: dragonboi50120 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sounds demon_hurt, demon_hurt_2
  - Source: https://freesound.org/people/dragonboi50120/sounds/640467/
- **Demonic Roar**
  - Author: Wenpire (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound demon_death
  - Source: https://freesound.org/people/Wenpire/sounds/515856/
- **Demon/Monster Awoken**
  - Author: Mr_KeybOred (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound demon_idle
  - Source: https://freesound.org/people/Mr_KeybOred/sounds/414498/
- **Dragon Roar**
  - Author: qubodup (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound dragon_attack
  - Source: https://freesound.org/people/qubodup/sounds/442964/
- **dragon roar mild 17.aiff**
  - Author: bevibeldesign (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound dragon_hurt
  - Source: https://freesound.org/people/bevibeldesign/sounds/315824/
- **dragon roar short 3.aiff**
  - Author: bevibeldesign (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound dragon_hurt_2
  - Source: https://freesound.org/people/bevibeldesign/sounds/315798/
- **Dragons Dying Breath**
  - Author: MickBoere (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound dragon_death
  - Source: https://freesound.org/people/MickBoere/sounds/276577/
- **Dino Hiss Dragon Roar**
  - Author: 999999990 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound dragon_idle
  - Source: https://freesound.org/people/999999990/sounds/320345/
- **Basic Fire Whoosh 2**
  - Author: LookIMadeAThing (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound fire_attack
  - Source: https://freesound.org/people/LookIMadeAThing/sounds/260555/
- **Fire Burst Flash**
  - Author: Za-Games (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound fire_hurt
  - Source: https://freesound.org/people/Za-Games/sounds/539972/
- **Fire Explosion**
  - Author: qubodup (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound fire_death
  - Source: https://freesound.org/people/qubodup/sounds/855898/
- **Ice Crack 1**
  - Author: j_p_higgins (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound ice_attack
  - Source: https://freesound.org/people/j_p_higgins/sounds/262635/
- **ICEBrk_Break04_InMotionAudio_FREESampleSunday**
  - Author: InMotionAudio (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound ice_hurt
  - Source: https://freesound.org/people/InMotionAudio/sounds/719973/
- **Wham n Shatter**
  - Author: eben-frostey (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound ice_death
  - Source: https://freesound.org/people/eben-frostey/sounds/608685/
- **Rocks hit.wav**
  - Author: scarbelly25 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound earth_attack
  - Source: https://freesound.org/people/scarbelly25/sounds/33940/
- **rock hit.mp3**
  - Author: Link-Boy (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound earth_hurt
  - Source: https://freesound.org/people/Link-Boy/sounds/414853/
- **PiedraDesmoronandose.wav**
  - Author: Trancox (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound earth_death
  - Source: https://freesound.org/people/Trancox/sounds/391919/
- **Tesla Tower Zap - Electric Zap Short - Game SFX**
  - Author: el_boss (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound energy_attack
  - Source: https://freesound.org/people/el_boss/sounds/853286/
- **ELECTRIC_ZAP_001.wav**
  - Author: JoelAudio (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound energy_hurt
  - Source: https://freesound.org/people/JoelAudio/sounds/136542/
- **Electrical Shock (Zap).wav**
  - Author: BigKahuna360 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound energy_death
  - Source: https://freesound.org/people/BigKahuna360/sounds/160421/
- **Voice_Male_Attack_Mono.wav**
  - Author: Nox_Sound (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sounds humanoid_attack, humanoid_attack_2, humanoid_attack_3
  - Source: https://freesound.org/people/Nox_Sound/sounds/474651/
- **Male Grunting In Pain**
  - Author: elynch0901 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound humanoid_hurt
  - Source: https://freesound.org/people/elynch0901/sounds/464486/
- **Male Death Sound**
  - Author: Blankened (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound humanoid_death
  - Source: https://freesound.org/people/Blankened/sounds/554443/
- **Voice_AdultMale_PainGrunts_09.wav**
  - Author: MrFossy (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound humanoid_hurt_2
  - Source: https://freesound.org/people/MrFossy/sounds/547209/
- **Man getting hit**
  - Author: Under7dude (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound humanoid_hurt_3
  - Source: https://freesound.org/people/Under7dude/sounds/163441/
- **Death sound (male)**
  - Author: Replix (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound humanoid_death_2
  - Source: https://freesound.org/people/Replix/sounds/173126/
- **Male_Death_04**
  - Author: Artmasterrich (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound humanoid_death_3
  - Source: https://freesound.org/people/Artmasterrich/sounds/345456/
- **impact-stone-heavy.wav**
  - Author: kasparsj (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound golem_attack
  - Source: https://freesound.org/people/kasparsj/sounds/513694/
- **Stone Impact Rubble Debris 14**
  - Author: Sheyvan (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound golem_hurt
  - Source: https://freesound.org/people/Sheyvan/sounds/569510/
- **Stone crash**
  - Author: discofield (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound golem_death
  - Source: https://freesound.org/people/discofield/sounds/711657/
- **Slime 27.wav**
  - Author: Archos (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound slime_attack
  - Source: https://freesound.org/people/Archos/sounds/433840/
- **Splat/Squish 4**
  - Author: mrickey13 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound slime_hurt
  - Source: https://freesound.org/people/mrickey13/sounds/515621/
- **Slime Death**
  - Author: qubodup (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound slime_death
  - Source: https://freesound.org/people/qubodup/sounds/751340/
- **Gelatinous Cube Approach**
  - Author: e_r_r_1012 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: monster sound slime_idle
  - Source: https://freesound.org/people/e_r_r_1012/sounds/837146/
- **FX_005_footstep_stone_l.wav**
  - Author: d00121058 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep stone_1
  - Source: https://freesound.org/people/d00121058/sounds/390764/
- **Footstep on Stone 3**
  - Author: sgossner (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep stone_2
  - Source: https://freesound.org/people/sgossner/sounds/197780/
- **Hiking Boot Footsteps on Stone**
  - Author: Fission9 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep stone_3
  - Source: https://freesound.org/people/Fission9/sounds/521590/
- **Footstep_Wood_Toe_1.wav**
  - Author: GiocoSound (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep wood_1
  - Source: https://freesound.org/people/GiocoSound/sounds/421153/
- **WoodType_1_Footstep_MensDressShoe_.wav**
  - Author: monte32 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep wood_2
  - Source: https://freesound.org/people/monte32/sounds/405115/
- **Hiking Boot Footsteps on Wooden Planks**
  - Author: Fission9 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep wood_3
  - Source: https://freesound.org/people/Fission9/sounds/521589/
- **Footstep_Grass_5.wav**
  - Author: GiocoSound (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep grass_1
  - Source: https://freesound.org/people/GiocoSound/sounds/421135/
- **Grassy Footstep 4**
  - Author: OwlStorm (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep grass_2
  - Source: https://freesound.org/people/OwlStorm/sounds/151235/
- **FX_001_footstep_grass_l.wav**
  - Author: d00121058 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep grass_3
  - Source: https://freesound.org/people/d00121058/sounds/390760/
- **dirt/gravel footstep 4**
  - Author: Yoyodaman234 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep dirt_1
  - Source: https://freesound.org/people/Yoyodaman234/sounds/223153/
- **Step On Dirt**
  - Author: LilMati (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep dirt_2
  - Source: https://freesound.org/people/LilMati/sounds/370367/
- **Footsteps_6_Dirt_shoe.wav**
  - Author: monte32 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep dirt_3
  - Source: https://freesound.org/people/monte32/sounds/353799/
- **sand_step.ogg**
  - Author: pgi (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep sand_1
  - Source: https://freesound.org/people/pgi/sounds/211457/
- **STEP SAND 02.mp3**
  - Author: wyronroberth (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep sand_2
  - Source: https://freesound.org/people/wyronroberth/sounds/516252/
- **steps in sand.wav**
  - Author: BeroundSound (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep sand_3
  - Source: https://freesound.org/people/BeroundSound/sounds/693590/
- **Footstep in the snow_02 [RAW]**
  - Author: cabled_mess (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep snow_1
  - Source: https://freesound.org/people/cabled_mess/sounds/384422/
- **Snow Step 2.wav**
  - Author: morganpurkis (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep snow_2
  - Source: https://freesound.org/people/morganpurkis/sounds/369778/
- **Steps_Fine_Snow_Or_Sand_Strong_29**
  - Author: BlondPanda (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep snow_3
  - Source: https://freesound.org/people/BlondPanda/sounds/778568/
- **Step into water puddle / wade**
  - Author: Breviceps (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep water_1
  - Source: https://freesound.org/people/Breviceps/sounds/450621/
- **Small Puddle Splash**
  - Author: Robo9418 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep water_2
  - Source: https://freesound.org/people/Robo9418/sounds/841834/
- **water step.wav**
  - Author: nathanaelj83 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep water_3
  - Source: https://freesound.org/people/nathanaelj83/sounds/145242/
- **Footsteps_Mud_Single_03.wav**
  - Author: BenDrain (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep mud_1
  - Source: https://freesound.org/people/BenDrain/sounds/488082/
- **Footsteps_Mud_Single_01.wav**
  - Author: BenDrain (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep mud_2
  - Source: https://freesound.org/people/BenDrain/sounds/488077/
- **Footsteps_Mud_02.wav**
  - Author: BenDrain (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep mud_3
  - Source: https://freesound.org/people/BenDrain/sounds/488069/
- **footstep_metal.ogg**
  - Author: raceynovel (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep metal_1
  - Source: https://freesound.org/people/raceynovel/sounds/398554/
- **MetalStep_base.mp3**
  - Author: SergioMoreta (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep metal_2
  - Source: https://freesound.org/people/SergioMoreta/sounds/626182/
- **metal footstep**
  - Author: atleastrelatively (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep metal_3
  - Source: https://freesound.org/people/atleastrelatively/sounds/816413/
- **FX_007_footstep_tile_l.wav**
  - Author: d00121058 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep marble_1
  - Source: https://freesound.org/people/d00121058/sounds/390762/
- **Hard Female Footstep (2)**
  - Author: OwlStorm (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep marble_2
  - Source: https://freesound.org/people/OwlStorm/sounds/151238/
- **Footsteps On Tile**
  - Author: IENBA (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep marble_3
  - Source: https://freesound.org/people/IENBA/sounds/834027/
- **FootstepsCarpet.wav**
  - Author: MindlessTrails (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep cloud_1
  - Source: https://freesound.org/people/MindlessTrails/sounds/509534/
- **Footsteps on carpet.wav**
  - Author: theshuggie (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep cloud_2
  - Source: https://freesound.org/people/theshuggie/sounds/371017/
- **Footsteps on carpet 2.wav**
  - Author: theshuggie (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep cloud_3
  - Source: https://freesound.org/people/theshuggie/sounds/371018/
- **Right Gravel Footstep 5**
  - Author: Ali_6868 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep lavarock_1
  - Source: https://freesound.org/people/Ali_6868/sounds/384880/
- **Hiking Boot Footsteps on Gravel**
  - Author: Fission9 (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep lavarock_2
  - Source: https://freesound.org/people/Fission9/sounds/521588/
- **Footsteps Gravel 3.wav**
  - Author: HenKonen (Freesound)
  - Licence: Creative Commons Zero 1.0 (CC0)
  - Used for: footstep lavarock_3
  - Source: https://freesound.org/people/HenKonen/sounds/682131/

## Engine and libraries {pt-BR: Motor e bibliotecas}

- **Server engine (TFS 1.4.2 fork)**
  - Author: The Forgotten Server contributors
  - Licence: GPL-2.0, the base tree's LICENSE file
- **Client engine (OTClient family)**
  - Author: the OTClient contributors
  - Licence: open source, the base tree's LICENSE file ships with the client
- **Unity**
  - Author: Unity Technologies
  - Licence: Unity Software Additional Terms (Personal or Pro licence of the builder)
  - Used for: the engine of the Unity prototype client (unity/), built only on request, not shipped to players
  - Source: https://unity.com
  - Soon: the Unity client comes later (O833); not shown in the game or on the website yet
- **xBRZ 1.8**
  - Author: Zenju
  - Licence: GPL-3.0
  - Used for: HD sprite upscaling in the client
  - Source: https://sourceforge.net/projects/xbrz/
- **eframe and egui**
  - Author: Emil Ernerfeldt, Rerun and the egui contributors
  - Licence: MIT or Apache-2.0
  - Used for: the window of the desktop admin app and of the game launcher (with their dependencies, each under its own permissive licence in the crate's metadata)
  - Source: https://github.com/emilk/egui
- **serde_json**
  - Author: David Tolnay and the serde contributors
  - Licence: MIT or Apache-2.0
  - Used for: JSON in the desktop admin app and the game launcher
  - Source: https://github.com/serde-rs/json
- **sha2 (RustCrypto)**
  - Author: RustCrypto developers
  - Licence: MIT or Apache-2.0
  - Used for: the SHA-256 check of the desktop admin app's updates and of every file the game launcher downloads
  - Source: https://github.com/RustCrypto/hashes
- **ed25519-compact**
  - Author: Frank Denis
  - Licence: MIT
  - Used for: checking the Ed25519 signature of the update manifest in the game launcher and of the releases of the desktop admin app
  - Source: https://github.com/jedisct1/rust-ed25519-compact
- **winreg (winreg-rs)**
  - Author: Igor Shaula
  - Licence: MIT
  - Used for: the per-user install and uninstall entries of the game launcher (Windows only)
  - Source: https://github.com/gentoo90/winreg-rs
- **mslnk**
  - Author: Max Henkel and the mslnk contributors
  - Licence: MIT
  - Used for: the desktop and Start menu shortcuts of the game launcher's setup (Windows only)
  - Source: https://github.com/EvilJackoLo/mslnk
- **rfd (Rusty File Dialogs)**
  - Author: Poly and the rfd contributors
  - Licence: MIT
  - Used for: the folder dialog and the uninstall question of the game launcher (Windows only)
  - Source: https://github.com/PolyMeilex/rfd
- **getrandom**
  - Author: The Rand Project Developers
  - Licence: MIT or Apache-2.0
  - Used for: the random part of the game launcher's start tickets
  - Source: https://github.com/rust-random/getrandom
- **fs2**
  - Author: Dan Burkert
  - Licence: MIT or Apache-2.0
  - Used for: the free disk space check of the game launcher before it downloads
  - Source: https://github.com/danburkert/fs2-rs
- **image (image-rs)**
  - Author: The image-rs developers
  - Licence: MIT or Apache-2.0
  - Used for: decoding the PNG and JPEG pictures of the game launcher (its embedded art and the news pictures; PNG and JPEG decoders only, with their dependencies)
  - Source: https://github.com/image-rs/image
- **RmlUi**
  - Author: Peter Curry, Michael R. P. Ragazzon and the RmlUi contributors
  - Licence: MIT
  - Used for: the RmlUi spike (HTML and RCSS test window of the client, only in builds made with CHAOS_RMLUI=ON)
  - Source: https://github.com/mikke89/RmlUi
- **FreeType**
  - Author: David Turner, Robert Wilhelm, Werner Lemberg and the FreeType Project
  - Licence: FreeType Licence (BSD style, or GPL-2.0)
  - Used for: drawing the TrueType fonts of RmlUi in the RmlUi spike
  - Source: https://freetype.org/
- **Libraries of the Android client (vcpkg ports)**
  - Author: Boost authors; the OpenSSL Project; Mike Pall (LuaJIT); Ryan C. Gordon (PhysicsFS); Dieter Baron and Thomas Klausner (libzip); Chris Robinson (OpenAL Soft); Xiph.Org (libogg, libvorbis); Jean-loup Gailly and Mark Adler (zlib); Julian Seward (bzip2)
  - Licence: Boost Software Licence 1.0 (Boost, headers only); Apache-2.0 (OpenSSL 3); MIT (LuaJIT); zlib licence (PhysicsFS, zlib); BSD-3-Clause (libzip, libogg, libvorbis); LGPL-2.0-or-later (OpenAL Soft); bzip2 licence (BSD style)
  - Used for: the engine library of the Android client, built from source with the Android NDK (client/android/vcpkg/vcpkg.json pins the versions)
  - Source: https://github.com/microsoft/vcpkg
  - Soon: the Android client comes later (O833); not shown in the game or on the website yet
- **Android NDK and LLVM libc++**
  - Author: Google and the LLVM Project
  - Licence: Apache-2.0 with LLVM exceptions
  - Used for: compiling the Android client; the C++ runtime is linked into its engine library
  - Source: https://developer.android.com/ndk
  - Soon: the Android client comes later (O833); not shown in the game or on the website yet
- **Luminati engine**
  - Author: the Luminati engine authors
  - Licence: MIT (Copyright (c) 2026 Luminati)
  - Used for: the recipe of the Unity front-art test scene (blocky diorama with 16 texels per unit, front-facing sprites, sun-facing shadow proxies, bent-normal sprite light, tilt-shift depth of field): the ideas only, ported to C# with our own code and textures
  - Soon: the Unity client comes later (O833); not shown in the game or on the website yet
- **pixelfx**
  - Author: Patch, Hugo Duprez (parts adapt Sprite Fusion's open-source fire effects, MIT, Hugo Duprez, and the act code of rehan-remade's hollow-crown, MIT)
  - Licence: MIT (Copyright (c) 2026 Patch, Copyright (c) 2026 Hugo Duprez); its gallery fonts are not MIT and are not used
  - Used for: five animated fire props, rendered once from its code at commit 5294518 and fitted to our 32 px grid and theme palettes: the temple torch, a brazier, a campfire, a candle and a cold spirit flame (client/tools/sprites/gen_decor_flames.py, O623); the strips are our derivative, no pixelfx code ships in the game
  - Source: https://github.com/patch-gg/pixelfx
- **json.lua**
  - Author: rxi
  - Licence: MIT
  - Used for: JSON in the server scripts
- **ZnoteX**
  - Author: Open Games Community
  - Licence: open source; its own credits page is on the website (credits.php)
  - Used for: the account website
  - Source: https://github.com/Open-Games-Community/ZnoteX
- **Znote AAC**
  - Author: Znote and contributors
  - Licence: open source
  - Used for: the base of ZnoteX
  - Source: https://github.com/Znote/ZnoteAAC
- **Void layout**
  - Author: Alex (opengamescommunity.com)
  - Used for: the website layout, re-coloured for Cinders of Chaos
- **Leaflet**
  - Author: Volodymyr Agafonkin and the Leaflet contributors
  - Licence: BSD-2-Clause
  - Used for: the staff's live map of our test bots on the website (version 1.9.4 from cdnjs, pinned with its integrity hash; players never see it, O727)
  - Source: https://leafletjs.com and https://github.com/Leaflet/Leaflet
- **PHPMailer**
  - Author: the PHPMailer contributors
  - Licence: LGPL-2.1
  - Used for: website mail
  - Source: https://github.com/PHPMailer/PHPMailer
- **JSch (mwiede fork)**
  - Author: Michael Wiedenbauer and the JSch contributors
  - Licence: BSD-3-Clause style
  - Used for: the ssh connection of the Cinders Admin phone app
  - Source: https://github.com/mwiede/jsch
- **Material Components for Android**
  - Author: Google and the Material Components contributors
  - Licence: Apache-2.0
  - Used for: the screens of the Cinders Admin phone app (cards, buttons, navigation, dialogs)
  - Source: https://github.com/material-components/material-components-android
- **AndroidX libraries and the Kotlin standard library**
  - Author: the Android Open Source Project; JetBrains and the Kotlin contributors
  - Licence: Apache-2.0
  - Used for: AppCompat, SwipeRefreshLayout and the other support libraries the Cinders Admin phone app ships with
  - Source: https://developer.android.com/jetpack/androidx and https://github.com/JetBrains/kotlin
- **Anthropic Python SDK and the Claude API**
  - Author: Anthropic
  - Licence: MIT (the SDK); the API is a paid service under Anthropic's terms
  - Used for: Ember, the Help channel assistant, and the Discord bot for bug reports and patch notes (both installed on the server by the owner, not shipped in the packages); the optional AI helpers of the map editor (O960), called over HTTPS only with the key and model name a user types in, off by default
  - Source: https://github.com/anthropics/anthropic-sdk-python
- **discord.py, aiohttp, tzdata and Pillow (Python packages)**
  - Author: Rapptz and the discord.py contributors; the aiohttp contributors; the tzdata maintainers; Jeffrey A. Clark and the Pillow contributors
  - Licence: MIT (discord.py); Apache-2.0 (aiohttp, tzdata); MIT-CMU (Pillow); their other pinned dependencies in server/deploy/discord_bot/requirements.txt each under a permissive licence
  - Used for: the Discord bot for bug reports and patch notes, Pillow for the launcher picture of a patch (installed on the server by the owner, not shipped in the packages)
  - Source: https://github.com/Rapptz/discord.py and https://github.com/python-pillow/Pillow

- **serde_json, serde_core, itoa, memchr, zmij (Rust crates) and the Rust standard library**
  - Author: David Tolnay, Erick Tryzelaar and the serde contributors; Andrew Gallant; the Rust Project contributors
  - Licence: MIT or Apache-2.0 (memchr: Unlicense or MIT; zmij: MIT)
  - Used for: the Rust login-screen services (server/services/clientservices-rs), built on the server by the owner when switched on, not shipped in the packages
  - Source: https://github.com/serde-rs/json and https://github.com/BurntSushi/memchr and https://www.rust-lang.org/

- **cargo-fuzz and libfuzzer-sys (Rust crates) with LLVM libFuzzer**
  - Author: the Rust Fuzzing Authority and the cargo-fuzz contributors; the LLVM Project contributors
  - Licence: MIT or Apache-2.0 (cargo-fuzz, libfuzzer-sys); Apache-2.0 with LLVM exceptions (libFuzzer)
  - Used for: fuzzing the Rust login-screen services (server/services/clientservices-rs/fuzz), a developer tool run by hand on nightly Rust, not built in CI, not shipped in the packages
  - Source: https://github.com/rust-fuzz/cargo-fuzz and https://github.com/rust-fuzz/libfuzzer

- **Helper module**
  - Author: R!ck, ZLukSrT#8740, Christianlb, worthdavi
  - Licence: unknown; the owner supplied the file, no licence text came with it
  - Used for: the helper window, healing and potion rows, spell rotation slots and presets (adapted to this game)

## Tools {pt-BR: Ferramentas}

- **PixelLab**
  - Licence: paid subscription
  - Used for: painting the themed item sets, the three looks of the Cursed Chest and its one-tile look, the twelve Everfull potion flasks, the Ember pickup portal, the health and mana globe pickups, the thirteen Monk fist weapon looks (six claws, four uniques, three new weapons), the 34 weapons above level 800 (bows, crossbows, wands, rods and three two-handed melee weapons), the 65 pieces of the five relic sets (a helmet, chest armour, legs, boots, shield, spellbook, sword, axe, hammer, bow, wand or rod, ring and amulet each), nine ring and amulet looks of the jewelry loot bases, the Reward Chest, the hundred support rune stones (also the support icons) and the icons of the 21 line quest spells (also their seven buff bar icons), the 72 repainted class spell icons (the Necromancer line, the other lines' kits, the snares, Town Portal and the four vigils) and the redrawn icons of the Loot Bag, Orbs Pouch and Everfull Ration, the 35 socket gem looks (seven gems in five qualities), the 18 crafting bench orb looks, the three HD monster pictures of the HD sprite overlay (Ghoul, Skeleton and Troll, 4 directions and a walk cycle each, from text prompts of our own), the twelve fun costumes of pair 72 (characters and objects, 4 directions each, from text prompts of our own; the hops and breaths of the objects are moved by script, O578), ten wings looks painted from text prompts of our own and our own code-drawn pictures (cleaned, fitted and moved by script, O594), the side views of those ten wings (one wing a row from text prompts of our own, placed, turned and flapped by script, O724), the 24 original monsters of pair 74 (characters and objects, 4 directions, an idle and a walk each, from text prompts of our own; placed and cut by script, O640), the nine man-shaped hunt monsters of pair 81 (standing pictures of 4 directions with adult proportions, from text prompts of our own; placed by script, O726), the ten hunt monsters above level 2000 of pair 84 (4 directions, a walk each, from text prompts of our own; placed by script, O763), the seven act bosses of the campaign of pair 120 (4x4, 4 directions, a walk each, from text prompts of our own; placed by script, O966)
- **AutoSprite**
  - Licence: paid account
  - Used for: drawing and animating the boss Vharzul the Verdant Eye and the Ashbound Thrall and Slagback Hound of the Embergut Rift
- **Google Gemini image model**
  - Licence: the owner's account, under Google's terms for generated content
  - Used for: redrawing two of our own monsters (the Ice Lich and the Plague Warbringer) as the hunt monsters Crimson Lich and Stormguard of pair 118 (4 directions, an idle and a walk each, from our pictures and text prompts of our own; cleaned and darkened by script, O948), and our two code-drawn chests as the gilded quest chest and the rune-bound event chest of pair 122 (from our pictures and text prompts of our own; cut and cleaned by script, O1032), and the opening lid of the owner's five elemental chests (three open frames each from the owner's closed pictures and text prompts of our own; cut and aligned by script, art_import/elemental_chests)
- **Dewral Map Editor**
  - Author: Dewral and the Dewral Map Editor contributors; parts derived from Tibia ImGui Map Editor (its contributors); built-in brush, tileset, item and creature lists derived from OTAcademy/RME
  - Licence: GNU Affero General Public License v3.0 (LICENSE and NOTICE next to the program). Shipped in the Windows package (mapeditor) as our modified build, named Cinders Map Editor: in English, with our speed patches and a self-updater that installs our releases (mapeditor/patches), with the patched source zip of the same build (our patches inside); its About window names this editor, its authors and licence and says that we modified it. Without a build of ours the package ships their release with its source zip and leaves out its self-updater; the package replaces its 10.98 creatures.xml and items.xml with the game's (mapeditor/CHANGES.txt). It brings Qt 6 (LGPL-3.0) and a public-domain part of the LZMA SDK; from patch 0012 (O789) also the JPEG and WebP image plugins of Qt with libjpeg-turbo (IJG and BSD-3-Clause licences) and libwebp (BSD-3-Clause), for the minimap export
  - Source: https://github.com/dewral/DewralMapEditor
  - Used for: editing the game map; its Lua scripts run our area generator and paint our area plans (mapeditor/cinders)
- **Python (Windows embeddable package)**
  - Author: the Python Software Foundation
  - Licence: Python Software Foundation License Version 2 (LICENSE.txt inside mapeditor\worldgen\python)
  - Used for: running our world generator from the map editor's File > New world (O856); version 3.12.10, shipped in the Windows package (mapeditor\worldgen\python), its download checked by sha256 (mapeditor/tools/pack_worldgen.py)
  - Source: https://www.python.org/
- **NumPy**
  - Author: the NumPy Developers
  - Licence: BSD-3-Clause (the licence files inside mapeditor\worldgen\python\Lib\site-packages\numpy-2.2.6.dist-info), with the bundled OpenBLAS (BSD-3-Clause) and its runtime libraries
  - Used for: the map checks the world generator runs after a new world (O856); version 2.2.6, shipped in the Windows package next to the map editor
  - Source: https://numpy.org/
- **LuaJIT (standalone program)**
  - Author: Mike Pall
  - Licence: MIT
  - Used for: the area planner that the world generator runs for every hunt, city and sewer (O856); luajit.exe built from commit 96f7b29 of the v2.1 branch, shipped in the Windows package (mapeditor\worldgen\luajit)
  - Source: https://luajit.org/
- **Dotsmith**
  - Author: Michael Araque
  - Licence: MIT (Copyright (c) 2026 Michael Araque); the notice is kept in the header of each adapted tool
  - Used for: the ideas and parts of the logic of our sprite forge tools, rewritten in Python at commit 4e33791: the picture to pixel grid clean-up, the layered idle loops of items and decor, the pack and wall set cut, the walk sheet layout and derived directions (client/tools/sprites/pixel_grid.py, idle_loop.py, sheet_cut.py, walk_sheet.py, O781, docs/SPRITE_FORGE.md); no Dotsmith code or model ships in the game
  - Source: https://github.com/michyaraque/dotsmith
- **cloudflared**
  - Author: Cloudflare, Inc.
  - Licence: Apache-2.0
  - Used for: the Cloudflare tunnel of the game (O826): installed on the server from Cloudflare's package repository by chaos-ctl.sh cf-tunnel-setup; not shipped in the game packages and not kept in this repository
  - Source: https://github.com/cloudflare/cloudflared

<!-- credits:end -->

## Internal: licence tracing (not shown)

Sources the art tools record in their `*sources.csv` files. `check_credits.py` checks each one is named in this file.

- **donor B library**, **donor D library**, **donor F library**, **donor G library**, **donor H library**,
  **donor I library**, **donor J library**, **third donor sprite set**: older sprite libraries of monster, class and
  mount looks. Per look tracing: `client/tools/sprites/monster_looks/sources.csv`,
  `client/tools/outfit_art/class_looks_sources.csv`. Their authors and licences are not recorded yet, so they are
  not shown in the game or on the website.
- **decoration source B**: a donor sprite pair, the source of the 352 ice, swamp, lava and cave decoration items of pair 48
  (`client/tools/sprites/decor48_selection.csv`, client/MANIFEST.md "Decoration of the ice, swamp, lava and cave biomes (pair 48)").
  Its author and licence are not recorded; the owner approved using it (2026-10-26). It is not shown in the game or on the
  website, and its sprites ship only inside the pair.
- **footprint source**: the client of another game server, downloaded by the owner (2026-11-18, O649), the source of the 20 footprint
  effects 5334-5353 of pair 75 (`client/tools/sprites/art_import/footprint_fx.csv`, client/MANIFEST.md "Pair 75, footprints
  (O649)"). The files are read by local script only, never viewed, never sent to a web or AI service, never committed; the table
  names the source by 12 hex of the digest of its dat file. Its author and licence are not recorded; the owner approved using it
  (2026-11-18, "pode importar todos assim mesmo"). It is not shown in the game or on the website, and its sprites ship only inside the pair.
- **decoration source C**: purchased and owner-supplied prop sheets of a haunted-village art set, the source of the cursed props of
  pair 49 (tombstones, coffins, scarecrows, cauldrons, lanterns, altars and tables) and, recoloured to marble and gold, of the
  celestial statues, stelae, lamps and sarcophagi (`client/tools/sprites/art_import/decor49_sources.csv`, client/MANIFEST.md
  "Decoration of the celestial and cursed biomes (pair 49)"). Recolouring and use in games are allowed; the raw files are not
  shared and never used as AI training data or a style reference. Not shown in the game or on the website; its sprites ship only
  inside the pair.
- **decoration source D**: an item set of 32 px ore, bone and brazier art, the source of the crystal clusters, bone piles and the
  golden brazier of pair 49. Its author and licence are not recorded; the owner approved using it (2026-10-26). Not shown in the
  game or on the website; its sprites ship only inside the pair.
- **decoration source E**: a graveyard builder kit, the source of the dead trees of pair 49 (one tree sheet, read at native size).
  Purchased; use in games incl. commercial and modified is allowed, the raw files are not shared. Not shown in the game or on the
  website; its sprites ship only inside the pair.
- **pair 50 source G**: a purchased sprite set (ground, walls, stairs, decoration, monsters and effects), the source of part of
  pair 50 (`client/tools/sprites/pair50_G_selection.csv`, client/MANIFEST.md "pair 50"). Purchased; the owner approved using it
  (2026-10-27). The raw files are not shared. Not shown in the game or on the website; its sprites ship only inside the pair.
- **pair 50 source F**: a second purchased sprite set (ground, walls, stairs, decoration, monsters and effects), the other source
  of pair 50 (`client/tools/sprites/pair50_F_selection.csv`). Purchased; the owner approved using it (2026-10-27). The raw files are
  not shared. Not shown in the game or on the website; its sprites ship only inside the pair.
- **set29 status**, **set29 projectile**, **set29 firework**, **set29 blood**, **set29 explosion**: the internal
  labels of the five MutterPixel Studio packs above, in the order of its Source line (status effects, projectiles,
  fireworks, blood, explosions). `client/tools/sprites/art_import/pack29_vfx_sources.csv` names each pick's pack by
  its label, so the pack names stay in this file (tools/ci/check_names.py).
- **set30 mutter**: the MutterPixel Studio pixel art packs above (tiles, builder kits, buildings, decoration, monsters,
  NPCs, portals, magic effects; the pack titles are the Source line of that entry).
- **set30 pocket**: the Pocket Cozy Pixels packs above (Cozy Farmhouse Bathroom, Boats & Docks Pack, Forest Bushes &
  Berry Shrubs, Fishing Village Pack, Forest Builder Packs, Forgotten Forest Ruins, Cozy World Animated Sewer Builder Kit).
- **set30 monsters**: the three WsT monster packs (75 creatures).
- **set30 potions**: the freely shared potion-throwing pack.
  `client/tools/sprites/art_import/pack30_*_sources.csv` name each pick's pack by these four labels; the vendor and
  pack names stay in this file (tools/ci/check_names.py).
- **set36 spellcraft**, **set36 beams**: the Pixel Spellcraft VFX pack and the MutterPixel Studio animated VFX
  (loot beams) above. `client/tools/sprites/art_import/pack36_fx_sources.csv` names those picks by these labels, so
  the pack names stay in this file (tools/ci/check_names.py).
- **set33 wings**, **set33 heads**, **set33 capes**, **set33 kit**: the four WsT packs of 2026-10-21 above, in this
  order: WsT Wings Pack, WsT Head Accessories Pack, WsT Capes & Cloaks Pack, WsT Hollow Harvest Kit (planned pair 33,
  `client/tools/sprites/gen_pack33.py`). Import-only: no machine-learning use, no style reference, never shared.
- **set37 outfits**: the owner-supplied outfits above (pair 37, `client/tools/sprites/gen_pack37_looks.py`): object
  builder .obd files on the owner's Drive (folders "random" and "obd+"), supplied by the owner, source pack unnamed.
  `client/tools/sprites/art_import/pack37_looks_sources.csv` names each look's file and md5. Import-only: the sheets
  are never committed; the art ships only inside the pair (and the website's outfit images, tier donor).
- **set35 icons**: the free Raven Fantasy Icons set above (its 32 x 32 full sheet). Pair 35 ring and necklace looks,
  `client/tools/sprites/gen_jewelry_art.py`; `art_import/jewelry_sources.csv` names each pick by this label.
- **sfx impact**, **sfx rpg**, **sfx interface**, **sfx scifi**, **freesound**: the internal labels of the four sound packs above
  (Impact Sounds, RPG Audio, Interface Sounds, Sci-fi Sounds), and of the Freesound recordings among them (O1036, the source column is
  the Freesound sound id). `client/tools/sfx_sources.csv` names each sound's pack by
  these labels and records the pick, the cut, the level and the sha256 of the file in
  `client/overlay/modules/game_chaossound/sounds/` (`client/tools/gen_sfx.py --check`).
