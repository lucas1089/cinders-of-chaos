#!/usr/bin/env python3
"""The beta starter coins on a REAL MariaDB: the real beta.lua (and the admin panel's beta_give) gives them exactly once.

Every "server" is a Lua process with a stubbed engine and its own database connection held by this script, which can stop it
between two statements. What is real: the Lua files, their SQL, the tables of server/sql, MariaDB and its locks, several
connections at once, a killed mariadbd. What is simulated: the game engine (logins, saving a character, the messages) and its
reconnect rule (Database::executeQuery: connect again and send the same statement again).
  * the table of an old install gets its columns from server/sql/chaos_beta.sql and from beta.lua alone; its rows stay unpaid
  * a running server with the code from before the states takes the new files by /reload scripts, with the old table and
    without the SQL file; the same when MariaDB refuses the new columns at the first reload
  * the buckets of the balance are kept, whatever order MariaDB assigns the columns in
  * a server that dies before or after any statement, and one that gets an error for a statement that was written
  * several logins of one account and the panel at the same moment (held at a barrier before every statement)
  * mariadbd killed (SIGKILL) under many logins, with servers that die with it and servers that reconnect
  * the race again with the guard of the credit taken out: the coins must come out more than once, or the race proves nothing
The same promises on a simulated database, statement by statement: server/tests/beta_grant_test.lua.

Run: python3 -I server/tools/beta_grant_db_test.py [--require]   (needs MariaDB, python3-pymysql, luajit or lua5.3; skipped
without them, an error with --require, as in CI)
"""
import os
import random
import re
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import fresh_db_check as F  # noqa: E402
sys.path.append(os.path.join(SERVER, '..', 'tools', 'ci'))
import testskip  # noqa: E402

COINS = 500
fails = []
checks = 0

HARNESS = r'''
local function ask(kind, q)
	io.stdout:write("\1", kind, "\t", q, "\n")
	io.stdout:flush()
	return io.stdin:read("*l")
end
local cur, nextId = {}, 0
db = {
	escapeString = function(s) return "'" .. tostring(s):gsub("'", "''") .. "'" end,
	query = function(q) return ask("Q", q or "") == "ok" end, -- the engine reads nil as ""
	storeQuery = function(q)
		local a = ask("S", q)
		if a == "no" then return false end
		local rows = {}
		for r in a:gmatch("[^\3]+") do
			local row = {}
			for k, v in r:gmatch("([^\2=]+)=([^\2]*)") do row[k] = v end
			rows[#rows + 1] = row
		end
		nextId = nextId + 1
		cur[nextId] = {rows = rows, i = 1}
		return nextId
	end
}
result = {
	getNumber = function(id, c) return tonumber(cur[id].rows[cur[id].i][c]) or 0 end,
	getString = function(id, c) return cur[id].rows[cur[id].i][c] or "" end,
	next = function(id) cur[id].i = cur[id].i + 1 return cur[id].rows[cur[id].i] ~= nil end,
	free = function(id) cur[id] = nil end
}
local realDofile, mf, from, to = dofile, os.getenv("MUT_FILE"), os.getenv("MUT_FROM"), os.getenv("MUT_TO")
function dofile(path)
	if mf and path:sub(-#mf) == mf then
		local f = assert(io.open(path)) local s = f:read("*a") f:close()
		local a, b = s:find(from, 1, true)
		assert(a, "mutant text not found")
		return assert((loadstring or load)(s:sub(1, a - 1) .. to .. s:sub(b + 1)))()
	end
	return realDofile(path)
end
MESSAGE_EVENT_ADVANCE = 19
local events, timers, online, stores = {}, {}, {}, {}
function CreatureEvent(name)
	return {type = function() end, register = function(self) events[name] = self end}
end
function addEvent(fn, _, ...) timers[#timers + 1] = {fn, ...} end
function Player(id) return online[id] end
ChaosAdmin = {system = function(n) return _G[n] end, targetOnline = function(_, p) return p end}
dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/coin_buckets_core.lua")
ChaosShop = {addCoins = function(acc, n, bucket)
	return db.query(ChaosCoinBuckets.creditSql(Chaos.tables.shopCoins, acc, n, bucket)) end}
local reloaded
if os.getenv("OLD_CODE") then
	reloaded = dofile("tests/fixtures/beta_before_states.lua")
else
	dofile("data/scripts/chaos/beta.lua")
	dofile("data/scripts/chaos/admin/actions_chaos_currency.lua")
end
local function login(what)
	local kind, acc, guid, last = what:match("^(%a+):(%d+):(%d+):(%d+)$")
	local shown, store = 0, stores[guid] or {} -- the storages are saved with the character
	stores[guid] = store
	local p = {getId = function() return tonumber(guid) end, getGuid = function() return tonumber(guid) end,
		getName = function() return "Tester" .. guid end, getAccountId = function() return tonumber(acc) end,
		getLastLoginSaved = function() return tonumber(last) end, -- the engine reads a nil key as 0
		getStorageValue = function(_, k) return store[assert(k, "nil storage key")] or -1 end, -- a nil key would be 0, shared by every script
		setStorageValue = function(_, k, v) store[assert(k, "nil storage key")] = v end,
		sendTextMessage = function() shown = shown + 1 end}
	online[tonumber(guid)] = p
	if kind == "panel" then
		ChaosAdminPending["chaos_currency.beta_give"].handler(p, {player = p})
	else
		events.ChaosBetaLogin.onLogin(p)
	end
	local t = timers
	timers = {}
	for _, e in ipairs(t) do e[1](e[2], e[3]) end
	io.stdout:write("\1L\t", acc, "\t", tostring(shown), "\n")
	io.stdout:flush()
end
for i = 1, #arg do
	if arg[i] == "reload" then -- /reload scripts
		for _, f in ipairs(reloaded) do dofile("data/scripts/chaos/" .. f) end
	else
		login(arg[i])
	end
end
'''


