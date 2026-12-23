#!/usr/bin/env python3
"""Guard for client base patch 0246: the debuff icons option (O944; client/BASE.md "0246", client/MANIFEST.md "Debuff icons
(O944)").

Checks that
  * one patch has the number and it touches only mods/client_settings/classes/dataset.lua and options/graphics.otui,
    adding lines only, with its context on both sides of each hunk and the hunk counts right,
  * the dataset entry `debuffIcons` runs in Lua (luajit or lua5.3 when present): value true, its apply calls
    game_debufficons.onOption('debuffIcons', value) and survives a client without the module,
  * the checkbox id is the option name, every tr() text it adds has its pt-BR in client_chaos_locale/pt_br.lua,
  * the dataset hunk sits on the lines base patch 0239 leaves (its atmosphere entry and showWholeMenu after it) and the
    graphics hunk after 0239's atmosphere row, before the reset button,
and applies the patch to a tree rebuilt from its own context with patch -p1 --fuzz=0. With BASE_TREE=<client source root
with 0001-0245 applied> it also runs patch --dry-run on the real tree.
Run: python3 -I client/tools/debufficons_patch_test.py (standard library only)."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CLIENT = os.path.dirname(HERE)
PATCHES = os.path.join(CLIENT, 'base-patches')
NAME = '0246-debuff-icons-option.patch'
FILES = ['mods/client_settings/classes/dataset.lua', 'mods/client_settings/options/graphics.otui']
PT_BR = os.path.join(CLIENT, 'overlay', 'modules', 'client_chaos_locale', 'pt_br.lua')
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


def read(path):
    with open(path, encoding='utf-8') as fh:
        return fh.read()


def sections(text):
    """[(file, [(old start, old count, new start, new count, [lines])])]"""
    res, cur, hunk = [], None, None
    for line in text.splitlines():
        if line.startswith('+++ b/'):
            cur = (line[6:], [])
            res.append(cur)
            hunk = None
        elif line.startswith('--- '):
            hunk = None
        elif line.startswith('@@'):
            m = re.match(r'@@ -(\d+),(\d+) \+(\d+),(\d+) @@', line)
            hunk = [int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)), []]
            cur[1].append(hunk)
        elif hunk is not None and cur is not None:
            hunk[4].append(line)
    return res


def main():
    numbered = [n for n in os.listdir(PATCHES) if n.startswith('0246-')]
    check(numbered == [NAME], 'one patch numbered 0246: %s' % numbered)
    text = read(os.path.join(PATCHES, NAME))
    secs = sections(text)
    check([f for f, _ in secs] == FILES, 'files %s' % [f for f, _ in secs])
    added = []
    for f, hunks in secs:
        for os_, oc, ns, nc, lines in hunks:
            body = [ln for ln in lines if ln[:1] in (' ', '+', '-') or ln == '']
            ctx = [ln for ln in body if not ln.startswith('+')]
            plus = [ln for ln in body if ln.startswith('+')]
            check(not any(ln.startswith('-') for ln in body), '%s only adds lines' % f)
            check(len(ctx) == oc, '%s old count %d, context %d' % (f, oc, len(ctx)))
            check(len(ctx) + len(plus) == nc, '%s new count %d, lines %d' % (f, nc, len(ctx) + len(plus)))
            lead = 0
            for ln in body:
                if ln.startswith('+'):
                    break
                lead += 1
            trail = 0
            for ln in reversed(body):
                if ln.startswith('+'):
                    break
                trail += 1
            check(lead == 3 and trail == 3, '%s the same context on both sides (%d, %d)' % (f, lead, trail))
            added += [ln[1:] for ln in plus]
            joined = '\n'.join(body)
            if f.endswith('dataset.lua'):
                check(' showWholeMenu = {' in joined, 'dataset hunk before showWholeMenu (after 0239)')
            else:
                check('The dark atmosphere of the map' in joined, 'graphics hunk after the atmosphere row of 0239')
                check('id: resetButton' in joined, 'graphics hunk before the reset button')
    plus = '\n'.join(added)
    check('id: debuffIcons' in plus, 'checkbox id is the option name')
    check("getOption('debuffIcons')" in plus, 'checkbox reads the option')
    pt = read(PT_BR)
    for s in re.findall(r"tr\('((?:[^'\\]|\\.)*)'\)", plus):
        check(('["%s"]' % s) in pt, 'pt-BR of %r' % s[:50])

    # the dataset entry in Lua
    m = re.search(r'^  debuffIcons = \{\n(.*?)\n  \},$', plus, re.S | re.M)
    check(m is not None, 'dataset entry found')
    lua = testskip.which('luajit', 'lua5.3')
    if m and lua:
        prog = ('local calls = {}\nmodules = {game_debufficons = {onOption = function(n, v) calls[#calls + 1] = n .. "=" .. '
                'tostring(v) end}}\nlocal e = {\n' + m.group(1) + '\n}\nassert(e.value == true)\nassert(e.apply(false) == true)\n'
                'assert(calls[1] == "debuffIcons=false")\nmodules = {}\nassert(e.apply(true) == true)\nprint("ok")\n')
        with tempfile.NamedTemporaryFile('w', suffix='.lua', delete=False) as fh:
            fh.write(prog)
            path = fh.name
        try:
            r = subprocess.run([lua, path], capture_output=True, text=True)
            check(r.returncode == 0 and 'ok' in r.stdout, 'dataset entry runs: %s %s' % (r.stdout, r.stderr))
        finally:
            os.unlink(path)

    # apply on a tree rebuilt from the context
    tmp = tempfile.mkdtemp()
    try:
        for f, hunks in secs:
            total = max(h[0] + h[1] for h in hunks) + 5
            lines = ['-- filler %d' % i for i in range(total)]
            for os_, oc, ns, nc, body in hunks:
                ctx = [ln[1:] if ln[:1] == ' ' else ln for ln in body if not ln.startswith('+')]
                lines[os_ - 1:os_ - 1 + oc] = ctx
            dst = os.path.join(tmp, f)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, 'w', encoding='utf-8') as fh:
                fh.write('\n'.join(lines) + '\n')
        r = subprocess.run(['patch', '-p1', '--fuzz=0', '-s', '-d', tmp, '-i', os.path.join(PATCHES, NAME)],
                           capture_output=True, text=True)
        check(r.returncode == 0, 'patch applies with --fuzz=0: %s %s' % (r.stdout, r.stderr))
    finally:
        shutil.rmtree(tmp)
    base = testskip.given('BASE_TREE', 'the dry run on the real client tree')
    if base:
        r = subprocess.run(['patch', '-p1', '--fuzz=0', '--dry-run', '-d', base, '-i', os.path.join(PATCHES, NAME)],
                           capture_output=True, text=True)
        check(r.returncode == 0, 'patch on BASE_TREE: %s %s' % (r.stdout, r.stderr))
    print('debufficons_patch_test: %s' % ('ok' if fails == 0 else '%d failures' % fails))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
