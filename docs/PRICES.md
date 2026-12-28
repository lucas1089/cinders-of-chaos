# Price sheet

Decided 2026-10-14 by the developers (owner delegated: "Decida tudo sobre o item 6"). Every number lives in a config
file; this page is the sheet and the reasons. Change a price in its config, then the places listed under "Where prices
show".

## Rules behind every price

**Free to play (O868, owner 2026-12-05: "o jogo é gratuito").** Only customization and quality of life are paid.
Nothing sold makes a character stronger or faster to level.

- **Sold:** cosmetics (outfits, mounts, wings, auras, shaders, effects, frames, pets that only heal or carry gold home),
  stash and inventory space (expansions, tabs, pouches, the Loot Bag), slots (characters, builds, loadouts), services
  (name, sex and vocation change, skull remover, passive reset, blessings), comfort subscriptions (Premium and the Chaos
  Pact, comfort only), the season pass and its cosmetics, and supplies at about their gold value.
- **Never sold:** experience (no potion, no world buff, no subscription bonus), drop rate or gold find, gear power, items
  that roll or change stats (no orb, whetstone or gem), and characters (the Character Bazaar is closed).
- **What O868 changed:** the Double Experience Potion, the four world buffs, the Whetstone, the Orb of Excision and the
  Orb of Binding left the store (they still drop, and owned copies stay); the Chaos Pact's +10% experience and Premium's
  x1.5 experience on green stamina are gone (install step `premiumxp`); pets lost Gold Sniffer and Treasure Sense; the
  market trades in gold only (coin offers and orders were returned); the free stash tab grew from 30 to 75 entries and
  the full loot filter rule set no longer needs Premium; Rarity Autoloot was retired and refunded (the loot filter rows
  replace it, O869) and the Auto Seller fell to 200; the first donation doubling and the Starter Coins bonus are once
  per payer, not per account.
- `cd server && luajit tools/store_model.lua --check` holds it: no offer, bundle part or pack part sells an item of
  `store_balance_config.lua` `boosts.forbiddenItems` or any crafting orb, no world buff service, the Pact's `expBonus` is
  0, no pet species or ability gives gold or item find, and the free stash tab is at least 75.
- **Bought and earned coins (O919).** Coins from a donation never expire. Coins earned in the game carry 25%, at
  most 500, into the next season (season_config.lua `carry`); the coins the season pass track pays back never shrink
  (owner 2026-12-08); server/README.md "Bought and earned coins across seasons (O919)".
- **One coin is about R$ 0,10.** Brazilian players read store prices as "10 coins per real". A 250-coin cosmetic is
  about R$ 25, a 500-coin item about R$ 50.
- **Pix first.** Most players pay by Pix (lower fees than PayPal). The USD price ends in .98, so `usdCents x brlPerUsd`
  (5) gives round Pix prices (R$ 9,90, 24,90, ...). At the 2026 exchange rate (above 5 per dollar) Pix is the cheaper
  way, which is what we want for the home audience.
- **Small top pack.** The Vault is R$ 499,90, about half the old placeholder (R$ 899,95). A big spender buys twice;
  nobody is pushed to a R$ 900 tier on a new server.

## Coin packs (`server/data/scripts/chaos/shop_coins_config.lua`)

| Pack | Key | Coins | Bonus | Total | Pix | PayPal | Coins per R$ |
|---|---|---|---|---|---|---|---|
| Handful of Coins | coins100 | 100 | 0% | 100 | R$ 9,90 | US$ 1.98 | 10.1 |
| Pouch of Coins | coins250 | 250 | 0% | 250 | R$ 24,90 | US$ 4.98 | 10.0 |
| Sack of Coins | coins500 | 500 | 5% | 525 | R$ 49,90 | US$ 9.98 | 10.5 |
| Chest of Coins | coins1000 | 1000 | 10% | 1100 | R$ 99,90 | US$ 19.98 | 11.0 |
| Hoard of Coins | coins2500 | 2500 | 15% | 2875 | R$ 249,90 | US$ 49.98 | 11.5 |
| Vault of Coins | coins5000 | 5000 | 20% | 6000 | R$ 499,90 | US$ 99.98 | 12.0 |
| Starter Coins (once) | starter | 250 + 250 | | 500 | R$ 14,90 | US$ 2.98 | 33.6 |

- First donation (owner, 2026-10-13): double coins, at most +1000. With the new ladder the Chest is the
  biggest pack that doubles in full (1000 + 100 + 1000 = 2100 for R$ 99,90). Since O868 it is once per payer: the
  donation service writes a salted hash of the payer (document, payer id or e-mail) into `chaos_pay_payers`, and the
  game gives no second doubling and no second Starter bonus to the same payer on another account (that account gets the
  base coins). Without that table (creator codes not installed) the rule is per account as before.
- Bonus ladder 0 / 0 / 5 / 10 / 15 / 20%: small steps. Big bonuses make the small packs feel like a bad deal.

## Store prices in coins (`shop_config.lua` and the configs it reads)

