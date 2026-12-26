-- Guild levels and guild halls (data/scripts/chaos/guild.lua, guild_hall.lua). Run after the stock TFS schema
-- (guilds, players): mysql -u USER -p DB < chaos_guild.sql. guild.lua also creates these tables at startup if missing.

-- One row per guild: guild XP (the level is derived from it with guild_config.lua's curve and kept for the website)
-- and the guild bank. No foreign key: a disbanded guild's bank and log stay for the staff.
CREATE TABLE IF NOT EXISTS `chaos_guild` (
  `guild_id` int(11) NOT NULL,
  `xp` bigint(20) unsigned NOT NULL DEFAULT 0,
  `level` smallint(5) unsigned NOT NULL DEFAULT 1,
  `bank` bigint(20) unsigned NOT NULL DEFAULT 0,
  `updated_at` int(10) unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY (`guild_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

-- Contribution log: guild XP per member, week (Monday 06:00 key), day and source (exp, bounty, rift, worldboss,
-- siege, goblin, invasion..., siegeResult with player_id 0). Feeds the members list, the daily caps and the weekly board.
CREATE TABLE IF NOT EXISTS `chaos_guild_contrib` (
  `guild_id` int(11) NOT NULL,
  `player_id` int(11) NOT NULL,
  `week` int(10) unsigned NOT NULL,
  `day` int(10) unsigned NOT NULL,
  `source` varchar(24) NOT NULL,
  `amount` int(10) unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY (`guild_id`, `player_id`, `week`, `day`, `source`),
  KEY `chaos_guild_contrib_week` (`week`, `guild_id`),
  KEY `chaos_guild_contrib_player` (`player_id`, `day`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

-- Staff-visible log of everything that moves gold or items, and of the hall: deposit, withdraw, hall, upgrade, rent,
-- put / take (Guild Stash), refund, level. amount = gold; item_id / count for the stash.
CREATE TABLE IF NOT EXISTS `chaos_guild_log` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `guild_id` int(11) NOT NULL,
  `at` int(10) unsigned NOT NULL,
  `player_id` int(11) NOT NULL DEFAULT 0,
  `player_name` varchar(64) NOT NULL DEFAULT '',
  `action` varchar(16) NOT NULL,
  `amount` bigint(20) NOT NULL DEFAULT 0,
  `item_id` int(11) NOT NULL DEFAULT 0,
  `count` int(11) NOT NULL DEFAULT 0,
  `text` varchar(255) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `chaos_guild_log_guild` (`guild_id`, `id`),
  KEY `chaos_guild_log_at` (`at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

-- Trophy counters per guild: worldboss (participations), bounty, rift (runs), riftBest (highest tier), siegeWins,
-- sieges, invasion, goblin.
CREATE TABLE IF NOT EXISTS `chaos_guild_stats` (
  `guild_id` int(11) NOT NULL,
  `stat` varchar(24) NOT NULL,
  `value` bigint(20) NOT NULL DEFAULT 0,
  PRIMARY KEY (`guild_id`, `stat`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

-- Guild halls: the slot of the runtime-built instance and the rent. Deleted with the guild (the slot is reused).
CREATE TABLE IF NOT EXISTS `chaos_guild_hall` (
  `guild_id` int(11) NOT NULL,
  `slot` smallint(5) unsigned NOT NULL,
  `bought_at` int(10) unsigned NOT NULL,
  `paid_until` int(10) unsigned NOT NULL,
  PRIMARY KEY (`guild_id`),
  UNIQUE KEY `chaos_guild_hall_slot` (`slot`),
  CONSTRAINT `chaos_guild_hall_guilds_fk` FOREIGN KEY (`guild_id`) REFERENCES `guilds` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

CREATE TABLE IF NOT EXISTS `chaos_guild_upgrades` (
  `guild_id` int(11) NOT NULL,
  `upgrade` varchar(16) NOT NULL,
  `tier` tinyint(3) unsigned NOT NULL DEFAULT 0,
  `bought_at` int(10) unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY (`guild_id`, `upgrade`),
  CONSTRAINT `chaos_guild_upgrades_guilds_fk` FOREIGN KEY (`guild_id`) REFERENCES `guilds` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

-- Guild Stash: one row per item or stack. attrs = the item's attributes as text (guild_core.lua encodeAttrs).
-- No foreign key: the items of a disbanded guild stay for the staff.
CREATE TABLE IF NOT EXISTS `chaos_guild_depot` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `guild_id` int(11) NOT NULL,
  `item_id` int(11) NOT NULL,
  `count` int(11) NOT NULL DEFAULT 1,
  `name` varchar(255) NOT NULL DEFAULT '',
  `attrs` text NOT NULL,
  `added_by` int(11) NOT NULL DEFAULT 0,
  `added_at` int(10) unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  KEY `chaos_guild_depot_guild` (`guild_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

-- ---------------------------------------------------------------- Guild Stash window (O1006, guild_stash_core.lua)
-- Migration-safe: run again on a server that has the tables of before, nothing is lost. Old entries are tab 1, not pinned.
ALTER TABLE `chaos_guild_depot` ADD COLUMN IF NOT EXISTS `tab` tinyint(3) unsigned NOT NULL DEFAULT 1,
  ADD COLUMN IF NOT EXISTS `pinned` tinyint(1) unsigned NOT NULL DEFAULT 0;
-- the stash log lines carry the tab and the rule that allowed the put or take
ALTER TABLE `chaos_guild_log` ADD COLUMN IF NOT EXISTS `tab` tinyint(3) unsigned NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS `rule` varchar(64) NOT NULL DEFAULT '';

-- the tabs of a guild: a row per bought tab (2..) and per named tab (tab 1 has bought_at 0)
CREATE TABLE IF NOT EXISTS `chaos_guild_stash_tabs` (
  `guild_id` int(11) NOT NULL,
  `tab` tinyint(3) unsigned NOT NULL,
  `name` varchar(32) NOT NULL DEFAULT '',
  `bought_at` int(10) unsigned NOT NULL DEFAULT 0,
  `bought_by` int(11) NOT NULL DEFAULT 0,
  PRIMARY KEY (`guild_id`, `tab`),
  CONSTRAINT `chaos_guild_stash_tabs_guilds_fk` FOREIGN KEY (`guild_id`) REFERENCES `guilds` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

-- permission rules: who (rank 1-2 or a player), applies to (all, a category, an item), access (all tabs or one),
-- view / deposit / withdraw, daily limit (-1 = unlimited). The most specific rule wins (guild_stash_core.lua S.resolve).
CREATE TABLE IF NOT EXISTS `chaos_guild_stash_rules` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `guild_id` int(11) NOT NULL,
  `who` varchar(8) NOT NULL,
  `who_id` int(11) NOT NULL,
  `scope` varchar(10) NOT NULL DEFAULT 'all',
  `scope_id` varchar(16) NOT NULL DEFAULT '',
  `tab` tinyint(3) unsigned NOT NULL DEFAULT 0,
  `can_view` tinyint(1) unsigned NOT NULL DEFAULT 1,
  `can_deposit` tinyint(1) unsigned NOT NULL DEFAULT 1,
  `can_withdraw` tinyint(1) unsigned NOT NULL DEFAULT 1,
  `daily_limit` int(11) NOT NULL DEFAULT -1,
  `set_by` int(11) NOT NULL DEFAULT 0,
  `set_at` int(10) unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  KEY `chaos_guild_stash_rules_guild` (`guild_id`),
  CONSTRAINT `chaos_guild_stash_rules_guilds_fk` FOREIGN KEY (`guild_id`) REFERENCES `guilds` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

-- the guild's own stash settings: vice-leaders may edit member rules, the new member wait in days
CREATE TABLE IF NOT EXISTS `chaos_guild_stash_settings` (
  `guild_id` int(11) NOT NULL,
  `vice_edit` tinyint(1) unsigned NOT NULL DEFAULT 0,
  `new_days` smallint(5) unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY (`guild_id`),
  CONSTRAINT `chaos_guild_stash_settings_guilds_fk` FOREIGN KEY (`guild_id`) REFERENCES `guilds` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

-- when a character was first seen in its guild (the stock guild_membership has no date). 0 = a member before O1006.
-- guild.lua writes those rows at the start while the table is empty. Not here: this file runs again at every update, and a
-- member who joined since would count as an old one who never waits.
CREATE TABLE IF NOT EXISTS `chaos_guild_stash_members` (
  `player_id` int(11) NOT NULL,
  `guild_id` int(11) NOT NULL,
  `joined_at` int(10) unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY (`player_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

-- withdrawals a day per member and rule (day = Brasilia YYYYMMDD; rows older than a week are deleted at startup)
CREATE TABLE IF NOT EXISTS `chaos_guild_stash_daily` (
  `guild_id` int(11) NOT NULL,
  `player_id` int(11) NOT NULL,
  `day` int(10) unsigned NOT NULL,
  `rule_key` varchar(24) NOT NULL,
  `count` int(11) NOT NULL DEFAULT 0,
  PRIMARY KEY (`guild_id`, `player_id`, `day`, `rule_key`),
  KEY `chaos_guild_stash_daily_day` (`day`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;
