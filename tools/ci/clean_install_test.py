#!/usr/bin/env python3
"""Tests of the clean install proof (B6): tools/ci/clean_install.py with a fake installer on a small folder and fake database answers, and the
rules of .github/workflows/clean-install.yml. No MariaDB, no base server, no bash. Standard library only.

  python3 -I tools/ci/clean_install_test.py
"""
import contextlib
import io
import os
import re
import shutil
import sys
import tempfile
import unittest
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

import clean_install as C  # noqa: E402

DRY = 'Summary: 6 file(s) would change; every step succeeded.\n'
REAL = 'Summary: 6 file(s) changed, 2 new table(s); every step succeeded.\n'
ZERO = 'Summary: 0 file(s) changed, 0 new table(s); every step succeeded.\n'

# a stand-in for install_all.py: argv = SERVER [--dry-run]; FAULT names what it does wrong
FAKE = r'''
import os, sys
server, dry, fault = sys.argv[1], '--dry-run' in sys.argv, os.environ.get('FAULT', '')
path = lambda *p: os.path.join(server, *p)
done = os.path.isfile(path('data', 'new.lua'))
def put(name, text):
    with open(path(*name.split('/')), 'w') as f:
        f.write(text)
if dry:
    if fault == 'dry-writes': put('data/items.xml', 'dry')
    if fault == 'dry-sql': put('../tables', 'a')
    print('Summary: 2 file(s) would change; every step succeeded.')
    sys.exit(3 if fault == 'dry-fails' else 0)
if fault == 'install-fails' and not done:
    print('Summary: 0 file(s) changed; FAILED at step "events".')
    sys.exit(1)
first = not done
put('data/new.lua', 'new')
if first: put('../tables', 'b')
elif fault == 'again-map': put('data/map.otbm', 'MAP')          # same size, and the summary hides it
elif fault == 'again-new': put('extra.txt', '')
elif fault == 'again-gone': os.remove(path('data', 'items.xml'))
elif fault == 'again-sql': put('../tables', 'c')
elif fault == 'again-fails': sys.exit('boom')
elif fault == 'again-same-bytes': os.utime(path('data', 'items.xml'), (1, 1))
if first: print('Summary: 2 file(s) changed, 1 new table(s); every step succeeded.')
elif fault == 'again-says': print('Summary: 1 file(s) changed, 0 new table(s); every step succeeded.')
else: print('Summary: 0 file(s) changed, 0 new table(s); every step succeeded.')
'''


class Folder(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.server = os.path.join(self.tmp, 'server')
        self.put('config.lua', 'x = 1')
        self.put('data/items.xml', 'items')
        self.put('data/map.otbm', 'map')
        self.put('data/logs/old.txt', 'log')

    def put(self, rel, text):
        path = os.path.join(self.server, *rel.split('/'))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w') as f:
            f.write(text)
        return path


class FileState(Folder):
    def changed(self, act):
        before = C.file_state(self.server)
        act()
        return C.diff(before, C.file_state(self.server))

    def test_nothing(self):
        self.assertEqual(self.changed(lambda: None), [])

    def test_map_of_the_same_size_and_time(self):
        path = os.path.join(self.server, 'data', 'map.otbm')
        st = os.stat(path)

        def act():
            self.put('data/map.otbm', 'MAP')
            os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))
        self.assertEqual(self.changed(act), [('~', 'data/map.otbm')])

    def test_paths_the_installer_report_skips(self):
        # install_all.py's own report leaves out map backups, logs and everything outside data/
        def act():
            for rel in ('data/map.otbm.bak', 'data/logs/old.txt', 'src/a.cpp', 'data/new/empty'):
                self.put(rel, 'changed')
        self.assertEqual(self.changed(act), [('~', 'data/logs/old.txt'), ('+', 'data/map.otbm.bak'), ('+', 'data/new'), ('+', 'data/new/empty'),
                                             ('+', 'src'), ('+', 'src/a.cpp')])

    def test_gone_file_and_empty_folder(self):
        def act():
            os.remove(os.path.join(self.server, 'config.lua'))
            os.mkdir(os.path.join(self.server, 'data', 'empty'))
        self.assertEqual(self.changed(act), [('-', 'config.lua'), ('+', 'data/empty')])

    def test_a_new_time_alone_is_no_change(self):
        self.assertEqual(self.changed(lambda: os.utime(os.path.join(self.server, 'config.lua'), (1, 1))), [])

    @unittest.skipUnless(testskip.have(os.name != 'nt', 'POSIX', 'the permission bits and links'), 'needs POSIX')
    def test_mode_and_link(self):
        os.symlink('items.xml', os.path.join(self.server, 'data', 'link'))

        def act():
            os.chmod(os.path.join(self.server, 'config.lua'), 0o600)
            os.remove(os.path.join(self.server, 'data', 'link'))
            os.symlink('map.otbm', os.path.join(self.server, 'data', 'link'))
        os.chmod(os.path.join(self.server, 'config.lua'), 0o644)
        self.assertEqual(self.changed(act), [('~', 'config.lua'), ('~', 'data/link')])


