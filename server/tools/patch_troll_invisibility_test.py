#!/usr/bin/env python3
"""Test of patch_troll_invisibility.py (O1291) on a small data folder. usage: python3 -I patch_troll_invisibility_test.py"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, 'patch_troll_invisibility.py')

# the shape of the base file, with our own numbers where they do not matter; a second defence and an immunity that must stay
TROLL = b'''<?xml version="1.0" encoding="UTF-8"?>\r
<monster name="Troll Legionnaire" nameDescription="a troll legionnaire" experience="1" speed="1">\r
\t<health now="1" max="1" />\r
\t<defenses armor="1" defense="1">\r
\t\t<!-- <defense name="invisible" interval="2000" chance="18" duration="20000" /> -->\r
\t\t<defense name="invisible" interval="2000" chance="18" duration="20000">\r
\t\t\t<attribute key="areaEffect" value="blueshimmer" />\r
\t\t</defense>\r
\t\t<defense name="speed" interval="2000" chance="18" speedchange="1" duration="20000" />\r
\t</defenses>\r
\t<immunities>\r
\t\t<immunity invisible="1" />\r
\t</immunities>\r
</monster>\r
'''
OTHER = TROLL.replace(b'Troll Legionnaire', b'Another Monster')
OLD_TAG = b'\t\t<defense name="invisible" interval="2000" chance="18" duration="20000">'
NEW_TAG = OLD_TAG.replace(b'"20000"', b'"4000"')

failed = []


def check(ok, what):
    if not ok:
        failed.append(what)
        print('FAIL', what)


def put(root, rel, data):
    p = os.path.join(root, 'monster', rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'wb') as f:
        f.write(data)
    return p


def get(path):
    with open(path, 'rb') as f:
        return f.read()


def run(root, *options):
    r = subprocess.run([sys.executable, '-I', TOOL, root] + list(options), capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


root = tempfile.mkdtemp()
try:
    troll = put(root, 'monsters/troll_legionnaire.xml', TROLL)
    other = put(root, 'monsters/another.xml', OTHER)
    want = TROLL.replace(OLD_TAG, NEW_TAG)
    check(want != TROLL and want.count(b'"4000"') == 1, 'the expected file differs in one value')

    for option, code in (('--dry-run', 0), ('--check', 1)):
        rc, out = run(root, option)
        check(rc == code and get(troll) == TROLL, '%s writes nothing: %d %s' % (option, rc, out))

    rc, out = run(root)
    check(rc == 0 and 'changed monster/monsters/troll_legionnaire.xml' in out, 'first run: %d %s' % (rc, out))
    check(get(troll) == want, 'only the duration of the invisibility changed, line ends kept')
    check(get(other) == OTHER, 'no other monster changed')

    rc, out = run(root)
    check(rc == 0 and 'already 4000' in out and get(troll) == want, 'second run changes nothing: %d %s' % (rc, out))
    check(run(root, '--check')[0] == 0, '--check is clean after a run')

    for what, data in (('another duration', TROLL.replace(OLD_TAG, OLD_TAG.replace(b'"20000"', b'"10000"'))),
                       ('another chance', TROLL.replace(OLD_TAG, OLD_TAG.replace(b'"18"', b'"19"'))),
                       ('no invisibility', TROLL.replace(b'name="invisible" ', b'name="healing" ')),
                       ('two tags', TROLL.replace(OLD_TAG, OLD_TAG[:-1] + b' />\r\n' + OLD_TAG))):
        put(root, 'monsters/troll_legionnaire.xml', data)
        rc, out = run(root)
        check(rc == 1 and 'ERROR troll invisibility' in out and get(troll) == data, '%s: %d %s' % (what, rc, out))

    os.remove(troll)
    rc, out = run(root)
    check(rc == 1 and 'no XML file of the monster' in out, 'no file of the monster: %d %s' % (rc, out))
    check(get(other) == OTHER, 'no other monster changed after the errors')
finally:
    shutil.rmtree(root, ignore_errors=True)

if failed:
    sys.exit(1)
print('patch_troll_invisibility_test: ok')
