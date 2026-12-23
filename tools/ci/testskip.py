#!/usr/bin/env python3
"""The one way a test leaves a part out (docs/CI.md "Skipped tests"). A left out part is never a pass:

  - on CI (the variable CI is set) a missing tool, module or file fails the test;
  - a part listed in tools/ci/allowed_skips.tsv (private tree, base or art) prints "SKIPPED test [key]: reason",
    also in the summary page of the run, so it shows when the runner hides the log of a passing test;
  - off CI every left out part prints that line, and the test goes on;
  - after a left out part the verdict of the test reads PARTIAL, never OK or passed.

    lua = testskip.which('luajit', 'lua5.3')       # the first one installed, None when none is
    except ImportError: testskip.skip('Pillow', 'the picture cases')
    base = testskip.given('BASE_TREE', 'the dry run on the real client tree')     # an optional input
    if testskip.have(os.name != 'nt', 'POSIX', 'the permission bits'): ...

The Lua and PHP tests have the same rules in testskip.lua and testskip.php. check_test_skips.py holds every test to them.
"""
import atexit
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LIST = os.path.join(ROOT, 'tools', 'ci', 'allowed_skips.tsv')
CI = bool(os.environ.get('CI'))
SUMMARY = os.environ.get('GITHUB_STEP_SUMMARY')
MARK = 'SKIPPED'
VERDICT = re.compile(r'\b(?:OK|ok|passed|PASSED)\b(?=[.!]?\s*(?:\([^()]*\))?\s*$)')

_left_out = []      # (key, reason) in the order they came
_refused = []


def read_list(path=None):
    """{(test, key): reason} of allowed_skips.tsv"""
    rows = {}
    with open(path or LIST, encoding='utf-8') as f:
        for n, line in enumerate(f, 1):
            line = line.rstrip('\r\n')
            if not line or line.startswith('#'):
                continue
            cells = line.split('\t')
            if len(cells) != 3 or not all(c.strip() for c in cells):
                raise ValueError('%s:%d: a row is test, key and reason, split by tabs' % (os.path.basename(path or LIST), n))
            if (cells[0], cells[1]) in rows:
                raise ValueError('%s:%d: twice: %s %s' % (os.path.basename(path or LIST), n, cells[0], cells[1]))
            rows[cells[0], cells[1]] = cells[2]
    return rows


def test_name():
    """the running test as its repository path"""
    path = os.path.abspath(getattr(sys.modules.get('__main__'), '__file__', None) or sys.argv[0])
    rel = os.path.relpath(path, ROOT) if os.path.splitdrive(path)[0] == os.path.splitdrive(ROOT)[0] else path
    return rel.replace(os.sep, '/')


class _Marked:
    """stdout and stderr: after a left out part a line that ends in OK or passed reads PARTIAL"""

    def __init__(self, stream, verdict):
        self._stream, self._verdict = stream, verdict

    def write(self, text):
        return self._stream.write(self._verdict.sub('PARTIAL', text) if _left_out else text)

    def __getattr__(self, name):
        return getattr(self._stream, name)


def _summary(line):
    if CI and SUMMARY:
        try:
            with open(SUMMARY, 'a', encoding='utf-8') as f:
                f.write('- ' + line + '\n')
        except OSError as e:
            print('testskip: no summary line: %s' % e, file=sys.stderr)


def skip(key, part):
    """The test leaves `part` out for want of `key`. Returns the reason; on CI it ends the test unless the list has it."""
    if key in [k for k, _ in _left_out]:
        return part
    test = test_name()
    if CI:
        allowed = read_list().get((test, key))
        if allowed is None:
            _refused.append(key)
            sys.stdout.flush()
            print('SKIP REFUSED: %s needs %s for %s. Install it in the job of ci.yml, or give the part a row in '
                  'tools/ci/allowed_skips.tsv (docs/CI.md "Skipped tests").' % (test, key, part), file=sys.stderr)
            raise SystemExit(1)
        part = '%s: %s' % (part, allowed)
    line = '%s %s [%s]: %s' % (MARK, test, key, part)
    print(line)
    _summary(line)
    _left_out.append((key, part))
    return part


def which(*names, part='the part that runs it'):
    """shutil.which for the first of `names` that is installed; none of them is a left out part (None)"""
    for name in names:
        path = shutil.which(name)
        if path:
            return path
    skip(' or '.join(names), part)
    return None


def given(name, part):
    """the value of an optional input (an environment variable with a private tree or base); unset is a left out part"""
    value = os.environ.get(name)
    if not value:
        skip(name, part)
        return ''
    return value


def have(there, key, part):
    """bool(there); False is a left out part"""
    if not there:
        skip(key, part)
    return bool(there)


def _end():
    if _refused:        # also when the test caught the SystemExit
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(1)
    if _left_out:
        print('PARTIAL: %s left out %d part%s (%s)' % (
            test_name(), len(_left_out), '' if len(_left_out) == 1 else 's', ', '.join(k for k, _ in _left_out)))


# from the import on: unittest keeps the stderr it finds before its first test, and ends it with OK
sys.stdout, sys.stderr = _Marked(sys.stdout, VERDICT), _Marked(sys.stderr, re.compile(r'\bOK\b(?=\s*$)'))
atexit.register(_end)
