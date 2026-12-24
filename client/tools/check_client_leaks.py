#!/usr/bin/env python3
"""Leak check of a client folder before it goes to players (O1126, docs/SEGURANCA.md).

  python3 -I client/tools/check_client_leaks.py DIR [--secret-env NAME]... [--encrypted-pair]

DIR is the client tree or the packed client folder. Fails (exit 1) when a file holds
  * the value of a secret named by --secret-env (as text, in upper case, or, for 64 hex digits, as its 32 raw bytes); an
    empty variable is a note, not a failure;
  * a private key block, a GitHub token or a database password line;
  * a name that never belongs to a client: .env, .pem, .key, .hex, .sql, config.lua (but the client's modules/corelib/config.lua), .git, a debug database (.pdb);
  * with --encrypted-pair: a loose .dat or .spr of data/things/ that is not a pair file (encrypt_pair.py).
Prints the file and the kind of the finding, never the value.
"""
import argparse
import mmap
import os
import re
import sys

BAD_NAME = re.compile(r'(^|/)(\.env[^/]*|[^/]*\.(pem|key|hex|sql|pdb|kdbx|keystore|jks)|config\.lua|\.git|id_rsa|id_ed25519)(/|$)', re.I)
PATTERNS = (
    ('a private key block', re.compile(rb'-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----\s+[A-Za-z0-9+/=]{16}')),
    ('a GitHub token', re.compile(rb'(?:github_pat_[A-Za-z0-9_]{50}|gh[pousr]_[A-Za-z0-9]{36})')),
    ('a database password', re.compile(rb'mysqlPass\s*=\s*"[^"\r\n]+"')),
)
OWN = {'modules/corelib/config.lua'}   # the base client's own file, not a server's config.lua
NOT_CLIENT = 'something that is not of the client'
PLAIN = 'plain sprites'


def needles(names, env):
    """[(name, bytes)] to look for; an empty variable gives none"""
    out = []
    for name in names:
        v = (env.get(name) or '').strip()
        if not v:
            continue
        for part in re.split(r'[\s,;]+', v):   # a key list (rotation) is several secrets
            if len(part) < 12:
                raise ValueError('%s is too short to look for' % name)
            forms = {part.encode(), part.lower().encode(), part.upper().encode()}
            if re.fullmatch(r'[0-9a-fA-F]{64}', part):
                forms.add(bytes.fromhex(part))
            out += [(name, f) for f in sorted(forms)]
    return out


def scan(root, wanted, encrypted_pair=False):
    """([(file, finding)], number of files)"""
    found, files = set(), 0
    for base, _, names in os.walk(root):
        for n in names:
            p = os.path.join(base, n)
            rel = os.path.relpath(p, root).replace(os.sep, '/')
            files += 1
            if BAD_NAME.search(rel) and rel not in OWN:
                found.add((rel, NOT_CLIENT))
            if os.path.islink(p) or os.path.getsize(p) == 0:
                continue
            with open(p, 'rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m:
                found |= {(rel, 'the secret ' + name) for name, needle in wanted if m.find(needle) >= 0}
                # sprites and packs hold no text: only the secrets are looked for there
                if not rel.lower().endswith(('.dat', '.spr', '.pack')):
                    found |= {(rel, kind) for kind, rx in PATTERNS if rx.search(m)}
                if encrypted_pair and '/things/' in '/' + rel and rel.lower().endswith(('.dat', '.spr')) and m[:4] != b'CHPR':
                    found.add((rel, PLAIN))
    return sorted(found), files


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('dir')
    ap.add_argument('--secret-env', dest='env_names', action='append', default=[], metavar='NAME')
    ap.add_argument('--encrypted-pair', action='store_true')
    a = ap.parse_args(argv)
    if not os.path.isdir(a.dir):
        ap.error('no folder ' + a.dir)
    # the names printed below come from the command line, never from the values looked for
    empty = [name for name in a.env_names if not (os.environ.get(name) or '').strip()]
    for name in empty:
        print('note: %s is empty here, not looked for' % name)
    found, files = scan(a.dir, needles(a.env_names, os.environ), a.encrypted_pair)
    for rel, kind in found:
        print('::error::leak check: %s holds %s' % (rel, kind))
    print('leak check: %d files, %d values looked for, %d findings' % (files, len(a.env_names) - len(empty), len(found)))
    return 1 if found or not files else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
