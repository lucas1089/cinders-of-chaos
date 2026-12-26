#!/usr/bin/env python3
"""Tests of the clean install proof (B6): tools/ci/clean_install.py with a fake installer on a small folder and fake database answers, and the
rules of .github/workflows/clean-install.yml. No MariaDB, no base server, no bash. Standard library only.

  python3 -I tools/ci/clean_install_test.py
"""
import ast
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
    import tempfile, time
    made = tempfile.mkdtemp(prefix='chaos_install_')
    with open(os.path.join(made, 'copy'), 'wb') as f:
        f.write(b'x' * (4 << 20 if fault == 'dry-big' else 1 << 20))
    time.sleep(0.5)
    if fault != 'dry-leaves': os.remove(os.path.join(made, 'copy')), os.rmdir(made)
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
            results = C.run_passes(self.server, db_state, [sys.executable, '-I', fake, self.server], self.tmp, dict(os.environ, FAULT=fault), repo_state,
                                   os.path.join(self.tmp, 'room'), 2 << 20)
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
                                   ('dry-fails', 'dry-run', 'status 3'), ('dry-big', 'dry-run', 'more than the 2 MB install_all.py asks for'),
                                   ('dry-leaves', 'dry-run', 'left in the temporary folder: chaos_install_'), ('again-map', 'again', 'server ~ data/map.otbm'),
                                   ('again-new', 'again', 'server + extra.txt'), ('again-gone', 'again', 'server - data/items.xml'),
                                   ('again-sql', 'again', 'database ~ table t rows'), ('again-fails', 'again', 'boom'),
                                   ('again-says', 'again', 'its own summary')):
            with self.subTest(fault):
                self.setUp()
                names, out = self.red(fault)
                self.assertEqual(names, [name])
                self.assertIn(named, out)

    def test_the_peak_of_the_dry_run_is_measured_and_shown(self):
        results, _ = self.run_fake()
        self.assertTrue(1 << 20 <= results[0]['peak'] < 2 << 20, results[0]['peak'])
        self.assertIsNone(results[1]['peak'])
        text = C.report(results, dict.fromkeys(('world', 'commit', 'assets', 'pair', 'database'), 'x'))
        # a folder takes a block on some file systems, so the peak rounds up to 1 or 2 MB
        self.assertEqual([C.mb(1 << 20), C.mb((1 << 20) + 4096)], ['1 MB', '2 MB'])
        self.assertIn('Temporary folder of the dry run: %s at its peak, 2 MB estimated by install_all.py.' % C.mb(results[0]['peak']), text)

    def test_the_estimate_is_the_one_of_the_installer(self):
        self.put('data/world/w.otbm', 'x' * 8192)
        estimate = C.dry_estimate(self.server, None)
        import install_all  # on the path since the call above
        self.assertEqual(estimate, install_all.dry_peak(self.server))
        world = os.path.join(self.tmp, 'made')
        os.makedirs(world)
        self.assertEqual(C.dry_estimate(self.server, world), install_all.dry_peak(self.server, world))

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


# ---- the files the installer runs or reads, followed from install_all.py, against the `paths` of the workflow ----
# where a tool's name is looked up, in this order: the first folder that has it wins (server/tools/items_xml.py before any other items_xml.py)
TOOL_DIRS = ('server/tools', 'tools/map', 'tools/ci', 'client/tools')
START = 'server/tools/install_all.py'
FOUND = re.compile(r'install_class_\w+\.py')   # install_all.py runs every file of this name (the class hook of the spells step)


def from_disk(path):
    with open(os.path.join(REPO, *path.split('/')), encoding='utf-8') as f:
        return f.read()


def tool_files(repo=REPO):
    """file name -> [repository path] of every file of TOOL_DIRS that is no test, the first folder that has the name"""
    out = {}
    for top in TOOL_DIRS:
        found = {}
        for folder, dirs, names in os.walk(os.path.join(repo, *top.split('/'))):
            dirs[:] = [d for d in dirs if d != '__pycache__']
            for n in names:
                if '_test.' not in n:
                    found.setdefault(n, []).append(os.path.relpath(os.path.join(folder, n), repo).replace(os.sep, '/'))
        for n, paths in found.items():
            out.setdefault(n, sorted(paths))
    return out


def names_in(path, text):
    """the file names a tool names: a module it imports, a string that is a file name or a path and nothing else (no text around it), a Lua
    require. The docstrings and the comments are not read."""
    out = set()
    if path.endswith('.py'):
        tree = ast.parse(text)
        docs = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr)}
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                out |= {a.name.split('.')[0] + '.py' for a in n.names}
            elif isinstance(n, ast.ImportFrom) and n.module:
                out.add(n.module.split('.')[0] + '.py')
            elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs and re.fullmatch(r'[\w./\-]+', n.value):
                out.add(n.value.rsplit('/', 1)[-1])
    elif path.endswith('.lua'):
        for s in re.findall(r'["\']([\w./\-]+)["\']', re.sub(r'--[^\n]*', '', text)):
            last = s.rsplit('/', 1)[-1]
            out |= {last, last + '.lua', last.rsplit('.', 1)[-1] + '.lua'}
    return out


def installer_files(files, read=from_disk):
    """{repository path: the file that names it} of everything install_all.py reaches. server/data is not followed: it is what is installed, and a
    change of it alone goes through upgrade-install.yml."""
    why = {START: ''}
    why.update({q: START for n in files if FOUND.fullmatch(n) for q in files[n]})
    todo = list(why)
    while todo:
        p = todo.pop()
        if p.endswith(('.py', '.lua')):
            for n in names_in(p, read(p)):
                for q in files.get(n, ()):
                    if q not in why:
                        why[q] = p
                        todo.append(q)
    return why


