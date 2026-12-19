-- O919 (owner 2026-12-07; server/README.md "Bought and earned coins across seasons (O919)"): Chaos Coins in two buckets.
-- chaos_shop_coins.coins stays the balance players see. `bought` = its part bought with real money (donation packs with their
-- pack bonus and first-donation bonus): it never expires. The rest is earned: at a season rollover 25% of it, at most 500,
-- passes on (season_config.lua carry). The counted bought part is always LEAST(bought, coins), so a spend takes earned first.
--   bought          the bought part (may stand above coins after a plain spend; LEAST(bought, coins) counts)
--   rolled_season   the last season whose rollover this account had (one rollover per account and season)
--   bucket_init     0 = a row from before the buckets, still to split once (below); a new row is 1
--   pass            the season pass premium track's coins back (owner 2026-12-08): earned coins the rollover keeps whole;
--                   LEAST(pass, coins - the bought part) counts, so a spend takes them after the other earned coins
-- The split of an old row: bought = what the account paid in coins net (the credited chaos_coin_orders: coins + bonus +
-- first_bonus, less the reversal_coins of chaos_coin_payments: refunds and chargebacks taken back), at most the balance.
-- The rest is earned. Idempotent: only rows with bucket_init = 0, each set to 1 with its split. shop.lua runs the same split at
-- every startup (ChaosShop.repairBuckets), so a server that starts before this file ran is split the same way.
-- Nothing runs unless chaos_shop_coins exists. Named zz so the installer runs it after the other server/sql files.
SET @have = (SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'chaos_shop_coins');
SET @orders = (SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'chaos_coin_orders');
SET @pays = (SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'chaos_coin_payments');

-- the columns (an old row gets bucket_init 0, a row written later 1)
SET @q = IF(@have = 1, 'ALTER TABLE `chaos_shop_coins` ADD COLUMN IF NOT EXISTS `bought` int(11) NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS `rolled_season` smallint(5) unsigned NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS `bucket_init` tinyint(1) NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS `pass` int(11) NOT NULL DEFAULT 0', 'DO 0');
PREPARE s FROM @q; EXECUTE s; DEALLOCATE PREPARE s;
SET @q = IF(@have = 1, 'ALTER TABLE `chaos_shop_coins` ALTER COLUMN `bucket_init` SET DEFAULT 1', 'DO 0');
PREPARE s FROM @q; EXECUTE s; DEALLOCATE PREPARE s;

START TRANSACTION;
-- paid net per account
SET @q = IF(@have = 1 AND @orders = 1, CONCAT('UPDATE `chaos_shop_coins` c LEFT JOIN (SELECT o.`account_id`,
    SUM(o.`coins` + o.`bonus` + o.`first_bonus`) AS `paid` FROM `chaos_coin_orders` o WHERE o.`status` = ''credited''
    GROUP BY o.`account_id`) po ON po.`account_id` = c.`account_id`',
  IF(@pays = 1, ' LEFT JOIN (SELECT o.`account_id`, SUM(CASE WHEN p.`reversal` = '''' OR p.`reversal_coins` >= CASE WHEN p.`reversal` IN (''charged_back'', ''disputed'') OR p.`reversal_cents` <= 0 OR p.`amount_cents` <= 0 OR p.`reversal_cents` >= p.`amount_cents` THEN (o.`coins` + o.`bonus` + o.`first_bonus`) ELSE CAST(((o.`coins` + o.`bonus` + o.`first_bonus`) * p.`reversal_cents` - ((o.`coins` + o.`bonus` + o.`first_bonus`) * p.`reversal_cents`) % p.`amount_cents`) / p.`amount_cents` AS SIGNED) END THEN p.`reversal_coins` ELSE CASE WHEN p.`reversal` IN (''charged_back'', ''disputed'') OR p.`reversal_cents` <= 0 OR p.`amount_cents` <= 0 OR p.`reversal_cents` >= p.`amount_cents` THEN (o.`coins` + o.`bonus` + o.`first_bonus`) ELSE CAST(((o.`coins` + o.`bonus` + o.`first_bonus`) * p.`reversal_cents` - ((o.`coins` + o.`bonus` + o.`first_bonus`) * p.`reversal_cents`) % p.`amount_cents`) / p.`amount_cents` AS SIGNED) END END) AS `back`
    FROM `chaos_coin_payments` p JOIN `chaos_coin_orders` o ON o.`id` = p.`order_id` WHERE o.`status` = ''credited''
    GROUP BY o.`account_id`) pb ON pb.`account_id` = c.`account_id`', ''),
  ' SET c.`bought` = LEAST(c.`coins`, GREATEST(0, COALESCE(po.`paid`, 0)', IF(@pays = 1, ' - COALESCE(pb.`back`, 0)', ''), ')),
    c.`bucket_init` = 1 WHERE c.`bucket_init` = 0'), 'DO 0');
PREPARE s FROM @q; EXECUTE s; DEALLOCATE PREPARE s;
-- no donation tables: every old coin is earned
SET @q = IF(@have = 1 AND @orders = 0, 'UPDATE `chaos_shop_coins` SET `bought` = 0, `bucket_init` = 1 WHERE `bucket_init` = 0', 'DO 0');
PREPARE s FROM @q; EXECUTE s; DEALLOCATE PREPARE s;
COMMIT;
