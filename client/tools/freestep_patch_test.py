#!/usr/bin/env python3
"""Guard for client base patch 0250: continuous walking, "freestep" (O1003).

The patch adds src/client/chaosfreestep.h (pure, tested by client/tools/chaosfreestep_test.cpp) and wires it into
LocalPlayer (canWalk, preWalk, updateWalk, stopWalk, stopAutoWalk) and Game (walk, autoWalk), with the option
"Continuous walking" (chaosFreestep, default on) in Options > Controls. This test reads the patch text and checks that
  * it is the only patch numbered 0250 and touches only its files,
  * the only removed line is Game::walk's stock retry time, which now reads the freestep gate when the option is on,
  * canWalk asks the gate after the lock and paralyze checks and only with the option on (off is the stock walk),
  * a key step records its send for the next gate before the walk packet, the gate reads the engine's step time
    (Creature::getStepDuration) and never the server-side numbers of its own,
  * a clicked path is still one path command (sendAutoWalk untouched), handed to the client for its predicted steps,
  * stopWalk (refused step, teleport) clears the predicted steps, the 0190 carry stays out of the own character's steps,
  * Creature::m_position is never written (base patch 0242 compares it with the map centre), map.cpp is not touched,
  * the option: dataset.lua chaosFreestep value true with g_game.setChaosFreestep, the Lua binding, a checkbox in
    controls.otui, Reset keeps it on, the pt-BR of both texts in client_chaos_locale,
  * no later patch removes one of its lines,
and applies the patch to a tree rebuilt from its own context with patch -p1 --fuzz=0. With BASE_TREE=<client source root
with 0001-0249 applied> it also runs patch --dry-run on the real tree (client/BASE.md "0250").
Run: python3 -I client/tools/freestep_patch_test.py (standard library only)."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHES = os.path.join(HERE, '..', 'base-patches')
PT_BR = os.path.join(HERE, '..', 'overlay', 'modules', 'client_chaos_locale', 'pt_br.lua')
NAME = '0250-continuous-walking.patch'
FILES = ['mods/client_settings/classes/dataset.lua', 'mods/client_settings/options/controls.otui',
         'mods/client_settings/settings.lua', 'src/client/chaosfreestep.h', 'src/client/game.cpp',
         'src/client/game.h', 'src/client/localplayer.cpp', 'src/client/localplayer.h',
         'src/client/luafunctions_client.cpp']
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


def hunks(text):
    out, cur, old, new = {}, None, None, None
    for line in text.splitlines():
        if line.startswith('+++ b/'):
            cur = line[6:].split()[0]
            out[cur] = []
            old = new = None
        elif line.startswith('@@'):
            old, new = [], []
            out[cur].append((old, new))
        elif old is not None and cur and not line.startswith('--- ') and not line.startswith('diff '):
            if line.startswith('-'):
                old.append(line[1:])
            elif line.startswith('+'):
                new.append(line[1:])
            elif line.startswith(' ') or line == '':
                old.append(line[1:])
                new.append(line[1:])
    return out


def added(h, f):
    return '\n'.join('\n'.join(n) for _, n in h.get(f, []))


files = sorted(f for f in os.listdir(PATCHES) if f.endswith('.patch'))
check([f for f in files if f.startswith('0250-')] == [NAME], 'one patch numbered 0250')
text = open(os.path.join(PATCHES, NAME), encoding='utf-8').read()
body = text[text.index('diff --git'):]
touched = sorted(l[6:].split()[0] for l in body.splitlines() if l.startswith('+++ b/'))
check(touched == sorted(FILES), 'files: %s' % touched)
removed = [l[1:].strip() for l in body.splitlines() if l.startswith('-') and not l.startswith('---')]
check(removed == ['const int ticksLeft = m_localPlayer->getStepTicksLeft();'],
      'only the stock retry time of Game::walk is replaced: %r' % removed)
h = hunks(body)

lp = added(h, 'src/client/localplayer.cpp')
i_para = lp.find('if (m_speed == 0)')
i_gate = lp.find('if (g_game.isChaosFreestep())\n        return chaosFreestepCanWalk();', i_para)
i_stock = lp.find('// last walk is not done yet', i_gate)
check(0 <= i_para < i_gate < i_stock, 'canWalk: the freestep gate after the paralyze check, before the stock rules')
check('chaos::freestep::gate(m_chaosFreestep, m_preWalking.size(), now, ChaosFreestepConfig)' in lp,
      'the gate counts the steps of the prewalk list')
check('noteSend(m_chaosFreestep, g_clock.millis(), getStepDuration(), prewalked' in lp,
      'the send gate reads the engine step time (Creature::getStepDuration)')
check(re.search(r'stopWalk\(\)[^}]*m_preWalking\.clear\(\);\s*chaos::freestep::cancel\(m_chaosFreestep\);', lp, re.S)
      is not None, 'stopWalk (a refused step, a teleport) clears the predicted steps')
check('if (g_game.isChaosFreestep())\n        m_lastWalkEndTicks = 0;' in lp, 'no 0190 carry on a freestep prewalk')
check('chaos::freestep::stale(' in lp and 'chaos::freestep::predict(' in lp and 'chaos::freestep::nextOnPath(' in lp,
      'updateWalk drops a lost step and predicts the clicked path')
check('if (m_walking && g_game.isChaosFreestep() && chaosFreestepUpdate())' in lp, 'updateWalk asks only with the option on')
check('m_chaosFreestepPath.clear(); // Chaos (base patch 0250)' in lp, 'stopAutoWalk ends the predicted path')
everything_added = '\n'.join(l[1:] for l in body.splitlines() if l.startswith('+') and not l.startswith('+++'))
check(re.search(r'\bm_position\s*=[^=]', everything_added) is None, 'Creature::m_position is never written (0242)')
check('sendAutoWalk' not in everything_added and 'sendWalk' not in everything_added, 'no new walk packet of its own')

game = added(h, 'src/client/game.cpp')
i_note = game.find('m_localPlayer->chaosFreestepNoteSend(withPreWalk);')
i_switch = game.find('switch(direction) {', i_note)
i_north = game.find('m_protocolGame->sendWalkNorth();', i_switch)
check(0 <= i_note < i_switch < i_north, 'Game::walk records the send before the walk packet')
check('m_localPlayer->chaosFreestepSetPath(startPos, dirs);' in game, 'Game::autoWalk hands the path to the client')
check('chaosWaitMs >= 0 ? chaosWaitMs : m_localPlayer->getStepTicksLeft()' in game, 'the retry waits for the gate')
end_path = game.find('m_localPlayer->chaosFreestepEndPath();')
stop_auto = game.find('m_localPlayer->stopAutoWalk();')
check(0 <= end_path < stop_auto, 'a key cancels predictions before stopAutoWalk clears the path')
check('if (isChaosFreestep() && m_localPlayer->isServerWalking())' in game, 'only interrupt a predicted server walk')
check('if (hadPredicted)\n        stopWalk();' in lp, 'stop the outstanding prewalk when the path ends')

hdr = added(h, 'src/client/chaosfreestep.h')
check('std::size_t maxAhead = 2;' in hdr, 'two steps ahead at most')
check('#include <' in hdr and '#include "' not in hdr, 'the header is pure (standard headers only)')
check('bool m_chaosFreestep = true;' in added(h, 'src/client/game.h'), 'on by default in the engine')
check('"setChaosFreestep", &Game::setChaosFreestep' in added(h, 'src/client/luafunctions_client.cpp'), 'Lua binding')

ds = added(h, 'mods/client_settings/classes/dataset.lua')
check(re.search(r'chaosFreestep = \{\s*value = true,', ds) is not None, 'option chaosFreestep, default on')
check('g_game.setChaosFreestep(value ~= false)' in ds, 'the option tells the engine')
check("setTempOption('chaosFreestep', true)" in added(h, 'mods/client_settings/settings.lua'), 'Reset keeps it on')
otui = added(h, 'mods/client_settings/options/controls.otui')
check('id: chaosFreestep' in otui and "!text: tr('Continuous walking')" in otui, 'a checkbox in Options > Controls')

pt = open(PT_BR, encoding='utf-8').read()
check('["Continuous walking"] = "Andar contínuo"' in pt, 'pt-BR of the checkbox')
tip = re.search(r"!tooltip: tr\('([^']*)'\)", otui[otui.find('id: chaosFreestep'):])
check(tip is not None and ('["%s"]' % tip.group(1)) in pt, 'pt-BR of the tooltip')

check(text.count('base patch 0250') >= 8, 'the changes carry a base patch 0250 comment')
check('0242' in text.split('diff --git')[0] and '0100' in text.split('diff --git')[0],
      'the header comment names 0242 and src-patch 0100')
TIMESTAMPS = '0255-prewalk-timestamps.patch'
for f in files:
    if f > NAME:
        other = open(os.path.join(PATCHES, f), encoding='utf-8').read()
        gone = [l for l in other.splitlines() if l.startswith('-') and not l.startswith('---')]
        if f == TIMESTAMPS:
            check(gone == ['-    if (g_game.isChaosFreestep())',
                           '-    m_chaosFreestep.pendingAt.push_back(g_clock.millis());'],
                  '0255 only moves the timestamp into the freestep branch')
            continue
        check(not any('Freestep' in l or 'freestep' in l for l in gone), 'no later patch removes it: ' + f)

if testskip.which('patch'):
    tmp = tempfile.mkdtemp(prefix='p0250_')
    try:
        for f, hs in h.items():
            if f.endswith('chaosfreestep.h'):
                continue  # new file
            path = os.path.join(tmp, f)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'w', encoding='utf-8', newline='') as out:
                for old, _ in hs:
                    out.write('// filler\n' * 40)
                    out.write('\n'.join(old) + '\n')
        r = subprocess.run(['patch', '-p1', '--fuzz=0', '-s', '-i', os.path.join(PATCHES, NAME)], cwd=tmp,
                           capture_output=True, text=True)
        check(r.returncode == 0, 'applies with --fuzz=0 to a tree rebuilt from its context: ' + r.stdout + r.stderr)
        if r.returncode == 0:
            check(os.path.isfile(os.path.join(tmp, 'src/client/chaosfreestep.h')), 'the header is created')
            r = subprocess.run(['patch', '-p1', '--fuzz=0', '-s', '-i', os.path.join(PATCHES, TIMESTAMPS)],
                               cwd=tmp, capture_output=True, text=True)
            check(r.returncode == 0, '0255 applies after 0250: ' + r.stdout + r.stderr)
            lp = open(os.path.join(tmp, 'src/client/localplayer.cpp'), encoding='utf-8').read()
            record = 'm_chaosFreestep.pendingAt.push_back(g_clock.millis());'
            check(lp.count(record) == 1 and 0 <= lp.find('if (g_game.isChaosFreestep()) {') < lp.find(record)
                  < lp.find('} else {', lp.find(record)) < lp.find('chaos::freestep::cancel(m_chaosFreestep);')
                  < lp.find('Creature::walk(startPos, newPos);'),
                  'record once before the synchronous walk update, clear in stock mode')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    tree = testskip.given('BASE_TREE', 'the dry run on the real client tree')
    if tree:
        r = subprocess.run(['patch', '-p1', '--fuzz=0', '--dry-run', '-s', '-i', os.path.join(PATCHES, NAME)], cwd=tree,
                           capture_output=True, text=True)
        check(r.returncode == 0, 'dry run on BASE_TREE: ' + r.stdout + r.stderr)

if fails:
    print('%d failure(s)' % fails)
    sys.exit(1)
print('continuous walking (0250): ok')
