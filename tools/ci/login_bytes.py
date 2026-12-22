"""Manual UI tour only. Never forward subprocess output, even on failure."""
import hashlib
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import tempfile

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
STEPS = re.compile(rb'login-bytes: (direct|filled|list|play|empty|dialog|map|unexpected|timeout)\s*$')
OVERFLOW = re.compile(rb'Game login RSA block exceeds capacity \((\d+) > 128 bytes\)')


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


def observe(output):
    steps = []
    for line in output.splitlines():
        match = STEPS.search(line)
        if match:
            steps.append(match[1].decode())
        overflow = OVERFLOW.search(line)
        if overflow:
            steps.append('overflow-' + overflow[1].decode() if overflow[1] in
                         (b'129', b'163', b'180') else 'unexpected')
    return steps


def expected(case):
    path, a, p, c, end = case
    steps = ['filled' if path == 'callback' else 'direct']
    if end != 'empty':
        steps += ['list', 'play']
    if end == 'dialog':
        # 62 fixed bytes plus three separators and the eight-digit time step.
        steps.append(f'overflow-{73 + a + p + c}')
    return steps + [end]


def run(case):
    path, a, p, c, end = case
    print(f'{path} {a}+{p}+{c} bytes', flush=True)
    account, password, character = seed(a, p, c)
    with tempfile.TemporaryDirectory() as home:
        env = {k: os.environ[k] for k in ('PATH', 'DISPLAY', 'XAUTHORITY', 'LANG') if k in os.environ}
        env.update(HOME=home, LIBGL_ALWAYS_SOFTWARE='1', ALSOFT_DRIVERS='null',
                   CHAOS_UPDATE_OFF='1', CHAOS_UITOUR='1', LOGIN_PATH=path,
                   CHAOS_LIVE_ACCOUNT=account, CHAOS_LIVE_PASSWORD=password,
                   CHAOS_LIVE_CHARACTER=character)
        try:
            proc = subprocess.run(['./chaos-client'], cwd=GAME, env=env, timeout=150,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            steps = observe(proc.stdout)
            ok = proc.returncode == 0
        except subprocess.TimeoutExpired as exc:
            steps = observe(exc.stdout or b'') + ['timeout']
            ok = False
    # Only fixed words and a constant matched to an actual visible label.
    print(' -> '.join(steps), flush=True)
    if 'dialog' in steps:
        print(MESSAGE, flush=True)
    if p == 75:
        used = sql(f"""SELECT used_at > 0 FROM chaos_login_tokens
                       WHERE account_id = (SELECT id FROM accounts WHERE name='{account}');""")
        ok = ok and used == (b'0' if end == 'empty' else b'1')
    return ok and steps == expected(case), 'map' in steps


def main():
    if os.environ.get('GITHUB_ACTIONS') != 'true' or os.environ.get('UT_ONLY') != 'login_bytes':
        return 1
    sql((HERE.parents[1] / 'server/sql/chaos_account_oauth.sql').read_text())
    # The engine mirrors stdout into APP_NAME.log in its working directory.
    for name in ('CindersOfChaos.log', 'packet.log'):
        (GAME / name).symlink_to(os.devnull)
    modules = GAME / 'modules'
    shutil.copyfile(HERE / 'login_bytes.lua', modules / 'test_uitour/uitour.lua')
    with (modules / 'client_chaos_sociallogin/sociallogin.lua').open('ab') as social:
        social.write(b'\n' + (HERE / 'login_bytes_poll.lua').read_bytes())
    failed = False
    for index, case in enumerate(CASES):
        passed, entered = run(case)
        print('PASS' if passed else 'FAIL', flush=True)
        if not passed:
            if index == 0 or (entered and case[-1] != 'map'):
                return 1
            failed = True
    return int(failed)


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception:
        # Database errors and client output can contain private strings.
        raise SystemExit('FAIL: fixture or process') from None
