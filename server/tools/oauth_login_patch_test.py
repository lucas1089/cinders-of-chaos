#!/usr/bin/env python3
"""Guard for engine src-patch 0099: the game login with a website token from the Google / Discord login (O903).

server/README.md "Login with Google or Discord (O903)". This test reads the patch and checks that
  * 0099 is the only server patch of its number and touches src/iologindata.cpp and the new src/chaosoauthlogin.h only,
  * it removes exactly the two checkAccountPassword calls of patch 0014 (character list and game entry) and puts
    checkAccountCredential with the right stage in their place; checkAccountPassword itself is untouched,
  * the new function falls back to checkAccountPassword only for a password without the marker,
  * every hunk has as many context lines before as after (patch would otherwise pin it to a file end),
  * the marker, the table and the column names match the website (website/overlay/plugins/chaos/oauth_lib.php) and the
    SQL file (server/sql/chaos_account_oauth.sql, the same table in website/overlay/plugins/chaos/install.sql),
  * the patch applies with patch -p1 --fuzz=0 to a tree rebuilt from its own context (SRC_TREE=DIR: a dry run on a
    real source tree with 0001-0098 applied),
  * the inserted engine function compiles against small stand-ins of Database / DBResult (g++ and Crypto++ present).
The header's logic: server/tools/chaosoauthlogin_test.cpp (cut from the patch by ci.yml).
Run: python3 -I server/tools/oauth_login_patch_test.py (standard library; the apply step needs patch, the compile g++)."""
import os
import re
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PATCHES = os.path.join(ROOT, 'server', 'src-patches')
NAME = '0099-oauth-login-token.patch'
FILES = ['src/iologindata.cpp', 'src/chaosoauthlogin.h']

STUB = r'''
#include <cstdint>
#include <memory>
#include <string>
#include <utility>
#include <vector>
struct DBResult {
	int n = 0;
	template <typename T> T getNumber(const std::string&) const { return T(1); }
	std::string getString(const std::string&) const { return std::string(64, 'a'); }
	bool next() { return ++n < 2; }
};
using DBResult_ptr = std::shared_ptr<DBResult>;
struct Database {
	std::vector<std::string> log;
	DBResult_ptr storeQuery(const std::string& q) { log.push_back(q); return std::make_shared<DBResult>(); }
	bool executeQuery(const std::string& q) { log.push_back(q); return true; }
};
static bool checkAccountPassword(Database&, uint32_t, const std::string& password, const std::string&)
{
	return password == "hunter2";
}
%s
int main()
{
	Database db;
	bool ok = checkAccountCredential(db, 1, "hunter2", "x", ChaosOAuthLogin::Stage::Login);
	bool bad = checkAccountCredential(db, 1, "chaos-sso1:short", "x", ChaosOAuthLogin::Stage::Login);
	return ok && !bad && db.log.empty() ? 0 : 1;
}
'''


def hunks(text):
    """{file: [(old lines, new lines, header)]} from a unified diff"""
    out, cur, old, new = {}, None, None, None
    for line in text.splitlines():
        if line.startswith('+++ b/'):
            cur = line[6:].split()[0]
            out[cur] = []
            old = new = None
        elif line.startswith('@@'):
            old, new = [], []
            out[cur].append((old, new, line))
        elif old is not None and cur and not line.startswith('--- ') and not line.startswith('diff ') \
                and not line.startswith('new file'):
            if line.startswith('-'):
                old.append(line[1:])
            elif line.startswith('+'):
                new.append(line[1:])
            elif line.startswith(' ') or line == '':
                old.append(line[1:])
                new.append(line[1:])
    return out


def context_sides(text):
    """(lines before the first change, lines after the last change) of every hunk of an existing file"""
    sides, body = [], None
    for line in text.splitlines() + ['@@']:
        if line.startswith('@@') or line.startswith('--- ') or line.startswith('new file'):
            if body:
                kinds = [l[:1] if l else ' ' for l in body]
                if any(k in '+-' for k in kinds) and not all(k == '+' for k in kinds):
                    first = next(i for i, k in enumerate(kinds) if k in '+-')
                    last = max(i for i, k in enumerate(kinds) if k in '+-')
                    sides.append((first, len(kinds) - 1 - last))
            body = [] if line.startswith('@@') else None
        elif body is not None:
            body.append(line)
    return sides


