#!/usr/bin/env python3
"""Test build of the client's runtime protection (O1142, .github/workflows/client-hardened-test.yml, docs/SEGURANCA.md 6).

  hardened_client.py swap CLIENT_DIR EXE        CLIENT_DIR (the client download of a winpkg-N) gets the protected EXE, the start
                                                file and the note for the testers, and loses launcher.json (no update puts the
                                                players' exe back)
  hardened_client.py check CLIENT_DIR locked|open [--out FILE]
                                                Windows: starts the client through its launcher and asks, as a normal program of
                                                the same user, for the right to read its memory. locked: refused from the moment
                                                the client logs its lock, every lock step taken, no debugger seen. open: the
                                                players' build, allowed; the control that the question itself works.
Nothing is read from the game: the handle is closed at once. The pure parts are tested by hardened_client_test.py.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'client', 'tools'))
import hardening_manifest  # noqa: E402

NEEDED = ('Chaos.exe', 'CindersLauncher.exe', 'chaos.pack', 'chaos_hardening.json')
EXTRA = os.path.join(ROOT, 'tools', 'windows', 'hardened-test')
STEPS = {'dacl', 'nodebugpriv', 'imageload', 'extpoints'}   # chaosproclock.h, plan(Windows, release)
ACCESS_DENIED = 5


def info(client):
    """(client build, needs the pair key) of a client folder"""
    with open(os.path.join(client, 'chaos_hardening.json'), encoding='utf-8') as f:
        doc = json.load(f)
    hardening_manifest.show_lines(doc)   # raises on another format
    return int(doc['client_build']), bool(doc['protections'].get('pair_key')), doc


def swap(client, exe):
    missing = [n for n in NEEDED if not os.path.isfile(os.path.join(client, n))]
    if missing:
        raise ValueError('not a client download: no ' + ', '.join(missing))
    build, pair_key, doc = info(client)
    if doc['protections'].get('process_lock'):
        raise ValueError('this client already has the runtime protection')
    shutil.copyfile(exe, os.path.join(client, 'Chaos.exe'))
    if os.path.exists(os.path.join(client, 'launcher.json')):
        os.remove(os.path.join(client, 'launcher.json'))
    with open(os.path.join(client, 'chaos_build.txt'), 'w', encoding='ascii') as f:
        f.write('%d\n' % build)
    doc['protections'].update(anti_debug=True, process_lock=True)
    with open(os.path.join(client, 'chaos_hardening.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(doc, f, indent=1, sort_keys=True)
        f.write('\n')
    for name in sorted(os.listdir(EXTRA)):
        with open(os.path.join(EXTRA, name), encoding='utf-8') as f:
            text = f.read()
        # Notepad shows the accents with the mark; cmd needs plain ASCII and CRLF
        enc = 'utf-8-sig' if name.endswith('.txt') else 'ascii'
        with open(os.path.join(client, name), 'w', encoding=enc, newline='\r\n') as f:
            f.write(text)
    return build


def judge(expect, log, tries):
    """The faults of one start. log: the client's own log; tries: [(the lock was in the log before this try, error or 0)]"""
    out = []
    guard = re.search(r'Runtime guard: (\S+) \((\w+) build', log)
    lock = re.search(r'Process lock: (.+)', log)
    if not guard or not lock:
        return ['the client did not log its protection']
    after = [err for logged, err in tries if logged]
    if not after:
        out.append('the client ended before its memory could be asked for')
    if expect == 'open':
        if guard.group(2) != 'development':
            out.append('the control is a protected build')
        if any(after):
            out.append('the control refused too (error %s): this check says nothing' % sorted(set(after)))
        return out
    if guard.group(2) != 'release':
        out.append('not a protected build')
    if guard.group(1) != 'clean':
        out.append('the client saw ' + guard.group(1))
    taken = {s.strip()[:-1] for s in lock.group(1).split(',') if s.strip().endswith('+')}
    if STEPS - taken:
        out.append('lock steps not taken: ' + ', '.join(sorted(STEPS - taken)))
    wrong = sorted({e for e in after if e != ACCESS_DENIED})
    if wrong:
        out.append('another program could open the game to read its memory' if 0 in wrong else 'unexpected errors %s' % wrong)
    return out


def drop_debug_privilege(ctypes, k32, adv):
    """the runner is an administrator and may have the debug right switched on; a player's other programs do not"""
    class Luid(ctypes.Structure):
        _fields_ = [('low', ctypes.c_uint32), ('high', ctypes.c_int32)]

    class Privileges(ctypes.Structure):
        _fields_ = [('count', ctypes.c_uint32), ('luid', Luid), ('attributes', ctypes.c_uint32)]

    token = ctypes.c_void_p()
    if not adv.OpenProcessToken(ctypes.c_void_p(k32.GetCurrentProcess()), 0x28, ctypes.byref(token)):
        raise OSError('OpenProcessToken %d' % ctypes.get_last_error())
    p = Privileges(count=1)
    adv.LookupPrivilegeValueW(None, 'SeDebugPrivilege', ctypes.byref(p.luid))
    p.attributes = 0
    if not adv.AdjustTokenPrivileges(token, False, ctypes.byref(p), 0, None, None):
        raise OSError('AdjustTokenPrivileges %d' % ctypes.get_last_error())
    k32.CloseHandle(token)


