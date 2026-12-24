#!/usr/bin/env python3
"""Test of tools/install_all.py keep_switch: an update copies beta_mode_config.lua but keeps the installed `enabled` value
(chaos-ctl.sh beta-mode, the admin app), so a deploy never turns beta test mode off or on by itself.

Run: python3 -I server/tools/install_all_keepswitch_test.py (standard library only)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_all as I  # noqa: E402

failed = 0


def check(ok, what):
    global failed
    if not ok:
        failed += 1
        print('FAIL ' + what)


KEY = 'scripts/chaos/beta_mode_config.lua'
repo = open(os.path.join(I.REPO_DATA, KEY), encoding='utf-8').read()
check(KEY in I.KEEP_SWITCH, 'the file is in KEEP_SWITCH')
check('\n\tenabled = false,' in repo, 'the repo file ships the switch off')
on = repo.replace('\tenabled = false,', '\tenabled = true,', 1)
check(I.keep_switch(KEY, repo, on) == on, 'installed on stays on after a copy of the repo file')
check(I.keep_switch(KEY, repo, repo) == repo, 'installed off stays off')
check(I.keep_switch(KEY, repo, None) == repo, 'first install: the repo value')
check(I.keep_switch(KEY, on, repo) == repo, 'the installed value wins over the repo value')
newer = repo + '-- a newer comment\n'
check(I.keep_switch(KEY, newer, on) == newer.replace('\tenabled = false,', '\tenabled = true,', 1),
      'new repo text with the installed switch')
check(I.keep_switch('scripts/chaos/other.lua', repo, on) == repo, 'other files are copied as they are')
# O686 phase 8 (live pass): the Forms and the awakening read data/spells/forms.csv and awakened.csv at run time (chaos_spell_forms.lua,
# chaos_spell_awakening.lua) and the files step never copied them: on a server the tables were empty and no Form or awakening existed
import tempfile
with tempfile.TemporaryDirectory() as tmp:
    data = os.path.join(tmp, 'data')
    os.makedirs(os.path.join(data, 'spells'))
    ok, lines, warn = I.step_files(tmp, data, {'dry': False})
    check(ok, 'the files step runs on an empty data folder')
    for name in ('forms.csv', 'awakened.csv'):
        dst = os.path.join(data, 'spells', name)
        check(os.path.isfile(dst), name + ' is copied to data/spells')
        check(os.path.isfile(dst) and open(dst, 'rb').read() == open(os.path.join(I.REPO_DATA, 'spells', name), 'rb').read(), name + ' is the repo file')
    others = sorted(n for n in os.listdir(os.path.join(data, 'spells')) if os.path.isfile(os.path.join(data, 'spells', n)))
    check(others == ['awakened.csv', 'forms.csv'], 'only the two run time tables are copied from data/spells, not the 30 catalogs of the tools: ' + str(others))
# the learned rows of renamed and retired spells: the spells step leaves their SQL in the server folder, so the sql step of another
# process (chaos_kit_update.sh runs --no-sql, then --only sql) finds it
with tempfile.TemporaryDirectory() as tmp:
    data = os.path.join(tmp, 'data')
    os.makedirs(data)
    os.makedirs(os.path.join(tmp, 'work'))

    def fake_tool(cmd, name, **kw):
        if '--sql' in cmd:
            with open(cmd[cmd.index('--sql') + 1], 'w', encoding='utf-8') as f:
                f.write("DELETE FROM player_spells WHERE name = 'Old';\n")
        return True, []
    I.run_tool, I.unregistered_spell_fragments, I.unknown_monster_spells = fake_tool, lambda d: [], lambda d: []
    before = [os.path.basename(p) for p in I.sql_files({'server': tmp})]
    check(before[0] == 'chaos.sql' and I.RENAME_SQL not in before, 'no spells step yet: the files of server/sql alone')
    ok, lines, warn = I.step_spells(tmp, data, {'tmp': os.path.join(tmp, 'work'), 'server': tmp})
    kept = os.path.join(data, I.RENAME_SQL)
    check(ok and os.path.isfile(kept) and 'DELETE FROM player_spells' in open(kept).read(), 'the spells step keeps the SQL in data/')
    check(I.sql_files({'server': tmp})[-1] == kept, 'a later --only sql runs it, last: ' + str(I.sql_files({'server': tmp})[-1]))
check([os.path.basename(h) for h in I.class_hooks()] == ['install_class_ascension.py'],
      'the class hook runs the class installers, never their tests: %s' % [os.path.basename(h) for h in I.class_hooks()])
if failed:
    sys.exit(1)
print('install_all_keepswitch_test: ok')
