# UI revamp audit

Base for the window-by-window UI/UX revamp. Read-only audit: no UI file changed.
Snapshot of `client/overlay/modules` on 2026-12-07.
Numbers come from a parse of every overlay `.otui` file. Base-tree windows are listed apart (section 1.13).

Counts at a glance:

| What | Count |
|---|---|
| Overlay modules | 203 (5 `test_*`) |
| Modules with an `.otui` | 130 |
| `.otui` files parsed | 169 |
| Top-level style blocks | 868 (764 `Name < Base` styles, 104 instances) |
| Window blocks (any `*Window` chain) | 137 outside the theme |
| Distinct window sizes | 125 of 137 |
| Windows with a `$mobile` rule | 55 of 137 |
| Hub menu | 6 hubs, 26 tabs, 109 cards |
| Extra routes to windows | 12 Alt hotkeys, dock (5 tabs), Ctrl+K search, text menu, NPC, server push |
| Extended opcodes used by UI modules | 106 |

Legend for the tables: **Opens** is the hub path (Hub > Tab > Card), a hotkey, an NPC or the server.
**M** is "has a `$mobile` rule". **Frame; styles** is the direct base and the most used non-generic child styles.
Sizes are logical pixels. `fill` means anchored to its parent, `auto` means sized at run time.

---

## 1. Inventory

### 1.1 Login and character list

| Window (id) | Module / file | Opens | Size | M | Frame; styles |
|---|---|---|---|---|---|
| Login scene, sign-in panel | client_chaos_login / login.otui | client start | full screen; button 140x26, press bar 336x39 | no | UIWidget; ChaosLoginButton, ChaosLoginButtonRed, ChaosLoginLink |
| Google / Discord buttons | client_chaos_sociallogin (Lua only) | login panel | n/a | n/a | added in Lua to the login panel |
| Character select (`chaosCharSelect`) | client_chaos_charselect / charselect.otui | after login | fill | no | UIWidget; ChaosCharCard (h 60) |
| Create a character (`chaosCreateCharacter`) | client_chaos_charselect / charselect.otui | char select button | 700x470 | no | ChaosStaticMainWindow; ChaosTabButton, ChaosTextEdit, ChaosComboBox |
| GAME DATA (`chaosFirstStartPanel`) | client_chaos_firststart / firststart.otui | Android first start | 460x292 | no | ChaosWindow; ChaosProgressBar |
| CLIENT UPDATE (`chaosUpdatePanel`) | client_chaos_updater / updater.otui | client start | 440x202 | no | ChaosWindow; ChaosProgressBar |
| Base login / character list fallback | base client_entergame (patched) | when Chaos login fails | base | base | base MainWindow |

### 1.2 HUD and game screen

| Element (id) | Module / file | Opens | Size | M | Frame; styles |
|---|---|---|---|---|---|
| Menu bar (`chaosMenuBar`) | client_chaos_topbar / topbar.otui | always | 120x36 (grows) | yes | UIWidget; ChaosMenuButton, ChaosHubBadge 32x32 |
| Hub window (`chaosHubWindow`) | client_chaos_topbar / topbar_hub.otui | hub badge | 780x262 | yes | ChaosWindow; ChaosHubTab 96x24, ChaosHubCard 182x68 |
| Hub search (`chaosHubSearch`) | client_chaos_topbar / topbar_hub.otui | Ctrl+K | 780x262 | yes | ChaosWindow; ChaosHubSearchBox, ChaosHubResults |
| Phone menu | client_chaos_topbar / topbar.otui | phone | 50 wide popup, rows 32 | no | PopupScrollMenu |
| Unlock window (`chaosUnlockWindow`) | client_chaos_topbar / topbar.otui | new unlock | 480x100 | no | UIWidget; ChaosMenuButton |
| Character plate (`chaosHud`) | game_chaoshud / chaoshud.otui | always | 300x96 | no | UIWidget; ChaosHudFill, ChaosHudText, skin/hud_* |
| Central hotbar (`chaosHotbar`) | game_hotbar / hotbar.otui | action bar layout | fill | no | UIWidget; ChaosHotbarPart, ChaosHotbarButton 22x22, ChaosHotbarKey 30x14 |
| Liquid orbs | game_shaderfx / shaderfx.otui | hotbar end caps | 76x76 | no | ChaosOrb |
| Side dock (`chaosDock`) | game_chaosdock / chaosdock.otui | Layout options; Alt+D, Alt+I/Q/A | 178xauto | yes | UIWidget; ChaosDockTab 32x30, ChaosDockSub 84x20 |
| Chat placement grips | game_chatpanel / chatpanel.otui | always | grips 6 wide, handle 64x14 | no | UIWidget |
| Floating chat (`chaosFloatChat`) | game_floatchat / floatchat.otui | action bar layout; Ctrl+Shift+C | 380x150 | no | UIWidget; ChaosFloatTab (h 20) |
| Buff bar (`buffBar`) | game_buffbar / buffbar.otui | always | 290x26, icons 26x26 | no | UIWidget; BuffBarIcon |
| Cast bar | game_castbar / castbar.otui | cast-time spell | 152x16; others 110x14 | no | UIWidget; CastBarFill |
| Town Portal cast bar | game_townportal / townportal.otui | Town Portal | 220x18 | no | ChaosProgressBar |
| Energy shield (`energyShieldBar`) | game_energyshield / energyshield.otui | opcode 224 | 168x12 | no | UIWidget |
| Monk chi (`monkChiHud`) | game_monkchi / monkchi.otui | Monk, opcode 247 | 150x40, pips 18x18 | no | ChaosPanelDark; ChiPip |
| Monster bar (`monsterBar`, `monsterBarMech`) | game_monsterbar | target, opcode 125 | 420x90; 344x18 | no | Panel; MonsterBarFill, MonsterBarPlate |
| Party frames (`partyFrames`) | game_partyframes / partyframes.otui | in a party | 200x24 + 200x44 a member | no | UIWidget; PartyFrame, PartyBar |
| Task tracker (`bestiaryTracker`) | game_bestiary / tracker.otui | Adventure > Tasks > Task Tracker | 210xauto | no | ChaosPanelDark |
| Quest tracker (`goalsTracker`) | game_goals / tracker.otui | Adventure > Tasks > Quest Tracker | 220xauto | no | none: text over the map (owner 2026-12-23) |
| DPS meter (`dpsMeter`) | game_dpsmeter / dpsmeter.otui | Hunt > Records > DPS Meter | 236x200 | no | UIWidget; DpsMiniButton (h 14), DpsSegCombo |
| Trainer DPS (`trainerDps`) | game_trainerdps / trainerdps.otui | near a training monster | 260x330 | yes | UIWidget; TrainerStat |
| Bot HUD (`ChaosBotHud`) | game_helperhud / helperhud.otui | Helper > Tools > Bot HUD | 520x120 | no | Panel; ChaosBotHudCard |
| Rift HUD (`riftHud`) | game_rift / rift.otui | in a rift, opcode 228 | 230xauto | no | ChaosPanelDark; RiftHudLabel |
| Dungeon objectives | game_dungeons / killcounter.otui, challenge.otui | in a dungeon | 305x235; 280x64 | no | Panel; ObjectiveCheckBox |
| Tower panel | game_infinitytower / towerpanel.otui | in the tower | 290x124 | no | UIWidget; CheckBox |
| Descent HUD (`descentHud`) | game_descent | in a run | 240xauto | no | ChaosPanelDark |
| Raid HUD, callout (`raidHud`, `raidCallout`) | game_raid | in the raid | 250xauto; 640x26 | no | ChaosPanelDark; UILabel |
| Arena HUD (`arenaHud`) | game_arena / arenahud.otui | in a match | 420x118 | no | UIWidget |
| Battleground HUD (`battlegroundHud`) | game_battleground | in a match | 440x132 | no | UIWidget |
| Marches HUD (`pvpZoneHud`) | game_pvpzone | in the zone | 320xauto | no | ChaosPanelDark |
| Siege HUD (`siegeHud`) | game_siege / siegehud.otui | in a siege | 250xauto | no | ChaosPanelDark |
| Invasion HUD, mini-event HUD | game_invasion | opcode 251 | 270xauto; 250xauto | no | ChaosPanelDark |
| Map overlay, strip (`mapOverlay`, `mapOverlayStrip`) | game_mapoverlay | Hunt > Map > Map Overlay | fill; 336x44 | no | UIWidget; MapOverlayStripButton 22x20 |
| Minimap dots | game_minimapdots | always | 3x3 dots | no | UIWidget |
| Tile timers | game_tileoverlays | Options | 66x20 | no | UIWidget |
| Place marks | game_placemarks | Options | label h 15, glyph 18x18 | no | UILabel |
| Ground loot labels | game_groundlabels | always | text | no | UILabel |
| Quest guide wisp | game_questguide | quest step | 24x24, arrows 16x16 | no | UIWidget |
| Server save timer, overlay | game_savewatch | opcode 175 | 230x20; fill | yes | UILabel; UIWidget |
| Candlemarks counter | game_candlemarks | always, right of the bar | h 22 | no | UIButton |
| Cooldown flash, scene fade, weather | game_visualfx, game_chaosweather | always | fill | no | UIWidget |
| Base HUD in use | base game_interface, game_actionbar, game_console, game_healthinfo / healthcircle | always | base | base | base styles, reskinned images |

### 1.3 Inventory and equipment

| Window (id) | Module / file | Opens | Size | M | Frame; styles |
|---|---|---|---|---|---|
| Inventory panel (`bagPanelWindow`) | game_bagpanel / bagpanel.otui | Hero > Character > Inventory; dock Alt+I | fill x 340 | yes | MiniWindow; BagPanelCell 34x34, BagPanelTab 34x20, BagPanelMini 20x18 |
| Loot Bag (`pouchesWindow`) | game_pouches / pouches.otui | Loot Bag right-click | 420x452 | no | ChaosMainWindow; PouchCheck 16x16, ChaosComboBox |
| Supply Stash | game_stash / stash.otui | Trade > Shop > Supply Stash | 760x470 | no | ChaosMainWindow; InnerPanel, stock TextEdit, ComboBox |
| Retrieve Items (`ConfirmWindow`) | game_stash / stash_confirm.otui | stash | 280x180 | no | MiniMainWindow; Item |
| Find my item (`stashFindWindow`) | game_stash / stash_find.otui | Ctrl+Shift+F | 440x470 | yes | ChaosMainWindow; ChaosTextEdit |
| Stash progress (`ConfirmWindow`) | game_stash / stash_progress.otui | stash | 180x30 | no | UIWindow |
| Tidy button | game_containertidy | container title | 12x12 | no | UIButton |
| Item tooltip | game_itemtooltip / item_tooltip.otui | hover, opcode 242 | 320 wide, grows | no | UIWidget; ItemTooltipTag, ItemTooltipChip |
| Loadouts (`loadoutsWindow`) | game_loadouts | Hero > Build > Loadouts | 700x540 | no | ChaosMainWindow; ChaosTitlePlate, ChaosPanelDark |
| Containers, skills, base inventory | base game_containers, game_skills, game_inventory | base | base | base | base MiniWindow |

