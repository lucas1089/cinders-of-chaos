-- Christmas event (data/scripts/chaos/xmas_event.lua, O795; table name in xmas_event_config.lua): the daily gifts an
-- account took at the town tree, per Brasilia day (YYYYMMDD). The cap is xmas_event_config.lua accountPerDay.
-- xmas_event.lua also creates the table when it is missing. Safe to run more than once.
CREATE TABLE IF NOT EXISTS `chaos_xmas_gifts` (
  `account_id` int(11) NOT NULL,
  `day` int(10) unsigned NOT NULL,
  `gifts` smallint(5) unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY (`account_id`, `day`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;