class FakeDatabase(C.Database):
    """answers the queries of state() from tables {name: (create text, [row, ...])}"""

    def __init__(self, tables, more=None, charset='utf8mb4'):
        super().__init__('opt')
        self.tables, self.more, self.charset, self.lost = tables, more or {}, charset, 0

    def query(self, sql):
        if 'SCHEMATA' in sql:
            return [[self.charset, 'x_ci']]
        if 'information_schema.TABLES' in sql:
            return [[n, 'VIEW' if n.startswith('v_') else 'BASE TABLE'] for n in self.tables]
        names = [n.replace('``', '`') for n in re.findall(r'`((?:[^`]|``)+)`;', sql)]
        if sql.startswith('SHOW CREATE'):
            return [[n, self.tables[n][0]] for n in names]
        if sql.startswith('SELECT COUNT'):
            return [[str(len(self.tables[n][1]))] for n in names]
        return self.more.get(re.search(r'information_schema\.(TRIGGERS|ROUTINES r|EVENTS)', sql).group(1), [])

    def run(self, argv, **kw):
        lines = ['INSERT INTO %s VALUES (%s);' % (C.quote(n), r) for n, (_, rows) in self.tables.items() if not n.startswith('v_') for r in rows]
        return '\n'.join(['/*!40101 SET x */;'] + lines[self.lost:] + ['']).encode()


class DatabaseState(unittest.TestCase):
    BASE = {'players': ('CREATE a', ['1,"x"', '2,"y"']), 'empty': ('CREATE b', []), 'odd`name': ('CREATE c', ['1'])}

    def changed(self, after, **kw):
        return C.diff(FakeDatabase(self.BASE).state(), FakeDatabase(after, **kw).state())

    def test_same_rows_in_another_order(self):
        self.assertEqual(self.changed(dict(self.BASE, players=('CREATE a', ['2,"y"', '1,"x"']))), [])

    def test_a_value_changed_with_the_same_row_count(self):
        self.assertEqual(self.changed(dict(self.BASE, players=('CREATE a', ['1,"x"', '2,"z"']))), [('~', 'table players rows')])

    def test_a_repeated_row(self):
        two = C.rows_by_table([b'INSERT INTO `a` VALUES (1);', b'INSERT INTO `a` VALUES (1);'])
        self.assertNotEqual(two, C.rows_by_table([b'INSERT INTO `a` VALUES (1);']))

    def test_schema_and_counter(self):
        self.assertEqual(self.changed(dict(self.BASE, empty=('CREATE b AUTO_INCREMENT=2', []))), [('~', 'table empty schema')])

    def test_new_table_and_gone_table(self):
        after = dict(self.BASE, chaos_new=('CREATE n', []))
        del after['empty']
        self.assertEqual(self.changed(after), [('+', 'table chaos_new rows'), ('+', 'table chaos_new schema'), ('-', 'table empty rows'),
                                               ('-', 'table empty schema')])

    def test_view_charset_trigger_routine_event(self):
        after = dict(self.BASE, v_top=('CREATE VIEW', []))
        self.assertEqual(self.changed(after, charset='latin1', more={'TRIGGERS': [['t', 'x']], 'ROUTINES r': [['FUNCTION f', 'x']], 'EVENTS': [['e', 'x']]}),
                         [('~', 'database'), ('+', 'event e'), ('+', 'routine FUNCTION f'), ('+', 'table v_top schema'), ('+', 'trigger t')])

    def test_rows_the_dump_does_not_show_stop_the_run(self):
        db = FakeDatabase(self.BASE)
        db.lost = 1
        with self.assertRaises(C.SetupError):
            db.state()


