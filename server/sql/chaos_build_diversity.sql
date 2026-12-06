-- Build diversity (O873; build_trends.lua, server/README.md "Build diversity (O873)"): per daily snapshot and class (0 = the
-- ladder) the characters counted, the distinct builds (rotation spell set + element + keystones), the share of the most played
-- build (per mille) and how many builds make 50% and 80% of the characters. No character name or id. build_trends.lua creates it
-- at startup too; the text is ChaosBuildTrendsCore.diversitySchemaSql (tests/build_trends_test.lua compares both).
CREATE TABLE IF NOT EXISTS `chaos_build_diversity` (`snapshot` int unsigned NOT NULL, `class_base` smallint unsigned NOT NULL, `class_name` varchar(32) NOT NULL DEFAULT '', `total` int unsigned NOT NULL DEFAULT 0, `builds` int unsigned NOT NULL DEFAULT 0, `top_share` smallint unsigned NOT NULL DEFAULT 0, `n50` int unsigned NOT NULL DEFAULT 0, `n80` int unsigned NOT NULL DEFAULT 0, PRIMARY KEY (`snapshot`, `class_base`)) ENGINE=InnoDB DEFAULT CHARSET=utf8;
