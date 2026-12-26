#!/usr/bin/env python3
"""The site's two client packages on Cloudflare R2 (O1138, server/README.md "Client packages on R2 (O1138)"), run by
chaos-ctl.sh r2-set / r2-status / r2-push / r2-off and by the update (chaos_kit_update.sh step 9).

  r2_downloads.py --env FILE --dl DIR set ACCOUNT BUCKET ADDRESS   the key on stdin: "KEYID SECRET" or two lines; empty
                                                                  keeps the saved one. Writes FILE, mode 600
  r2_downloads.py --env FILE --dl DIR status     key=value lines: r2=on|off, bucket=, address=, access=, release=, links=
  r2_downloads.py --env FILE --dl DIR push       sends the files of DIR/downloads.json, checks them at the public address,
                                                 then writes that address into downloads.json (the page links to it)
  r2_downloads.py --env FILE --dl DIR off        takes the addresses out of downloads.json and switches the sending off;
                                                 the saved settings and the bucket stay
  r2_downloads.py ... --live SITE/updates/live --url MANIFEST_URL game-push     the big files of the published client
                                                 update (what the launcher and the game's updater download, O1139)
  r2_downloads.py ... --live SITE/updates/live game-off     the site sends those files itself again

game-push: every blob of 1 MB or more of LIVE/manifest.json goes to updates/files|native/xx/SHA256. One that the public
address serves gets a mark, LIVE/.r2/SHA256, and LIVE/.htaccess sends a request for a marked blob on with a 302. A blob
without a mark (a version published a moment ago) still comes from this machine, and so do the manifest and the small
files. The launcher and the game follow the redirect and check size and SHA-256 as before. At the end the site itself is
asked for one file: anything but that redirect takes the .htaccess away again.

A file goes to winpkg-N/NAME, so a new release never meets an old copy in a cache. R2 compares what it got with the
SHA-256 the request is signed with. The local file always stays: nothing here can leave the page without a download.
Only winpkg-N/NAME of older releases is ever deleted (the release before stays for a rollback). No key is printed or put
on a command line. Standard library only. Exit: 0 ok, 1 failed (the page is as before, the site sends the files itself).
"""
import argparse
import datetime
import hashlib
import hmac
import http.client
import json
import os
import re
import shutil
import ssl
import sys
import tempfile
import urllib.parse
import xml.etree.ElementTree as ET

NAMES = ('CindersOfChaos-Client-Windows.zip', 'CindersOfChaos-Client-Linux.tar.gz')
TYPES = {'.zip': 'application/zip', '.gz': 'application/gzip'}
GAME_MIN = 1024 * 1024  # a smaller blob is not worth the extra request
MAX_PUT = 4995 * 1024 * 1024  # one request holds just under 5 GiB
EMPTY = hashlib.sha256(b'').hexdigest()
RULES = {
    'CHAOS_R2_ACCOUNT': r'[0-9a-f]{32}',
    'CHAOS_R2_BUCKET': r'[a-z0-9][a-z0-9-]{1,61}[a-z0-9]',
    'CHAOS_R2_ADDRESS': r'(?=.{4,253}$)[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)+',
    'CHAOS_R2_KEY_ID': r'[0-9a-f]{32}',
    'CHAOS_R2_SECRET': r'[0-9a-f]{64}',
    'CHAOS_R2_ON': r'yes|no',
    'CHAOS_R2_GAME_ON': r'yes|no',
}


class Failed(Exception):
    """a reason to show; never holds a key"""


def read_env(path):
    out = {}
    try:
        with open(path, encoding='utf-8') as f:
            for line in f:
                m = re.match(r'(CHAOS_R2_[A-Z_]+)=(\S*)\s*$', line)
                if m and m.group(1) in RULES and re.fullmatch(RULES[m.group(1)], m.group(2)):
                    out[m.group(1)] = m.group(2)
    except FileNotFoundError:
        pass
    return out


def write_file(path, text, mode):
    """the whole file at once, never readable by others on the way"""
    folder = os.path.dirname(os.path.realpath(path))
    fd, tmp = tempfile.mkstemp(dir=folder, prefix='.r2-')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(text)
        os.chmod(tmp, mode)
        os.replace(tmp, os.path.realpath(path))
    except BaseException:
        os.unlink(tmp)
        raise