def pids(name):
    out = subprocess.run(['tasklist', '/fo', 'csv', '/nh', '/fi', 'imagename eq ' + name], capture_output=True, text=True).stdout
    return [int(m) for m in re.findall(r'^"%s","(\d+)"' % re.escape(name), out, re.M | re.I)]


def logs(client):
    """the engine writes its log (named after init.lua's APP_NAME) in the folder it runs in; the launcher runs it in its own"""
    return [os.path.join(client, n) for n in sorted(os.listdir(client)) if n.lower().endswith('.log')]


def read_log(client):
    text = ''
    for path in logs(client):
        with open(path, encoding='utf-8', errors='replace') as f:
            text += f.read()
    return text


def check(client, expect, out_file, seconds=75):
    import ctypes
    k32 = ctypes.WinDLL('kernel32', use_last_error=True)
    adv = ctypes.WinDLL('advapi32', use_last_error=True)
    k32.GetCurrentProcess.restype = ctypes.c_void_p
    k32.OpenProcess.restype = ctypes.c_void_p
    k32.CloseHandle.argtypes = [ctypes.c_void_p]
    drop_debug_privilege(ctypes, k32, adv)
    if pids('Chaos.exe'):
        raise RuntimeError('a client is already running')
    shutil.rmtree(os.path.join(os.environ['APPDATA'], 'CindersOfChaos'), ignore_errors=True)   # the runner's own, from the other start
    env = dict(os.environ, CHAOS_UPDATE_OFF='1')
    client = os.path.abspath(client)
    for path in logs(client):   # an earlier start must not speak for this one
        os.remove(path)
    with open(os.path.join(client, 'chaos_build.txt'), 'w', encoding='ascii') as f:
        f.write('%d\n' % info(client)[0])
    started = subprocess.run([os.path.join(client, 'CindersLauncher.exe'), '--play-local', '--dir', client], env=env)
    print('launcher: exit %d' % started.returncode)
    tries, seen, gone = [], 0, 0
    end = time.monotonic() + seconds
    while time.monotonic() < end and gone < 5:
        found = pids('Chaos.exe')
        gone = 0 if found or not seen else gone + 1
        for pid in found:
            seen = pid
            logged = 'Process lock:' in read_log(client)
            ctypes.set_last_error(0)
            handle = k32.OpenProcess(0x0010, False, pid)   # PROCESS_VM_READ
            err = 0 if handle else ctypes.get_last_error()
            if handle:
                k32.CloseHandle(ctypes.c_void_p(handle))
            if err != 87:   # the process ended between the two calls
                tries.append((logged, err))
        time.sleep(0.5)
    log = read_log(client)
    alive = bool(pids('Chaos.exe'))
    if seen:
        subprocess.run(['taskkill', '/f', '/im', 'Chaos.exe'], capture_output=True)
    faults = judge(expect, log, tries)
    after = [e for logged, e in tries if logged]
    lines = ['expected: ' + expect, 'process seen: %s' % ('yes' if seen else 'no'),
             'still running after %d s: %s' % (seconds, 'yes' if alive else 'no'),
             'asked %d times after the lock, refused %d' % (len(after), sum(1 for e in after if e))]
    lines += re.findall(r'(?:Runtime guard|Process lock): .*', log)
    lines += ['FAULT ' + f for f in faults] or ['OK']
    text = '\n'.join(lines) + '\n'
    print(text)
    if faults:
        print('--- end of the client log ---\n' + '\n'.join(log.splitlines()[-40:]))
    if out_file:
        with open(out_file, 'w', encoding='utf-8') as f:
            f.write(text)
    return 1 if faults else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('swap')
    s.add_argument('client')
    s.add_argument('exe')
    c = sub.add_parser('check')
    c.add_argument('client')
    c.add_argument('expect', choices=('locked', 'open'))
    c.add_argument('--out')
    i = sub.add_parser('info')
    i.add_argument('client')
    a = ap.parse_args(argv)
    try:
        if a.cmd == 'swap':
            print('client build %d: the protected exe is in' % swap(a.client, a.exe))
            return 0
        if a.cmd == 'info':
            build, pair_key, _ = info(a.client)
            print('client_build=%d\npair_key=%s' % (build, 'ON' if pair_key else 'OFF'))
            return 0
        return check(a.client, a.expect, a.out)
    except (ValueError, OSError, RuntimeError) as e:
        print('hardened_client: %s' % e, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