### 1.4 Combat and spells

| Window (id) | Module / file | Opens | Size | M | Frame; styles |
|---|---|---|---|---|---|
| Spellbook (`spellbookWindow`) | game_spellbook | Hero > Character > Spellbook; Alt+S; dock | 640x460 | no | ChaosMainWindow; SpellbookLegend, ChaosComboBox |
| Upgrades tab, Form picker | game_spellranks / spellupgrades.otui | Spellbook tab | in Spellbook | yes | SpellFormButton (h 22) |
| Spell Supports (`supportsWindow`) | game_spellsupports | Hero > Build > Spell Supports; dock | 760x616 | yes | ChaosMainWindow; ChaosPanelDark, ChaosPanel |
| Helper (`helperWindow`) | game_helper / styles/helper.otui | Hunt > Hunting > Helper | 640x600 | yes | ChaosMainWindow; ChaosHelperTab, ChaosHelperHeading, ChaosHelperHint; 718 lines |
| Helper support tab | game_helpersupport / supportspells.otui | Helper tab | in Helper | yes | list rows |
| Hunt Tracker (`huntWindow`) | game_hunt | Hunt > Hunting > Hunt Tracker; Alt+H | 440x560 | yes | ChaosMainWindow; ChaosPanelDark, ChaosPanelHighlight |
| Combat Log (`dpsDetails`) | game_dpsmeter | DPS meter button | 640x470 | no | ChaosMainWindow; DpsTabButton (h 14) |
| Death Recap (`deathRecapWindow`) | game_deathrecap | Hunt > Records > Death Recap; on death | 680x520 | no | ChaosMainWindow; ChaosPanelHighlight |
| Nemesis (`nemesisWindow`) | game_nemesis | Hunt > Records > Nemesis | 380x400 | no | ChaosMainWindow; ChaosBloodLabel |
| Inspect Monster (`monsterInspectWindow`) | game_monsterinspect | right-click monster | 480x520 | no | ChaosMainWindow; ChaosCloseX |
| Bestiary (`bestiaryWindow`) | game_bestiary | Hunt > Hunting > Bestiary; Alt+B; Kill Tasks | 840x590 | yes | ChaosMainWindow; BestiaryTab 120x24, BestiaryCategory (h 22) |
| Charms (`charmsWindow`) | game_charms | Hero > Build > Charms | 640x520 | no | ChaosMainWindow; ChaosTitlePlate |
| Deck of Cards (`cardDeckWindow`) | game_carddeck | Hero > Build > Deck of Cards | 900x540 | no | ChaosMainWindow; 6 combo boxes |
| Chaos Pact (`pactWindow`) | game_pact | Hero > Build > Chaos Pact | 640x670 | yes | ChaosMainWindow; ChaosTitlePlate |
| Battle List, base spell list, base analyser | base game_battle, game_tibia_spelllist, game_analyser | Hunt > Hunting; fallbacks | base | base | base MiniWindow |

### 1.5 Progression trees

| Window (id) | Module / file | Opens | Size | M | Frame; styles |
|---|---|---|---|---|---|
| Passive Tree | game_passivetree / passivetree.otui | Hero > Character > Passive Tree; Alt+P | full screen UIWindow | yes | UIWindow; TreeButton, ToolbarButton, TreeComboBox 179x25; 22 off-palette colours |
| Auto build (`autoBuildWindow`) | game_passivetree / autobuild.otui | tree toolbar | 420x410 | no | ChaosWindow; ChaosComboBox |
| Save to a loadout slot | game_passivetree / autobuildslot.otui | Auto build | 400x250 | no | ChaosWindow |
| Build Code (`buildShareWindow`) | game_passivetree / buildshare.otui | tree toolbar | 400x410 | no | ChaosWindow; ChaosTextEdit |
| Mastery (`masteryWindow`) | game_passivetree / mastery.otui | mastery node | 460x250 | yes | ChaosWindow; MasteryEffectButton |
| Paragon (`paragonWindow`) | game_passivetree / paragon.otui | tree toolbar | 470x548 | yes | ChaosWindow |
| Paragon Mastery | game_passivetree / paragonmastery.otui | Paragon | 520x470 | no | ChaosWindow |
| Stats (`statInfoWindow`) | game_passivetree / statinfo.otui | tree toolbar | 420x440 | no | ChaosWindow |
| Trending Builds (`trendsWindow`) | game_passivetree / trends.otui | tree toolbar | 440x432 | no | ChaosWindow |
| Vocation Trials (`trialsWindow`) | game_passivetree / trials.otui | tree toolbar | 780x650 | yes | ChaosWindow; TrialCard 327x136 |
| Rift Atlas (`riftAtlasWindow`) | game_riftatlas | Adventure > Rifts > Rift Atlas / Waystone Atlas | 980x620 | yes | ChaosMainWindow; RiftAtlasZoomButton 26x22 |
| Achievements (`achievementsWindow`) | game_achievements | Hero > Character > Achievements | 720x620 | yes | ChaosMainWindow; AchievementCategory |
| Collection Log (`collectionLogWindow`) | game_collectionlog | Hunt > Records > Collection Log | 760x500 | yes | ChaosMainWindow; ChaosCloseX |
| Next Goals (`goalsWindow`) | game_goals / goals.otui | Adventure > Journey > Next Goals | 880x600 | yes | ChaosMainWindow; GoalRow (h 84) |
| Main Quest (`mqWindow`) | game_goals / mainquest.otui | Adventure > Journey > Main Quest; dock Alt+Q | 760x500 | yes | ChaosMainWindow; MQChapterButton |
| Goal Board (`goalBoardWindow`) | game_goalboard | Adventure > Tasks > Goal Board | 460x420 | no | ChaosMainWindow |

### 1.6 Crafting

| Window (id) | Module / file | Opens | Size | M | Frame; styles |
|---|---|---|---|---|---|
| Crafting Bench (`craftingWindow`) | game_crafting / crafting.otui | Trade > Shop > Crafting Bench; Alt+C; Salvage | 700x664 | yes | ChaosMainWindow; CraftRecipeRow, CraftWrapLabel; 417 lines |
| Forge (`forgeWindow`) | game_crafting / forge.otui | Bench button | 900x536 | no | ChaosMainWindow; ForgeCard, ForgeLabel; 504 lines |
| Crafting Guide (`craftGuideWindow`) | game_crafting / craftguide.otui | Bench button | 620x560 | yes | ChaosMainWindow; ChaosTabButton |
| Crafting Table (`craftingTableWindow`) | game_craftingtable | table on the map, opcode 91 (card dropped) | 860x600 | yes | ChaosMainWindow; CraftTableTab, CraftTableFilter 78x22 |
| Recipe Cube (`craftCubeWindow`) | game_craftcube | Trade > Craft > Recipe Cube | 560x440 | no | ChaosMainWindow; CraftCubeSlot |
| Professions (`professionsWindow`) | game_professions | Trade > Craft > Professions | 820x580 | yes | ChaosMainWindow; ChaosTitlePlate |
| Orb Exchange (`orbExchangeWindow`) | game_orbexchange | Trade > Craft > Orb Exchange; Market button | 900x600 | yes | ChaosMainWindow; OrbxDim, OrbxHead; 466 lines |
| Unveil (`unveilWindow`) | game_unveil | use Orb of Unveiling, opcode 196 | 660x352 | no | ChaosMainWindow; UnveilCard 200x196 |
| Altar of Embers (`altarWindow`) | game_altar | step on an altar, opcode 161 | 440x340 | no | ChaosMainWindow; AltarDeal |

### 1.7 Economy, loot and store

| Window (id) | Module / file | Opens | Size | M | Frame; styles |
|---|---|---|---|---|---|
| Market (`chaosMarketWindow`) | game_market | Trade > Shop > Market; Alt+E; dock Shop | 900x600 | yes | ChaosMainWindow; 19 buttons, 11 combos, MarketText*; 1079 lines |
| Shop (`shopWindow`) | game_shop / shop.otui | Store pin on the bar; dock Shop | 960x530 | yes | **MainWindow** (base); ShopCard 168x68, ShopChip 108x18 |
| Donate - Chaos Coins (`payWindow`) | game_shop / pay.otui | Shop | 580x560 | yes | **MainWindow**; stock TextEdit |
| Gift an Offer (`giftOfferWindow`) | game_shop / giftoffer.otui | Shop | 300x170 | no | **MainWindow** |
| Gift Chaos Coins (`transferWindow`) | game_shop / transfer.otui | Shop | 280x240 | no | **MainWindow**; SpinBox |
| Pay toast | game_shop / pay.otui | payment state | 440x92 | no | UIWidget |
| Bank (`amountWindow`) | game_bank | Trade > Shop > Bank; banker | 330x215 | no | **MainWindow**; CustomTabButton |
| Bank amount (`bankAmountWindow`) | game_bank | Bank buttons | 290x186 | no | **MainWindow**; stock TextEdit |
| NPC Trade (`tradeWindow`) | game_npctradewindow | NPC trade | 720x480 | yes | ChaosWindow; TradeCard, TradeChip 60x22 |
| Sell all (`tradeSellAllWindow`) | game_npctradewindow | NPC Trade | 480x440 | yes | ChaosWindow; ChaosPrimaryButton |
| The Gambler (`gambleWindow`) | game_gamble | NPC only | 690x610 | yes | ChaosMainWindow; GambleCell 152x102 |
| Conquest Vendor (`conquestWindow`) | game_conquest | NPC only | 720x560 | yes | ChaosMainWindow |
| Candlemarks (`candlemarkWindow`) | game_candlemarks | NPC only; bar counter | 640x400 | no | ChaosMainWindow; CandlemarkRow |
| Item Finder (`itemFinderWindow`) | game_itemfinder | Trade > Finder > Item Finder | 820x580 | yes | ChaosMainWindow; ItemFinderText |
| Auto Loot | game_autoloot / loot.otui | Hunt > Loot > Auto Loot | 450x325 | no | **MainWindow**; stock separators, stock TextEdit |
| Loot Filter (`lootFilterWindow`) | game_lootfilter | Hunt > Loot > Loot Filter | 1000x540 | yes | ChaosMainWindow; LootFilterPreset 104x22 |
| Auto Seller (`autoSellerWindow`) | game_pouches / autoseller.otui | Hunt > Loot > Auto Seller | 460x448 | no | ChaosMainWindow; AutoSellerRarityCheck 72x20 |
| Referral (`referralWindow`) | game_referral | Social > Community > Referral | 560x540 | no | ChaosMainWindow; ChaosTitlePlate |
| Loot Splitter (`lootSplitter`, `advancedOptionsWindow`) | base game_lootsplitter (base patch 0244) | Hunt > Loot > Loot Splitter | 560x400 | yes | ChaosKitMainWindow; kit X, ChaosKitCard |

