#!/usr/bin/env python3
"""Guard for engine src-patch 0104: bypass LoginPrefetch::serve inside an active SQL transaction.

While prefetchTxn.active is true, ChaosPrefetch::statementDone defers advancing writeClock until COMMIT/ROLLBACK.
Without !prefetchTxn.active in Database::storeQuery, a login script SELECT inside START TRANSACTION could read stale
pre-transaction cached rows instead of its own uncommitted writes.

Run: python3 -I server/tools/login_prefetch_txn_patch_test.py
"""
import os
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHES = os.path.join(HERE, '..', 'src-patches')
NAME = '0104-login-prefetch-txn-bypass.patch'
BASE = '0031-login-reads-prefetch.patch'
OLD_LINE = 'if (LoginPrefetch::inLogin() && this == &Database::getInstance()) {'
NEW_LINE = 'if (LoginPrefetch::inLogin() && this == &Database::getInstance() && !prefetchTxn.active) {'


def fail(msg):
    print('FAIL:', msg, file=sys.stderr)
    return 1


def main():
    matches = sorted(f for f in os.listdir(PATCHES) if f.startswith('0104-'))
    if matches != [NAME]:
        return fail('expected only %s for number 0104, got %s' % (NAME, matches))

    with open(os.path.join(PATCHES, NAME), encoding='utf-8') as f:
        patch_text = f.read()

    targets = [line[6:].split()[0] for line in patch_text.splitlines() if line.startswith('+++ b/')]
    if targets != ['src/database.cpp']:
        return fail('expected target [src/database.cpp], got %s' % targets)

    removed = [line[1:].strip() for line in patch_text.splitlines() if line.startswith('-') and not line.startswith('--- ')]
    added = [line[1:].strip() for line in patch_text.splitlines() if line.startswith('+') and not line.startswith('+++ ')]
    if removed != [OLD_LINE]:
        return fail('unexpected removed lines: %s' % removed)
    if added != [NEW_LINE]:
        return fail('unexpected added lines: %s' % added)

    # Rebuild the database.cpp hunk context from 0031 and apply 0104 with --fuzz=0
    with open(os.path.join(PATCHES, BASE), encoding='utf-8') as f:
        base_text = f.read()
    if OLD_LINE not in base_text:
        return fail('0031 does not contain expected prefetch guard line')

    if testskip.which('patch'):
        with tempfile.TemporaryDirectory() as td:
            src_dir = os.path.join(td, 'src')
            os.makedirs(src_dir)
            lines = [''] * 145
            lines.append('{')
            lines.append('\t// Chaos (patch 0031): a login script\'s SELECT, answered from the rows the login worker read (same text, no write')
            lines.append('\t// to its tables since)')
            lines.append('\t' + OLD_LINE)
            lines.append('\t\tDBResult_ptr prefetched;')
            lines.append('\t\tif (LoginPrefetch::serve(query, prefetched)) {')
            lines.append('\t\t\treturn prefetched;')
            lines.append('\t\t}')
            lines.append('\t}')
            with open(os.path.join(src_dir, 'database.cpp'), 'w', encoding='utf-8') as f:
                f.write('\n'.join(lines) + '\n')
            with open(os.path.join(PATCHES, NAME), 'rb') as pf:
                r = subprocess.run(['patch', '-p1', '--fuzz=0'], cwd=td, stdin=pf, capture_output=True)
            if r.returncode != 0:
                return fail('patch -p1 --fuzz=0 failed: %s %s' % (r.stdout.decode(), r.stderr.decode()))
            with open(os.path.join(src_dir, 'database.cpp'), encoding='utf-8') as f:
                out = f.read()
            if NEW_LINE not in out or OLD_LINE in out:
                return fail('patched output missing !prefetchTxn.active guard')

    print('login_prefetch_txn_patch_test: ok')
    return 0


if __name__ == '__main__':
    sys.exit(main())
