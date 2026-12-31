#!/usr/bin/env python3
"""The artifact of the live tester run (tools/ci/live_testers.sh, .github/workflows/live-testers.yml, server/README.md "Live tester run in CI").

  python3 -I tools/ci/live_testers_report.py build --state DIR --mode guided|checks|worldwalk --secrets-file FILE --out DIR
      [--tfs-log FILE] [--live-snapshot DIR] [--switches FILE] [--minutes N] [--xp-rate N]
  python3 -I tools/ci/live_testers_report.py merge --out DIR JOB_DIR...   (campaign-matrix.yml: the act jobs in one report)
  python3 -I tools/ci/live_testers_report.py progress --state DIR       (tools/ci/story_e2e.sh: the story walkers of a running run)

Reads what server/tools/testers.py left in its state folder (run.json: the guided rows or the check results; runs/run-*.log: the activity log;
runs/run-*-report.txt: the run's report) and the server console, and writes into --out:
  live-testers-report.md    every guided row (or check) with OK / FAIL / SKIP and its reason, FAIL first, the rows no bot can test yet, the
                            server errors counted, the systems switched on for the run (the job summary too)
  live-testers-report.json  the same facts as data: totals, rows, no-test rows, checks, error groups
  server-errors.txt         every Lua error and traceback of the server console, grouped (the same error once, with its count)
  server-console-tail.txt   the last 300 lines of the console, a line with a sensitive word dropped (tools/ci/boss_video_report.py scrub_console)
  testers-report.txt        the testers' own report of the run
  activity-log.txt          the last ACTIVITY_LINES lines of the bots' activity log
  botlive/*.json            the last snapshot of the bots' live files (O727)
Every text goes through boss_video_report.redact: the values of the secrets file (one a line: the guard key, the database password), the
accounts and passwords of state.json, and the shapes of a tester account, a guard key and a live account are cut. Exit 0 when the report is
written (FAIL rows are the findings, not an error); 1 when the run left no run.json. Standard library only.
"""
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boss_video_report as BV  # noqa: E402  (redact, secrets_of, scrub_console)

ACTIVITY_LINES = 20000
MAX_GROUPS = 200           # error groups listed in server-errors.txt
MAX_BLOCK = 40             # lines of one traceback kept
GUIDED_ORDER = {'fail': 0, 'skip': 1, 'ok': 2}
# a console line that starts an error: the engine's Lua error banners, a Lua runtime error with its file and line
ERROR_START = re.compile(r'Lua Script Error|\[Error - |\[Warning - .*(?:error|failed)|stack traceback:|\.lua:\d+: |attempt to (?:call|index|perform|compare|concatenate)'
                         r'|LuaScriptInterface::|\bstack overflow\b|Segmentation fault|terminate called', re.I)
# the lines that go on an error block: the script and its callback ("data/...lua:callback"), the error with its line, the traceback, its frames
# ("[C]: in ...", "\tdata/...lua:12: in function"), an indented line
CONTINUES = re.compile(r'^(?:\s+\S|\[C\]:|stack traceback:|\S+\.lua:)')


def _read(path):
    if not path or not os.path.isfile(path):
        return ''
    with open(path, encoding='utf-8', errors='replace') as f:
        return f.read()


def newest_run(state):
    """(activity log, report file) of the newest run in STATE/runs; ('', '') when none"""
    folder = os.path.join(state, 'runs')
    if not os.path.isdir(folder):
        return '', ''
    logs = [os.path.join(folder, n) for n in os.listdir(folder) if n.startswith('run-') and n.endswith('.log')]
    if not logs:
        return '', ''
    log = max(logs, key=lambda p: (os.path.getmtime(p), p))
    report = log[:-len('.log')] + '-report.txt'
    return log, report if os.path.isfile(report) else ''


def error_groups(text):
    """[{'key', 'count', 'first', 'lines'}] of the console: an error line and the traceback lines after it are one block; blocks that read the same
    once the numbers are taken out (a position, a player id, a time) are one group, in the order they first came"""
    blocks, cur = [], None
    for raw in text.splitlines():
        line = raw.rstrip()
        if cur is not None and line and CONTINUES.match(line) and len(cur) < MAX_BLOCK:
            cur.append(line)
            continue
        if cur is not None:
            blocks.append(cur)
            cur = None
        if ERROR_START.search(line):
            cur = [line]
    if cur is not None:
        blocks.append(cur)
    groups, order = {}, []
    for b in blocks:
        key = re.sub(r'\d+', 'N', ' | '.join(l.strip() for l in b[:6]))[:400]
        g = groups.get(key)
        if g is None:
            g = groups[key] = {'key': key, 'count': 0, 'first': len(order), 'lines': b}
            order.append(key)
        g['count'] += 1
    return [groups[k] for k in order]


