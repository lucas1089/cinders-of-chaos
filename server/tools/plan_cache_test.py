#!/usr/bin/env python3
"""Tests of the compiled plan cache of world_gen.compile_or_fail (O974; CINDERS_PLAN_CACHE, the campaign-audit job of CI).

A cached compile is taken only while every file the planner reads is the same (world_gen.source_digest). A child
process with a cold planner compiles example plans of every kind (plateaus, waterfalls, water, buildings, ruins, floors
joined by stairs, a boss) on the client pair of the campaign; each file it opens, in Python and in the Lua generator,
must be one of world_gen.digest_files(). Then: every folder of DIGEST_DATA is there, the runtime tag names the Lua
binary, the key of one compile follows the floor change ids and the code of the plan changes (not their line), and a
disk cache is kept under the digest and read back the same.

python3 -I server/tools/plan_cache_test.py   (needs luajit and numpy; about a minute)
"""
import json
import os
import pickle
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
ROOT = os.path.dirname(SERVER)
sys.path.insert(0, HERE)

EXAMPLES = ('highland_hunt', 'waterfall_highland', 'river_hunt', 'village_square', 'ruined_hamlet', 'crypt_boss')
CAMPAIGN_PAIR = 116     # areaplan/world/examples/campaign_world.json client_pair

# the child's Lua wrapper: logs each file the generator opens or loads, then runs the script with its own arguments
LUA_TRACE = r'''
local log, rawopen, rawdofile, rawloadfile = os.getenv("PLAN_CACHE_TRACE"), io.open, dofile, loadfile
local function note(p)
	local f = rawopen(log, "a")
	if f then f:write(tostring(p), "\n"); f:close() end
end
io.open = function(p, ...) note(p); return rawopen(p, ...) end
dofile = function(p, ...) note(p); return rawdofile(p, ...) end
loadfile = function(p, ...) note(p); return rawloadfile(p, ...) end
local rawlines, rawinput = io.lines, io.input
io.lines = function(p, ...) if p then note(p) end; return rawlines(p, ...) end
io.input = function(p, ...) if type(p) == "string" then note(p) end; return rawinput(p, ...) end
local script, rest = arg[1], {}
for i = 2, #arg do rest[i - 1] = arg[i] end
rest[0] = script
arg = rest
return rawdofile(script)
'''

FAILS = []


def ok(cond, what):
    if not cond:
        FAILS.append(what)
        print('FAIL ' + what)


def child(out):
    """compile the examples cold; write {python: [paths], lua: [paths]} (the opens while compiling) to out"""
    os.environ['CINDERS_PLAN_JOBS'] = '1'
    os.environ.pop('CINDERS_PLAN_CACHE', None)
    tmp = tempfile.mkdtemp(prefix='plan_cache_test_')
    tracer = os.path.join(tmp, 'trace.lua')
    with open(tracer, 'w') as f:
        f.write(LUA_TRACE)
    lua_log = os.path.join(tmp, 'lua.log')
    opened = set()
    on = []

    def hook(event, args):
        if on and event == 'open' and isinstance(args[0], str):
            opened.add(os.path.abspath(args[0]))

    sys.addaudithook(hook)
    import area_plan_core as C
    import world_gen as WG
    run = subprocess.run

    def traced(args, *a, **kw):
        if isinstance(args, list) and len(args) > 1 and args[0] == C.lua_bin() and str(args[1]).endswith('.lua'):
            args = [args[0], tracer] + args[1:]
            kw['env'] = dict(kw.get('env') or os.environ, PLAN_CACHE_TRACE=lua_log)
        return run(args, *a, **kw)

    subprocess.run = traced
    on.append(1)
    for name in EXAMPLES:
        with open(os.path.join(HERE, 'areaplan', 'examples', name + '.json'), encoding='utf-8') as f:
            plan = json.load(f)
        plan['origin'] = dict(x=WG.COMPILE_AT[0], y=WG.COMPILE_AT[1], z=7)
        try:
            WG._compile_or_fail(plan, CAMPAIGN_PAIR, None)
        except WG.WorldError as e:     # a refused plan read its inputs all the same
            print('note %s: %s' % (name, str(e).splitlines()[0][:100]))
    on.clear()
    subprocess.run = run
    lua = []
    if os.path.isfile(lua_log):
        with open(lua_log) as f:
            lua = sorted(set(os.path.abspath(os.path.join(SERVER, p)) for p in f.read().split('\n') if p))
    with open(out, 'w') as f:
        json.dump(dict(python=sorted(opened), lua=lua), f)


