#!/usr/bin/env python3
"""python3 -I tools/ci/check_test_skips_test.py : check_test_skips.py on small texts, and the CI loops that hide the log
of a passing test print its SKIPPED lines."""
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_test_skips as C  # noqa: E402


class Texts(unittest.TestCase):
    def lines(self, name, text):
        return [n for n, _ in C.errors_of(name, text)]

    def test_python(self):
        bad = {
            'import shutil\nlua = shutil.which("luajit")\n': [2],
            'from shutil import which\n': [1],
            'try:\n    import numpy\nexcept ImportError:\n    numpy = None\n': [3],
            'try:\n    run()\nexcept (OSError, FileNotFoundError):\n    pass\n': [3],
            'try:\n    import yaml\nexcept ModuleNotFoundError:\n    print("yaml is not installed")\n': [4],
            'print("no lua: skipped")\n': [1],
            'import sys\nsys.stderr.write("SKIP the run\\n")\n': [2],
            'self.skipTest("no lua")\n': [1],
            '@unittest.skipIf(os.name == "nt", "POSIX")\ndef f(): pass\n': [1],
            'base = os.environ.get("BASE_TREE")\n': [1],
        }
        for text, want in bad.items():
            self.assertEqual(self.lines('a_test.py', text), want, text)
        good = (
            'lua = testskip.which("luajit")\n',
            'try:\n    import numpy\nexcept ImportError:\n    numpy = testskip.skip("numpy", "the map") and None\n',
            'try:\n    import numpy\nexcept ImportError:   # not a skip: a stand-in follows\n    numpy = None\n',
            'try:\n    run()\nexcept FileNotFoundError:\n    raise SystemExit("no patch")\n',
            'self.skipTest(testskip.skip("PyYAML", "the inputs"))\n',
            'f.write("2,0,skip\\n")\n',
            'os.environ.get("TZ")\n',
        )
        for text in good:
            self.assertEqual(self.lines('a_test.py', text), [], text)

    def test_lua(self):
        bad = ('print("python3 not found, skipped")', 'io.write("skipped\\n")', 'local p = io.popen("python3 -V 2>/dev/null")',
               'os.exit(0)', 'os.exit()', 'print("(client tree not found)")')
        for text in bad:
            self.assertEqual(self.lines('a_test.lua', 'local x = 1\n' + text + '\n'), [2], text)
        good = ('SKIP.part("a_test.lua", "python3", "the tool part")', 'os.exit(fails > 0 and 1 or 0)', '-- the rest is skipped',
                'error("server/data not found")', 'local s = [[\nprint("skipped")\nos.exit(0)\n]]',
                'value = "os.exit()" -- not a skip: text of a rule')
        for text in good:
            self.assertEqual(self.lines('a_test.lua', text + '\n'), [], text)

    def test_php(self):
        self.assertEqual(self.lines('a_test.php', '<?php\necho "note: GD is not installed: skipped\\n";\n'), [2])
        self.assertEqual(self.lines('a_test.php', '<?php\nif (extension_loaded("gd")) {\n\tgo();\n}\n'), [2])
        self.assertEqual(self.lines('a_test.php', "<?php\nchaos_test_skip('php-gd', 'the pictures');\n"), [])

    def test_list(self):
        rows = {('a_test.py', 'BASE_TREE'): 'x', ('gone_test.py', 'BASE_TREE'): 'x', ('b_test.py', 'SRC_TREE'): 'x',
                ('a_test.py', 'luajit or lua5.3'): 'x'}
        text = {'a_test.py': 'testskip.given("BASE_TREE", "x") testskip.which("luajit", "lua5.3")', 'b_test.py': ''}
        got = C.list_errors(rows, set(text), text.get)
        self.assertEqual(got, ['allowed_skips.tsv: gone_test.py is not a test of the repository',
                               'allowed_skips.tsv: b_test.py no longer names SRC_TREE'])


class Runners(unittest.TestCase):
    def test_loops_that_drop_a_log_print_its_left_out_parts(self):
        with open(os.path.join(C.ROOT, '.github', 'workflows', 'ci.yml'), encoding='utf-8') as f:
            text = f.read()
        dropped = re.findall(r'&& (.*rm -f "\$l".*)', text)
        self.assertEqual(len(dropped), 2, 'the server and the client unit tests')
        for line in dropped:
            self.assertIn("grep '^SKIPPED ' \"$l\"", line.replace("'\\''", "'").replace('"^SKIPPED "', "'^SKIPPED '"))


if __name__ == '__main__':
    unittest.main()
