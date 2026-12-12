#!/usr/bin/env python3
"""The systems that ship OFF, switched ON in the run copy of a CI server only (.github/workflows/live-testers.yml, server/README.md
"Live tester run in CI"). Never in the repository: `apply` refuses a folder inside a git checkout.

Every server config whose top-level switch reads `<TAB>enabled = false,` (one tab, the table's own field) is named here: in SWITCHES (the
live tester run may turn it on) or in KEEP_OFF with the reason it stays off even there. The test fails when a new one is in neither list, so
a new system that ships off is decided here, not forgotten.

  python3 -I tools/ci/live_switches.py list
  python3 -I tools/ci/live_switches.py check [REPO]                 every off config of the repository is named, every named file has the line
  python3 -I tools/ci/live_switches.py apply SERVER_DIR [--only all | KEY,KEY,...]

`apply` turns the first top-level `enabled = false,` of each chosen config into `enabled = true,` (a comment after it is kept), prints one line a
key (`on KEY FILE`, `already on KEY FILE`), and exits 1 when a chosen file or its line is missing. Standard library only.
"""
import os
import re
import sys

CHAOS = os.path.join('data', 'scripts', 'chaos')

# key -> (config file in data/scripts/chaos, what the run exercises once it is on)
SWITCHES = {
    'ashrite': ('ashrite_config.lua', 'Ashen Rite circles after hunt kills (O922)'),
    'soulalbum': ('soulalbum_config.lua', 'Soul Album page of the Bestiary (O930)'),
    'rarityforge': ('rarityforge_config.lua', 'Rarity Forge page of the Crafting window (O931)'),
    'trophies': ('trophies_config.lua', 'boss trophies of the Hideout (O932)'),
    'emberatlas': ('emberatlas_config.lua', 'Ember Atlas window and tree (O871 phase 3)'),
    'bargain': ('bargain_config.lua', 'Ember Pacts in rift runs (O921)'),
    'altar': ('altar_config.lua', 'Altar of Embers (O874; it acts only in a season of its mechanic)'),
    'realmwar': ('realmwar_config.lua', 'Realm War window, hooks, NPC and bosses (O864; the Frontier map swap is not installed)'),
    'ssfrace': ('ssf_race_config.lua', 'Self-Found race question and ladder (O876; asked at a login at or below level 8)'),
    'waystoneatlas': ('waystone_atlas_config.lua', 'Waystone Atlas, off for the beta (O984: the Rift Atlas is kept); the run may turn it on to keep it working'),
    'wanderingpaths': ('wandering_paths_config.lua', 'Wandering Paths: the Pathwarden, the offer, gold options and a path (O964; closed check wandering_paths)'),
}

# key -> (config file, why the live tester run keeps it off)
KEEP_OFF = {
    'bazaar': ('bazaar_config.lua', 'the bazaar lives on the website (bazaar_lib.php); the CI server has no website'),
    'playintegrity': ('playintegrity_config.lua', 'needs the Google Play Integrity setup and an Android client'),
    'betamode': ('beta_mode_config.lua', 'lifts the weekly and daily limits: the run checks the limits players get'),
    'waystoneatlas': ('waystone_atlas_config.lua', 'one atlas in the beta (O984): the run checks the Rift Atlas players get'),
}

LINE = re.compile(r'^\tenabled = (false|true),', re.M)


def configs_off(repo):
    """the config files of the repository whose top-level switch is `enabled = false,`"""
    folder = os.path.join(repo, 'server', CHAOS)
    out = []
    for name in sorted(os.listdir(folder)):
        if not name.endswith('_config.lua'):
            continue
        with open(os.path.join(folder, name), encoding='utf-8', errors='replace') as f:
            m = LINE.search(f.read())
        if m and m.group(1) == 'false':
            out.append(name)
    return out


