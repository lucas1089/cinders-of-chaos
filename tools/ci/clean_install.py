#!/usr/bin/env python3
"""Clean install proof (docs/BETA_READINESS.md B6; .github/workflows/clean-install.yml): three passes of install_all.py in a row, of one
commit, on one throwaway server folder and one throwaway database:

  dry-run   install_all.py --dry-run     red when it fails, or when a file of the server or anything of the database changed; also when it held
                                         more in the temporary folder than install_all.py asks for (dry_peak), or left something there
  install   install_all.py               red when it fails, or when it changed nothing (then the run proves nothing)
  again     install_all.py, same words   red when it fails, or when a file or a table changed, or its own summary counts a change

The verdict comes from the state itself, read before and after each pass, never from the installer's summary alone:
  files     every path under the server folder (not only data/): kind, sha256 of the content (the map .otbm too, which install_all.py's own
            report compares by size and time only), link target, permission bits; empty folders count
  database  charset, SHOW CREATE TABLE of every table and view (columns, keys, AUTO_INCREMENT counter), triggers, routines, events, and a
            digest of the rows of every table; the row count of the dump is held to COUNT(*)
No path and no table is left out. Two attributes are not state and are not read: the modification time of a file (a step that writes the
same bytes changed nothing the server reads) and the creation time of a trigger, routine or event.
The checkout is watched too: the same commit and the same `git status` after each pass, so the three passes ran the same code.

  python3 -I tools/ci/clean_install.py --assets DIR --work DIR --out DIR [--world base | campaign]
    --assets  checkout of windows-assets (server/base-server.tar.xz, SHA256SUMS.parts, world/ when there is a map master)
    --work    empty work folder, several GB, outside the repository: server, database, generated world
    --out     report.md, report.json and the full output of each pass
    --world   base: the base map, or the map master when the branch has one; every step runs
              campaign: the generated campaign world, the map of the package (windows-package.yml); the steps of the base map are skipped
  Needs mariadb-install-db, mariadbd, mariadb, mariadb-dump, xz, luajit and numpy. Exit 0 green, 1 red, 2 the set-up failed.
Tests: tools/ci/clean_install_test.py.
"""
import argparse
import hashlib
import json
import os
import re
import secrets
import stat
import subprocess
import sys
import tarfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
TOOLS = os.path.join(REPO, 'server', 'tools')
CAMPAIGN = os.path.join(TOOLS, 'areaplan', 'world', 'examples', 'campaign_world.json')
DB = 'chaos'
SHOWN = 200   # changed paths printed per pass; report.json has all of them
SUMMARY = re.compile(r'^Summary: (\d+) file\(s\) (?:would change|changed)(?:, (\d+) new table\(s\))?; (.*)\.$', re.M)
INSERT = re.compile(rb'^INSERT INTO `((?:[^`]|``)+)` VALUES ')


class SetupError(Exception):
    pass


# ------------------------------------------------------------------------------------------------ state of the server folder
def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def file_state(root):
    """path -> what it is; every file, link and folder under root"""
    out = {}

    def fail(err):
        raise err

    for folder, dirs, files in os.walk(root, onerror=fail):
        for name in dirs + files:
            path = os.path.join(folder, name)
            rel = os.path.relpath(path, root).replace(os.sep, '/')
            st = os.lstat(path)
            mode = '%04o' % stat.S_IMODE(st.st_mode)
            if stat.S_ISLNK(st.st_mode):
                out[rel] = 'link ' + os.readlink(path)
            elif stat.S_ISDIR(st.st_mode):
                out[rel] = 'folder ' + mode
            elif stat.S_ISREG(st.st_mode):
                out[rel] = 'file %s %s' % (mode, sha256(path))
            else:
                out[rel] = 'special %o' % st.st_mode
    return out


# ------------------------------------------------------------------------------------------------ state of the database
def rows_by_table(lines):
    """table -> (rows, digest) of `mariadb-dump --no-create-info --skip-extended-insert` output: one row a line. The order of the rows is
    not state (a table without a primary key has none), so the lines are sorted"""
    rows = {}
    for line in lines:
        m = INSERT.match(line)
        if m:
            name = m.group(1).decode('utf-8').replace('``', '`')
            rows.setdefault(name, []).append(hashlib.sha256(line.rstrip(b'\r\n')).digest())
    return {name: (len(d), hashlib.sha256(b''.join(sorted(d))).hexdigest()) for name, d in rows.items()}


