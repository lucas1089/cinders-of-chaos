"""Manual UI tour only. Never forward subprocess output, even on failure."""
import hashlib
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile
from threading import Thread

HERE = Path(__file__).resolve().parent
GAME = Path('game')
MESSAGE = "Your login data is too long for this server's login protocol."
# path, account, credential, character, required final observation
CASES = (
    ('direct', 8, 12, 8, 'map'),
    ('direct', 12, 23, 20, 'map'),
    ('direct', 16, 24, 16, 'dialog'),
    ('callback', 12, 75, 3, 'empty'),
    ('callback', 12, 75, 20, 'empty'),
    ('direct', 12, 75, 3, 'dialog'),
    ('direct', 12, 75, 20, 'dialog'),
)

def sql(statement):
    socket = (Path(os.environ['UL_WORK']) / 'run/mariadb.sockpath').read_text().strip()
    return subprocess.run(
        ['mariadb', '--no-defaults', '--socket=' + socket, '-uroot', '-BN', 'chaos'],
        input=statement.encode(), capture_output=True, check=True, timeout=15,
    ).stdout.strip()


def letters(n, alphabet='abcdefghijklmnopqrstuvwxyz'):
    return ''.join(secrets.choice(alphabet) for _ in range(n))


def seed(a, p, c):
    # All interpolated values are generated here from fixed ASCII alphabets.
    account = 'cc' + letters(a - 2, 'abcdefghijkmnpqrstuvwxyz23456789')
    character = letters(c).capitalize()
    password = letters(p)
    token_sql = ''
    if p == 75:
        token = secrets.token_hex(32)
        password = 'chaos-sso1:' + token
        digest = hashlib.sha256(token.encode()).hexdigest()
        token_sql = f"""
          INSERT INTO chaos_login_tokens
            (account_id, token_hash, created_at, expires_at, used_at, game_until, claim)
          VALUES (@aid, '{digest}', UNIX_TIMESTAMP(), UNIX_TIMESTAMP()+60, 0, 0, 0);
        """
    if tuple(len(s.encode()) for s in (account, password, character)) != (a, p, c):
        raise ValueError
    # Copy the disposable new_chars spawn and stats. One character per
    # account, with a fresh id even when cases have identical lengths.
    hashed = hashlib.sha1((letters(48) if token_sql else password).encode()).hexdigest()
    count = sql(f"""
      INSERT INTO accounts (name, password, type, creation)
        VALUES ('{account}', '{hashed}', 1, UNIX_TIMESTAMP());
      SET @aid = LAST_INSERT_ID();
      INSERT INTO players (name, group_id, account_id, vocation, level, experience,
        health, healthmax, mana, manamax, cap, soul, sex, looktype, lookhead, lookbody,
        looklegs, lookfeet, lookaddons, town_id, posx, posy, posz, lastlogin)
      SELECT '{character}', 1, @aid, vocation, level, experience,
        health, healthmax, mana, manamax, cap, soul, sex, looktype, lookhead, lookbody,
        looklegs, lookfeet, lookaddons, town_id, posx, posy, posz, 0
      FROM players WHERE account_id IN (SELECT id FROM accounts WHERE name LIKE 'lcp%');
      SELECT ROW_COUNT();
      INSERT INTO player_storage (player_id, `key`, value)
        SELECT id, 7100252, 101 FROM players WHERE account_id = @aid;
      {token_sql}
    """)
    if count != b'1':
        raise ValueError
    return account, password, character



# The only bridge between subprocesses and the CI log/artifact. Match exact
# client lines, never interpolate captured strings, exceptions or SQL errors.
VISIBLE = {
    'none': 'no message box',
    'withheld': 'unrecognized message withheld',
    'unavailable': 'widget unavailable',
    'capacity': MESSAGE,
    'connecting': 'Connecting to login server...',
    'credentials': 'Account name or password is not correct.',
    'guard': 'Please use the official Cinders of Chaos client.',
    'disconnected': 'You have been disconnected',
    'update': 'Client needs update.',
    'selection': 'You must select a character to login!',
}
STAGES = ('opened', 'ready', 'direct', 'filled', 'request-7171', 'connected-7171',
          'list', 'play', 'selected', 'connected-7172', 'started', 'map', 'stable',
          'empty', 'dialog')
EVENTS = STAGES + ('unexpected', 'probe-error', 'login-error', 'connection-error',
                   'connection-closed',
                   'game-ended', 'timeout')
CLIENT = {('login-bytes: ' + key).encode(): key for key in EVENTS}
CLIENT.update({f'ERROR: Game login RSA block exceeds capacity ({size} > 128 bytes)'.encode():
               f'overflow-{size}' for size in (129, 163, 180)})
BOXES = {('login-bytes: visible-' + key).encode(): value for key, value in VISIBLE.items()}


def server_lines(lines):
    """Discard timestamps, identities, IPs and all variable text."""
    for line in lines:
        if b'Server Online' in line:
            yield 'Server Online'
        elif b'disconnected for exceeding packet per second limit' in line:
            yield 'disconnected for exceeding packet per second limit'
        elif b'[ClientGuard]' in line:
            for key in ('no answer to the client check within 10 s', 'game login refused',
                        'login refused', 'kicked'):
                if key.encode() in line:
                    yield key
                    break
        elif b' has logged in' in line:
            yield 'has logged in'
        elif b' has logged out' in line:
            yield 'has logged out'


