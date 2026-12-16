-- Staff allowances for shared connections (/ipallow, data/scripts/chaos/multiclient.lua; also created at startup).
-- ip is the engine's number (Player:getIp()). Expired rows are deleted at startup.
CREATE TABLE IF NOT EXISTS `chaos_ip_allow` (
  `ip` int unsigned NOT NULL,
  `until_time` int unsigned NOT NULL,
  `by_name` varchar(32) NOT NULL DEFAULT '',
  `reason` varchar(128) NOT NULL DEFAULT '',
  `created` int unsigned NOT NULL,
  PRIMARY KEY (`ip`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;