def check(repo):
    """[problem]: an off config named nowhere, a named file without its top-level line, a key in both lists"""
    problems = []
    named = {f for f, _ in SWITCHES.values()} | {f for f, _ in KEEP_OFF.values()}
    for name in configs_off(repo):
        if name not in named:
            problems.append('%s ships off and is named neither in SWITCHES nor in KEEP_OFF of tools/ci/live_switches.py' % name)
    for key, (name, _) in sorted(list(SWITCHES.items()) + list(KEEP_OFF.items())):
        path = os.path.join(repo, 'server', CHAOS, name)
        if not os.path.isfile(path):
            problems.append('%s: no file %s' % (key, name))
            continue
        with open(path, encoding='utf-8', errors='replace') as f:
            if not LINE.search(f.read()):
                problems.append('%s: %s has no top-level "<TAB>enabled = false," or "true," line' % (key, name))
    for key in set(SWITCHES) & set(KEEP_OFF):
        problems.append('%s is in SWITCHES and in KEEP_OFF' % key)
    return problems


def in_checkout(path):
    """True when `path` is inside a git checkout (a folder up the tree holds .git): never switch the repository's own files"""
    p = os.path.abspath(path)
    while True:
        if os.path.exists(os.path.join(p, '.git')):
            return True
        up = os.path.dirname(p)
        if up == p:
            return False
        p = up


def chosen(spec):
    """the keys of --only: 'all' (or empty) is every key of SWITCHES; an unknown key or a KEEP_OFF key is an error"""
    spec = (spec or 'all').strip()
    if spec == 'all':
        return sorted(SWITCHES)
    keys = [k.strip() for k in spec.split(',') if k.strip()]
    bad = [k for k in keys if k not in SWITCHES]
    if bad:
        raise ValueError('unknown or kept-off switch: %s (keys: %s)' % (', '.join(bad), ', '.join(sorted(SWITCHES))))
    return keys


def switch_text(text):
    """(new text, state): the first top-level `enabled = false,` turned true; state 'on', 'already' or 'missing'"""
    m = LINE.search(text)
    if not m:
        return text, 'missing'
    if m.group(1) == 'true':
        return text, 'already'
    return text[:m.start()] + '\tenabled = true,' + text[m.end():], 'on'


def apply(server, keys):
    """switch each key in SERVER/data/scripts/chaos; [(key, state, file)]"""
    out = []
    for key in keys:
        name = SWITCHES[key][0]
        path = os.path.join(server, CHAOS, name)
        if not os.path.isfile(path):
            out.append((key, 'missing', name))
            continue
        with open(path, encoding='utf-8', errors='surrogateescape', newline='') as f:
            text = f.read()
        new, state = switch_text(text)
        if state == 'on':
            with open(path, 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
                f.write(new)
        out.append((key, state, name))
    return out


def main(argv):
    if not argv or argv[0] not in ('list', 'check', 'apply'):
        print(__doc__)
        return 2
    if argv[0] == 'list':
        for key, (name, what) in sorted(SWITCHES.items()):
            print('switch  %-13s %-26s %s' % (key, name, what))
        for key, (name, why) in sorted(KEEP_OFF.items()):
            print('off     %-13s %-26s %s' % (key, name, why))
        return 0
    if argv[0] == 'check':
        repo = argv[1] if len(argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
        problems = check(repo)
        for p in problems:
            print('FAIL ' + p)
        if not problems:
            print('ok: %d switches, %d kept off' % (len(SWITCHES), len(KEEP_OFF)))
        return 1 if problems else 0
    if len(argv) < 2:
        print('apply SERVER_DIR [--only all | KEY,...]', file=sys.stderr)
        return 2
    server = argv[1]
    spec = 'all'
    rest = argv[2:]
    if rest[:1] == ['--only'] and len(rest) >= 2:
        spec = rest[1]
    elif rest:
        print('unknown option %s' % rest[0], file=sys.stderr)
        return 2
    if not os.path.isdir(os.path.join(server, CHAOS)):
        print('no %s: not an installed server folder' % os.path.join(server, CHAOS), file=sys.stderr)
        return 2
    if in_checkout(server):
        print('%s is inside a git checkout: the switches go on in a run copy only, never in the repository' % server, file=sys.stderr)
        return 2
    try:
        keys = chosen(spec)
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 2
    rc = 0
    for key, state, name in apply(server, keys):
        print('%s %s %s' % ({'on': 'on', 'already': 'already on', 'missing': 'MISSING'}[state], key, name))
        if state == 'missing':
            rc = 1
    return rc


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
