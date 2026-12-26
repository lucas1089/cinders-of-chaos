# Dungeons, the Tower and the Descent

Instanced content to play alone or in a group.

## Dungeons

- There are {{dungeon.count}} [dungeons](wiki:dungeon:about) with {{dungeon.difficulties}} difficulties each.
- Step on the entry or open Adventure > Dungeons, pick a difficulty and join the queue. The group goes in together.
- Kill most of the monsters (85%) to unlock the boss, then kill it. Each difficulty you finish unlocks the next.
- Higher difficulties give more experience, gold and loot.
- Speed and flawless challenges give points and count for the rankings.
- Every dungeon run lasts at most 15 minutes and holds at least 100 monsters in packs: pull a group and kill it together.
- The generated dungeons are solo runs. Three are for leveling: [The Dim Cellars](wiki:dungeon:11) from level 50, [The Sporebound Cloister](wiki:dungeon:12) (100) and [The Unlit Priory](wiki:dungeon:13) (300). The late game has [The Hollow Vault](wiki:dungeon:5) from level 800, then the four deep dungeons, [The Marrow Crypts](wiki:dungeon:6) (1000), [The Iron Crucible](wiki:dungeon:7) (1300), [The Fallen Sanctum](wiki:dungeon:8) (1600) and [The Pyre Throne](wiki:dungeon:9) (2000). Each is a short run of about 10-15 minutes with packs of monsters; the boss room opens once 85% of them are dead and the dungeon's mechanism is done. Each boss has its own [mechanics](wiki:boss:mechanics), and the leveling and deep dungeons give a boss chest: gold, gear of the boss with a higher rarity and item level on each difficulty, and orbs.
- The boss chest of the leveling dungeons has a level limit: 150 in The Dim Cellars, 250 in The Sporebound Cloister and 500 in The Unlit Priory. The level that counts is the one you enter with. Above the limit you can still finish the run, but the chest stays shut. The dungeon window shows the limit.

### The mechanism before the boss

Each generated dungeon asks for one thing of its own on the way to the boss. The objectives panel shows how far you are.

- **The Dim Cellars:** light three cold braziers. Each one calls monsters.
- **The Sporebound Cloister:** break three totems that heal the monsters near them.
- **The Unlit Priory:** carry the flame from its source to three hearths. It goes out after 60 seconds, and you can take it again.
- **The Hollow Vault:** pull three coloured levers in the order said at the entry. A wrong one hurts and resets them all.
- **The Marrow Crypts:** stand by each of three bone seals until it breaks, 18 seconds in all. Two waves of monsters come.
- **The Iron Crucible:** shut three valves in rooms where the floor burns. Step off the marked ground.
- **The Fallen Sanctum:** find and kill two Keybearers, tougher pack leaders with the halves of the key.
- **The Pyre Throne:** optional. Each of three altars you break before the boss wakes takes a tenth of its health.

No run gets stuck: once 85% of the monsters are dead, 120 seconds with no progress in the mechanism make the gate give way by itself. More kills and mistakes do not start the wait again. The Weekly Challenge has no mechanism.

## The Infinity Tower

The [Infinity Tower](wiki:dungeon:tower) is a climb from floor to floor, with waves and boss floors. Each floor is worth {{tower.pointsPerFloor}} points. Tower seasons last {{tower.seasonDays}} days, with milestone rewards and chests for the top three.

## The Ember Descent

::: if descent.on
[{{descent.name}}](wiki:dungeon:descent) is a roguelike run: generated rooms, a boon to pick after each room and a boss at the end. For 1 to {{descent.maxPlayers}} players from level {{descent.minLevel}}. There is one free run a day and a weekly run with its own leaderboard.
::: end