### 1.8 Social, guild and party

| Window (id) | Module / file | Opens | Size | M | Frame; styles |
|---|---|---|---|---|---|
| Guild (`guildWindow`) | game_guild | Social > People > Guild; Alt+G | 620x600 | yes | ChaosMainWindow; GuildTab |
| Guild Wars (`guildWarWindow`) | game_guildwar | Adventure > War > Guild Wars | 660x620 | yes | ChaosMainWindow; GuildWarTab |
| Party Finder (`partyFinderWindow`) | game_partyfinder | Hunt > Hunting > Party Finder; Alt+L | 720x560 | yes | ChaosMainWindow; 13 combos, 6 edits; 469 lines |
| Party Finder toast | game_partyfinder | server | 340x64 | no | ChaosPanelHighlight |
| Group Queue (`groupQueueWindow`) | game_groupqueue | Hunt > Group > Group Queue | 500x470 | no | ChaosMainWindow; GqArenaButton |
| Ready Check (`groupQueueCheck`) | game_groupqueue | server | 340x170 | no | ChaosMainWindow; no close (allowed) |
| Party Frames settings (`partyFramesSettings`) | game_partyframes | Hunt > Group > Party Frames | 310x360 | no | ChaosMainWindow; ChaosCheckBox |
| Invite to party (`partyInviteWindow`) | game_partyframes | frame menu | 280x130 | no | ChaosMainWindow; no close |
| Party invitation (`partyInvitedWindow`) | game_partyframes | server | 320x150 | no | ChaosMainWindow; no close (allowed) |
| Mentors (`mentorWindow`) | game_mentor | Social > People > Mentors | 680x580 | yes | ChaosMainWindow; MentorTab, MentorPage; 344 lines |
| Want a mentor? (`mentorOfferWindow`) | game_mentor | popup queue | 380x200 | no | ChaosMainWindow; no close (allowed) |
| Inspect Player (`playerInspectWindow`) | game_playerinspect | Social > People > Inspect Player; right-click | 660x530 | no | ChaosMainWindow; InspectHeadLine |
| Community (`communityWindow`) | game_community | Social > Community > Community | 720x600 | yes | ChaosMainWindow; CommunityStageChip 166x58 |
| The Great Brazier (`brazierWindow`) | game_community / brazier.otui | Community | 340x276 | no | ChaosMainWindow |
| Leaderboards (`leaderboardWindow`) | game_leaderboard | Social > Community > Leaderboards | 620x560 | yes | ChaosMainWindow; 3 tab styles (h 20-24) |
| Factions (`factionsWindow`) | game_factions | NPC only | 820x590 | yes | ChaosMainWindow; ChaosTabButton |
| Report Player (`reportWindow`) | game_antibot | System > Support > Report a Player | 380x350 | no | ChaosMainWindow; ChaosMultilineTextEdit |
| Report a Bug (`BugReportWindow`) | base game_bugreport (base patch 0244) | System > Support > Report a Bug; key Open Bugreport | 400x368 | yes | ChaosKitDialog; ChaosKitRow |
| VIP List, Party list | base game_viplist, game_party_list | Social > People; Hunt > Group | base | base | base MiniWindow |

### 1.9 Quests, codex and help

| Window (id) | Module / file | Opens | Size | M | Frame; styles |
|---|---|---|---|---|---|
| Codex (`codexWindow`) | game_codex | System > Basics > Codex; Alt+K | 940x620 | yes | ChaosMainWindow; CodexText |
| Help (`helpWindow`) | game_helpsearch | System > Basics > Help Search; Alt+F | 560x470 | no | ChaosMainWindow; HelpResult |
| How it works (`howWindow`) | game_howitworks | ? button (HowButton 22x20) in feature windows | 520x440 | no | ChaosMainWindow |
| Info & Services (`chaosInfoWindow`) | game_chaosinfo | 7 cards: Character Info, Services, Rifts, Events, House, Ancestral Store, Server Info | 690x450 | no | ChaosMainWindow; ChaosInfoPageButton, ChaosMultilineTextEdit |
| Chronicle (`chronicleWindow`) | game_chronicle | System > Library > Chronicle | 820x580 | yes | ChaosMainWindow; ChronicleText |
| Patch Notes (`patchNotesWindow`) | game_patchnotes | System > Library > Patch Notes | 780x560 | yes | ChaosMainWindow; ChangelogFilter 86x22 |
| Conversation (`npcTalkWindow`) | game_npctalk | NPC menu > Talk | 480x480 | yes | ChaosWindow; NpcTalkChip, NpcTalkQuick |
| Bounty Board (`bountyWindow`) | game_bounty | Adventure > Journey > Bounty Board | 640x500 | no | ChaosMainWindow; BountyTab |
| Welcome back (`recapWindow`) | game_recap | login, opcode 177 | 380x360 | yes | ChaosMainWindow |
| Quest Log (`questLogWindow`), Quest Tracker | base game_questlog (base patch 0244) | Adventure > Journey; dock Alt+Q | 800x560 | yes | ChaosKitMainWindow; kit X, ChaosKitRow, empty state; tracker: base MiniWindow |

### 1.10 Events and content windows

| Window (id) | Module / file | Opens | Size | M | Frame; styles |
|---|---|---|---|---|---|
| Dungeons (`dungeonsWindow`) | game_dungeons | Adventure > Journey > Dungeons; Alt+J | **1219x720** | yes | ChaosMainWindow; DungeonCard 156x168, DifficultyButton 116x136; 663 lines |
| Infinity Tower | game_infinitytower | Adventure > Trials > Infinity Tower; Ctrl+Shift+N | 1000x572 | yes | **NewHeadlessWindow** (base); TextList |
| Ember Descent info, offer, shop | game_descent | Adventure > Trials > Ember Descent | 530x372; 640x400; 420x330 | no | ChaosMainWindow / ChaosStaticMainWindow; DescentCard 180x248 |
| The Ashen Sepulchre (`raidWindow`) | game_raid | Adventure > Trials > Raid | 660x500 | no | ChaosMainWindow; RaidTab, RaidBossTab |
| Boss Spawns (`bossSpawnsWindow`) | game_bossspawns | Adventure > Trials > Boss Spawns | 700x560 | yes | ChaosMainWindow |
| Waystone Device (`waystoneWindow`) | game_waystone | use a waystone, opcode 202 | 380x506 | no | ChaosMainWindow |
| Arena (`arenaWindow`) | game_arena | Adventure > War > Arena | 600x534 | no | ChaosMainWindow; ArenaModeCard |
| Battleground, Scoreboard | game_battleground | Adventure > War > Battleground | 660x540; 640x480 | no | ChaosMainWindow; BgTab 130x24, BgCard 146x96 |
| Scorched Marches, confirm | game_pvpzone | Adventure > War > Scorched Marches | 600x520; 460x360 | no | ChaosMainWindow; PzText |
| Guild Siege (`siegeWindow`) | game_siege | Adventure > War > Guild Siege | 580x580 | yes | ChaosMainWindow |
| Realm War (`realmWarWindow`) | game_realmwar | Adventure > War > Realm War (feature OFF on live) | 780x540 | yes | ChaosMainWindow; RealmWarPage |
| Upcoming Events (`invasionWindow`) | game_invasion | server; Events info page | 470x270 | no | ChaosMainWindow |
| Event Schedule | game_event / event.otui | server (client_manager) | 1010x705 | yes | ChaosMainWindow; compat CardPanel, MiniWindowPanelTopBar, InnerPanel |
| Choose Your Disguise (`hideSeekDisguiseWindow`) | game_event | server | 320x410 | no | ChaosMainWindow; **no close** |
| Event warning (`eventWarn`), event tooltip | game_event | server | 240x100; 330x300 | no | UIWindow; UIWidget |
| Season (`seasonWindow`), Join the season | game_season | Adventure > Season > Season | 660x540; 500x360 | no | ChaosMainWindow |
| Season Pass (`seasonPassWindow`) | game_battlepass | Adventure > Season > Season Pass | 760x560 | yes | ChaosMainWindow; PassTab, PassPage |
| Daily Reward | game_daily | Adventure > Journey > Daily Reward | 549x484 | no | **MainWindow** (base); GetItems (MiniPanel) |
| Weekly Chest (`weeklyChestWindow`) | game_weeklychest | Adventure > Season > Weekly Chest | 420x486 | no | ChaosMainWindow |
| Ember Cache (`emberCacheWindow`) | game_embercache | Adventure > Season > Ember Cache | 400x560 | yes | ChaosMainWindow |
| Hideout (`hideoutWindow`), place bar | game_hideout | Hero > Home > Hideout | 720x500; 480x54 | no | ChaosMainWindow; 10 buttons, 8 scroll parts |

### 1.11 Settings and options

| Window (id) | Module / file | Opens | Size | M | Frame; styles |
|---|---|---|---|---|---|
| Options | base client_settings (114 patch hunks over 0056-0230) | System > Basics > Options | base | base | base NOptionButton 115 wide, verdana-9px-bold |
| Options in RmlUi | client_chaos_rmloptions (Lua + RCSS) | with CHAOS_RMLUI | n/a | n/a | RmlUi |
| Hotkeys | base game_hotkeys | System > Basics > Hotkeys | base | base | base |
| Accessibility (`accessWindow`) | client_chaos_access | System > Settings > Accessibility | 400x300 | no | ChaosMainWindow; AccessSwatch |
| Game Sound (`chaosSoundWindow`) | game_chaossound | System > Settings > Sound | 420x600 | yes | ChaosMainWindow; ChaosSoundCheck 16x16 |
| Drop Feed (`chaosDropFeedWindow`) | game_dropfeed | System > Settings > Drop Feed | 420x200 | no | ChaosMainWindow; 1 combo |
| Buff Bar (`buffBarSettings`) | game_buffbar | System > Settings > Buff Bar | 300x182 | no | ChaosMainWindow |
| Damage Numbers (`damageScatterWindow`) | game_damagescatter | Options > Graphics | 320x186 | no | ChaosMainWindow |
| Ground Labels (`groundLabelsWindow`) | game_groundlabels | Options > Interface | 400x390 | no | ChaosMainWindow; GroundLabelsCheck 16x16 |
| Loot Beams (`lootBeamsWindow`) | game_lootbeams | Options > Graphics | 420x440 | no | ChaosMainWindow; LootBeamsCheck 16x16 |
| Map Markers (`mapMarkerSettings`) | game_mapmarkers | Hunt > Map > Map Markers | 320x528 | no | ChaosMainWindow; MapMarkerCheck 16x16 |
| Map Overlay (`mapOverlaySettings`) | game_mapoverlay | Hunt > Map > Map Overlay Settings | 330x396 | no | ChaosMainWindow; MapOverlayStepButton 22x20 |
| Layout options (`chaosLayoutOptions`) | game_hotbar | Options menu entry | 500x522 | no | ChaosMainWindow; 2 combos |
| Performance (`chaosPerfWindow`) | client_chaos_perf | System > Developer > Performance; Ctrl+Alt+F9 | 380x330 | no | ChaosWindow |
| Credits (`creditsWindow`) | client_chaos_credits | System > Support > Credits | 620x560 | yes | ChaosMainWindow |
| Administration (`adminWindow`) | game_admin | System > Staff; Ctrl+Shift+F12 | 900x620 | yes | ChaosWindow; AdminCategoryButton, own ChaosButton override |
| Console, DAT Offset Studio | client_terminal (stub), base game_offsets | System > Developer (Console); System > Staff, staff only (DAT Offset Studio, 2026-12-10) | base | base | base |
| Look and feel | client_chaos_theme skin menu, game_chaosuiscale, client_chaos_uifade | Options > Interface / Graphics | n/a | n/a | Lua only |

