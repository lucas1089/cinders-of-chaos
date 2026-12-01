#!/usr/bin/env python3
"""The scheduled mini-events (O829) as key=value lines, for chaos-ctl.sh minievent-status and the admin app card Mini-eventos.

minievents.lua writes data/chaos_minievents.json every minute (minievents_core.lua M.status): the time, the switch, the event
running (kind, name, phase, end, participants, staff start) and the next slots in Brasilia time. This reads it and prints:

  file=yes|no          the status file is there and reads
  fresh=yes|no         written in the last 180 s (no: the server is down or the system is off)
  age_s=N              seconds since the server wrote it
  enabled=yes|no       minievents_config.lua enabled
  now=LABEL            the server's Brasilia time when it wrote it
  running=KIND|none    the event running, then name=, phase=, ends=, participants=, staff=yes|no
  next=N               how many next slots follow, then next_1=WHEN KIND NAME ... (at most 6)

Read only; no player name and no score leave the server this way.
Usage: python3 -I server/tools/minievent_status.py SERVER_DIR/data/chaos_minievents.json [--now EPOCH]
"""
import json
import re
import sys
import time

FRESH_S = 180
SAFE = re.compile(r'[^A-Za-z0-9 :./_+-]')


def clean(v, n=60):
    """one line, no '=' or control character: the app splits on the first '='"""
    return SAFE.sub('', str(v if v is not None else ''))[:n].strip()


def lines(data, now):
    out = []
    if not isinstance(data, dict):
        return ['file=no', 'fresh=no', 'enabled=no', 'running=none', 'next=0']
    out.append('file=yes')
    at = data.get('at')
    age = int(now - at) if isinstance(at, (int, float)) else None
    out.append('fresh=%s' % ('yes' if age is not None and -60 <= age <= FRESH_S else 'no'))
    if age is not None:
        out.append('age_s=%d' % max(0, age))
    out.append('enabled=%s' % ('yes' if data.get('enabled') else 'no'))
    if data.get('now'):
        out.append('now=%s' % clean(data['now']))
    run = data.get('running')
    if isinstance(run, dict) and run.get('kind'):
        out.append('running=%s' % clean(run.get('kind'), 20))
        out.append('name=%s' % clean(run.get('name')))
        out.append('phase=%s' % clean(run.get('phase'), 20))
        out.append('ends=%s' % clean(run.get('ends'), 10))
        try:
            out.append('participants=%d' % int(run.get('participants') or 0))
        except (TypeError, ValueError):
            out.append('participants=0')
        out.append('staff=%s' % ('yes' if run.get('staff') else 'no'))
    else:
        out.append('running=none')
    nxt = [e for e in (data.get('next') or []) if isinstance(e, dict)][:6]
    out.append('next=%d' % len(nxt))
    for i, e in enumerate(nxt, 1):
        out.append('next_%d=%s %s %s' % (i, clean(e.get('when'), 30), clean(e.get('kind'), 20), clean(e.get('name'))))
    return out


def main(argv):
    args = list(argv)
    now = time.time()
    if '--now' in args:
        i = args.index('--now')
        now = float(args[i + 1])
        del args[i:i + 2]
    if len(args) != 1:
        print(__doc__.strip().splitlines()[-1], file=sys.stderr)
        return 2
    try:
        with open(args[0], encoding='utf-8') as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = None
    print('\n'.join(lines(data, now)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
