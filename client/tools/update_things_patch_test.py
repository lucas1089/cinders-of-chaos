#!/usr/bin/env python3
"""Guard for client base patch 0245: the sprite pair files of an in-game update kept on disk, mounted from disk (O901
follow-up, client/BASE.md "0245" and "Client packs").

Checks on the patch text:
  * it is the only patch numbered 0245 and touches exactly src/framework/core/resourcemanager.cpp, resourcemanager.h and
    the new src/framework/util/chaosthingsupdate.h,
  * it only adds lines, every hunk with the same context before and after (at least 2 lines) and right line counts,
  * mountUpdateOverlay hands the data/things/ files to mountUpdateThings before the memory ZIP is sized, every failure of
    the memory part after it unmounts the disk ZIP again, unmountUpdateOverlay unmounts both,
  * mountUpdateThings decrypts with the update key into the writer (never PHYSFS_mountMemory), checks each blob's GCM tag
    before the member ends, mounts the ZIP from disk in front (PHYSFS_mount with append 0) only after the ZIP and its list
    are written or found valid, deletes the ZIP on a failure, and Android and the browser build skip it,
  * the ZIP and list names sit beside the update tree (chaos_update/files_things.pack / .txt), which the cleanup sweep
    of client_chaos_updater removes with the rest of chaos_update/,
then applies the patch with patch -p1 --fuzz=0 to a tree rebuilt from its own context. With BASE_TREE=<client source
root with 0001-0244 applied> it also dry-runs the patch there.
Run: python3 -I client/tools/update_things_patch_test.py (standard library)."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHES = os.path.join(HERE, '..', 'base-patches')
UPDATER = os.path.join(HERE, '..', 'overlay', 'modules', 'client_chaos_updater')
NAME = '0245-update-things-on-disk.patch'
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


files = sorted(f for f in os.listdir(PATCHES) if f.endswith('.patch'))
check([f for f in files if f.startswith('0245-')] == [NAME], 'one patch numbered 0245')
check(NAME in files and files.index(NAME) == len([f for f in files if f < NAME]), 'appended after the earlier patches')
text = open(os.path.join(PATCHES, NAME), encoding='utf-8').read()
touched = re.findall(r'^\+\+\+ b/(\S+)', text, re.M)
check(touched == ['src/framework/core/resourcemanager.cpp', 'src/framework/core/resourcemanager.h',
                  'src/framework/util/chaosthingsupdate.h'], 'files: %r' % touched)
check('--- /dev/null\n+++ b/src/framework/util/chaosthingsupdate.h' in text, 'chaosthingsupdate.h is a new file')
removed = [l for l in text.splitlines() if l.startswith('-') and not l.startswith('---')]
check(removed == [], 'only additions: %r' % removed[:3])

sections = {}
for part in re.split(r'(?m)^(?=--- )', text)[1:]:
    m = re.search(r'^\+\+\+ b/(\S+)', part, re.M)
    sections[m.group(1)] = part
cpp = sections.get('src/framework/core/resourcemanager.cpp', '')


def new_text(part):
    return '\n'.join(l[1:] for l in part.splitlines() if l[:1] in (' ', '+') and not l.startswith('+++'))


added = '\n'.join(l[1:] for l in cpp.splitlines() if l.startswith('+') and not l.startswith('+++'))
after = new_text(cpp)
check('#include <framework/util/chaosthingsupdate.h>' in added, 'the header is included')
i_sort = after.find('std::sort(items.begin(), items.end()')
i_call = after.find('if (!mountUpdateThings(root, things))')
i_sizes = after.find('std::vector<std::pair<std::string, uint64_t>> sizes;')
check(0 <= i_sort < i_call < i_sizes, 'the pair files leave the memory ZIP before it is sized')
check('return !chaosthingsupdate::onDisk(i.name);' in added and 'std::stable_partition(' in added,
      'split by chaosthingsupdate::onDisk, the sorted order kept')
check(len(re.findall(r'\n +unmountUpdateThings\(\);\n +return false;', after)) == 3,
      'the three failures of the memory part unmount the disk ZIP')
check('const bool things = unmountUpdateThings(); // base patch 0245' in added, 'unmountUpdateOverlay unmounts the disk ZIP')

fn = added[added.find('bool ResourceManager::mountUpdateThings('):added.find('bool ResourceManager::unmountUpdateThings()')]
check(fn != '', 'mountUpdateThings is defined')
check('#if defined(ANDROID) || defined(__EMSCRIPTEN__)\n    (void)root;\n    (void)files;\n    return false;' in fn,
      'Android and the browser build skip it')
check('PHYSFS_mountMemory' not in fn, 'never from memory')
check('PHYSFS_mount(zipStr.c_str(), "/", 0)' in fn, 'mounted from disk at / in front (prepend)')
check('d.begin(m_updateKey, header, h)' in fn, 'decrypted with the update key')
i_finish = fn.find('d.finish(tag) && zip.endEntry()')
check(i_finish > 0, 'the GCM tag is checked before the member ends')
i_rename = fn.find('std::filesystem::rename(partPath, zipPath, ec);')
i_list = fn.find('lf.write(list.data()')
i_mount = fn.find('PHYSFS_mount(zipStr.c_str()')
check(0 < i_finish < i_rename < i_list < i_mount, 'written to .part, renamed, list written, then mounted')
check('chaosthingsupdate::cacheValid(have, wanted, zipRegular, zipActual)' in fn, 'a valid ZIP of the same blobs is kept')
check(fn.count('std::filesystem::remove(zipPath, ec);') >= 3, 'a failure or an update without pair files deletes the ZIP')
check('std::fill(buffer.begin(), buffer.end(), 0);' in fn, 'the plaintext buffer is wiped')
h = sections.get('src/framework/core/resourcemanager.h', '')
check('+    bool mountUpdateThings(const std::filesystem::path& root,' in h and '+    bool unmountUpdateThings();' in h,
      'declared in the header')
check('+    std::string m_updateThingsZip;' in h, 'the mounted path is kept for the unmount')

header = '\n'.join(l[1:] for l in sections.get('src/framework/util/chaosthingsupdate.h', '').splitlines()
                   if l.startswith('+') and not l.startswith('+++'))
check('constexpr const char* kPrefix = "data/things/";' in header, 'the pair files are data/things/')
check('constexpr const char* kZipSuffix = "_things.pack";' in header and
      'constexpr const char* kListSuffix = "_things.txt";' in header, 'names beside the tree')
core = open(os.path.join(UPDATER, 'updater_core.lua'), encoding='utf-8').read()
check("M.TREE = 'chaos_update/files'" in core, 'the update tree is chaos_update/files (so the ZIP is chaos_update/files_things.pack)')
clean = open(os.path.join(UPDATER, 'cleanup_core.lua'), encoding='utf-8').read()
check("M.TREE_NAME = 'chaos_update'" in clean, 'the cleanup sweep removes chaos_update/ as one name')

for name, part in sections.items():
    if name.endswith('chaosthingsupdate.h'):
        continue
    for hunk in re.split(r'(?m)^(?=@@ )', part)[1:]:
        head = re.match(r'@@ -\d+,(\d+) \+\d+,(\d+) @@', hunk)
        lines = [l for l in hunk.splitlines()[1:] if l[:1] in (' ', '+', '-')]
        kinds = [l[:1] for l in lines]
        lead = 0
        while lead < len(kinds) and kinds[lead] == ' ':
            lead += 1
        trail = 0
        while trail < len(kinds) and kinds[len(kinds) - 1 - trail] == ' ':
            trail += 1
        check(lead == trail and lead >= 2, '%s hunk %r: %d leading and %d trailing context lines' %
              (name, hunk.splitlines()[0], lead, trail))
        old = sum(1 for k in kinds if k in (' ', '-'))
        new = sum(1 for k in kinds if k in (' ', '+'))
        check(head and (old, new) == (int(head.group(1)), int(head.group(2))), '%s hunk line counts' % name)
hh = re.search(r'@@ -0,0 \+1,(\d+) @@', sections.get('src/framework/util/chaosthingsupdate.h', ''))
check(hh and int(hh.group(1)) == len(header.split('\n')), 'new header line count')

patch = testskip.which('patch')
if patch:
    tmp = tempfile.mkdtemp()
    try:
        for name, part in sections.items():
            if name.endswith('chaosthingsupdate.h'):
                continue
            out = []
            for n, hunk in enumerate(re.split(r'(?m)^(?=@@ )', part)[1:], 1):
                out.append('// filler before hunk %d' % n)
                out += [l[1:] for l in hunk.splitlines()[1:] if l[:1] in (' ', '-')]
                out.append('// filler after hunk %d' % n)
            path = os.path.join(tmp, *name.split('/'))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'w', encoding='utf-8') as fh:
                fh.write('\n'.join(out) + '\n')
        r = subprocess.run([patch, '-p1', '--fuzz=0', '-i', os.path.join(PATCHES, NAME)], cwd=tmp,
                           capture_output=True, text=True)
        check(r.returncode == 0, 'patch -p1 --fuzz=0 applies to a tree of its own context: ' + r.stdout + r.stderr)
        if r.returncode == 0:
            body = open(os.path.join(tmp, 'src', 'framework', 'core', 'resourcemanager.cpp'), encoding='utf-8').read()
            check('bool ResourceManager::mountUpdateThings(' in body, 'applied')
            check(os.path.isfile(os.path.join(tmp, 'src', 'framework', 'util', 'chaosthingsupdate.h')), 'header written')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
base = testskip.given('BASE_TREE', 'the dry run on the real client tree')
if base:
    r = subprocess.run(['patch', '-p1', '--fuzz=0', '--dry-run', '-i', os.path.join(PATCHES, NAME)], cwd=base,
                       capture_output=True, text=True)
    check(r.returncode == 0, 'patch --dry-run on BASE_TREE: ' + r.stdout + r.stderr)

if fails:
    print('%d failed' % fails)
    sys.exit(1)
print('update things patch tests: ok')