### 1.12 Look and style

| Window (id) | Module / file | Opens | Size | M | Frame; styles |
|---|---|---|---|---|---|
| Customise Character (`customiseWindow`) | game_outfitextras | Hero > Style > Outfit | 880x690 | yes | ChaosMainWindow; CustomiseLayerCheck 80x20, look preview |
| Transmog (`transmogWindow`) | game_transmog | Hero > Style > Transmog | 780x500 | no | ChaosMainWindow; look preview |
| Cosmetics (`cosmeticsWindow`) | game_cosmetics | Hero > Style > Cosmetics | **1100x500** | yes | ChaosMainWindow; look preview |
| Pets (`petsWindow`) | game_pets | Hero > Style > Pets | 870x470 | no | ChaosMainWindow; ChaosProgressBar |
| Portal Style (`portalStyleWindow`) | game_townportal | Hero > Home > Portal Style | 620x430 | no | ChaosMainWindow |
| Look preview panel | game_lookpreview | inside the three above | fill | no | ChaosPanelDark; LookPreviewTurnButton 28x22 |
| Name Shaders (`nameShaderWindow`) | game_nameshaders | **unreachable**: autoload false, opcode 96 has no server | 420x500 | no | MainWindowTopBar (compat shim) |

### 1.13 Notifications, toasts, popups, tooltips

| Element (id) | Module / file | Opens | Size | M | Frame; styles |
|---|---|---|---|---|---|
| Notification panel (`notificationPanel`) | game_chaosnotify / notifications.otui | Social > Community > Notifications; server toasts | 400x140 | no | Panel; 9 off-palette colours |
| Toast buttons | game_chaosnotify / notifications.otui (toastbuttons.otui merged, batch 1) | toasts | 80x24 | no | ChaosToastAccept < ChaosKitPrimaryButton, ChaosToastDecline < ChaosKitButton |
| Popup queue | client_chaos_popupqueue (Lua) | centre popups wait their turn | n/a | n/a | holds mentor offer, survey, Helper "new spell" |
| A quick survey (`surveyWindow`) | game_chaossurvey | server, level 20 and 50 | 400x436 | no | ChaosStaticMainWindow; no close |
| Presence Check (`presenceCheckWindow`) | game_antibot | server | 400x290 | no | ChaosStaticMainWindow; no close (allowed) |
| Unlock window | client_chaos_topbar | new unlock | 480x100 | no | UIWidget |
| Party Finder toast, Pay toast | game_partyfinder, game_shop | server | 340x64; 440x92 | no | ChaosPanelHighlight; UIWidget |
| Raid callout | game_raid | boss phase | 640x26 | no | UILabel |
| Tooltips | client_chaos_theme (skin/tooltip, setExtendedTooltip), game_itemtooltip, game_chatlinks, game_event tooltip | hover | grows | no | 4 different tooltip looks |
| Base text messages, modal dialogs | base game_textmessage, game_modaldialog (patched 0215) | server | base | base | base |

### 1.14 Mobile layout

| Piece | Module | What it does |
|---|---|---|
| Phone zoom | game_chaosuiscale | interface about 1170x540 on a 1080-high phone (PHONE_W 960, PHONE_H 540) |
| Screen fit | client_chaos_screenfit | a window larger than the screen scrolls; opens centred (O572) |
| First start | client_chaos_firststart | data download screen |
| Phone menu | client_chaos_topbar | ChaosMobileMenu popup, rows 32 high |
| Walk pad | game_walkpad | movable pad |
| Touch scroll | game_touchscroll | swipe scrolls lists (base patch 0184) |
| Bigger bag cells | game_mobilebag | container cells |
| HUD off | game_mobilehud | bottom hotkey bars off by default |
| `$mobile` rules | 55 windows | 43 of the 44 windows over 960x540 have one; HUD panels have none |

---

## 2. The design system as it is

### 2.1 Tokens that exist

| Token | Where | State |
|---|---|---|
| Palette | `client_chaos_theme/styles.otui` header, mirrored in `ChaosTheme.palette` | 13 hex values; OTUI has no variables |
| Skins | `data/skins/{forge,abyss}` + classic; `skin_core.lua` | image swap only; colours in `.otui` do not follow a skin |
| Window 9-slice | `/images/chaos/window`, border 18, top 34, padding 38/16/16/16 | one frame for ChaosWindow |
| Ornaments | `&chaosOrnate`, `&chaosTitleY` in chaos_theme.lua | corners and crest drawn in Lua |
| Base reskin | `gen_ui_reskin.py`, `RESKIN_FILES.txt` | base textures recoloured; base layout kept |
| Base text colours | base patch 0013 | parchment tones |

### 2.2 Window frames

| Frame | Uses | Note |
|---|---|---|
| ChaosMainWindow | 101 | the default |
| ChaosWindow | 18 | not centred; passive tree subwindows, NPC talk, trade, admin |
| MainWindow (base) | 8 | Shop x4, Bank x2, Daily, Auto Loot |
| ChaosStaticMainWindow | 4 | create char, presence, survey, descent offer |
| UIWindow (bare) | 3 | passive tree (full screen), event warning, stash progress |
| NewHeadlessWindow (base) | 1 | Infinity Tower |
| MiniMainWindow | 1 | stash confirm |
| MainWindowTopBar (compat) | 1 | Name Shaders |
| MiniWindow (base) | 1 | Inventory panel |

Nine frames. Plus the base frames of every base-tree window. Plus RmlUi ("New Window Look") over OTUI.

### 2.3 Controls

| Control | Shared style uses | Other styles | Count of distinct styles |
|---|---|---|---|
| Buttons | ChaosButton 430, ChaosPrimaryButton 10 | stock Button 64, UIButton 12 | **85** button-derived style definitions (tabs, chips, rows, toasts included) |
| Tabs | ChaosTabButton 43 | 24 module tab styles (BgTab, RaidTab, PassTab, GuildTab, DpsTab, HuntTab, StashTabButton ...) | 27 |
| Labels | ChaosLabel 299, ChaosLabelDim 240, ChaosTitle 46 | UILabel 426, Label 137 | **174** label style definitions |
| Panels | ChaosPanelDark 159, ChaosPanelHighlight 19, ChaosPanel 11 | Panel 119, compat CardPanel / InnerPanel | |
| Check boxes | ChaosCheckBox 83 | 9 module styles, stock CheckBox 4 | 11 |
| Text edits | ChaosTextEdit 56, Multiline 3 | stock TextEdit 11 | 3 |
| Scroll bars | ChaosScrollBar 97 | VerticalScrollBar 19, HorizontalScrollBar 11 | 3 |
| Separators | ChaosSeparator 35 | HorizontalSeparator 9, VerticalSeparator 3 | 3 |
| Close | ChaosCloseX 7 direct uses | close / cancel buttons by id elsewhere | 3 patterns |

The primary button exists but marks the main action in only 10 places in 137 windows.

### 2.4 Fonts

Fonts named in overlay `.otui` (805 font properties):

| Font | Uses | Source |
|---|---|---|
| verdana-11px-rounded | 351 | base |
| verdana-11px-antialised | 311 | base |
| Verdana-9px-antialiased | 51 | base |
| sans-bold-16px | 23 | base |
| $var-cip-font | 16 | base variable |
| verdana-9px-rounded | 12 | base |
| chaos-heading-14px | 8 | ours (OFL) |
| $var-main-font | 7 | base variable |
| Verdana-8px-antialiased, verdana-8px-rounded | 5 + 5 | base |
| chaos-outline-11px | 5 | ours |
| Verdana Bold-13px | 4 | base |
| cipsoftFont | 2 | base |
| verdana-9px-bold, verdana-9px, chaos-subtitle-16px, chaos-display-16px, chaos-title-15px | 1 each | mixed |

18 fonts. Two Verdana 11px sheets carry 82%. Our brand fonts (Cinzel, Alegreya, IM Fell, PT Sans as `chaos-*`) carry 17 uses (2%).
`chaos-body-12px`, `chaos-body-13px`, `chaos-dialogue-15px`, `chaos-splash-20px`, `chaos-ui-*` exist in `data/fonts/chaos` and are unused in `.otui`.
Base sheets: `client/tools/base_fonts.csv` lists 36. Lua `setFont` adds 3 more call sites.
Smallest text: 8 px (10 uses). Text size step of Accessibility reaches only modules that read `ChaosAccess`.

### 2.5 Colours

| Measure | Value |
|---|---|
| Colour properties | 1466 uses, 12 property kinds |
| Distinct colour values | 332 (321 hex) |
| Hex values on the palette | 30 distinct (alpha variants), 783 uses |
| Hex values **off** the palette | **291 distinct, 643 uses (44%)** |

Files with the most off-palette values:

| File | Off-palette values |
|---|---|
| game_passivetree/passivetree.otui | 22 |
| game_event/event.otui | 13 |
| game_shop/pay.otui | 12 |
| client_chaos_login/login.otui | 12 |
| game_realmwar/realmwar.otui | 10 |
| game_itemtooltip/item_tooltip.otui | 10 |
| game_partyframes, game_chaosnotify | 9 each |
| game_dpsmeter, game_dungeons, game_helperhud, game_savewatch, game_daily, game_nameshaders, game_partyfinder | 8 each |

Common off-palette text colours: `#ffffff` 14, `#5cc8c0` 11, `#a89c86` 10, `#f4d27a` 9, `#b8ab92` 8, `#e8dcc2` 8.
Five near-identical golds are in use: `#e8b84a`, `#f6cf72`, `#f4d27a`, `#e8c477`, `#f0c050`, `#ffd76a`.
Skins cannot recolour these: a hex in `.otui` stays when Forge or Abyss is chosen.

### 2.6 Spacing and sizes

