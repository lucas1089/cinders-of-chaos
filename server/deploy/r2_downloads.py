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

A file goes to winpkg-N/NAME, so a new release never meets an old copy in a cache. R2 compares what it got with the
SHA-256 the request is signed with. The local file always stays: nothing here can leave the page without a download.
Only winpkg-N/NAME of older releases is ever deleted (the release before stays for a rollback). No key is printed or put
on a command line. Standard library only. Exit: 0 ok, 1 failed (the page is as before).
"""
import argparse
import datetime
import hashlib
import hmac
import http.client
import json
import os
import re
import ssl
import sys
import tempfile
import urllib.parse
import xml.etree.ElementTree as ET

NAMES = ('CindersOfChaos-Client-Windows.zip', 'CindersOfChaos-Client-Linux.tar.gz')
TYPES = {'.zip': 'application/zip', '.gz': 'application/gzip'}
MAX_PUT = 4995 * 1024 * 1024  # one request holds just under 5 GiB
EMPTY = hashlib.sha256(b'').hexdigest()
RULES = {
    'CHAOS_R2_ACCOUNT': r'[0-9a-f]{32}',
    'CHAOS_R2_BUCKET': r'[a-z0-9][a-z0-9-]{1,61}[a-z0-9]',
    'CHAOS_R2_ADDRESS': r'(?=.{4,253}$)[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)+',
    'CHAOS_R2_KEY_ID': r'[0-9a-f]{32}',
    'CHAOS_R2_SECRET': r'[0-9a-f]{64}',
    'CHAOS_R2_ON': r'yes|no',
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


def list_keys(cfg):
    keys, token = [], None
    for _ in range(50):
        q = {'list-type': '2', 'prefix': 'winpkg-'}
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
        keys += [text(e, 'Key') for e in root if e.tag.rsplit('}', 1)[-1] == 'Contents']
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
    missing = [k for k in RULES if k != 'CHAOS_R2_ON' and k not in cfg]
    if missing:
        raise Failed('not set yet: r2-set')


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


def cmd_push(a):
    cfg = read_env(a.env)
    need(cfg)
    d, release, files = load_list(a.dl)
    if not files:
        raise Failed('no downloads.json with a release in %s: run update-downloads first' % a.dl)
    before = list_keys(cfg)
    urls = {}
    for name, f in files.items():
        path, key, size = os.path.join(a.dl, name), 'winpkg-%d/%s' % (release, name), int(f['size'])
        with open(path, 'rb') as src:
            if os.fstat(src.fileno()).st_size != size:
                raise Failed('%s is not the file of downloads.json (its size differs): run update-downloads --force' % name)
            if size > MAX_PUT:
                raise Failed('%s is too large for one upload' % name)
            if key in before:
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
    cfg['CHAOS_R2_ON'] = 'yes'
    write_env(a.env, cfg)
    print('r2=on')
    print('release=%d' % release)
    print('links=%d/%d' % (len(urls), len(files)))
    # room for the next release: what is neither this one nor the one a rollback brings back
    keep = {release, load_list(a.dl, 'downloads.json.prev')[1]}
    for key in before:
        m = re.fullmatch(r'winpkg-([0-9]{1,9})/(.+)', key)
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
    cfg = read_env(a.env)
    if cfg:
        cfg['CHAOS_R2_ON'] = 'no'
        write_env(a.env, cfg)
    print('r2=off')
    print('the page links to the files of this machine again; the bucket was not touched')


def main(argv, stdin=sys.stdin):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--env', required=True)
    p.add_argument('--dl', required=True)
    sub = p.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('set')
    for n in ('account', 'bucket', 'address'):
        s.add_argument(n)
    for n in ('status', 'push', 'off'):
        sub.add_parser(n)
    a = p.parse_args(argv)
    try:
        if a.cmd == 'set':
            cmd_set(a, stdin)
        else:
            {'status': cmd_status, 'push': cmd_push, 'off': cmd_off}[a.cmd](a)
    except (Failed, OSError) as e:
        print('r2: %s' % e, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