class Judge(unittest.TestCase):
    FILE, TABLE = [('~', 'config.lua')], [('~', 'table players rows')]

    def test_green(self):
        self.assertEqual(C.judge('dry-run', 0, DRY, [], []), [])
        self.assertEqual(C.judge('install', 0, REAL, self.FILE, self.TABLE), [])
        self.assertEqual(C.judge('again', 0, ZERO, [], []), [])

    def test_red(self):
        for args in (('dry-run', 1, DRY, [], []), ('dry-run', 0, DRY, self.FILE, []), ('dry-run', 0, DRY, [], self.TABLE), ('dry-run', 0, '', [], []),
                     ('install', 1, REAL, self.FILE, self.TABLE), ('install', 0, REAL, [], self.TABLE), ('install', 0, REAL, self.FILE, []),
                     ('install', 0, 'Summary: 6 file(s) changed; FAILED at step "sql".\n', self.FILE, self.TABLE),
                     ('again', 1, ZERO, [], []), ('again', 0, ZERO, self.FILE, []), ('again', 0, ZERO, [], self.TABLE), ('again', 0, REAL, [], []),
                     ('again', 0, 'Summary: 0 file(s) changed, 1 new table(s); every step succeeded.\n', [], []),
                     ('again', 0, 'Summary: 0 file(s) changed; every step succeeded.\n', [], []),   # no table count: the SQL did not run
                     ('again', 0, ZERO, [], [], False)):
            self.assertTrue(C.judge(*args), args)

    def test_the_summary_is_the_one_install_all_prints(self):
        with open(os.path.join(REPO, 'server', 'tools', 'install_all.py'), encoding='utf-8') as f:
            text = f.read()
        self.assertIn("say('Summary: %d file(s) %s%s; %s.'", text)
        self.assertIn("', %d new table(s)'", text)
        self.assertIn("'every step succeeded'", text)


