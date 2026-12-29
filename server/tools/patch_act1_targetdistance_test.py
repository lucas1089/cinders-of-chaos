#!/usr/bin/env python3
"""Test of patch_act1_targetdistance.py (O1302) on a small data folder. usage: python3 -I patch_act1_targetdistance_test.py"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, 'patch_act1_targetdistance.py')
# O1291 edits the Troll Legionnaire too
INVISIBILITY = os.path.join(HERE, 'patch_troll_invisibility.py')


def monster(name):
    # the shape of a base file; the numbers do not matter
    return ('<?xml version="1.0" encoding="UTF-8"?>\r\n<monster name="%s" experience="1" speed="1">\r\n\t<flags>\r\n'
            '\t\t<!-- <flag targetdistance="4" /> -->\r\n\t\t<flag targetdistance="4" />\r\n\t\t<flag staticattack="4" />\r\n'
            '\t</flags>\r\n</monster>\r\n' % name).encode()


TROLL, CHITTER, OTHER = monster('Troll Legionnaire'), monster('Chitterkin'), monster('Another Monster')
OLD_FLAG, NEW_FLAG = b'\t\t<flag targetdistance="4" />', b'\t\t<flag targetdistance="2" />'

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


def run(root, *options, tool=TOOL):
    r = subprocess.run([sys.executable, '-I', tool, root] + list(options), capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


root = tempfile.mkdtemp()
try:
    troll = put(root, 'monsters/troll_legionnaire.xml', TROLL)
    chitter = put(root, 'monsters/merlkin.xml', CHITTER)
    other = put(root, 'monsters/another.xml', OTHER)

    for option, code in (('--dry-run', 0), ('--check', 1)):
        rc, out = run(root, option)
        check(rc == code and get(troll) == TROLL and get(chitter) == CHITTER, '%s writes nothing: %d %s' % (option, rc, out))

    rc, out = run(root)
    check(rc == 0 and out.count('changed ') == 2, 'first run: %d %s' % (rc, out))
    for path, before in ((troll, TROLL), (chitter, CHITTER)):
        check(get(path) == before.replace(OLD_FLAG, NEW_FLAG), 'only the flag changed: ' + path)
    check(get(other) == OTHER, 'no other monster changed')

    rc, out = run(root)
    check(rc == 0 and 'already 2' in out and get(troll) == TROLL.replace(OLD_FLAG, NEW_FLAG), 'second run: %d %s' % (rc, out))
    check(run(root, '--check')[0] == 0, '--check is clean after a run')

    # one unexpected file stops the step before the other file is written
    for what, data in (('another value', CHITTER.replace(OLD_FLAG, b'\t\t<flag targetdistance="1" />')),
                       ('no flag', CHITTER.replace(OLD_FLAG, b'')),
                       ('two flags', CHITTER.replace(OLD_FLAG, OLD_FLAG + b'\r\n' + OLD_FLAG))):
        put(root, 'monsters/troll_legionnaire.xml', TROLL)
        put(root, 'monsters/merlkin.xml', data)
        rc, out = run(root)
        check(rc == 1 and 'ERROR act1' in out and get(chitter) == data and get(troll) == TROLL, '%s: %d %s' % (what, rc, out))

    # with step trollinvisibility on the same file, in either order, and installed again
    old_tag = b'<defense name="invisible" interval="2000" chance="18" duration="20000" />'
    both = TROLL.replace(b'</monster>', b'\t<defenses>\r\n\t\t' + old_tag + b'\r\n\t</defenses>\r\n</monster>')
    done = both.replace(OLD_FLAG, NEW_FLAG).replace(b'"20000"', b'"4000"')
    for order in ((INVISIBILITY, TOOL), (TOOL, INVISIBILITY)):
        put(root, 'monsters/troll_legionnaire.xml', both)
        put(root, 'monsters/merlkin.xml', CHITTER)
        for tool in order + order:
            rc, out = run(root, tool=tool)
            check(rc == 0, 'both steps: %d %s' % (rc, out))
        check(get(troll) == done, 'both changes, each once')
    put(root, 'monsters/troll_legionnaire.xml', TROLL)

    os.remove(chitter)
    rc, out = run(root)
    check(rc == 1 and 'no XML file of the monster "Chitterkin"' in out and get(troll) == TROLL, 'no file: %d %s' % (rc, out))
    check(get(other) == OTHER, 'no other monster changed after the errors')
finally:
    shutil.rmtree(root, ignore_errors=True)

if failed:
    sys.exit(1)
print('patch_act1_targetdistance_test: ok')
