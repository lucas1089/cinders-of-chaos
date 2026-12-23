#!/usr/bin/env python3
"""Test of the map editor patches 0197-0198 (the View and Tools menus in groups).

    python3 -I mapeditor/tools/menu_groups_patch_test.py
    SRC_TREE=DIR python3 -I mapeditor/tools/menu_groups_patch_test.py   # also the tree of a patched upstream copy

What patch 0198 takes out of MainMenuBar.qml it puts back: every hotkey id, shortcut, check state, enabled rule,
visibility and handler line, only moved into the submenus (the same lines, counted). Every label it writes is a row of
the core of 0197 (cindersmenus.h) by its key, and every row of the core is used once; no two-language label, no
cindersRuleLabel / cindersToolLabel / cindersTileInfoTexts label is left in the two menus. The command palette asks
both words of a label (MapView.cindersMenuWords) and the run-time entries carry them. With SRC_TREE (a copy of the
upstream editor with the patches applied, as mapeditor/tools/check_patches.sh makes it) the View and Tools menus of
MainMenuBar.qml are read as a tree and held to the core's rows, separators included. A later patch that adds rows to
the core (O938 and on) adds each of them once as a label of the menus; the tree is held to the core the tree has."""
import collections
import os
import re
import sys
import unittest
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHES = os.path.join(os.path.dirname(HERE), 'patches')
CORE = os.path.join(PATCHES, '0197-menu-groups-core.patch')
UI = os.path.join(PATCHES, '0198-menu-groups.patch')
QML = 'editor/qml/components/MainMenuBar.qml'
# the menus filled at run time: their entries and separators are not rows of the core
DYNAMIC = {'shade_above_darkness', 'bookmark_go', 'auto_rule_groups', 'show_only', 'show_only_presets'}
KEPT = re.compile(r'^(id: hotkeyAction_|shortcut:|checkable:|checked:|enabled:|&&|\|\||visible:|onTriggered:|'
                  r'const r = |menuBar\.|cinders\w+Prefs\.|cindersViewSettings\.|cindersMoreSettings\.|'
                  r'cindersRuleSettings\.|if \(|!menuBar)')


def file_parts(path):
    """{file: (removed lines, added lines)} of a patch"""
    out, cur = {}, None
    with open(path, encoding='utf-8') as f:
        for line in f.read().split('\n'):
            m = re.match(r'^diff --git a/(\S+) b/', line)
            if m:
                cur = out.setdefault(m.group(1), ([], []))
                continue
            if cur is None or line.startswith('--- ') or line.startswith('+++ '):
                continue
            if line.startswith('-'):
                cur[0].append(line[1:])
            elif line.startswith('+'):
                cur[1].append(line[1:])
    return out


ROW = re.compile(r'\s*\{Kind::(Item|Menu|Sep), "([^"]*)", "([^"]*)", "([^"]*)", "([^"]*)"\},')


def later_patches():
    """the patches after 0198, in order (later work adds its own rows and labels, O938)"""
    return [os.path.join(PATCHES, n) for n in sorted(os.listdir(PATCHES))
            if n.endswith('.patch') and n[:4].isdigit() and int(n[:4]) > 198]


def core_rows(lines=None):
    added = file_parts(CORE)['editor/core/cindersmenus.h'][1] if lines is None else lines
    rows = []
    for line in added:
        m = ROW.match(line)
        if m:
            rows.append(m.groups())
    return rows


