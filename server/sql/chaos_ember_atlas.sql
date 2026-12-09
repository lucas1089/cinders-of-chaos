-- Ember Atlas (data/scripts/chaos/emberatlas.lua, O871 phase 3). emberatlas.lua also creates the table when it is
-- missing and the atlas is on. Run once: mysql -u USER -p DB < chaos_ember_atlas.sql

-- one row per character: `nodes` = the allocated node ids of emberatlas_config.lua (comma list; the start node is
-- implied). The points are not stored: they are read from the Rift and Waystone atlases and the Descent, Tower and
-- pocket boss records each time.
CREATE TABLE IF NOT EXISTS `chaos_ember_atlas` (
  `player_id` int(11) NOT NULL,
  `nodes` varchar(2048) NOT NULL DEFAULT '',
  `updated` int(10) unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY (`player_id`),
  CONSTRAINT `chaos_ember_atlas_player_fk` FOREIGN KEY (`player_id`) REFERENCES `players` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8;
