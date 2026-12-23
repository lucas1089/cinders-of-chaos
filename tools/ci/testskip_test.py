#!/usr/bin/env python3
"""python3 -I tools/ci/testskip_test.py : the left out parts of a test (tools/ci/testskip.py, testskip.lua, testskip.php).

The three helpers run in a repository of their own with one list, each with the same small test: a part it cannot run
fails the test on CI unless the list has it, is always said, and never leaves an OK behind.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import testskip  # noqa: E402

LIST = '# test<TAB>key<TAB>reason\n\nt/listed_test.EXT\tthe key\tthe tree is private\n'
KEY = 'the key'
PY = '''import os, sys
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'ci'))
import testskip
%s
print('sample_test: 3 checks OK')
'''
LUA = '''local SKIP = dofile("tools/ci/testskip.lua")
%s
print("sample_test: 3 checks OK")
'''
PHP = '''<?php
require dirname(__DIR__) . '/tools/ci/testskip.php';
%s
echo "sample_test: all 3 checks passed\\n";
exit(0);
'''


class Base(unittest.TestCase):
    ext = src = left = ''
    command = ()

    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        os.makedirs(os.path.join(self.root, 'tools', 'ci'))
        os.mkdir(os.path.join(self.root, 't'))
        for ext in ('py', 'lua', 'php'):
            shutil.copy(os.path.join(HERE, 'testskip.' + ext), os.path.join(self.root, 'tools', 'ci'))
        self.write('tools/ci/allowed_skips.tsv', LIST.replace('EXT', self.ext or 'py'))

    def write(self, rel, text):
        with open(os.path.join(self.root, *rel.split('/')), 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)

    def go(self, name, body, ci, **env):
        """(exit code, output, summary page) of t/NAME_test.EXT with `body`"""
        rel = 't/%s_test.%s' % (name, self.ext)
        self.write(rel, self.src % body)
        full = dict(os.environ, GITHUB_STEP_SUMMARY=os.path.join(self.root, 'summary.md'), **env)
        full.pop('CI', None)
        if ci:
            full['CI'] = 'true'
        r = subprocess.run([shutil.which(self.command[0]) or self.command[0], *self.command[1:], rel], cwd=self.root, env=full, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, encoding='utf-8')
        page = os.path.join(self.root, 'summary.md')
        summary = ''
        if os.path.exists(page):
            with open(page, encoding='utf-8') as f:
                summary = f.read()
            os.remove(page)
        return r.returncode, r.stdout, summary


class Rules:
    """the same rules in each language (a mixin: `left` leaves out "the part" for want of KEY)"""

    def test_on_ci_a_left_out_part_fails(self):
        code, out, _ = self.go('new', self.left, ci=True)
        self.assertNotEqual(code, 0, out)
        self.assertRegex(out, r'SKIP REFUSED: \S*new_test\.%s needs the key for the part\.' % self.ext)
        self.assertNotRegex(out, r'\bOK\b|passed|SKIPPED ')

    def test_on_ci_a_listed_part_is_said(self):
        code, out, summary = self.go('listed', self.left, ci=True)
        self.assertEqual(code, 0, out)
        line = 'SKIPPED t/listed_test.%s [the key]: the part: the tree is private' % self.ext
        self.assertIn(line, out.splitlines())
        self.assertEqual(summary, '- %s\n' % line)
        self.assertRegex(out, r'(?m)^sample_test: .*PARTIAL$')
        self.assertNotRegex(out, r'\bOK\b|passed')

    def test_off_ci_the_test_goes_on_and_says_it(self):
        code, out, summary = self.go('new', self.left, ci=False)
        self.assertEqual(code, 0, out)
        self.assertRegex(out, r'(?m)^SKIPPED \S*new_test\.%s \[the key\]: the part$' % self.ext)
        self.assertRegex(out, r'(?m)^sample_test: .*PARTIAL$')
        self.assertNotRegex(out, r'\bOK\b|passed')
        self.assertEqual(summary, '')

    def test_nothing_left_out_changes_nothing(self):
        for ci in (True, False):
            code, out, summary = self.go('new', '', ci=ci)
            self.assertEqual((code, summary), (0, ''), out)
            self.assertRegex(out, r'^sample_test: .*(?:OK|passed)$')


class Python(Rules, Base):
    ext, src, left, command = 'py', PY, "testskip.skip('the key', 'the part')", (sys.executable, '-I')

    def test_a_caught_refusal_still_fails(self):
        code, out, _ = self.go('new', 'try:\n    testskip.which("no-such-tool", "nor-this")\nexcept BaseException:\n    pass', ci=True)
        self.assertNotEqual(code, 0, out)
        self.assertIn('needs no-such-tool or nor-this for', out)

    def test_which_given_have(self):
        code, out, _ = self.go('new', '''
print(testskip.which('no-such-tool', part='a run'), repr(testskip.given('NO_SUCH_INPUT', 'a tree')), testskip.have(0, 'POSIX', 'the bits'))
print(testskip.which('no-such-tool', os.path.basename(sys.argv[1]) if sys.argv[1:] else 'git') is not None, testskip.given('GIVEN', 'x'), testskip.have(1, 'k', 'x'))
''', ci=False, GIVEN='here')
        self.assertEqual(code, 0, out)
        self.assertIn("None '' False\n", out)
        self.assertIn('True here True\n', out)
        self.assertEqual(re.findall(r'SKIPPED \S+ \[(.*?)\]: (.*)', out),
                         [('no-such-tool', 'a run'), ('NO_SUCH_INPUT', 'a tree'), ('POSIX', 'the bits')])
        self.assertIn('PARTIAL: t/new_test.py left out 3 parts (no-such-tool, NO_SUCH_INPUT, POSIX)', out)

    def test_the_ok_of_unittest(self):
        body = '''import unittest
class T(unittest.TestCase):
    def test_a(self):
        self.skipTest(testskip.skip('the key', 'the part'))
unittest.main()'''
        code, out, _ = self.go('listed', body, ci=True)
        self.assertEqual(code, 0, out)
        self.assertIn('PARTIAL (skipped=1)', out)
        self.assertNotRegex(out, r'\bOK\b')
        code, out, _ = self.go('new', body, ci=True)
        self.assertNotEqual(code, 0, out)

    def test_list_rows(self):
        self.assertEqual(testskip.read_list(os.path.join(self.root, 'tools', 'ci', 'allowed_skips.tsv')),
                         {('t/listed_test.py', KEY): 'the tree is private'})
        for bad in ('a_test.py\tkey\n', 'a_test.py\t\twhy\n', 'a_test.py\tk\twhy\na_test.py\tk\twhy\n'):
            self.write('bad.tsv', bad)
            with self.assertRaises(ValueError):
                testskip.read_list(os.path.join(self.root, 'bad.tsv'))


class Lua(Rules, Base):
    ext, src, left, command = 'lua', LUA, 'SKIP.part("NAME_test.lua", "the key", "the part")', ('lua5.3',)

    def go(self, name, body, ci, **env):
        return super().go(name, body.replace('NAME', name), ci, **env)

    def test_python_probe(self):
        body = 'print(SKIP.python("NAME_test.lua", "the tool part"))'
        code, out, _ = self.go('new', body, ci=True)
        self.assertEqual((code, out.splitlines()[0]), (0, 'true'), out)
        path = os.path.join(self.root, 'empty')
        os.mkdir(path)
        code, out, _ = self.go('new', body, ci=False, PATH=path)
        self.assertEqual(code, 0, out)
        self.assertIn('SKIPPED new_test.lua [python3]: the tool part\nfalse\n', out)
        code, out, _ = self.go('new', body, ci=True, PATH=path)
        self.assertNotEqual(code, 0, out)

    def test_verdicts(self):
        code, out, _ = self.go('new', '''for _, t in ipairs({"a_test: 5 checks, 0 failures", "a_test: 5 checks, 10 failures", "OK", "all 5 passed.",
	"ok (5 checks)", "a token", "passed the gate"}) do print(SKIP.mark(t)) end''', ci=False)
        self.assertEqual(out.splitlines()[:7], ['a_test: 5 checks, 0 failures, PARTIAL', 'a_test: 5 checks, 10 failures', 'PARTIAL',
                                                'all 5 PARTIAL.', 'PARTIAL (5 checks)', 'a token', 'passed the gate'])


class LuaJIT(Lua):
    command = ('luajit',)


class Php(Rules, Base):
    ext, src, left, command = 'php', PHP, "chaos_test_skip('the key', 'the part');", ('php',)


def load_tests(loader, _tests, _pattern):
    suite = unittest.TestSuite([loader.loadTestsFromTestCase(Python)])
    for case in (Lua, LuaJIT, Php):
        if testskip.which(case.command[0], part='testskip.%s' % case.ext):
            suite.addTests(loader.loadTestsFromTestCase(case))
    return suite


if __name__ == '__main__':
    unittest.main()