| Property | Distinct values | Uses | Most common |
|---|---|---|---|
| margin-top | 63 | 1546 | 4, 6, 2, 8, 3 |
| margin-left | 57 | 839 | 8, 6, 4, 10 |
| margin-right | 29 | 658 | |
| margin-bottom | 25 | 475 | |
| margin (shorthand) | 106 | 251 | 4, 3, `3 3 3 0` |
| padding | 32 | 221 | 3, 8, 0, 6, 4 |
| text-offset | 30 | 83 | `0 1` |
| image-border | 12 | 109 | 6, 4 |
| height | 118 | 1355 | |
| width | 119 | 858 | |
| window size | 125 sizes for 137 windows | | 46 widths, 67 heights |

No spacing scale. A 4 px grid would cover most values; 1, 3, 5, 7, 9 px steps are common too.

### 2.7 Icons and images

| Source | Uses in `.otui` |
|---|---|
| /images/chaos (gen_theme_art, gen_skin, generators) | 141 |
| /images/passivetree | 38 |
| /images/ui (base, reskinned) | 37 |
| /images/dungeons | 21 |
| /images/game, /images/toast, /images/bars, /images/riftatlas | 14 |
| module-local images (game_hotbar, floatchat, lootfilter, topbar, shaderfx, chatpanel) | 21 |
| Hub glyph atlases | `gen_topbar_icons.py`, `topbar_glyphs.py` (white, tinted) |

156 distinct image paths. Glyphs exist only for the hub menu and the dock.
Windows draw their own headers, icons and chips. There is no shared icon set for windows.

### 2.8 Inconsistency summary

| Item | Count |
|---|---|
| Window frames | 9 |
| Button-derived styles | 85 |
| Tab styles | 27 |
| Label styles | 174 |
| Check box styles | 11 |
| Tooltip looks | 4 |
| Font names | 18 (5 sizes: 8, 9, 11, 13-16) |
| Off-palette colours | 291 |
| margin-top values | 63 |
| padding values | 32 |
| Window sizes | 125 |
| Menu systems | 5 (hubs, text menu, dock, phone menu, Ctrl+K search) |
| Window renderers | 2 (OTUI, RmlUi mirror), plus the Unity client |

---

## 3. UX problems

Ranked by player impact. Evidence is a file or a count from section 1-2.

### 3.1 High

| # | Problem | Windows | Evidence |
|---|---|---|---|
| H1 | Nine windows for goals, quests and tasks. Three on-screen trackers. | Next Goals, Goal Board, Goal Tracker, Main Quest, Quest Log, Quest Tracker, Task Tracker, Kill Tasks, Bounty Board | game_goals (3 otui), game_goalboard, game_bestiary/tracker.otui, base game_questlog; cards on Adventure > Journey and Adventure > Tasks |
| H2 | Eight reward-track windows with the same job: claim a periodic reward. | Daily Reward, Weekly Chest, Ember Cache, Season, Season Pass, Candlemarks, Chronicle, Community | 8 modules, 8 opcodes (207, 117, 174, 246, 227, 176, 171, 203) |
| H3 | Eight loot windows. Two are settings for the same labels. | Auto Loot, Loot Filter, Loot Bag, Auto Seller, Ground Labels, Loot Beams, Drop Feed, Loot Splitter | Auto Loot uses base MainWindow 450x325; Loot Filter 1000x540 |
| H4 | Settings in 13 windows besides Options. | Sound, Accessibility, Drop Feed, Buff Bar, Damage Numbers, Ground Labels, Loot Beams, Map Markers, Map Overlay Settings, Party Frames, Layout options, Performance, skin menu | section 1.11; base Options has 114 patch hunks |
| H5 | Five ways into the same windows. | hubs, text menu, dock, phone menu, Ctrl+K search; plus 12 Alt keys | chaos_topbar.lua CATEGORIES, topbar_tree.lua, chaosdocklogic.lua L.TABS |
| H6 | Hub is 3 levels deep: badge, tab, card. 109 cards. Adventure hub has 29 cards on 6 tabs. | hub window | topbar_tree.lua |
| H7 | One window behind seven cards. A card named "Rifts" opens a text page, not a rift window. | Info & Services | game_chaosinfo/chaosinfoview.lua pages; cards Character Info, Services, Rifts, Events, House, Ancestral Store, Server Info |
| H8 | HUD panels stack with no layout rule. 13 HUD panels attach to game_hudmove; none checks overlap. In a party rift: plate 300x96, monster bar 420x90, rift HUD 230, party frames 200, two trackers, buff bar, DPS meter 236x200. | HUD | game_hudmove/hudmove_core.lua has no overlap code |
| H9 | Very large windows. Dungeons 1219x720 is wider than a 1280 screen with side panels. | Dungeons 1219x720, Cosmetics 1100x500, Event Schedule 1010x705, Loot Filter 1000x540, Infinity Tower 1000x572, Rift Atlas 980x620, Shop 960x530, Codex 940x620 | client_chaos_screenfit makes them scroll |
| H10 | Very dense windows. Market has 137 widgets, 19 buttons, 11 combos. | Market (1079 lines), Dungeons (663), Helper (718), Forge (504), Party Finder (469, 13 combos), Orb Exchange (466) | section 1 |
| H11 | Ten crafting windows. Bench opens Forge and Guide as more windows. | Crafting Bench, Forge, Crafting Guide, Salvage, Crafting Table, Recipe Cube, Professions, Orb Exchange, Unveil, Altar | game_crafting 3 otui; game_craftingtable card dropped on purpose |
| H12 | Tiny hit targets. 49 button / check styles are under 24 px high. Only 2 have a `$mobile` rule. | Tidy 12x12, DPS buttons h 14, ShopChip h 18, BagPanelMini 20x18, nine check box styles 16x16 | section 2 metrics |
| H13 | Six group windows, each with its own queue or invite. | Party list (base), Party Frames, Party Finder, Group Queue, Ready Check, Mentors | game_groupqueue already joins arena, battleground and dungeon |
| H14 | Six PvP windows, each with its own sign-up. | Arena, Battleground, Scorched Marches, Guild Siege, Guild Wars, Realm War | 6 modules, 6 opcodes |

### 3.2 Medium

| # | Problem | Windows | Evidence |
|---|---|---|---|
| M1 | Base frames inside a Chaos UI. | Shop x4, Bank x2, Daily, Auto Loot, Infinity Tower, Name Shaders | section 2.2 |
| M2 | Title does not match the card. | "AutoLoot" vs Auto Loot; "Game Sound" vs Sound; "Combat Log" vs DPS Meter; "Help" vs Help Search; "Customise Character" vs Outfit; "Shop" vs Store; "Upcoming Events" vs Events; "Loot Bag" vs Auto Seller entry | `.otui` titles vs topbar_tree.lua |
| M3 | Title case varies. | "GAME DATA", "CLIENT UPDATE" (caps) vs Title Case vs "Donate - Chaos Coins" | firststart.otui, updater.otui, pay.otui |
| M4 | Three event windows and an info page for one idea. | Events page, Upcoming Events, Event Schedule, Boss Spawns | game_chaosinfo, game_invasion, game_event, game_bossspawns |
| M5 | Five look windows. Three embed the same preview. | Customise Character, Transmog, Cosmetics, Pets, Portal Style | game_lookpreview used by three |
| M6 | Help in four places. | Codex, Help Search, How it works, Info & Services | 4 modules; Help Search searches the other three |
| M7 | Six combat stat windows. | Hunt Tracker, DPS meter, Combat Log, Trainer DPS, Death Recap, Nemesis | game_hunt, game_dpsmeter, game_trainerdps |
| M8 | Passive tree opens 9 child windows, each its own ChaosWindow frame, not centred. | Auto build, slot, Build Code, Mastery, Paragon, Paragon Mastery, Stats, Trends, Trials | 10 `.otui` files, 57 styles in one module |
| M9 | No close X on some windows outside the check. | Choose Your Disguise, Infinity Tower (headless), stash progress | check_window_close.py reads only menu modules; game_escclose covers the rest only if listed |
| M10 | Text fit is checked for the Options menu only. pt-BR runs longer than English. Fixed-width labels elsewhere are unchecked. | every window | check_text_fit.py docstring |
| M11 | Many tab styles: tabs look different per window (h 14 to 30). | 27 tab styles | section 2.3 |
| M12 | Primary action not marked. | 127 of 137 windows have no ChaosPrimaryButton | section 2.3 |
| M13 | Walls of text. | Info & Services (multiline edit), Codex, Chronicle, How it works, Descent info, Event Schedule | ChaosMultilineTextEdit as reader; ChronicleText, CodexText |
| M14 | Two bank windows for one action. | Bank, Bank amount | game_bank/bank.otui (MainWindow + BankAmountWindow) |
| M15 | Spells split over three windows. | Spellbook (+ Upgrades tab), Spell Supports, Helper rotation | dock "Spells" tab already joins the first two |

### 3.3 Low

| # | Problem | Evidence |
|---|---|---|
| L1 | Dead window: Name Shaders cannot open. Candidate for removal. | game_nameshaders.otmod autoload false; opcode_fuzz_test.lua `noServer = {game_nameshaders = 96}` |
| L2 | Realm War window ships while the feature is off. | realmwar_config.lua `enabled = false` |
| L3 | Window positions saved by id. A renamed id loses the saved spot. | game_chaoslayout |
| L4 | Compat shims for third-party styles (CardPanel, InnerPanel, MiniWindowPanelTopBar, OptionScrollbar mapped to vertical). | client_chaos_theme/compat.otui |
| L5 | Four tooltip looks. | theme tooltip, item tooltip, event tooltip, chat link tooltip |
| L6 | Hub window has no X. Closes by badge, Esc or the shade. | topbar_hub.otui (ChaosHubShade) |
| L7 | 8 px text in 10 places. | Verdana-8px-antialiased, verdana-8px-rounded |
| L8 | HUD panels have no `$mobile` rule. | section 1.2 |

---

## 4. Constraints a revamp must keep

### 4.1 CI checks