def repo_files(paths):
    """the files of the repo among paths, server/ relative (bytecode and the temporary job files left out)"""
    out = set()
    for p in paths:
        if not os.path.isfile(p) or '__pycache__' in p or os.path.relpath(p, ROOT).startswith('..'):
            continue
        out.add(os.path.relpath(p, SERVER).replace(os.sep, '/'))
    return out


def outside_reads(paths):
    """the files among paths that are neither in the repo nor in the runtime (the interpreter, its libraries and
    sys.path, the temporary folder of the job files): an input the digest cannot see"""
    allowed = {sys.prefix, sys.base_prefix, sys.exec_prefix, sys.base_exec_prefix, tempfile.gettempdir(), ROOT}
    allowed |= {p for p in sys.path if p and os.path.isdir(p)}
    try:
        import numpy
        allowed.add(os.path.dirname(os.path.dirname(numpy.__file__)))
    except ImportError:   # not a skip: no numpy, no files of it to allow
        pass
    allowed = [os.path.realpath(a).rstrip(os.sep) + os.sep for a in allowed]
    return sorted(p for p in paths if os.path.isfile(p) and not any(os.path.realpath(p).startswith(a) for a in allowed))


def test_reads_in_digest():
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, 'opens.json')
        res = subprocess.run([sys.executable, '-I', os.path.abspath(__file__), '--child', out], cwd=SERVER,
                             capture_output=True, text=True)
        ok(res.returncode == 0, 'the child compiled the examples: ' + res.stderr.strip()[-600:])
        if res.returncode != 0:
            return
        with open(out) as f:
            seen = json.load(f)
    import world_gen as WG
    files = set(WG.digest_files())
    py, lua = repo_files(seen['python']), repo_files(seen['lua'])
    ok(len(py) > 20 and len(lua) > 3, 'the trace saw the compile (%d Python, %d Lua files)' % (len(py), len(lua)))
    for what, got in (('Python', py), ('Lua', lua)):
        missing = sorted(got - files)
        ok(not missing, 'every file the %s side of a compile reads is in the digest, not: %s' % (what, missing[:12]))
    away = outside_reads(seen['python'] + seen['lua'])
    ok(not away, 'a compile reads no file out of the repo and the runtime: %s' % away[:12])
    for must in ('data/scripts/chaos/rift_config.lua', 'data/items/art_items.csv', 'data/items/chaos_items.xml',
                 '../client/tools/sprites/art_import/cliff_art.csv', 'data/scripts/chaos/bounty_pool.lua'):
        ok(must in py | lua, 'the trace saw %s' % must)
    for skip in sorted(WG.DIGEST_SKIP):
        ok('tools/' + skip not in files, 'the world layer file %s is out of the digest' % skip)


def test_digest_parts():
    import area_plan_core as C
    import world_gen as WG
    for folder, _s, _e, _deep in WG.DIGEST_DATA:
        ok(folder == '.' or os.path.isdir(os.path.normpath(os.path.join(SERVER, folder))), 'the digest folder %s is there' % folder)
    files = WG.digest_files()
    ok(files == sorted(set(files)) and all('\\' not in p for p in files), 'the digest files are sorted, once, with /')
    ok(any(p.startswith('data/monster/monsters/chaos/') and p.count('/') > 4 for p in files),
       'the monster folders below data/monster/monsters/chaos are in the digest')
    ok(not any(p.endswith('_test.py') or p.startswith('tools/tester_') for p in files), 'no test or tester bot in the digest')
    old = os.environ.get('LUAJIT')
    try:
        os.environ['LUAJIT'] = 'lua5.3'
        t53 = WG.runtime_tag()
        os.environ['LUAJIT'] = 'luajit'
        tjit = WG.runtime_tag()
    finally:
        if old is None:
            os.environ.pop('LUAJIT', None)
        else:
            os.environ['LUAJIT'] = old
    ok(t53 != tjit and 'luajit' in tjit, 'the runtime tag names the Lua binary')
    ok(C.lua_bin() == (old or 'luajit'), 'LUAJIT restored')