| Category | Offer | Coins | About | Changed |
|---|---|---|---|---|
| Cosmetics | name plate frames 200 (was 300, O140), loot beams, chat colours, kill effects, footprints | 150-250 | R$ 15-25 | frames changed |
| Cosmetics | wings, auras, stock shaders, Chaos shaders, outlines, spell skins | 120-350 | R$ 12-35 | kept |
| Cosmetics | O563 (placeholder, owner to confirm): four dissolve kill effects (Windswept, Unravelling, Ashfall, Frostmelt) 200 like every kill effect (the owner may price each one since O1160), 14 new spell skins 250 like the 12 first; three more dissolves and the three replaced ones are achievements, the Pact and the honor vendor, never sold | 200-250 | R$ 20-25 | new |
| Cosmetics | pair 33 (switch on since 2026-10-21, `chaos_pack33.lua` `PAIR33 = true`): wings 250 / 300, head accessories 150 / 200, capes 200 / 250 (by size; server/README.md "Pair 33 cosmetics") | 150-300 | R$ 15-30 | new, placeholder |
| Cosmetics | O581 phase 2 (placeholder, owner to confirm; on from `chaosClientPair` 78, pair 78 on windows-assets 8433cf2c): the six code-drawn wings (Ember Pinions, Ossuary Wings, Void Orbit, Bladefan, Rimeshard, Grave Lanterns), 3 x 3 and drawn in two layers, 300 each like the larger pair 33 wings (`chaos_drawn_wings.lua` `COST`; server/README.md "Drawn wings (O581 phase 2)") | 300 | R$ 30 | new, placeholder |
| Cosmetics | O927 (placeholder, owner to confirm): the eight orbiting auras (Ember Ring, Circling Skulls, Wisp Dance, Blade Ring, Rune Circle, Frost Shards, Venom Drops, Gilded Motes), 300 each like the drawn wings: the cosmetics with the most motion; no power (server/README.md "Orbiting auras (O927)") | 300 | R$ 30 | new, placeholder |
| Cosmetics | O927 second set (placeholder, owner to confirm): twelve particle auras, ids 918-929. Nine at 300 like the first eight (Neon Storm, Seraph Halo, Aurora Helix, Breathing Moons, Candy Swarm, Twin Spirits, Ashen Rite Runes, Toxic Bubbles, Gold Fountain); the three with the most particles a premium tier at 450, half again (Prism Rings, Bluefire Comet, Galaxy Spiral; `premium = true`, the test holds the band only since O1160). Inside the cosmetic band 80-800 of `store_balance_config.lua`; no power | 300-450 | R$ 30-45 | new, placeholder |
| Cosmetics | O747 (placeholder, owner to confirm; on from `chaosClientPair` 83, pair 83 on windows-assets 4be8c608): Plasma Fly Wings, the one purchased wing with no drawn look, like the drawn wings (`chaos_wst_wear_ids.lua`); the 66 head pieces and 78 capes of the new layer take the price of their pair 33 twin aura (heads 150 / 200, capes 200 / 250), the rest heads 150, capes 200 (server/README.md "Purchased head pieces and capes (O747)") | 150-300 | R$ 15-30 | new, placeholder |
| Cosmetics | outfits with addons, mounts (generated by tier) | 150-750 | R$ 15-75 | kept |
| Cosmetics | level-up effects (150-250), rare-loot effects (150-250), five of each (O318; the victory emotes were removed 2026-11-14, O564, and paid back) | 150-250 | R$ 15-25 | new |
| Cosmetics | bundles 20%, regalia 25% off; "This week" 10% off | | | kept |
| Convenience | Loot Bag (per character) | 250 | R$ 25 | was 350; holds the loot when the backpack is full (500 slots, no weight; O868 wording, O869) |
| Convenience | Auto Seller (per character; also lent by the Pact) | 200 | R$ 20 | was 500, then 400; O868: selling on a kill is free through the loot filter's "sell" route (O869), so it only sells the Loot Bag on a timer by tiers |
| Convenience | Rarity Autoloot | - | - | retired in O868 (the loot filter rows replace it, O869); every character that bought it got its price back in coins once, at its next login (`shop_config.lua` `retiredUnlocks`) |
| Convenience | Orbs Pouch / Rift Key Pouch / Gem Pouch (per character) | 200 / 150 / 150 | R$ 20 / 15 / 15 | was 300 / 250 for the first two; 100 slots each since 2026-10-28, the Gem Pouch (gems only, so they stay apart from orbs) is new, priced like the Rift Key Pouch |
| Convenience | Rune Bag (per character) | 150 | R$ 15 | new (O502, owner 2026-11-11, "Make a rune bag too, please. To be sold in the store."): 200 slots, support runes and magic runes. 150 is the Gem Pouch's price, the model has no reason for another; **the owner sets the final price** (the others: Loot Bag 250, Orbs Pouch 200, Rift Key Pouch 150, Gem Pouch 150) |
| Convenience | Everfull Ration (per character) | 100 | R$ 10 | was 150 |
| Convenience | Auto Identify (per character, O1204; the Infinite Scroll of Identify before) | 200 | R$ 20 | new; the scroll costs 50 gold at Veyra, one an item |
| Convenience | the same offers for another character of the account that already has one of them (Loot Bag, Auto Seller, the four other pouches, the Ration, the ten Everfull tiers) | half | | new (O317), see "Pacto Completo, Pact Marks and the store review (O317)" |
| Convenience | Everfull potion tiers (per character, once per tier): spirit tier 1 20, great health / mana / spirit 30, ultimate health / mana / spirit 50, supreme health / mana / spirit 70 | 20 / 30 / 50 / 70 | R$ 2 / 3 / 5 / 7 | new (O245), spirit tier 1 and the supreme mana and spirit added in O247. The same swap Veyra the Apothecary does for 40 stock potions of the tier (4,800-20,000 gold at her prices) and the previous flask; a whole line costs 150 coins |
| Convenience | Stash Slot Expansion 50 (+25 slots), 4 for 180, stash tabs 100-200, character slot 250, build slot 100 | | | O316: the depot tabs (150, 4 for 500) and the Extra Stash Tab (150) left the store, see "Stash room (O316)" |
| VIP | Chaos Pact, 30 days | 299 | R$ 29,90 | was 300 (O317); comfort only since O868 (no +10% experience) |
| VIP | Pacto Completo: the Pact and Premium together, 30 / 90 / 180 days | 499 / 1350 / 2500 | R$ 49,90 / 135 / 250 | new (O317) |
| Premium | 30 / 90 / 180 days | 299 / 800 / 1500 | R$ 29,90 / 80 / 150 | was 250 / 650 / 1200 (O317); comfort only since O868 (no x1.5 experience on green stamina) |
| Boosts | All Blessings by level: 60 up to level 200, 100 up to 500, 150 above | 60 / 100 / 150 | R$ 6 / 10 / 15 | was 60 for everybody (O317); the Stamina Refill (40) and the Stamina Extension (8) were removed 2026-10-15 (pay to farm; low stamina now halves the loot instead of zeroing it) |
| Boosts | Double Experience Potion, World Experience / Loot / Training / Hunt | - | - | not sold since O868 (free to play); the potion and the buffs still come from drops, prizes and events |
| Crafting | Whetstone, Orb of Excision, Orb of Binding | - | - | not sold since O868 (they change gear power or stats); they drop as before |
| Supplies | potion packs: 100 for 15-42, 250 and 500 at 5% and 10% off; Ultimate Health 27, Ultimate Mana and Spirit 33, Supreme Health 42 a 100 | | | O317: the four ultimate and supreme packs +32 to 40%; bigger packs and two potions added 2026-10-23 |
| Supplies | single potions at Veyra the Apothecary (hub): health 20-500, mana 50-350, spirit 190-350 gold, by tier; runes of the packs at the rune supply price; rope, shovel 50 | | | new 2026-10-23: normal gold prices, the packs stay the bulk way (15-30 coins for 100) |
| Supplies | decks at Veyra the Apothecary: no longer sold (O570, the Deck of Cards replaced them; it is a main quest step, not a purchase) | | | removed 2026-11-14 (was Bronze 1,000 / Silver 6,000 / Golden 30,000 gold) |
| Runes | vendor gold x count / 1000, 5% off 250, 10% off 500 | | | kept |
| Services | Name Change 250, Vocation Change 400, Sex Change 100, Skull Remover 150, Passive Reset 100 (was 60, O140) | | | Passive Reset changed |
| Classes | Necromancer, Monk, Templar | - | - | not sold since 2026-10-15: free for the account at level 200 (was 750, then 500 or level 500) |
| Season pass | Ashen Pass premium track (600 coins back on the track, at most 150 a week; owner 2026-12-08) | 600 | R$ 60 | was 1000; 320 back until 2026-12-08 |
| Season pass | Ember / Blaze / Inferno packs | 500 / 1500 / 2500 | | was 600 / 1800 / 3200; Inferno's own 500 coins dropped 2026-12-08 |
| Starter bundle | Novice 250 (once, up to level 50) | | | 100 Supreme Health Potions instead of 5 Stamina Extensions (2026-10-15); Adventurer 450 and Champion 750 gone with O1175 |
| Value packs (once per account, O1175) | Essentials 599, Organizer 519, Total Comfort 1119, Style 759 | | R$ 59,90 / 51,90 / 111,90 / 75,90 | new: 20% off parts worth 749 / 650 / 1399 / 950 |

Why these changes:
- **Per-character convenience** (Loot Bag, Auto Seller, pouches, the Ration) is bought again for every
  alt. Bag + seller + autoloot cost 1,250 coins a character (3,750, about R$ 375, for three); then 950 (2,850); since O868
  bag + seller are 450. That is the "this server is greedy" line in reviews. The Pact still lends the Auto Seller.
- **Classes: earned, not sold.** Selling a class reads as pay-to-win, even if the class is not stronger. Since
  2026-10-15 any character of the account at level 200 (about 3 hours of play in the leveling model of
  server/README.md "The leveling model and the hours") unlocks all three, and the store no longer sells them (was 500
  coins or level 500 from 2026-10-14). `class_unlocks_core.lua` keeps the `store` method, unused.