def starts(path, patterns):
    """a pull request that touches only this file starts the workflow: the rule of GitHub, the last pattern that matches decides"""
    on = False
    for p in patterns:
        glob = p.lstrip('!')
        rule = ''.join({'**/': '(?:.*/)?', '**': '.*', '*': '[^/]*'}.get(part, part if re.fullmatch(r'\[[\w-]+\]', part) else re.escape(part))
                       for part in re.split(r'(\*\*/|\*\*|\*|\[[\w-]+\])', glob))
        if re.fullmatch(rule, path):
            on = not p.startswith('!')
    return on


def outside(patterns, why):
    """the installer's files that would not start the workflow, each with the file that names it"""
    return ['%s (named by %s)' % (p, why[p]) for p in sorted(why) if not starts(p, patterns)]


class Trigger(unittest.TestCase):
    """the `paths` of clean-install.yml start it for everything the installer runs"""
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(REPO, '.github', 'workflows', 'clean-install.yml'), encoding='utf-8') as f:
            cls.paths = re.findall(r'^      - "([^"]+)"$', f.read(), re.M)
        cls.why = installer_files(tool_files())

    def test_one_installer_file_is_enough(self):
        for p in ('install_all.py', 'hall_quests.py', 'hall_order.py', 'hall_ways_back.csv', 'map_write_guard.py', 'weapon_growth.py', 'add_vocations.py',
                  'fix_houses.py', 'gen_poi.py', 'late_game.py', 'patch_tester_filters.py', 'areaplan/building_families.json', 'a_new_tool.py'):
            self.assertTrue(starts('server/tools/' + p, self.paths), p)
        for p in ('tools/map/otbm.py', 'server/sql/chaos.sql', 'tools/ci/clean_install.py', '.github/workflows/clean-install.yml'):
            self.assertTrue(starts(p, self.paths), p)

    def test_what_the_installer_never_runs_does_not_cost_a_run(self):
        for p in ('server/tools/testers.py', 'server/tools/tester_nav.py', 'server/tools/tester_helper.lua', 'server/tools/loadtest.py',
                  'server/tools/hall_quests_test.py', 'server/tools/pack_model.py', 'server/tools/store_model.lua', 'server/README.md',
                  'server/data/scripts/chaos/rift.lua', 'client/tools/gen_sfx.py'):
            self.assertFalse(starts(p, self.paths), p)

    def test_every_file_the_installer_reaches_starts_it(self):
        self.assertEqual(outside(self.paths, self.why), [], 'the installer uses files that .github/workflows/clean-install.yml `paths` leaves out')

    def test_the_search_sees_the_installer(self):
        for p in ('server/tools/add_vocations.py', 'server/tools/hall_quests.py', 'server/tools/map_write_guard.py', 'server/tools/weapon_growth.py',
                  'server/tools/fix_houses.py', 'server/tools/late_game.py', 'server/tools/hall_hunts.csv', 'server/tools/areagen_dump.lua', 'tools/map/otbm.py',
                  'server/tools/install_class_ascension.py', 'client/tools/sprites/art_import/item_packs.csv'):
            self.assertTrue(p in self.why, p)

    def test_the_list_of_before_is_refused(self):
        before = ['server/tools/install_*.py', 'server/tools/patch_*.py', 'server/tools/register_*.py', 'server/tools/client_pair.py', 'server/sql/**']
        out = '\n'.join(outside(before, self.why))
        for p in ('add_vocations.py', 'fix_houses.py', 'gen_poi.py', 'late_game.py', 'hall_quests.py', 'hall_order.py', 'map_write_guard.py', 'weapon_growth.py'):
            self.assertIn('server/tools/%s (named by ' % p, out)

    def test_new_code_outside_the_list_is_named(self):
        files = {n: ['server/tools/' + n] for n in ('install_all.py', 'step.py', 'tester_core.py', 'pack_model.py')}
        files.update({'new.csv': ['client/tools/new.csv'], 'deep.lua': ['server/tools/loadtest_deep.lua']})
        text = {START: '"""runs pack_model.py"""\nrun([tool("step.py")])  # not pack_model.py\n',
                'server/tools/step.py': 'import tester_core\nTABLE = os.path.join(ROOT, "client", "tools", "new.csv")\nraise SystemExit("see pack_model.py")\n',
                'server/tools/tester_core.py': 'run("lua", "tools/deep.lua")\n', 'server/tools/loadtest_deep.lua': ''}
        self.assertEqual(outside(self.paths, installer_files(files, text.__getitem__)),
                         ['client/tools/new.csv (named by server/tools/step.py)', 'server/tools/loadtest_deep.lua (named by server/tools/tester_core.py)',
                          'server/tools/tester_core.py (named by server/tools/step.py)'])

    def test_the_rule_of_github(self):
        self.assertTrue(starts('a/b.py', ['a/**']))
        self.assertTrue(starts('a/b/c.py', ['a/**/*.py']))
        self.assertTrue(starts('a/c.py', ['a/**/*.py']))
        self.assertFalse(starts('a/b/c.py', ['a/*.py']))
        self.assertFalse(starts('a/b_test.py', ['a/**', '!a/**/*_test.*']))
        self.assertTrue(starts('a/b_test.py', ['!a/**/*_test.*', 'a/**']))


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
        self.assertIn('server/tools/**', paths)
        import glob
        for p in paths:
            self.assertTrue(glob.glob(os.path.join(REPO, *p.lstrip('!').split('/')), recursive=True), p)

    def test_reads_only(self):
        self.assertIn('permissions:\n  contents: read\n', self.text)
        self.assertNotIn('secrets.', self.text)


if __name__ == '__main__':
    unittest.main()
