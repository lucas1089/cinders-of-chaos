-- The top menu as hubs (O550): hub (a badge on the bar) -> tab -> card. One card per window, named by the entry text the
-- modules give ChaosTopBar.addEntry (that text is also the unlock key). Pure data: topbarhublogic.lua reads it,
-- topbar_cards.lua holds the glyph and the line of every card, tools/ci/check_topbar_tree.py checks it against the
-- entries the modules register (a new entry nobody placed fails the build). Names of hubs and tabs go through tr() with
-- the keys hub.<id> and tab.<hub>.<id> (pt-BR in client_chaos_locale/pt_br.lua); English falls back to `name`.
-- One tab per line and one card list per tab: the checker reads this file as text.
-- UI revamp batch 5 (audit H1, H2): some cards open a page of one window, not a window of their own. Next Goals, Main
-- Quest, Goal Board and Bounty Board open their tab of the Journal (game_goals; Kill Tasks and Quest Log keep their own
-- windows, the Journal links to them). Daily Reward, Weekly Chest, Ember Cache, Achievements and Collection Log open
-- their tab of the Rewards window (game_daily). The cards stay where players learned them, with their unlock keys.
-- UI revamp batch 10: Rift Atlas and Waystone Atlas open their tab of one Rift Atlas window (game_riftatlas); the
-- waystone device the server opens is a Device page of it. Ember Descent is one window: info, boon and merchant pages.
-- UI revamp batch 11: Arena, Battleground, Scorched Marches and Guild Siege open their tab of one PvP window
-- (game_arena); Guild Wars and Realm War keep their own windows. Season Pass opens the Pass tab of the Season window
-- (game_season). Events keeps its window and links to the Events page of Info & Services and to Boss Spawns.
-- UI revamp batch 12 (audit M5): Outfit, Transmog, Cosmetics, Pets and Portal Style open their tab of one Wardrobe
-- window (game_outfitextras) with one look preview; Portal Style stays on the Home tab beside Town Portal.
-- UI revamp batch 13 (audit H4, M6): Options, Sound, Accessibility, Damage Numbers, Buff Bar, Layout and Performance
-- open their page of one Settings window (client_chaos_options; the base Options pages are mirrored there, the hotkey
-- pages stay in the classic window). Help Search, How it works, Codex, Patch Notes, Chronicle and Credits open their
-- page of one Help window (game_helpsearch). The cards keep their texts and places.
ChaosTopBarTree = {}
local T = ChaosTopBarTree