def check(cond, what):
    global checks
    checks += 1
    if not cond:
        fails.append(what)
        print('FAIL ' + what)


class Die(Exception):
    pass


class World:
    def __init__(self, pymysql, lua, tmp):
        self.pymysql, self.lua = pymysql, lua
        self.harness = os.path.join(tmp, 'harness.lua')
        with open(self.harness, 'w', newline='\n') as f:
            f.write(HARNESS)
        self.srv = F.Server()
        self.srv.start()
        self.guid = 0
        self.sql("CREATE DATABASE chaos", None)
        with open(os.path.join(SERVER, 'sql', 'chaos.sql'), encoding='utf-8') as f:
            table = re.search(r'CREATE TABLE IF NOT EXISTS `chaos_shop_coins` \(.*?;', f.read(), re.S).group(0)
        self.sql(table)

    def connect(self, db='chaos'):
        return self.pymysql.connect(unix_socket=self.srv.sock, user='root', database=db, autocommit=True)

    def sql(self, text, db='chaos'):
        con = self.connect(db)
        try:
            with con.cursor() as c:
                c.execute(text)
                return c.fetchall()
        finally:
            con.close()

    def sql_file(self, name):
        rc, out = F.mysql(self.srv.sock, 'chaos', path=os.path.join(SERVER, 'sql', name))
        check(rc == 0, '%s loads: %s' % (name, out))

    def clear(self):
        self.sql('DELETE FROM chaos_beta_grants')
        self.sql('DELETE FROM chaos_shop_coins')

    def coins(self, account):
        r = self.sql('SELECT coins FROM chaos_shop_coins WHERE account_id = %d' % account)
        return r[0][0] if r else 0

    def restart_db(self):
        """mariadbd again on the same data after a SIGKILL"""
        self.srv.proc.wait()
        if os.path.exists(self.srv.sock):
            os.unlink(self.srv.sock)
        self.srv.proc = subprocess.Popen(self.srv.proc.args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(600):
            if os.path.exists(self.srv.sock) and F.mysql(self.srv.sock, None, 'SELECT 1')[0] == 0:
                return
            time.sleep(0.1)
        raise RuntimeError('mariadbd did not come back')

    def new(self, account, kind='login', last=0):
        self.guid += 1
        return '%s:%d:%d:%d' % (kind, account, self.guid, last)

    def run(self, logins, hook=None, reconnect=False, env=None):
        """One server process. hook(n, sql) before statement n of the logins (the schema of the start is not counted) may
        return die_before, die_after or lost. Returns {account: lines shown}, the statements made, died."""
        proc = subprocess.Popen([self.lua, self.harness] + logins, cwd=SERVER, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, env=dict(os.environ, **(env or {})))
        lost = (self.pymysql.err.OperationalError, self.pymysql.err.InterfaceError)
        box = {'con': self.connect()}
        shown, n, died = {}, 0, False

        def execute(q):
            while True:
                try:
                    with box['con'].cursor() as c:
                        c.execute(q)
                        return c.fetchall(), [d[0] for d in c.description or ()]
                except lost as e:
                    if not isinstance(e, self.pymysql.err.InterfaceError) and e.args[0] not in (2003, 2006, 2013, 1053):
                        raise
                    if not reconnect:
                        raise Die()
                while True:  # the engine: wait, connect, the same statement again
                    time.sleep(0.05)
                    try:
                        box['con'] = self.connect()
                        break
                    except lost:
                        pass
        try:
            for line in proc.stdout:
                if not line.startswith('\1'):
                    continue
                parts = line[1:].rstrip('\n').split('\t')
                if parts[0] == 'L':
                    shown[int(parts[1])] = shown.get(int(parts[1]), 0) + int(parts[2])
                    continue
                kind, q, act = parts[0], '\t'.join(parts[1:]), None
                if not q.startswith(('CREATE TABLE', 'ALTER TABLE')):
                    n += 1
                    act = hook(n, q) if hook else None
                if act == 'die_before':
                    raise Die()
                try:
                    rows, names = execute(q)
                    answer = 'ok' if kind == 'Q' else '\3'.join(
                        '\2'.join('%s=%s' % (a, b) for a, b in zip(names, r)) for r in rows) or 'no'
                except self.pymysql.err.MySQLError as e:
                    print('  [database] %s: %s' % (e, q[:160]))
                    answer = 'no'
                if act == 'die_after':
                    raise Die()
                proc.stdin.write(('no' if act == 'lost' else answer) + '\n')
                proc.stdin.flush()
        except Die:
            died = True
            proc.kill()
        err = proc.stderr.read()
        rc = proc.wait()
        check(died or rc == 0, 'the scripts ran: ' + err[-600:])
        try:
            box['con'].close()
        except self.pymysql.err.Error:
            pass
        return shown, n, died


def parallel(jobs):
    out = [None] * len(jobs)

    def one(i):
        out[i] = jobs[i]()
    threads = [threading.Thread(target=one, args=(i,)) for i in range(len(jobs))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    check(all(o is not None for o in out), 'every server of the round ran')
    return [o or ({}, 0, True) for o in out]


OLD_TABLE = ("CREATE TABLE `chaos_beta_grants` (`account_id` int(11) NOT NULL, `kind` varchar(16) NOT NULL DEFAULT 'starter', "
             "`coins` int(11) NOT NULL DEFAULT 0, `player_id` int(11) NOT NULL DEFAULT 0, `granted_at` bigint(20) NOT NULL "
             "DEFAULT 0, PRIMARY KEY (`account_id`)) ENGINE=InnoDB DEFAULT CHARSET=utf8")


def test_old_install(w):
    for how in ('server/sql', 'beta.lua'):
        w.sql('DROP TABLE IF EXISTS chaos_beta_grants')
        w.sql('DELETE FROM chaos_shop_coins')
        w.sql(OLD_TABLE)
        w.sql("INSERT INTO chaos_beta_grants VALUES (1, 'starter', 5000, 1, 1), (2, 'starter', 5000, 2, 1)")
        w.sql('INSERT INTO chaos_shop_coins (account_id, coins) VALUES (1, 4200)')  # 2 never got its coins
        if how == 'server/sql':
            w.sql_file('chaos_beta.sql')
            w.sql_file('chaos_beta.sql')
        shown, _, _ = w.run([w.new(1), w.new(2), w.new(2, last=1690000000), w.new(2, 'panel'), w.new(3)])
        check(w.coins(1) == 4200 and w.coins(2) == 0, how + ': old rows are not paid again')
        check(shown.get(1) == 0 and shown.get(2) == 0, how + ': and see no line')
        check(w.coins(3) == COINS and shown.get(3) == 1, how + ': a new account of the old install gets its coins')
        states = dict(w.sql('SELECT account_id, state FROM chaos_beta_grants'))
        check(states == {1: 'legacy', 2: 'legacy', 3: 'paid'}, how + ': states %r' % states)
    engines = w.sql("SELECT TABLE_NAME FROM information_schema.TABLES WHERE TABLE_SCHEMA = 'chaos' AND ENGINE = 'InnoDB'")
    check(len(engines) == 2, 'both tables are InnoDB: %r' % (engines,))


def test_reload(w):
    """`install_all.py --only files`, then /reload scripts (docs/LAUNCH.md "Hotfix without a restart"): the old code is in
    memory, its table has no new columns, nobody ran the SQL file."""
    old = {'OLD_CODE': '1'}
    w.sql('DROP TABLE IF EXISTS chaos_beta_grants')
    w.sql('DELETE FROM chaos_shop_coins')
    shown, _, _ = w.run([w.new(1), 'reload', w.new(1), w.new(2), w.new(2), 'reload', w.new(3), w.new(2)], env=old)
    got = [(w.coins(a), shown.get(a)) for a in (1, 2, 3)]
    check(got == [(COINS, 1)] * 3, 'reload over the old code: every account has its coins and one line: %r' % got)
    states = dict(w.sql('SELECT account_id, state FROM chaos_beta_grants'))
    check(states == {1: 'legacy', 2: 'paid', 3: 'paid'}, 'reload over the old code: states %r' % states)

    # another connection holds the table while the reload wants its columns: MariaDB refuses the ALTER (lock wait timeout)
    w.sql('DROP TABLE chaos_beta_grants')
    w.sql('DELETE FROM chaos_shop_coins')
    w.sql(OLD_TABLE)
    w.sql('SET GLOBAL lock_wait_timeout = 1')
    holder = w.connect()
    holder.autocommit(False)
    try:
        with holder.cursor() as c:
            c.execute('SELECT * FROM chaos_beta_grants')
        seen = []

        def release(n, q):
            if n == 1:
                seen.append(w.sql("SHOW COLUMNS FROM chaos_beta_grants LIKE 'state'"))
                holder.rollback()
        first = w.new(5)
        again = first.rsplit(':', 1)[0] + ':1690000000'
        shown, _, _ = w.run(['reload', first, 'reload', again, w.new(5)], hook=release, env=old)
        check(len(seen) == 1 and not seen[0], 'the first reload got no columns: %r' % seen)
        check(w.coins(5) == COINS and shown.get(5) == 1, 'columns refused at the first reload: the same character gets the '
              'coins at a later login: %d coins, %r lines' % (w.coins(5), shown.get(5)))
    finally:
        holder.close()
        w.sql('SET GLOBAL lock_wait_timeout = DEFAULT')


def test_buckets(w):
    w.clear()
    w.sql('INSERT INTO chaos_shop_coins (account_id, coins, bought, pass) VALUES (1, 1000, 300, 100), (2, 100, 300, 50)')
    w.run([w.new(1), w.new(2)])
    got = w.sql('SELECT coins, bought, pass FROM chaos_shop_coins ORDER BY account_id')
    check(list(got) == [(1500, 300, 100), (600, 100, 0)], 'the coins go in as earned, the other buckets stay: %r' % (got,))


def test_faults(w):
    w.clear()
    _, count, _ = w.run([w.new(1)])
    print('  a paying login makes %d statements' % count)
    account = 100
    for at in range(1, count + 1):
        for act in ('die_before', 'die_after', 'lost'):
            account += 1
            what = '%s at statement %d' % (act, at)
            first = w.new(account)
            shown, _, died = w.run([first], hook=lambda n, q, at=at, act=act: act if n == at else None)
            lines = shown.get(account, 0)
            check(lines == 0 or w.coins(account) == COINS, what + ': no line without coins')
            # a dead server saved nothing: the character's next login is its first again; else the account's row or the
            # mark on the character (beta_grant_test.lua) brings it back, here a new character of the account
            shown, _, _ = w.run([first if died else w.new(account)])
            lines += shown.get(account, 0)
            check(w.coins(account) == COINS, '%s: the next login pays: %d' % (what, w.coins(account)))
            shown, _, _ = w.run([w.new(account), w.new(account, 'panel')])
            lines += shown.get(account, 0)
            check(w.coins(account) == COINS and lines <= 1, '%s: once: %d, %d lines' % (what, w.coins(account), lines))


def race(w, account, kinds, env=None):
    bar = threading.Barrier(len(kinds))

    def together(n, q):
        try:
            bar.wait(3)
        except threading.BrokenBarrierError:
            pass  # one of them is through: the rest runs free
    out = parallel([lambda k=k: w.run([w.new(account, k)], hook=together, env=env) for k in kinds])
    return w.coins(account), sum(o[0].get(account, 0) for o in out)


def test_races(w):
    w.clear()
    for i in range(12):
        kinds = ['login', 'panel'] if i % 3 == 0 else ['login'] * 2 if i % 3 == 1 else ['login', 'login', 'panel', 'login', 'login', 'panel']
        coins, lines = race(w, 1000 + i, kinds)
        check(coins == COINS and lines == 1, 'race %d (%s): %d coins, %d lines' % (i, ' + '.join(kinds), coins, lines))
    with open(os.path.join(SERVER, 'data', 'scripts', 'chaos', 'coin_buckets_core.lua'), encoding='utf-8') as f:
        guarded = " AND `%s`.`state` = 'pending'" in f.read()
    check(guarded, 'the credit asks for a pending row')
    if guarded:
        env = {'MUT_FILE': 'coin_buckets_core.lua', 'MUT_FROM': " AND `%s`.`state` = 'pending'\"", 'MUT_TO': '"'}
        got = [race(w, 2000 + i, ['login'] * 4, env)[0] for i in range(3)]
        check(max(got) > COINS, 'without the guard the race pays more than once: %r' % got)
        print('  without the guard the same race gives %r coins' % got)


def test_killed_database(w):
    for i, reconnect in enumerate((False, True, False, True)):
        w.clear()
        accounts = list(range(1, 241))
        logins = [[w.new(a) for a in accounts[k::4]] for k in range(4)]
        state = {'n': 0, 'at': random.randint(200, 700)}
        lock = threading.Lock()

        def hook(n, q):
            with lock:
                state['n'] += 1
                kill = state['n'] == state['at']
            if kill:
                w.srv.proc.kill()
                again = threading.Thread(target=w.restart_db)
                again.start()
                state['again'] = again
        what = 'mariadbd killed at statement %d, servers that %s' % (state['at'], 'reconnect' if reconnect else 'die with it')
        parallel([lambda l=l: w.run(l, hook=hook, reconnect=reconnect) for l in logins])
        check('again' in state, what + ': it was killed')
        if 'again' in state:
            state['again'].join()
        rows = w.sql('SELECT g.account_id, g.state, COALESCE(c.coins, 0) FROM chaos_beta_grants g LEFT JOIN chaos_shop_coins c '
                     'ON c.account_id = g.account_id')
        torn = [r for r in rows if r[2] != (COINS if r[1] == 'paid' else 0)]
        check(not torn, '%s: state and coins agree in every row: %r' % (what, torn[:5]))
        if reconnect:
            check(len(rows) == len(accounts) and all(r[1] == 'paid' for r in rows), what + ': every login paid in the end')
        w.run([w.new(a) for a in accounts])
        got = w.sql('SELECT COUNT(*), MIN(coins), MAX(coins) FROM chaos_shop_coins')[0]
        check(got == (len(accounts), COINS, COINS), '%s: after the next login everyone has the coins once: %r' % (what, got))
        print('  %s: %d rows, %d paid' % (what, len(rows), sum(r[1] == 'paid' for r in rows)))


def main():
    need = 1 if '--require' in sys.argv else 0
    lua = testskip.which('luajit', 'lua5.3', part='the starter coins on a real database')
    try:
        import pymysql
    except ImportError:
        testskip.skip('pymysql', 'the starter coins on a real database')
        return need
    db = F.which('mariadb-install-db', 'mysql_install_db') and F.which('mariadbd')
    if not (testskip.have(db, 'MariaDB', 'the starter coins on a real database') and lua):
        return need
    with tempfile.TemporaryDirectory() as tmp:
        w = World(pymysql, lua, tmp)
        try:
            print('MariaDB ' + w.sql('SELECT VERSION()')[0][0])
            for test in (test_old_install, test_reload, test_buckets, test_faults, test_races, test_killed_database):
                print(test.__name__)
                try:
                    test(w)
                except (pymysql.err.MySQLError, RuntimeError) as e:
                    check(False, '%s stopped: %r' % (test.__name__, e))
        finally:
            w.srv.stop()
    print('beta_grant_db_test: %d checks, %d failures' % (checks, len(fails)))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
