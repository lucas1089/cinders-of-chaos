#!/usr/bin/env python3
"""Guard for client base patches 0225-0229: raising the cost of a memory dump (O828, docs/CLIENT_HARDENING.md).

0225 anti-debug, 0226 process lock, 0227 the pair key masked at rest, 0228 sprite buffers wiped, 0229 Play Integrity call.
This test reads the patch text and checks that
  * each number has one patch, touching exactly the files listed here,
  * the release-only measures are behind CHAOS_HARDEN_RUNTIME (a development build runs plainly): the CMake option is OFF
    by default, the pair key is refused only for the verdict "debugger" of a release build, the lock runs only in a release,
  * PTRACE_TRACEME is not called (it would freeze the client under its launcher), the Windows API calls of 0225 / 0226 are
    inside _WIN32 branches, the two mitigations that would break the game (Microsoft-signed-only DLLs, no dynamic code)
    are never turned on,
  * no patch carries a key, a key file name of the VPS, or prints the key; the guard signal has no path or name,
  * each hunk has as many leading as trailing context lines (the last hunk of a file may have fewer trailing ones: it is
    anchored at the end of the file),
and applies each patch to a tree rebuilt from its own context with patch -p1 --fuzz=0. With
BASE_TREE=<client source root with 0001-0224 applied> it also runs patch --dry-run of 0225-0229 on a copy of the real tree.
Run: python3 -I client/tools/hardening_patch_test.py (standard library only)."""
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
EXPECT = {
    '0225-anti-debug.patch': ['src/client/CMakeLists.txt', 'src/main.cpp', 'src/client/luafunctions_client.cpp',
                              'src/client/chaospairglue.cpp', 'modules/gamelib/protocollogin.lua', 'src/client/chaosantidebug.h',
                              'src/client/chaosruntimeguard.h', 'src/client/chaosruntimeguard.cpp'],
    '0226-process-lock.patch': ['src/client/CMakeLists.txt', 'src/main.cpp', 'src/client/chaosproclock.h', 'src/client/chaosproclock.cpp'],
    '0227-pair-key-masked.patch': ['src/client/chaospairkey.h'],
    '0228-sprite-buffer-wipe.patch': ['src/client/chaospairglue.h', 'src/client/chaospairglue.cpp', 'src/client/spritemanager.cpp'],
    '0229-android-play-integrity.patch': ['src/framework/core/resourcemanager.h', 'src/framework/core/resourcemanager.cpp',
                                          'src/framework/luafunctions.cpp'],
}
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


def blocks(body):
    return [b for b in re.split(r'(?m)^(?=diff -ru )', body) if b.startswith('diff -ru ')]


def added_of(body, path):
    for b in blocks(body):
        if re.match(r'diff -ru a/%s b/' % re.escape(path), b):
            return '\n'.join(l[1:] for l in b.splitlines() if l.startswith('+') and not l.startswith('+++'))
    return ''


def code_only(text):
    return '\n'.join(l.split('//')[0] for l in text.splitlines())


