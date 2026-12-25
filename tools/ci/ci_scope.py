#!/usr/bin/env python3
"""CI scope on pull requests (O799): which jobs and steps of ci.yml a pull request needs, from its changed files.

On a push to main and on a manual run every job and every step runs (the scope job says `full`). On a pull request
the scope job lists the files the pull request changes and this script maps each one to what must run:

  - a job token (server-tests, art, native, checks, live-pair): the whole job, every step of it (checks also runs
    models, audits, areaplan, campaign-audit and mapeditor, the balance models, audits, area planner, campaign world
    audit and map editor C++ tests split out of it; art also runs art-sprites, the second half of its sprite checks);
  - an area token (website, android, desktop, launcher, news): only the steps of a job whose `if:` names that area
    (`contains(env.CI_AREAS, ' website ')`), plus the quick steps;
  - FULL: everything, as on main;
  - nothing (docs and plain text): only the quick steps of the checks job (the names check, the merge conflict marker
    grep, the run block rule and this script's own test).

The first rule of RULES that matches a path wins. A path no rule names runs EVERYTHING. So do the workflows, tools/,
CLAUDE.md, docs/CREDITS.md (it generates the credits files of the client, the website and Unity) and every shared
generator. A docs file a check reads is not plain text: it runs the jobs of that check.

A pull request runs in full anyway when it carries the label `ci-full`, or `[ci full]` stands in its title, its body or
the message of its head commit (read at the push that starts the run).

  python3 -I tools/ci/ci_scope.py --files CHANGED.txt [--event pull_request] [--force-text TEXT] [--labels "a b"]
                                  [--github-output FILE] [--summary FILE]
  python3 -I tools/ci/ci_scope.py --explain PATH...    (the rule and the tokens of each path)

The jobs read the outputs as `needs.scope.outputs.<name>`: one 'true' / 'false' per job (server_tests, art, native,
checks, models, audits, areaplan, campaign_audit, mapeditor, live_pair, art_sprites: the job runs at all), one per job with `_all` (every step of it), `areas` (' website android ', with
spaces round each name for `contains`), `full` and `reason`. ci_scope_test.py holds the table to ci.yml.
"""
import argparse
import re
import sys

FULL = 'FULL'
JOBS = ('server-tests', 'art', 'native', 'checks', 'models', 'audits', 'areaplan', 'campaign-audit', 'mapeditor', 'live-pair', 'art-sprites')
AREAS = ('website', 'android', 'desktop', 'launcher', 'news')
# the areas whose steps a job holds: a job runs on a pull request when it runs whole or one of these areas is asked
JOB_AREAS = {
    'server-tests': (),
    'art': ('website', 'desktop', 'launcher'),
    'native': ('android', 'desktop', 'launcher'),
    'checks': AREAS,
    'models': (),
    'audits': (),
    'areaplan': (),
    'campaign-audit': (),
    'mapeditor': (),
    'live-pair': (),
    'art-sprites': (),
}
# the checks job always runs on a pull request: it holds the quick steps
ALWAYS = ('checks',)
# models, audits, areaplan, campaign-audit and mapeditor hold steps split out of checks: they run whenever checks runs whole, so the rules name checks only
FOLLOWS = {'models': 'checks', 'audits': 'checks', 'areaplan': 'checks', 'campaign-audit': 'checks', 'mapeditor': 'checks',
           'art-sprites': 'art'}   # art-sprites: the second half of the sprite checks of art (4 cores a job), runs when art runs whole
FORCE_LABEL = 'ci-full'
FORCE_TOKEN = '[ci full]'

GAME = ('server-tests', 'art', 'checks', 'live-pair')   # server and client files the native job does not read

