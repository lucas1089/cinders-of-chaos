#!/usr/bin/env python3
"""Test of r2_downloads.py (O1138): the signature on the two published examples of the signing rules, then every command
against a fake R2 on this machine that checks the signature and the SHA-256 itself; no network, made-up keys.

  python3 -I server/deploy/r2_downloads_test.py
"""
import contextlib
import datetime
import hashlib
import http.server
import importlib.util
import io
import json
import os
import re
import stat
import sys
import tempfile
import threading
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('r2_downloads', os.path.join(HERE, 'r2_downloads.py'))
sys.dont_write_bytecode = True
r2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r2)
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL: ' + str(what))


# ---- the published examples of AWS Signature Version 4 (its documentation's own example key, no real account)
KEY, SEC = 'AKIAIOSFODNN7' + 'EXAMPLE', 'wJalrXUtnFEMI/K7MDENG/bPxRfiCY' + 'EXAMPLEKEY'
WHEN = datetime.datetime(2013, 5, 24, tzinfo=datetime.timezone.utc)
HOST = 'examplebucket.s3.amazonaws.com'
h = r2.sign('GET', HOST, '/test.txt', {}, {'range': 'bytes=0-9'}, r2.EMPTY, KEY, SEC, 'us-east-1', WHEN)
check(h['Authorization'].endswith('Signature=f0e8bdb87c964420e857bd35b5d6ed310bd44f0170aba48dd91039c6036bdb41'), 'example GET')
h = r2.sign('GET', HOST, '/', {'max-keys': '2', 'prefix': 'J'}, {}, r2.EMPTY, KEY, SEC, 'us-east-1', WHEN)
check(h['Authorization'].endswith('Signature=34b48302e7b5fa45bde8084f4b7868a86f0a534bc59db6670ed5711ef69dc6f7'), 'example list')

ACC, BUCKET, ADDR, KID, SECRET = 'ab' * 16, 'chaos-downloads', 'dl.example.org', '12' * 16, 'cd' * 32
SITE, LIVE = 'www.example.org', []
STORE, CALLS, MODE = {}, [], {'public': True, 'put': 200, 'site': True}


class Fake(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def answer(self, code, body=b'', **headers):
        self.send_response(code)
        for k, v in headers.items():
            self.send_header(k.replace('_', '-'), v)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def handle_one(self):
        url = urllib.parse.urlsplit(self.path)
        size = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(size)
        CALLS.append((self.command, self.headers['Host'], url.path))
        if self.headers['Host'] == SITE:  # the website: what Apache does with the .htaccess (tried by hand on a real one)
            blob = url.path[len('/updates/live/'):]
            sha = next((m for m in r2.marks(LIVE[0]) if m == blob[-64:]), None)
            if MODE['site'] and os.path.exists(os.path.join(LIVE[0], '.htaccess')) and sha:
                folder = 'native' if blob.startswith('native/') else 'files'
                return self.answer(302, Location='https://%s/updates/%s/%s/%s' % (ADDR, folder, sha[:2], sha))
            return self.answer(206, b'x')
        if self.headers['Host'] == ADDR:  # the public side: no signature
            data = STORE.get(url.path[1:])
            if data is None or not MODE['public']:
                return self.answer(404)
            return self.answer(206, data[:1], Content_Range='bytes 0-0/%d' % len(data))
        auth = self.headers.get('Authorization', '')
        names = re.search('SignedHeaders=([^,]+)', auth).group(1).split(';')
        sent = {n: self.headers[n] for n in names if n not in ('host', 'x-amz-date', 'x-amz-content-sha256')}
        now = datetime.datetime.strptime(self.headers['x-amz-date'], '%Y%m%dT%H%M%SZ')
        want = r2.sign(self.command, self.headers['Host'], url.path, dict(urllib.parse.parse_qsl(url.query)), sent,
                       self.headers['x-amz-content-sha256'], KID, SECRET, 'auto', now)
        if want['Authorization'] != auth:
            return self.answer(403, b'<Error><Code>SignatureDoesNotMatch</Code></Error>')
        check(self.headers['Host'] == ACC + '.r2.cloudflarestorage.com', 'the account host')
        root, _, key = url.path[1:].partition('/')
        if root != BUCKET:
            return self.answer(404, b'<Error><Code>NoSuchBucket</Code></Error>')
        if self.command == 'GET':
            query = dict(urllib.parse.parse_qsl(url.query))
            return self.answer(200, ('<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/"><IsTruncated>false'
                                     '</IsTruncated>%s</ListBucketResult>' % ''.join(
                                         '<Contents><Key>%s</Key><Size>%d</Size></Contents>' % (k, len(STORE[k])) for k in sorted(STORE)
                                         if k.startswith(query['prefix']))).encode())
        if self.command == 'DELETE':
            STORE.pop(key, None)
            return self.answer(204)
        if MODE['put'] != 200:
            return self.answer(MODE['put'], b'<Error><Code>AccessDenied</Code></Error>')
        if hashlib.sha256(body).hexdigest() != self.headers['x-amz-content-sha256']:
            return self.answer(400, b'<Error><Code>XAmzContentSHA256Mismatch</Code></Error>')
        STORE[key] = body
        check('immutable' in self.headers['Cache-Control'] and (key.startswith('updates/') or 'attachment' in self.headers['Content-Disposition']), 'PUT headers')
        self.answer(200)

    do_GET = do_PUT = do_DELETE = handle_one


srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Fake)
threading.Thread(target=srv.serve_forever, daemon=True).start()
os.environ['CHAOS_R2_TEST'] = '127.0.0.1:%d' % srv.server_port
WIN, LINUX = r2.NAMES

