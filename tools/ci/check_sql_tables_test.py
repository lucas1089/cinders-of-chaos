#!/usr/bin/env python3
"""Tests of tools/ci/check_sql_tables.py (O953): references, literal and runtime creators, the policy, exceptions."""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_sql_tables as cst  # noqa: E402


def run(files, policy, allowed=None):
    created, refs = cst.scan(files)
    return cst.problems(created, refs, policy, allowed or {}), created, refs


class ScanTests(unittest.TestCase):
    def test_literal_reference_needs_a_create(self):
        files = [("server/data/scripts/chaos/foo.lua",
                  'db.storeQuery("SELECT `a` FROM `chaos_foo` WHERE 1")\n'
                  'db.query("INSERT INTO chaos_bar (a) VALUES (1)")')]
        out, _c, refs = run(files, {"chaos_foo": {}, "chaos_bar": {}})
        self.assertEqual(sorted(refs), ["chaos_bar", "chaos_foo"])
        self.assertEqual(len(out), 2)
        self.assertTrue(all("no CREATE TABLE" in line for line in out))

    def test_sql_file_creates(self):
        files = [("server/sql/chaos_foo.sql", "CREATE TABLE IF NOT EXISTS `chaos_foo` (`a` int);"),
                 ("server/data/scripts/chaos/foo.lua", 'db.query("UPDATE `chaos_foo` SET a = 1")')]
        out, created, _r = run(files, {"chaos_foo": {}})
        self.assertEqual(out, [])
        self.assertIn("chaos_foo", created)

    def test_website_installer_creates(self):
        files = [("website/setup/install.php", "$db->exec('CREATE TABLE IF NOT EXISTS chaos_site (id int)');"),
                 ("website/overlay/plugins/chaos/x.php", "$q = 'SELECT * FROM chaos_site';")]
        out, _c, _r = run(files, {"chaos_site": {}})
        self.assertEqual(out, [])

    def test_runtime_creator_from_a_config_constant(self):
        files = [("server/data/scripts/chaos/gift_config.lua", 'C.table = "chaos_gift"\n'),
                 ("server/data/scripts/chaos/gift.lua",
                  'db.query("CREATE TABLE IF NOT EXISTS `" .. cfg.table .. "` (`a` int)")\n')]
        out, created, refs = run(files, {"chaos_gift": {}})
        self.assertEqual(out, [])
        self.assertIn("chaos_gift", created)
        self.assertIn("chaos_gift", refs)

    def test_runtime_creator_with_format(self):
        files = [("server/data/scripts/chaos/mig_config.lua", '\ttable = "chaos_mig",\n'),
                 ("server/data/scripts/chaos/mig_core.lua",
                  'string.format("CREATE TABLE IF NOT EXISTS `%s` (`a` int)", cfg.table)\n')]
        out, created, _r = run(files, {"chaos_mig": {}})
        self.assertEqual(out, [])
        self.assertIn("chaos_mig", created)

    def test_constant_of_another_system_is_not_created(self):
        files = [("server/data/scripts/chaos/other_config.lua", 'local TABLE = "chaos_other"\n'),
                 ("server/data/scripts/chaos/gift.lua",
                  'db.query("CREATE TABLE IF NOT EXISTS `" .. T .. "` (`a` int)")\n')]
        out, created, _r = run(files, {"chaos_other": {}})
        self.assertNotIn("chaos_other", created)
        self.assertEqual(len(out), 1)

    def test_constant_keys_only(self):
        files = [("server/data/scripts/chaos/x.lua", 'local name = "chaos_not_a_table"\nlocal T = "chaos_t"\n')]
        _o, _c, refs = run(files, {})
        self.assertEqual(sorted(refs), ["chaos_t"])

    def test_english_prose_is_no_sql(self):
        files = [("server/data/lib/x.lua", "-- ids from chaos_pack36_fx_ids, read from chaos_roll\n"
                                          "local a = 1 -- update chaos_flux later\n")]
        _o, _c, refs = run(files, {})
        self.assertEqual(refs, {})

    def test_constants_file_tables(self):
        text = 'Chaos.tables = {\n\tshop = "chaos_shop_coins",\n}\nChaos.tables.extra = "chaos_extra"\n'
        files = [("server/data/scripts/chaos/chaos_constants.lua", text)]
        _o, _c, refs = run(files, {})
        self.assertEqual(sorted(refs), ["chaos_extra", "chaos_shop_coins"])

    def test_policy_gap(self):
        files = [("server/sql/chaos_foo.sql", "CREATE TABLE `chaos_foo` (`a` int);")]
        out, _c, _r = run(files, {})
        self.assertEqual(len(out), 1)
        self.assertIn("launch wipe", out[0])

    def test_allowed_and_stale_allowed(self):
        files = [("server/data/scripts/chaos/x.lua", 'db.query("DELETE FROM `chaos_base_made`")'),
                 ("server/sql/chaos_y.sql", "CREATE TABLE `chaos_y` (`a` int);")]
        out, _c, _r = run(files, {"chaos_y": {}}, {"chaos_base_made": "the base makes it"})
        self.assertEqual(out, [])
        out, _c, _r = run(files, {"chaos_y": {}}, {"chaos_base_made": "r", "chaos_y": "r", "chaos_gone": "r"})
        self.assertEqual(len(out), 2)
        self.assertTrue(any("chaos_y: in ALLOWED but a CREATE" in line for line in out))
        self.assertTrue(any("chaos_gone: in ALLOWED but nothing" in line for line in out))

    def test_tests_are_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = os.path.join(tmp, "server", "data", "scripts", "chaos")
            os.makedirs(d)
            with open(os.path.join(d, "x_test.lua"), "w") as fh:
                fh.write('db.query("SELECT 1 FROM `chaos_fake`")')
            t = os.path.join(tmp, "server", "tools", "tests")
            os.makedirs(t)
            with open(os.path.join(t, "y.lua"), "w") as fh:
                fh.write('db.query("SELECT 1 FROM `chaos_fake2`")')
            with open(os.path.join(d, "z.lua"), "w") as fh:
                fh.write('db.query("SELECT 1 FROM `chaos_real`")')
            rels = [rel for rel, _t in cst.iter_files(tmp)]
            self.assertEqual(rels, [os.path.join("server", "data", "scripts", "chaos", "z.lua")])

    def test_stem(self):
        self.assertEqual(cst.stem("a/b/foo_core.lua"), "foo")
        self.assertEqual(cst.stem("a/b/foo_config.lua"), "foo")
        self.assertEqual(cst.stem("a/b/foo.lua"), "foo")


class RepositoryTests(unittest.TestCase):
    def test_repository_passes(self):
        self.assertEqual(cst.main([cst.ROOT]), 0)

    def test_known_runtime_tables(self):
        created, _refs = cst.scan(cst.iter_files(cst.ROOT))
        for name in ("chaos_aniversario_gifts", "chaos_currency_migration", "chaos_soul_album"):
            self.assertIn(name, created)


if __name__ == "__main__":
    unittest.main()