| Check | Demands |
|---|---|
| `tools/ci/check_topbar_widgets.py` (+ `_test`) | every id and style `topbar_hub.lua` looks up or creates exists in `topbar_hub.otui`; anchors name ids of the file; ChaosHubWindow, ChaosHubSearchWindow, ChaosHubCard, ChaosHubBadge keep a `$mobile` rule |
| `tools/ci/check_topbar_tree.py` (+ `_test`) | every registered entry has a card (or is DROPPED / SHARED / TEXT_ONLY / NPC_ONLY / PIN_ONLY); at most 6 hubs, 6 tabs a hub, 6 cards a tab; hotkey entries on the first tab; glyph drawn, unique per tab; card line at most 34 chars; pt-BR for hub, tab, line |
| `tools/ci/check_window_close.py` (+ `_test`) | every window of a menu module has ChaosCloseX, CloseButton, a close / cancel id or a Close / Cancel button, else an ALLOWED reason; writes `game_escclose/escwindows.lua` (must be current) |
| `client_chaos_screenfit/screenfit_centre_test.lua` | menu windows open centred in the game screen |
| `client/tools/check_text_fit.py` | Options sub-entries fit 115 px in verdana-9px-bold, English and pt-BR |
| `client/tools/check_mobile_layout.py` | a window over 960x540 needs `$mobile`; baseline may only shrink (it is empty now) |
| `client/tools/check_otui_lines.py` | no column-0 line inside a style (multi-line strings break OTML) |
| `client/tools/gen_topbar_icons.py --check` | glyph atlases and `topbar_glyph_index.lua` match `topbar_glyphs.py` |
| `tools/ci/check_locales.py` | every `tr()` key has pt-BR; no hard-coded `text:` / `tooltip:` / `placeholder:` / `title:`; same `%` formats |
| `tools/ci/check_modules.py` | one `.otmod` a folder, name = folder, scripts exist; no `window.<id>` read of a non-direct child; ChaosHudMove users depend on game_hudmove |
| `client/tools/check_shaders.py` | GLSL shaders compile (orbs, frames) |
| `client/tools/rml_window_audit.py` | the RmlUi mirror list of windows stays known |
| `tools/ci/check_names.py` | no other server, game or client names (art pack names only in CREDITS) |
| Generator `--check` steps | skin art, launcher art, toast art, number fonts, card frames are generated and diffed in CI |
| Client unit tests | every `*_test.lua` under the overlay runs under LuaJIT and Lua 5.3; many load `.otui` ids on fake engines |

### 4.2 Contracts windows depend on

| Contract | Rule |
|---|---|
| Extended opcodes | one opcode per module; 106 in use (60, 91, 109, 110, 113-254); JSON `{action, data}`; payloads over 8192 bytes come chunked (`Chaos.sendChunked`, joined by `registerExtendedJSONOpcode`); `game_chaosguard/opcode_fuzz_test.lua` lists every registration |
| Menu entry text | the entry text is the unlock key of `topbar_unlocks` (server opcode 115) and the dock key (`chaosdocklogic.lua`). Renaming a card text renames the key. |
| Widget ids | saved layouts (`game_chaoslayout`), `escwindows.lua`, dock `vars`, check ALLOWED lists and Lua tests read ids. Keep ids or migrate them. |
| Module functions | menu calls `toggle`, `showTasks`, `toggleTracker`, `openSalvage`, `toggleSettings` ... by name, pcall-guarded |
| Base patches | client/base-patches touch base `.otui` (client_settings 114 hunks, game_helper 81, entergame 11, outfit window, inventory). Add a new number; earlier patches must still apply. |
| Skins | a new skin image must exist in classic, forge and abyss (`gen_skin_variants.py`); `ChaosTheme.palette` mirrors the palette |

### 4.3 Language and code rules

- Every player string through `tr()`; pt-BR in `client_chaos_locale/pt_br.lua`. A changed English text is a new key.
- pt-BR numbers: `1.234.567` through ChaosLocale.
- Every `.lua` parses in Lua 5.3 and LuaJIT.
- Art comes from generators in `client/tools/`; no hand-made PNG without its script.
- Third-party fonts or icons go into `docs/CREDITS.md`, then `gen_credits.py`.

### 4.4 Mirrors (note only)

- RmlUi mirror (`client_chaos_rmlmirror`, `client_chaos_rmloptions`, docs/RMLUI_SPIKE.md) draws form-only OTUI windows in RmlUi. A revamp either keeps the widget trees it reads or retires the mirror.
- Unity client (`unity/`) has its own windows; `check_unity_opcodes.py` holds its opcode list. Out of CI since O842. A revamp of the OTUI client does not bind it.

---

## 5. Revamp batches

Batch 0 comes first: the shared system. Then windows by player impact.

| Batch | Scope | Windows | Why first |
|---|---|---|---|
| 0. Foundation | theme tokens | palette as named roles (text, dim, gold, blood, ok, warn, info); spacing scale (4 px grid); 3 font roles from the `chaos-*` OFL fonts; one window frame, one tab, one chip, one check, primary / secondary / danger button; tooltip skin; `$mobile` hit target min 32 px | every later batch uses it; cuts 85 button and 174 label styles |
| 1. HUD core | always on screen | menu bar + hub window + hub search, character plate, central hotbar + orbs, buff bar, cast bars, energy shield, monster bar, party frames, notification panel + toasts, item tooltip, side dock (13) | seen every second of play; fixes H5, H6, H8 |
| 2. Inventory and character | most opened | Inventory panel, Skills (base), Spellbook + Upgrades, Spell Supports, Loot Bag, Supply Stash (+ find, confirm, progress), Info & Services page Character Info, container tidy, Loadouts (10) | dock tabs Equip / Attributes / Spells; fixes M15 |
| 3. Hunting loop | per session | Hunt Tracker, DPS meter + Combat Log, Bestiary + task tracker, Battle List (base), Minimap + Map Overlay + strip + Map Markers, Death Recap, Nemesis, Helper, Trainer DPS (11) | merge stats (M7); maps settings into one |
| 4. Loot | per kill | Loot Filter, Auto Loot, Auto Seller, Ground Labels, Loot Beams, Drop Feed, Loot Splitter, ground labels and beams HUD (8 into 1-2 windows) | H3 |
| 5. Goals and rewards | daily | Next Goals, Goal Board, Goal tracker, Main Quest, Quest Log / Tracker, Kill Tasks, Bounty Board, Daily Reward, Weekly Chest, Ember Cache, Achievements, Collection Log, Welcome back (13) | H1, H2; one journal and one rewards window |
| 6. Trade and NPC | per town visit | Market, Store (Shop, Pay, Gift, Transfer, toast), Bank (2), NPC Trade + Sell all, Conversation, Gambler, Conquest, Candlemarks, Item Finder (14) | M1 base frames; H10 density |
| 7. Crafting | per session | Crafting Bench, Forge, Crafting Guide, Crafting Table, Recipe Cube, Professions, Orb Exchange, Unveil, Altar (9) | H11 |
| 8. Build | weekly | Passive Tree, Auto build, slot, Build Code, Mastery, Paragon, Paragon Mastery, Stats, Trends, Trials, Charms, Deck of Cards, Chaos Pact (13) | M8; 22 off-palette colours in the tree |
| 9. Group and social | weekly | Party Finder (+ toast), Group Queue + Ready Check, Party invite / invited, Party Frames settings, Guild, Guild Wars, Mentors + offer, Inspect Player, Community + Brazier, Leaderboards, Referral, Report Player, VIP (base) (15) | H13 |
| 10. Endgame PvE | per run | Dungeons (+ objectives, challenge), Rift HUD, Rift Atlas, Waystone, Infinity Tower + panel, Descent (info, offer, shop, HUD), Raid (+ HUD, callout), Boss Spawns, Hideout + place bar (13) | H9 size; Infinity Tower base frame |
| 11. PvP and events | per event | Arena + HUD, Battleground + HUD + board, Marches + confirm + HUD, Siege + HUD, Realm War, Upcoming Events + invasion / mini-event HUDs, Event Schedule + disguise + warning + tooltip, Season + join, Season Pass, Factions (15) | H14, M4 |
| 12. Look and style | occasional | Customise Character, Transmog, Cosmetics, Pets, Portal Style, look preview, Inspect Monster; remove Name Shaders (8) | M5, L1 |
| 13. Settings, help and entry | occasional | Options (base patches) + RmlUi options, Hotkeys, Accessibility, Sound, Buff Bar, Damage Numbers, Layout options, Performance, Codex, Help Search, How it works, Patch Notes, Chronicle, Credits (15) | H4, M6 |
| 14. Login and system popups | once a session | Login, Google / Discord, Character select, Create, First start, Updater, Survey, Presence Check, Unlock window, popup queue, Admin (11) | M3; first impression |

Order inside each batch: merge or remove first, then layout, then skin.
Each batch ends green on the checks of 4.1 and with pt-BR for every new key.

Batch 1 status (branch uirevamp-b1): the 13 HUD core pieces are on ChaosKit pieces and tokens only (gen_ui_kit_test.py
`test_batch1_tokens` holds it). Merged: the Town Portal fallback cast bar into game_castbar, toastbuttons.otui into
notifications.otui; Close buttons next to a kit close X removed (buff bar, party frames, layout options).
H8 fixed: game_hudmove settles a moved panel clear of the others and snaps it to the grid; the monster bar, its mech bar,
the hotbar and the party frames are obstacles. H5 and H6 only in look: the hub, the search, the dock and the menu bar now
share one kit look, but the five ways in and the badge / tab / card depth stay, because the card texts, the tree
(check_topbar_tree.py) and the ids are held. Cutting a way in is an owner choice for a later batch.

Batch 2 status (branch ui-revamp-b2): Inventory panel, Loot Bag, Supply Stash (+ find, withdraw dialog, progress),
Spellbook + Upgrades tab, Spell Supports, Info & Services, container tidy and Loadouts are on ChaosKit styles and
tokens only (gen_ui_kit_test.py `test_batch2_tokens`; the Auto Seller files of game_pouches wait for batch 4). New kit
parts: `ChaosKitComboBox`, the twelve `element.*` tokens, the `miniwindow` piece of the base side windows (Skills and
the base containers: overlay `30-miniwindow.otui`). One close control: the bottom Close buttons next to a kit X are
gone (Loot Bag, Stash, Find my item, Spellbook, Spell Supports, Info & Services, Loadouts). M15: the Spellbook and Spell
Supports share a tab row (Spells / Upgrades / Supports): a tab opens the other window in the same place; the helper
rotation stays a page of the Helper. Phones: 32 px controls, 44 px backpack, Loot Bag, stash and rune slots; the tidy
button 20 px (32 on a phone). The monster bar keeps the "[level]" end of a long name. Left as base: the 12 px title
buttons of the base MiniWindow and the 18 px page buttons of the base containers (no base patch in this batch).

Batch 3 status (branch ui-revamp-b3): Hunt Tracker, DPS meter and Combat Log, Death Recap, Nemesis, Bestiary and its
task tracker, Map Overlay (window and control strip), Map Markers, Trainer DPS, the Helper (with its Support panel and
the Auto setup / rotation controls) and the Battle List rows are on ChaosKit styles and tokens only (gen_ui_kit_test.py
`test_batch3_tokens`, which also refuses a Close button next to the kit X in these files). New kit tokens: the nine
`chart.*` series of a meter (spell, rune, weapon, dot, potion, item, summon, other, heal; text over them 4.5:1, each 3:1
on the inset). M7 done two ways: the combat windows read as one, a tab row Hunt / Combat Log / Deaths / Nemesis on top
of all four (640 x 560, 900 x 520 on phones) opens the other window in the same place (`game_hunt.openStats`); the map
settings are in one place, the window "Map Settings" with the tabs Overlay / Markers / Minimap (the Minimap page holds
the two minimap options of Options > Graphics). No window was removed: the hub cards and the menu entries stay, so the
tree checks are unchanged. One close control: the bottom Close buttons are gone (Hunt Tracker, Combat Log, Death Recap,
Nemesis, Bestiary, both map settings windows, Helper). Phones: 32 px tabs, buttons, check boxes and rows, the HUD meter
header and the control strip at 32 px. The Battle List is an overlay of the base `data/styles/10-creaturebuttons.otui`
(no base patch, the base module untouched; the filter icons of the base `game_battle` stay as they are). Left outside
the kit: on-map art (the overlay marks, the minimap dots, the party pin tints of `markermath.lua`).