- **Season pass.** A season pass is usually about the price of a small pack. Until 2026-12-08: 600 coins with 320 back
  on the track, 280 coins net (R$ 28) for a player who finishes it. **Since 2026-12-08 (owner: "pode fazer o
  recomendado pra reter o máximo possível de jogadores")** the track gives all 600 back, earned by play: a player who
  finishes the track pays nothing net and can buy the next season's pass with the coins. That is a retention choice,
  not income: the pass sells the season's cosmetics and a reason to log in every week. The coins are back-loaded
  (5 a coin tier on 2-17, 10 on 19-29, 20 on 31-39, 25-35 on 41-47, 200 at tier 50) so the track is played to its
  end, and paid at most 150 a week (`coinWeekCap`), so a player who rushes tier 50 in week 1 still comes back for
  four weeks; coins over the cap wait, and the cap lifts in the claim grace after the season. The pass coins are
  never cut at a season end (owner 2026-12-08): they sit in their own bucket of O919, kept whole while other earned
  coins carry 25 %, at most 500, so the refund always covers the next pass. The packs
  keep their prices; the Inferno Pack lost its own 500 coins (owner 2026-12-08: it holds the premium track, which now
  returns 600). `store_model.lua --check` passes unchanged: it holds the pack prices and has no rule on coins back.
- **Runes stay at 1000 gold a coin.** That keeps the store rate of supplies equal to the potion packs; coins never buy
  supplies far below their gold value.

## Everfull potion tiers (O245, 2026-10-25)

Owner: "Podemos vender everfull potion na store ou em quests também." The Everfull health and mana potions have higher tiers
(great, ultimate, supreme; health, mana and spirit lines, `potions_config.lua`). Two ways to the same item, the same swap:

- **Quest (the main way):** Veyra the Apothecary swaps the flask for the next tier against 40 stock potions of that tier, from the
  level of the stock potion (80 / 130 / 200). That is 4,800 gold (great mana) to 20,000 gold (supreme health) at her single prices.
- **Store (pay to skip the hunt for the potions):** 30 / 50 / 70 coins by tier (R$ 3 / 5 / 7). The same level gate, previous
  tier and once per tier; the store gives nothing the quest does not (no better roll, no charges). `store_model.lua --check`
  keeps it at most 2x cheaper than the quest's gold at 1,000 gold a coin (it is 3.5-6.3x dearer, a convenience), a whole line
  (health 30 + 50 + 70, mana 30 + 50 + 70, spirit 20 + 30 + 50 + 70) at most 200 coins, one store offer per tier at the config's price, and no
  NPC paying for the item (it is bound: no coin -> gold loop).

| Tier | Level | Coins | Quest gold | Coins / quest coins |
|---|---|---|---|---|
| great health / spirit | 80 | 30 | 7,600 | 3.9 |
| great mana | 80 | 30 | 4,800 | 6.3 |
| ultimate health | 130 | 50 | 12,400 | 4.0 |
| ultimate mana / spirit | 130 | 50 | 14,000 | 3.6 |
| supreme health | 200 | 70 | 20,000 | 3.5 |
| spirit tier 1 (O247) | 0 | 20 | 1,800 | 11.1 |
| supreme mana / spirit (O247) | 200 | 70 | 21,000 | 3.3 |

O247 adds the spirit potion of tier 1 (made from the health potion of tier 1, 40 health potions at 45 gold, 20 coins: the swap that
starts the spirit line) and the supreme mana and spirit tiers (60 ultimate potions at Veyra's price, 70 coins). The spirit line is
now four tiers (20 + 30 + 50 + 70 = 170 coins), so the 200 coin cap holds. The task potions of these three are named in
`potions_config.lua` (`materialId`, `materialCount`).

A tier replaces the flask of its slot. Since O273 no flask has charges, so what a tier sells is the hotter roll per drink, not more drinks. A lost flask is given back by Veyra for the quest's gold (not coins).

## Store balance (O140, 2026-10-23)

Owner: "Veja os custos das coisas da Store. Veja se estão muito altos ou muito baixos. Faça uma balanceada nisso."
`cd server && luajit tools/store_model.lua` prints every table below from the configs and the models (`progression_model.lua` for
levels per hour, `hunt_gold_config.lua` for gold per hour since O751, `loot_model.lua` before); `--check` enforces the rules (`store_balance_config.lua`). These are
computed numbers, not measured in game: nobody has played the store yet (payments are off in the beta).

### Principles

- No pay-to-win power: the store sells looks, convenience and time. A boost is capped, so a free player is not far behind.
- One coin is R$ 0,10 and about 1,000 gold (the rate the potion and rune packs are built on). The store may be at most 2x
  cheaper than the gold way of the same thing; it is allowed to be dearer (a convenience).
- Coin packs: the same value per coin, a small bulk bonus (0 to 20%), round Pix prices.

### What changed

| Offer | Was | Now | Why |
|---|---|---|---|
| Double Experience Potion | no limit | 4 a week | The only experience boost without a cap. Weekly limit per account: 4 singles and 2 packs of 5 = at most 14 hours of x2 a week (about 2 a day). A player who plays 20 hours a week gets at most +14 hours of progress; the price per hour (50, 45 in a pack) is the same as the Pact's +10% at 60 played hours a month (50). |
| 5 Double Experience Potions | no limit | 2 a week | Same cap (the limit is per offer, so the two together give the 14 hours). |
| Passive Tree Reset | 60 | 100 | The window reset costs level x 250 gold (200,000 at level 800 = 200 coins at 1,000 gold a coin). 60 coins was 3.3x cheaper at level 800 and 8x at level 2000. 100 is within 2x up to level 800; it stays dearer than the gold way below level 400, which is fine for a convenience. |
| Name Plate Frames (13) | 300 | 200 | A static frame was dearer than the animated wings (200-350), capes (200-250) and head accessories (150-200). Now equal to a chat colour or a kill effect (200). |
| Pact days inside the starter packs | listed at 60 / 120 / 220 | 30 / 70 / 140 | Display only (the bundle price is fixed). The Pact was 300 for 30 days, 10 a day (299 since O317, the same list prices hold); the old list prices showed savings that did not exist. The real savings of the packs are 23% (Novice), 36% (Adventurer) and 43% (Champion). |

### Judged fine, kept

| Offer | Number | Why it stays |
|---|---|---|
| Coin packs | 10.0 to 12.0 coins per R$, Starter 33.6 once | Bonus 0 / 0 / 5 / 10 / 15 / 20%. The two packs without a bonus differ by 0.6% (R$ 9,90 and 24,90 round). The first donation (up to +1000) makes the Chest 21 coins per R$, 2.1x. Starter is 3.3x once per payer (O868; once per account before), an entry hook. Pix is always `usdCents x 5` and ends in ,90. |
| Premium Time | 299 / 800 / 1500 (250 / 650 / 1200 until O317) | 11% and 16% off for 90 and 180 days. Comfort only since O868: premium outfits, mounts, houses, offline training; the x1.5 experience on green stamina is off (install step `premiumxp`). The store model prints it per day (10.0 / 8.9 / 8.3 coins). |
| Chaos Pact | 299 (300 until O317) | Comfort only since O868: stamina back x1.5 faster, remote stash, +25 slots, the Auto Seller lent, 5 Pact Marks a day; a month lends what costs about 1,800 coins to own. The +10% experience is gone (`pact_config.lua` `perks.expBonus = 0`, held by the store model). |
| Double Experience Potion, world buffs | - | Not sold since O868. Until then: 50 coins an hour of x2 (14 hours a week at most), the world buffs 250-300. The potion's 50 coins an hour stays the ceiling of the exercise weapons (`boosts.exerciseCeilingPerHour`). |
| Potion and rune packs | 767 to 1,852 gold per coin | All between 700 and 2,000 (2x of 1,000) at any size; a coin buys 0.8 to 1.9x its gold in supplies. NPC bid per coin stays under 500 (buy at least twice sell). |
| Blessings | 60 / 100 / 150 by level (O317), Eternal 300 / 500 / 750 by level | Eternal is 5 purchases of the tier of the same level band. The gold way (!bless) is 100,000 at level 120, 290,000 at 500 and 500,000 from level 920; late characters could pay that in 10 minutes, so the coins are only a shortcut. |
| Services | 100 / 150 / 250 / 400 | Sex change, skull remover, name change, vocation change. No gold way exists to compare. |
| Per-character convenience | 1,200 for all seven | Loot Bag 250, Auto Seller 200, Orbs Pouch 200, Key Pouch 150, Gem Pouch 150, Rune Bag 150, Ration 100 (O868: Rarity Autoloot retired, the Auto Seller 400 -> 200). The limit stays pinned at 1,700 (it was 1,550 before the Rune Bag, 1,400 before the Gem Pouch). |
| Storage and slots | 50 to 300 | Stash Slot Expansion 50, pack of 4 180, orbs / gems 200, the other affinity tabs 150, collectibles 100, remote deposit 400 (O317; the Pact lends it), character slot 250, build slot 100. Reviewed again in O316, see "Stash room (O316)". |
| Cosmetics | 80 to 750 | Wings 200-350, auras 150-300, shaders 120-300, head accessories 150-200, capes 200-250, outfits 300 / 500 / 750, mounts 350-690. Pinned between 80 and 800. |
| Bundles | 20-25% sets | The Novice pack 30% off its parts, the value packs 20% (limit 55%). |
| Season pass and packs | 600 (600 back by play, at most 150 a week) / 500 / 1500 / 2500 | The Ember Pack is the cheapest per cosmetic (four items for 500) but the looks exist only in the season and the owner cut these prices on 2026-10-14. Since 2026-12-08 the premium track returns its whole price (retention); the Inferno Pack gives no coins of its own any more. |

### Open

- **Exercise weapons**: closed in O150, see "Skill training (O150)" below. Kept as they are.
- **Pets** (400 each, per character) sell small abilities (a heal of 4 to 8%, gold find +2 to 7%). The same pets and abilities come
  free from achievements and bosses, so it is a time saver, not a new power.
- **World Loot** extra roll: `loot_model.lua` does not model it. Its coins follow the level cut of the corpse since O1134 (`loot_config.lua` `eventRollCoins`); before, a measure with Loot Frenzy, which uses the same roll, gave 7.7 times the coins of a corpse, and 2.8 with the cut. Watch it in the beta.

## One gold curve (O751, 2026-11-24)

Owner: "Acertar o ouro". Every price sized in "hours of hunting gold" now reads one table:
`server/data/scripts/chaos/hunt_gold_config.lua` `hunting`. It is the loot model's sale gold (`cd server && luajit
tools/loot_model.lua --income`): coins and junk at NPC price, dropped gear at what an NPC pays for the copy, the Chaos extra
rolls; Rare+ pieces at their plain price. `--check` in CI holds it within 5% of the model to level 2500. Details:
server/README.md "One gold curve (O751)".

The old "Respec" table (`tools/respec_income.py`) was an unpaced hunt with no corpse rule. It ran 2.1x the real hunt at
level 100, 4.6x at 500 and 5.9x at 1000.

| Level | 8 | 40 | 100 | 300 | 500 | 1000 | 1500 | 2000 | 2500 |
|---|---|---|---|---|---|---|---|---|---|
| Gold / h before | 19,000 | 83,000 | 358,839 | 881,866 | 5,548,330 | 9,519,711 | 9,519,711 | 9,519,711 | 9,519,711 |
| Gold / h now | 19,000 | 65,000 | 164,000 | 619,000 | 1,197,000 | 1,550,000 | 1,787,000 | 1,839,000 | 1,970,000 |

### Prices that changed

| What | Config | Before | After |
|---|---|---|---|
| Gambler crate price curve, item level 20 / 33 / 49 / 67 / 82 / 118 / 150 | `gamble_config.lua` `price.curve` | 20,000 / 56,000 / 97,000 / 300,000 / 850,000 / 1,500,000 / 1,800,000 | 12,900 / 26,000 / 59,700 / 114,000 / 182,200 / 246,400 / 347,400 |
| Gambler armour piece at level 100 / 500 / 1000 | same | 64,400 / 977,500 / 1,696,200 | 29,900 / 209,500 / 278,700 |
| Profession material, tiers 2 / 3 / 4 / 5 | `professions_config.lua` tiers `price` | 80 / 350 / 800 / 4,000 | 75 / 160 / 540 / 870 |
| Refine cost: Delving 3, Delving 5, Wortcunning 3, Flaying 4 | `professions_config.lua` `refine` | 50 each | 80 / 130 / 80 / 60 |
| Respec full reset at 100 / 300 / 500 / 1000 / 2500 | `respec_config.lua` (37.5 min of the curve) | 225,000 / 565,000 / 3,450,000 / 5,950,000 / 13,450,000 | 102,000 / 386,000 / 748,000 / 968,000 / 1,231,000 |
| Main quest boss gold | `mainquest_config.lua` | 1,500,000 | 180,000 |
| Coins of base monsters at level 300 | `pace_config.lua` `base.coins` | 0.2697 | 0.30 |
| NPC price of 216 gear pieces under the Gambler cap | `gen_item_prices.py` -> `sell_prices.lua` | the old cap | the new cap (lower) |
| Roulette gold prize, cursed chest gold, Ember Cache and weekly chest gold | their configs read the curve | the "Respec" table | the curve (about 0.2x late) |

The store's coin rate (1,000 gold a coin) and every coin price are unchanged; `store_model.lua --check` passes. A Double
Experience Potion is now 0.04 hours of gold at level 500 and 0.025 at 2500.

### Open for the owner

- Rift gold sat on the old table. Done in O754 below.
- Base NPC runes are flat: 300 attack runes an hour cost 90% of the hunting gold at level 45 (62% before). Done by O757 below.
- Hall hunts thin out above level 2282 (fewer than 5 in 0.8-1.1x).

## Gold faucets against the curve (O754, 2026-11-24)

Content pays gold an hour against the one curve (`hunt_gold_config.lua` `hunting`) at its level. At most 1.5x the curve,
party content per character. Under 0.8x only when it pays something else. `luajit tools/gold_faucets_model.lua --check`
holds every faucet; no flag prints the table. Details: server/README.md "Gold faucets against the curve (O754)".

| Reward | Where | Before | After |
|---|---|---|---|
| Rift chest gold per tier squared | `rift_config.lua` `reward.goldPerTier2` | 5,000 | 40 |
| Rift coffer gold per tier squared | `rift_config.lua` `coffer.goldPerTier2` | 2,000 | 16 |
| Omen guardian gold per level | `rift_config.lua` `omen.reward.goldPerLevel` | 3,000 | 100 |
| Ascended Omens / Cinderheart | `uber_config.lua` | 15,000,000 / 40,000,000 | 600,000 / 1,500,000 |
| Greater Rift reward factor for gold | `rift_config.lua` `greater.rule.goldCap` | uncapped | 1.25 |
| Greater Rift best tier gold | `rift_config.lua` `greater.rewards.best.gold` | 150,000 + 25,000 a tier | 5,000 + 100 a tier |
| Ember Descent gold | `descent_config.lua` perDepth / square | 3,000 / 400 | 300 / 40 |
| Dungeon chests | `areagen_config.lua` | 150,000-300,000 | 15,000 |
| Weekly raid boss / final gold | `raid_config.lua` | 2,500,000 / 6,000,000 | 350,000 / 700,000 |
| World boss bank gold / pool | `chaos_constants.lua` `worldBoss` | 500,000 / 10,000,000 | 100,000 / 1,000,000 |
| Invasion goldBase / goldPool | `invasion_config.lua` | 200 / 8,000 | 60 / 200 |
| Bounty and bestiary gold | `bounty_config.lua` | 10k to 2M flat a band | 1.4 minutes of the curve at the player's level |
| Trial repeat gold per level | `trials_config.lua` | 800 | 65 |
| Guild siege winners / others | `siege_config.lua` | 500,000 / 150,000 | 120,000 / 40,000 |

Ratio to the curve before and after: rift tier 15 solo 25.05 -> 0.99, tier 15 loop in a party 41.6 -> 1.36, Greater Rift
30-35 -> under 1, Descent at 100 7.41 -> 1.48, dungeons at difficulty 6 up to 4.9 -> 1.48, raid 9.86 -> 1.47, world
boss 12.1 -> 1.45, invasion 31.7 -> 1.49, bounties up to 23 -> 1.47, Trial repeats 18.27 -> 1.48, siege 6.10 -> 1.46.
Kept: Infinity Tower 1.14, treasure goblins 1.06-1.12, waystones 0.85. One-off quest gold and the atlas respec price
(250,000) are unchanged.

## Reward wall (O929, 2026-12-08)

The daily login reward became a 7-day wall that grows, day 7 the best. A missed Brasilia day puts the wall back on day
1 (a grace charge keeps only the long streak). Each day pays an orb item, bank gold of the one curve at the
character's level and, on day 7, earned Chaos Coins. Details and the day table: server/README.md "Daily reward and
login streaks".

| Reward | Where | Before | After |
|---|---|---|---|
| Day gold | `daily_config.lua` `wall.goldHours` | 20 / 50 platinum, 1 crystal coin on three days, flat | 0.01 to 0.07 hours of the curve, every day |
| Day 7 bonus | `chaos_constants.lua` `Chaos.daily.weekBonus` | 2 crystal coins | 1 Orb of Grafting |
| Orbs of a full week | `Chaos.daily.rewards` | 4 Upheaval, 4 Fate | 10 Upheaval, 6 Fate, 1 Grafting |
| Earned coins | `daily_config.lua` `wall.coins` | none | 10 on day 7, 40 a month |

- Day 7 is 1.40 x the curve in `tools/gold_faucets_model.lua` (claim time 3 minutes, as the Christmas gift), under 1.5.
- The coins are `earned` (O919): they carry 25 % into the next season like any earned coin. `tools/store_model.lua
  --check` holds a month of them at most 50 (`store_balance_config.lua` `dailyWall`), about R$ 5, small beside the
  season pass track.

## Base NPC runes lowered (O757, 2026-11-24)

Owner 2026-11-24 (pt-BR): "Runas do NPC base: baixa". Every NPC sells a rune at `data/lib/chaos_rune_supply.lua`'s price
(install step `runes`, `install_rune_supply.py`, up or down). Assumption, the typical hour: 300 attack runes and 30 support
runes, all bought. At the rune's own level 300 x an attack price is at most 25% of the hunting gold (`hunt_gold_config.lua`)
and 30 x a support price at most 5%, so the hour costs at most 30% at every level. `tests/rune_supply_test.lua` holds it.

| Level | Hunting gold / h | Typical hour before | Typical hour now |
|---|---|---|---|
| 20 | 36,250 | Pebblestorm 3,300 + Beastbond 4,200: 21% | Pebblestorm 3,300 + Sparkmire 1,650: 14% |
| 45 | 73,250 | Reaper's 66,000 + Storm Seed 9,000: 102% | Reaper's 18,300 + Stormwall 3,300: 29% |
| 100 | 164,000 | Reaper's 66,000 + Shackle 26,700: 57% | 18,300 + 4,350: 14% |
| 300 | 619,000 | 92,700: 15% | 22,650: 4% |

Prices that moved (gold a rune): Reaper's 220 -> 61, Shackle 890 -> 145, Searing Orb and Frostfall 84 -> 42, Rockfall and
Stormcall 70 -> 39, Mending 95 -> 48, Grand Mending 240 -> 70, Storm Seed 300 -> 100, 21 more (server/README.md "Rune supply",
the table). Their NPC sell price follows at 20% (`gen_item_prices.py`), the store's rune packs at vendor gold x count / 1000:
100 Searing Orb Runes 9 -> 5 coins, 100 Reaper's 22 -> 7, 25 Shackle 23 -> 4. `store_model.lua --check` passes.

## Stash room (O316, 2026-10-29)

Owner 2026-10-29 (pt-BR): "Retire o depot do jogo, veja na store se tem coisa para o depot, retire também. No stash, coloque
de graça apenas 1 aba de 30 slots e coloque na loja expansão de slot e aquelas abas próprias para cada tipo de item."
The depot is retired and the stash is the only storage. Numbers: `stash_config.lua` (`slots`, `affinities`),
`pact_config.lua` (`limits.stashSlots`, `store.storage`), `store_balance_config.lua` (`stash`, held by
`tools/store_model.lua --check`).

| What | Free | Price | Cap |
|---|---|---|---|
| The one general tab | 75 entries (30 until O868) | free | |
| Stash Slot Expansion | | 50 coins (R$ 5), +25 slots | 20 expansions, 575 slots in all (1,000 coins) |
| 4 Stash Slot Expansions | | 180 coins (10% off), +100 slots | counts in the same cap |
| Affinity tabs, 100 entries each | none | Orbs 200, Gems 200, Keys 150, Supplies 150, Weapons 150, Armor 150, Jewellery 150, Materials 150, Creature Products 150, Collectibles 100 | one of each |
| Chaos Pact | one expansion (+25) while it runs | in the Pact | |

- **Why 2 coins a slot.** An old tab of 100 entries cost 150 coins (1.5 a slot) and held a stack of 100 as one item. The
  stash merges a stack into one entry, so an entry holds more than a depot slot did. The expansion costs a little more
  per slot than an affinity tab (1.5 to 2 per entry): a specialised tab is the better deal, and it keeps the
  general tab for the odd pieces. Checked by the model: 1 to 3 coins a slot, the pack at most 15% off, all expansions at
  most 1,200 coins, an affinity tab never dearer per entry than an expansion slot.
- **One tab, not extra general tabs.** A second general tab only splits the same room. The expansion grows the one tab,
  so there is one thing to buy instead of two.
- **The old tabs are kept.** An Extra Stash Tab, an Extra Depot Tab (a pack of 4 counts as 4) or one of the three
  achievement tabs (`depot_tab_relics`, `depot_tab_trophies`, `depot_tab_vault`) is worth 4 expansions: 100 slots (owner
  2026-10-29; the tab cost 150 coins, 4 expansions are worth 200 at 50 coins). They count outside the cap of 20. A player
  with 12 bought depot tabs and 6 stash tabs gets 18 x 100 = 1,800 slots on top of the free 30.
- **Free grants that left.** The free Supplies tab, the Creature Products tab lent by the Pact and the Collectibles tab of
  the unique_50 achievement are bought now. An account that used one keeps it (one-time grant at the first login, see
  server/README.md "Stash", "Grandfathering").
- **The Guild Stash is another thing.** The guild hall chest (guild bank / stash upgrade, `guild_config.lua`) is shared
  guild storage and is not the player depot. It stays as it is.

## Guild Stash tabs (O1006, 2026-12-13)

Owner 2026-12-13: extra Guild Stash tabs are bought with Chaos Coins; one tab is free, at most 8. Numbers:
`guild_config.lua` `depot.tabs`, the offer `service:guildStashTab` in `pact_config.lua` store.storage, the limits
`store_balance_config.lua` `guildStash` (held by `tools/store_model.lua --check`).

| What | Free | Price | Cap |
|---|---|---|---|
| Guild Stash tab | 1 tab | 200 coins (R$ 20), +50 slots for the whole guild | 8 tabs, 7 bought: 1,400 coins |

- **Why 4 coins a slot.** A personal expansion costs 2 coins a slot. A guild tab is shared by every member, so one buy
  serves many players: 2 to 6 coins a slot is the band. All seven tabs stay under 1,500 coins.
- **Who buys.** The guild leader, or a vice-leader the leader allows. The tab is the guild's: it is no gift, and the store
  refunds a buy that cannot be delivered (no hall stash, all tabs bought, another buyer first).

## Collection score and combat cosmetics (O318, 2026-10-29)

The owner wants players to buy cosmetics without pay-to-win. Three additions, all visual.

| Offer | Coins | Why |
|---|---|---|
| Level-up effects: Verdant Ascent | 150 | The cheapest tier, like the loot label accents. A leaf effect is plain. |
| Level-up effects: Dawn, Ember, Frost Ascent | 200 | The kill effect and chat colour price. |
| Level-up effects: Void Ascent | 250 | A big violet rift. The spell skin and outline price. |
| Rare-loot effects: Holy Seal Find | 150 | A ground seal, small. |
| Rare-loot effects: Gilded Glint, Crimson Gleam | 200 | Same size as a kill effect. |
| Rare-loot effects: Starfall Find, Royal Pyre | 250 | Big effects. |

Every combat cosmetic is 150-250, inside the 80-800 cosmetics band of `store_balance_config.lua`. None gives an item, gold,
experience or any stat. The server throttles them per character (4 s, 3 s).

**Collection points are derived, not set by hand.** A store item is worth one point per 50 coins rounded up, so a 200-coin
cosmetic is 4 points, a 450-coin mount 9 and a 750-coin outfit 15. An item that is never sold is worth the points of its
source (achievement 4, PvP 6, Candlemarks 4, Pact 3, boss drop 10; an exclusive wardrobe item 10). Titles are 2 each, up to
10. Buying more gives more points, and the milestones (20, 60, 120, 220, 400, 700, 1200) give only visual rewards. The
rewards are free and never sold, so the score cannot be bought around. The score does not change what anything costs.

## Pacto Completo, Pact Marks and the store review (O317, 2026-10-29)

Owner decisions 2026-10-29 (pt-BR). The goal: the server stays non pay-to-win, and players are encouraged to pay about
R$ 50 a month (one coin is about R$ 0,10, so about 500 coins). Rules in `store_balance_config.lua` (`complete`, `marks`,
`services.blessingTiers`, `stash.remoteMinCoins`, `lastingMaxPerWeek`, `accountDiscountMaxPct`), held by
`cd server && luajit tools/store_model.lua --check`, which prints the tables below.

### Subscriptions

| Offer | Before | Now | Per day | Both apart | Off |
|---|---|---|---|---|---|
| Chaos Pact, 30 days | 300 | 299 (R$ 29,90) | 10.0 | | |
| Premium, 30 days | 250 | 299 (R$ 29,90) | 10.0 | | |
| Premium, 90 days | 650 | 800 (R$ 80) | 8.9 | 3 x 299 = 897 | 10.8% |
| Premium, 180 days | 1200 | 1500 (R$ 150) | 8.3 | 6 x 299 = 1794 | 16.4% |
| Pacto Completo, 30 days | new | 499 (R$ 49,90) | 16.6 | 299 + 299 = 598 | 16.6% |
| Pacto Completo, 90 days | new | 1350 (R$ 135) | 15.0 | 897 + 800 = 1697 | 20.4% |
| Pacto Completo, 180 days | new | 2500 (R$ 250) | 13.9 | 1794 + 1500 = 3294 | 24.1% |

- **The Completo is the best buy.** It is the first offer of Premium & Services (its own category, above Premium Time).
  Its description lists both sets of perks. Every length is 10 to 25% under buying the Pact and Premium apart, and its
  discount beats the Premium offer of the same days by at least 6 points (30 days: 16.6 against 0; 90: 20.4 against 10.8;
  180: 24.1 against 16.4). The month is 499, the R$ 50 target.
- **Premium 90 and 180 rose with the month.** With the 30 day offer at 299, the old 650 and 1200 would have been 27.5% and
  33% off, past the model's 20% and 25% limits, and a 90 day Premium would have cost less a day than the Completo. At 800
  and 1500 they are 10.8% and 16.4% off: a longer Premium is still a better deal than a month, but the Completo beats
  them. Someone who wants only one of the two pays R$ 29,90 for either.
- **299, not 300.** The Pact and Premium end in 9 like the Pix pack prices. The starter packs list their Pact days at
  30 / 70 / 140 coins (the model allows 10% either way), so nothing changed there.
- **Giftable, capped.** Since the follow-up of 2026-10-29 the Completo can be a gift (the Starter and Founder packs cannot). The
  Pact days and the premium days go to the receiver's account. The Pact cannot run for more than 365 days from now
  (`maxStackDays`): the store refuses a Completo that would pass it, for the receiver, and takes no coins. An offline receiver is
  checked at once by account (`ChaosPact.checkDaysAccount`) and again at login, when a gift that no longer fits is refunded.
- **Option A held until O868.** Premium kept its x1.5 experience on green stamina and the Pact its +10%. Since O868 (free
  to play) neither gives experience; the Completo sells the comfort of both. The experience cap of `xpcap_config.lua` (4.0) stays.

### Pact Marks, in place of 5 coins a day

The Pact paid 5 Chaos Coins a day (150 coins, R$ 15, a month). Coins buy anything, including the Pact itself: a loop that
paid for part of the subscription. Now the Pact pays 5 **Pact Marks** a day, claimed once a day in the Pact window like the
coins were.

- **Only cosmetics.** Marks buy the six cosmetics of the shelf (`pact_config.lua` `marks.shelf`: Ember, Verdant and Azure
  loot labels 150, Cinder and Frost name colours 200, Soulspark kill effect 200). `pact.lua` accepts only those keys; no
  store offer, service, boost or supply takes Marks, and nothing turns Marks into coins. The model checks the shelf: a store
  cosmetic that is not a spell skin, a Mark worth at least a coin of the same cosmetic (at most 1.5), at least four weeks of
  Marks an item, and at most 160 Marks a month.
- **Why a shelf in the Pact window, not Marks as a second way to pay in the store.** Every store offer goes through the
  coin spend, gifts, sales, bundles, the weekly rotation and refunds. Marks in that path would touch every price rule. The
  shelf calls the cosmetic grant and nothing else.
- **What it is worth.** A month of Marks (150) buys one 150 Mark loot label. It was 150 coins of anything; it is now a
  cosmetic. That is the intent: the Pact keeps a small reward without paying for itself.
- **Per account.** Table `chaos_pact_marks` (balance, earned, spent), shown in the Pact window.

### Warnings, summary, looks

- **Expiry:** a chat line and a toast (kind `pact`, header CHAOS PACT) at login from 3 days before the end, again from the
  last day, and once online when the level changes. When the premium days end in the same window, the text names both and
  the Pacto Completo that renews them.
- **Monthly summary:** the experience the +10% added (nothing since O868), per character and server month (`chaos_pact_xp`), shown as "this
  month the Pact gave you X extra experience" with the account total.
- **Looks:** the name plate frame `pactbound` while the Pact is active (below a bought frame or a staff frame, above the
  default). The client has no online list, so there is no icon there. The hub spot is not built, see the open questions.

### Prices that changed

| Offer | Before | Now | Why |
|---|---|---|---|
| All Blessings, up to level 200 | 60 | 60 | The gold way (!bless, five blessings) is 100 coins at level 120 and 140 at level 200. |
| All Blessings, up to level 500 | 60 | 100 | The gold way is 215 coins at level 350 and 290 at level 500. |
| All Blessings, above level 500 | 60 | 150 | The gold way is 390 coins at level 700 and 500 from level 920. |
| Ultimate Health Potions, 100 | 20 | 27 | +35%: 1,550 gold a coin before, 1,148 now. |
| Ultimate Mana / Spirit Potions, 100 | 25 | 33 | +32%: 1,400 before, 1,061 now. |
| Supreme Health Potions, 100 | 30 | 42 | +40%: 1,667 before, 1,190 now. |
| Remote Stash Deposit | 300 (placeholder) | 400 | See below. |
| Lasting Exercise weapons (6) | 450, no limit | 450, two a week for the whole account | See below. |
| Per-character convenience, for another character of the account | full price | half | See below. |

- **Blessings by level.** The store sends each player the price of their own level (`shop.lua` builds the offer list per
  player, so no extra offers are needed; the buy request echoes the price, and a character that levels past a border while
  the window is open gets "the store changed" and no charge). The model judges each tier at a typical level of its band
  (120, 350, 700) and allows the store to be at most 2.0, 2.5 and 3.0 times cheaper than the gold way. The ratio grows with
  the level because gold comes faster there. The Eternal Blessing follows the level too since the follow-up of
  2026-10-29 (below).
- **Potion packs.** The ultimate and supreme 100 packs sold at 1,400 to 1,667 gold a coin and the others at 800 to 1,270, so
  the dear potions were the cheap ones. They now sit at 1,060 to 1,190, like the others. The 250 and 500 packs keep their
  5% and 10% discounts (500 packs: 122, 149, 149 and 189 coins, 1,174 to 1,323 gold a coin). The model ceiling for any
  pack fell from 2,000 to 1,400 gold a coin. The starter packs hold Supreme Health Potions, so their listed value and
  their discount rose a little (the price is fixed).
- **Lasting Exercise weapons.** One weekly limit shared by all six, two a week, with the mechanism of the Double Experience
  Potion (O140): `weeklyLimit` on the offers, and a new `weeklyGroup` so that the six count together. Two a week is at
  most 900 coins (R$ 90) and 28,800 charges, six dummy hours. The model fails any 10,000 charge weapon without the limit.
- **Second character.** The Loot Bag, the Orbs, Rift Key, Gem and Rune pouches, the Everfull Ration, the Auto Seller, Rarity
  Autoloot and the ten Everfull tiers (18 offers, `accountDiscount = 50`) cost half, rounded up, when another character of
  the account that still exists bought it. "Bought" is read from the purchase log: the offer itself, or a starter pack that
  holds it. The Auto Seller the Pact lends does not count, and gifts do not. The store shows that character the half price
  with the full price struck through and the tag "Account -50%"; a sale that is cheaper wins. All the convenience costs 1,550
  coins for the first character and 775 for each other one. With the discount an Everfull tier is still dearer than
  the quest's gold (the model checks it).
- **Remote Stash Deposit, 400.** It is bought once for the account, it saves a trip to a protected zone, and the Pact lends
  it. At 300 one month of Pact would have been the same price as owning it for good, so the Pact's best perk would have
  stopped being a reason to renew. 400 is more than a month (299) and no more than the Auto Seller (400), the other
  convenience the Pact lends. The model keeps it between 300 and 450. Compare the stash tabs: 100 to 200 for a tab of 100
  entries, 50 for 25 slots.

### Open questions for the owner

- A subscriber spot in the hub needs a map change, see ROADMAP.md O317.
- The three questions that stood here (Eternal by level, a rotating Marks slot, a gifted Completo) are answered below.

### Follow-ups the owner approved (2026-10-29)

- **Eternal Blessing by level: 300 / 500 / 750.** Up to level 200 it costs 300, up to level 500 it costs 500, above that 750
  (`levelPrices` on the offer, the same mechanism and the same per-player price as All Blessings: the store sends each player
  their own price and a price from another tier is "The store changed", no coins taken). It is 5 times the All Blessings tier of
  the same band (60 / 100 / 150), so a character needs 5 deaths to get its money back at any level. It was 750 for everyone
  (12.5 times the first tier, 5 times the top one): a level 80 character paid 12.5 deaths of blessings. The model judges each
  tier against the tier of its band, at least 4 and at most 8 times (`eternalMinTimes`, `eternalMaxTimes`; the old
  `eternalMinTimesTop` is gone). It still holds for level 800: 750 is 5 purchases of 150.
- **Pacto Completo as a gift.** The store's gift path takes it (`giftable = true` on its Pact part; a Pact part without the flag
  still blocks a gift, so the Starter and Founder packs stay as they were). The receiver gets the Pact days (source `complete`)
  and the premium days; the giver's Pact does not change. The 365 day cap is checked for the receiver before any coin is taken,
  for an online receiver (`partProblem`) and for an offline one (`Shop.offlinePactProblem`, by account). The offline gift is
  checked again at login and refunded if the cap was reached meanwhile. Nothing is stacked on the giver. The model now requires
  the Completo to be giftable.
- **Pact Marks: a monthly slot.** The shelf keeps its six fixed cosmetics and adds one more, chosen by the server month from
  `pact_config.lua` `marks.monthly` (`ChaosPactCore.monthlyItem`, a pure function of the date: entry
  `((year * 12 + month - 1) mod 12) + 1`, so each month of the year has its own and the year starts again). Twelve store
  cosmetics that are not on the fixed shelf: January Ember Footprints (200), February Roar (200), March Grove level-up (150),
  April Seal rare loot (150), May Shatter kill effect (200), June Verdant chat colour (200), July Royal loot label (150),
  August Shadow footprints (200), September Dawn level-up (200), October Crimson rare loot (200), November Salute (200),
  December Bloodbloom kill effect (200). Prices are the coin price (1.0 Mark a coin, in the 1.0 to 1.5 range of the model), so
  150 to 200 Marks, four to six weeks of Marks. Only this month's cosmetic can be bought; last month's is off the shelf again (it
  is still sold for coins). No spell effects. The model checks the list (6 to 12, store cosmetics, no spell skin, none on the
  fixed shelf, the Mark price rule).
- **Marks tell.** Month rotation is deterministic and stores nothing. The window names the slot "(this month)".
- **A Pact icon for the expiry toast.** The toast used the season pass medallion; it has its own hourglass now
  (`client/tools/gen_toast_art.py`, our own art).
- **Chargeback of a Founder Pack.** See "Founder Pack", below.

## Founder Pack (O322, 2026-10-29)

Owner approval 2026-10-29. Two packs of cosmetics that never return, sold only from the launch for four weeks. Dates, tiers and
texts are in `server/data/scripts/chaos/founder_config.lua`. The limits are in `store_balance_config.lua` `founder`.
`cd server && luajit tools/store_model.lua` prints the table, `--check` holds the packs to the limits.

| Pack | Coins | About | Pieces | Pact days (list value) | Title | Name plate frame |
|---|---|---|---|---|---|---|
| Founder Pack | 499 | R$ 49,90 | 2 (Gold Peacock Wings, Royal Coronet) | 14 (140) | Founder | no |
| Grand Founder Pack | 999 | R$ 99,90 | 4 (Pyre Seraph Wings, Phoenix Plume Cape, Double Halo, Founder frame) | 30 (299) | Grand Founder | yes |

- **Window.** From the launch to four weeks after it, server time (proposed; the owner may move the end date in `launch_config.lua`
  `offsets.founderEnd`). While the launch date is open (owner, 2026-11-10) there is no window and the packs are not on sale. Before
  the start and from the end on, the store hides the packs and refuses a purchase, also from a stale
  window. The offer text starts with "Disponível até DD/MM/AAAA HH:MM." (English: "Available until YYYY-MM-DD HH:MM.") with the end date.
  The calendar page lists the sale (`website/tools/calendar_source.json`, event `founder`).
- **Prices.** One coin is about R$ 0,10, so 499 and 999 coins are R$ 49,90 and R$ 99,90. 499 is also the price of the Pacto
  Completo for 30 days. The grand pack costs 2.0 times the first and gives more pieces. The model allows 1% around the
  anchors and a ratio of 1.9 to 2.1.
- **Value.** The pieces have no list price: they are never sold apart, so there is no discount to show. The Pact days are
  listed at the Pact's own price (10 coins a day). They are 28% and 30% of the price. The model limit is 35% and 30 days, so the
  Pact stays the thing people buy for itself. No coins, no gold, no items in a pack.
- **Cosmetic and convenience only.** Wings, a head accessory, a cape, a plate frame, a title, days of the Chaos Pact. No power,
  no luck orbs, no finished items. The model refuses any other kind of part.
- **Never again.** The pieces are exclusives of source `founder` (`exclusives_config.lua`). No boss drops them, no store offer
  sells them apart, and the config validators check it. The pair 33 wings, head accessory and cape left the store for this
  (88 head accessories, 87 capes and 87 pair 33 wings are left in it). The title belongs to the account that owns the pack's
  first piece (`founder.lua`), so it needs no table of its own.
- **One per account and tier.** `oncePerAccount` (the purchase log) hides a bought pack for every character of the account. The
  two tiers are separate: the grand pack does not hold the first pack's pieces, and both can be bought. Not giftable. A pack is
  refused, with no coins taken, when the account owns a piece already (a staff grant) or when the Pact system is not loaded.
- **The Starter and value packs.** The Novice pack is for young characters (up to level 50), costs 250 coins and holds supplies and
  one aura. The value packs (O1175) hold conveniences or store looks. The Founder Packs hold none of those parts. A
  character can buy all of them.

### Open questions for the owner

- **The Starter coin pack.** It gives 500 coins for R$ 14,90 once per account (33.6 coins per real). 500 coins buy the Founder
  Pack (499). A new account can get the first pack for R$ 14,90, a third of the R$ 50 anchor. The first donation bonus does the
  same for every store price (up to 2.1 coins per real more), but the Starter pack is the bigger hole. Options: let the Founder
  Packs take only coins from packs other than the Starter pack (needs coin origin tracking), raise the first pack, or accept it
  as the entry hook the Starter pack is meant to be.
- **Chargeback (decided 2026-10-29).** A refunded or charged back donation takes the coins back (`shop_payments.lua`). When
  the account cannot give them back (no balance, and nothing left to take from the receivers of coin gifts), the Founder Pack
  bought after that donation is taken back too: its pieces, so the title, and the Pact days, logged in
  `chaos_founder_revokes` and the game log. The rule only acts when the missing coins are at least half of the pack's price
  (`founder_config.lua` `revoke.minShortfallPct = 50`), so a refund of a small pack of coins does not cost a pack. The sale
  stays used up: the account cannot buy the pack again. The Pact days are taken as days, not the Pact: other days the account
  paid for stay. Open: is half the right limit? Should coins that covered the refund but were meant for the pack also count?
- Four weeks is a proposal. Is a longer sale wanted (the model allows 14 to 60 days)?

## Skill training (O150, 2026-10-23)

Closes the open item of O140. `cd server && luajit tools/skill_model.lua` prints the tables (`--sensitivity` the assumptions,
`--check` the sanity rules); inputs and limits in `skill_model_config.lua`. Computed from the vocation XML, the engine formulas
(`Vocation::getReqSkillTries`, `getReqMana`) and `exercise_core.lua`, **not measured in game** (no engine here to run). Two inputs
are assumptions: the hunting hour (70% of it swinging, 50% casting the 8,000 mana a minute rotation) and that the base server's
stage script `skills_stages.lua` (x20 below skill 61 down to x4 from 150; magic x16 to x3) is installed as in the download.
**Since O154 (2026-10-24) the install multiplies every stage from level 101 up by 5** (`patch_skill_stages.py`, "Skill stages x5"
below); the tables here are with it. If the script is removed, every figure shrinks by the same factor for hunting and the dummy
alike, so the ratio of a dummy hour to a hunting hour does not change.

**How skills grow.** A swing or a shot is 1 try x `rateSkill` 3 x the stage; a spell is its mana x `rateMagic` 2 x the stage. A dummy
charge (every 750 ms, 4,800 an hour) is `7 x stage rate` tries (5 / 3 / 2 below 51 / 101 / 201) with no `rateSkill`, x the same
stage. Offline training (a statue, Premium, up to 12 hours a login) is half the swings of the attack speed (a quarter for the bow),
and for magic only the mana regeneration. A level needs `50 x m^(L-10)` tries (distance 30, shield 100), the magic level
`1600 x manamultiplier^L`.

**Skill levels in an hour at trained level 100 / 130** (base vocation of the line):

| Line | Hunting | Dummy | Offline | A dummy hour = hunting hours |
|---|---|---|---|---|
| Warrior, Templar (melee) | 0.16 / 0.03 | 4.17 / 0.51 | 0.11 / 0.02 | 26.7 / 17.8 |
| Thief, Monk (melee, fist) | 0.21 / 0.04 | 4.17 / 0.51 | 0.15 / 0.03 | 20.0 / 13.3 |
| Ranger (distance) | 0.26 / 0.05 | 6.96 / 0.85 | 0.09 / 0.02 | 26.7 / 17.8 |
| Mystic, Necromancer (magic level) | 0.17 / 0.03 | 2.61 / 0.31 | 0.00 / 0.00 | 15.0 / 10.0 |

Sensitivity of the last column (Warrior 100 / 130, Mystic 100 / 130): hunting busy 50% / 30% of the hour 37 / 25, 25 / 17;
90% / 70% gives 21 / 14, 11 / 7. A house dummy adds 10%.

**Value of an exercise weapon, in hunting hours** (a dummy hour x the column above): the 450 coin Lasting weapon is 3 dummy
hours, 30 to 80 hunting hours. Coins per hunting hour saved at skill 100 and 130, over every class that can use it:

| Weapon (charges) | Coins | Dummy hours | Coins per hunting hour |
|---|---|---|---|
| Melee, bow (500 / 1800 / 14400) | 25 / 75 / 450 | 0.10 / 0.38 / 3.00 | 9-18 / 7.5-15 / 5.6-11 |
| Fist (Monk line only; same prices, 2026-10-28) | 25 / 75 / 450 | 0.10 / 0.38 / 3.00 | 12-18 / 10-15 / 7.5-11 |
| Rod, wand (500 / 1800 / 14400) | 25 / 75 / 450 | 0.10 / 0.38 / 3.00 | 16-24 / 13-20 / 10-15 |
| Shield | 25 / 75 / 450 | same | not valued: blocked hits an hour have no model |

Next to it: Premium 8.3 coins per hour of benefit, Double Experience 50. The exercise weapons sit between them (5.6 to 24), at the
Premium rate for melee and bows and twice it for the caster rods and wands. **No price changes.** The earlier worry (150 to 240
coins per dummy hour, "dearest time saver") was the wrong unit: a dummy hour is 10 to 27 hunting hours. The bound
(`store_model.lua --check`, `skill_model.lua` `exerciseProblems`): coins per hunting hour of every weapon and class at skills 100 and
130 between half of Premium's and the Double Experience Potion's (4.2 to 50), and a 14,400 charge weapon at most 40% cheaper per
charge than the 500 one (it is 37%). A skill is also a small power: at skill 130 one level is about +0.6% weapon damage (the skill
term is `skill / 4`), so a 450 coin weapon (0.3 levels there) buys about 0.2% damage.

**Is skill progression a pain point for late classes?** Yes, by the numbers (O150, with the stock stages). O154 answers it, see
"Skill stages x5" below. The first table is with the stock stages, the second with x5 (the tables above and the commands print
the second).

| Warrior melee, hunting only | Hours for the level | Hours from 10 to the level |
|---|---|---|
| 80 | 0.7 | 7 |
| 100 | 6.4 | 61 |
| 115 | 37 | 320 |
| 130 | 175 | 1,556 |
| 140 | 454 | 4,348 |

Hours for one level at skill 130: Mystic 160, Ranger 105, Warrior and Templar 175, Thief and Monk 131, Ninja and Shadowfist 114.
Skill 100 to 130 is 900 to 1,500 hunting hours by class. Leveling from 8 to 1000 is about 139 hours (`progression_model.lua`), so a
character that reaches level 1000 by hunting alone trains its main skill to about 105, and the C4 measurements assume 140 at level 1000
(`weapon_skill_config.lua` `typical`; equipment skill and the tree make up the difference, how much is not modelled). Offline
training is 0.7x the swings of an hour of hunting for melee (7 days from 10 to 100 at 12 hours a day), the bow 0.35x, and next to nothing for
casters (the Mystic gets 1% of a hunting hour's mana). The exercise weapon is the way: 100 to 130 takes about 83 dummy hours for a
Warrior, 28 Lasting weapons, 12,600 coins (R$ 1,260). Not changed in O150: the stage multipliers are the base server's, every class
and every damage figure rests on the same curve, the hit only loses `(skill/4+1)` about 12 to 23% against the typical 140 and the
owner had not asked. To make 100 to 130 cost about the leveling time (139 hours) the stages from 101 up needed about x11, by a
`patch_*.py` that rewrites `skills_stages.lua`; half of that (x5) put it at about 300 hours. The owner chose x5 (O154):

### Skill stages x5 (O154, 2026-10-24)

Owner: "pode acelerar 5x o treino de skill". `tools/patch_skill_stages.py` (install step `skillstages`, config
`data/scripts/chaos/skill_stages_config.lua`: `fromLevel 101`, `factor 5`) multiplies the stage multiplier of **every skill and
the magic level** from trained level 101 up by 5 in the base server's `scripts/customs/skills/skills_stages.lua`: skills x45, x40,
x35, x20 (stock 9, 8, 7, 4), magic x35, x30, x25, x15 (stock 7, 6, 5, 3). Stages up to 100 stay (x20 to x11, magic x16 to x8).
Hunting, the exercise dummy and offline training all pass that script, so all three get x5 above 100. The tool is idempotent
(each changed row keeps `-- Chaos: was N`, a changed factor derives from those, a second run changes nothing), keeps CRLF and
refuses a file of another shape.

| What (hunting only, base vocation) | Stock stages | x5 from 101 |
|---|---|---|
| Warrior melee, hours 100 to 130 | 1,495 | 304 |
| Ranger distance, hours 100 to 130 | 897 | 182 |
| Mystic magic level, hours 100 to 130 | 1,323 | 269 |
| Thief and Monk, hours 100 to 130 | 1,121 | 228 |
| Warrior, hours for one level at 130 / 140 | 175 / 454 | 35 / 91 |
| Mystic, hours for one level at 130 | 160 | 32 |
| Main skill after the 139 hours of leveling 8 to 1000 (Warrior / Ranger / Mystic / Thief, Monk) | 107 / 112 / 108 / 110 | 117 / 124 / 119 / 121 |
| Warrior, dummy hours 100 to 130 (Lasting weapons, 3 hours each) | 84 (28) | 17 (6) |

- **Exercise weapons.** A dummy hour is worth the same hunting hours (the factor is in both), so the coins per hunting hour
  (5.6 to 24) and `store_model.lua --check` do not move and **no price changes**. What shrinks is the coins a player spends to
  get from 100 to 130: about 2,700 coins (R$ 270) for a Warrior, was 12,600. Skill levels above 100 are a smaller coin sink
  now; expect fewer exercise weapons sold at the top. Not retuned, watch it in the beta.
- **Still short of 140.** Hunting alone reaches 117 to 124 at level 1000, not the 140 `weapon_skill_config.lua` `typical` assumes
  (and the C4 measurements). The gap went from about 30 to about 20; equipment skill, the tree and exercise weapons close it. The
  hit loses `(skill/4+1)` about 7 to 14% against 140 where it lost 12 to 23%. **No damage figure was retuned** (no `--check` fails;
  `typical` is a level-to-skill anchor of the measurements, not of the training speed).
- **Deploy.** `install_all.py` step `skillstages` (the admin app's Update does it) and a server restart; no client change.
- **Not measured in game.** Computed from the repository and the base script's text, like the rest of O150.

## Other numbers

| What | Value | Was | Why |
|---|---|---|---|
| Character Bazaar fee (`bazaar_config.lua` `feePct`) | 10% | 8% | Top of the approved 5-10% range: the Bazaar moves whole characters, the fee is a coin sink and makes flipping less worth it. |
| Bazaar minimum level / minimum price | 50 / 100 coins | same | Kept. |
| Creator share (`creator_codes_config.lua` `sharePct`) | 10% | 5% | Creators are the main way new players find a Brazilian server. Paid in coins, capped (500 per donation, 5000 a month): the Vault's 5000 coins give exactly the cap. |
| Creator hold | 14 days | same | Kept (refunds and chargebacks come first). |
| Referral main reward (`referral_config.lua`, key `l250`) | level 250 | 150 | With pack combat level 150 takes 1.5-3 hours: too easy to farm with fresh accounts. Level 250 (about 3-6 hours) is a friend who stayed. |
| `brlPerUsd` | 5 | same | Gives round Pix prices with the .98 USD prices. |
| Monk fist weapons, gold (`data/items/fist_items.csv`, `fist_claws.csv`; `gen_item_prices.py` reads both) | dealers sell 150 / 400 / 2,800 / 7,000 / 12,000 gp (levels 1, 8, 35, 60, 100) and buy back at a fifth to a quarter; the rest only drops and sells for 4,500 up to 33,834 gp | 400 / 7,000 for two tiers | Owner 2026-10-23, the Monk had no weapons from level 100 on. NPC buy is at least twice the sell (no buy-below-sell loop), the gear cap 33,834 holds, a unique's base is in no shop. |
| Weapons above level 800, gold (`data/items/weapons800.csv`; `gen_item_prices.py` reads it) | no NPC sells or buys them (only drops); the Auto Seller pays the equipment formula at their level, which is the gear cap 33,834 gp for all 34 (levels 820-2150, as the set weapons of those levels) | none | Owner 2026-10-28 ("pode criar mais armas pros levels acima de 800"). A copy's rarity and item level scale the price as for any gear drop. |
| Relic sets, gold (`data/items/relic_sets.csv`; `gen_item_prices.py` reads it) | no NPC sells or buys them (only drops, and only once `ChaosGearSets.PAIR58` is on); the Auto Seller pays the equipment formula at their level, which is the gear cap 33,834 gp for all 65 (levels 640-2050, as the equipment sets of those levels) | none | Owner 2026-10-30 ("Aprovo, pode importar os sets como itens"). A copy's rarity and item level scale the price as for any gear drop. |
| Thief dagger uniques (2026-10-23, `chaos_items.xml`) | no NPC price | n/a | Uniques are never sold to an NPC (`reasons.unique`); the 5 new daggers are 5 more of the 153. The shop dagger (2379, 5 gold to buy, 2 to sell) is unchanged, so no buy-below-sell loop exists. |
| Gear coverage uniques and class loot (2026-10-23) | not sold, not bought | new | 17 uniques (server/README.md "Gear coverage") are drops only: no NPC floor, salvage or market. The class loot rows drop stock bows, crossbows, wands, rods, quivers and spellbooks, which keep their existing prices; `gen_item_prices.py` found 0 failures and no buy below sell loop. No shop price changed. |
| Weapon coverage uniques (2026-10-23) | not sold, not bought | new | Seven uniques (server/README.md "Weapon coverage") are drops only, like every unique: no NPC floor, salvage or market. `gen_item_prices.py` lists them as `unique` and found no buy below sell loop (0 failures). No shop price changed. |

## What we looked at (2026-10-14)

- Brazilian private servers usually sell "points" at about 10 per real, with a R$ 10 entry pack, by Pix.
- Large free-to-play games sell their currency in Brazil at about R$ 19-38 for the small and medium packs (one shooter:
  R$ 18,90 to R$ 379,90, bonuses growing with the pack), and their regional prices are about 3.8-4 BRL per USD, below
  the exchange rate.
- The official coins of the original game cost about US$ 12 per 250 on resale sites; a server with free premium
  features should not cost more than that.

## Where prices show

- Configs: `shop_coins_config.lua`, `shop_config.lua`, `class_unlocks_core.lua`, `seasonpass_config.lua`,
  `bazaar_config.lua`, `creator_codes_config.lua`, `referral_config.lua`, `pact_config.lua`,
  `cosmetics_config.lua`, `hideout_config.lua`, `shop_cosmetics.lua` (generated by `server/tools/gen_shop_cosmetics.py`).
- The client store, the Donate page and the wiki's Store tab read the configs (`gen_wiki_data.lua`).
- Donation Terms (`docs/legal/donations.*.md`): the pack table, the pass price, the creator share and the Bazaar fee.
  Editing them makes a new legal version: every account accepts again (expected before launch).
- Rules and limits of the store (O140): `server/tools/store_model.lua --check`, `server/tests/store_model_test.lua`, limits in
  `store_balance_config.lua`.
- Tests that pin prices: `server/tests/shop_test.lua`, `shop_payments_test.lua`, `class_unlocks_test.lua`,
  `seasonpass_test.lua`, `referral_test.lua`; `website/tests/chaos_coins_test.php`, `chaos_pay_test.php`,
  `chaos_donation_page_test.php`, `chaos_qa_security_test.php`.
