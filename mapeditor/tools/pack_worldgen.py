#!/usr/bin/env python3
"""The world generator inside the map editor package (O856, mapeditor/README.md "New world in one click (O856)").

File > New world of our map editor runs server/tools/world_gen.py (O855). On Windows the package brings it along in
mapeditor\\worldgen\\: the generator files of mapeditor/worldgen_files.txt in the repository layout, an embeddable
Python, numpy for the audits and luajit for the area generator. The editor looks there first.

usage:
  python3 -I mapeditor/tools/pack_worldgen.py files DEST          copy the listed files into DEST (repository layout)
  python3 -I mapeditor/tools/pack_worldgen.py check               every line of the list matches a file
  python3 -I mapeditor/tools/pack_worldgen.py runtime DEST --python ZIP --numpy WHEEL --luajit EXE
                                                                   unpack the runtime into DEST/python, DEST/luajit
  python3 -I mapeditor/tools/pack_worldgen.py pins                 the pinned downloads, one "name url sha256" a line

The runtime files are checked against PINS (sha256) before anything is unpacked; a different file is refused. luajit
is not downloaded: windows-package.yml builds it from the pinned LuaJIT commit (PINS) with mingw-w64.
"""
import fnmatch
import hashlib
import os
import shutil
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
LIST = os.path.join(ROOT, 'mapeditor', 'worldgen_files.txt')

# Python 3.12.10 (2025-04-08, the last 3.12 with Windows binaries) and numpy 2.2.6 for it; LuaJIT v2.1 of 2026-11-19
PINS = {
    'python': dict(file='python-3.12.10-embed-amd64.zip',
                   url='https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip',
                   sha256='4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3'),
    'numpy': dict(file='numpy-2.2.6-cp312-cp312-win_amd64.whl',
                  url='https://files.pythonhosted.org/packages/36/fa/8c9210162ca1b88529ab76b41ba02d433fd54fecaf6feb70ef9f124683f1/'
                      'numpy-2.2.6-cp312-cp312-win_amd64.whl',
                  sha256='c1f9540be57940698ed329904db803cf7a402f3fc200bfe599334c9bd84a40b2'),
    'luajit': dict(file='LuaJIT', url='https://github.com/LuaJIT/LuaJIT',
                   sha256='', commit='96f7b297326e9fd454b7186c6858b2773f94a0dc'),
}
PTH = 'python312._pth'


class PackError(Exception):
    pass


def patterns(path=LIST):
    out = []
    for line in open(path, encoding='utf-8'):
        line = line.strip()
        if line and not line.startswith('#'):
            out.append(line)
    return out


def tracked(root=ROOT, tops=('server', 'tools', 'client/tools')):
    """every file under the top folders of root (repository relative, '/' separated), skipping caches"""
    out = []
    for top in tops:
        for d, dirs, files in os.walk(os.path.join(root, *top.split('/'))):
            dirs[:] = sorted(x for x in dirs if x not in ('__pycache__', 'node_modules'))
            rel = os.path.relpath(d, root).replace(os.sep, '/')
            out += [rel + '/' + f for f in sorted(files)]
    return sorted(out)


def match(pattern, rel):
    """fnmatch where '*' stays inside one folder and '**/' reaches any depth (also none)"""
    if '**/' in pattern:
        head, tail = pattern.split('**/', 1)
        if not rel.startswith(head):
            return False
        rest = rel[len(head):].split('/')
        return any(match(tail, '/'.join(rest[i:])) for i in range(len(rest)))
    if pattern.count('/') != rel.count('/'):
        return False
    return fnmatch.fnmatchcase(rel, pattern)


def resolve(root=ROOT, pats=None):
    """(files, unmatched patterns), files sorted"""
    pats = patterns() if pats is None else pats
    files = tracked(root)
    got, missing = set(), []
    for p in pats:
        hit = [f for f in files if match(p, f)]
        if not hit:
            missing.append(p)
        got.update(hit)
    return sorted(got), missing