def guided_facts(d):
    """the guided section of run.json -> {'totals', 'rows', 'notest', 'bots'}; rows FAIL first, then SKIP, then OK"""
    rows = sorted((dict(r) for r in d.get('rows') or []),
                  key=lambda r: (GUIDED_ORDER.get(r.get('result'), 3), str(r.get('area')), str(r.get('key'))))
    notest = sorted((dict(r) for r in d.get('notest') or []), key=lambda r: (str(r.get('area')), str(r.get('key'))))
    totals = {'ok': 0, 'fail': 0, 'skip': 0}
    for r in rows:
        totals[r.get('result')] = totals.get(r.get('result'), 0) + 1
    totals['no test yet'] = len(notest)
    totals['planned'] = sum(len(v) for v in (d.get('plan') or {}).values())
    return {'totals': totals, 'rows': rows, 'notest': notest, 'bots': sorted((d.get('plan') or {}).keys())}


def checks_facts(checks):
    """the check results of a --checks run -> {'totals', 'rows'}; FAIL first"""
    order = {'FAIL': 0, 'SKIP': 1, 'PASS': 2}
    rows = sorted((dict(c) for c in checks or []), key=lambda c: (order.get(str(c.get('status')).upper(), 3), str(c.get('check')), str(c.get('bot'))))
    totals = {}
    for c in rows:
        k = str(c.get('status')).upper()
        totals[k] = totals.get(k, 0) + 1
    return {'totals': totals, 'rows': rows}


def worldwalk_facts(d, errors=0):
    """the worldwalk section of run.json (O985, server/tools/tester_worldwalk.py) -> {'verdict', 'why', 'totals', 'rows', 'split', ...};
    rows FAIL first, then skip, then ok; the verdict counts the server's Lua errors too"""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'server', 'tools'))
    import tester_worldwalk as TWW
    verdict, why = TWW.verdict(d, errors)
    findings = (d.get('explore') or {}).get('findings') or {}
    # Preserve distinct observed locations even if the walker later recovered.
    spots = {k: [row['pos'] for row in [v.get('first')] + (v.get('examples') or []) if row and row.get('pos')]
             for k, v in findings.items()}
    return {**TWW.movement_summary(d), 'verdict': verdict, 'why': why, 'world': d.get('world'), 'totals': TWW.totals(d), 'rows': TWW.report_rows(d),
            'split': d.get('split') or {}, 'teleports': int(d.get('teleports') or 0), 'deaths': int(d.get('deaths') or 0),
            'deaths_session': d.get('deaths_session'), 'staged': d.get('staged'),   # O1343
            'recheck_totals': TWW.recheck_totals(d), 'recheck': d.get('recheck') or {},
            'again_counts': d.get('again_counts') or {}, 'changed': d.get('changed') or {},
            'finding_spots': {k: ps for k, ps in spots.items() if ps}, 'findings': {k: v.get('n', 0) for k, v in findings.items()},
            'story': d.get('story') or {}, 'stuck': d.get('stuck') or [], 'death_log': d.get('death_log') or []}