def expected(case):
    path, a, p, c, end = case
    steps = ['opened', 'ready', 'filled' if path == 'callback' else 'direct']
    if end != 'empty':
        steps += ['request-7171', 'connected-7171', 'list', 'play', 'selected', 'connected-7172']
    if end == 'dialog':
        # 62 fixed bytes plus three separators and the eight-digit time step.
        steps.append(f'overflow-{73 + a + p + c}')
    if end == 'map':
        return steps + ['started', 'map', 'stable']
    return steps + [end]


class Trace:
    def __init__(self, emit):
        self.emit = emit
        self.steps = []
        self.last = 'before client'
        self.visible = 'not observed'

    def read(self, stream):
        for raw in stream:
            line = raw.rstrip(b'\r\n')
            if line in BOXES:
                self.visible = BOXES[line]
                self.emit('visible: ' + self.visible)
            elif line in CLIENT:
                step = CLIENT[line]
                self.steps.append(step)
                if step in STAGES:
                    self.last = step
                self.emit('client: ' + step)
            elif line.startswith(b'ERROR: Game login RSA block exceeds capacity'):
                self.steps.append('unexpected')
                self.emit('client: unexpected capacity error')
            elif line.startswith((b'ERROR: protected lua call failed', b'ERROR: Lua exception')):
                self.emit('client: Lua error')


def client(env, trace):
    # Iterate the pipe as lines arrive. A blocked read must not defeat the
    # independent process deadline, even if the Lua watchdog itself fails.
    with subprocess.Popen(['./chaos-client'], cwd=GAME, env=env, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT) as proc:
        reader = Thread(target=trace.read, args=(proc.stdout,), daemon=True)
        reader.start()
        try:
            proc.wait(timeout=150)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            trace.emit('client: process timeout')
        reader.join(timeout=5)
        return not reader.is_alive() and proc.returncode == 0


def run(case, trace):
    path, a, p, c, end = case
    account, password, character = seed(a, p, c)
    with tempfile.TemporaryDirectory() as home:
        env = {k: os.environ[k] for k in ('PATH', 'DISPLAY', 'XAUTHORITY', 'LANG') if k in os.environ}
        env.update(HOME=home, LIBGL_ALWAYS_SOFTWARE='1', ALSOFT_DRIVERS='null',
                   CHAOS_UPDATE_OFF='1', CHAOS_UITOUR='1', LOGIN_PATH=path,
                   CHAOS_LIVE_ACCOUNT=account, CHAOS_LIVE_PASSWORD=password,
                   CHAOS_LIVE_CHARACTER=character)
        ok = client(env, trace)
    if p == 75:
        used = sql(f"""SELECT used_at > 0 FROM chaos_login_tokens
                       WHERE account_id = (SELECT id FROM accounts WHERE name='{account}');""")
        ok = ok and used == (b'0' if end == 'empty' else b'1')
    if end == 'dialog':
        ok = ok and trace.visible == MESSAGE
    return ok and trace.steps == expected(case)


def matrix(emit, log):
    summary = []
    blocked = False
    for case in CASES:
        path, a, p, c, _ = case
        label = f'{path} {a}+{p}+{c} bytes'
        if blocked:
            summary.append('SKIP ' + label)
            continue
        emit(label)
        trace = Trace(emit)
        passed = False
        try:
            offset = log.stat().st_size
            passed = run(case, trace)
            with log.open('rb') as server:
                server.seek(offset)
                events = list(server_lines(server))
                for event in events or ['no matching lines']:
                    emit('server: ' + event)
        except Exception:
            emit('fixture, process or log error')
            passed = False
        result = 'PASS' if passed else 'FAIL'
        blocked = not summary and not passed
        summary.append(f'{result} {label} | last: {trace.last} | visible: {trace.visible}')
        emit(summary[-1])
    emit('Summary')
    for line in summary:
        emit(line)
    return int(any(line.startswith('FAIL') for line in summary))


def main():
    if os.environ.get('GITHUB_ACTIONS') != 'true' or os.environ.get('UT_ONLY') != 'login_bytes':
        return 1
    report = Path(os.environ['RUNNER_TEMP']) / 'login-bytes.txt'
    with report.open('w', encoding='utf-8') as output:
        def emit(line):
            print(line, flush=True)
            print(line, file=output, flush=True)

        try:
            log = Path(os.environ['UL_WORK']) / 'tfs.log'
            with log.open('rb') as server:
                if 'Server Online' in server_lines(server):
                    emit('server: Server Online')
            prepare()
            return matrix(emit, log)
        except Exception:
            emit('FAIL before client: fixture or process')
            return 1


def prepare():
    sql((HERE.parents[1] / 'server/sql/chaos_account_oauth.sql').read_text())
    # The engine mirrors stdout into APP_NAME.log in its working directory.
    for name in ('CindersOfChaos.log', 'packet.log'):
        (GAME / name).symlink_to(os.devnull)
    modules = GAME / 'modules'
    shutil.copyfile(HERE / 'login_bytes.lua', modules / 'test_uitour/uitour.lua')
    with (modules / 'client_chaos_sociallogin/sociallogin.lua').open('ab') as social:
        social.write(b'\n' + (HERE / 'login_bytes_poll.lua').read_bytes())


if __name__ == '__main__':
    raise SystemExit(main())
