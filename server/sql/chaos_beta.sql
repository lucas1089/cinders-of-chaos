-- Beta starter coins (data/scripts/chaos/beta.lua, beta_core.lua): one row per account that got its beta Chaos Coins,
-- so the grant is given once per account, across restarts. beta.lua also creates this table at startup if it is missing.
-- Wiped with the beta (docs/BETA.md section 9 truncates every chaos_* table but a few).
CREATE TABLE IF NOT EXISTS `chaos_beta_grants` (
  `account_id` int(11) NOT NULL,
  `kind` varchar(16) NOT NULL DEFAULT 'starter',
  `coins` int(11) NOT NULL DEFAULT 0,
  `player_id` int(11) NOT NULL DEFAULT 0,
  `granted_at` bigint(20) NOT NULL DEFAULT 0,
  `state` varchar(8) NOT NULL DEFAULT 'legacy',
  `credit_ref` varchar(48) NOT NULL DEFAULT '',
  PRIMARY KEY (`account_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;
-- state: 'pending' = the coins are owed, 'paid' = they went in (with credit_ref, the attempt that did it), 'legacy' = a row
-- from before the states: never paid again by itself. A table from before gets the columns here (and in beta.lua).
ALTER TABLE `chaos_beta_grants` ADD COLUMN IF NOT EXISTS `state` varchar(8) NOT NULL DEFAULT 'legacy',
  ADD COLUMN IF NOT EXISTS `credit_ref` varchar(48) NOT NULL DEFAULT '';