# (globs, tokens, why). `**` matches across folders, `*` within one folder name only. First match wins.
RULES = [
    # everything: the CI itself, shared tools and generators, the project rules, the credits source
    (('.github/**',), (FULL,), 'workflows'),
    (('tools/**',), (FULL,), 'shared tools and CI scripts'),
    (('CLAUDE.md',), (FULL,), 'project rules'),
    (('docs/CREDITS.md',), (FULL,), 'credits source of the client, website and Unity files'),
    # docs files a check reads
    (('docs/CLASSES.md', 'docs/BETA.md', 'docs/HUNT_TRANSITIONS.md', 'docs/HUNT_BANDS.md', 'docs/HUNT_AUDIT.md',
      'docs/SPELL_UPGRADES.md', 'docs/ROTEIRO_QUEST_PRINCIPAL.md'),
     ('server-tests', 'checks'), 'docs read by server tests and checks'),
    (('docs/ADMIN_APP.md', 'docs/PAYMENTS.md'), ('desktop',), 'docs read by the desktop admin app'),
    (('docs/PROMO.md',), ('website',), 'docs read by the website promo tools'),
    (('docs/legal/**',), ('website', 'server-tests'), 'legal texts, read by the site and its server tests'),
    (('docs/SPRITE_STYLE.md',), ('art',), 'docs read by style_check.py'),
    (('docs/SPELL_VIDEO_AUDIT.md',), ('art',), 'docs read by spells_video_test.py'),
    (('docs/FIGURAS_MAGIAS_F2.md',), ('art',), 'the exception table new_spell_craft.py check reads'),
    (('docs/UI_DESIGN_SYSTEM.md',), ('art',), 'the token tables gen_ui_kit_test.py reads'),
    (('docs/BETA_READINESS.md',), ('checks',), 'the commands and numbers loadtest_live_test.py reads'),
    (('ROADMAP.md',), ('news',), 'read by the news page check (gen_changelog.py: the ROADMAP row of each entry)'),
    (('README.md',), ('website',), 'read by the website tests'),
    # plain text: the quick steps only
    (('docs/*.md', 'docs/**/*.md', '*.md', '.claude/**/*.md'), (), 'docs and plain text'),
    # the parts of the repository
    (('android/**',), ('android',), 'Android admin app'),
    (('desktop/**',), ('desktop',), 'desktop admin app'),
    # the launcher icon is read by check_pe_icon_test.py inside a checks step that needs Pillow from an earlier step
    (('launcher/assets/**',), ('launcher', 'checks'), 'launcher art, read by client tool tests'),
    (('launcher/**',), ('launcher',), 'game launcher'),
    (('crates/**',), ('desktop', 'launcher'), 'shared Rust crates'),
    # gen_sprite_images.py is the outfit composer of art tools, the spectator and the live pair checks too
    (('website/tools/**',), ('website', 'art', 'live-pair'), 'website tools'),
    # server tests read pages and libraries of the site (legal, Discord, payments, guides)
    (('website/overlay/**', 'website/setup/**'), ('website', 'server-tests'), 'website pages, read by server tests'),
    (('website/**',), ('website',), 'website'),
    # out of CI (O842, O843, owner 2026-12-02): the Unity client and the Android game client, quick steps only
    (('unity/**',), (), 'Unity client, out of CI'),
    (('client/android/**',), (), 'Android game client, out of CI'),
    (('mapeditor/tools/group_by_look*',), ('checks', 'art'), 'map editor look groups, tested in art-sprites'),
    (('mapeditor/**',), ('checks',), 'map editor'),
    # what the native job reads in server/ and client/ (C++ headers, vectors, fuzz, key tools): everything
    (('server/src-patches/**', 'server/services/**', 'server/tools/*.cpp', 'server/tools/*.h', 'server/tools/fuzz/**',
      'server/tools/netfuzz*', 'server/tools/rsa_key*', 'server/tools/proxyprotocol*', 'server/tools/proxyprotocol*/**',
      'server/tools/*bench*', 'server/tools/packet_compress*'),
     (FULL,), 'engine patches and the native tests of server/tools'),
    (('client/base-patches/**', 'client/overlay/src/**', 'client/tools/*.cpp', 'client/tools/*.h',
      'client/tools/chaos*', 'client/tools/*_patch_test.py', 'client/tools/set_rsa_key*', 'client/tools/ticket_vector*',
      'client/tools/gen_module_hashes*', 'client/tools/*bench*', 'client/tools/creaturehit*',
      'client/tools/sprites/drawn_wings/**', 'client/overlay/modules/game_chaosguard/**'),
     (FULL,), 'client base patches, engine sources and the native tests of client/tools'),
    # chaos-ctl.sh: check_desktop_commands.py holds the desktop app's table to it (a native step)
    (('server/deploy/chaos-ctl.sh',), GAME + ('desktop',), 'admin commands, also read by the desktop app check'),
    # the rest of server/ and client/: every job but native
    (('server/data/**', 'server/tests/**', 'server/sql/**', 'server/tools/**', 'server/deploy/**', 'server/README.md'),
     GAME, 'server data, Lua, tests, tools and deploy scripts'),
    (('client/overlay/**', 'client/tools/**', 'client/MANIFEST.md', 'client/BASE.md'),
     GAME, 'client modules, data and tools'),
    (('server/**', 'client/**'), (FULL,), 'other server and client files'),
]


_RE = {}


def _regex(glob):
    """`**/` any folders (none too), `**` anything, `*` and `?` inside one folder name."""
    if glob not in _RE:
        out = []
        i = 0
        while i < len(glob):
            if glob.startswith('**/', i):
                out.append('(?:.*/)?')
                i += 3
            elif glob.startswith('**', i):
                out.append('.*')
                i += 2
            elif glob[i] == '*':
                out.append('[^/]*')
                i += 1
            elif glob[i] == '?':
                out.append('[^/]')
                i += 1
            else:
                out.append(re.escape(glob[i]))
                i += 1
        _RE[glob] = re.compile(''.join(out) + r'\Z')
    return _RE[glob]


