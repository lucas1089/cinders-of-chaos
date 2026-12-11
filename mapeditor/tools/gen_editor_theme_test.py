#!/usr/bin/env python3
"""Tests of gen_editor_theme.py: the map editor's Cinders UI (patch 0350) follows the client's design tokens.

usage: python3 -I mapeditor/tools/gen_editor_theme_test.py
"""
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_editor_theme as G  # noqa: E402

KIT = G.kit_values()
TOK = dict(KIT['TOKENS'])


def patch_text():
    with open(G.PATCH, encoding='utf-8') as f:
        return f.read()


def gaps_text():
    with open(G.THEME_PATCHES[1], encoding='utf-8') as f:
        return f.read()


def added_files(text):
    """Added lines of the patch per file: {path: [line, ...]}."""
    out, cur = {}, None
    for line in text.splitlines():
        if line.startswith('+++ b/'):
            cur = line[6:]
            out[cur] = []
        elif cur and line.startswith('+') and not line.startswith('+++'):
            out[cur].append(line[1:])
    return out


class Tokens(unittest.TestCase):
    def test_reads_the_kit(self):
        self.assertEqual(TOK['accent'], '#ec8233')
        self.assertIn(('m', 12), KIT['SPACE'])
        self.assertTrue(any(n == 'titleBar' for n, _d, _m in KIT['SIZES']))

    def test_check_passes(self):
        self.assertEqual(G.main(['--check']), 0)

    def test_js_carries_every_token_in_qt_order(self):
        js = G.tokens_in_patch(patch_text())
        for name, value in KIT['TOKENS']:
            h = value.lstrip('#').lower()
            qt = '#' + h[6:] + h[:6] if len(h) == 8 else '#' + h
            self.assertIn('"%s": "%s",' % (name, qt), js)
        self.assertIn('var style = "cinders";', js)
        for k, v in KIT['SPACE']:
            self.assertIn('%s: %d' % (k, v), js)

    def test_drift_is_caught(self):
        """A token change makes the patch's file stale: --check would fail."""
        kit = dict(KIT)
        kit['TOKENS'] = [(k, '#ff8000' if k == 'accent' else v) for k, v in KIT['TOKENS']]
        lits = G.theme_literals()
        self.assertNotEqual(G.render(lits, kit), G.tokens_in_patch(patch_text()))

    def test_replace_round_trip(self):
        text = patch_text()
        js = G.tokens_in_patch(text)
        self.assertEqual(G.replace_tokens(text, js), text)
        other = G.replace_tokens(text, js + 'var extra = 1;\n')
        self.assertEqual(G.tokens_in_patch(other), js + 'var extra = 1;\n')
        self.assertRegex(other, r'@@ -0,0 \+1,%d @@' % (len(js.splitlines()) + 1))


class Roles(unittest.TestCase):
    def m(self, lit):
        return G.map_literal(lit, TOK)

    def test_meanings(self):
        self.assertEqual(self.m('#C79A3B'), TOK['accent'])          # the gray style's primary -> ember
        self.assertEqual(self.m('#1f6feb'), TOK['accent'])          # the dark style's selection -> ember
        self.assertEqual(self.m('#4A3A1F'), TOK['surface.selected'])
        self.assertEqual(self.m('#f85149'), TOK['danger.text'])
        self.assertEqual(self.m('#3fb950'), TOK['success'])
        self.assertEqual(self.m('#f0a020'), TOK['warning'])
        self.assertEqual(self.m('#58a6ff'), TOK['info'])

    def test_neutrals_follow_lightness(self):
        greys = ['#0d1117', '#202020', '#262626', '#303030', '#505050', '#8b949e', '#c9d1d9', '#ffffff']
        out = [G.lstar(self.m(g)[1:]) for g in greys]
        self.assertEqual(out, sorted(out))
        self.assertEqual(self.m('#c9d1d9'), TOK['text.primary'])
        self.assertEqual(self.m('#8b949e'), TOK['text.muted'])
        self.assertEqual(self.m('#0d1117'), TOK['surface.inset'])
        self.assertEqual(self.m('#202020'), TOK['surface.base'])

    def test_qt_alpha_kept(self):
        self.assertEqual(self.m('#e6161b22'), '#e6' + TOK['surface.base'][1:])
        self.assertEqual(self.m('#99000000'), '#a0000000')         # the modal dim is the scrim token
        self.assertIsNone(self.m('#00000000'))                      # fully clear stays clear
        self.assertEqual(self.m('#1f6feb44'), '#44' + TOK['accent'][1:])

    def test_data_colours_kept(self):
        for lit in ('#ff0000', '#00ff00', '#a371f7', '#ff4fd8', '#7fbf7f'):
            self.assertIsNone(self.m(lit), lit)

    def test_short_form(self):
        self.assertEqual(G.map_key('#DDD'), '#dddddd')
        self.assertEqual(self.m('#ddd'), TOK['text.primary'])