Batch 4 status (branch ui-revamp-b4): H3 done. The eight loot windows are one: the Loot window of game_lootfilter
(780 x 560, 900 x 520 on phones, the kit X its only close) with the tabs Filter / Alerts / Auto Loot / Auto Seller /
Labels and beams / Loot Splitter. Each module keeps its logic, its opcode and its server protocol; it fills its page
through `lootPage(key)` and opens it with `openLoot(key)` (onShow / onHide hooks by `registerPage`). Merged: Auto Loot,
Auto Seller, Ground Labels and Loot Beams (their two settings windows side by side on one page), Drop Feed (a card on the
Alerts page, next to the Loot tab options it belongs with). Removed: the windows `autoSellerWindow`,
`groundLabelsWindow`, `lootBeamsWindow`, `chaosDropFeedWindow`, the Auto Loot base MainWindow, the old Loot Filter
window and its Close / Loot Beams / Ground Labels buttons (the tabs replace them). Kept as its own window: the Loot
Splitter (a base module); its tab opens it. The Loot Bag rules window stays in game_pouches (batch 2). All on ChaosKit
styles and tokens (gen_ui_kit_test.py `test_batch4_tokens`, which also refuses the old window styles and a Close button
in these files). Hub: the card texts are unchanged; the Drop Feed card moved from System > Settings to Hunt > Loot
(its line now says what it does: "Drops of other players in chat"). Phones: 36 px tabs, 32 px rows, check boxes,
combos and buttons; the preset hint, the preview and the Loot Bag button are hidden on a phone. Left outside the kit:
the ground label plates and the beams on the map (on-map art).