T.HUBS = {
  { id = 'hero', name = 'Hero', glyph = 'helm', tabs = {
    { id = 'character', name = 'Character', cards = { 'Inventory', 'Skills', 'Spellbook', 'Passive Tree', 'Character Info', 'Achievements' } },
    { id = 'build', name = 'Build', cards = { 'Spell Supports', 'Loadouts', 'Charms', 'Chaos Pact', 'Deck of Cards' } },
    { id = 'style', name = 'Style', cards = { 'Outfit', 'Transmog', 'Cosmetics', 'Pets' } },
    { id = 'home', name = 'Home', cards = { 'Hideout', 'Town Portal', 'Portal Style', 'House' } },
  } },
  { id = 'hunt', name = 'Hunt', glyph = 'claws', tabs = {
    { id = 'hunting', name = 'Hunting', cards = { 'Hunt Tracker', 'Battle List', 'Minimap', 'Bestiary', 'Helper', 'Party Finder' } },
    { id = 'loot', name = 'Loot', cards = { 'Auto Loot', 'Loot Filter', 'Loot Splitter', 'Auto Seller', 'Drop Feed' } },
    { id = 'records', name = 'Records', cards = { 'DPS Meter', 'Death Recap', 'Nemesis', 'Collection Log' } },
    { id = 'map', name = 'Map', cards = { 'Map Overlay', 'Map Overlay Settings', 'Map Markers' } },
    { id = 'group', name = 'Group', cards = { 'Party', 'Party Frames', 'Group Queue' } },
  } },
  { id = 'adventure', name = 'Adventure', glyph = 'peaks', tabs = {
    { id = 'journey', name = 'Journey', cards = { 'Dungeons', 'Bounty Board', 'Quest Log', 'Daily Reward', 'Next Goals', 'Main Quest' } },
    { id = 'rifts', name = 'Rifts', cards = { 'Rifts', 'Rift Atlas', 'Waystone Atlas', 'Ember Atlas' } },
    { id = 'trials', name = 'Trials', cards = { 'Infinity Tower', 'Slaughtering Grounds', 'Ember Descent', 'Raid: Ashen Sepulchre', 'Boss Spawns' } },
    { id = 'season', name = 'Season', cards = { 'Season', 'Season Pass', 'Weekly Chest', 'Ember Cache', 'Events' } },
    { id = 'tasks', name = 'Tasks', cards = { 'Kill Tasks', 'Task Tracker', 'Quest Tracker', 'Goal Board' } },
    { id = 'war', name = 'War', cards = { 'Arena', 'Battleground', 'Scorched Marches', 'Guild Siege', 'Guild Wars', 'Realm War' } },
  } },
  { id = 'trade', name = 'Trade', glyph = 'coins', tabs = {
    { id = 'shop', name = 'Shop', cards = { 'Market', 'Bank', 'Supply Stash', 'Crafting Bench' } },
    { id = 'craft', name = 'Craft', cards = { 'Salvage', 'Professions', 'Orb Exchange', 'Recipe Cube' } },
    { id = 'finder', name = 'Finder', cards = { 'Item Finder', 'Ancestral Store' } },
  } },
  { id = 'social', name = 'Social', glyph = 'heads', tabs = {
    { id = 'people', name = 'People', cards = { 'Guild', 'VIP List', 'Inspect Player', 'Mentors' } },
    { id = 'community', name = 'Community', cards = { 'Community', 'Referral', 'Leaderboards', 'Notifications' } },
  } },
  { id = 'system', name = 'System', glyph = 'gear', tabs = {
    { id = 'basics', name = 'Basics', cards = { 'Options', 'Hotkeys', 'Codex', 'Help Search', 'Logout', 'Exit' } },
    { id = 'settings', name = 'Settings', cards = { 'Sound', 'Buff Bar', 'New Window Look', 'Accessibility' } },
    { id = 'library', name = 'Library', cards = { 'Chronicle', 'Patch Notes', 'Server Info' } },
    { id = 'support', name = 'Support', cards = { 'Services', 'Report a Bug', 'Report a Player', 'Join Discord', 'Credits' } },
    { id = 'developer', name = 'Developer', cards = { 'Console', 'Performance' } },
    { id = 'staff', name = 'Staff', cards = { 'Admin Panel', 'DAT Offset Studio' } },
  } },
}

-- the old category ids (CATEGORIES in chaos_topbar.lua, the first argument of addEntry) -> the hub that holds them
T.CATEGORY_HUB = { character = 'hero', hunt = 'hunt', adventure = 'adventure', chaos = 'adventure', economy = 'trade',
  social = 'social', system = 'system', admin = 'system' }

-- entries the hubs leave out on purpose (owner decision of the hub design): still run by ChaosTopBar.run(text)
-- (Goal Tracker: the same text over the map as Quest Tracker, owner 2026-12-23)
T.DROPPED = { ['Unjustified Points'] = true, ['Crafting Tables'] = true, ['Goal Tracker'] = true }
-- (UI revamp batch 7: Crafting Bench, Salvage and Recipe Cube open the Forge, Salvage and Recipe Cube tabs of one
-- Crafting window, game_crafting; the Guide is its fourth tab. Professions and Orb Exchange stay their own windows.)
-- (UI revamp batch 8: the Passive Tree card opens the tree; its toolbar opens one Build window with the Auto build,
-- Build Code, Trends and Stats tabs, and one Paragon window with the Paragon and Mastery tabs. Charms, Chaos Pact and
-- Deck of Cards keep their own windows, on the kit, with their card texts.)
-- (UI revamp batch 9: Party Finder and Group Queue open the Browse and Queue tabs of one Groups window, game_partyfinder;
-- Guild Wars opens the war entries of the Guild window's side rail, game_guild. Both cards keep their hubs and texts.)

-- entries that sit in the slot of another one, shown only where the other window is missing (CATEGORIES `unless`)
T.SHARED = { ['Spell List'] = 'Spellbook', ['Hunt Analyser'] = 'Hunt Tracker' }

-- entries on no tab that still work as a pin on the bar (the Store has its own button there, owner 2026-11-14)
-- (UI revamp batch 6: the Store is one window with the Shop, Donate and Gift Coins tabs; the Bank card opens one window
-- with the Deposit, Withdraw and Transfer tabs)
T.PIN_ONLY = { ['Store'] = true }

-- entries only the text menu shows (the way back from the text menu to the hubs)
T.TEXT_ONLY = { ['Menu Style'] = true }

return T
