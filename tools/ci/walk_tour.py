#!/usr/bin/env python3
"""Walk the MAIN client on a real server over a slow connection and hold every position to the server's (O1133, gate F7).

usage: python3 -I tools/ci/walk_tour.py GAME_DIR ENV_FILE OUT_DIR [--nets none,br,far,bad] [--speeds 220,450,900] [--legs lane,...]
           [--seed N] [--display N] [--seconds N]
  GAME_DIR  the assembled and built client (the executable as chaos-client), RSA key and server host already set
  ENV_FILE  client-chaos.env of `tools/ci/unity_live_check.sh --serve-only` with UL_LOOT_TESTER=1 UL_WALKTOUR=1
  OUT_DIR   gets walk-tour.md, walk-tour.json and client-log.txt (account, password and key cut out)

The game connection goes through a delay line of this script: every byte waits half a round trip plus a drawn jitter, in order, and now and
then the time of a lost packet sent again. The client module test_walktour (armed by CHAOS_WALKTOUR=1) asks for a connection and for keys in
its log; this script presses them on a virtual screen (xdotool), so the walk takes the path of a player's keyboard. The run fails on one
position that differs from the server's, on a leg in which nobody walked (or no stair changed the floor), on one repair of the safety net (base patch 0242: "[selfsync]"), on one move the client could not
place, and when fewer checks ran than the plan holds. Needs Xvfb and xdotool. Software OpenGL, no sound, no update.
"""
import argparse
import collections
import json
import os
import random
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time

# name: (round trip ms, jitter ms each way, share of pieces that wait for a lost packet, that wait ms). Round trips: docs/HOSTING.md
# (measured from Sao Paulo: Ashburn 102 to 128 ms, New York 108 to 122, Europe 171 to 189).
NETS = {
    'none': (0, 0, 0.0, 0),
    'br': (120, 12, 0.005, 200),
    'far': (185, 20, 0.01, 250),
    'bad': (260, 70, 0.03, 350),
}
# lines of the client that say it lost track of something on the map
BAD_LINES = {
    'selfsync': re.compile(r'\[selfsync\]'),
    'move not placed': re.compile(r'no creature found to move|no thing at pos'),
    'packet not read': re.compile(r'ProtocolGame parse message exception|unhandled opcode'),
}


class DelayLine:
    """A TCP forwarder: bytes keep their order, each piece leaves at its own time."""

    def __init__(self, target, seed=1):
        self.target = target
        self.rng = random.Random(seed)
        self.net = NETS['none']
        self.connections = 0
        self.spikes = 0
        self.server = socket.create_server(('127.0.0.1', 0))
        self.port = self.server.getsockname()[1]
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while True:
            try:
                near, _ = self.server.accept()
            except OSError:
                return
            far = socket.create_connection(self.target)
            self.connections += 1
            for a, b in ((near, far), (far, near)):
                a.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                threading.Thread(target=self._pump, args=(a, b), daemon=True).start()

    def wait(self):
        rtt, jitter, lost, again = self.net
        ms = rtt / 2 + (self.rng.uniform(0, jitter) if jitter else 0)
        if lost and self.rng.random() < lost:
            self.spikes += 1
            ms += again
        return ms / 1000

    def _pump(self, src, dst):
        queue, cond = collections.deque(), threading.Condition()

        def send():
            while True:
                with cond:
                    while not queue:
                        cond.wait()
                    at, data = queue.popleft()
                pause = at - time.monotonic()
                if pause > 0:
                    time.sleep(pause)
                try:
                    if data is None:
                        dst.shutdown(socket.SHUT_WR)
                        return
                    dst.sendall(data)
                except OSError:
                    return

        threading.Thread(target=send, daemon=True).start()
        last = 0.0
        while True:
            try:
                data = src.recv(65536)
            except OSError:
                data = b''
            last = max(last, time.monotonic() + self.wait())
            with cond:
                queue.append((last, data or None))
                cond.notify()
            if not data:
                return

    def close(self):
        self.server.close()


def key_changes(held, wanted):
    """(keys to let go, keys to press) to come from the held keys to the wanted ones."""
    return [k for k in held if k not in wanted], [k for k in wanted if k not in held]


