#!/usr/bin/env python3
"""python3 -I tools/ci/check_sandbox_globals_test.py : the rules of check_sandbox_globals.py on small client trees, then the tree
of the repository."""
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_sandbox_globals as C  # noqa: E402


def otmod(name, scripts, sandboxed=True):
    return 'Module\n  name: %s\n  sandboxed: %s\n  scripts: [ %s ]\n  @onLoad: init()\n' % (
        name, 'true' if sandboxed else 'false', ', '.join(scripts))


OWNER = {'game_a/game_a.otmod': otmod('game_a', ['a']), 'game_a/a.lua': 'AData = {}\nfunction aStart() end\n'}


class Rules(unittest.TestCase):
    def run_tree(self, files, patch=None):
        with tempfile.TemporaryDirectory() as root:
            for name, text in {**OWNER, **files}.items():
                path = os.path.join(root, C.MODULES, name)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(text)
            if patch is not None:
                os.makedirs(os.path.join(root, C.PATCHES))
                with open(os.path.join(root, C.PATCHES, '0001-x.patch'), 'w', encoding='utf-8') as f:
                    f.write(patch)
            return [(path.split('/modules/')[-1], line) for path, line, _ in C.check(root)]

    def reader(self, text, sandboxed=True, **more):
        """The faults of a second module with this script, as line numbers."""
        files = {'game_b/game_b.otmod': otmod('game_b', ['b'], sandboxed), 'game_b/b.lua': text, **more}
        return [line for path, line in self.run_tree(files) if path == 'game_b/b.lua']

    def test_real_g_reads(self):
        self.assertEqual(self.reader("local d = rawget(_G, 'AData')\n"), [1])
        self.assertEqual(self.reader('\nlocal d = rawget(_G, "AData")\n'), [2])
        self.assertEqual(self.reader('local d = _G.AData\n'), [1])
        self.assertEqual(self.reader("local d = _G['AData'].x\n"), [1])
        self.assertEqual(self.reader("local m = modules.game_a\nlocal d = m and m.AData or rawget(_G, 'AData')\n"), [2],
                         'a dead half next to the right read is named too')
        self.assertEqual(self.reader("_G.aStart()\n"), [1], 'a function is a global as well')
        self.assertEqual(self.reader("local d = rawget(_G, 'AData')\n", sandboxed=False), [1], 'from a module without a sandbox')

    def test_own_global(self):
        text = "OwnData = {}\nlocal function data() return rawget(_G, 'OwnData') end\nlocal ok = OwnData\n"
        self.assertEqual(self.reader(text), [2], 'the plain name is right inside the module, _G is not')
        self.assertEqual(self.reader(text, sandboxed=False), [], 'without a sandbox the global is in _G')

    def test_plain_reads(self):
        self.assertEqual(self.reader('local d = AData\n'), [1])
        self.assertEqual(self.reader('if AData and AData.x then AData.x() end\n'), [1])
        self.assertEqual(self.reader('local AData = AData\n'), [1])
        self.assertEqual(self.reader('function AData.more() end\n'), [1])
        self.assertEqual(self.reader('local d = modules.game_a.AData\n'), [])
        self.assertEqual(self.reader("local d = rawget(modules.game_a, 'AData')\n"), [])
        near = 'local m = modules.game_a\nlocal d = m and m.AData or AData\n'
        self.assertEqual(self.reader(near), [], 'a fallback for the plain tests beside the right read')
        far = 'local d = modules.game_a.AData\n' + '\n' * (C.NEAR + 1) + 'local e = AData\n'
        self.assertEqual(self.reader(far), [C.NEAR + 3], 'a right read far away excuses nothing')

    def test_names_that_are_no_global(self):
        for text in ('local AData = {}\nlocal d = AData\n', 'local function f(AData) return AData end\n',
                     'for AData in pairs({}) do print(AData) end\n', 'for _, AData in ipairs({}) do print(AData) end\n',
                     'local t = { AData = 1 }\nt.AData = 2\nt:AData()\n', "-- rawget(_G, 'AData') AData\n",
                     '--[[ AData\n_G.AData ]]\n', "local s = 'AData' .. [[\n_G.AData]]\n",
                     'local function AData() end\nAData()\n'):
            self.assertEqual(self.reader(text), [], text)
        self.assertEqual(self.reader('do local AData = 1 end\nlocal d = AData\n'), [2], 'a local ends with its block')
        self.assertEqual(self.reader('local f = function(AData) end\nlocal d = AData\n'), [2])
        self.assertEqual(self.reader('if x then local AData = 1 else print(AData) end\n'), [1])
        self.assertEqual(self.reader('repeat local AData = 1 until true\nprint(AData)\n'), [2])

    def test_put_into_the_real_g(self):
        read = "local d = rawget(_G, 'AData')\nlocal e = AData\n"
        for text in ('_G.AData = {}\n', "rawset(_G, 'AData', {})\n", "_G['AData'] = {}\n", 'function _G.AData() end\n',
                     '_G.x, _G.AData = 1, 2\n'):
            more = {'game_c/game_c.otmod': otmod('game_c', ['c']), 'game_c/c.lua': text}
            self.assertEqual(self.reader(read, **more), [], text)
        more = {'game_c/game_c.otmod': otmod('game_c', ['c'], False), 'game_c/c.lua': 'AData = {}\n'}
        self.assertEqual(self.reader(read, **more), [], 'a plain global of a module without a sandbox')
        more = {'game_c/game_c.otmod': otmod('game_c', ['c']), 'game_c/c.lua': '_G.AData.x = 1\n'}
        self.assertEqual(self.reader(read, **more), [1, 2], 'a field of it is no assignment')

    def test_which_files_count(self):
        read = "local d = rawget(_G, 'Mock')\nlocal e = Mock\n"
        more = {'game_a/mock.lua': 'Mock = {}\n', 'game_a/a_test.lua': 'Mock = {}\nlocal d = rawget(_G, "AData")\n'}
        self.assertEqual(self.reader(read, **more), [], 'a file the .otmod does not load owns nothing')
        self.assertEqual(self.run_tree(more), [], 'and is not read')
        more = {'game_a/a.lua': "AData = {}\ndofile('/modules/game_a/data.lua')\n", 'game_a/data.lua': 'Mock = {}\n'}
        self.assertEqual(self.reader(read, **more), [1, 2], 'a file a script runs with dofile belongs to its module')
        more = {'game_long/other.otmod': otmod('game_long', ['l']), 'game_long/l.lua': 'Mock = {}\n'}
        self.assertEqual(self.reader(read, **more), [1, 2], 'an .otmod named otherwise than its folder')

    def test_base_patches(self):
        head = '--- a/modules/game_x/x.lua\n+++ b/modules/game_x/x.lua\n@@ -1,1 +1,2 @@\n local a\n'
        found = self.run_tree({}, head + "+local d = rawget(_G, 'AData')\n")
        self.assertEqual(found, [(C.PATCHES + '/0001-x.patch', 5)])
        self.assertEqual(self.run_tree({}, head + "-local d = rawget(_G, 'AData')\n"), [], 'a removed line')
        own = {'game_c/game_c.otmod': otmod('game_c', ['c']), 'game_c/c.lua': 'ChaosC = {}\nupdate = 1\n'}
        found = self.run_tree(own, head + '+if ChaosC then ChaosC.go() end\n+update()\n')
        self.assertEqual(found, [(C.PATCHES + '/0001-x.patch', 5)], 'a plain read of one of our names; update may be the base module\'s own')
        files = {'game_b/game_b.otmod': otmod('game_b', ['b']), 'game_b/b.lua': "local d = rawget(_G, 'AData')\n"}
        self.assertEqual(self.run_tree(files, head + '+_G.AData = {}\n'), [], 'a patch that puts it into _G')

    def test_exit_code_and_text(self):
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, C.MODULES, 'game_a'))
            for name, text in OWNER.items():
                with open(os.path.join(root, C.MODULES, name), 'w', encoding='utf-8') as f:
                    f.write(text)
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(C.main(['x', root]), 0)
            with open(os.path.join(root, C.MODULES, 'game_a/a.lua'), 'a', encoding='utf-8') as f:
                f.write('local d = _G.AData\n')
            with redirect_stdout(out):
                self.assertEqual(C.main(['x', root]), 1)
            self.assertIn('game_a/a.lua:3: the real _G has no AData: it is a plain global of this sandboxed module, write AData',
                          out.getvalue())


class Repository(unittest.TestCase):
    def test_the_tree_is_clean(self):
        self.assertEqual(C.check(), [])

    def test_the_tree_is_read(self):
        mods = C.modules_of(C.ROOT)
        self.assertGreater(len(mods), 100)
        for name in ('client_chaos_topbar', 'game_passivetree', 'game_daily', 'game_helper'):
            self.assertTrue(mods[name][0] and mods[name][1], name)


if __name__ == '__main__':
    unittest.main()