def write_env(path, cfg):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    write_file(path, '# Client packages on Cloudflare R2 (chaos-ctl.sh r2-set, O1138); root only\n'
               + ''.join('%s=%s\n' % (k, cfg[k]) for k in RULES if k in cfg), 0o600)


# ---------------------------------------------------------------- the signed requests (AWS Signature Version 4)
def sign(method, host, path, query, headers, payload, key_id, secret, region, now):
    """the Authorization header; `headers` (lower case names) are all signed, host included"""
    stamp, day = now.strftime('%Y%m%dT%H%M%SZ'), now.strftime('%Y%m%d')
    enc = lambda s: urllib.parse.quote(s, safe='-_.~')
    signed = dict(headers, host=host)
    signed['x-amz-date'] = stamp
    signed['x-amz-content-sha256'] = payload
    names = ';'.join(sorted(signed))
    canonical = '\n'.join([method, urllib.parse.quote(path, safe='/-_.~'),
                           '&'.join('%s=%s' % (enc(k), enc(v)) for k, v in sorted(query.items())),
                           ''.join('%s:%s\n' % (k, signed[k].strip()) for k in sorted(signed)), names, payload])
    scope = '%s/%s/s3/aws4_request' % (day, region)
    text = '\n'.join(['AWS4-HMAC-SHA256', stamp, scope, hashlib.sha256(canonical.encode()).hexdigest()])
    k = ('AWS4' + secret).encode()
    for part in (day, region, 's3', 'aws4_request'):
        k = hmac.new(k, part.encode(), hashlib.sha256).digest()
    sig = hmac.new(k, text.encode(), hashlib.sha256).hexdigest()
    out = dict(headers)
    out.update({'x-amz-date': stamp, 'x-amz-content-sha256': payload, 'Authorization':
                'AWS4-HMAC-SHA256 Credential=%s/%s,SignedHeaders=%s,Signature=%s' % (key_id, scope, names, sig)})
    return out


def connect(host, timeout):
    """https only; CHAOS_R2_TEST=127.0.0.1:PORT sends every request to a test server on this machine instead"""
    test = os.environ.get('CHAOS_R2_TEST', '')
    if re.fullmatch(r'127\.0\.0\.1:[0-9]{1,5}', test):
        return http.client.HTTPConnection(test, timeout=timeout)
    return http.client.HTTPSConnection(host, timeout=timeout, context=ssl.create_default_context())


def request(cfg, method, key='', query=None, headers=None, body=None, payload=EMPTY):
    host = cfg['CHAOS_R2_ACCOUNT'] + '.r2.cloudflarestorage.com'
    path = '/' + cfg['CHAOS_R2_BUCKET'] + ('/' + key if key else '')
    query = query or {}
    h = sign(method, host, path, query, headers or {}, payload, cfg['CHAOS_R2_KEY_ID'], cfg['CHAOS_R2_SECRET'], 'auto',
             datetime.datetime.now(datetime.timezone.utc))
    h['Host'] = host
    q = '&'.join('%s=%s' % (urllib.parse.quote(k, safe='-_.~'), urllib.parse.quote(v, safe='-_.~')) for k, v in sorted(query.items()))
    con = connect(host, 120)
    try:
        con.request(method, path + ('?' + q if q else ''), body=body, headers=h)
        r = con.getresponse()
        return r.status, r.read(4 << 20)
    except (OSError, http.client.HTTPException) as e:
        raise Failed('no answer from R2 (%s)' % type(e).__name__) from None
    finally:
        con.close()


def why(status, body):
    m = re.search(rb'<Code>([A-Za-z]{1,60})</Code>', body)
    code = m.group(1).decode() if m else ''
    hint = {'SignatureDoesNotMatch': 'the secret is not the one of this key id', 'NoSuchBucket': 'no bucket of that name',
            'InvalidAccessKeyId': 'the key id is unknown', 'Unauthorized': 'the key is refused',
            'AccessDenied': 'the key has no right to read and write this bucket'}.get(code, '')
    return 'HTTP %d%s%s' % (status, ' ' + code if code else '', ': ' + hint if hint else '')


