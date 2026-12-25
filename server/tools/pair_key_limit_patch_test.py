#!/usr/bin/env python3
"""Guard for engine src-patch 0110: limits on the sprite pair key answers (O1127, server/README.md "Limit of the key requests").

Reads the patch and checks that it only adds lines, that the limit is asked before the key is read and counts only keys that
went out, that it has a limiter of its own (a failed password never counts here and the other way round), that no account name
reaches the console line the staff alert posts, and that chaos_health.py knows that line. Then the rule itself on the real
limiter of patch 0047 (needs g++ and patch; C++ cut from 0047), and the apply on a tree rebuilt from context with --fuzz=0
(SRC_TREE=DIR: the real source with 0001-0110 applied is searched for the added lines instead).
Run: python3 -I server/tools/pair_key_limit_patch_test.py"""
import os
import re
import subprocess
import sys
import tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, os.path.join(ROOT, 'tools', 'ci')]
import chaos_health  # noqa: E402
import engine_patch_check  # noqa: E402
import pair_key_patch_test as base  # noqa: E402  (hunks: the diff reader)
import testskip  # noqa: E402

PATCH = os.path.join(ROOT, 'server', 'src-patches', '0110-pair-key-limit.patch')
FAILS = []


def check(ok, what):
    if not ok:
        FAILS.append(what)
        print('FAIL', what)


text = open(PATCH, encoding='utf-8').read()
files = base.hunks(text)
check(sorted(files) == ['src/configmanager.cpp', 'src/configmanager.h', 'src/protocollogin.cpp'], 'files: %s' % sorted(files))
removed = [ln for ln in text.splitlines() if ln.startswith('-') and not ln.startswith('--- ')]
check(not removed, 'the patch only adds lines: %s' % removed)
added = '\n'.join(ln[1:] for ln in text.splitlines() if ln.startswith('+') and not ln.startswith('+++'))
defaults = dict(re.findall(r'getGlobalNumber\(L, "(pairKey\w+)", (\d+)\)', added))
check(defaults == {'pairKeyMaxPerAccount': '20', 'pairKeyMaxPerIp': '100', 'pairKeyWindow': '3600', 'pairKeyBlock': '3600'}, 'defaults: %s' % defaults)
login = '\n'.join(ln for _, new in files['src/protocollogin.cpp'] for ln in new)
check(0 < login.find('pairKeyLimiter().blockedFor(') < login.find('uint8_t status = ChaosPairKey::Refused;') < login.find('pairKeyLimiter().record('),
      'asked before the key is read, counted after it went out')
check('LoginLimit::global()' not in added and 'static LoginLimit::Limiter limiter;' in added, 'a limiter of its own')
console = re.findall(r'std::cout << (.*?);', added)
check(len(console) == 1 and 'accountName' not in console[0] and 'Ip' not in console[0], 'the console line names nobody: %s' % console)
check(chaos_health.ERROR_RE.search('[Pair key limit] account blocked: too many sprite key requests') is not None, 'chaos_health.py posts the line')

tree = testskip.given('SRC_TREE', 'the search in the real source tree')
if tree:
    # the added lines only: a later patch (0112) may change the lines around them
    for name, blocks in engine_patch_check.added_blocks(text).items():
        with open(os.path.join(tree, name), encoding='latin-1') as f:
            src = f.read()
        check(all(b in src for b in blocks), '%s: the added lines are in the real tree' % name)
elif testskip.which('patch', part='the apply'):
    with tempfile.TemporaryDirectory() as tmp:
        for name, hs in files.items():
            os.makedirs(os.path.join(tmp, os.path.dirname(name)), exist_ok=True)
            with open(os.path.join(tmp, name), 'w', encoding='utf-8') as f:
                f.write('\n'.join('\n'.join(old) + '\n' + '\n' * 200 for old, _ in hs))
        r = subprocess.run(['patch', '-p1', '--fuzz=0', '-d', tmp, '-i', PATCH], capture_output=True, text=True)
        check(r.returncode == 0, 'applies on its own context: ' + r.stdout + r.stderr)

CPP = r'''
#include "loginlimit.h"
#include <cstdio>
int main() {
	LoginLimit::Limiter l; LoginLimit::Settings s; s.maxPerAccount = 20; s.maxPerIp = 100; s.windowSec = 3600; s.blockSec = 3600;
	int bad = 0; auto want = [&](bool ok, const char* w) { if (!ok) { ++bad; std::printf("FAIL %s\n", w); } };
	for (int i = 0; i < 19; ++i) { want(l.blockedFor(1, "Ana", 1000 + i, s) == 0 && l.record(1, "Ana", false, 1000 + i, s).empty(), "19 starts in a row"); }
	want(l.blockedFor(1, "ana", 1020, s) == 0 && l.record(1, "ana", false, 1020, s) == "account", "the 20th still gets the key and starts the block");
	want(l.blockedFor(9, "ANA", 1021, s) > 3500, "blocked from every address");
	want(l.blockedFor(1, "Bia", 1021, s) == 0, "another account at the same address plays on");
	want(l.blockedFor(1, "ana", 1020 + 3601, s) == 0, "free after an hour");
	for (int i = 0; i < 79; ++i) { l.record(1, "p" + std::to_string(i), false, 1022, s); }
	want(l.record(1, "p80", false, 1022, s) == "ip" && l.blockedFor(1, "new", 1023, s) > 0 && l.blockedFor(2, "new", 1023, s) == 0, "the address after 100");
	s.maxPerAccount = 0; s.maxPerIp = 0; want(l.blockedFor(1, "ana", 1024, s) == 0, "0 turns the limits off");
	return bad != 0;
}
'''
if testskip.which('g++', part='the rule on the real limiter'):
    with open(os.path.join(ROOT, 'server', 'src-patches', '0047-login-failure-limit.patch'), encoding='utf-8') as f:
        lines = f.read().split('+++ b/src/loginlimit.h', 1)[1].split('\n--- a/', 1)[0].splitlines()
    with tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(tmp, 'loginlimit.h'), 'w') as f:
            f.write('\n'.join(ln[1:] for ln in lines if ln.startswith('+')) + '\n')
        with open(os.path.join(tmp, 't.cpp'), 'w') as f:
            f.write(CPP)
        r = subprocess.run(['g++', '-std=c++17', '-Wall', '-Wextra', '-o', os.path.join(tmp, 't'), os.path.join(tmp, 't.cpp')], capture_output=True, text=True)
        check(r.returncode == 0, 'compiles: ' + r.stderr)
        if r.returncode == 0:
            r = subprocess.run([os.path.join(tmp, 't')], capture_output=True, text=True)
            check(r.returncode == 0, r.stdout)

print('pair_key_limit_patch_test: %d failures' % len(FAILS))
sys.exit(1 if FAILS else 0)