files = sorted(f for f in os.listdir(PATCHES) if f.endswith('.patch'))
bodies = {}
for name, paths in EXPECT.items():
    num = name[:4]
    check([f for f in files if f.startswith(num + '-')] == [name], 'one patch numbered ' + num)
    text = open(os.path.join(PATCHES, name), encoding='utf-8').read()
    check(text.startswith('# Chaos: ') and 'O828' in text.split('diff -ru', 1)[0], name + ' has its comment header naming O828')
    body = text[text.index('diff -ru '):]
    bodies[name] = body
    touched = re.findall(r'^diff -ru a/(\S+) b/\S+', body, re.M)
    check(touched == paths, '%s touches %r' % (name, touched))

    for blk in blocks(body):
        if '--- /dev/null' in blk:
            hunks = re.split(r'(?m)^(?=@@ )', blk)[1:]
            n = len([l for l in hunks[0].splitlines()[1:] if l.startswith('+')])
            check(len(hunks) == 1 and hunks[0].startswith('@@ -0,0 +1,%d @@' % n), name + ': the new file hunk count is right')
            continue
        hunks = re.split(r'(?m)^(?=@@ )', blk)[1:]
        for i, h in enumerate(hunks):
            kinds = [l[:1] for l in h.splitlines()[1:]]
            lead = 0
            while lead < len(kinds) and kinds[lead] == ' ':
                lead += 1
            trail = 0
            while trail < len(kinds) and kinds[len(kinds) - 1 - trail] == ' ':
                trail += 1
            last = i == len(hunks) - 1
            check(lead == trail or (last and trail < lead), '%s hunk %r: %d leading, %d trailing context lines'
                  % (name, h.splitlines()[0][:30], lead, trail))

    all_added = '\n'.join(l[1:] for l in body.splitlines() if l.startswith('+') and not l.startswith('+++'))
    check(not re.search(r'pair_key|chaos_pair\.key|\.pem|BEGIN [A-Z ]*PRIVATE', all_added), name + ' names no key file and carries no key')
    check(not re.search(r'(printf|g_logger\.\w+)\([^;]*\b(key|kp|fileKey)\b', code_only(all_added), re.I), name + ' prints no key')

b225, b226, b227, b228, b229 = (bodies[n] for n in EXPECT)

# 0225: anti-debug
cm = added_of(b225, 'src/client/CMakeLists.txt')
check(re.search(r'option\(CHAOS_HARDEN_RUNTIME "[^"]*" OFF\)', cm) is not None, 'CHAOS_HARDEN_RUNTIME is OFF by default')
check('-DCHAOS_HARDEN_RUNTIME=1' in cm, 'the option defines CHAOS_HARDEN_RUNTIME')
rg = code_only(added_of(b225, 'src/client/chaosruntimeguard.cpp'))
check('PTRACE_TRACEME' not in rg, 'PTRACE_TRACEME is not called')
check('PTRACE_ATTACH' in rg and 'PR_SET_PTRACER' in rg, 'the self-attach probe is a forked child with PR_SET_PTRACER')
for api in ('IsDebuggerPresent', 'CheckRemoteDebuggerPresent', 'BeingDebugged'):
    i = rg.find(api)
    check(i > 0 and rg.rfind('#if defined(_WIN32)', 0, i) > rg.rfind('#endif', 0, i), api + ' is inside a _WIN32 branch')
check('blocksPairKey(' in rg and 'hardened()' in rg, 'the block asks the build flag')
ad = code_only(added_of(b225, 'src/client/chaosantidebug.h'))
check(re.search(r'blocksPairKey\(Verdict v, bool releaseBuild\) \{ return releaseBuild && v == Verdict::Debugger; \}', ad) is not None,
      'only a debugger in a release build blocks')
check(not re.search(r'#include <(windows|sys/ptrace|unistd)\.h>', ad), 'chaosantidebug.h is pure (no OS header)')
glue = added_of(b225, 'src/client/chaospairglue.cpp')
check(glue.count('chaosruntimeguard::blocksPairKey()') == 2, 'the pair glue refuses both the key request and the key install')
lua = added_of(b225, 'modules/gamelib/protocollogin.lua')
check("tr('A debugger is attached to the game. Close it and start the game again through the launcher.')" in lua,
      'the login says why, through tr (pt-BR in client_chaos_locale)')
check('getChaosRuntimeGuard' in added_of(b225, 'src/client/luafunctions_client.cpp'), 'g_game.getChaosRuntimeGuard is bound')

# 0226: process lock
pl = code_only(added_of(b226, 'src/client/chaosproclock.h'))
check('out.signedonly = true' not in pl and 'out.nodyncode = true' not in pl, 'signed-only DLLs and no dynamic code are never turned on')
check(re.search(r'if \(!release\)\s*return out;', pl) is not None, 'a development build gets an empty plan')
pc = code_only(added_of(b226, 'src/client/chaosproclock.cpp'))
for api in ('SetSecurityInfo', 'AdjustTokenPrivileges', 'SetProcessMitigationPolicy'):
    i = pc.find(api)
    check(i > 0 and pc.rfind('#if defined(_WIN32)', 0, i) > pc.rfind('#endif', 0, i), api + ' is inside a _WIN32 branch')
