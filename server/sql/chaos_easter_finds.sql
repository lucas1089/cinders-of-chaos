-- Ember Easter (data/scripts/chaos/easter_event.lua, O924): the hidden eggs found per Brasilia day (YYYYMMDD) and spot (the
-- spot's index in easter_event_config.lua hunt.towns), the character that found it first. easter_event.lua also creates
-- the table when it is missing. Safe to run more than once.
CREATE TABLE IF NOT EXISTS `chaos_easter_finds` (
  `day` int(10) unsigned NOT NULL,
  `spot` smallint(5) unsigned NOT NULL,
  `player_id` int(11) NOT NULL,
  PRIMARY KEY (`day`, `spot`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;