def qml_tree(text):
    """{menu key: [(kind, key)]} of the View and Tools menus of MainMenuBar.qml"""
    lines = text.split('\n')
    tree = collections.defaultdict(list)
    stack = []  # (kind, key or None, depth at its opening)
    depth = 0
    root = None
    for line in lines:
        s = line.strip()
        if root is None:
            if s in ('title: "View"', 'title: "Tools"') and stack and stack[-1][0] == 'DmeMenu':
                root = s.split('"')[1].lower()
                stack[-1] = ('DmeMenu', root, stack[-1][2])
        m = re.match(r'title: menuBar\.mt\("(\w+)"\)', s)
        if m and stack and stack[-1][0] == 'DmeMenu' and root is not None:
            key = m.group(1)
            parent = next((k for kind, k, _ in reversed(stack[:-1]) if kind == 'DmeMenu' and k), None)
            stack[-1] = ('DmeMenu', key, stack[-1][2])
            tree[parent].append(('Menu', key))
        m = re.match(r'(?:Action \{ )?text: menuBar\.mt\("(\w+)"\)', s)
        if m and root is not None:
            parent = next((k for kind, k, _ in reversed(stack) if kind == 'DmeMenu' and k), None)
            tree[parent].append(('Item', m.group(1)))
        if s == 'MenuSeparator {}' and root is not None:
            parent = next((k for kind, k, _ in reversed(stack) if kind == 'DmeMenu' and k), None)
            tree[parent].append(('Sep', ''))
        opened = line.count('{') - line.count('}')
        if opened > 0 and s != 'MenuSeparator {}':
            kind = 'DmeMenu' if s.startswith('DmeMenu {') else 'other'
            stack.append((kind, None, depth))
        depth += opened
        while stack and depth <= stack[-1][2]:
            done = stack.pop()
            if done[1] in ('view', 'tools'):
                root = None
    return tree


