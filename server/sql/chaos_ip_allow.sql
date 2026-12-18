-- Staff allowances for shared connections (/ipallow, data/scripts/chaos/multiclient.lua; also created at startup).
-- ip_hash is the SHA-1 of CHAOS_MC_SALT .. "|" .. the address, never the address; the salt lives only in the server's
-- environment (/etc/chaos/chaos.env). Expired rows are deleted at startup, at a login of the connection and by the list.
CREATE TABLE IF NOT EXISTS `chaos_ip_allow` (
  `ip_hash` char(40) NOT NULL,
  `until_time` int unsigned NOT NULL,
  `by_name` varchar(32) NOT NULL DEFAULT '',
  `reason` varchar(128) NOT NULL DEFAULT '',
  `created` int unsigned NOT NULL,
  PRIMARY KEY (`ip_hash`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;