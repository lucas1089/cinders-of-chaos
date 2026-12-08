-- Soul Album (O930, data/scripts/chaos/soulalbum.lua; settings soulalbum_config.lua). soulalbum.lua also creates the table
-- at startup when it is missing. Run once: mysql -u USER -p DB < chaos_soul_album.sql

-- souls held per character and monster (the Bestiary's lower-case monster key); Soul Dust and the pages filled live in
-- the player storages 7103350-7103359
CREATE TABLE IF NOT EXISTS `chaos_soul_album` (
  `player_id` int(11) NOT NULL,
  `monster` varchar(64) NOT NULL,
  `souls` smallint(5) unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY (`player_id`, `monster`),
  CONSTRAINT `chaos_soul_album_players_fk` FOREIGN KEY (`player_id`) REFERENCES `players` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8;
