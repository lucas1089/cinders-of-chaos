#!/usr/bin/env python3
"""Tests for tools/windows/world_package.py."""
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import world_package as WP  # noqa: E402

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
TEST_ACCOUNTS = os.path.join(REPO, 'tools', 'windows', 'test_accounts.sql')


def make_server(tmp, wid='campaign_world', prev='world', use_campaign=True):
    srv = os.path.join(tmp, 'server')
    wdir = os.path.join(srv, 'data', 'world')
    sdir = os.path.join(srv, 'sql-setup')
    bdir = os.path.join(srv, 'world-backups', '20261221-120000')
    os.makedirs(wdir)
    os.makedirs(sdir)
    os.makedirs(bdir)
    with open(os.path.join(srv, 'config.lua'), 'w', encoding='latin-1') as f:
        f.write('mapName = "%s"\n' % wid)
    with open(os.path.join(wdir, 'chaos_world.json'), 'w', encoding='utf-8') as f:
        json.dump({'schema': 'chaos-world-install/1', 'world': wid, 'previous_map': prev}, f)
    with open(os.path.join(wdir, wid + '.otbm'), 'wb') as f:
        f.write(b'active')
    if prev and prev != wid:
        for suf in ('.otbm', '-spawn.xml', '-house.xml'):
            with open(os.path.join(wdir, prev + suf), 'wb') as f:
                f.write(b'old')
    with open(os.path.join(wdir, wid + '.json'), 'w', encoding='utf-8') as f:
        json.dump({
            'id': wid,
            'towns': [{'id': 3, 'name': 'Fallback Town', 'temple': [40100, 40200, 7]}],
        }, f)
    if use_campaign:
        with open(os.path.join(wdir, wid + '-campaign.json'), 'w', encoding='utf-8') as f:
            json.dump({
                'cities': [{'id': 'ashfall', 'name': 'Ashfall', 'town': 1, 'temple': [40012, 40034, 7]}],
            }, f)
    shutil.copy2(TEST_ACCOUNTS, os.path.join(sdir, '99-test_accounts.sql'))
    return srv


class WorldPackageTest(unittest.TestCase):
    def test_finalize_campaign_updates_sql_and_cleans_base_map(self):
        with tempfile.TemporaryDirectory() as tmp:
            srv = make_server(tmp, use_campaign=True)
            res = WP.finalize(srv)
            self.assertEqual(res['world'], 'campaign_world')
            self.assertEqual(res['town_id'], 1)
            self.assertEqual(res['temple'], (40012, 40034, 7))
            with open(os.path.join(srv, 'sql-setup', '99-test_accounts.sql'), encoding='utf-8') as f:
                sql = f.read()
            self.assertNotIn('2, 32369, 32241, 7, 0', sql)
            self.assertEqual(sql.count('1, 40012, 40034, 7, 0'), 2)
            self.assertIn('Ashfall', sql)
            wdir = os.path.join(srv, 'data', 'world')
            self.assertEqual(sorted(f for f in os.listdir(wdir) if f.endswith('.otbm')), ['campaign_world.otbm'])
            self.assertFalse(os.path.exists(os.path.join(wdir, 'world-spawn.xml')))
            self.assertFalse(os.path.exists(os.path.join(wdir, 'world-house.xml')))
            self.assertFalse(os.path.exists(os.path.join(srv, 'world-backups')))

    def test_finalize_falls_back_to_manifest_towns(self):
        with tempfile.TemporaryDirectory() as tmp:
            srv = make_server(tmp, wid='three_realms', use_campaign=False)
            res = WP.finalize(srv)
            self.assertEqual(res['town_id'], 3)
            self.assertEqual(res['temple'], (40100, 40200, 7))
            with open(os.path.join(srv, 'sql-setup', '99-test_accounts.sql'), encoding='utf-8') as f:
                sql = f.read()
            self.assertEqual(sql.count('3, 40100, 40200, 7, 0'), 2)

    def test_refuses_mapname_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            srv = make_server(tmp)
            with open(os.path.join(srv, 'config.lua'), 'w', encoding='latin-1') as f:
                f.write('mapName = "other"\n')
            with self.assertRaises(WP.PackageWorldError):
                WP.finalize(srv)

    def test_refuses_extra_otbm_remaining(self):
        with tempfile.TemporaryDirectory() as tmp:
            srv = make_server(tmp)
            with open(os.path.join(srv, 'data', 'world', 'stray.otbm'), 'wb') as f:
                f.write(b'stray')
            with self.assertRaises(WP.PackageWorldError):
                WP.finalize(srv)

    def test_refuses_traversal_previous_map(self):
        with tempfile.TemporaryDirectory() as tmp:
            srv = make_server(tmp, prev='../escape')
            res = WP.finalize(srv)
            self.assertEqual(res['removed'], ['world-backups/'])

    def test_refuses_wrong_spawn_row_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            srv = make_server(tmp)
            path = os.path.join(srv, 'sql-setup', '99-test_accounts.sql')
            with open(path, 'w', encoding='utf-8') as f:
                f.write('-- empty\n')
            with self.assertRaises(WP.PackageWorldError):
                WP.finalize(srv)


if __name__ == '__main__':
    unittest.main()