with tempfile.TemporaryDirectory() as tmp:
    env, dl = os.path.join(tmp, 'etc', 'r2.env'), os.path.join(tmp, 'dl')
    os.mkdir(dl)

    def run(*args, stdin=''):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = r2.main(['--env', env, '--dl', dl] + list(args), io.StringIO(stdin))
        text = out.getvalue() + err.getvalue()
        check(SECRET not in text and KID not in text, 'no key in the output of %s: %s' % (args, text))
        return rc, text

    def release(n, prev=True):
        """what chaos_kit_update.sh writes"""
        path = os.path.join(dl, 'downloads.json')
        if prev and os.path.exists(path):
            os.replace(path, path + '.prev')
        files = {}
        for name in r2.NAMES:
            data = ('%s of %d' % (name, n)).encode() * 1000
            with open(os.path.join(dl, name), 'wb') as f:
                f.write(data)
            files[name] = {'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
        with open(path, 'w') as f:
            json.dump({'release': n, 'tag': 'winpkg-%d' % n, 'updated': 'x', 'files': files}, f)

    listed = lambda: json.load(open(os.path.join(dl, 'downloads.json')))
    place = lambda n, name: 'winpkg-%d/%s/%s' % (n, hashlib.sha256(('%s of %d' % (name, n)).encode() * 1000).hexdigest()[:12], name)
    good = ('set', ACC, BUCKET, ADDR)
    rc, out = run('status')
    check(rc == 0 and 'r2=off' in out and 'access=not set yet' in out, 'status before: ' + out)
    check(run('push')[0] == 1, 'push before set')
    # refusals write nothing
    for args, key, what in ((good, '', 'no key'), (good, KID, 'one value'), (good, KID + ' ' + SECRET[:-1], 'a short secret'),
                            (('set', 'xyz', BUCKET, ADDR), KID + ' ' + SECRET, 'account'),
                            (('set', ACC, 'Bad_Bucket', ADDR), KID + ' ' + SECRET, 'bucket'),
                            (('set', ACC, BUCKET, 'localhost'), KID + ' ' + SECRET, 'address'),
                            (('set', ACC, BUCKET, 'pub-1.r2.dev'), KID + ' ' + SECRET, 'r2.dev'),
                            (good, KID + ' ' + 'ef' * 32, 'a wrong secret'),
                            (('set', ACC, 'other-bucket', ADDR), KID + ' ' + SECRET, 'a bucket that is not there')):
        rc, out = run(*args, stdin=key)
        check(rc == 1 and not os.path.exists(env), 'set refuses %s: %s' % (what, out))
    rc, out = run('set', ACC.upper(), BUCKET, 'https://DL.example.org/', stdin=KID + '\r\n' + SECRET + '\n')
    check(rc == 0 and stat.S_IMODE(os.stat(env).st_mode) == 0o600 and 'CHAOS_R2_ADDRESS=%s\n' % ADDR in open(env).read(), 'set: ' + out)
    check(run(*good)[0] == 0 and SECRET in open(env).read(), 'an empty key keeps the saved one')

    check(run('push')[0] == 1, 'push without a release')
    release(10)
    # nothing on the page changes while the public address does not serve the file
    MODE['public'] = False
    rc, out = run('push')
    check(rc == 1 and 'Custom Domains' in out and 'url' not in listed()['files'][WIN] and 'r2=off' in run('status')[1], 'address not connected: ' + out)
    MODE['public'] = True
    STORE.clear()
    MODE['put'] = 403
    rc, out = run('push')
    check(rc == 1 and 'no right' in out and 'url' not in listed()['files'][WIN], 'upload refused: ' + out)
    MODE['put'] = 200
    with open(os.path.join(dl, WIN), 'r+b') as f:
        f.write(b'X')  # damaged, the same size: R2 refuses it by its SHA-256
    check(run('push')[0] == 1 and 'url' not in listed()['files'][WIN], 'a damaged file is refused')
    release(10, prev=False)
    rc, out = run('push')
    d = listed()
    check(rc == 0 and d['files'][WIN]['url'] == 'https://%s/%s' % (ADDR, place(10, WIN)) and d['release'] == 10
          and d['files'][LINUX]['url'].endswith(place(10, LINUX)) and 'links=2/2' in out, 'push: ' + out)
    check(stat.S_IMODE(os.stat(os.path.join(dl, 'downloads.json')).st_mode) == 0o644, 'the web server reads the list')
    check(os.path.exists(os.path.join(dl, WIN)), 'the local file stays')
    rc, out = run('status')
    check('r2=on' in out and 'links=2/2' in out and 'access=ok' in out and 'release=10' in out, 'status: ' + out)
    del CALLS[:]
    check(run('push')[0] == 0 and not [c for c in CALLS if c[0] == 'PUT'], 'push again sends nothing')
    # the same number built again (O1168): other bytes, another address
    STORE['winpkg-8/' + WIN] = b'x'  # the address form of before
    d['files'][WIN].update(sha256=hashlib.sha256(b'again' * 9000).hexdigest(), size=45000)
    del d['files'][WIN]['url']
    with open(os.path.join(dl, WIN), 'wb') as f:
        f.write(b'again' * 9000)
    with open(os.path.join(dl, 'downloads.json'), 'w') as f:
        json.dump(d, f)
    rc, out = run('push')
    again = listed()['files'][WIN]['url'].split('/', 3)[3]
    check(rc == 0 and again != place(10, WIN) and len(STORE[again]) == 45000 and 'winpkg-8/' + WIN not in STORE, 'release 10 built again: ' + out)
    del STORE[again]
    release(10, prev=False)
    check(run('push')[0] == 0, 'back to the first bytes')
    # the next releases: this one and the one before stay, what is not ours is never touched
    STORE['winpkg-9/notes.txt'] = STORE['mine/' + WIN] = b'x'
    release(11)
    check(run('push')[0] == 0 and place(10, WIN) in STORE, 'release 11 keeps 10')
    release(12)
    rc, out = run('push')
    check(rc == 0 and sorted(STORE) == sorted([place(n, f) for n in (11, 12) for f in r2.NAMES]
                                              + ['winpkg-9/notes.txt', 'mine/' + WIN]), 'old releases removed: %s' % sorted(STORE))
    # off: both lists lose their addresses, so a rollback does not bring one back
    before = dict(STORE)
    rc, out = run('off')
    prev = json.load(open(os.path.join(dl, 'downloads.json.prev')))
    check(rc == 0 and 'url' not in listed()['files'][WIN] and 'url' not in prev['files'][WIN] and STORE == before, 'off: ' + out)
    check('r2=off' in run('status')[1] and SECRET in open(env).read(), 'off keeps the settings')

    # ---- the client update (O1139)
    live = os.path.join(tmp, 'site', 'updates', 'live')
    os.makedirs(live)
    LIVE.append(live)
    URL = 'https://%s/updates/live/manifest.json' % SITE

    def game(*args, url=URL):
        return run('--live', live, '--url', url, *args)

    def publish(n, *names):
        """a manifest with a small file and the big ones of these names, in files/ and (exe) native/"""
        sha = {}
        m = {'version': n, 'files': [], 'native': {'files': []}}
        for name in ('small',) + names:
            data = name.encode() * (10 if name == 'small' else r2.GAME_MIN // 2)
            h = sha[name] = hashlib.sha256(data).hexdigest()
            folder = 'native' if name.endswith('.exe') else 'files'
            os.makedirs(os.path.join(live, folder, h[:2]), exist_ok=True)
            with open(os.path.join(live, folder, h[:2], h), 'wb') as f:
                f.write(data)
            if folder == 'native':
                m['native']['files'].append({'path': name, 'sha256': h, 'size': len(data)})
            else:
                m['files'].append({'path': name, 'blob': h, 'blob_size': len(data)})
        with open(os.path.join(live, 'manifest.json'), 'w') as f:
            json.dump({'payload': json.dumps(m)}, f)
        return {k: 'updates/%s/%s/%s' % ('native' if k.endswith('.exe') else 'files', h[:2], h) for k, h in sha.items()}

    ours = lambda: sorted(k for k in STORE if k.startswith('updates/'))
    ht, mdir = os.path.join(live, '.htaccess'), os.path.join(live, '.r2')
    check('game=off' in game('status')[1], 'nothing published: status')
    check(game('game-push')[0] == 1 and not os.path.exists(ht), 'nothing published: no push')
    one = publish(1, 'pair', 'chaos.exe')
    # a failure on the way: the site goes on sending the files itself
    MODE['public'] = False
    check(game('game-push')[0] == 1 and not os.path.exists(ht) and not r2.marks(live), 'an address that does not serve marks nothing')
    MODE['public'], MODE['site'] = True, False
    rc, out = game('game-push')
    check(rc == 1 and 'mod_rewrite' in out and not os.path.exists(ht) and 'CHAOS_R2_GAME_ON=yes' not in open(env).read(),
          'a web server that does not redirect: undone: ' + out)
    MODE['site'] = True
    check(game('game-push', url='')[0] == 1 and not os.path.exists(ht), 'no site address: undone')
    with open(ht, 'w') as f:
        f.write('Options -Indexes\n')
    check(game('game-push')[0] == 1 and game('game-off')[0] == 1 and open(ht).read() == 'Options -Indexes\n', 'a foreign .htaccess is not touched')
    os.unlink(ht)
    rc, out = game('game-push')
    check(rc == 0 and 'game=on' in out and 'game_files=2/2' in out and ours() == sorted([one['pair'], one['chaos.exe']]), 'game-push: ' + out)
    check(r2.marks(live) == {one['pair'][-64:], one['chaos.exe'][-64:]} and stat.S_IMODE(os.stat(ht).st_mode) == 0o644
          and stat.S_IMODE(os.stat(mdir).st_mode) == 0o755, 'only the big files are marked, the web server reads both')
    check('https://%s/updates/$1' % ADDR in open(ht).read() and os.path.realpath(mdir) in open(ht).read(), 'the rules')
    check('CHAOS_R2_GAME_ON=yes' in open(env).read() and 'CHAOS_R2_ON=no' in open(env).read(), 'a switch of its own')
    rc, out = game('status')
    check('r2=off' in out and 'game=on' in out and 'game_files=2/2' in out and 'game_version=1' in out, 'status: ' + out)
    del CALLS[:]
    rc, out = game('game-push')
    check(rc == 0 and 'sent=0' in out and not [c for c in CALLS if c[0] in ('PUT', 'DELETE')], 'again: nothing sent')
    # the public address goes away while two files are marked: neither may be sent on to it (O1168)
    MODE['public'] = False
    check(game('game-push')[0] == 1 and not r2.marks(live), 'a dead address: the site sends every file itself')
    MODE['public'] = True
    check(game('game-push')[0] == 0 and len(r2.marks(live)) == 2, 'and back')
    # version 2 changes one file; until it is sent, the new one has no mark
    two = publish(2, 'pair', 'chaos2.exe')
    check('game_files=1/2' in game('status')[1], 'a new version: ' + game('status')[1])
    rc, out = game('game-push')
    check(rc == 0 and 'sent=1' in out and one['chaos.exe'] in STORE and one['chaos.exe'][-64:] in r2.marks(live), 'the version before stays')
    three = publish(3, 'pair3', 'chaos2.exe')
    STORE['updates/readme'] = b'x'
    rc, out = game('game-push')
    check(rc == 0 and 'removed=1' in out and ours() == sorted([two['pair'], two['chaos2.exe'], three['pair3'], 'updates/readme'])
          and one['chaos.exe'][-64:] not in r2.marks(live), 'older ones go, foreign files stay: %s %s' % (out, ours()))
    # a file lost in the bucket loses its mark before it is sent again
    del STORE[three['pair3']]
    MODE['put'] = 403
    check(game('game-push')[0] == 1 and three['pair3'][-64:] not in r2.marks(live), 'a lost file comes from the site')
    MODE['put'] = 200
    check(game('game-push')[0] == 0 and three['pair3'] in STORE, 'and is sent again')
    # another address: the marks of the old one are worth nothing
    cfg = open(env).read()
    with open(env, 'w') as f:
        f.write(cfg.replace(ADDR, 'dl2.example.org'))
    check(game('game-push')[0] == 1 and not os.path.exists(ht) and not r2.marks(live), 'another address starts over')
    check('game_note=' in game('status')[1], 'status names the failed sending')
    with open(env, 'w') as f:
        f.write(cfg)
    check(game('game-push')[0] == 0 and os.path.exists(ht), 'back')
    n = len(STORE)
    rc, out = game('game-off')
    check(rc == 0 and not os.path.exists(ht) and not os.path.exists(mdir) and len(STORE) == n
          and 'CHAOS_R2_GAME_ON=no' in open(env).read(), 'game-off: ' + out)

if fails:
    print('%d failure(s)' % fails)
    sys.exit(1)
print('r2_downloads_test: ok')