def quote(name):
    return '`%s`' % name.replace('`', '``')


class Database:
    """the state of one database through the mariadb client programs"""

    def __init__(self, option_file, name=DB, client='mariadb', dump='mariadb-dump'):
        self.opt, self.name, self.client, self.dump = option_file, name, client, dump

    def run(self, argv, **kw):
        proc = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **kw)
        if proc.returncode != 0:
            raise SetupError('%s: %s' % (os.path.basename(argv[0]), proc.stderr.decode('utf-8', 'replace').strip()))
        return proc.stdout

    def load(self, path):
        with open(path, 'rb') as f:
            self.run([self.client, '--defaults-file=' + self.opt, self.name], stdin=f)

    def query(self, sql):
        """rows of fields; --batch writes a line break inside a value as \\n, so one line is one row"""
        out = self.run([self.client, '--defaults-file=' + self.opt, '--batch', '--skip-column-names', self.name], input=sql.encode('utf-8'))
        return [line.split('\t') for line in out.decode('utf-8', 'surrogateescape').split('\n') if line]

    def state(self):
        """object -> what it is: `database`, `table NAME schema`, `table NAME rows`, `trigger NAME`, `procedure NAME`, `event NAME`"""
        here = "'%s'" % self.name
        out = {'database': ' '.join(self.query('SELECT DEFAULT_CHARACTER_SET_NAME, DEFAULT_COLLATION_NAME FROM information_schema.SCHEMATA '
                                               'WHERE SCHEMA_NAME = %s;' % here)[0])}
        kinds = dict(self.query('SELECT TABLE_NAME, TABLE_TYPE FROM information_schema.TABLES WHERE TABLE_SCHEMA = %s;' % here))
        names = sorted(kinds)
        if names:
            made = self.query('\n'.join('SHOW CREATE TABLE %s;' % quote(n) for n in names))
            if [row[0] for row in made] != names:
                raise SetupError('SHOW CREATE TABLE answered %d of %d tables' % (len(made), len(names)))
            for name, row in zip(names, made):
                out['table %s schema' % name] = '\t'.join(row[1:])
        base = [n for n in names if kinds[n] != 'VIEW']   # the rows of a view are the rows of its tables
        if base:
            dump = self.run([self.dump, '--defaults-file=' + self.opt, '--no-create-info', '--skip-triggers', '--skip-extended-insert', '--hex-blob',
                             '--skip-comments', '--compact', '--single-transaction', self.name])
            rows = rows_by_table(dump.split(b'\n'))
            counts = self.query('\n'.join('SELECT COUNT(*) FROM %s;' % quote(n) for n in base))
            for name, (count,) in zip(base, counts):
                n, digest = rows.get(name, (0, 'empty'))
                if n != int(count):
                    raise SetupError('table %s: %s rows, the dump has %d: its rows cannot be compared' % (name, count, n))
                out['table %s rows' % name] = '%d %s' % (n, digest)
        for kind, sql in (
                ('trigger', 'SELECT TRIGGER_NAME, EVENT_OBJECT_TABLE, ACTION_TIMING, EVENT_MANIPULATION, ACTION_ORDER, ACTION_STATEMENT, SQL_MODE, '
                            'DEFINER FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = %s;'),
                ('routine', "SELECT CONCAT(ROUTINE_TYPE, ' ', ROUTINE_NAME), DTD_IDENTIFIER, ROUTINE_DEFINITION, IS_DETERMINISTIC, SQL_DATA_ACCESS, "
                            '(SELECT GROUP_CONCAT(CONCAT_WS(\' \', PARAMETER_MODE, PARAMETER_NAME, DTD_IDENTIFIER) ORDER BY ORDINAL_POSITION) FROM '
                            'information_schema.PARAMETERS p WHERE p.SPECIFIC_SCHEMA = r.ROUTINE_SCHEMA AND p.SPECIFIC_NAME = r.SPECIFIC_NAME AND '
                            'p.ROUTINE_TYPE = r.ROUTINE_TYPE), SECURITY_TYPE, SQL_MODE, DEFINER FROM information_schema.ROUTINES r WHERE ROUTINE_SCHEMA = %s;'),
                ('event', 'SELECT EVENT_NAME, EVENT_DEFINITION, EVENT_TYPE, EXECUTE_AT, INTERVAL_VALUE, INTERVAL_FIELD, STARTS, ENDS, STATUS, '
                          'ON_COMPLETION, SQL_MODE, DEFINER FROM information_schema.EVENTS WHERE EVENT_SCHEMA = %s;')):
            for row in self.query(sql % here):
                out['%s %s' % (kind, row[0])] = '\t'.join(row[1:])
        return out