class Patch(unittest.TestCase):
    def test_every_wrapped_literal_maps(self):
        """A literal is wrapped only where Cinders UI changes it, and the table holds it."""
        js = G.tokens_in_patch(patch_text())
        lits = set(G.map_key(x) for x in G.theme_literals())
        self.assertGreater(len(lits), 100)
        for lit in lits:
            out = G.map_literal(lit, TOK)
            self.assertIsNotNone(out, lit)
            self.assertIn('"%s": "%s",' % (lit, out), js)

    def test_files_import_the_theme(self):
        files = added_files(patch_text())
        for path, lines in files.items():
            if not path.endswith('.qml'):
                continue
            body = '\n'.join(lines)
            if 'CindersTheme.' in body:
                self.assertRegex(body, r'import "[./a-z]*themes/cinders/CindersTheme\.js" as CindersTheme|'
                                       r'import "\.\./\.\./cinders/CindersTheme\.js" as CindersTheme|'
                                       r'import "\.\./cinders/CindersTheme\.js" as CindersTheme', path)

    def test_style_registered(self):
        files = added_files(patch_text())
        cpp = '\n'.join(files['editor/core/uitheme.cpp'])
        self.assertIn('QStringLiteral("cinders")', cpp)
        self.assertIn('"Cinders UI"', cpp)
        self.assertIn('ui/cindersStyleV1', cpp)
        cmake = '\n'.join(files['cmake/QmlFiles.cmake'])
        self.assertIn('editor/qml/themes/cinders/CindersTheme.js', cmake)
        self.assertIn('editor/qml/themes/cinders/CindersTokens.js', cmake)

    def test_gray_family_includes_cinders(self):
        """Every gray style check of the QML also takes Cinders UI, so it gets the flat gray layout."""
        text = patch_text()
        old = re.findall(r'^-.*Backend\.uiTheme\.style === "gray-dark".*$', text, re.M)
        self.assertGreater(len(old), 30)
        for line in re.findall(r'^\+.*Backend\.uiTheme\.style === "gray-dark".*$', text, re.M):
            self.assertIn('Backend.uiTheme.style === "cinders"', line)

    def test_dialog_layout(self):
        files = added_files(patch_text())
        dlg = '\n'.join(files['editor/qml/style/DmeDialog.qml'])
        self.assertIn('CindersTheme.space.m', dlg)                  # 12 px window padding
        self.assertIn('CindersTheme.size.titleBar', dlg)            # 28 px title bar
        self.assertIn('Popup.CloseOnEscape', dlg)                   # close control only where Esc closes
        conf = '\n'.join(files['editor/qml/style/DmeConfirmDialog.qml'])
        self.assertIn('Qt.RightToLeft', conf)                       # primary rightmost, Cancel left of it


class Gaps(unittest.TestCase):
    """Patch 0351: the gaps a Wine test of 0350 found."""

    def test_literals_of_0351_are_in_the_table(self):
        js = G.tokens_in_patch(patch_text())
        lits = set(G.map_key(x) for x in G.wrapped_literals(gaps_text()))
        self.assertIn('#4a9fc2', lits)                              # Find Item's accent, wrapped now
        for lit in lits:
            self.assertIn('"%s": "%s",' % (lit, G.map_literal(lit, TOK)), js)
        self.assertEqual(G.map_literal('#4a9fc2', TOK), TOK['accent'])

    def test_fluent_roles(self):
        """Colors.c(key) answers from the fluent table in Cinders UI: every role of the palette is named."""
        js = G.tokens_in_patch(patch_text())
        keys = [k for k, _n in G.FLUENT]
        self.assertEqual(len(keys), len(set(keys)))
        for key, name in G.FLUENT:
            self.assertIn(name, TOK, key)
            self.assertIn('    %s: "%s",' % (key, G.token_qt(TOK, name)), js)
        fluent = dict(G.FLUENT)
        self.assertEqual(fluent['accent'], 'accent')
        self.assertEqual(fluent['selected'], 'surface.selected')
        self.assertEqual(fluent['toolbar'], 'surface.title')
        files = added_files(gaps_text())
        colors = '\n'.join(files['editor/qml/themes/fluent/Colors.js'])
        self.assertIn('CindersTheme.f(key)', colors)
        theme = '\n'.join(files['editor/qml/themes/cinders/CindersTheme.js'])
        self.assertIn('Tokens.fluent[key]', theme)
        self.assertIn('function accentIfDefault', theme)

    def test_routers_and_layout(self):
        files = added_files(gaps_text())
        self.assertIn('editor/qml/style/DmeProgressBar.qml', files)
        self.assertIn('editor/qml/style/CindersStockStyle.qml', files)
        cmake = '\n'.join(files['cmake/QmlFiles.cmake'])
        self.assertIn('editor/qml/style/DmeProgressBar.qml', cmake)
        self.assertIn('editor/qml/style/CindersStockStyle.qml', cmake)
        self.assertIn('ToolTip.toolTip', '\n'.join(files['editor/qml/style/CindersStockStyle.qml']))
        self.assertIn('DmeProgressBar {', '\n'.join(files['editor/qml/dialogs/ScenarioDialog.qml']))
        self.assertIn('CindersStockStyle {}', '\n'.join(files['editor/qml/EditorScene.qml']))
        props = '\n'.join(files['editor/qml/dialogs/MapPropertiesDialog.qml'])
        self.assertIn('Qt.RightToLeft', props)
        prefs = '\n'.join(files['editor/qml/dialogs/PreferencesDialog.qml'])
        self.assertIn('sequence: "Escape"', prefs)
        self.assertIn('Keys.onEscapePressed', prefs)
        self.assertIn('accentIfDefault', '\n'.join(files['editor/qml/controllers/MapViewSettings.qml']))
        self.assertIn('viewSlots', '\n'.join(files['editor/qml/themes/github/GithubEditorToolBar.qml']))
        self.assertIn('statusRight.x', '\n'.join(files['editor/qml/components/MapWorkspace.qml']))
        self.assertIn('recentButtons', '\n'.join(files['editor/qml/components/QuickPaletteBar.qml']))


if __name__ == '__main__':
    unittest.main()
