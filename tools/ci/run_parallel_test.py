#!/usr/bin/env python3
"""Tests of tools/ci/run_parallel.py (line parsing, block parsing, parallel run, failure propagation).

python3 -I tools/ci/run_parallel_test.py
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_parallel as R  # noqa: E402


class ParseTests(unittest.TestCase):
    def test_parse_lines_comments_and_continuations(self):
        src = """
        # leading comment
        echo one  # inline comment

        python3 -I a.py \\
            --flag value
        echo two
        """
        tasks = R.parse_lines(src)
        self.assertEqual(len(tasks), 3)
        self.assertEqual(tasks[0][0], "echo one")
        self.assertEqual(tasks[1][1], "python3 -I a.py --flag value")
        self.assertEqual(tasks[2][1], "echo two")

    def test_parse_blocks(self):
        src = """
        # First block
        x=1
        echo $x
        ---
        # Second block
        echo 2
        ---
        # Only comment block
        """
        tasks = R.parse_blocks(src, "---")
        self.assertEqual(len(tasks), 2)
        self.assertEqual(tasks[0][0], "First block")
        self.assertIn("x=1", tasks[0][1])
        self.assertEqual(tasks[1][0], "Second block")
        self.assertIn("echo 2", tasks[1][1])


class RunTests(unittest.TestCase):
    def test_parallel_success_and_failure(self):
        # Use python -c as shell so the test runs identically on Windows and Linux.
        shell = [sys.executable, "-I", "-c"]
        tasks = [
            ("ok1", "print('hello1')"),
            ("ok2", "import os; assert os.environ.get('PYTHONDONTWRITEBYTECODE') == '1'; print('hello2')"),
            ("bad", "import sys; print('boom'); sys.exit(7)"),
        ]
        res = R.run_tasks(tasks, jobs=2, shell_cmd=shell)
        self.assertEqual(len(res), 3)
        self.assertEqual(res[0][1], 0)
        self.assertIn("hello1", res[0][3])
        self.assertEqual(res[1][1], 0)
        self.assertIn("hello2", res[1][3])
        self.assertEqual(res[2][1], 7)
        self.assertIn("boom", res[2][3])

    def test_empty(self):
        self.assertEqual(R.run_tasks([], jobs=4), [])

    def test_cli_sep_dash_value(self):
        import io
        old = sys.stdin
        sys.stdin = io.StringIO("")
        try:
            self.assertEqual(R.main(["--sep=---", "--name", "mapeditor"]), 0)
        finally:
            sys.stdin = old


if __name__ == "__main__":
    unittest.main(verbosity=1)