# ------------------------------------------------------------------------------------------------ verdict
def diff(before, after):
    """[(sign, name)] sorted by name: + new, - gone, ~ changed"""
    out = []
    for name in sorted(set(before) | set(after)):
        if name not in before:
            out.append(('+', name))
        elif name not in after:
            out.append(('-', name))
        elif before[name] != after[name]:
            out.append(('~', name))
    return out


def judge(name, code, output, files, tables, checkout_same=True):
    """the reasons why a pass is red; an empty list is green. name: dry-run, install or again"""
    why = []
    if code != 0:
        why.append('install_all.py ended with status %d' % code)
    found = SUMMARY.search(output)
    if not found:
        why.append('install_all.py printed no summary')
    elif found.group(3) != 'every step succeeded':
        why.append('its summary says: %s' % found.group(3))
    if not checkout_same:
        why.append('the checkout changed during the pass: the passes did not run the same code')
    if name == 'install':
        if not files:
            why.append('no file changed: nothing was installed')
        if not tables:
            why.append('nothing in the database changed: the SQL was not applied')
        return why
    if files:
        why.append('%d path(s) of the server changed' % len(files))
    if tables:
        why.append('%d object(s) of the database changed' % len(tables))
    if name == 'again' and found and (int(found.group(1)) or found.group(2) != '0'):
        why.append('its own summary is not "0 file(s) changed, 0 new table(s)"')
    return why


# ------------------------------------------------------------------------------------------------ the temporary folder of the dry run
def held(folder):
    """the bytes the disk holds for everything under folder; what goes away while it is read counts as gone"""
    total = 0
    for top, dirs, files in os.walk(folder):
        for name in dirs + files:
            try:
                st = os.lstat(os.path.join(top, name))
            except OSError:
                continue
            total += st.st_blocks * 512 if hasattr(st, 'st_blocks') else (st.st_size + 4095) // 4096 * 4096
    return total


class Peak:
    """the most a folder holds while the block runs, read five times a second"""

    def __init__(self, folder):
        self.folder, self.bytes, self.done = folder, 0, threading.Event()
        self.thread = threading.Thread(target=self.watch, daemon=True)

    def watch(self):
        while not self.done.wait(0.2):
            self.bytes = max(self.bytes, held(self.folder))

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.done.set()
        self.thread.join()


def dry_estimate(server, world):
    """what install_all.py takes a dry run of this server to hold at its peak"""
    if TOOLS not in sys.path:
        sys.path.insert(0, TOOLS)
    import install_all
    return install_all.dry_peak(server, world)