check('PR_SET_DUMPABLE' in pc and 'RLIMIT_CORE' in pc, 'Linux: not dumpable, no core file')
check('ProcessSignaturePolicy' not in pc and 'ProcessDynamicCodePolicy' not in pc, 'the breaking mitigations are not even called')
check('chaosproclock::apply();' in added_of(b226, 'src/main.cpp'), 'main() runs the lock')

# 0227: key masked at rest
pk = code_only(added_of(b227, 'src/client/chaospairkey.h'))
check('withKey' in pk and 'atRestForTest' in pk and 'KeyScratch' in pk, 'KeyStore::withKey, atRestForTest and KeyScratch are there')
check('m_keyMask' in pk and 'm_shareB' in pk, 'the file key is masked, Kp is kept in two shares')
check('releaseId' in pk, 'the header carries the release id')

# 0228: sprite buffers
sm = added_of(b228, 'src/client/spritemanager.cpp')
check('WipeRecord' in sm and sm.count('chaospairglue::dropCache(enc)') == 2, 'record buffer wiped, address-table chunks dropped twice')
check('cycleEvent' in added_of(b228, 'src/client/chaospairglue.cpp'), 'the idle sweep runs on the dispatcher')

# 0229: Play Integrity
rm = code_only(added_of(b229, 'src/framework/core/resourcemanager.cpp'))
check('androidApkUpdate("integrity_" + op' in rm and 'nonce.size() > 512' in rm, 'the JNI call is the APK updater one with a capped nonce')
check(re.search(r'#if defined\(ANDROID\).*#else.*return "";', rm, re.S) is not None, 'off Android it answers ""')
check('"playIntegrity"' in added_of(b229, 'src/framework/luafunctions.cpp'), 'g_resources.playIntegrity is bound')

# apply all five in order on a tree rebuilt from their own context
patch = testskip.which('patch')
if patch:
    # each patch alone on a tree of its own context (the later ones change files the earlier ones made)
    for name in EXPECT:
        tmp = tempfile.mkdtemp()
        try:
            for blk in blocks(bodies[name]):
                if '--- /dev/null' in blk:
                    continue
                path = re.match(r'diff -ru a/(\S+) b/', blk).group(1)
                out = []
                hunks = re.split(r'(?m)^(?=@@ )', blk)[1:]
                for n, h in enumerate(hunks, 1):
                    lines = h.splitlines()[1:]
                    kinds = ''.join(l[:1] for l in lines)
                    out.append('// filler before hunk %d' % n)
                    out += [l[1:] for l in lines if l[:1] in (' ', '-')]
                    if len(kinds) - len(kinds.rstrip(' ')) >= len(kinds) - len(kinds.lstrip(' ')):
                        out.append('// filler after hunk %d' % n)
                full = os.path.join(tmp, path)
                os.makedirs(os.path.dirname(full), exist_ok=True)
                with open(full, 'w', encoding='utf-8') as fh:
                    fh.write('\n'.join(out) + '\n')
            r = subprocess.run([patch, '-p1', '--fuzz=0', '-i', os.path.join(PATCHES, name)], cwd=tmp, capture_output=True, text=True)
            check(r.returncode == 0, name + ' applies with --fuzz=0 to a tree of its own context: ' + r.stdout + r.stderr)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

base = testskip.given('BASE_TREE', 'the dry run on the real client tree')
if base:
    tmp = tempfile.mkdtemp()
    try:
        work = os.path.join(tmp, 't')
        shutil.copytree(base, work, symlinks=True)
        for name in EXPECT:
            r = subprocess.run(['patch', '-p1', '--fuzz=0', '-i', os.path.join(PATCHES, name)], cwd=work, capture_output=True, text=True)
            check(r.returncode == 0, name + ' on BASE_TREE: ' + r.stdout + r.stderr)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if fails:
    print('%d failed' % fails)
    sys.exit(1)
print('hardening patch tests (0225-0229): ok')
