-- Known, made-up data of the backup and restore rehearsal (gate B13, tools/ci/ops_restore.sh), on the real schema: the base
-- server's and server/sql. No real account, name or address. Accents, quotes, line breaks and binary fields on purpose.
-- The guild ranks of each guild come from the trigger oncreate_guilds, as in the game.
SET NAMES utf8mb4;

INSERT INTO `accounts` (`id`, `name`, `password`, `type`, `premium_ends_at`, `email`, `creation`) VALUES
  (1, 'ensaio_dono', 'inventado-1', 1, 2000000000, 'dono@example.invalid', 1790000001),
  (2, 'ensaio_vice', 'inventado-2', 1, 0, 'vice@example.invalid', 1790000002),
  (3, 'ensaio_membro', 'inventado-3', 1, 0, 'membro@example.invalid', 1790000003),
  (4, 'ensaio_sem_boneco', 'inventado-4', 1, 0, 'vazio@example.invalid', 1790000004);

INSERT INTO `players` (`id`, `name`, `account_id`, `level`, `vocation`, `health`, `healthmax`, `experience`, `town_id`,
  `posx`, `posy`, `posz`, `conditions`, `lastlogin`, `balance`) VALUES
  (1, 'Conceição do Ensaio', 1, 512, 4, 9000, 9100, 2234567890123, 1, 1000, 1001, 7, X'00FF1A0D0A275C2200', 1798000001, 987654321098),
  (2, 'Ícaro Três Corações', 2, 88, 1, 700, 710, 11000000, 1, 1002, 1003, 6, X'01020304', 1798000002, 5),
  (3, 'João d''Água', 3, 8, 2, 185, 185, 4200, 2, 1004, 1005, 7, NULL, 1798000003, 0),
  (4, 'Ângela Sem Guilda', 3, 40, 3, 400, 400, 1000000, 2, 1006, 1007, 8, X'', 0, 77);

-- body (pid 1 to 10 are the slots), a bag and what is in it
INSERT INTO `player_items` (`player_id`, `pid`, `sid`, `itemtype`, `count`, `attributes`) VALUES
  (1, 1, 101, 2457, 1, X'0F00010800726172697479FF'),
  (1, 3, 102, 1988, 1, X''),
  (1, 102, 103, 2160, 100, X'0F64'),
  (1, 102, 104, 2400, 1, X'00271A5C0D0A2200FFFE'),
  (2, 5, 101, 2400, 1, X'2A'),
  (4, 10, 101, 2050, 1, X'');
INSERT INTO `player_depotitems` (`player_id`, `sid`, `pid`, `itemtype`, `count`, `attributes`) VALUES
  (1, 101, 1, 2160, 77, X'0F4D'), (1, 102, 101, 2472, 1, X'00FF00FF'), (2, 101, 1, 2148, 3, X'');
INSERT INTO `player_inboxitems` (`player_id`, `sid`, `pid`, `itemtype`, `count`, `attributes`) VALUES (2, 101, 0, 2598, 1, X'416C6F0A00');
INSERT INTO `player_storeinboxitems` (`player_id`, `sid`, `pid`, `itemtype`, `count`, `attributes`) VALUES (4, 101, 0, 2160, 1, X'00');
INSERT INTO `chaos_stash` (`player_id`, `item_id`, `count`) VALUES (1, 2160, 123456789012), (2, 2148, 9);
INSERT INTO `chaos_stash_items` (`player_id`, `item_id`, `count`, `codec`, `data`, `name`, `info`, `created_at`) VALUES
  (1, 2472, 1, 'blob', '00ff1a0d', 'Armadura da Ação', 'Linha um\nLinha "dois" d''água \\ fim', 1798000000);

-- two houses with an owner, one without; the items of a house are one binary row per tile
INSERT INTO `houses` (`id`, `owner`, `paid`, `name`, `rent`, `town_id`, `size`, `beds`) VALUES
  (1, 1, 1799000000, 'Mansão São João, nº 1', 5000, 1, 90, 2),
  (2, 2, 1799000001, 'Casa d''Água', 700, 1, 20, 1),
  (3, 0, 0, 'Casa sem dono', 300, 2, 12, 1);
INSERT INTO `house_lists` (`house_id`, `listid`, `list`) VALUES (1, 256, 'Ícaro Três Corações\nJoão d''Água'), (2, 257, 'Ângela Sem Guilda');
INSERT INTO `tile_store` (`house_id`, `data`) VALUES
  (1, UNHEX(REPEAT('E803E90307010000006009000A0D1A275C22', 300))), (1, X'E803EA0307010000007009FF'), (2, X'EA03EB03060100000000');

INSERT INTO `guilds` (`id`, `name`, `ownerid`, `creationdata`, `motd`) VALUES
  (1, 'Irmandade da Aflição', 1, 1791000000, 'Reunião às 20h: não faltem!'), (2, 'Só Eu', 4, 1791000001, '');
INSERT INTO `guild_ranks` (`guild_id`, `name`, `level`) VALUES (1, 'Capitão da Vigília', 1);
INSERT INTO `guild_membership` (`player_id`, `guild_id`, `rank_id`, `nick`)
  SELECT 1, 1, `id`, 'Mãe' FROM `guild_ranks` WHERE `guild_id` = 1 AND `level` = 3
  UNION ALL SELECT 2, 1, `id`, '' FROM `guild_ranks` WHERE `guild_id` = 1 AND `level` = 2
  UNION ALL SELECT 3, 1, `id`, 'João' FROM `guild_ranks` WHERE `guild_id` = 1 AND `name` = 'Capitão da Vigília'
  UNION ALL SELECT 4, 2, `id`, '' FROM `guild_ranks` WHERE `guild_id` = 2 AND `level` = 3;
INSERT INTO `guild_invites` (`player_id`, `guild_id`) VALUES (4, 1);
INSERT INTO `chaos_guild` (`guild_id`, `xp`, `level`, `bank`, `updated_at`) VALUES (1, 123456, 7, 5000000, 1798000000);

-- a crowd, so that a dump cut in half ends inside the data
INSERT INTO `accounts` (`id`, `name`, `password`, `email`, `creation`)
  SELECT 1000 + seq, CONCAT('povo_', seq), SHA2(CONCAT('inventado', seq), 256), CONCAT('povo', seq, '@example.invalid'), 1790000000 + seq
  FROM seq_1_to_500;
INSERT INTO `players` (`id`, `name`, `account_id`, `level`, `vocation`, `experience`, `lastlogin`)
  SELECT 1000 + seq, CONCAT('Povoação ', seq), 1000 + seq, 1 + seq MOD 300, seq MOD 5, seq * 1000, 1797000000 + seq FROM seq_1_to_500;
INSERT INTO `player_items` (`player_id`, `pid`, `sid`, `itemtype`, `count`, `attributes`)
  SELECT 1001 + seq MOD 500, 3, 101 + seq DIV 500, 2000 + seq MOD 900, 1 + seq MOD 100, UNHEX(MD5(seq)) FROM seq_0_to_19999;