def story_extra(story, deaths):
    """the attempts and the experience of each story bot (O1190), its test gold, the weapon it bought itself (tester_worldwalk.weapon_tally) and every death record (tester_core.death_entry) as Markdown lines; [] when a run has neither.
    story: [(bot label, its numbers)], deaths: [(bot label, entry)]"""
    arms = [(b, v['weapon']) for b, v in story if isinstance(v.get('weapon'), dict)]
    tries = [(b, v) for b, v in story if 'flees' in v]   # a report from before O1190 has none
    if not deaths and not arms and not tries and not any(isinstance(v.get(k), dict) for _, v in story for k in ('test_gold', 'own_gold', 'staged')):
        return []
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'server', 'tools'))   # merge never ran worldwalk_facts
    import tester_core as TC
    import tester_worldwalk as TWW
    gold = [(b, v['test_gold']) for b, v in story if isinstance(v.get('test_gold'), dict)]
    out = []
    staged = [(b, v['staged']) for b, v in story if isinstance(v.get('staged'), dict)]
    if staged:   # O1343
        out += ['**%s**' % TWW.STAGED_NAME, '', '| bot | staged scenario |', '|---|---|']
        out += ['| %s | %s |' % (cell(b), cell(line, 900)) for b, v in staged for line in TWW.staged_text(v)] + ['']
    if tries:
        out += ['Attempts: a target lost to a last-resort flee or a death is tried again on foot from the temple; a story through with a flee says so.',
                '', '| bot | flees and attempts |', '|---|---|']
        out += ['| %s | %s |' % (cell(b), cell(TWW.flee_text(v))) for b, v in tries]
        out += ['', 'Experience: what each bot played under and how fast it levelled.', '', '| bot | experience | level waits (levels an hour) |', '|---|---|---|']
        out += ['| %s | %s | %s |' % (cell(b), cell(TWW.xp_text(v.get('xp')), 500), cell('; '.join(
            '%s %s to %s: %s' % (str(k).split(':', 2)[-1], lo, hi, pace) for k, lo, hi, pace in (v.get('xp') or {}).get('gates') or []), 500)) for b, v in tries]
        out += ['']
    own = [(b, g) for b, g in gold if g.get('start')]   # O1308: a run on a player's own gold
    gold = [(b, g) for b, g in gold if not g.get('start')]
    if own:
        out += ['Gold at the start: what a player has after the prologue.', '', '| bot | gold |', '|---|---|']
        out += ['| %s | %s |' % (cell(b), cell(TWW.gold_text(g))) for b, g in own] + ['']
    dressed = [(b, v['own_gold'].get('worn')) for b, v in story if v.get('own_gold') and isinstance(v['own_gold'], dict)]
    if dressed:   # O1344: by the bot's own books, a staged run has them too
        out += ['Gear at the end.', '', '| bot | worn |', '|---|---|']
        out += ['| %s | %s |' % (cell(b), cell(TWW.gear_text(g), 400)) for b, g in dressed] + ['']
    if gold:
        out += ['Test gold: given to the bot, not earned in the campaign.', '', '| bot | total (setup, helper, kit) |', '|---|---|']
        out += ['| %s | %s |' % (cell(b), cell(TWW.gold_text(g))) for b, g in gold] + ['']
    pots = [(b, v['test_potions']) for b, v in story if isinstance(v.get('test_potions'), dict)]
    if pots:
        out += ['Test potions: given to the bot, not bought.', '', '| bot | potions |', '|---|---|']
        out += ['| %s | %s |' % (cell(b), cell(TWW.test_potions_text(p))) for b, p in pots] + ['']
    caps = [(b, v.get('real_cap')) for b, v in story if 'real_cap' in v]   # O1340: a run says it whether the option was on or off
    if gold and caps:
        out += ['Capacity: option real_cap %s.' % ('ON' if any(c for _, c in caps) else 'off'), '', '| bot | capacity |', '|---|---|']
        out += ['| %s | %s |' % (cell(b), cell(TWW.real_cap_text(c), 700)) for b, c in caps] + ['']
    if arms:   # a bot that found no weapon at the Gambler is not a bot the map was too hard for
        n = {}
        for _, w in arms:
            n[w.get('result')] = n.get(w.get('result'), 0) + 1
        said = (('worn', 'bought and wore one'), ('bag', 'bought one that never reached the hand'), ('refused', 'was refused one'),
                ('gold', 'found one and had no gold for it'), ('none', '**found none for the class**'), ('kept', 'had the best one already'),
                ('unknown', 'could not be read'))
        out += ['Weapons: each bot buys its own at the Gambler, with its own gold. ' + ', '.join('%d %s' % (n[k], t) for k, t in said if n.get(k))
                + '; %d never looked.' % (len(story) - len(arms)), '', '| bot | result | visits | what it saw |', '|---|---|---|---|']
        out += ['| %s | %s | %s | %s |' % (cell(b), cell(w.get('result')), cell(w.get('looks')), cell(w.get('line'))) for b, w in arms] + ['']
    if deaths:
        out += ['Deaths: what each bot wore, held and faced.', '', '| bot | level | target | record |', '|---|---|---|---|']
        out += ['| %s | %s | %s | %s |' % (cell(b), cell(e.get('level')), cell(e.get('target')), cell(TC.death_line(e), 700)) for b, e in deaths] + ['']
    return out


def cell(text, width=300):
    """a Markdown table cell; width None keeps the whole text (a FAIL reason cut at 300 hid the later spells of a class, run 50925580758)"""
    return str(text if text is not None else '').replace('|', '\\|').replace('\n', ' ')[:width]


