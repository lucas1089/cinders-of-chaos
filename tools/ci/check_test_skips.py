#!/usr/bin/env python3
"""python3 -I tools/ci/check_test_skips.py : a test leaves a part out through testskip only (docs/CI.md "Skipped tests").

Reads every *_test.py, *_test.lua and *_test.php of the repository and refuses the ways a test goes on without a tool:
  Python  shutil.which; a handler of ImportError, ModuleNotFoundError or a missing program (FileNotFoundError,
          SubprocessError) that only goes on; unittest skips; a printed "skipped"; an environment variable that is not
          in ENV below (an optional input is read with testskip.given)
  Lua     a printed "skipped" or "not found"; a search for python3; os.exit(0) before the end of the file
  PHP     a printed "skipped"; extension_loaded or a search for a program
A construct that is no left out part keeps a comment `not a skip: REASON` on its line.
Each row of tools/ci/allowed_skips.tsv names a test of the repository that uses its key.
"""
import ast
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import testskip  # noqa: E402

ROOT = testskip.ROOT
OWN = {'tools/ci/testskip_test.py', 'tools/ci/check_test_skips_test.py'}
WAIVER = re.compile(r'not a skip: \S')
SAID = re.compile(r'\bskip(?:s|ped|ping)?\b|\bnot installed\b', re.I)
MISSING = {'ImportError', 'ModuleNotFoundError', 'FileNotFoundError', 'SubprocessError'}
# environment variables a test reads for another reason than to leave a part out
ENV = {
    'CI': 'where the test runs', 'PATH': 'handed to a child process', 'TZ': 'saved and put back', 'TMPDIR': 'a folder',
    'HOME': 'handed to a child process', 'LUAJIT': 'the interpreter to use', 'LUA_INIT': 'saved and put back',
    'CINDERS_PLAN_CACHE': 'saved and put back', 'CINDERS_PLAN_JOBS': 'saved and put back',
    'GITHUB_STEP_SUMMARY': 'saved and put back', 'CHAOS_CLIENT_KEY': 'saved and put back',
    'GEMINI_API_KEY': 'saved and put back',
    'CARGO_TARGET_DIR': 'a folder', 'CLIENTSERVICES_RS_BIN': 'a program, built when unset',
    'UPDATE_LAUNCHER_VECTOR': 'writes the vector', 'UPDATE_TICKET_VECTOR': 'writes the vector',
}


def _name(node):
    return ast.unparse(node)


def python_errors(text):
    tree = ast.parse(text)
    lines = text.split('\n')
    out = []

    def bad(node, why):
        if not any(WAIVER.search(l) for l in lines[node.lineno - 1:getattr(node, 'end_lineno', node.lineno)][:12]):
            out.append((node.lineno, why))

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == 'shutil' and any(a.name == 'which' for a in node.names):
            bad(node, 'use testskip.which, not shutil.which')
        if isinstance(node, ast.Call):
            fn = _name(node.func)
            if fn == 'shutil.which':
                bad(node, 'use testskip.which, not shutil.which')
            elif fn.split('.')[-1] in ('skipTest', 'SkipTest', 'skipIf', 'skipUnless') or fn in ('unittest.skip', 'pytest.skip'):
                if 'testskip.' not in _name(node):
                    bad(node, 'a unittest skip needs testskip.which, given, have or skip')
            elif fn in ('print', 'sys.stdout.write', 'sys.stderr.write'):
                if any(isinstance(n, ast.Constant) and isinstance(n.value, str) and SAID.search(n.value)
                       for a in node.args for n in ast.walk(a)):
                    bad(node, 'a printed skip: use testskip.skip')
            elif fn in ('os.environ.get', 'os.getenv') and node.args and isinstance(node.args[0], ast.Constant):
                if node.args[0].value not in ENV:
                    bad(node, 'environment variable %s: read an optional input with testskip.given' % node.args[0].value)
        if isinstance(node, ast.ExceptHandler) and node.type is not None:
            names = {_name(n).split('.')[-1] for n in (node.type.elts if isinstance(node.type, ast.Tuple) else [node.type])}
            if names & MISSING:
                quiet = all(isinstance(s, (ast.Pass, ast.Continue, ast.Return, ast.Assign, ast.Break))
                            or (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant)) for s in node.body)
                if quiet and not any('testskip.' in _name(s) for s in node.body):
                    bad(node, 'goes on without %s: use testskip.skip' % '/'.join(sorted(names & MISSING)))
    return sorted(set(out))


LUA_RULES = (
    (re.compile(r'(?:\bprint|:write|io\.write)\s*\(.*(?:\bskip(?:s|ped|ping)?\b|\bnot (?:found|installed|there|compared|loadable|loaded)\b)', re.I),
     'a printed skip: use SKIP.part of tools/ci/testskip.lua'),
    (re.compile(r'python3 (?:-V|-c 1)\b'), 'use SKIP.python of tools/ci/testskip.lua'),
    (re.compile(r'\bos\.exit\s*\(\s*(?:0|true)?\s*\)'), 'os.exit(0) ends the test early: use SKIP.part of tools/ci/testskip.lua'),
)
PHP_RULES = (
    (re.compile(r'(?:\becho\b|\bprint\b|fwrite\s*\().*(?:\bskip(?:s|ped|ping)?\b|\bnot installed\b)', re.I),
     'a printed skip: use chaos_test_skip of tools/ci/testskip.php'),
    (re.compile(r'\bextension_loaded\s*\(|\bcommand -v\b'), 'a search for a tool: needs chaos_test_skip beside it'),
)
LUA_STRING = re.compile(r"\[(=*)\[.*?\]\1\]", re.S)


def line_errors(text, rules, comment, near):
    lines = text.split('\n')
    out = []
    for n, line in enumerate(lines, 1):
        if line.lstrip().startswith(comment) or WAIVER.search(line):
            continue
        for rule, why in rules:
            if rule.search(line) and not any(near in l for l in lines[max(0, n - 2):n + 1]):
                out.append((n, why))
    return out


def errors_of(path, text):
    if path.endswith('.py'):
        return python_errors(text)
    if path.endswith('.lua'):
        text = LUA_STRING.sub(lambda m: re.sub(r'[^\n]+', '', m.group(0)), text)
        return line_errors(text, LUA_RULES, '--', 'SKIP.')
    return line_errors(text, PHP_RULES, ('//', '*', '/*'), 'chaos_test_skip(')


def list_errors(rows, tracked, read):
    out = []
    for (test, key) in rows:
        if test not in tracked:
            out.append('allowed_skips.tsv: %s is not a test of the repository' % test)
        elif not all(word in read(test) for word in key.split(' or ')):
            out.append('allowed_skips.tsv: %s no longer names %s' % (test, key))
    return out


def main():
    os.chdir(ROOT)
    names = subprocess.check_output(['git', 'ls-files', '-co', '--exclude-standard'], text=True).split('\n')
    tests = [f for f in names if f.endswith(('_test.py', '_test.lua', '_test.php')) and os.path.isfile(f)]
    if len(tests) < 100:
        print('check_test_skips: only %d tests found' % len(tests))
        return 1

    def read(path):
        with open(path, encoding='utf-8') as f:
            return f.read()

    errors = ['%s:%d: %s' % (t, n, why) for t in tests if t not in OWN for n, why in errors_of(t, read(t))]
    rows = testskip.read_list()
    errors += list_errors(rows, set(tests), read)
    for e in errors:
        print(e)
    print('check_test_skips: %d tests, %d allowed skips, %d problems' % (len(tests), len(rows), len(errors)))
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
