-- Session recap on reconnect (O889, data/scripts/chaos/session_recap.lua). session_recap.lua also creates the table at
-- startup when it is missing (session_recap_core.lua K.createSql, the same columns). Run once:
-- mysql -u USER -p DB < chaos_session_recap.sql

-- one row per character: its last hunt session (hunt.lua) at logout, shown once at the next login (shown = 1 after)
CREATE TABLE IF NOT EXISTS `chaos_session_recap` (
  `player_id` int(11) NOT NULL,
  `ended_at` int(10) unsigned NOT NULL DEFAULT 0,
  `seconds` int(10) unsigned NOT NULL DEFAULT 0,
  `xp` bigint(20) NOT NULL DEFAULT 0,
  `loot` bigint(20) NOT NULL DEFAULT 0,
  `profit` bigint(20) NOT NULL DEFAULT 0,
  `kills` int(10) unsigned NOT NULL DEFAULT 0,
  `top_name` varchar(64) NOT NULL DEFAULT '',
  `top_count` int(10) unsigned NOT NULL DEFAULT 0,
  `drop_name` varchar(64) NOT NULL DEFAULT '',
  `shown` tinyint(1) unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY (`player_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;