def list_keys(cfg, prefix='winpkg-'):
    """{key: size} of the bucket under this prefix"""
    keys, token = {}, None
    for _ in range(50):
        q = {'list-type': '2', 'prefix': prefix}
        if token:
            q['continuation-token'] = token
        status, body = request(cfg, 'GET', query=q)
        if status != 200:
            raise Failed(why(status, body))
        try:
            root = ET.fromstring(body)
        except ET.ParseError:
            raise Failed('R2 answered no list') from None
        text = lambda e, n: next((c.text or '' for c in e if c.tag.rsplit('}', 1)[-1] == n), '')
        keys.update((text(e, 'Key'), int(text(e, 'Size') or 0)) for e in root if e.tag.rsplit('}', 1)[-1] == 'Contents')
        token = text(root, 'NextContinuationToken')
        if text(root, 'IsTruncated') != 'true' or not token:
            break
    return keys


# ---------------------------------------------------------------- the site's list of downloads
def load_list(dl, name='downloads.json'):
    try:
        with open(os.path.join(dl, name), encoding='utf-8') as f:
            d = json.load(f)
        release = int(d['release'])
        files = {n: d['files'][n] for n in NAMES if n in d['files']}
        for n, f in files.items():
            if not (int(f['size']) > 0 and re.fullmatch(r'[0-9a-f]{64}', f['sha256'])):
                raise ValueError(n)
        if release < 1 or not files:
            raise ValueError('empty')
        return d, release, files
    except (OSError, ValueError, KeyError, TypeError):
        return None, 0, {}


def save_list(dl, d):
    write_file(os.path.join(dl, 'downloads.json'), json.dumps(d, separators=(',', ':'), ensure_ascii=False) + '\n', 0o644)


def public_check(cfg, key, size, tries=3):
    """the first byte at the public address: a player can fetch it, a broken download can go on, and the size is right"""
    last = ''
    for _ in range(tries):
        con = connect(cfg['CHAOS_R2_ADDRESS'], 30)
        try:
            con.request('GET', '/' + key, headers={'Host': cfg['CHAOS_R2_ADDRESS'], 'Range': 'bytes=0-0', 'User-Agent': 'chaos-check'})
            r = con.getresponse()
            got = r.getheader('Content-Range', '')
            if r.status == 206 and got == 'bytes 0-0/%d' % size:
                return
            last = 'HTTP %d%s' % (r.status, ', ' + re.sub(r'[^ -~]', '', got)[:60] if got else '')
        except (OSError, http.client.HTTPException) as e:
            last = type(e).__name__
        finally:
            con.close()
    raise Failed('https://%s/%s does not serve the file (%s): connect the address to the bucket in Cloudflare (Settings > '
                 'Custom Domains) and wait until it is Active' % (cfg['CHAOS_R2_ADDRESS'], key, last))


def need(cfg):
    missing = [k for k in RULES if not k.endswith('_ON') and k not in cfg]
    if missing:
        raise Failed('not set yet: r2-set')


def switch(a, name, value):
    cfg = read_env(a.env)
    if cfg:
        cfg[name] = value
        write_env(a.env, cfg)


# ---------------------------------------------------------------- the client update (O1139)
BLOB = r'updates/(?:files|native)/([0-9a-f]{2})/([0-9a-f]{64})'
HEAD = '# Client update files from Cloudflare R2 (O1139): written by r2_downloads.py game-push, removed by game-off\n'


def load_game(live):
    """(version, {folder/xx/sha256: size} of the big blobs) of the published manifest"""
    try:
        with open(os.path.join(live, 'manifest.json'), encoding='utf-8') as f:
            m = json.loads(json.load(f)['payload'])
        rows = [('files', f['blob'], f['blob_size']) for f in m['files']]
        rows += [('native', f['sha256'], f['size']) for f in (m.get('native') or {}).get('files', [])]
        blobs = {}
        for folder, sha, size in rows:
            if not re.fullmatch(r'[0-9a-f]{64}', sha):
                raise ValueError(sha)
            if int(size) >= GAME_MIN:
                blobs['%s/%s/%s' % (folder, sha[:2], sha)] = int(size)
        return int(m['version']), blobs
    except FileNotFoundError:
        raise Failed('no client update is published yet') from None
    except (OSError, ValueError, KeyError, TypeError):
        raise Failed('cannot read the published manifest.json') from None


def htaccess(live, address):
    folder = os.path.realpath(live)
    if not re.fullmatch(r'[A-Za-z0-9/._-]+', folder):
        raise Failed('the site folder has a character the redirect cannot hold')
    return (HEAD + '# https://%s\n' % address
            + '<IfModule mod_rewrite.c>\n  RewriteEngine On\n  RewriteCond %{REQUEST_METHOD} ^(GET|HEAD)$\n'
            + '  RewriteCond "%s/.r2/$2" -f\n' % folder
            + '  RewriteRule "^((?:files|native)/[0-9a-f]{2}/([0-9a-f]{64}))$" "https://%s/updates/$1" [R=302,L,E=CHAOS_R2:1]\n' % address
            + '</IfModule>\n<IfModule mod_headers.c>\n  Header always set Cache-Control "no-store" env=CHAOS_R2\n</IfModule>\n')