def match(path, glob):
    return bool(_regex(glob).match(path))


def rule_of(path):
    """(tokens, why) of the first rule that names the path; a path no rule names runs everything."""
    for globs, tokens, why in RULES:
        if any(match(path, g) for g in globs):
            return tuple(tokens), why
    return (FULL,), 'no rule names it'


def forced(text, labels):
    return FORCE_LABEL in (labels or '').split() or FORCE_TOKEN in (text or '').lower()


def scope(files, event='pull_request', force_text='', labels=''):
    """{'full': bool, 'reason': str, 'jobs': {job: runs}, 'all': {job: every step}, 'areas': [area], 'paths': [...]}"""
    files = [f.strip() for f in files if f.strip()]
    tokens = set()
    paths = []
    reason = ''
    if event != 'pull_request':
        tokens.add(FULL)
        reason = '%s: the full suite' % event
    elif forced(force_text, labels):
        tokens.add(FULL)
        reason = 'forced full run (%s or %s)' % (FORCE_LABEL, FORCE_TOKEN)
    for f in files:
        t, why = rule_of(f)
        paths.append((f, t, why))
        tokens.update(t)
    full = FULL in tokens
    if full and not reason:
        reason = 'full: ' + ', '.join(sorted({'%s (%s)' % (f, why) for f, t, why in paths if FULL in t})[:5])
    areas = [a for a in AREAS if full or a in tokens]
    every = {j: full or j in tokens or FOLLOWS.get(j) in tokens for j in JOBS}
    runs = {j: every[j] or j in ALWAYS or any(a in tokens for a in JOB_AREAS[j]) for j in JOBS}
    if not reason:
        reason = 'scoped: ' + (', '.join(sorted(tokens)) if tokens else 'quick steps only')
    return {'full': full, 'reason': reason, 'jobs': runs, 'all': every, 'areas': areas, 'paths': paths}


def outputs(s):
    """The key=value lines of $GITHUB_OUTPUT."""
    out = ['full=%s' % str(s['full']).lower()]
    for j in JOBS:
        key = j.replace('-', '_')
        out.append('%s=%s' % (key, str(s['jobs'][j]).lower()))
        out.append('%s_all=%s' % (key, str(s['all'][j]).lower()))
    out.append('areas= %s ' % ' '.join(s['areas']))
    out.append('reason=%s' % s['reason'].replace('\n', ' '))
    return out


def describe(s):
    """A short table of what runs, for the log and the step summary."""
    lines = ['CI scope: %s' % s['reason'], '', '| job | runs | steps |', '|---|---|---|']
    for j in JOBS:
        if not s['jobs'][j]:
            steps = '-'
        elif s['all'][j]:
            steps = 'all'
        else:
            names = [a for a in s['areas'] if a in JOB_AREAS[j]]
            steps = 'quick' + ''.join(' + ' + a for a in names) if j in ALWAYS else ' + '.join(names)
        lines.append('| %s | %s | %s |' % (j, 'yes' if s['jobs'][j] else 'skipped', steps))
    if s['paths']:
        lines += ['', '%d changed files' % len(s['paths'])]
        shown = s['paths'][:40]
        lines += ['- %s: %s' % (f, ', '.join(t) if t else 'quick') for f, t, why in shown]
        if len(s['paths']) > len(shown):
            lines.append('- ... %d more' % (len(s['paths']) - len(shown)))
    return lines


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--files', help='file with one changed path per line')
    ap.add_argument('--event', default='pull_request')
    ap.add_argument('--force-text', default='', help='PR title, body and head commit message')
    ap.add_argument('--labels', default='', help='PR label names, space separated')
    ap.add_argument('--github-output')
    ap.add_argument('--summary')
    ap.add_argument('--explain', nargs='+', metavar='PATH')
    a = ap.parse_args(argv)
    if a.explain:
        for p in a.explain:
            t, why = rule_of(p)
            print('%s: %s (%s)' % (p, ', '.join(t) if t else 'quick', why))
        return 0
    files = []
    if a.files:
        with open(a.files, encoding='utf-8') as fh:
            files = fh.read().split('\n')
    s = scope(files, a.event, a.force_text, a.labels)
    text = describe(s)
    print('\n'.join(text))
    if a.github_output:
        with open(a.github_output, 'a', encoding='utf-8') as fh:
            fh.write('\n'.join(outputs(s)) + '\n')
    if a.summary:
        with open(a.summary, 'a', encoding='utf-8') as fh:
            fh.write('\n'.join(text) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
