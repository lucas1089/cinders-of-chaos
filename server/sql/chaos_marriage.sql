-- Marriage (O935): data/lib/chaos_marriage.lua, data/scripts/chaos/marriage.lua (server/README.md "Marriage (O935)").
-- marriage.lua also creates the table at startup when it is missing. Run once: mysql -u USER -p DB < chaos_marriage.sql

-- one row per character: status 1 a proposal made to spouse_id, 2 the proposal accepted (the celebration waits),
-- 3 married; no row = not married. Deleting either character removes the row (both foreign keys cascade), so a
-- deleted character frees its partner.
CREATE TABLE IF NOT EXISTS `chaos_marriage` (
  `player_id` int(11) NOT NULL,
  `spouse_id` int(11) DEFAULT NULL,
  `status` tinyint(3) unsigned NOT NULL DEFAULT 0,
  `proposed_at` int(10) unsigned NOT NULL DEFAULT 0,
  `married_at` int(10) unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY (`player_id`),
  KEY `spouse` (`spouse_id`),
  FOREIGN KEY (`player_id`) REFERENCES `players` (`id`) ON DELETE CASCADE,
  FOREIGN KEY (`spouse_id`) REFERENCES `players` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8;