def own_htaccess(live):
    """the text of our .htaccess, '' when there is none; a file of somebody else is never touched"""
    try:
        with open(os.path.join(live, '.htaccess'), encoding='utf-8') as f:
            text = f.read()
    except FileNotFoundError:
        return ''
    if not text.startswith(HEAD):
        raise Failed('%s/.htaccess is not ours: nothing changed' % live)
    return text


def redirect_off(live):
    if own_htaccess(live):
        os.unlink(os.path.join(live, '.htaccess'))


def marks(live):
    try:
        return {n for n in os.listdir(os.path.join(live, '.r2')) if re.fullmatch(r'[0-9a-f]{64}', n)}
    except FileNotFoundError:
        return set()


def site_check(url, address, blob):
    """the site answers a request for this blob with the redirect"""
    m = re.fullmatch(r'https?://([A-Za-z0-9.-]+(?::[0-9]+)?)(/[A-Za-z0-9/._-]*/)manifest\.json', url or '')
    if not m:
        raise Failed('the public address of the client update is not known (CHAOS_UPDATE_URL)')
    con = connect(m.group(1), 30)
    try:
        con.request('GET', m.group(2) + blob, headers={'Host': m.group(1), 'Range': 'bytes=0-0', 'User-Agent': 'chaos-check'})
        r = con.getresponse()
        if r.status == 302 and r.getheader('Location') == 'https://%s/updates/%s' % (address, blob):
            return
        last = 'HTTP %d' % r.status
    except (OSError, http.client.HTTPException) as e:
        last = type(e).__name__
    finally:
        con.close()
    raise Failed('the site did not send the request on to R2 (%s; it needs Apache with mod_rewrite)' % last)