class Passes(Folder):
    def run_fake(self, fault='', repo_state=lambda: 'same'):
        fake = os.path.join(self.tmp, 'fake.py')
        with open(fake, 'w') as f:
            f.write(FAKE)

        def db_state():
            path = os.path.join(self.tmp, 'tables')
            if not os.path.isfile(path):
                return {}
            with open(path) as f:
                return {'table t rows': f.read()}
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            results = C.run_passes(self.server, db_state, [sys.executable, '-I', fake, self.server], self.tmp, dict(os.environ, FAULT=fault), repo_state)
        return results, out.getvalue()

    def red(self, fault):
        results, out = self.run_fake(fault)
        self.assertFalse(C.green(results), fault)
        return [r['name'] for r in results if r['why']], out

    def test_green(self):
        for fault in ('', 'again-same-bytes'):
            with self.subTest(fault):
                self.setUp()
                results, _ = self.run_fake(fault)
                self.assertTrue(C.green(results), results)
                self.assertEqual(results[1]['files'], [('+', 'data/new.lua')])

    def test_each_fault_is_red_in_its_pass_and_named(self):
        for fault, name, named in (('dry-writes', 'dry-run', 'server ~ data/items.xml'), ('dry-sql', 'dry-run', 'database + table t rows'),
                                   ('dry-fails', 'dry-run', 'status 3'), ('again-map', 'again', 'server ~ data/map.otbm'),
                                   ('again-new', 'again', 'server + extra.txt'), ('again-gone', 'again', 'server - data/items.xml'),
                                   ('again-sql', 'again', 'database ~ table t rows'), ('again-fails', 'again', 'boom'),
                                   ('again-says', 'again', 'its own summary')):
            with self.subTest(fault):
                self.setUp()
                names, out = self.red(fault)
                self.assertEqual(names, [name])
                self.assertIn(named, out)

    def test_a_failed_install_ends_the_run(self):
        results, _ = self.run_fake('install-fails')
        self.assertEqual([r['name'] for r in results], ['dry-run', 'install'])
        self.assertFalse(C.green(results))
        self.assertIn('| again | not run |', C.report(results, dict.fromkeys(('world', 'commit', 'assets', 'pair', 'database'), 'x')))

    def test_another_commit_in_the_middle(self):
        states = iter(['a', 'a', 'a', 'b'])
        results, _ = self.run_fake(repo_state=lambda: next(states))
        self.assertEqual([bool(r['why']) for r in results], [False, False, True])

    def test_report_names_the_changes(self):
        results, _ = self.run_fake('again-map')
        text = C.report(results, dict.fromkeys(('world', 'commit', 'assets', 'pair', 'database'), 'x'))
        self.assertIn('RED', text)
        self.assertIn('- server `~ data/map.otbm`', text)


class SetUp(Folder):
    def test_config(self):
        path = self.put('config.lua', ''.join('%s = 1\n' % k for k in ('mysqlHost', 'mysqlUser', 'mysqlPass', 'mysqlDatabase', 'mysqlPort', 'mysqlSock')))
        C.write_config(path, 5, 'word')
        with open(path) as f:
            text = f.read()
        self.assertIn('mysqlPass = "word"\n', text)
        self.assertIn('mysqlPort = 5\n', text)
        with self.assertRaises(C.SetupError):
            C.write_config(self.put('config.lua', 'mysqlHost = 1\n'), 5, 'word')

    def test_base_schema_leaves_out_the_file_for_existing_servers(self):
        for name in ('schema_b.sql', 'SQL_ONLY_for_existing_server-X.sql', 'sql_a.sql', 'schema.sql'):
            self.put('SQL_Server/' + name, '')
        self.assertEqual([os.path.basename(p) for p in C.base_schema(self.server)], ['schema.sql', 'schema_b.sql', 'sql_a.sql'])

    def test_the_work_folder_stays_out_of_the_repository(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            C.main(['--assets', 'x', '--work', os.path.join(REPO, 'work'), '--out', self.tmp])


class Workflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(REPO, '.github', 'workflows', 'clean-install.yml'), encoding='utf-8') as f:
            cls.text = f.read()

    def test_both_maps_and_the_proof_step(self):
        self.assertIn('world: [base, campaign]', self.text)
        self.assertIn('chaos/tools/ci/clean_install.py --assets assets', self.text)
        self.assertNotIn('continue-on-error', self.text)
        self.assertNotIn('--no-sql', self.text)

    def test_it_can_run_again_on_any_commit(self):
        self.assertIn('workflow_dispatch:', self.text)
        self.assertNotIn('inputs.', self.text)   # no other commit in the default branch's cache scope

    def test_the_paths_exist(self):
        paths = re.findall(r'^      - "([^"]+)"$', self.text, re.M)
        self.assertIn('server/tools/install_all.py', paths)
        import glob
        for p in paths:
            self.assertTrue(glob.glob(os.path.join(REPO, *p.split('/')), recursive=True), p)

    def test_reads_only(self):
        self.assertIn('permissions:\n  contents: read\n', self.text)
        self.assertNotIn('secrets.', self.text)


if __name__ == '__main__':
    unittest.main()