def main():
    failures = []

    def check(cond, label):
        if not cond:
            failures.append(label)
            print('FAIL ' + label)

    mine = [n for n in sorted(os.listdir(PATCHES)) if n.startswith('0099-')]
    check(mine == [NAME], 'one patch 0099: %s' % mine)
    if mine != [NAME]:
        return 1
    text = open(os.path.join(PATCHES, NAME), encoding='utf-8').read()
    files = [l[6:].split()[0] for l in text.splitlines() if l.startswith('+++ b/')]
    check(files == FILES, 'files: %s' % files)
    removed = [l[1:].strip() for l in text.splitlines() if l.startswith('-') and not l.startswith('---')]
    check(len(removed) == 2 and all(l.startswith('if (!checkAccountPassword(db, ') for l in removed),
          'only the two checkAccountPassword calls change: %s' % removed)
    added = [l[1:] for l in text.splitlines() if l.startswith('+') and not l.startswith('+++')]
    check(sum('ChaosOAuthLogin::Stage::Login)) {' in l and l.strip().startswith('if (!checkAccountCredential(') for l in added) == 1,
          'the character list asks the login stage')
    check(sum('ChaosOAuthLogin::Stage::Game)) {' in l and l.strip().startswith('if (!checkAccountCredential(') for l in added) == 1,
          'the game entry asks the game stage')
    check(not any('static bool checkAccountPassword' in l for l in added), 'checkAccountPassword itself stays')
    for before, after in context_sides(text):
        check(before == after, 'symmetric hunk context (%d before, %d after)' % (before, after))

    h = hunks(text)
    cpp = '\n'.join(l for _, new, _ in h.get('src/iologindata.cpp', []) for l in new)
    header = '\n'.join(l for _, new, _ in h.get('src/chaosoauthlogin.h', []) for l in new)
    m = re.search(r'static bool checkAccountCredential\(.*?\n}\n', cpp + '\n', re.S)
    check(m is not None, 'the new function is in the patch')
    func = m.group(0) if m else ''
    check(func.find('if (!ChaosOAuthLogin::isMarked(password)) {\n\t\treturn checkAccountPassword(') > 0,
          'only an unmarked password goes to the password check')
    check(func.count('checkAccountPassword(') == 1, 'a marked password never falls back to the password check')
    check('claimCheckSql' in func and 'getNumber<uint64_t>("claim") == claim' in func, 'the claim is read back')

    # shared names with the website and the SQL
    check('constexpr const char* MARKER = "chaos-sso1:";' in header, 'marker in the header')
    lib = open(os.path.join(ROOT, 'website', 'overlay', 'plugins', 'chaos', 'oauth_lib.php'), encoding='utf-8').read()
    check("'chaos-sso1:'" in lib, 'the website hands out the same marker')
    sql = open(os.path.join(ROOT, 'server', 'sql', 'chaos_account_oauth.sql'), encoding='utf-8').read()
    inst = open(os.path.join(ROOT, 'website', 'overlay', 'plugins', 'chaos', 'install.sql'), encoding='utf-8').read()
    for col in ('`token_hash`', '`expires_at`', '`used_at`', '`game_until`', '`claim`', '`account_id`'):
        check(col in header, 'the header names %s' % col)
        check(col in sql.split('chaos_login_tokens', 1)[-1], 'chaos_account_oauth.sql has %s' % col)
    block = lambda t: t[t.find('CREATE TABLE IF NOT EXISTS `chaos_login_tokens`'):].split(';', 1)[0]
    check(block(sql) != '' and block(sql) == block(inst), 'the same chaos_login_tokens in server/sql and install.sql')

    # apply with --fuzz=0 to a tree rebuilt from the patch's own context
    if testskip.which('patch'):
        with tempfile.TemporaryDirectory() as tmp:
            src_tree = testskip.given('SRC_TREE', 'the run on the real server tree')
            if src_tree:
                r = subprocess.run(['patch', '-p1', '--fuzz=0', '--dry-run', '-d', src_tree],
                                   input=text, capture_output=True, text=True)
                check(r.returncode == 0, 'dry run on SRC_TREE: ' + r.stdout + r.stderr)
            for name, hs in h.items():
                if name == 'src/chaosoauthlogin.h':
                    continue
                path = os.path.join(tmp, name)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                parts = []
                for k, (old, _, _) in enumerate(hs):
                    parts.append('\n'.join(old))
                    parts.append('\n'.join('// filler %d.%d' % (k, j) for j in range(8)))
                with open(path, 'w', encoding='utf-8') as f:
                    f.write('\n'.join(parts) + '\n')
            r = subprocess.run(['patch', '-p1', '--fuzz=0', '-d', tmp], input=text, capture_output=True, text=True)
            check(r.returncode == 0, 'applies to its own context: ' + r.stdout + r.stderr)
            if r.returncode == 0:
                got = open(os.path.join(tmp, 'src', 'chaosoauthlogin.h'), encoding='utf-8').read()
                check(got.rstrip('\n') == header.rstrip('\n'), 'the new header is written whole')

    # the engine function compiles against stand-ins
    gxx = testskip.which('g++')
    if gxx and testskip.have(os.path.exists('/usr/include/cryptopp/sha.h'), 'libcrypto++-dev', 'the compile step') and func:
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, 'chaosoauthlogin.h'), 'w', encoding='utf-8') as f:
                f.write(header + '\n')
            body = func.replace('#include "chaosoauthlogin.h"', '')
            with open(os.path.join(tmp, 'f.cpp'), 'w', encoding='utf-8') as f:
                f.write('#include "chaosoauthlogin.h"\n' + STUB % body)
            r = subprocess.run([gxx, '-std=c++17', '-Wall', '-Wextra', '-Werror', '-I', tmp, os.path.join(tmp, 'f.cpp'),
                                '-lcryptopp', '-o', os.path.join(tmp, 'f')], capture_output=True, text=True)
            check(r.returncode == 0, 'the engine function compiles: ' + r.stderr[-2000:])
            if r.returncode == 0:
                check(subprocess.run([os.path.join(tmp, 'f')]).returncode == 0, 'password and malformed token paths')

    if failures:
        print('oauth_login_patch: %d failure(s)' % len(failures))
        return 1
    print('oauth_login_patch: all checks passed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
