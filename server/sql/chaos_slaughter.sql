-- The Slaughtering Grounds (data/scripts/chaos/slaughter.lua; numbers: slaughter_config.lua; server/README.md
-- "Slaughtering Grounds (O1177)"). Safe to run more than once; slaughter.lua creates the same tables at startup.
-- chaos_slaughter: the best results of a character per season (the Infinity Tower's) and mode (0 solo, 1 group of 2 to 4).
--   wave / wave_time: the highest cleared wave and the seconds it took; mark_time: the shortest time to clear wave
--   `markWave`, 0 never. *_run names the run (its members share it, one line on the ladder), *_team its members.
-- chaos_slaughter_pending: loot on its way to a character (a fall, a logout, a restart); the row goes once the items are saved
--   with the character. held = 1: the copy of the last rest of a run that goes on (O1255); a crash turns it into a pay at the next login.
CREATE TABLE IF NOT EXISTS `chaos_slaughter` (`season` int(10) unsigned NOT NULL, `player_id` int(11) NOT NULL,
  `mode` tinyint(3) unsigned NOT NULL, `wave` smallint(5) unsigned NOT NULL DEFAULT 0,
  `wave_time` int(10) unsigned NOT NULL DEFAULT 0, `wave_run` varchar(24) NOT NULL DEFAULT '',
  `wave_team` varchar(160) NOT NULL DEFAULT '', `mark_time` int(10) unsigned NOT NULL DEFAULT 0,
  `mark_run` varchar(24) NOT NULL DEFAULT '', `mark_team` varchar(160) NOT NULL DEFAULT '',
  `runs` int(10) unsigned NOT NULL DEFAULT 0, `updated_at` int(10) unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY (`season`, `player_id`, `mode`), KEY `chaos_slaughter_wave` (`season`, `mode`, `wave`, `wave_time`),
  CONSTRAINT `chaos_slaughter_players_fk` FOREIGN KEY (`player_id`) REFERENCES `players` (`id`) ON DELETE CASCADE)
  ENGINE=InnoDB DEFAULT CHARSET=utf8;

CREATE TABLE IF NOT EXISTS `chaos_slaughter_pending` (`id` int(11) NOT NULL AUTO_INCREMENT, `player_id` int(11) NOT NULL,
  `wave` smallint(5) unsigned NOT NULL DEFAULT 0, `keep` tinyint(3) unsigned NOT NULL DEFAULT 100,
  `gold` bigint(20) unsigned NOT NULL DEFAULT 0, `items` mediumtext NOT NULL, `created_at` int(10) unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`), KEY `chaos_slaughter_pending_player` (`player_id`),
  CONSTRAINT `chaos_slaughter_pending_players_fk` FOREIGN KEY (`player_id`) REFERENCES `players` (`id`) ON DELETE CASCADE)
  ENGINE=InnoDB DEFAULT CHARSET=utf8;
ALTER TABLE `chaos_slaughter_pending` ADD COLUMN IF NOT EXISTS `held` tinyint(3) unsigned NOT NULL DEFAULT 0;
