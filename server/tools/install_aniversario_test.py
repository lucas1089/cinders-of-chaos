#!/usr/bin/env python3
"""Tests of install_aniversario.py (O925): the Celebrant's name from the config, the copy, the dry run, idempotence, refusals."""
import io
import os
import sys
import tempfile
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import install_aniversario as I  # noqa: E402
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
    name = I.npc_name()
    check(name == 'Celebrant Ilwen', 'the Celebrant name from aniversario_config.lua: %r' % name)
    files = RW.npc_files(name)
    check([rel for _, rel in files] == ['Celebrant Ilwen.xml', os.path.join('scripts', 'aniversario_celebrant.lua')],
          'the XML and its script: %r' % files)
    with tempfile.TemporaryDirectory() as tmp:
        data = os.path.join(tmp, 'data')
        rc, out = run([data])
        check(rc == 1 and 'no npc folder' in out, 'no npc folder refused')
        os.makedirs(os.path.join(data, 'npc'))
        rc, out = run([data, '--dry-run'])
        check(rc == 0 and out.count('(dry run)') == 2 and os.listdir(os.path.join(data, 'npc')) == [],
              'the dry run writes nothing: ' + out)
        rc, out = run([data])
        dst = os.path.join(data, 'npc', 'Celebrant Ilwen.xml')
        check(rc == 0 and out.count('copied') == 2 and os.path.isfile(dst)
              and os.path.isfile(os.path.join(data, 'npc', 'scripts', 'aniversario_celebrant.lua')), 'copied: ' + out)
        rc, out = run([data])
        check(rc == 0 and out.count('up to date') == 2, 'a second run changes nothing: ' + out)
        rc, out = run([data, '--force'])
        check(rc == 1, 'an unknown flag refused')
        rc, out = run([])
        check(rc == 1, 'no folder refused')
    with tempfile.TemporaryDirectory() as tmp:
        cfg = os.path.join(tmp, 'c.lua')
        with open(cfg, 'w') as f:
            f.write('return {enabled = false}\n')
        try:
            I.npc_name(cfg)
            check(False, 'a config without the npc refused')
        except SystemExit:
            pass
    print('install_aniversario_test: %d failure(s)' % len(FAILS))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
