#!/usr/bin/env python3
"""Tests of mapeditor/tools/pack_worldgen.py (O856): the glob rule, every line of mapeditor/worldgen_files.txt matches
a file, the files packed into a temporary folder build a small world from the pack alone (luajit, numpy) with the same
OTBM, spawn and house bytes as the repository run, the runtime unpack on synthetic downloads (the ._pth names
Lib\\site-packages and imports site, a wrong sha256, a zip entry that leaves the folder and a luajit that is not a
Windows program are refused) and the pins."""
import json
import os
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

import pack_worldgen as P  # noqa: E402

FAILS = []


def ok(cond, what):
    if not cond:
        FAILS.append(what)
        print('FAIL ' + what)


# ---- the glob rule
ok(P.match('server/tools/*.py', 'server/tools/world_gen.py'), '* inside one folder')
ok(not P.match('server/tools/*.py', 'server/tools/x/y.py'), '* does not cross a folder')
ok(P.match('a/**/*.xml', 'a/b.xml') and P.match('a/**/*.xml', 'a/b/c/d.xml'), '** reaches any depth, also none')
ok(not P.match('a/**/*.xml', 'b/a/c.xml'), '** keeps its head')

# ---- the list
files, missing = P.resolve()
ok(not missing, 'every line of worldgen_files.txt matches a file: %s' % missing)
ok('server/tools/world_gen.py' in files and 'server/tools/areaplan_build.lua' in files
   and any(f.startswith('server/data/monster/monsters/chaos/') for f in files), 'the generator, the Lua build, monsters')
ok(not any(f.endswith('_test.py') for f in files), 'no test file is shipped')

# ---- a world from the pack alone
SPEC = {"schema": "chaos-world/1", "id": "pack_world", "name": "Pack World", "seed": 3, "sea": 20,
        "continents": [{"id": "terra", "name": "Terra", "theme": "earth", "coast": 10,
                        "city": {"size": [64, 72], "plaza": [40, 40], "shops": 1, "houses": 2},
                        "sewer": {"size": [36, 30]},
                        "hunts": {"count": 2, "size": [48, 44], "level": [8, 120], "gap": 14}}]}

with tempfile.TemporaryDirectory(prefix='pack_worldgen_test_') as tmp:
    pack = os.path.join(tmp, 'worldgen')
    got = P.pack_files(pack)
    ok(len(got) == len(files) and os.path.isfile(os.path.join(pack, 'FILES.txt')), 'packed with FILES.txt')
    spec = os.path.join(tmp, 'spec.json')
    with open(spec, 'w') as f:
        json.dump(SPEC, f)
    outs = {}
    for name, base in (('pack', pack), ('repo', ROOT)):
        out = os.path.join(tmp, 'out_' + name)
        r = subprocess.run([sys.executable, '-I', os.path.join(base, 'server', 'tools', 'world_gen.py'), spec, '--out', out,
                            '--progress'], cwd=tmp, capture_output=True, text=True)
        ok(r.returncode == 0, '%s run exits 0: %s' % (name, (r.stdout + r.stderr)[-800:]))
        ok(r.stdout.startswith('PROGRESS cont=0/1 stage=city k=1/1 id=terra_city'), '%s run: progress lines first' % name)
        ok('stage=audit' in r.stdout and 'ERROR' not in r.stdout, '%s run: audited, no QA error' % name)
        outs[name] = out
    for f in ('pack_world.otbm', 'pack_world-spawn.xml', 'pack_world-house.xml'):
        a, b = (open(os.path.join(outs[n], f), 'rb').read() for n in ('pack', 'repo'))
        ok(a == b and len(a) > 100, 'the pack writes the same %s as the repository' % f)

    # ---- the runtime on synthetic downloads
    def zipped(path, entries):
        with zipfile.ZipFile(path, 'w') as z:
            for k, v in entries.items():
                z.writestr(k, v)
        return path
    py = zipped(os.path.join(tmp, 'py.zip'), {'python.exe': 'MZ', P.PTH: 'python312.zip\r\n.\r\n\r\n# Uncomment\r\n#import site\r\n'})
    npw = zipped(os.path.join(tmp, 'np.whl'), {'numpy/__init__.py': '', 'numpy.libs/x.dll': 'MZ'})
    lj = os.path.join(tmp, 'luajit.exe')
    with open(lj, 'wb') as f:
        f.write(b'MZ\x90\x00')
    pins = {'python': dict(P.PINS['python'], sha256=P.sha256_of(py)), 'numpy': dict(P.PINS['numpy'], sha256=P.sha256_of(npw))}
    rt = os.path.join(tmp, 'rt')
    P.unpack_runtime(rt, py, npw, lj, pins)
    pth = open(os.path.join(rt, 'python', P.PTH), 'rb').read().decode()
    ok(pth.endswith('Lib\\site-packages\r\nimport site\r\n') and '#import site' not in pth and pth.startswith('python312.zip'),
       'the ._pth names Lib\\site-packages and imports site: %r' % pth)
    ok(os.path.isfile(os.path.join(rt, 'python', 'Lib', 'site-packages', 'numpy', '__init__.py')), 'numpy in site-packages')
    ok(os.path.isfile(os.path.join(rt, 'luajit', 'luajit.exe')), 'luajit.exe copied')
    P.unpack_runtime(rt, py, npw, lj, pins)
    ok(open(os.path.join(rt, 'python', P.PTH), 'rb').read().decode() == pth, 'a second unpack writes the same ._pth')

    def refused(fn, what):
        try:
            fn()
        except P.PackError:
            return
        ok(False, what)
    refused(lambda: P.unpack_runtime(os.path.join(tmp, 'r2'), py, npw, lj, P.PINS), 'a file that is not the pinned one is refused')
    bad = zipped(os.path.join(tmp, 'bad.zip'), {'../evil.txt': 'x', P.PTH: ''})
    refused(lambda: P.unpack_runtime(os.path.join(tmp, 'r3'), bad, npw, lj, dict(pins, python=dict(pins['python'], sha256=P.sha256_of(bad)))),
            'a zip entry that leaves the folder is refused')
    ok(not os.path.exists(os.path.join(tmp, 'evil.txt')), 'and nothing was written outside')
    elf = os.path.join(tmp, 'luajit_elf')
    with open(elf, 'wb') as f:
        f.write(b'\x7fELF')
    refused(lambda: P.unpack_runtime(os.path.join(tmp, 'r4'), py, npw, elf, pins), 'a luajit that is not a Windows program')

# ---- the pins
for name in ('python', 'numpy'):
    ok(len(P.PINS[name]['sha256']) == 64 and P.PINS[name]['url'].startswith('https://')
       and P.PINS[name]['url'].endswith(P.PINS[name]['file']), '%s pinned by url and sha256' % name)
ok(len(P.PINS['luajit']['commit']) == 40, 'LuaJIT pinned by a full commit')
ok('cp312' in P.PINS['numpy']['file'] and '3.12' in P.PINS['python']['file'] and P.PTH == 'python312._pth',
   'numpy built for the Python of the pin')

if FAILS:
    print('%d FAILED' % len(FAILS))
    sys.exit(1)
print('pack_worldgen_test: all passed')
