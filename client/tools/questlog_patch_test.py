#!/usr/bin/env python3
"""Guard for client base patch 0263: the campaign's quest lines in the Quest Log (owner 2026-12-18, "questline não aparece
aqui"; client/BASE.md "0263").

Checks on the patch text: it is the only patch numbered 0263, it touches only mods/game_questlog/questlog.lua, every hunk
has as many leading as trailing context lines, and it adds the parts the overlay relies on: the list reads
game_goals campaignQuestLines, show asks requestCampaign, refreshCampaign exists (game_goals calls it), a campaign line
draws its own missions (no requestQuestLine) and turns its tracker box off, the empty state counts both kinds of lines,
and onTrackQuest leaves a mission without a server id alone. It also checks the overlay side: game_goals defines
campaignQuestLines, requestCampaign and calls refreshCampaign, and every tr() key the patch adds has a pt-BR entry.
Run: python3 -I client/tools/questlog_patch_test.py (standard library)."""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CLIENT = os.path.join(HERE, '..')
PATCHES = os.path.join(CLIENT, 'base-patches')
NAME = '0263-questlog-campaign-lines.patch'
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


def read(*parts):
    with open(os.path.join(CLIENT, *parts), encoding='utf-8') as fh:
        return fh.read()


files = sorted(f for f in os.listdir(PATCHES) if f.endswith('.patch'))
check([f for f in files if f.startswith('0263-')] == [NAME], 'one patch numbered 0263')
text = read('base-patches', NAME)
touched = re.findall(r'^\+\+\+ b/(\S+)', text, re.M)
check(touched == ['mods/game_questlog/questlog.lua'], 'files: %r' % touched)

for hunk in re.split(r'^@@ .*@@.*$', text, flags=re.M)[1:]:
    lines = [l for l in hunk.split('\n') if l != '' and not l.startswith('---') and not l.startswith('+++')]
    lines = [l for l in lines if l[:1] in (' ', '+', '-')]
    lead = 0
    while lead < len(lines) and lines[lead].startswith(' '):
        lead += 1
    trail = 0
    while trail < len(lines) and lines[-1 - trail].startswith(' '):
        trail += 1
    check(lead == trail, 'symmetric hunk context (%d / %d)' % (lead, trail))

added = '\n'.join(l[1:] for l in text.splitlines() if l.startswith('+') and not l.startswith('+++'))
removed = '\n'.join(l[1:] for l in text.splitlines() if l.startswith('-') and not l.startswith('---'))
after = '\n'.join(l[1:] for l in text.splitlines() if l[:1] in (' ', '+') and not l.startswith('+++'))
for what, needle in [
    ('the list reads the campaign', 'goals.campaignQuestLines'),
    ('show asks for a fresh state', 'goals.requestCampaign'),
    ('game_goals can redraw it', 'function refreshCampaign()'),
    ('a campaign line draws its missions', 'showCampaignMissions(selected.campaignMissions)'),
    ('its tracker box is off', 'trackerButton:setEnabled(false)'),
    ('the empty state counts both', 'emptyState:setVisible(#allQuests == 0)'),
    ('no tracking without a server id', 'not selectedWidget.missionId'),
]:
    check(needle in added, what)
check('emptyState:setVisible(#questsData == 0)' in removed, 'the old empty test goes')
# requestQuestLine stays for the server's lines, after the campaign branch
check('g_game.requestQuestLine(selected.questId)' in after, 'the server lines still ask the server')
check(after.find('showCampaignMissions(selected.campaignMissions)') < after.find('g_game.requestQuestLine(selected.questId)'),
      'a campaign line returns before asking the server')

goals = read('overlay', 'modules', 'game_goals', 'goals.lua')
check('\nfunction campaignQuestLines()' in goals, 'game_goals.campaignQuestLines')
check('\nfunction requestCampaign()' in goals, 'game_goals.requestCampaign')
check('ql.refreshCampaign' in goals, 'game_goals tells the Quest Log when the state comes')
check('function V.mqQuestLines(' in read('overlay', 'modules', 'game_goals', 'goalsview.lua'), 'GoalsView.mqQuestLines')

pt = read('overlay', 'modules', 'client_chaos_locale', 'pt_br.lua')
for key in re.findall(r'tr\("((?:[^"\\]|\\.)*)"\)', added) + re.findall(r"tr\('((?:[^'\\]|\\.)*)'\)", added):
    check(('["%s"] =' % key.replace("\\'", "'")) in pt, 'pt-BR: ' + key)

if fails:
    print('questlog_patch_test: %d failed' % fails)
    sys.exit(1)
print('questlog_patch_test: OK')
