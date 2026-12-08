#!/usr/bin/env python3
"""Tests of install_carnaval.py (O923): the NPC names from the config, the copy, the dry run, idempotence, refusals."""
import io
import os
import sys
import tempfile
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import install_carnaval as I  # noqa: E402
import install_realmwar as RW  # noqa: E402

FAILS = []


def check(ok, what):
    if not ok:
        FAILS.append(what)
        print('FAIL ' + what)


def run(argv):
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = I.main(argv)
    return rc, buf.getvalue()


def main():
    names = I.npc_names()
    check(names == ['King Momo', 'Ember Reveler'], 'the NPC names from carnaval_config.lua: %r' % names)
    check([rel for _, rel in RW.npc_files('King Momo')] == ['King Momo.xml', os.path.join('scripts', 'carnaval_momo.lua')],
          'King Momo and his script')
    check([rel for _, rel in RW.npc_files('Ember Reveler')] == ['Ember Reveler.xml', os.path.join('scripts', 'carnaval_reveler.lua')],
          'the reveler and its script')
    with tempfile.TemporaryDirectory() as tmp:
        data = os.path.join(tmp, 'data')
        rc, out = run([data])
        check(rc == 1 and 'no npc folder' in out, 'no npc folder refused')
        os.makedirs(os.path.join(data, 'npc'))
        rc, out = run([data, '--dry-run'])
        check(rc == 0 and out.count('(dry run)') == 4 and os.listdir(os.path.join(data, 'npc')) == [],
              'the dry run writes nothing: ' + out)
        rc, out = run([data])
        check(rc == 0 and out.count('copied') == 4 and os.path.isfile(os.path.join(data, 'npc', 'King Momo.xml'))
              and os.path.isfile(os.path.join(data, 'npc', 'scripts', 'carnaval_reveler.lua')), 'copied: ' + out)
        rc, out = run([data])
        check(rc == 0 and out.count('up to date') == 4, 'a second run changes nothing: ' + out)
        rc, out = run([data, '--force'])
        check(rc == 1, 'an unknown flag refused')
        rc, out = run([])
        check(rc == 1, 'no folder refused')
    with tempfile.TemporaryDirectory() as tmp:
        cfg = os.path.join(tmp, 'c.lua')
        with open(cfg, 'w') as f:
            f.write('return {enabled = true}\n')
        try:
            I.npc_names(cfg)
            check(False, 'a config without the NPC names refused')
        except SystemExit:
            pass
    print('install_carnaval_test: %d failure(s)' % len(FAILS))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