def test_key():
    import world_gen as WG
    plan = dict(id='k', origin=dict(x=0, y=0, z=7), seed=3)

    def drop(*k, keep=False):     # the two lambdas have one name: only their code tells them apart
        if keep:
            return lambda p: {x: v for x, v in p.items() if x in k}
        return lambda p: {x: v for x, v in p.items() if x not in k}

    saved = set(WG.SPECIAL)
    try:
        WG.SPECIAL.clear()
        WG.SPECIAL.update({1, 2})
        base = WG._cache_key(plan, 116, (drop('water'),))
        ok(drop('water').__qualname__ == drop('water', keep=True).__qualname__, 'the two plan changes share a name')
        ok(base == WG._cache_key(dict(plan), 116, (drop('water'),)), 'the same compile has the same key')
        ok(base != WG._cache_key(plan, 116, (drop('plateaus'),)), 'the key follows the values a plan change holds')
        ok(base != WG._cache_key(plan, 116, (drop('water', keep=True),)), 'the key follows the code of a plan change')
        ok(base != WG._cache_key(plan, 121, (drop('water'),)), 'the key follows the client pair')
        ok(WG._cache_key(plan, 116, (lambda p, n=3: p,)) != WG._cache_key(plan, 116, (lambda p, n=4: p,)),
           'the key follows the defaults of a plan change')
        WG.SPECIAL.add(3)
        ok(base != WG._cache_key(plan, 116, (drop('water'),)), 'the key follows the floor change ids')
    finally:
        WG.SPECIAL.clear()
        WG.SPECIAL.update(saved)
    # another process (another string hash seed) gives the same keys: the campaign's plan changes, a set constant
    got = [subprocess.run([sys.executable, '-I', os.path.abspath(__file__), '--keys'], cwd=SERVER, capture_output=True,
                          text=True).stdout.strip() for _ in range(3)]
    ok(got[0] and len(set(got)) == 1 and got[0] == child_keys(), 'the keys are the same in every process: %s' % got)


def child_keys():
    """the keys of a plan with the campaign zone's plan changes and with one testing a set of names"""
    import world_campaign as WC
    import world_gen as WG
    plan = dict(id='k', origin=dict(x=0, y=0, z=7), seed=3)
    names = lambda p: {k: v for k, v in p.items() if k not in {'water', 'waterfalls', 'plateaus', 'buildings', 'ruin', 'roof'}}  # noqa: E731
    return ' '.join(WG._cache_key(plan, 116, t) for t in (WC.zone_tries(), (names,)))


def test_disk():
    import world_gen as WG
    with open(os.path.join(HERE, 'areaplan', 'examples', 'river_hunt.json'), encoding='utf-8') as f:
        plan = json.load(f)
    plan['origin'] = dict(x=1000, y=1200, z=7)
    old = {k: os.environ.get(k) for k in ('CINDERS_PLAN_CACHE', 'CINDERS_PLAN_JOBS')}
    with tempfile.TemporaryDirectory() as d:
        try:
            os.environ['CINDERS_PLAN_CACHE'] = d
            os.environ['CINDERS_PLAN_JOBS'] = '1'
            WG._compile_cache.clear()
            p1, r1 = WG.compile_or_fail(plan, CAMPAIGN_PAIR, None)
            sub = os.path.join(d, WG.source_digest()[:16])
            kept = os.listdir(sub) if os.path.isdir(sub) else []
            ok(os.listdir(d) == [WG.source_digest()[:16]] and len(kept) == 1 and kept[0].endswith('.pickle'),
               'one compile kept on disk under the digest: %s' % os.listdir(d))
            WG._compile_cache.clear()
            if kept:
                os.utime(os.path.join(sub, kept[0]), (1, 1))
            real = WG._compile_or_fail

            def refuse(*_a):
                raise AssertionError('compiled again')
            WG._compile_or_fail = refuse
            try:
                p2, r2 = WG.compile_or_fail(plan, CAMPAIGN_PAIR, None)
            finally:
                WG._compile_or_fail = real
            ok(pickle.dumps((p1, r1['tiles'])) == pickle.dumps((p2, r2['tiles'])), 'the disk cache gives the same compile back')
            ok(kept and os.path.getmtime(os.path.join(sub, kept[0])) > 1, 'a file read from the disk cache is marked used')
            ok(p2['origin'] == plan['origin'], 'the cached compile moved to the plan origin')
        finally:
            WG._compile_cache.clear()
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


def main():
    if sys.argv[1:2] == ['--child']:
        child(sys.argv[2])
        return 0
    if sys.argv[1:2] == ['--keys']:
        print(child_keys())
        return 0
    test_digest_parts()
    test_key()
    test_disk()
    test_reads_in_digest()
    if FAILS:
        print('%d FAIL' % len(FAILS))
        return 1
    print('plan_cache_test: OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())