def pack_files(dest, root=ROOT, pats=None):
    files, missing = resolve(root, pats)
    if missing:
        raise PackError('no file matches: ' + ', '.join(missing))
    lines = []
    for rel in files:
        src = os.path.join(root, rel)
        out = os.path.join(dest, *rel.split('/'))
        os.makedirs(os.path.dirname(out), exist_ok=True)
        shutil.copyfile(src, out)
        lines.append('%s  %s' % (sha256_of(out), rel))
    with open(os.path.join(dest, 'FILES.txt'), 'w', newline='\r\n') as f:
        f.write('\n'.join(lines) + '\n')
    return files


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def check_pin(name, path, pins=PINS):
    want = pins[name]['sha256']
    have = sha256_of(path)
    if have != want:
        raise PackError('%s: sha256 %s is not the pinned %s (%s)' % (path, have, want, pins[name]['file']))


def unpack_runtime(dest, python_zip, numpy_whl, luajit_exe, pins=PINS):
    """DEST/python: the embeddable Python with numpy in Lib/site-packages (its ._pth names that folder and imports
    site); DEST/luajit/luajit.exe"""
    check_pin('python', python_zip, pins)
    check_pin('numpy', numpy_whl, pins)
    if not os.path.isfile(luajit_exe):
        raise PackError('no luajit at %s' % luajit_exe)
    with open(luajit_exe, 'rb') as f:
        if f.read(2) != b'MZ':
            raise PackError('%s is not a Windows program' % luajit_exe)
    py = os.path.join(dest, 'python')
    os.makedirs(py, exist_ok=True)
    with zipfile.ZipFile(python_zip) as z:
        safe_extract(z, py)
    pth = os.path.join(py, PTH)
    if not os.path.isfile(pth):
        raise PackError('the Python zip has no %s' % PTH)
    site = os.path.join(py, 'Lib', 'site-packages')
    os.makedirs(site, exist_ok=True)
    with zipfile.ZipFile(numpy_whl) as z:
        safe_extract(z, site)
    lines = [l.rstrip('\r\n') for l in open(pth, encoding='utf-8')]
    keep = [l for l in lines if l.strip() not in ('#import site', 'import site', 'Lib\\site-packages')]
    with open(pth, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write('\n'.join(keep + ['Lib\\site-packages', 'import site']) + '\n')
    lj = os.path.join(dest, 'luajit')
    os.makedirs(lj, exist_ok=True)
    shutil.copyfile(luajit_exe, os.path.join(lj, 'luajit.exe'))
    return py


def safe_extract(z, dest):
    base = os.path.realpath(dest)
    for info in z.infolist():
        out = os.path.realpath(os.path.join(dest, info.filename))
        if out != base and not out.startswith(base + os.sep):
            raise PackError('%s leaves the folder' % info.filename)
    z.extractall(dest)


def main(argv):
    if not argv:
        print(__doc__)
        return 1
    cmd, rest = argv[0], argv[1:]
    try:
        if cmd == 'files' and len(rest) == 1:
            files = pack_files(rest[0])
            print('packed %d files into %s' % (len(files), rest[0]))
            return 0
        if cmd == 'check' and not rest:
            files, missing = resolve()
            for p in missing:
                print('ERROR no file matches %s' % p)
            print('%d files, %d lines without a file' % (len(files), len(missing)))
            return 1 if missing else 0
        if cmd == 'pins' and not rest:
            for name in sorted(PINS):
                p = PINS[name]
                print('%s %s %s' % (name, p['url'], p['sha256'] or p['commit']))
            return 0
        if cmd == 'runtime' and len(rest) == 7:
            opts = dict(zip(rest[1::2], rest[2::2]))
            if not all(opts.get(k) for k in ('--python', '--numpy', '--luajit')):
                print('runtime needs --python ZIP --numpy WHEEL --luajit EXE')
                return 1
            unpack_runtime(rest[0], opts['--python'], opts['--numpy'], opts['--luajit'])
            print('runtime in %s' % rest[0])
            return 0
    except PackError as e:
        print('ERROR %s' % e)
        return 1
    print(__doc__)
    return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