def mb(size):
    return '%d MB' % -(-size // (1 << 20))


def checkout(repo=REPO):
    def git(*args):
        return subprocess.run(['git', '-C', repo] + list(args), stdout=subprocess.PIPE, check=True).stdout.decode('utf-8', 'replace').strip()
    return git('rev-parse', 'HEAD'), git('status', '--porcelain', '--untracked-files=all')


def run_passes(server, db_state, command, out, env, repo_state, room, estimate):
    """the three passes; [{name, seconds, code, summary, files, tables, why, peak, estimate}]. The dry run has room as its temporary folder;
    estimate: the bytes it may hold there. A failed real install ends the run: the second one would
    only repeat it. A red dry run does not: the real install still says something"""
    results = []
    files, tables, code_state = file_state(server), db_state(), repo_state()
    for name, extra in (('dry-run', ['--dry-run']), ('install', []), ('again', [])):
        print('== pass %s: %s' % (name, ' '.join(command[2:] + extra)), flush=True)
        t0 = time.monotonic()
        log = os.path.join(out, name + '.log')
        peak = None
        with open(log, 'wb') as f:
            if name == 'dry-run':
                os.makedirs(room, exist_ok=True)
                with Peak(room) as watch:
                    code = subprocess.run(command + extra, stdout=f, stderr=subprocess.STDOUT,
                                          env=dict(env, TMPDIR=room, TEMP=room, TMP=room)).returncode
                peak = watch.bytes
            else:
                code = subprocess.run(command + extra, stdout=f, stderr=subprocess.STDOUT, env=env).returncode
        seconds = time.monotonic() - t0
        with open(log, encoding='utf-8', errors='replace') as f:
            output = f.read()
        files2, tables2, code_state2 = file_state(server), db_state(), repo_state()
        changed, changed_db = diff(files, files2), diff(tables, tables2)
        why = judge(name, code, output, changed, changed_db, code_state2 == code_state)
        if peak is not None:
            print('   temporary folder: %s at its peak, %s estimated' % (mb(peak), mb(estimate)), flush=True)
            if peak > estimate:
                why.append('it held %s in the temporary folder, more than the %s install_all.py asks for (dry_peak)' % (mb(peak), mb(estimate)))
            if os.listdir(room):
                why.append('left in the temporary folder: %s' % ', '.join(sorted(os.listdir(room))))
        found = SUMMARY.search(output)
        results.append({'name': name, 'seconds': round(seconds), 'code': code, 'summary': found.group(0) if found else '', 'files': changed,
                        'tables': changed_db, 'why': why, 'peak': peak, 'estimate': estimate if peak is not None else None})
        files, tables = files2, tables2
        print('   %s in %d s: %d path(s) and %d database object(s) changed; %s' % (
            'RED' if why else 'green', seconds, len(changed), len(changed_db), found.group(0) if found else 'no summary'), flush=True)
        for reason in why:
            print('::error::clean install, pass %s: %s' % (name, reason), flush=True)
        if why:
            if code != 0:
                print('\n'.join('   | ' + line for line in output.splitlines()[-60:]), flush=True)
            if name != 'install':
                for title, rows in (('server', changed), ('database', changed_db)):
                    for sign, path in rows[:SHOWN]:
                        print('   %s %s %s' % (title, sign, path), flush=True)
                    if len(rows) > SHOWN:
                        print('   %s: and %d more (report.json)' % (title, len(rows) - SHOWN), flush=True)
        if name == 'install' and code != 0:
            break
    return results


def green(results):
    return [r['name'] for r in results] == ['dry-run', 'install', 'again'] and not any(r['why'] for r in results)


def report(results, facts):
    lines = ['### Clean install, %s map: %s' % (facts['world'], 'three passes green' if green(results) else 'RED'), '',
             'Commit `%s`, windows-assets `%s`, client pair %s, %s.' % (facts['commit'], facts['assets'], facts['pair'], facts['database']), '',
             '| Pass | Result | Time | Paths changed | Database objects changed | install_all.py |', '|---|---|---|---|---|---|']
    for r in results:
        lines.append('| %s | %s | %d s | %d | %d | %s |' % (r['name'], '; '.join(r['why']) or 'green', r['seconds'], len(r['files']), len(r['tables']),
                                                           r['summary'] or 'no summary'))
    for name in ('dry-run', 'install', 'again')[len(results):]:
        lines.append('| %s | not run | | | | |' % name)
    for r in results:
        if r['peak'] is not None:
            lines += ['', 'Temporary folder of the dry run: %s at its peak, %s estimated by install_all.py.' % (mb(r['peak']), mb(r['estimate']))]
    for r in results:
        rows = [('server', s, p) for s, p in r['files']] + [('database', s, p) for s, p in r['tables']]
        if r['name'] != 'install' and rows:
            lines += ['', '**%s changed:**' % r['name'], ''] + ['- %s `%s %s`' % (t, s, p) for t, s, p in rows[:SHOWN]]
            if len(rows) > SHOWN:
                lines.append('- and %d more (report.json)' % (len(rows) - SHOWN))
    return '\n'.join(lines) + '\n'


# ------------------------------------------------------------------------------------------------ set-up
def tool(*args):
    proc = subprocess.run([sys.executable, '-I'] + list(args), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text = proc.stdout.decode('utf-8', 'replace')
    if proc.returncode != 0:
        raise SetupError('%s failed:\n%s' % (os.path.basename(args[0]), text[-4000:]))
    return text


def prepare_server(assets, work, world):
    """the base server of windows-assets, checked by its sum, with the map master on it when the base map is asked and there is one"""
    archive = os.path.join(assets, 'server', 'base-server.tar.xz')
    with open(os.path.join(assets, 'SHA256SUMS.parts'), encoding='utf-8') as f:
        sums = {line.split()[1].lstrip('*'): line.split()[0] for line in f if line.strip()}
    if sums.get('server/base-server.tar.xz') != sha256(archive):
        raise SetupError('base-server.tar.xz does not match SHA256SUMS.parts')
    base, server = os.path.join(work, 'base'), os.path.join(work, 'server')
    os.makedirs(base)
    with tarfile.open(archive) as tar:
        tar.extractall(base, filter='tar')
    folders = os.listdir(base)
    if len(folders) != 1:
        raise SetupError('the base server archive does not hold exactly one folder')
    os.rename(os.path.join(base, folders[0]), server)
    os.rmdir(base)
    if world == 'base' and os.path.isfile(os.path.join(assets, 'world', 'MAP_MASTER.json')):
        tool(os.path.join(TOOLS, 'map_master.py'), 'install', os.path.join(assets, 'world'), server, '--backup-dir', os.path.join(work, 'mapbak'))
    return server


def write_config(path, port, password):
    """the database of the run in config.lua, as tools/windows/prepare_server.sh writes the package's"""
    with open(path, encoding='latin-1', newline='') as f:
        text = f.read()
    for key, value in (('mysqlHost', '"127.0.0.1"'), ('mysqlUser', '"chaos"'), ('mysqlPass', '"%s"' % password), ('mysqlDatabase', '"%s"' % DB),
                       ('mysqlPort', str(port)), ('mysqlSock', '""')):
        text, n = re.subn(r'^(%s\s*=\s*)[^\r\n]*' % key, lambda m: m.group(1) + value, text, count=1, flags=re.M)
        if n != 1:
            raise SetupError('config.lua: no %s line' % key)
    with open(path, 'w', encoding='latin-1', newline='') as f:
        f.write(text)


def start_database(work, port, password):
    """a private MariaDB on 127.0.0.1; its user has rights on the one database only. (process, option file)"""
    data = os.path.join(work, 'db')
    log = os.path.join(work, 'mariadb.err')
    if not os.path.isdir(os.path.join(data, 'mysql')):
        proc = subprocess.run(['mariadb-install-db', '--no-defaults', '--datadir=' + data, '--auth-root-authentication-method=normal', '--skip-test-db'],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if proc.returncode != 0:
            raise SetupError('mariadb-install-db failed:\n' + proc.stdout.decode('utf-8', 'replace')[-2000:])

    def private(name, text):
        path = os.path.join(work, name)
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w') as f:
            f.write(text)
        return path

    init = private('db-init.sql', "CREATE DATABASE IF NOT EXISTS %s CHARACTER SET utf8mb4;\nCREATE USER IF NOT EXISTS 'chaos'@'127.0.0.1' IDENTIFIED BY '%s';\n"
                                  "GRANT ALL PRIVILEGES ON %s.* TO 'chaos'@'127.0.0.1';\n" % (DB, password, DB))
    opt = private('db.cnf', '[client]\nhost=127.0.0.1\nport=%d\nuser=chaos\npassword="%s"\ndefault-character-set=utf8mb4\n' % (port, password))
    proc = subprocess.Popen(['mariadbd', '--no-defaults', '--datadir=' + data, '--socket=' + os.path.join(work, 'm.sock'), '--port=%d' % port,
                             '--bind-address=127.0.0.1', '--skip-name-resolve', '--log-error=' + log, '--innodb-buffer-pool-size=256M',
                             '--max-allowed-packet=64M', '--init-file=' + init], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        if proc.poll() is not None:
            break
        if subprocess.run(['mariadb', '--defaults-file=' + opt, '-e', 'SELECT 1', DB], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
            return proc, opt
        time.sleep(1)
    proc.kill()
    with open(log, encoding='utf-8', errors='replace') as f:
        raise SetupError('mariadbd did not start:\n' + f.read()[-2000:])


def base_schema(server):
    """the SQL files of a fresh database, as tools/ci/unity_live_check.sh loads them; never the one for an existing server"""
    folder = os.path.join(server, 'SQL_Server')
    names = sorted(os.listdir(folder))
    more = [n for n in names if n.endswith('.sql') and n.startswith('schema_')] + [n for n in names if n.endswith('.sql') and n.startswith('sql_')]
    return [os.path.join(folder, n) for n in ['schema.sql'] + more]


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--assets', required=True)
    p.add_argument('--work', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--world', choices=('base', 'campaign'), default='base')
    p.add_argument('--db-port', type=int, default=13316)
    a = p.parse_args(argv)
    assets, work, out = (os.path.abspath(x) for x in (a.assets, a.work, a.out))
    if (work + os.sep).startswith(REPO + os.sep):
        p.error('--work must be outside the repository')
    os.makedirs(work, exist_ok=True)
    os.makedirs(out, exist_ok=True)
    proc = None
    try:
        commit, dirty = checkout()
        print('== set-up: commit %s%s, %s map' % (commit, ' (with local changes)' if dirty else '', a.world), flush=True)
        server = prepare_server(assets, work, a.world)
        password = secrets.token_hex(16)
        write_config(os.path.join(server, 'config.lua'), a.db_port, password)
        pair = tool(os.path.join(TOOLS, 'client_pair.py'), 'assets').strip()
        tool(os.path.join(TOOLS, 'client_pair.py'), 'set', server, pair, '--force')
        # not --quiet: the output of the pass then names the step that changed each file
        command = [sys.executable, '-I', os.path.join(TOOLS, 'install_all.py'), server]
        world = None
        if a.world == 'campaign':
            print('== campaign world (world_gen.py)', flush=True)
            world = os.path.join(work, 'world')
            tool(os.path.join(TOOLS, 'world_gen.py'), CAMPAIGN, '--out', world, '--items-xml', os.path.join(server, 'data', 'items', 'items.xml'))
            command += ['--world', world]
        proc, opt = start_database(work, a.db_port, password)
        db = Database(opt)
        for path in base_schema(server):
            db.load(path)
        facts = {'world': a.world, 'commit': commit + (' with local changes' if dirty else ''), 'pair': pair, 'assets': checkout(assets)[0],
                 'database': 'MariaDB ' + db.query('SELECT VERSION();')[0][0]}
        env = {k: v for k, v in os.environ.items() if k not in ('CHAOS_WORLD_DIR', 'MYSQL_PWD')}
        env['CHAOS_DB_PASS'] = password
        results = run_passes(server, db.state, command, out, env, checkout, os.path.join(work, 'tmp'), dry_estimate(server, world))
    except (SetupError, OSError, subprocess.CalledProcessError) as err:
        print('::error::clean install: the run did not finish')
        print(err)
        return 2
    finally:
        if proc:
            proc.terminate()
            proc.wait(60)
    text = report(results, facts)
    with open(os.path.join(out, 'report.md'), 'w', encoding='utf-8') as f:
        f.write(text)
    with open(os.path.join(out, 'report.json'), 'w', encoding='utf-8') as f:
        json.dump({'green': green(results), 'facts': facts, 'passes': results}, f, indent=1)
    print(text)
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as f:
            f.write(text)
    return 0 if green(results) else 1


if __name__ == '__main__':
    sys.exit(main())