def markdown(mode, facts, errors, switches, minutes=None, run=None, xp_rate='1'):
    """the report as Markdown (live-testers-report.md and the job summary)"""
    run = run or {}
    out = ['## Live tester run (%s)' % mode, '']
    bits = []
    if minutes:
        bits.append('%s minutes asked' % minutes)
    for k in ('started', 'ended'):
        if run.get(k):
            bits.append('%s %s' % (k, run[k]))
    if 'logins' in run:
        bits.append('%s logins, %s deaths' % (run.get('logins'), run.get('deaths')))
    if bits:
        out += ['; '.join(bits) + '.', '']
    out += ['Systems switched on for this run only: %s.' % (', '.join(switches) if switches else 'none (the shipped switches)'), '']
    if mode == 'worldwalk':
        out += ['Experience rate of this test server: x%s%s.' % (xp_rate, '' if xp_rate == '1' else ' (**faster than the game**)'), '']
    if mode == 'guided':
        g = facts.get('guided')
        if not g:
            out += ['**No guided section in run.json**: the bots did not get to the checklist.', '']
        else:
            t = g['totals']
            out += ['**OK %d, FAIL %d, SKIP %d, no test yet %d** (%d rows planned for %d bots).' % (
                t.get('ok', 0), t.get('fail', 0), t.get('skip', 0), t.get('no test yet', 0), t.get('planned', 0), len(g['bots'])), '',
                '| result | area | row | bot | secs | tries | reason |', '|---|---|---|---|---|---|---|']
            for r in g['rows']:
                out.append('| %s | %s | %s | %s | %s | %s | %s |' % (
                    cell(r.get('result')).upper(), cell(r.get('area')), cell(r.get('key')), cell(r.get('bot')), int(r.get('seconds') or 0),
                    int(r.get('tries') or 0), cell(r.get('reason'), None)))
            if g['notest']:
                out += ['', '### No test yet', '', '| area | row | reason |', '|---|---|---|']
                out += ['| %s | %s | %s |' % (cell(r.get('area')), cell(r.get('key')), cell(r.get('reason'))) for r in g['notest']]
    elif mode == 'worldwalk':
        w = facts.get('worldwalk')
        if not w:
            out += ['**No worldwalk section in run.json**: the bots did not get to the world walk.', '']
        else:
            t = w['totals']
            out += ['Infrastructure: %s. Functional result (first round):' % facts.get('infrastructure', 'unknown'),
                    '**%s**: %s.' % (w['verdict'], '; '.join(w['why'])), '',
                    'World %s: %d targets planned, ok %d, fail %d, skip %d (%d not reached); %d TEST ONLY teleports, %d deaths.' % (
                        cell(w['world']), t.get('planned', 0), t.get('ok', 0), t.get('fail', 0), t.get('skip', 0), t.get('not reached', 0),
                        w['teleports'], w['deaths']), '']
            ds = w.get('deaths_session')
            out += ['Coverage: %d/%d targets confirmed. **%d deaths** in the walk%s. '
                    'Movement: %d step refused signals, %d observed blockage locations, %d walking retreats, %d boxed in (stuck).' %
                    (t['ok'], t['planned'], w['deaths'], '' if ds is None else ' (%d in all sessions)' % int(ds), w['step_refused'],
                     len(w['blocked_spots']), len(w['retreats']), len(w.get('boxed') or ())), '']
            if w['blocked_spots']:
                out += ['Observed positions: ' + ', '.join(w['blocked_spots'][:20]), '']
            if w.get('recheck'):
                rc = w['recheck_totals']
                out += ['Skipped targets walked again without damage (TEST ONLY): %d confirmed, %d failed, %d not confirmed.' % (
                    rc['ok'], rc['fail'], rc['left']), '']
                left = [(k, r) for k, r in sorted(w['recheck'].items()) if r.get('result') != 'ok']
                out += ['- %s: %s after %d walk(s). %s' % (cell(k), cell(r.get('result') or 'not walked'), r.get('walks', 0), cell(r.get('reason') or ''))
                        for k, r in left] + ([''] if left else [])
            if w.get('again_counts'):
                counts = w['again_counts']
                out += ['Later rounds (outside the first-round verdict): %d ok, %d failed, %d skipped.' %
                        (counts.get('ok', 0), counts.get('fail', 0), counts.get('skip', 0)), '']
                for key, r in sorted(w['changed'].items()):
                    out.append('- %s changed from %s to %s in round %s. %s' %
                               (cell(key), cell(r.get('first')), cell(r.get('result')), cell(r.get('round')), cell(r.get('reason'))))
                out.append('')
            if w['findings']:
                out += ['Findings on the way: %s.' % ', '.join('%s %d' % (k, n) for k, n in sorted(w['findings'].items())), '']
            for kind, spots in sorted(w.get('finding_spots', {}).items()):
                out += ['- %s at %s' % (cell(kind), cell(' / '.join(','.join(map(str, p)) for p in spots)))]
            if w.get('finding_spots'):
                out.append('')
            if w.get('story'):
                done = sum(1 for v in w['story'].values() if v.get('done'))
                fled = sum(1 for v in w['story'].values() if v.get('done') and v.get('flees'))
                out += ['Story walkers: %d of %d through every target%s.' % (done, len(w['story']), ', %d of them only after a flee' % fled if fled else ''), '',
                        '| bot | acts | ok | fail | not reached | deaths | retries | stuck | outcome | level | session deaths | room | potions used | last |',
                        '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
                for b, v in sorted(w['story'].items()):
                    last = v.get('last') or {}
                    flow, sent = v.get('potions') or {}, v.get('potions_sent')
                    used = flow.get('used')
                    potions = ('%s%d health, %d mana' % ('at least ' if flow.get('open') else '', used[0], used[1]) if used else '')
                    if isinstance(sent, (list, tuple)) and len(sent) == 2:
                        potions += '%s%d / %d sent' % ('; ' if potions else '', sent[0], sent[1])
                    if any(v.get('flask_sent') or ()):   # O1311: the story bot's Everfull, apart from the bought ones
                        potions += '; Everfull %d / %d sent' % tuple(v['flask_sent'])
                    out.append('| %s | %s | %d/%d | %d | %d | %d | %d | %d | %s | %s | %s | %s | %s | %s |' % (
                        cell(b), cell('-'.join(str(a) for a in v.get('acts') or [])), v.get('ok', 0), v.get('planned', 0), v.get('fail', 0),
                        v.get('not_reached', 0), v.get('deaths', 0), v.get('retries', 0), v.get('stuck', 0), cell(v.get('outcome')),
                        cell(v.get('level')), cell(v.get('deaths_session', '')), cell(v.get('room_fails', '')),
                        cell(potions), cell('%s %s' % (last.get('key', ''), last.get('reason', '')))))
                out.append('')
                out += story_extra(sorted(w['story'].items()), [(e.get('bot'), e) for e in w.get('death_log') or []])
            out += ['| result | region | kind | target | at | bot | secs | reason |', '|---|---|---|---|---|---|---|---|']
            for r in w['rows']:
                out.append('| %s | %s | %s | %s | %s | %s | %s | %s |' % (
                    cell(r.get('result')).upper(), cell(r.get('region')), cell(r.get('kind')), cell(r.get('name')),
                    cell(','.join(str(c) for c in r.get('at') or [])), cell(r.get('bot')), int(r.get('secs') or 0), cell(r.get('reason'), None)))
            out += ['', 'Regions by bot: %s.' % '; '.join('%s: %s' % (b, ', '.join(rs) or 'none') for b, rs in sorted(w['split'].items()))]
    else:
        c = facts.get('checks')
        if not c or not c['rows']:
            out += ['**No check result in run.json**: the bots did not get to their checks.', '']
        else:
            for status in ('FAIL', 'SKIP'):
                bots = sorted({cell(r.get('bot')) for r in c['rows'] if str(r.get('status')).upper() == status})
                out += ['**%s bots (%d)** %s' % (status, len(bots), ', '.join(bots) or 'none'), '']
            out += ['**%s**' % ', '.join('%s %d' % (k, v) for k, v in sorted(c['totals'].items())), '',
                    '| status | check | bot | class | detail |', '|---|---|---|---|---|']
            out += ['| %s | %s | %s | %s | %s |' % (cell(r.get('status')).upper(), cell(r.get('check')), cell(r.get('bot')), cell(r.get('class')),
                                                     cell(r.get('detail'), None)) for r in c['rows']]
    out += ['', '### Server errors', '']
    if errors:
        out += ['%d different error(s), %d in all (server-errors.txt has every traceback).' % (len(errors), sum(e['count'] for e in errors)), '',
                '| count | first line |', '|---|---|']
        out += ['| %d | `%s` |' % (e['count'], cell(e['lines'][0], 240).replace('`', "'")) for e in errors[:40]]
    else:
        out.append('No Lua error or traceback in the server console.')
    return '\n'.join(out) + '\n'


def errors_text(errors):
    if not errors:
        return 'no Lua error or traceback in the server console\n'
    out = ['%d different error(s), %d in all; each once, in the order they first came' % (len(errors), sum(e['count'] for e in errors)), '']
    for e in errors[:MAX_GROUPS]:
        out.append('---- %d time(s)' % e['count'])
        out += e['lines']
        out.append('')
    if len(errors) > MAX_GROUPS:
        out.append('(%d more groups not listed)' % (len(errors) - MAX_GROUPS))
    return '\n'.join(out) + '\n'


def write(path, text, secrets):
    with open(path, 'w', encoding='utf-8') as f:
        f.write(BV.redact(text, secrets))


def build(state, mode, secrets_file, out, tfs_log='', live_snapshot='', switches_file='', minutes=None, exit_code=None, xp_rate='1'):
    """writes the artifact files; returns 0, or 1 when there is no run.json"""
    os.makedirs(out, exist_ok=True)
    secrets = BV.secrets_of(secrets_file, os.path.join(state, 'state.json'))
    run = {}
    run_path = os.path.join(state, 'run.json')
    if os.path.isfile(run_path):
        try:
            run = json.loads(_read(run_path))
        except ValueError:
            run = {}
    # live_switches.py apply prints `on KEY FILE` / `already on KEY FILE` / `MISSING KEY FILE`
    switches =[l.split()[-2] for l in _read(switches_file).splitlines() if l.split()[:1] in (['on'], ['already'])] if switches_file else []
    facts = {}
    if run.get('guided'):
        facts['guided'] = guided_facts(run['guided'])
    if run.get('checks'):
        facts['checks'] = checks_facts(run['checks'])
    console = _read(tfs_log)
    errors = [dict(e, lines=[BV.IP_RE.sub('<ip>', BV.redact(l, secrets))[:BV.MAX_LINE] for l in e['lines']]) for e in error_groups(console)]
    if run.get('worldwalk'):
        facts['worldwalk'] = worldwalk_facts(run['worldwalk'], len(errors))
    infrastructure = 'unknown'
    if not run or run.get('logins') == 0 or exit_code not in (None, '0', '124'):
        infrastructure = 'failed'
    elif exit_code == '124':
        infrastructure = 'time limit'
    elif run.get('logins'):
        infrastructure = 'running confirmed' if exit_code is None else 'ok'
    facts['infrastructure'] = infrastructure
    summary = {k: run.get(k) for k in ('started', 'ended', 'logins', 'deaths', 'online_peak') if k in run}
    md = markdown(mode, facts, errors, switches, minutes, summary, str(xp_rate or '1'))
    write(os.path.join(out, 'live-testers-report.md'), md, secrets)
    data = {'infrastructure': infrastructure, 'mode': mode, 'minutes': minutes, 'xp_rate': str(xp_rate or '1'), 'run': summary, 'switched_on': switches, 'guided': facts.get('guided'), 'checks': facts.get('checks'), 'worldwalk': facts.get('worldwalk'),
            'server_errors': [{'count': e['count'], 'key': e['key'], 'lines': e['lines']} for e in errors]}
    write(os.path.join(out, 'live-testers-report.json'), json.dumps(data, indent=1, sort_keys=True) + '\n', secrets)
    write(os.path.join(out, 'server-errors.txt'), errors_text(errors), secrets)
    if console:
        write(os.path.join(out, 'server-console-tail.txt'), BV.scrub_console(console, secrets), secrets)
    activity, report = newest_run(state)
    if report:
        write(os.path.join(out, 'testers-report.txt'), _read(report), secrets)
    if activity:
        lines = _read(activity).splitlines()[-ACTIVITY_LINES:]
        write(os.path.join(out, 'activity-log.txt'), '\n'.join(lines) + '\n', secrets)
    if live_snapshot and os.path.isdir(live_snapshot):
        dest = os.path.join(out, 'botlive')
        shutil.rmtree(dest, ignore_errors=True)
        os.makedirs(dest)
        for name in sorted(os.listdir(live_snapshot)):
            if name.endswith('.json') and re.match(r'^[A-Za-z0-9_. -]+$', name):
                write(os.path.join(dest, name), _read(os.path.join(live_snapshot, name)), secrets)
    if not run:
        print('no run.json in %s: the bots did not run' % state, file=sys.stderr)
        return 1
    return 0


ACT_NAMES = ('Prologue', 'Act I', 'Act II', 'Act III', 'Act IV', 'Act V', 'Act VI')


def act_name(i):
    return ACT_NAMES[i] if isinstance(i, int) and 0 <= i < len(ACT_NAMES) else 'act %s' % i


def merge_facts(reports):
    """[(label, live-testers-report.json data)] of the campaign matrix jobs -> one view: the server errors deduplicated (the same group
    once, its counts summed, the jobs that saw it), deaths, stuck spots and the completion by act and by bot"""
    errors, order, acts, bots, deaths = {}, [], {}, [], []
    for label, d in reports:
        for e in (d or {}).get('server_errors') or []:
            key = e.get('key') or re.sub(r'\d+', 'N', ' | '.join(l.strip() for l in (e.get('lines') or [])[:6]))[:400]
            g = errors.get(key)
            if g is None:
                g = errors[key] = {'key': key, 'count': 0, 'jobs': [], 'lines': e.get('lines') or []}
                order.append(key)
            g['count'] += int(e.get('count') or 0)
            if label not in g['jobs']:
                g['jobs'].append(label)
        w = (d or {}).get('worldwalk') or {}
        deaths += [dict(e, job=label) for e in w.get('death_log') or []]
        for name, v in sorted((w.get('story') or {}).items()):
            if v.get('staged'):
                v = dict(v, done=False)   # O1343: never through its act, whatever its report says
            first = (v.get('acts') or [None])[0]
            a = acts.setdefault(first, {'act': first, 'bots': 0, 'done': 0, 'ok': 0, 'planned': 0, 'deaths': 0, 'deaths_session': 0, 'stuck': 0,
                                        'flees': 0, 'done_after_flee': 0, 'jobs': []})
            a['xp_rate'] = str((d or {}).get('xp_rate') or '1')
            a.setdefault('paces', []).extend(p for p in [(v.get('xp') or {}).get('levels_hour')] if p is not None)
            a['flees'] += int(v.get('flees') or 0)
            a['done_after_flee'] += 1 if v.get('done') and v.get('flees') else 0
            a['bots'] += 1
            a['done'] += 1 if v.get('done') else 0
            ds = v.get('deaths_session')
            ds = v.get('deaths') if ds is None else ds   # an older report: the story's own; the run.json is read, not changed
            for k in ('ok', 'planned', 'deaths', 'stuck'):
                a[k] += int(v.get(k) or 0)
            a['deaths_session'] += int(ds or 0)
            if label not in a['jobs']:
                a['jobs'].append(label)
            last = v.get('last') or {}
            bots.append(dict(v, deaths_session=ds, bot=name, job=label, last_key=last.get('key'), last_reason=last.get('reason')))
        if not w.get('story'):
            acts.setdefault(label, {'act': label, 'bots': 0, 'done': 0, 'ok': 0, 'planned': 0, 'deaths': 0, 'deaths_session': 0, 'stuck': 0,
                                    'jobs': [label], 'missing': (d or {}).get('infrastructure') or 'no report'})
    for a in acts.values():
        paces = sorted(a.pop('paces', []))
        a['levels_hour'] = paces[len(paces) // 2] if paces else None   # the middle bot's
        a['rate'] = round(a['done'] / a['bots'], 3) if a['bots'] else 0.0
    rows = sorted(acts.values(), key=lambda a: (not isinstance(a['act'], int), str(a['act']) if not isinstance(a['act'], int) else '%02d' % a['act']))
    return {'acts': rows, 'bots': bots, 'death_log': deaths, 'errors': [errors[k] for k in order],
            'totals': {'bots': len(bots), 'done': sum(1 for b in bots if b.get('done')), 'deaths': sum(int(b.get('deaths') or 0) for b in bots),
                       'deaths_session': sum(int(b.get('deaths_session') or 0) for b in bots),
                       'stuck': sum(int(b.get('stuck') or 0) for b in bots), 'jobs': len(reports)}}


def merge_markdown(m):
    t = m['totals']
    fled = sum(a.get('done_after_flee', 0) for a in m['acts'])
    fast = [act_name(a['act']) for a in m['acts'] if a.get('xp_rate', '1') != '1']
    out = ['## Campaign matrix (%s story by act)' % (', '.join(sorted({b['class'] for b in m['bots'] if b.get('class')})) or 'Mystic'), '',
           '%d jobs, %d bots: **%d through their act** (%.0f %%), %d deaths in the story (%d in the whole session), %d stuck.' % (
               t['jobs'], t['bots'], t['done'], 100.0 * t['done'] / t['bots'] if t['bots'] else 0.0, t['deaths'], t['deaths_session'], t['stuck']), '',
           '%d of those through came through only after a last-resort flee. Experience: %s.' % (
               fled, 'x3 in %s, x1 elsewhere' % ', '.join(fast) if fast else 'x1 in every act'), '',
           '| act | bots | through | rate | after a flee | flees | experience | levels an hour | targets ok | deaths | session deaths | stuck | note |',
           '|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for a in m['acts']:
        pace = a.get('levels_hour')
        out.append('| %s | %d | %d | %.0f %% | %d | %d | x%s | %s | %d/%d | %d | %d | %d | %s |' % (
            cell(act_name(a['act']) if isinstance(a['act'], int) else a['act']), a['bots'], a['done'], 100.0 * a['rate'],
            a.get('done_after_flee', 0), a.get('flees', 0), a.get('xp_rate', '1'), '?' if pace is None else pace, a['ok'], a['planned'],
            a['deaths'], a['deaths_session'], a['stuck'], cell(a.get('missing', ''))))
    out += ['', '### Bots', '', '| job | bot | class | acts | ok | deaths | retries | stuck | outcome | level | last target |',
            '|---|---|---|---|---|---|---|---|---|---|---|']
    for b in sorted(m['bots'], key=lambda b: (b.get('done', False), str(b['job']), str(b['bot']))):
        out.append('| %s | %s | %s | %s | %d/%d | %d | %d | %d | %s | %s | %s |' % (
            cell(b['job']), cell(b['bot']), cell(b.get('class') or '?'), cell('-'.join(str(x) for x in b.get('acts') or [])), int(b.get('ok') or 0), int(b.get('planned') or 0),
            int(b.get('deaths') or 0), int(b.get('retries') or 0), int(b.get('stuck') or 0), cell(b.get('outcome')), cell(b.get('level')),
            cell('%s %s' % (b.get('last_key') or '', b.get('last_reason') or ''), 160)))
    out += [''] + story_extra([('%s %s' % (b['job'], b['bot']), b) for b in m['bots']],
                              [('%s %s' % (e.get('job'), e.get('bot')), e) for e in m.get('death_log') or []])
    out += ['', '### Server errors (deduplicated across the jobs)', '']
    if m['errors']:
        out += ['| count | jobs | first line |', '|---|---|---|']
        out += ['| %d | %s | `%s` |' % (e['count'], cell(', '.join(e['jobs'])), cell((e['lines'] or [''])[0], 240).replace('`', "'"))
                for e in m['errors'][:60]]
    else:
        out.append('No Lua error or traceback in any job.')
    return '\n'.join(out) + '\n'


def merge_gate(m, completion=True):
    """the reasons the matrix may not close green (run 50917783128: 0 of 105 bots left their town, every job green): no bot, no bot through
    its act, a planned act with no bot through (run 50965396987), or a bot whose walk never began where the setup put it ('unexpected start'). `completion` False (a short smoke run, merge
    --gate-setup): only the set-up reasons, a bot that had no time to finish its act is no failure. [] when it may"""
    t = m['totals']
    why = []
    if not t['bots']:
        why.append('no story walker reported in any job')
    elif completion and not t['done']:
        why.append('0 of %d bots through their act' % t['bots'])
    if completion and t['bots']:
        # run 50965396987: 13 of 105 through, all in the prologue, Acts I-VI at 0 % and the job green; every planned act must close with one
        for a in m['acts']:
            if not a['done']:
                name = act_name(a['act']) if isinstance(a['act'], int) else a['act']
                why.append('%s: 0 of %d bots through their act%s' % (name, a['bots'], ' (%s)' % a['missing'] if a.get('missing') else ''))
    bad = sorted('%s %s' % (b['job'], b['bot']) for b in m['bots'] if str(b.get('last_reason') or '').startswith('unexpected start'))
    if bad:
        why.append('%d bot(s) with "unexpected start" (a set-up error): %s' % (len(bad), ', '.join(bad[:10])))
    return why


def merge(dirs, out, gate=False):
    """campaign-matrix.yml's aggregate job: every DIR (a downloaded live-testers artifact, its name the job's label) -> OUT/campaign-matrix-report.md,
    .json and server-errors.txt. Exit 0 when written (a job that left no report is a row that says so); 3 for a staged run, with or without a gate (O1343)"""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'server', 'tools'))
    import tester_worldwalk as TWW
    reports = []
    for d in dirs:
        path = os.path.join(d, 'live-testers-report.json')
        try:
            data = json.loads(_read(path)) if os.path.isfile(path) else None
        except ValueError:
            data = None
        if not isinstance(data, dict):
            data = None   # valid JSON that is not a report ([], a string): no report
        reports.append((os.path.basename(os.path.normpath(d)), data))
    m = merge_facts(reports)
    os.makedirs(out, exist_ok=True)
    staged = [label for label, d in reports for w in [(d or {}).get('worldwalk') or {}] if w.get('staged') or any(v.get('staged') for v in (w.get('story') or {}).values())]
    refused = ['%s: %s' % (TWW.STAGED_NAME, ', '.join(staged))] if staged else []
    text = ''.join('**%s**\n\n' % r for r in refused) + merge_markdown(m)
    with open(os.path.join(out, 'campaign-matrix-report.md'), 'w', encoding='utf-8') as f:
        f.write(text)
    # the act and bot tables in the job log too: run 51402979877 named only the acts with no bot through, not how many passed the others
    print('\n'.join(l for l in text.splitlines() if l.startswith('|') or 'through their act' in l))
    with open(os.path.join(out, 'campaign-matrix-report.json'), 'w', encoding='utf-8') as f:
        f.write(json.dumps(m, indent=1, sort_keys=True) + '\n')
    with open(os.path.join(out, 'server-errors.txt'), 'w', encoding='utf-8') as f:
        f.write(errors_text(m['errors']).replace('time(s)', 'time(s) in all jobs'))
    why = refused + (merge_gate(m, gate != 'setup') if gate else [])
    for w in why:
        print('::error::campaign matrix: %s' % w)
    return 3 if why else 0


def progress_lines(run):
    """one line a story walker of a running run.json (worldwalk.story_progress, saved by testers.py as the walk goes)"""
    prog = ((run or {}).get('worldwalk') or {}).get('story_progress') or {}
    if not prog:
        return ['no story walker has started yet']
    return ['%s: %s/%s targets ok, on %s, level %s at %s, %s s since progress' % (
        b, p.get('ok', 0), p.get('planned', '?'), p.get('current') or '-', p.get('level', '?'),
        ','.join(str(c) for c in p.get('at') or []) or '?', p.get('since', 0)) for b, p in sorted(prog.items())]


def _arg(argv, name, default=''):
    if name in argv:
        i = argv.index(name)
        if i + 1 < len(argv):
            return argv[i + 1]
    return default


def main(argv):
    if argv and argv[0] == 'progress':   # progress --state DIR: the story walkers of a running run (tools/ci/story_e2e.sh)
        path = os.path.join(_arg(argv, '--state'), 'run.json')
        try:
            run = json.loads(_read(path)) if os.path.isfile(path) else {}
        except ValueError:
            run = {}   # saved half way
        if not isinstance(run, dict):
            run = {}
        print('\n'.join(progress_lines(run)))
        return 0
    if argv and argv[0] == 'merge':   # merge --out DIR [--gate | --gate-setup] JOB_DIR... (exit 3 when merge_gate names a reason)
        out = _arg(argv, '--out')
        dirs = [a for i, a in enumerate(argv[1:], 1) if a not in ('--out', '--gate', '--gate-setup') and argv[i - 1] != '--out']
        if not out or not dirs:
            print('merge --out DIR [--gate | --gate-setup] JOB_DIR...', file=sys.stderr)
            return 2
        return merge(dirs, out, 'setup' if '--gate-setup' in argv else '--gate' in argv)
    if not argv or argv[0] != 'build':
        print(__doc__)
        return 2
    state, mode, out = _arg(argv, '--state'), _arg(argv, '--mode', 'guided'), _arg(argv, '--out')
    if not state or not out or mode not in ('guided', 'checks', 'worldwalk'):
        print('build --state DIR --mode guided|checks|worldwalk --secrets-file FILE --out DIR', file=sys.stderr)
        return 2
    return build(state, mode, _arg(argv, '--secrets-file'), out, _arg(argv, '--tfs-log'), _arg(argv, '--live-snapshot'),
                 _arg(argv, '--switches'), _arg(argv, '--minutes') or None, _arg(argv, '--exit-code') or None, _arg(argv, '--xp-rate') or '1')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