def cmd_game_push(a):
    cfg = read_env(a.env)
    need(cfg)
    version, blobs = load_game(a.live)
    if not blobs:
        raise Failed('the published client update has no big file')
    address, mdir = cfg['CHAOS_R2_ADDRESS'], os.path.join(a.live, '.r2')
    rules = htaccess(a.live, address)
    old = own_htaccess(a.live)
    if old and old != rules:  # another address: its marks say nothing about this one
        redirect_off(a.live)
        shutil.rmtree(mdir, ignore_errors=True)
    before = list_keys(cfg, 'updates/')
    os.makedirs(mdir, mode=0o755, exist_ok=True)
    os.chmod(mdir, 0o755)
    have, sent, dead = marks(a.live), 0, None
    for blob, size in sorted(blobs.items()):
        sha, key, mark = blob[-64:], 'updates/' + blob, os.path.join(mdir, blob[-64:])
        if before.get(key) != size:
            if sha in have:
                os.unlink(mark)
                have.discard(sha)
            with open(os.path.join(a.live, blob), 'rb') as src:
                if os.fstat(src.fileno()).st_size != size:
                    raise Failed('%s is not the file of the manifest (its size differs)' % blob)
                if size > MAX_PUT:
                    raise Failed('%s is too large for one upload' % blob)
                status, body = request(cfg, 'PUT', key, headers={
                    'content-type': 'application/octet-stream', 'content-length': str(size),
                    'cache-control': 'public, max-age=31536000, immutable'}, body=src, payload=sha)
            if status != 200:
                raise Failed('%s was not taken: %s' % (blob, why(status, body)))
            sent += 1
            print('sent %d bytes: %s' % (size, blob[:-52]), flush=True)
        try:
            public_check(cfg, key, size)
        except Failed as e:  # not served there: the site sends it itself from now on (O1168); the others are checked too
            if sha in have:
                os.unlink(mark)
                have.discard(sha)
            dead = dead or e
            continue
        if sha not in have:
            with open(mark, 'w'):
                pass
            os.chmod(mark, 0o644)
            have.add(sha)
    if dead:
        raise dead
    if own_htaccess(a.live) != rules:
        write_file(os.path.join(a.live, '.htaccess'), rules, 0o644)
    try:
        site_check(a.url, address, max(blobs, key=blobs.get))
    except Failed:
        redirect_off(a.live)
        raise
    switch(a, 'CHAOS_R2_GAME_ON', 'yes')
    print('game=on')
    print('game_version=%d' % version)
    print('game_files=%d/%d' % (len(blobs), len(blobs)))
    print('game_mb=%d' % (sum(blobs.values()) // 1048576))
    print('sent=%d' % sent)
    # the version before stays for players in the middle of its download; what is older goes
    state = os.path.join(mdir, 'state.json')
    try:
        with open(state, encoding='utf-8') as f:
            s = json.load(f)
        prev = s['blobs'] if s['version'] != version else s['prev']
        prev = [b for b in prev if re.fullmatch(BLOB, 'updates/' + b)]
    except (OSError, ValueError, KeyError, TypeError):
        prev = []
    write_file(state, json.dumps({'version': version, 'blobs': sorted(blobs), 'prev': prev}) + '\n', 0o644)
    keep = set(blobs) | set(prev)
    for sha in have - {b[-64:] for b in keep}:
        os.unlink(os.path.join(mdir, sha))
    gone = 0
    for key in before:
        if re.fullmatch(BLOB, key) and key[len('updates/'):] not in keep:
            gone += request(cfg, 'DELETE', key)[0] in (200, 204)
    print('removed=%d' % gone)


def cmd_game_off(a):
    redirect_off(a.live)
    shutil.rmtree(os.path.join(a.live, '.r2'), ignore_errors=True)
    switch(a, 'CHAOS_R2_GAME_ON', 'no')
    print('game=off')
    print('the site sends the files of the client update itself again; the bucket was not touched')


def game_status(a, cfg):
    on = False
    try:
        on = bool(own_htaccess(a.live))
        version, blobs = load_game(a.live)
        have = marks(a.live) if on else set()
        print('game=%s' % ('on' if on else 'off'))
        print('game_version=%d' % version)
        print('game_files=%d/%d' % (sum(1 for b in blobs if b[-64:] in have), len(blobs)))
        print('game_mb=%d' % (sum(blobs.values()) // 1048576))
    except Failed as e:
        print('game=%s' % ('on' if on else 'off: %s' % e))
    if not on and cfg.get('CHAOS_R2_GAME_ON') == 'yes':
        print('game_note=switched on, but the last sending failed: r2-game-push tries again')


# ---------------------------------------------------------------- commands
def cmd_set(a, stdin):
    cfg = read_env(a.env)
    new = {'CHAOS_R2_ACCOUNT': a.account.lower(), 'CHAOS_R2_BUCKET': a.bucket,
           'CHAOS_R2_ADDRESS': re.sub(r'^https://|/$', '', a.address.lower())}
    words = stdin.read(4000).split()
    if words:
        if len(words) != 2:
            raise Failed('the key id and the secret, two values; nothing changed')
        new['CHAOS_R2_KEY_ID'], new['CHAOS_R2_SECRET'] = words[0].lower(), words[1].lower()
    elif 'CHAOS_R2_SECRET' not in cfg or 'CHAOS_R2_KEY_ID' not in cfg:
        raise Failed('no key saved yet: paste the Access Key ID and the Secret Access Key; nothing changed')
    what = {'CHAOS_R2_ACCOUNT': 'the account id (32 characters, 0-9 a-f)', 'CHAOS_R2_BUCKET': 'the bucket name',
            'CHAOS_R2_ADDRESS': 'the address (e.g. dl.example.org)', 'CHAOS_R2_KEY_ID': 'the Access Key ID (32 characters)',
            'CHAOS_R2_SECRET': 'the Secret Access Key (64 characters)'}
    for k, v in new.items():
        if not re.fullmatch(RULES[k], v):
            raise Failed('that is not %s; nothing changed' % what[k])
    if re.search(r'(^|\.)(r2\.dev|r2\.cloudflarestorage\.com)$', new['CHAOS_R2_ADDRESS']):
        raise Failed('use an address of your own domain: r2.dev is limited and only for tests; nothing changed')
    cfg.update(new)
    list_keys(cfg)  # a key that does not open the bucket is not saved
    cfg.setdefault('CHAOS_R2_ON', 'no')
    write_env(a.env, cfg)
    print('saved=yes')
    print('access=ok')
    print('next: r2-push')


def cmd_status(a):
    cfg = read_env(a.env)
    d, release, files = load_list(a.dl)
    print('r2=%s' % ('on' if cfg.get('CHAOS_R2_ON') == 'yes' else 'off'))
    print('bucket=%s' % cfg.get('CHAOS_R2_BUCKET', 'none'))
    print('address=%s' % cfg.get('CHAOS_R2_ADDRESS', 'none'))
    try:
        need(cfg)
        list_keys(cfg)
        print('access=ok')
    except Failed as e:
        print('access=%s' % e)
    print('release=%d' % release)
    print('links=%d/%d' % (sum(1 for f in files.values() if f.get('url')), len(files)))
    if a.live:
        game_status(a, cfg)


def cmd_push(a):
    cfg = read_env(a.env)
    need(cfg)
    d, release, files = load_list(a.dl)
    if not files:
        raise Failed('no downloads.json with a release in %s: run update-downloads first' % a.dl)
    before = list_keys(cfg)
    urls = {}
    for name, f in files.items():
        # part of the digest in the key: a release number built again has other bytes, and an address is cached for a year (O1168)
        path, key, size = os.path.join(a.dl, name), 'winpkg-%d/%s/%s' % (release, f['sha256'][:12], name), int(f['size'])
        with open(path, 'rb') as src:
            if os.fstat(src.fileno()).st_size != size:
                raise Failed('%s is not the file of downloads.json (its size differs): run update-downloads --force' % name)
            if size > MAX_PUT:
                raise Failed('%s is too large for one upload' % name)
            if before.get(key) == size:
                print('%s: there already' % key)
            else:
                print('send %s (%d bytes)' % (key, size), flush=True)
                status, body = request(cfg, 'PUT', key, headers={
                    'content-type': TYPES[os.path.splitext(name)[1]], 'content-length': str(size),
                    'content-disposition': 'attachment; filename="%s"' % name,
                    'cache-control': 'public, max-age=31536000, immutable'}, body=src, payload=f['sha256'])
                if status != 200:
                    raise Failed('%s was not taken: %s' % (name, why(status, body)))
        public_check(cfg, key, size)
        urls[name] = 'https://%s/%s' % (cfg['CHAOS_R2_ADDRESS'], key)
    for name, url in urls.items():
        d['files'][name]['url'] = url
    save_list(a.dl, d)
    switch(a, 'CHAOS_R2_ON', 'yes')
    print('r2=on')
    print('release=%d' % release)
    print('links=%d/%d' % (len(urls), len(files)))
    # room for the next release: what is neither this one nor the one a rollback brings back
    keep = {release, load_list(a.dl, 'downloads.json.prev')[1]}
    for key in before:
        m = re.fullmatch(r'winpkg-([0-9]{1,9})/(?:[0-9a-f]{12}/)?([^/]+)', key)
        if m and m.group(2) in NAMES and int(m.group(1)) not in keep and int(m.group(1)) < release:
            status, body = request(cfg, 'DELETE', key)
            print('old %s: %s' % (key, 'removed' if status in (200, 204) else why(status, body)))


def cmd_off(a):
    for name in ('downloads.json', 'downloads.json.prev'):
        d, _, files = load_list(a.dl, name)
        if any('url' in f for f in files.values()):
            for f in files.values():
                f.pop('url', None)
            write_file(os.path.join(a.dl, name), json.dumps(d, separators=(',', ':'), ensure_ascii=False) + '\n', 0o644)
    switch(a, 'CHAOS_R2_ON', 'no')
    print('r2=off')
    print('the page links to the files of this machine again; the bucket was not touched')


def main(argv, stdin=sys.stdin):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--env', required=True)
    p.add_argument('--dl', default='')
    p.add_argument('--live', default='')
    p.add_argument('--url', default='')
    sub = p.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('set')
    for n in ('account', 'bucket', 'address'):
        s.add_argument(n)
    for n in ('status', 'push', 'off', 'game-push', 'game-off'):
        sub.add_parser(n)
    a = p.parse_args(argv)
    if not (a.live if a.cmd.startswith('game-') else a.dl):
        p.error('%s needs %s' % (a.cmd, '--live' if a.cmd.startswith('game-') else '--dl'))
    try:
        if a.cmd == 'set':
            cmd_set(a, stdin)
        else:
            {'status': cmd_status, 'push': cmd_push, 'off': cmd_off, 'game-push': cmd_game_push, 'game-off': cmd_game_off}[a.cmd](a)
    except (Failed, OSError) as e:
        print('r2: %s' % e, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
