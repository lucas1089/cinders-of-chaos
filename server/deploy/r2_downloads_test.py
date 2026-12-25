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
STORE, CALLS, MODE = {}, [], {'public': True, 'put': 200}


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
            return self.answer(200, ('<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/"><IsTruncated>false'
                                     '</IsTruncated>%s</ListBucketResult>' % ''.join(
                                         '<Contents><Key>%s</Key></Contents>' % k for k in sorted(STORE))).encode())
        if self.command == 'DELETE':
            STORE.pop(key, None)
            return self.answer(204)
        if MODE['put'] != 200:
            return self.answer(MODE['put'], b'<Error><Code>AccessDenied</Code></Error>')
        if hashlib.sha256(body).hexdigest() != self.headers['x-amz-content-sha256']:
            return self.answer(400, b'<Error><Code>XAmzContentSHA256Mismatch</Code></Error>')
        STORE[key] = body
        check('immutable' in self.headers['Cache-Control'] and 'attachment' in self.headers['Content-Disposition'], 'PUT headers')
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
    check(rc == 0 and d['files'][WIN]['url'] == 'https://%s/winpkg-10/%s' % (ADDR, WIN) and d['release'] == 10
          and d['files'][LINUX]['url'].endswith('winpkg-10/' + LINUX) and 'links=2/2' in out, 'push: ' + out)
    check(stat.S_IMODE(os.stat(os.path.join(dl, 'downloads.json')).st_mode) == 0o644, 'the web server reads the list')
    check(os.path.exists(os.path.join(dl, WIN)), 'the local file stays')
    rc, out = run('status')
    check('r2=on' in out and 'links=2/2' in out and 'access=ok' in out and 'release=10' in out, 'status: ' + out)
    del CALLS[:]
    check(run('push')[0] == 0 and not [c for c in CALLS if c[0] == 'PUT'], 'push again sends nothing')
    # the next releases: this one and the one before stay, what is not ours is never touched
    STORE['winpkg-9/notes.txt'] = STORE['mine/' + WIN] = b'x'
    release(11)
    check(run('push')[0] == 0 and 'winpkg-10/' + WIN in STORE, 'release 11 keeps 10')
    release(12)
    rc, out = run('push')
    check(rc == 0 and sorted(STORE) == sorted(['winpkg-%d/%s' % (n, f) for n in (11, 12) for f in r2.NAMES]
                                              + ['winpkg-9/notes.txt', 'mine/' + WIN]), 'old releases removed: %s' % sorted(STORE))
    # off: both lists lose their addresses, so a rollback does not bring one back
    before = dict(STORE)
    rc, out = run('off')
    prev = json.load(open(os.path.join(dl, 'downloads.json.prev')))
    check(rc == 0 and 'url' not in listed()['files'][WIN] and 'url' not in prev['files'][WIN] and STORE == before, 'off: ' + out)
    check('r2=off' in run('status')[1] and SECRET in open(env).read(), 'off keeps the settings')

if fails:
    print('%d failure(s)' % fails)
    sys.exit(1)
print('r2_downloads_test: ok')