def read_log(lines):
    """The facts of the client's log: checks, faults, bad lines by kind, held keys, how it ended."""
    out = {'ok': 0, 'monsters': 0, 'faults': [], 'bad': {k: [] for k in BAD_LINES}, 'held': [], 'fails': [], 'done': None, 'by_net': {}, 'walked': {}}
    net = 'none'
    for line in lines:
        for kind, pattern in BAD_LINES.items():
            if pattern.search(line):
                out['bad'][kind].append('%s: %s' % (net, line.strip()[:240]))
        m = re.search(r'walktour: (.*)$', line)
        if not m:
            continue
        text = m.group(1).strip()
        leg = re.match(r'check (?:ok|FAULT) (\w+ \d+ \w+)', text)
        if leg:
            out['walked'].setdefault(leg[1], [0, 0])
        if text.startswith('net '):
            net = text[4:]
        elif text.startswith('check ok '):
            out['ok'] += 1
            out['by_net'][net] = out['by_net'].get(net, 0) + 1
            out['monsters'] += int(text.rsplit(' ', 1)[1])
        elif text.startswith('check FAULT '):
            out['faults'].append(text[12:])
        elif text.startswith('held '):
            h = re.match(r'held (\w+) (\d+) (\w+) ms (\d+) stood (\d+) longest (\d+) stops (\d+) moved (\w+)', text)
            if h:
                out['held'].append({'net': h[1], 'speed': int(h[2]), 'ms': int(h[4]), 'stood': int(h[5]), 'longest': int(h[6]),
                                    'stops': int(h[7]), 'moved': h[8] == 'true'})
        elif text.startswith('walked '):
            w = re.match(r'walked (\w+ \d+ \w+) steps (\d+) floors (\d+) server (\w+)', text)
            if w:
                row = out['walked'].setdefault(w[1], [0, 0])
                row[0] += int(w[2]) if w[4] == 'moved' else 0
                row[1] += int(w[3])
        elif text.startswith('fail '):
            out['fails'].append(text[5:])
        elif text.startswith('done '):
            out['done'] = text[5:]
    return out


def verdict(facts, planned, connections):
    """The reasons the run fails; an empty list is a pass."""
    why = []
    if facts['done'] != 'ok':
        why.append('the tour ended with: %s' % (facts['done'] or 'no end line'))
    why += ['client: ' + f for f in facts['fails']]
    if connections < 1:
        why.append('the game did not go through the delay line')
    ran = facts['ok'] + len(facts['faults'])
    if ran < planned:
        why.append('%d of %d checks ran' % (ran, planned))
    if facts['faults']:
        why.append('%d checks found a wrong place' % len(facts['faults']))
    for kind, lines in facts['bad'].items():
        if lines:
            why.append('%d lines "%s"' % (len(lines), kind))
    if facts['ok'] and not facts['monsters'] and facts.get('packs', True):
        why.append('no monster was compared')
    if any(not h['moved'] for h in facts['held']):
        why.append('a held key did not move the character')
    for leg, (steps, floors) in facts['walked'].items():  # the same place on both sides is no proof when nobody walked
        if not steps:
            why.append('nobody walked: ' + leg)
        elif leg.endswith(' stairs') and not floors:
            why.append('no floor changed: ' + leg)
    return why


def planned_checks(nets, speeds, legs, logic):
    """Checks of the plan, read from walktourlogic.lua LEGS."""
    rows = re.findall(r"\{name = '(\w+)', kind = '\w+', checks = (\d+)", logic)
    return len(nets) * len(speeds) * sum(int(n) for name, n in rows if not legs or name in legs)


def report(facts, why, args, line):
    out = ['# Walk tour (O1133)', '', '**%s**' % ('FAIL' if why else 'PASS'), '']
    out += ['* ' + w for w in why] + ([''] if why else [])
    out += ['Seed %d. Speeds %s. %d checks of the own character and %d of monsters near it. %d pieces waited for a lost packet.' % (
        args.seed, ', '.join(map(str, args.speeds)), facts['ok'] + len(facts['faults']), facts['monsters'], line.spikes), '',
        '| Connection | Round trip | Jitter each way | Lost | Checks right |', '|---|---|---|---|---|']
    for net in args.nets:
        rtt, jitter, lost, _ = NETS[net]
        out.append('| %s | %d ms | %d ms | %.1f%% | %d |' % (net, rtt, jitter, lost * 100, facts['by_net'].get(net, 0)))
    out += ['', 'A key held on an open lane. "Standing" is the share of the time in which the picture of the character does not walk.', '',
            '| Connection | Speed | Standing | Longest stand | Stops |', '|---|---|---|---|---|']
    groups = {}
    for h in facts['held']:
        groups.setdefault((h['net'], h['speed']), []).append(h)
    for (net, speed), hs in groups.items():
        out.append('| %s | %d | %.1f%% | %d ms | %d |' % (net, speed, 100 * sum(h['stood'] for h in hs) / max(1, sum(h['ms'] for h in hs)),
                                                         max(h['longest'] for h in hs), sum(h['stops'] for h in hs)))
    for title, rows in [('Wrong places', facts['faults'])] + [('Lines "%s"' % k, v) for k, v in facts['bad'].items()]:
        if rows:
            out += ['', '## ' + title, ''] + ['* ' + r for r in rows[:40]]
    return '\n'.join(out) + '\n'


def read_env(path):
    out = {}
    for row in open(path, encoding='utf-8'):
        m = re.match(r'export (\w+)=(.*)$', row.strip())
        if m:
            out[m[1]] = m[2].replace('\\', '').strip("'")
    return out


