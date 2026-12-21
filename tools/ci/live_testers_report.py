#!/usr/bin/env python3
"""The artifact of the live tester run (tools/ci/live_testers.sh, .github/workflows/live-testers.yml, server/README.md "Live tester run in CI").

  python3 -I tools/ci/live_testers_report.py build --state DIR --mode guided|checks|worldwalk --secrets-file FILE --out DIR
      [--tfs-log FILE] [--live-snapshot DIR] [--switches FILE] [--minutes N]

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
            'again_counts': d.get('again_counts') or {}, 'changed': d.get('changed') or {},
            'finding_spots': {k: ps for k, ps in spots.items() if ps}, 'findings': {k: v.get('n', 0) for k, v in findings.items()}}


def cell(text, width=300):
    return str(text if text is not None else '').replace('|', '\\|').replace('\n', ' ')[:width]


def markdown(mode, facts, errors, switches, minutes=None, run=None):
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
                    int(r.get('tries') or 0), cell(r.get('reason'))))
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
            out += ['Coverage: %d/%d targets confirmed. **%d deaths** across all sessions. '
                    'Movement: %d step refused signals, %d observed blockage locations, %d walking retreats, %d boxed in (stuck).' %
                    (t['ok'], t['planned'], w['deaths'], w['step_refused'], len(w['blocked_spots']), len(w['retreats']),
                     len(w.get('boxed') or ())), '']
            if w['blocked_spots']:
                out += ['Observed positions: ' + ', '.join(w['blocked_spots'][:20]), '']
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
            out += ['| result | region | kind | target | at | bot | secs | reason |', '|---|---|---|---|---|---|---|---|']
            for r in w['rows']:
                out.append('| %s | %s | %s | %s | %s | %s | %s | %s |' % (
                    cell(r.get('result')).upper(), cell(r.get('region')), cell(r.get('kind')), cell(r.get('name')),
                    cell(','.join(str(c) for c in r.get('at') or [])), cell(r.get('bot')), int(r.get('secs') or 0), cell(r.get('reason'))))
            out += ['', 'Regions by bot: %s.' % '; '.join('%s: %s' % (b, ', '.join(rs) or 'none') for b, rs in sorted(w['split'].items()))]
    else:
        c = facts.get('checks')
        if not c or not c['rows']:
            out += ['**No check result in run.json**: the bots did not get to their checks.', '']
        else:
            out += ['**%s**' % ', '.join('%s %d' % (k, v) for k, v in sorted(c['totals'].items())), '',
                    '| status | check | bot | class | detail |', '|---|---|---|---|---|']
            out += ['| %s | %s | %s | %s | %s |' % (cell(r.get('status')).upper(), cell(r.get('check')), cell(r.get('bot')), cell(r.get('class')),
                                                     cell(r.get('detail'))) for r in c['rows']]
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


def build(state, mode, secrets_file, out, tfs_log='', live_snapshot='', switches_file='', minutes=None, exit_code=None):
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
    md = markdown(mode, facts, errors, switches, minutes, summary)
    write(os.path.join(out, 'live-testers-report.md'), md, secrets)
    data = {'infrastructure': infrastructure, 'mode': mode, 'minutes': minutes, 'run': summary, 'switched_on': switches, 'guided': facts.get('guided'), 'checks': facts.get('checks'), 'worldwalk': facts.get('worldwalk'),
            'server_errors': [{'count': e['count'], 'lines': e['lines']} for e in errors]}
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


def _arg(argv, name, default=''):
    if name in argv:
        i = argv.index(name)
        if i + 1 < len(argv):
            return argv[i + 1]
    return default


def main(argv):
    if not argv or argv[0] != 'build':
        print(__doc__)
        return 2
    state, mode, out = _arg(argv, '--state'), _arg(argv, '--mode', 'guided'), _arg(argv, '--out')
    if not state or not out or mode not in ('guided', 'checks', 'worldwalk'):
        print('build --state DIR --mode guided|checks|worldwalk --secrets-file FILE --out DIR', file=sys.stderr)
        return 2
    return build(state, mode, _arg(argv, '--secrets-file'), out, _arg(argv, '--tfs-log'), _arg(argv, '--live-snapshot'),
                 _arg(argv, '--switches'), _arg(argv, '--minutes') or None, _arg(argv, '--exit-code') or None)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
