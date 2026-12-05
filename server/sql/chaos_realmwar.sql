-- Realm War (O864; data/scripts/chaos/realmwar.lua, realmwar_core.lua, realmwar_config.lua; server/README.md "Realm War (O864)").
-- realmwar.lua also creates the tables at startup when the war is on (realmwar_config.lua enabled = true).
-- Run once: mysql -u USER -p DB < chaos_realmwar.sql

-- the side of an account (owner_id = account id; the character id when realmwar_config.lua accountWide = false) in a realm
-- (0 = standard, a season realm has its own side). season / used: the side changes of that war season; pending: a change
-- queued for the next week turn (paid in Conquest Tokens then)
CREATE TABLE IF NOT EXISTS `chaos_realmwar_side` (
  `owner_id` int(11) NOT NULL,
  `realm` int(11) NOT NULL DEFAULT 0,
  `side` varchar(4) NOT NULL DEFAULT '',
  `season` int(11) NOT NULL DEFAULT 0,
  `used` int(11) NOT NULL DEFAULT 0,
  `pending` varchar(4) NOT NULL DEFAULT '',
  `chosen_at` int(10) unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY (`owner_id`, `realm`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

-- a character's war week (week = YYYYMMDD of its Monday): its side that week, points (all), cap_pts (the activity points
-- under the weekly cap), the war day's activity (daily falloff), the fraction carried (x1000), Frontier Field wins, points per
-- zone ("3:120,5:40"), contract progress ("a,b,c") and done bits, the supported zone, the chest of the settled week
-- (reward = victory / consolation, claimed = 1 once taken) and the tester flag (never in the score or a list)
CREATE TABLE IF NOT EXISTS `chaos_realmwar_points` (
  `player_id` int(11) NOT NULL,
  `week` int(10) unsigned NOT NULL,
  `side` varchar(4) NOT NULL DEFAULT '',
  `points` int(11) NOT NULL DEFAULT 0,
  `cap_pts` int(11) NOT NULL DEFAULT 0,
  `day` int(10) unsigned NOT NULL DEFAULT 0,
  `day_act` int(11) NOT NULL DEFAULT 0,
  `carry` int(11) NOT NULL DEFAULT 0,
  `field_wins` int(11) NOT NULL DEFAULT 0,
  `zones` varchar(128) NOT NULL DEFAULT '',
  `prog` varchar(32) NOT NULL DEFAULT '',
  `done` tinyint(3) unsigned NOT NULL DEFAULT 0,
  `support` tinyint(3) unsigned NOT NULL DEFAULT 0,
  `reward` varchar(12) NOT NULL DEFAULT '',
  `claimed` tinyint(1) NOT NULL DEFAULT 0,
  `tester` tinyint(1) NOT NULL DEFAULT 0,
  PRIMARY KEY (`player_id`, `week`),
  KEY `week_side` (`week`, `side`),
  FOREIGN KEY (`player_id`) REFERENCES `players` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

-- the 9 Frontier zones: the running week, the bar at its start and now, the owner (flip with hysteresis), the week's zone
-- points per side (testers left out), the realm boss (its side, alive, next spawn) and the boss hold points per side
CREATE TABLE IF NOT EXISTS `chaos_realmwar_zones` (
  `zone` tinyint(3) unsigned NOT NULL,
  `week` int(10) unsigned NOT NULL DEFAULT 0,
  `bar_start` int(11) NOT NULL DEFAULT 0,
  `bar` int(11) NOT NULL DEFAULT 0,
  `owner` varchar(4) NOT NULL DEFAULT '',
  `sky_points` int(11) NOT NULL DEFAULT 0,
  `hell_points` int(11) NOT NULL DEFAULT 0,
  `boss_side` varchar(8) NOT NULL DEFAULT '',
  `boss_alive` tinyint(1) NOT NULL DEFAULT 0,
  `boss_next` int(10) unsigned NOT NULL DEFAULT 0,
  `hold_sky` int(11) NOT NULL DEFAULT 0,
  `hold_hell` int(11) NOT NULL DEFAULT 0,
  PRIMARY KEY (`zone`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

-- one row per settled week: the war season, points and active players per side, the averages (x10) that decided it, the
-- winner ('' = a draw) and the side that had the loser bonus that week
CREATE TABLE IF NOT EXISTS `chaos_realmwar_weeks` (
  `week` int(10) unsigned NOT NULL,
  `season` int(11) NOT NULL DEFAULT 1,
  `sky_points` int(11) NOT NULL DEFAULT 0,
  `hell_points` int(11) NOT NULL DEFAULT 0,
  `sky_active` int(11) NOT NULL DEFAULT 0,
  `hell_active` int(11) NOT NULL DEFAULT 0,
  `sky_avg` int(11) NOT NULL DEFAULT 0,
  `hell_avg` int(11) NOT NULL DEFAULT 0,
  `winner` varchar(4) NOT NULL DEFAULT '',
  `bonus` varchar(4) NOT NULL DEFAULT '',
  `settled_at` int(10) unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY (`week`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;