def redact(text, env):
    for name in ('CHAOS_LIVE_ACCOUNT', 'CHAOS_LIVE_PASSWORD', 'CHAOS_LIVE_NEW_ACCOUNT', 'CHAOS_LIVE_NEW_PASSWORD', 'CHAOS_CLIENT_KEY'):
        if len(env.get(name, '')) >= 6:
            text = text.replace(env[name], '<removed>')
    return text


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('game')
    ap.add_argument('env')
    ap.add_argument('out')
    ap.add_argument('--nets', default=','.join(NETS))
    ap.add_argument('--speeds', default='220,450,900')
    ap.add_argument('--legs', default='')
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--display', type=int, default=96)
    ap.add_argument('--seconds', type=int, default=5400)
    ap.add_argument('--game-port', type=int, default=7172)
    args = ap.parse_args()
    args.nets = args.nets.split(',')
    args.speeds = [int(s) for s in args.speeds.split(',')]
    legs = [x for x in args.legs.split(',') if x]
    if any(n not in NETS for n in args.nets):
        ap.error('unknown connection; one of ' + ', '.join(NETS))
    for tool in ('Xvfb', 'xdotool'):
        if not shutil.which(tool):
            sys.exit('%s not found' % tool)
    game = os.path.abspath(args.game)
    logic = open(os.path.join(game, 'modules/test_walktour/walktourlogic.lua'), encoding='utf-8').read()
    planned = planned_checks(args.nets, args.speeds, legs, logic)
    env = read_env(args.env)
    os.makedirs(args.out, exist_ok=True)
    line = DelayLine((env.get('CHAOS_LIVE_HOST', '127.0.0.1'), args.game_port), args.seed)
    display = ':%d' % args.display
    work = tempfile.mkdtemp(prefix='walktour')
    log = os.path.join(work, 'client.log')
    started = []
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))  # the finally below stops the client too
    try:
        started.append(subprocess.Popen(['Xvfb', display, '-screen', '0', '1280x720x24', '-nolisten', 'tcp'], stderr=subprocess.DEVNULL))
        sock = '/tmp/.X11-unix/X%d' % args.display
        for _ in range(100):
            if os.path.exists(sock):
                break
            time.sleep(0.1)
        run = dict(os.environ, DISPLAY=display, HOME=os.path.join(work, 'home'), CHAOS_WALKTOUR='1', CHAOS_WALKTOUR_PORT=str(line.port),
                   CHAOS_WALKTOUR_NETS=','.join(args.nets), CHAOS_WALKTOUR_SPEEDS=','.join(map(str, args.speeds)),
                   CHAOS_WALKTOUR_LEGS=','.join(legs), CHAOS_WALKTOUR_SEED=str(args.seed), CHAOS_UPDATE_OFF='1',
                   LIBGL_ALWAYS_SOFTWARE='1', ALSOFT_DRIVERS='null', **env)
        os.makedirs(run['HOME'])
        with open(log, 'wb') as sink:
            client = subprocess.Popen([os.path.join(game, 'chaos-client')], cwd=game, env=run, stdout=sink, stderr=subprocess.STDOUT)
        started.append(client)
        xenv = dict(os.environ, DISPLAY=display)

        def press(what, key):
            subprocess.run(['xdotool', what, key], env=xenv, stderr=subprocess.DEVNULL, check=False)

        held, end = [], time.monotonic() + args.seconds
        with open(log, encoding='utf-8', errors='replace') as tail:
            part = ''
            while time.monotonic() < end:
                piece = tail.readline()
                if not piece:
                    if client.poll() is not None:
                        break
                    time.sleep(0.004)
                    continue
                part += piece
                if not part.endswith('\n'):
                    continue
                row, part = part, ''
                m = re.search(r'walktour: (net|keys|leg|check|done|fail|ready|entered)\b ?(.*)$', row)
                if not m:
                    if BAD_LINES['selfsync'].search(row):
                        print(row.strip(), flush=True)
                    continue
                if m[1] == 'keys':
                    up, down = key_changes(held, m[2].split())
                    for k in up:
                        press('keyup', k)
                    for k in down:
                        press('keydown', k)
                    held = m[2].split()
                    continue
                if m[1] == 'net':
                    line.net = NETS[m[2].strip()]
                if m[1] != 'check' or m[2].startswith('FAULT'):
                    print(redact(m[0], env), flush=True)
    finally:
        for p in reversed(started):
            if p.poll() is None:
                p.send_signal(signal.SIGTERM)
                try:
                    p.wait(10)
                except subprocess.TimeoutExpired:
                    p.kill()
        line.close()
        text = redact(open(log, encoding='utf-8', errors='replace').read(), env) if os.path.exists(log) else ''
        with open(os.path.join(args.out, 'client-log.txt'), 'w', encoding='utf-8') as fh:
            fh.write(text)
        shutil.rmtree(work, ignore_errors=True)
    facts = read_log(text.splitlines())
    facts['packs'] = not legs or bool({'pack', 'shove'} & set(legs))
    why = verdict(facts, planned, line.connections)
    page = report(facts, why, args, line)
    with open(os.path.join(args.out, 'walk-tour.md'), 'w', encoding='utf-8') as fh:
        fh.write(page)
    with open(os.path.join(args.out, 'walk-tour.json'), 'w', encoding='utf-8') as fh:
        json.dump(dict(facts, why=why, planned=planned, seed=args.seed), fh, indent=1)
    print(page)
    return 1 if why else 0


if __name__ == '__main__':
    sys.exit(main())
