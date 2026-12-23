#!/usr/bin/env python3
"""Guard for client base patch 0240: the sprite pair volumes beside the client pack, mounted from disk (O901,
client/BASE.md "0240" and "Client packs").

Checks on the patch text:
  * it is the only patch numbered 0240 and touches exactly src/framework/core/resourcemanager.cpp, resourcemanager.h and
    the new src/framework/util/chaosthings.h,
  * it only adds lines, every hunk with the same context before and after (at least 2 lines) and right line counts,
  * the call sits right after the pack's mount log line, the volumes are mounted from disk behind the pack
    (PHYSFS_mount with append 1, never PHYSFS_mountMemory) after the size check, and Android and the browser build skip
    it,
  * the header and client/tools/pack_client.py agree on the list name, its first line, the volume names and the 2 GiB
    limit,
then applies the patch with patch -p1 --fuzz=0 to a tree rebuilt from its own context. With BASE_TREE=<client source
root with 0001-0239 applied> it also dry-runs the patch there.
Run: python3 -I client/tools/things_volumes_patch_test.py (standard library and the pack tool)."""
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
NAME = '0240-things-volumes-from-disk.patch'
sys.path.insert(0, HERE)
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


files = sorted(f for f in os.listdir(PATCHES) if f.endswith('.patch'))
check([f for f in files if f.startswith('0240-')] == [NAME], 'one patch numbered 0240')
check(files[-1] == NAME or files[-1] > NAME, 'appended after the earlier patches')
text = open(os.path.join(PATCHES, NAME), encoding='utf-8').read()
touched = re.findall(r'^\+\+\+ b/(\S+)', text, re.M)
check(touched == ['src/framework/core/resourcemanager.cpp', 'src/framework/core/resourcemanager.h',
                  'src/framework/util/chaosthings.h'], 'files: %r' % touched)
check('--- /dev/null\n+++ b/src/framework/util/chaosthings.h' in text, 'chaosthings.h is a new file')
removed = [l for l in text.splitlines() if l.startswith('-') and not l.startswith('---')]
check(removed == [], 'only additions: %r' % removed[:3])

# per file sections
sections = {}
for part in re.split(r'(?m)^(?=--- )', text)[1:]:
    m = re.search(r'^\+\+\+ b/(\S+)', part, re.M)
    sections[m.group(1)] = part
cpp = sections.get('src/framework/core/resourcemanager.cpp', '')
added = '\n'.join(l[1:] for l in cpp.splitlines() if l.startswith('+') and not l.startswith('+++'))
check('#include <framework/util/chaosthings.h>' in added, 'the header is included')
check('if (!mountThingsVolumes(dir))\n                return false;' in added, 'the pack mount calls mountThingsVolumes')
i_log = cpp.find('static_cast<unsigned>(timer.elapsed_millis())));')
i_call = cpp.find('+            if (!mountThingsVolumes(dir))')
check(0 <= i_log < i_call, 'the volumes are mounted right after the pack is mounted')
check('PHYSFS_mount(pathStr.c_str(), "/", 1)' in added, 'volumes mounted from disk at / behind the pack (append)')
check('PHYSFS_mountMemory' not in added, 'never from memory')
i_size = added.find('chaosthings::sizeMatches(v, regular, actual)')
i_mount = added.find('PHYSFS_mount(pathStr.c_str()')
check(0 <= i_size < i_mount, 'the size is checked before the mount')
check('#if defined(ANDROID) || defined(__EMSCRIPTEN__)\n    (void)dir;\n    return true;' in added,
      'Android and the browser build skip it')
check('if (!PHYSFS_exists(chaosthings::kListName))\n        return true;' in added, 'a pack without the list mounts nothing more')
check(added.count('g_logger.fatal(') == 3, 'a bad list, a bad volume and a failed mount are fatal')
h = sections.get('src/framework/core/resourcemanager.h', '')
check('+    bool mountThingsVolumes(const std::filesystem::path& dir);' in h, 'declared in the header')

for name, part in sections.items():
    if name.endswith('chaosthings.h'):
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

# the header and the pack tool agree
header = '\n'.join(l[1:] for l in sections.get('src/framework/util/chaosthings.h', '').splitlines()
                   if l.startswith('+') and not l.startswith('+++'))
import pack_client as P  # noqa: E402
check('constexpr const char* kListName = "%s";' % P.THINGS_LIST in header, 'list name')
check('constexpr const char* kHeader = "%s";' % P.THINGS_HEADER in header, 'list header')
check('constexpr size_t kMaxVolumes = %d;' % P.MAX_VOLUMES in header, 'volume count')
check('constexpr uint64_t kMaxVolumeSize = uint64_t(1) << 31;' in header and P.VOLUME_HARD_MAX == (1 << 31) - 1,
      'the 2 GiB limit')
check('std::string n = "chaos_things_";' in header and P.volume_name(7) == 'chaos_things_07.pack', 'volume names')

patch = testskip.which('patch')
if patch:
    tmp = tempfile.mkdtemp()
    try:
        for name, part in sections.items():
            if name.endswith('chaosthings.h'):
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
            check('bool ResourceManager::mountThingsVolumes(' in body, 'applied')
            check(os.path.isfile(os.path.join(tmp, 'src', 'framework', 'util', 'chaosthings.h')), 'header written')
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
print('things volumes patch tests: ok')
