-- Self-Found race (data/scripts/chaos/ssf_race.lua, ssf_race_core.lua, ssf_race_config.lua; server/README.md "Self-Found race
-- (O876)"). Run after the stock TFS schema (players):
--   mysql -u USER -p DB < chaos_ssf_race.sql
-- ssf_race.lua also creates the table at startup when it is missing.

-- One row per character that joined the race. joined_at = when it said yes at its first login; left_at = when it left the race for
-- good (0 = still racing; the website bazaar refuses a character with a row of left_at 0); best_level / best_at = the highest level
-- reached in the race and when (the race ladder, !ssfrace top). Tester bots are never asked.
CREATE TABLE IF NOT EXISTS `chaos_ssf_race` (
  `player_id` int(11) NOT NULL,
  `joined_at` int(10) unsigned NOT NULL DEFAULT 0,
  `left_at` int(10) unsigned NOT NULL DEFAULT 0,
  `best_level` int(10) unsigned NOT NULL DEFAULT 0,
  `best_at` int(10) unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY (`player_id`),
  KEY `chaos_ssf_race_rank` (`left_at`, `best_level`, `best_at`),
  CONSTRAINT `chaos_ssf_race_players_fk` FOREIGN KEY (`player_id`) REFERENCES `players` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8;