Batch 5 status (branch ui-revamp-b5): H1 and H2 done. The goal windows are one Journal (game_goals, 800 x 560, 900 x 520
on phones, the kit X its only close) with the tabs Next Goals / Main Quest / Goal Board / Bounty Board / Kill Tasks /
Quest Log; the reward windows are one Rewards window (game_daily, same size) with the tabs Daily Reward / Weekly Chest /
Ember Cache / Achievements / Collection Log. The host gives each module its page (`journalPage(key)`,
`rewardsPage(key)`), tells it when the page opens and closes (`registerPage`) and opens a page (`openJournal(key)`,
`openRewards(key)`), the batch 4 pattern. Every module keeps its logic, its opcode and its server protocol. Removed: the
windows `goalBoardWindow`, `bountyWindow`, `weeklyChestWindow`, `emberCacheWindow`, `achievementsWindow`,
`collectionLogWindow`, the Main Quest window, the base MainWindow of the Daily Reward and every Close button next to an
X. The Main Quest left the side dock's Quests tab. Kept as their own windows: Kill Tasks (a tab of the Bestiary) and the
Quest Log (a base module); their Journal tabs explain them and open them. The goal tracker stays on screen, now a kit
card. Welcome back stays its own window, on the kit, with Open Journal. The Daily Reward page shows seven day cards in
a row with words (Claimed / Today / Locked) instead of the status picture strip. The Goal Board's kind colours left the
rarity colours (rarity marks items only). Skip chapter asks a second click. All on ChaosKit styles and tokens
(gen_ui_kit_test.py `test_batch5_tokens`, which also refuses the base window styles and a Close button in these files).
Hub: the card texts and places are unchanged; topbar_tree.lua names the cards that open a page. Phones: 36 px tabs,
32 px buttons and rows; the windows have a `$mobile` size. Left outside the kit: the item and creature pictures, the
colours the server sends (the reward track's chat colour and label previews).

Batch 6 status (branch ui-revamp-b6): M1 done for the trade and NPC windows, H10 cut in the Market and the Store. The
Store is one kit window (game_shop, 960 x 600, 900 x 520 on phones) with the tabs Shop / Donate / Gift Coins
(`selectStorePage(key)`); the donation flow, its texts, prices and the terms gate are unchanged, only placed in the
Donate tab (`StorePayContent`). Gift an offer is a kit dialog. The Bank is one kit window (game_bank) with two balance
cards and the tabs Deposit / Withdraw / Transfer; its second window is gone. The Market has one search row; rarity,
currency, item level and price live in the Filters section with the modifiers, and the Search button went (every
filter searches on change). NPC Trade and the Conversation got the kit X in the title bar in place of their hand-made
x; the Gambler, the Conquest Vendor, Candlemarks and the Item Finder lost their Close buttons for the kit X; the
Gambler's title plate is a kit heading. Every module keeps its opcode and server protocol. Removed: giftoffer.otui,
transfer.otui, the BankAmountWindow, every Close button next to an X. All on ChaosKit styles and tokens
(gen_ui_kit_test.py `test_batch6_tokens`). Hub: card texts and places unchanged. Left outside the kit: the item and
outfit pictures, the white box behind the QR code (bank apps read dark on white).

Batch 7 status (branch ui-revamp-b7): H11 cut. The bench is one kit window, Crafting (game_crafting, 960 x 600, 940 x
536 on phones), with the tabs Forge / Salvage / Recipe Cube / Guide over one page each (`openCrafting(key)`, the host
pattern of batches 4-6: `craftPage`, `registerPage`, `isCraftingOpen`). The forge is the Forge page; its own Salvage and
Guide tabs went, and its step row hides on phones (the bottom bar says the same). The classic window became the Salvage
page: the item on the bench, the gear grid, recent crafts, shards, salvage one, salvage all, the shard recipes; its orb
list went, every orb action is on the Forge page. The Guide window is the Guide page, the Recipe Cube window
(game_craftcube) the Recipe Cube page. Crafting Bench opens the Forge tab, Salvage the Salvage tab, Recipe Cube its tab.
The Crafting Table, Professions, Orb Exchange, Unveil and the Altar stay their own windows (a table on the map, a
different activity, an order book also opened from the Market, an orb use, a step on an altar): kit window, kit X, no
Close button, kit rows, cards, headings and the primary button for the main action. Every module keeps its opcode and
server protocol. Removed: forgeWindow, craftGuideWindow, craftCubeWindow and every Close button next to an X. All on
ChaosKit styles and tokens (gen_ui_kit_test.py `test_batch7_tokens`). Hub: card texts and places unchanged. Left outside
the kit: the item pictures; the veiled tier colours moved to kit tokens in the Unveil window only (the item tooltip keeps
its own).

Batch 8 status (branch ui-revamp-b8): M8 cut. The tree map stays art: nodes, links and orbits draw as before, their 22
off-palette colours are now the kit tokens `tree.*` (gen_ui_kit.py; `tree.primary` and `tree.secondary` also mark the
Stats list and hold 4.5:1). The chrome around the map is kit: one toolbar with the kit X and the "?" next to it, kit
buttons in the same ids, the plan, search and view bars on kit cards, the Info & Bonuses list on a kit panel that folds.
The presets panel and the bottom Close / Cancel went. Auto build, Build Code, Trends and Stats are the tabs of one Build
window over the tree (`buildtools.lua`, the host pattern of batches 4-7: `buildPage`, `showBuildTools`, `closeBuildTools`,
`isBuildToolsOpen`). Paragon and Paragon Mastery are the tabs of one Paragon window (`openParagon(tab)`). The pages keep
their open / close / toggle functions, so the toolbar, `game_pact` (codeEdit) and `viewother.lua` work unchanged. Trials
stays its own window (large cards over the map): kit window, kit X, kit cards, Leave the trial as the danger button. The
mastery choice and the Auto build slot are kit dialogs closed by Cancel. Charms, Deck of Cards and Chaos Pact: kit
windows, kit X in place of Close, kit headings, panels and badges, colours on tokens (card rarities on the rarity
tokens). Every module keeps its opcode and server protocol. Node data, costs and numbers are unchanged. Removed:
autoBuildWindow, buildShareWindow, trendsWindow, statInfoWindow, paragonMasteryWindow and every Close button next to an
X. All on ChaosKit styles and tokens (gen_ui_kit_test.py `test_batch8_tokens`). Hub: card texts and places unchanged.
Left outside the kit: the map art itself (node frames, link and orbit pictures), the charm slot and frame pictures, the
card item sprites.

Batch 9 status (branch ui-revamp-b9): H13 cut. Party Finder and Group Queue are the Browse, My Group and Queue tabs of one
Groups window (`game_partyfinder` hosts, the host pattern of batches 4-8: `groupPage`, `registerPage`, `openGroup`,
`isGroupOpen`); the queue's own window and its Find a group button went, the ready check is a kit dialog with a kit
progress bar. Guild and Guild Wars are one Guild window: the old tab row of each is a side rail with a Guild group
(Overview, Members, Guild Hall, Guild Stash, Top Guilds) and a War group (Wars, Declare War, War Board, Guild Boss) over two
pages; guildWarWindow went. Mentors, Referral, Community, Leaderboards and Inspect Player: kit windows, the kit X in place
of every Close button, kit headings, panels, rows and 32 px buttons on phones. The mentor offer, the Brazier, the party
invite and Report Player are kit dialogs closed by Cancel (or the safe answer), no X. Report Player keeps its fields, ids,
the 200 character note and the `report` message; its note is the new kit part `ChaosKitMultilineTextEdit`, the presence
check moved unchanged to `presence.otui`. New tokens `role.tank`, `role.healer`, `role.dps`, `role.support` (group roles
only) and `rank.gold`, `rank.silver`, `rank.bronze` (the first three places of a leaderboard only), 4.5:1 on every
surface. Every module keeps its opcode and server protocol. All on ChaosKit styles and tokens (gen_ui_kit_test.py
`test_batch9_tokens`). Hub: card texts and places unchanged; Party Finder, Group Queue and Guild Wars open their tab or
rail entry. Left outside the kit: the VIP list. It is a base module: an overlay that replaces only its dialogs needs a
copy of the base script (check_modules.py wants the module's script in the overlay folder), so it stays the reskinned base
look for a later batch. Also left: the presence check's own look (not a window of this batch).

Batch 10 status (branch ui-revamp-b10): H9 cut for this batch. Dungeons is 960 x 700 (940 x 536 on phones): its info and
loot pages are tabs on every screen, not on phones only, so the side panel no longer sits beside the info panel; the
queue bar's Close went for the kit X. Infinity Tower left the base frame: a kit window of 960 x 600 with the ranking,
season, description and reward cards on kit parts, the podium of three kit slots and the milestone track on the kit
progress bar; its run panel is a kit panel with a kit Leave button. Rift Atlas is 960 x 640 with tabs Rift, Waystone,
Endgame and Device over one window (the host pattern of batches 4-9: `atlasPage`, `registerPage`, `openAtlas`,
`isAtlasOpen`); the Endgame and Close buttons went. The waystone device the server opens is no window of its own: the
Device tab of the Rift Atlas (`game_waystone` builds `WaystonePage` into `atlasPage('device')`), tier rows are kit rows.
Ember Descent is one window: Descent, Boon and Merchant tabs over the info, offer and merchant pages; a boon offer or the
merchant opens its tab. Raid, Boss Spawns and Hideout: kit windows, the kit X in place of every Close button, kit rows,
tabs and 32 px buttons on phones; the Hideout place bar gets a phone size. The Rift, Descent and Raid HUDs keep their ids
and size (game_hudmove), with kit labels and the clock and raid call-out on `ChaosKitDisplay`. New tokens `bar.run`,
`bar.boss`, `bar.bossEnraged`, `bar.guardian` (endgame HUD bars only, primary text on them 4.5:1) and
`atlas.nodeReach`, `atlas.nodeIdle` (Rift Atlas map nodes only, 3:1 on the map ground). Every module keeps its opcode
and server protocol; no reward, timer or number changed. All on ChaosKit styles and tokens (gen_ui_kit_test.py
`test_batch10_tokens`; the Dungeons files are held to tokens only, they keep their inner scroll and table styles of the
O555 card art). Hub: card texts and places unchanged; Waystone Atlas opens its tab of the Rift Atlas.

Batch 11 status (branch ui-revamp-b11): H14 cut, M4 in part. One PvP window (`game_arena`, 800 x 600, 900 x 520 on
phones) with tabs Arena, Battleground, Marches and Siege: the host pattern of batches 4-10 (`pvpPage`, `registerPage`,
`openPvp`, `isPvpOpen`, `closePvp`); `game_battleground` builds `BgPage`, `game_pvpzone` `PzPage` and `game_siege`
`SiegePage` into it, a tab that opens sends the module's own `open`. The Ember Wells board stays a kit window of its own
(the kit X in place of Close); the Marches confirm is a kit dialog (Cancel left, the danger Enter right, no X). Guild Wars
and Realm War keep their windows. Season and Season Pass are one window: tabs Season, Journey and Pass (`game_battlepass`
builds `PassContent` into `seasonPage('pass')`, the How it works link follows the tab); the join dialog is a kit dialog.
Events (`game_invasion`) is a kit window with an empty state and two links for M4: Events today (the Events page of Info
& Services) and Boss Spawns. Its event board of `game_event` is reskinned on kit parts, all ids kept; that module has no
server side yet, so its wiring stays open. The hide and seek disguise picker closes by its pick only (a named
exception of `test_batch11_tokens`). Factions: kit window and rows, the chosen card is the row's on state, the Close
button went. Realm War: restyle only, a kit window with kit rows and tabs; the window still waits for the server's first
state, and the server switch (`realmwar_config.lua enabled = false`) is untouched. HUDs (arena, battleground, Marches,
siege, invasion, mini-event) keep their ids, size and anchors for game_hudmove, with kit panels, kit labels and the
clocks on `ChaosKitDisplay`. New tokens `bar.good`, `bar.mid`, `bar.low`, `bar.event`, `bar.embers` (PvP and event bars
only, primary text on them 4.5:1). Every module keeps its opcode and server protocol; no reward, timer, schedule or
number changed. Hub: card texts and places unchanged; Arena, Battleground, Scorched Marches and Guild Siege open their
tab of the PvP window, Season Pass its tab of Season.

Batch 12 status (branch ui-revamp-b12): M5 cut, L1 in part. One Wardrobe window (`game_outfitextras`, `wardrobeWindow`,
960 x 640, 940 x 520 on phones) with tabs Outfit, Transmog, Cosmetics, Pets and Portal Style and one look preview in
its left column, shared by every tab: the host pattern of batches 4-11 (`wardrobePage`, `registerPage`,
`openWardrobe`, `isWardrobeOpen`, `closeWardrobe`, `showWardrobeTab`, and `wardrobePreview` for the shared preview).
`game_transmog` builds `TransmogPage`, `game_cosmetics` `CosmPage`, `game_pets` `PetsPage` and `game_townportal`
`PortalPage` into it; a tab that opens sends the module's own `open` (the Outfit tab asks the server for the outfit
window packet), a page touches the preview only while it is shown, and Cosmetics and Pets lost their own preview.
Customise Character is the Outfit page: the Equipped now strip is a rail of kit rows (the category shown is the row's on
state), the layer boxes, colours and addons sit under the preview, the card grid has a kit empty state for a search
that finds nothing. Ok and Cancel became Apply (wears the look, the window stays open), Undo (back to the look worn) and
the kit X (close without applying). Cosmetics: the tab row of 11 kinds is a rail of kit rows; Use and Open the Store
share one place on the detail. Transmog: the old Wardrobe / Collection tabs are Looks / Collection under the detail
card. Look preview: kit panel, stage and controls, LookPreviewCore sizes unchanged. Inspect Monster: kit window, card,
rows and health bar, Refresh kept, the bottom Close went. Name Shaders: restyled only (kit window and rows, the shader in
use is the row's on state, the bottom Close went). Its removal (L1) waits for the owner: players may own those looks,
and the module stays autoload false. No new tokens. Every module keeps its opcode and server protocol; what a player
owns, prices and unlock rules are unchanged. All on ChaosKit styles and tokens (gen_ui_kit_test.py
`test_batch12_tokens`; the chat colour sample of Cosmetics keeps the console's own colours, held by
lookpreview_core_test.lua). Hub: card texts and places unchanged; Outfit, Transmog, Cosmetics, Pets and Portal Style
open their tab of the Wardrobe, the Outfit card now calls `game_outfitextras.toggle()` (it asks for the same packet).

Batch 13 status (branch ui-revamp-b13): H4 and M6 cut. One Settings window (`client_chaos_options`, `settingsWindow`,
880 x 600, 920 x 524 on phones) with a side rail: General, Graphics, Interface, Hotkeys, Sound, Accessibility, Damage
Numbers, Buff Bar, Layout, Performance. The base Options window is not folded in with a base patch: its pages are
mirrored. General, Graphics and Interface read the base page widgets (`loadedWindows`) through `ChaosRmlForm.collect`
and draw kit rows that drive the base widgets' own setters, so every saved key, default and meaning stays the base's.
The hotkey pages and any part the mirror cannot draw (a list, tabs) stay in the classic base window, reskinned only by
the theme, behind an "Open the classic window" row. The RmlUi options mirror (`client_chaos_rmloptions`) stays out
while the Settings window hooks `openOptions`; its own window is unchanged for the RmlUi trial. Sound, Accessibility,
Damage Numbers, Buff Bar and Layout are pages their modules build into the host (`settingsPage`, `registerPage`); the
Performance page is drawn by the host through the ChaosPerf API (that module loads before the host). One Help window
(`game_helpsearch`, `helpWindow`, 960 x 620, 940 x 524 on phones): Search, How it works, Codex, Patch Notes, Chronicle,
Credits on a rail, the same host pattern (`helpPage`, `registerPage`, `openHelp`, `isHelpOpen`, `closeHelp`). The page
widgets keep the old window ids (`patchNotesWindow`, `codexWindow`, `chronicleWindow`, `creditsWindow`), so the
Daily Reward, the popup queue and the tours still see them. The How it works card popup stays (the ? buttons open it),
as a kit window with an All topics button. Ten windows left the hub list: 74 now (check_window_close_test lower bound
70). Not run in a client.

Batch 14 status (branch ui-revamp-b14): M3 cut for the entry screens. Login (`client_chaos_login`): the sign-in panel is
a ChaosKit forge window laid on the stock `enterGame` (kit window art and its tiled ornaments `ChaosLoginForge`, the
title Sign in on the plate), the fields in kit input wells, Sign in as the one primary action (`ChaosLoginPrimary`),
Create account, Options, Credits and Exit game as kit buttons, captions and buttons in sentence case, token colours for
the corners, links and the server status. The two crests went (the kit corner blocks sit there); the medallions sit
beside the field row. The press bar, the logo, the glow, the embers and the living scene are unchanged; every stock
function (remember, auto login, token, server list, recordings) still runs through `EnterGame`. Google / Discord
(`client_chaos_sociallogin`): the provider buttons are kit buttons in a row under the forgot password link, placed from
the panel's rows. Character select (`client_chaos_charselect`): kit cards (the chosen one keeps the hover card and an
ember edge), kit check boxes, buttons and scroll bar, Play primary (Enter; Escape is Back), an empty state when the
account has no character. Create a character: a kit window (kit X, Cancel, Create primary, kit input, tabs, combo box,
check box), 700 x 482 and 780 x 524 on phones; the theme's corner pieces are no longer added. Updater (`Client update`)
and first start (`Game data`): kit windows over the kit scrim, titles in sentence case, the main action primary, Enter
presses the action shown (the updater's Escape is Play when Play shows); no close control while they work. Survey: a
kit window (kit X and Escape skip, Enter sends, Send primary, the choices kit tabs). Presence Check: a kit window, the
picture tiles kit cards, a kit time bar; still no close and no Escape (check_window_close.py ALLOWED). Unlock window:
a kit card with an ember edge, Go primary, How it works and Close kit buttons; it does not take the keyboard during
play. Administration (`game_admin`): a centred kit window with the kit X (the bottom Close went), categories and
actions as kit rows (the chosen one is the row's on state), Run primary, kit inputs for the parameters, an empty state
for the output; it now depends on client_chaos_theme (the old fallback style file is gone). The popup queue is
Lua only (it orders the survey, the mentor offer and the Helper box) and is unchanged. No new tokens. Every window id,
opcode, saved key and behaviour is kept (gen_ui_kit_test.py `test_batch14_tokens`); the Lua colours of the survey,
presence check, create window and admin output are tokens. screenfit_centre_test.lua: one hub window is left without
anchors (the admin panel is centred now). Not run in a client.

Old base windows (base patch 0244, branch ui-oldwindows, owner 2026-12-08): the three base windows the UI tour still
showed in the old look are on the kit. Report a Bug is a kit dialog like Report Player (Cancel, Send primary, Escape,
no X); its four categories are kit rows that all show, where the old list cut the fourth. The Quest Log is a kit
window with the kit X, kit wells, rows, combo box, input and check boxes; an empty log says that the game's quests live
in the Journal, and its Open Journal button opens the Journal on the Main Quest. The Loot Splitter (Hunt Session
Result) has no crest over its title, kit buttons with Copy primary, and the advanced options are kit cards. Every id,
function and key is kept, except the Close buttons the kit X replaces (client/tools/oldwindows_patch_test.py,
gen_ui_kit_test.py `test_oldwindows_tokens`). Not run in a client.