class MenuGroupsPatch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = core_rows()
        cls.ui = file_parts(UI)

    def test_core_rows(self):
        keys = [k for kind, k, *_ in self.rows if kind != 'Sep']
        self.assertGreaterEqual(len(keys), 120)
        self.assertEqual(len(keys), len(set(keys)), 'keys unique')

    def test_files(self):
        self.assertEqual(set(file_parts(CORE)), {'editor/core/cindersmenus.h'})
        self.assertEqual(set(self.ui), {'CMakeLists.txt', 'editor/map/mapview.h', 'editor/map/mapview_cindersmenus.cpp',
                                        'editor/qml/components/CindersCommandPalette.qml',
                                        'editor/qml/components/CindersToolsHubPanel.qml', QML})
        self.assertNotIn('editor/core/cindersmenus.h', self.ui, 'the core is patch 0197')

    def test_nothing_lost(self):
        removed, added = self.ui[QML]
        take = lambda lines: collections.Counter(l.strip() for l in lines if KEPT.match(l.strip()))
        gone, new = take(removed), take(added)
        self.assertEqual(gone - new, collections.Counter(), 'lines of the old menus not put back')
        # the only new lines: the two entries of Tools > Settings > Menu language
        self.assertEqual(new - gone, collections.Counter({
            'checkable: true': 2, 'checked: cindersMenuLang.lang !== "pt-BR"': 1, 'onTriggered: cindersMenuLang.lang = "en"': 1,
            'checked: cindersMenuLang.lang === "pt-BR"': 1, 'onTriggered: cindersMenuLang.lang = "pt-BR"': 1}))
        ids_gone = sorted(l.strip() for l in removed if l.strip().startswith('id: hotkeyAction_'))
        ids_new = sorted(l.strip() for l in added if l.strip().startswith('id: hotkeyAction_'))
        self.assertEqual(ids_gone, ids_new)
        self.assertGreaterEqual(len(ids_new), 70)

    def test_labels_are_rows(self):
        added = self.ui[QML][1]
        used = collections.Counter(re.findall(r'menuBar\.mt\("(\w+)"\)', '\n'.join(added)))
        keys = {k for kind, k, *_ in self.rows if kind != 'Sep'}
        self.assertEqual(set(used) - keys, set(), 'labels with no row')
        self.assertEqual(keys - set(used), {'view', 'tools'}, 'rows not used')
        self.assertEqual([k for k, n in used.items() if n != 1], [], 'a row used twice')

    def test_one_language(self):
        added = self.ui[QML][1]
        for line in added:
            for old in ('cindersRuleLabel(', 'cindersToolLabel(', 'cindersTileInfoTexts(', 'modelData.en + " ("'):
                self.assertNotIn(old, line)
            m = re.search(r'(?:text|title): "([^"]*)"', line)
            if m:
                self.assertIn(m.group(1), ('View', 'Tools'), 'a literal label: ' + line)
        text = '\n'.join(added)
        self.assertIn('category: "cindersContextMenu"', text, 'the right-click menu language')
        self.assertIn('function mt(key)', text)
        self.assertEqual(text.count('property var cindersWords'), 3, 'the run-time entries carry both words')

    def test_palette_reads_both_words(self):
        added = '\n'.join(self.ui['editor/qml/components/CindersCommandPalette.qml'][1])
        self.assertIn('mapCtrl.cindersMenuWords(String(text))', added)
        self.assertIn('cindersWords', added)
        header = '\n'.join(self.ui['editor/map/mapview.h'][1])
        self.assertIn('Q_INVOKABLE QString cindersMenuText(const QString &key, const QString &lang) const;', header)
        self.assertIn('Q_INVOKABLE QVariantMap cindersMenuWords(const QString &shown) const;', header)
        cmake = self.ui['CMakeLists.txt'][1]
        self.assertIn('    editor/map/mapview_cindersmenus.cpp', cmake)
        self.assertIn('    editor/core/cindersmenus.h', cmake)

    def test_later_rows_are_labels(self):
        # a row a later patch adds to the core is a label a later patch adds to the menus, once, and the other way
        rows, labels = [], collections.Counter()
        for path in later_patches():
            parts = file_parts(path)
            if 'editor/core/cindersmenus.h' in parts:
                removed, added = parts['editor/core/cindersmenus.h']
                moved = {r[1] for r in core_rows(removed)}
                rows += [r for r in core_rows(added) if r[0] != 'Sep' and r[1] not in moved]
            if QML in parts:
                labels.update(re.findall(r'menuBar\.mt\("(\w+)"\)', '\n'.join(parts[QML][1])))
                # a label a later patch moves to another menu is removed there and added again: count it once
                labels.subtract(re.findall(r'menuBar\.mt\("(\w+)"\)', '\n'.join(parts[QML][0])))
        keys = [r[1] for r in rows]
        base = {k for kind, k, *_ in self.rows}
        self.assertEqual(len(keys), len(set(keys)), 'keys unique')
        self.assertEqual(set(keys) & base, set(), 'a later row reuses a key of 0197')
        self.assertEqual(set(labels) - set(keys) - base, set(), 'labels with no row')
        self.assertEqual(set(keys) - set(labels), set(), 'later rows not used')
        self.assertEqual([k for k in keys if labels[k] != 1], [], 'a later row used twice')

    @unittest.skipUnless(testskip.given('SRC_TREE', 'the menus of the patched editor tree'), 'SRC_TREE not set')
    def test_tree_matches_core(self):
        with open(os.path.join(os.environ['SRC_TREE'], QML), encoding='utf-8') as f:
            tree = qml_tree(f.read())
        # the core as the tree has it: the rows of 0197 and of every later patch
        with open(os.path.join(os.environ['SRC_TREE'], 'editor/core/cindersmenus.h'), encoding='utf-8') as f:
            rows = core_rows(f.read().split('\n'))
        want = collections.defaultdict(list)
        for kind, key, parent, *_ in rows:
            if parent:
                want[parent].append((kind, key))
        for menu in sorted(set(want) | {k for k in tree if k}):
            got = tree.get(menu, [])
            if menu in DYNAMIC:
                got = [x for x in got if x[0] != 'Sep']
                exp = [x for x in want.get(menu, []) if x[0] != 'Sep']
            else:
                exp = want.get(menu, [])
            self.assertEqual(got, exp, 'menu ' + menu)
        self.assertEqual(tree.get(None, []), [], 'an entry outside the two menus')


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]] + sys.argv[1:], verbosity=1)
