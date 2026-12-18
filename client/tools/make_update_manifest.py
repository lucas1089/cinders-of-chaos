#!/usr/bin/env python3
"""Cinders of Chaos signed updater: build, sign and check the update the client downloads (client/MANIFEST.md
"Signed updater", docs/LAUNCH.md "Publishing a client update").

  keygen  --private PATH [--public PATH]
          New Ed25519 key pair. The private key (32-byte seed, hex) is written with mode 600 and must stay OUTSIDE
          the repository (refused inside a git work tree). Prints the public key for init.lua (Services.update).
  pubkey  --private PATH
          Prints only the public key (64 hex digits) of a private key file (server/deploy/publish_client_update.sh).
  build   CLIENT_DIR --out PUBLISH_DIR [--key PATH] [--version N] [--min-version N] [--min-package N]
          [--parallel N] [--channel NAME] [--roots modules,mods,data,layouts] [--dry-run] [--dev] [--key-index N]
          [--with-single-spr] [--native-dir DIR --native-package N [--native-game NAME] [--native-launcher NAME]
          [--native-chunk BYTES]]
          [--no-android] [--android-exclude PREFIX ...] [--apk FILE --apk-info JSON [--apk-min-version-code N]] [--no-apk]
          Hashes every file under the roots of an assembled client folder (client/tools/assemble_client.sh, with
          the Tibia.dat/.spr pair in data/things/1098/; or a packed package unpacked with `unpack`), ENCRYPTS each
          distinct file once (update_crypt.py: AES-256-GCM, key = HKDF of the client guard secret CHAOS_CLIENT_KEY,
          deterministic nonce) to PUBLISH_DIR/files/<c[:2]>/<c> where c is the SHA-256 of the encrypted blob, and
          writes PUBLISH_DIR/manifest.json, signed with the private key from --key or the environment variable
          CHAOS_UPDATE_KEY (a path, never the key itself). The manifest is written last, so a client never sees a
          manifest whose files are not there yet; then every other file of PUBLISH_DIR/files/ (older blobs, the
          plain blobs of a publish before build 13) is removed, so the web folder holds only ciphertext.
          The blob key: CHAOS_CLIENT_KEY in the environment (64 hex digits; "old,new" during a rotation, then
          --key-index picks one, 1-based; `unpack` prints the index that opens the package). It is never printed.
          No key: refused (no plain fallback). --dev: the public development key instead (tests and allow_dev_key
          packages only; a production client cannot open such blobs). Without --dev, --min-package must be 13 or
          more (the first client build that can decrypt updates, base patch 0103).
          --dry-run: no key needed, nothing written; checks the folder and prints what would be published (CI).
          Version: a package with Services.update.baseline = B in its init.lua (base patch 0101, the release number
          winpkg-B written by set_update_config.py --baseline) is published as version B, and --version must be B:
          clients never apply a manifest below their own baseline. Without a baseline: --version, else the
          published version + 1.
          Sprite shards (tools/sprites/spr_shards.py, base patch 0048): a <name>.sprshards index in data/things/
          is checked against its shard files (sizes, headers, SHA-256) and each shard is its own manifest file, so
          a sprite change downloads only the shards that hold it. Refused: a shard set next to its single .spr
          (both would be downloaded; --with-single-spr ships both on purpose) and a shard set without --min-package
          (a client built before patch 0048 ignores shards and would draw the new dat with its old .spr).
          Size limits: every file at most 1 GiB (MAX_FILE_SIZE, the same in updater_core.lua; the updater of the
          builds already out refuses a whole manifest that lists a bigger file, so the limit cannot grow): a bigger
          .spr is refused with a hint to ship it as shards. All files together must fit the engine's update overlay,
          a ZIP without ZIP64 (base patch 0103: below 4 GiB).
          Phone data (O313, client/MANIFEST.md "Phone data"): the payload also gets an "android" section, the list of
          the files an Android phone downloads on first start: {"version": 1, "files": [paths of "files"], "count",
          "bytes"}. It lists every file of the update except layouts/mobile/ (the APK leaves that folder out on
          purpose) and the prefixes given with --android-exclude (desktop-only art); "bytes" is the size of the
          distinct encrypted blobs (the download). The paths refer to the "files" entries, so the sizes and hashes
          stay under the same signature. Clients built before the key existed ignore it. --no-android leaves it out.
          Android app update (O313 step 8, client/MANIFEST.md "APK updater"): --apk is the signed release APK of
          android-client.yml and --apk-info its JSON (version_code, version_name, signer_sha256, optional sha256 and size,
          which must match the file). The payload gets "android_apk": {version_code, version_name, min_version_code, url,
          sha256, size, signer_sha256}; the APK is published as a PLAIN file under PUBLISH_DIR/apk/<sha[:2]>/<sha>.apk (it
          carries its own signature; the client checks size, SHA-256 and the signer certificate before it installs).
          A phone running a package below version_code is offered the new app, below min_version_code (default 0) it
          cannot play. Without --apk the entry of the manifest already published is kept while its file is there (a
          publish of new game files must not drop the app update); --no-apk removes it. A lower version code than the
          published one, or the same code with another file, is refused. Clients built before the key existed ignore it.
          Native files for the game launcher (O314, client/MANIFEST.md "Game launcher"): --native-dir is a folder with
          the program files of the package (Chaos.exe, its DLLs, chaos.pack, the launcher exe; only .exe .dll .pack, no
          sub-folders). They go into the signed payload as a separate "native" section and are published as PLAIN
          blobs under PUBLISH_DIR/native/<sha[:2]>/<sha> (the package ships them plain anyway; chaos.pack is already
          ciphertext). The client's Lua updater never reads that section and its "files" list is unchanged, so every
          client already out keeps working. --native-package N is the package number (Services.update.package) of
          these files and must be at least --min-package. --native-game is the exe the launcher starts (default
          Chaos.exe), --native-launcher the launcher's own file in the folder (it updates itself at its next start).
  set-apk PUBLISH_DIR [--key PATH] (--apk FILE --apk-info JSON | --remove | --apk-min-version-code N)
          Changes only the "android_apk" entry of the manifest already published and signs it again with the same
          version and the same files: a new app without a new game package (the desktop updater sees nothing new).
          The key must be the one that signed the manifest. Same rules and files as build --apk.
  verify  PUBLISH_DIR --public HEX [--dev] [--key-index N]
          Checks the signature, the payload and every blob's size and SHA-256; with the blob key (CHAOS_CLIENT_KEY or
          --dev) also decrypts every blob and checks the plaintext SHA-256 the manifest signs.
  unpack  PACK DEST [--dev]
          Decrypts a packed client (chaos.pack, base patch 0102) with the key of CHAOS_CLIENT_KEY that opens it and
          extracts it into the new folder DEST (safe names only). Prints "key-index=N" for build --key-index.
          A development pack is refused unless --dev. A pack that names sprite pair volumes in chaos_things.txt
          (pack_client.py build --split-things, O901) also needs those chaos_things_NN.pack files beside it, each of
          its listed size: their data/things/ files go into DEST and the list itself does not.

Signing: the payload lists, for each file, the plaintext SHA-256 and size and the encrypted blob's SHA-256 ("blob")
and size ("blob_size"), plus "encryption": "chaos-blob-1"; the Ed25519 signature covers all of them. The client checks
the downloaded bytes against "blob" (transit), decrypts them (the GCM tag) and checks the plaintext against "sha256"
(content), so a blob is accepted only when both hashes the operator signed match.
The client refuses: a bad or missing signature, a manifest of another key, an older version than the one it applied,
paths outside modules/ mods/ data/ layouts/, "..", absolute paths, odd characters, and native code
(.exe .dll .so ...). The same rules are applied here, so a manifest the client would refuse is never published.
It also skips (never applies) a manifest whose version is below its package's baseline.
The launcher refuses the same things and, for the native section: a path that is not one plain file name of
.exe .dll .pack, a hash or size that does not match, more than NATIVE_MAX_FILES files or a file over NATIVE_MAX_FILE_SIZE.
Uses the `cryptography` package when installed, else ed25519_ref.py (RFC 8032 reference code).
"""
import argparse, concurrent.futures, datetime, hashlib, json, os, re, shutil, stat, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FORMAT = 'chaos-update-1'
PRODUCT = 'cinders-of-chaos'
DEFAULT_ROOTS = ('modules', 'mods', 'data', 'layouts')
ALLOWED_ROOTS = set(DEFAULT_ROOTS)
DENIED_EXT = {'exe', 'dll', 'so', 'dylib', 'bat', 'cmd', 'com', 'ps1', 'sh', 'msi', 'scr', 'vbs', 'jar', 'app', 'sys',
              'drv', 'cpl', 'lnk', 'reg', 'pif', 'hta', 'wsf', 'apk'}
# never published: editor and patch leftovers, archives and sources the client does not read
SKIP_EXT = {'orig', 'rej', 'bak', 'psd', 'rar', 'xcf', 'kra', 'tmp', 'swp', 'log'}
SKIP_NAMES = {'thumbs.db', '.ds_store', 'desktop.ini'}
WINDOWS_RESERVED = {'con', 'prn', 'aux', 'nul'} | {f'com{i}' for i in range(1, 10)} | {f'lpt{i}' for i in range(1, 10)}
SEGMENT = re.compile(r'^[A-Za-z0-9 ._()+,-]+$')
# Never raise it: the updater of every client build already out (updater_core.lua M.MAX_FILE_SIZE) refuses the whole
# manifest when one file is bigger. A sprite file past it ships as shards (tools/sprites/spr_shards.py, base patch 0048).
MAX_FILE_SIZE = 1024 ** 3
# the engine mounts the update files as one in-memory ZIP without ZIP64 (base patch 0103, chaosblob::StoreZip::fits)
MAX_OVERLAY_SIZE = 0xFFFFFFF0
MAX_FILES = 50000
# encrypted update blobs (update_crypt.py, base patch 0103): the client refuses a manifest without them
ENCRYPTION = 'chaos-blob-1'
BLOB_OVERHEAD = 44  # header 28 + GCM tag 16
ENCRYPTED_MIN_PACKAGE = 13  # the first client build that decrypts updates
KEY_ENV = 'CHAOS_CLIENT_KEY'
# native files of the game launcher (O314): one section of the signed payload, plain blobs, never read by the Lua updater
NATIVE_EXT = {'exe', 'dll', 'pack'}
NATIVE_DIR = 'native'
NATIVE_MAX_FILES = 64
NATIVE_MAX_FILE_SIZE = 2 * 1024 ** 3  # chaos.pack is about 0.9 GB
NATIVE_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$')
# phone data (O313): the "android" section of the signed payload lists the "files" an Android phone downloads on first start
ANDROID_SECTION_VERSION = 1
# never on a phone: the APK leaves layouts/mobile out on purpose (client/android/tools/make_assets.sh; its console style
# has no readOnly widget and stopped game_console at start), so the phone keeps the default layout
ANDROID_EXCLUDE = ('layouts/mobile/',)
# the Android app update (O313 step 8): the "android_apk" section of the signed payload, the APK as a plain file
APK_DIR = 'apk'
APK_MAX_SIZE = 1024 ** 3
APK_MAX_CODE = 65535  # versionCode = the client build, 1..65535 (client/android/app/build.gradle)
APK_KEYS = {'version_code', 'version_name', 'min_version_code', 'url', 'sha256', 'size', 'signer_sha256'}
APK_NAME = re.compile(r'^[A-Za-z0-9._+-]{1,32}$')
HEX64 = re.compile(r'^[0-9a-f]{64}$')


# ---------------------------------------------------------------- Ed25519

def _backend():
    try:
        from cryptography.hazmat.primitives.asymmetric import ed25519  # noqa: F401
        return 'cryptography'
    except Exception:
        return 'ref'


def public_from_seed(seed):
    if _backend() == 'cryptography':
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives import serialization
        k = Ed25519PrivateKey.from_private_bytes(seed)
        return k.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    sys.path.insert(0, HERE)
    import ed25519_ref
    return ed25519_ref.secret_to_public(seed)


def sign(seed, message):
    if _backend() == 'cryptography':
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        return Ed25519PrivateKey.from_private_bytes(seed).sign(message)
    sys.path.insert(0, HERE)
    import ed25519_ref
    return ed25519_ref.sign(seed, message)


def verify_sig(public, message, signature):
    if len(public) != 32 or len(signature) != 64:
        return False
    if _backend() == 'cryptography':
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        from cryptography.exceptions import InvalidSignature
        try:
            Ed25519PublicKey.from_public_bytes(public).verify(signature, message)
            return True
        except (InvalidSignature, ValueError):
            return False
    sys.path.insert(0, HERE)
    import ed25519_ref
    return ed25519_ref.verify(public, message, signature)


# ---------------------------------------------------------------- paths

def check_path(path):
    """None when the client accepts the path, else the reason (same rules as updater_core.lua checkPath)."""
    if not path:
        return 'empty path'
    if len(path) > 200:
        return 'path too long'
    if '\\' in path:
        return 'backslash'
    if path.startswith('/'):
        return 'absolute path'
    if ':' in path:
        return 'drive or stream name'
    if path.endswith('/'):
        return 'trailing slash'
    parts = path.split('/')
    for part in parts:
        if part == '':
            return 'empty segment'
        if part in ('.', '..'):
            return 'dot segment'
        if not SEGMENT.match(part):
            return 'bad character'
        if part[0] == ' ' or part[-1] == ' ':
            return 'space at an end'
        if part.endswith('.'):
            return 'trailing dot'
        if part.lower().split('.')[0] in WINDOWS_RESERVED:
            return 'device name'
    if len(parts) < 2:
        return 'not in a folder'
    if parts[0] not in ALLOWED_ROOTS:
        return 'root not allowed'
    ext = parts[-1].lower().rsplit('.', 1)[1] if '.' in parts[-1] else ''
    if ext in DENIED_EXT:
        return 'native code is never updated'
    return None


def skipped(name):
    low = name.lower()
    if low in SKIP_NAMES or low.endswith('~'):
        return True
    return '.' in low and low.rsplit('.', 1)[1] in SKIP_EXT


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def collect(client_dir, roots):
    """[(relpath, abspath)] sorted, plus a list of problems."""
    files, problems, seen = [], [], {}
    for root in roots:
        if root not in ALLOWED_ROOTS:
            problems.append(f'{root}: not an allowed root ({", ".join(sorted(ALLOWED_ROOTS))})')
            continue
        top = os.path.join(client_dir, root)
        if not os.path.isdir(top):
            continue
        for dirpath, dirnames, filenames in os.walk(top):
            dirnames[:] = sorted(d for d in dirnames if not d.startswith('.'))
            for name in sorted(filenames):
                full = os.path.join(dirpath, name)
                rel = os.path.relpath(full, client_dir).replace(os.sep, '/')
                if name.startswith('.') or skipped(name):
                    continue
                if os.path.islink(full) and not os.path.isfile(full):
                    problems.append(f'{rel}: broken link')
                    continue
                why = check_path(rel)
                if why:
                    problems.append(f'{rel}: {why}')
                    continue
                if rel.lower() in seen:
                    problems.append(f'{rel}: same name as {seen[rel.lower()]} on Windows')
                    continue
                seen[rel.lower()] = rel
                files.append((rel, full))
    files.sort()
    if len(files) > MAX_FILES:
        problems.append(f'{len(files)} files (at most {MAX_FILES})')
    return files, problems


def inside_git(path):
    d = os.path.dirname(os.path.abspath(path)) or '.'
    while not os.path.isdir(d):
        d = os.path.dirname(d)
    try:
        r = subprocess.run(['git', '-C', d, 'rev-parse', '--is-inside-work-tree'], capture_output=True, text=True)
        return r.returncode == 0 and r.stdout.strip() == 'true'
    except FileNotFoundError:
        return False


def inside_this_repo(path):
    """True when path is inside the Cinders of Chaos repository (this file's checkout)."""
    repo = os.path.realpath(os.path.join(HERE, '..', '..'))
    target = os.path.realpath(path)
    return target == repo or target.startswith(repo + os.sep)


def read_seed(key_path):
    if inside_git(key_path) or inside_this_repo(key_path):
        sys.exit(f'refused: the private key {key_path} is inside a git work tree; keep it outside the repository')
    text = open(key_path, encoding='ascii').read().strip()
    if not re.fullmatch(r'[0-9a-f]{64}', text):
        sys.exit(f'{key_path}: not an Ed25519 private key (64 lowercase hex digits)')
    return bytes.fromhex(text)


def crypt():
    """update_crypt.py (needs the `cryptography` package; only publishing, verifying with a key and unpacking do)"""
    sys.path.insert(0, HERE)
    try:
        import update_crypt
    except ImportError as e:
        sys.exit(f'the blob encryption needs the python3 `cryptography` package (apt install python3-cryptography): {e}')
    return update_crypt


def client_keys(dev):
    """[(index, 32-byte key)] from CHAOS_CLIENT_KEY, or the development key with --dev. [] when none is set."""
    uc = crypt()
    if dev:
        return [(0, bytes.fromhex(uc.DEV_KEY_HEX))]
    try:
        keys = uc.parse_client_keys(os.environ.get(KEY_ENV, ''))
    except uc.BlobError as e:
        sys.exit(str(e))
    return list(enumerate(keys, 1))


def blob_key(args, need):
    """The one key the blobs are encrypted with: (key, dev), or None when there is none and need is False."""
    if not args.dev and not need and not os.environ.get(KEY_ENV, '').strip():
        return None
    keys = client_keys(args.dev)
    if args.dev:
        return keys[0][1], True
    if not keys:
        if need:
            sys.exit(f'no blob key: set {KEY_ENV} (64 hex digits, the client guard secret the package was built with; '
                     f'on the VPS it is in /etc/chaos/chaos.env). Updates are never published unencrypted; '
                     f'--dev uses the public development key (tests only)')
        return None
    if args.key_index is not None:
        if not 1 <= args.key_index <= len(keys):
            sys.exit(f'--key-index {args.key_index}: {KEY_ENV} holds {len(keys)} key(s)')
        return keys[args.key_index - 1][1], False
    if len(keys) > 1:
        sys.exit(f'{KEY_ENV} holds {len(keys)} keys (a rotation): give --key-index (unpack prints the one that opens '
                 f'the package)')
    return keys[0][1], False


# ---------------------------------------------------------------- native files (game launcher, O314)

def check_native_name(name):
    """None when the launcher accepts the file name (one plain name in the install folder), else the reason."""
    if not isinstance(name, str) or not NATIVE_NAME.match(name):
        return 'bad file name'
    if name.endswith('.'):
        return 'trailing dot'
    if name.lower().split('.')[0] in WINDOWS_RESERVED:
        return 'device name'
    ext = name.lower().rsplit('.', 1)[1] if '.' in name else ''
    if ext not in NATIVE_EXT:
        return 'only .exe .dll .pack'
    return None


def collect_native(native_dir):
    """[(name, abspath)] of the program files in the folder (no sub-folders), plus a list of problems."""
    files, problems, seen = [], [], {}
    for name in sorted(os.listdir(native_dir)):
        full = os.path.join(native_dir, name)
        if name.startswith('.') or skipped(name):
            continue
        if not os.path.isfile(full):
            problems.append(f'{name}: not a plain file')
            continue
        why = check_native_name(name)
        if why:
            problems.append(f'{name}: {why}')
            continue
        if name.lower() in seen:
            problems.append(f'{name}: same name as {seen[name.lower()]} on Windows')
            continue
        seen[name.lower()] = name
        if os.path.getsize(full) > NATIVE_MAX_FILE_SIZE:
            problems.append(f'{name}: larger than {NATIVE_MAX_FILE_SIZE} bytes')
            continue
        files.append((name, full))
    if len(files) > NATIVE_MAX_FILES:
        problems.append(f'{len(files)} native files (at most {NATIVE_MAX_FILES})')
    return files, problems


NATIVE_CHUNK_DEFAULT = 32 * 1024 * 1024
NATIVE_CHUNK_MIN = 1024 * 1024
NATIVE_CHUNK_MAX = 128 * 1024 * 1024
NATIVE_MAX_CHUNKS = 4096


def hash_file_and_chunks(path, chunk=0):
    """Single-pass (sha256, chunk_hashes) of `path`."""
    whole = hashlib.sha256()
    chunks = [] if chunk > 0 else None
    piece = hashlib.sha256() if chunk > 0 else None
    rem = chunk
    with open(path, 'rb') as f:
        while True:
            want = min(1 << 20, rem) if chunk > 0 else (1 << 20)
            b = f.read(want)
            if not b:
                break
            whole.update(b)
            if chunk > 0:
                piece.update(b)
                rem -= len(b)
                if rem == 0:
                    chunks.append(piece.hexdigest())
                    piece = hashlib.sha256()
                    rem = chunk
    if chunk > 0 and rem < chunk:
        chunks.append(piece.hexdigest())
    return whole.hexdigest(), chunks


def chunk_hashes(path, chunk):
    """SHA-256 of each `chunk`-byte piece of a file (the last one is shorter)."""
    return hash_file_and_chunks(path, chunk)[1]


def make_native(entries, package, game, launcher, chunk=0, src=None, chunk_map=None):
    """entries: (name, sha256, size). The "native" payload section. With chunk > 0 every file bigger than one piece also
    gets `chunk` and `chunks` (O552): the SHA-256 of each piece, for the launcher's resume, repair and parallel download."""
    files = []
    for p, h, s in entries:
        f = {'path': p, 'sha256': h, 'size': s}
        if chunk and s > chunk:
            if chunk_map and h in chunk_map:
                f['chunks'] = chunk_map[h]
            else:
                if not src or h not in src:
                    raise ValueError('chunk hashes need the file ' + p)
                f['chunks'] = chunk_hashes(src[h], chunk)
            f['chunk'] = chunk
        files.append(f)
    n = {'package': package, 'game': game, 'files_url': NATIVE_DIR + '/', 'files': files}
    if launcher:
        n['launcher'] = launcher
    return n


def check_native(n):
    """None when the launcher accepts the decoded "native" section (same rules as launcher/src/manifest.rs)."""
    if not isinstance(n, dict):
        return 'native is not an object'
    if not isinstance(n.get('package'), int) or n['package'] < 0:
        return 'native: bad package'
    if n.get('files_url') != NATIVE_DIR + '/':
        return 'native: bad files_url'
    files = n.get('files')
    if not isinstance(files, list) or not files or len(files) > NATIVE_MAX_FILES:
        return 'native: bad file list'
    names = set()
    for f in files:
        why = check_native_name(f.get('path'))
        if why:
            return f'native: refused path {f.get("path")!r}: {why}'
        if f['path'].lower() in names:
            return 'native: duplicate path ' + f['path']
        names.add(f['path'].lower())
        if not re.fullmatch(r'[0-9a-f]{64}', str(f.get('sha256'))):
            return 'native: bad sha256 for ' + f['path']
        if not isinstance(f.get('size'), int) or not 0 <= f['size'] <= NATIVE_MAX_FILE_SIZE:
            return 'native: bad size for ' + f['path']
        if 'chunk' in f or 'chunks' in f:
            c, hs = f.get('chunk'), f.get('chunks')
            if not isinstance(c, int) or isinstance(c, bool) or not NATIVE_CHUNK_MIN <= c <= NATIVE_CHUNK_MAX:
                return 'native: bad chunk size for ' + f['path']
            if not isinstance(hs, list) or len(hs) > NATIVE_MAX_CHUNKS or f['size'] == 0 \
                    or len(hs) != -(-f['size'] // c):
                return 'native: wrong number of chunks for ' + f['path']
            if not all(re.fullmatch(r'[0-9a-f]{64}', str(h)) for h in hs):
                return 'native: bad chunk hash for ' + f['path']
    game = n.get('game')
    if check_native_name(game) or not game.lower().endswith('.exe') or game.lower() not in names:
        return 'native: game is not an .exe of the file list'
    launcher = n.get('launcher')
    if launcher is not None and (check_native_name(launcher) or not launcher.lower().endswith('.exe')
                                 or launcher.lower() not in names or launcher.lower() == game.lower()):
        return 'native: launcher is not another .exe of the file list'
    return None


def android_excluded(path, extra=()):
    """True when the phone does not download this path (ANDROID_EXCLUDE plus the extra prefixes)."""
    return any(path.startswith(x) for x in ANDROID_EXCLUDE + tuple(extra))


def make_android(entries, extra_exclude=()):
    """entries: (path, plaintext sha256, plaintext size, blob sha256, blob size). The "android" payload section."""
    chosen = sorted((e for e in entries if not android_excluded(e[0], extra_exclude)), key=lambda e: e[0])
    blobs = {}
    for _, _, _, b, bs in chosen:
        blobs[b] = bs
    return {'version': ANDROID_SECTION_VERSION, 'files': [e[0] for e in chosen], 'count': len(chosen),
            'bytes': sum(blobs.values())}


def check_android(a, files):
    """None when the phone client accepts the decoded "android" section (same rules as firststart_core.lua
    androidEntries); files: the decoded "files" list of the same payload."""
    if not isinstance(a, dict):
        return 'android is not an object'
    if a.get('version') != ANDROID_SECTION_VERSION:
        return 'android: bad version'
    listed = a.get('files')
    if not isinstance(listed, list) or not listed:
        return 'android: bad file list'
    by_path = {f['path']: f for f in files}
    seen, blobs = set(), {}
    for p in listed:
        if not isinstance(p, str) or p not in by_path:
            return f'android: {p!r} is not a file of the update'
        if p in seen:
            return 'android: duplicate path ' + p
        seen.add(p)
        if android_excluded(p):
            return 'android: ' + p + ' is never on a phone'
        blobs[by_path[p]['blob']] = by_path[p]['blob_size']
    if a.get('count') != len(listed):
        return 'android: bad count'
    if a.get('bytes') != sum(blobs.values()):
        return 'android: bad bytes'
    return None


def apk_blob_path(out_dir, sha):
    return os.path.join(out_dir, APK_DIR, sha[:2], sha + '.apk')


def apk_url(sha):
    """the url of the section: relative to the manifest, so it follows the site (firststart_core.lua apkUrl)"""
    return f'{APK_DIR}/{sha[:2]}/{sha}.apk'


def make_apk(info, sha, size, min_version_code):
    """info: version_code, version_name, signer_sha256. The "android_apk" payload section."""
    return {'version_code': info.get('version_code'), 'version_name': info.get('version_name'),
            'min_version_code': min_version_code, 'url': apk_url(sha), 'sha256': sha, 'size': size,
            'signer_sha256': info.get('signer_sha256')}


def _int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def check_apk(a):
    """None when the phone client accepts the decoded "android_apk" section (same rules as firststart_core.lua apkEntry)"""
    if not isinstance(a, dict) or set(a) != APK_KEYS:
        return 'android_apk: not an object with the expected keys'
    vc, mv = a['version_code'], a['min_version_code']
    if not _int(vc) or not 1 <= vc <= APK_MAX_CODE:
        return 'android_apk: bad version_code'
    if not isinstance(a['version_name'], str) or not APK_NAME.match(a['version_name']):
        return 'android_apk: bad version_name'
    if not _int(mv) or not 0 <= mv <= vc:
        return 'android_apk: bad min_version_code'
    if not isinstance(a['sha256'], str) or not HEX64.match(a['sha256']):
        return 'android_apk: bad sha256'
    if not isinstance(a['signer_sha256'], str) or not HEX64.match(a['signer_sha256']):
        return 'android_apk: bad signer_sha256'
    if not _int(a['size']) or not 1 <= a['size'] <= APK_MAX_SIZE:
        return 'android_apk: bad size'
    if a['url'] != apk_url(a['sha256']):
        return 'android_apk: bad url'
    return None


def prepare_apk(args):
    """(info, sha, size, source path) of --apk, checked against --apk-info; exits with the reason"""
    if not args.apk_info:
        sys.exit('--apk needs --apk-info (the JSON android-client.yml wrote next to the APK)')
    path = os.path.abspath(args.apk)
    if not os.path.isfile(path):
        sys.exit(f'--apk {args.apk}: not a file')
    try:
        info = json.load(open(args.apk_info, encoding='utf-8'))
    except (OSError, ValueError) as e:
        sys.exit(f'--apk-info {args.apk_info}: {e}')
    if not isinstance(info, dict):
        sys.exit(f'--apk-info {args.apk_info}: not a JSON object')
    sha, size = sha256_file(path), os.path.getsize(path)
    if info.get('sha256') is not None and info['sha256'] != sha:
        sys.exit(f'--apk {args.apk}: SHA-256 {sha} is not the {info["sha256"]} of --apk-info (another file?)')
    if info.get('size') is not None and info['size'] != size:
        sys.exit(f'--apk {args.apk}: {size} bytes, --apk-info says {info["size"]}')
    with open(path, 'rb') as f:
        if f.read(4) != b'PK\x03\x04':
            sys.exit(f'--apk {args.apk}: not a ZIP (an APK is one)')
    return info, sha, size, path


def previous_apk(out_dir):
    """the android_apk section of the published manifest, or None"""
    try:
        env = json.load(open(os.path.join(out_dir, 'manifest.json'), encoding='utf-8'))
        a = json.loads(env['payload']).get('android_apk')
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
    return a if isinstance(a, dict) else None


def decide_apk(args, out_dir):
    """(section or None, source path or None). The new --apk, else the published one while its file is intact."""
    prev = previous_apk(out_dir) if out_dir else None
    if prev is not None and check_apk(prev) is not None:
        print('warning: the published android_apk section is invalid; ignored', file=sys.stderr)
        prev = None
    if args.apk:
        info, sha, size, path = prepare_apk(args)
        mv = args.apk_min_version_code
        if mv is None:
            mv = info.get('min_version_code', 0)
        a = make_apk(info, sha, size, mv)
        err = check_apk(a)
        if err:
            sys.exit('--apk-info: ' + err[len('android_apk: '):])
        if prev:
            if a['version_code'] < prev['version_code']:
                sys.exit(f'--apk: version code {a["version_code"]} is below the published {prev["version_code"]}; '
                         f'phones ignore a lower one (raise client_build in android-client.yml, or --no-apk)')
            if a['version_code'] == prev['version_code'] and a['sha256'] != prev['sha256']:
                sys.exit(f'--apk: version code {a["version_code"]} is published with another file; '
                         f'a new APK needs a higher client_build')
        return a, path
    if args.apk_min_version_code is not None and not prev:
        sys.exit('--apk-min-version-code needs --apk (no app update is published)')
    if args.no_apk or not prev:
        return None, None
    blob = apk_blob_path(out_dir, prev['sha256'])
    if not os.path.isfile(blob) or os.path.getsize(blob) != prev['size'] or sha256_file(blob) != prev['sha256']:
        print('warning: the published APK file is missing or changed; the app update entry is dropped', file=sys.stderr)
        return None, None
    if args.apk_min_version_code is not None:
        prev = dict(prev, min_version_code=args.apk_min_version_code)
        err = check_apk(prev)
        if err:
            sys.exit('--apk-min-version-code: ' + err[len('android_apk: '):])
    return prev, blob


def publish_apk(out, apk, src):
    """copies the plain APK to OUT/apk/<sha[:2]>/<sha>.apk (atomic; a present intact file is kept)"""
    if not apk:
        return
    dst = apk_blob_path(out, apk['sha256'])
    if os.path.isfile(dst) and os.path.getsize(dst) == apk['size']:
        return
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(dst), prefix='.apk.')
    try:
        with os.fdopen(fd, 'wb') as f, open(src, 'rb') as s:
            shutil.copyfileobj(s, f, 1 << 20)
        os.chmod(tmp, 0o644)
        os.replace(tmp, dst)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def prune_apks(out, apk):
    """removes every file of OUT/apk/ the new manifest does not name; returns how many went"""
    root = os.path.join(out, APK_DIR)
    keep = apk_blob_path(out, apk['sha256']) if apk else None
    removed = 0
    if not os.path.isdir(root):
        return 0
    for dirpath, _, names in os.walk(root, topdown=False):
        for n in names:
            if os.path.join(dirpath, n) != keep:
                os.remove(os.path.join(dirpath, n))
                removed += 1
        if dirpath != root and not os.listdir(dirpath):
            os.rmdir(dirpath)
    if not os.listdir(root):
        os.rmdir(root)
    return removed


def native_blob_path(out_dir, sha):
    return os.path.join(out_dir, NATIVE_DIR, sha[:2], sha)


# ---------------------------------------------------------------- manifest

def make_payload(entries, version, min_version, min_package, parallel, channel, created, native=None, android=None, apk=None):
    """entries: (path, plaintext sha256, plaintext size, blob sha256, blob size). android: None leaves the phone
    section out, a tuple of extra path prefixes (maybe empty) writes it."""
    payload = {
        'format': 1, 'product': PRODUCT, 'channel': channel, 'version': version, 'created': created,
        'min_version': min_version, 'min_package': min_package, 'parallel': parallel, 'files_url': 'files/',
        'encryption': ENCRYPTION,
        'files': [{'path': p, 'sha256': h, 'size': s, 'blob': b, 'blob_size': bs} for p, h, s, b, bs in entries],
    }
    if native is not None:
        payload['native'] = native
    if android is not None:
        payload['android'] = make_android(entries, android)
    if apk is not None:
        payload['android_apk'] = apk
    return json.dumps(payload, sort_keys=True, separators=(',', ':'), ensure_ascii=True)


def make_envelope(payload_text, public_hex, signature_hex):
    return json.dumps({'format': FORMAT, 'key': public_hex, 'signature': signature_hex, 'payload': payload_text},
                      indent=1, ensure_ascii=True) + '\n'


def check_payload(m, last_version=None):
    """None when the client accepts the decoded payload (same checks as updater_core.lua validateManifest)."""
    if not isinstance(m, dict):
        return 'payload is not a JSON object'
    if m.get('format') != 1:
        return 'unknown payload format'
    if m.get('product') != PRODUCT:
        return 'manifest of another product'
    if m.get('encryption') != ENCRYPTION:
        return 'manifest is not encrypted'
    v = m.get('version')
    if not isinstance(v, int) or v < 1:
        return 'bad version'
    if last_version is not None and v < last_version:
        return 'older manifest'
    files = m.get('files')
    if not isinstance(files, list) or len(files) > MAX_FILES:
        return 'bad file list'
    seen = set()
    for f in files:
        why = check_path(f.get('path'))
        if why:
            return f'refused path {f.get("path")!r}: {why}'
        if f['path'].lower() in seen:
            return 'duplicate path ' + f['path']
        seen.add(f['path'].lower())
        if not re.fullmatch(r'[0-9a-f]{64}', str(f.get('sha256'))):
            return 'bad sha256 for ' + f['path']
        if not isinstance(f.get('size'), int) or not 0 <= f['size'] <= MAX_FILE_SIZE:
            return 'bad size for ' + f['path']
        if not re.fullmatch(r'[0-9a-f]{64}', str(f.get('blob'))):
            return 'bad blob for ' + f['path']
        if f.get('blob_size') != f['size'] + BLOB_OVERHEAD:
            return 'bad blob_size for ' + f['path']
    if 'android' in m:
        err = check_android(m['android'], files)
        if err:
            return err
    if 'android_apk' in m:
        err = check_apk(m['android_apk'])
        if err:
            return err
    if 'native' in m:
        return check_native(m['native'])
    return None


def check_sprite_shards(client_dir, entries, min_package, with_single_spr=False):
    """problems with sprite shard sets in data/things/ (texts; 'warning: ...' ones do not stop the build)"""
    sys.path.insert(0, os.path.join(HERE, 'sprites'))
    import spr_shards
    by_path = {p: h for p, h, _ in entries}
    out = []
    for path in sorted(by_path):
        if not (path.startswith('data/things/') and path.endswith('.sprshards')):
            continue
        folder, name = path.rsplit('/', 1)
        name = name[:-len('.sprshards')]
        try:
            idx = spr_shards.check(os.path.join(client_dir, folder), name, quiet=True, hashes=False)
        except spr_shards.ShardError as e:
            out.append(f'{path}: {e}')
            continue
        for _, _, fname, _, sha in idx['shards']:
            if by_path.get(f'{folder}/{fname}') != sha:
                out.append(f'{folder}/{fname}: SHA-256 differs from {path} (split again with spr_shards.py)')
        single = f'{folder}/{name}.spr'
        if single in by_path and not with_single_spr:
            out.append(f'{single} and the shard set {path} are both here: players would download the sprites twice. '
                       f'Remove {name}.spr, or pass --with-single-spr to ship both on purpose')
        if single not in by_path and not min_package:
            out.append(f'{path}: a shard set needs --min-package (the first package built with base patch 0048); '
                       f'an older client ignores the shards and would draw the new dat with its old {name}.spr')
    for path in sorted(by_path):
        if path.startswith('data/things/') and path.endswith('.spr') and not path[:-4].rsplit('.', 1)[-1].isdigit():
            if path[:-4] + '.sprshards' not in by_path:
                out.append(f'warning: {path} without a shard set: a client whose install has {path[:-4]}.sprshards '
                           f'keeps loading its shards (client/BASE.md 0048)')
    return out


def overlay_size(entries):
    """bytes of the in-memory ZIP the client builds when every file is in its update tree (base patch 0103,
    chaosblob::StoreZip::sizeFor: 22 + per file 30 + 46 + 2 x name + data)"""
    return 22 + sum(76 + 2 * len(path.encode('utf-8')) + size for path, _, size in entries)


def package_baseline(client_dir):
    """Services.update.baseline of the client's init.lua (base patch 0101): the update version the package's own files
    are (its release number). 0 when the field is missing (a package built before 0101) or not a number."""
    try:
        text = open(os.path.join(client_dir, 'init.lua'), encoding='utf-8', errors='replace').read()
    except OSError:
        return 0
    block = re.search(r'\n  update = \{\n(.*?)\n  \}', text, re.S)
    m = re.search(r'(?m)^\s*baseline = (\d{1,9})\s*,?\s*$', block.group(1)) if block else None
    return int(m.group(1)) if m else 0


def previous_version(out_dir):
    try:
        env = json.load(open(os.path.join(out_dir, 'manifest.json'), encoding='utf-8'))
        return json.loads(env['payload'])['version']
    except (OSError, ValueError, KeyError, TypeError):
        return 0


def _load_reusable_blobs(out, files_dir, uc, ckey, dev):
    """Verified (sha256, size) -> (blob, blob_size) map from out/manifest.json when key and dev flag match."""
    mpath = os.path.join(out, 'manifest.json')
    if not os.path.isfile(mpath):
        return {}
    try:
        env = json.load(open(mpath, encoding='utf-8'))
        prev = json.loads(env['payload'])
    except (OSError, ValueError, KeyError, TypeError):
        return {}
    files = prev.get('files') if isinstance(prev, dict) else None
    if not isinstance(files, list):
        return {}
    cand, probe = {}, None
    for entry in files:
        if not isinstance(entry, dict):
            continue
        h, size = entry.get('sha256'), entry.get('size')
        blob, bsize = entry.get('blob'), entry.get('blob_size')
        if not (isinstance(h, str) and isinstance(blob, str) and len(blob) >= 2 and _int(size) and _int(bsize)):
            continue
        dst = os.path.join(files_dir, blob[:2], blob)
        try:
            st = os.stat(dst)
        except OSError:
            continue
        if not stat.S_ISREG(st.st_mode) or st.st_size != bsize:
            continue
        key = (h, size)
        if key not in cand:
            cand[key] = (blob, bsize)
            if probe is None or bsize < probe[2]:
                probe = (dst, h, bsize)
    if probe is None:
        return {}
    try:
        flags, dec_sha = uc.decrypt_file(probe[0], ckey)
    except uc.BlobError:
        return {}
    if dec_sha != probe[1] or bool(flags & uc.FLAG_DEV) != bool(dev):
        return {}
    return cand


def _encrypt_blob(files_dir, uc, ckey, dev, h, src, size):
    """Encrypt one distinct plaintext file into files_dir, returning (h, blob_sha, blob_size, added_count)."""
    fd, tmp = tempfile.mkstemp(dir=files_dir, prefix='.blob.')
    try:
        with os.fdopen(fd, 'wb') as f:
            c, csize = uc.encrypt_file(src, f, ckey, dev=dev)
        dst = os.path.join(files_dir, c[:2], c)
        if os.path.isfile(dst) and os.path.getsize(dst) == csize:
            os.remove(tmp)
            added = 0
        else:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            os.chmod(tmp, 0o644)
            os.replace(tmp, dst)
            added = 1
        return h, c, csize, added
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def build(args):
    client_dir = os.path.abspath(args.client_dir)
    if not os.path.isfile(os.path.join(client_dir, 'init.lua')):
        sys.exit(f'{client_dir}: not an assembled client folder (no init.lua)')
    roots = [r.strip() for r in args.roots.split(',') if r.strip()]
    files, problems = collect(client_dir, roots)
    if problems:
        for p in problems[:50]:
            print('refused:', p, file=sys.stderr)
        sys.exit(f'{len(problems)} file(s) the client would refuse; fix or remove them')
    if not files:
        sys.exit('no files under ' + ', '.join(roots))
    checked, total = [], 0
    for rel, full in files:
        size = os.path.getsize(full)
        if size > MAX_FILE_SIZE:
            hint = ''
            if rel.startswith('data/things/') and rel.lower().endswith('.spr'):
                hint = (f'; ship it as sprite shards: python3 -I client/tools/sprites/spr_shards.py split '
                        f'{rel.rsplit("/", 1)[-1]} <folder>, then leave the single file out '
                        f'(client/MANIFEST.md "Sharded sprites")')
            sys.exit(f'{rel}: larger than {MAX_FILE_SIZE} bytes (the client updater refuses it){hint}')
        checked.append((rel, full, size))
        total += size
    workers = min(8, os.cpu_count() or 2)
    if len(checked) > 1:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            hashes = list(pool.map(sha256_file, (full for _, full, _ in checked)))
    else:
        hashes = [sha256_file(full) for _, full, _ in checked]
    entries, blobs = [], {}
    for (rel, full, size), h in zip(checked, hashes):
        entries.append((rel, h, size))
        blobs.setdefault(h, (full, size))
    overlay = overlay_size(entries)
    if overlay >= MAX_OVERLAY_SIZE:
        sys.exit(f'{len(entries)} files make an update overlay of {overlay} bytes; the client mounts at most '
                 f'{MAX_OVERLAY_SIZE} (a ZIP without ZIP64, base patch 0103)')
    things = [e for e in entries if e[0].startswith('data/things/') and e[0].lower().endswith(('.dat', '.spr'))]
    if not things:
        print('warning: no Tibia.dat/.spr under data/things/ (the pair is not part of this update)', file=sys.stderr)
    for problem in check_sprite_shards(client_dir, entries, args.min_package, args.with_single_spr):
        if problem.startswith('warning: '):
            print(problem, file=sys.stderr)
        else:
            sys.exit(problem)

    native_entries, native_src, native = None, {}, None
    if args.native_dir:
        native_entries, native_src, native = read_native(args)
    prev = previous_version(args.out) if args.out else 0
    # the package's baseline (its release number, Services.update.baseline) IS the version of its files: clients never
    # apply a manifest below their own baseline, so a manifest of these files under another number would either be
    # skipped by this package's own players (lower) or put these older files over a newer package's (higher)
    baseline = package_baseline(client_dir)
    if baseline and args.version is not None and args.version != baseline:
        sys.exit(f'--version {args.version} is not this package\'s baseline {baseline} (Services.update.baseline, its release '
                 f'number); the manifest of these files must be version {baseline}')
    version = args.version if args.version is not None else (baseline or prev + 1)
    if version < 1:
        sys.exit('--version must be 1 or more')
    if version <= prev and not args.dry_run:
        sys.exit(f'version {version} is not newer than the published {prev}; clients refuse older manifests'
                 + (' (this package is older than the published one: publish a newer package)' if baseline else ''))
    min_version = args.min_version if args.min_version is not None else 0
    if min_version > version:
        sys.exit('--min-version cannot be above --version')
    created = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    android = None if args.no_android else tuple(args.android_exclude or ())
    for x in android or ():
        if not re.fullmatch(r'(modules|mods|data|layouts)/[A-Za-z0-9 ._()+,/-]*/', x) or '..' in x:
            sys.exit(f'--android-exclude {x!r}: a folder prefix like data/images/streamer/ (with the final slash)')
    apk, apk_src = decide_apk(args, os.path.abspath(args.out) if args.out else None)
    if apk and apk['version_code'] < args.min_package:
        print(f'warning: the APK (version code {apk["version_code"]}) is below --min-package {args.min_package}: '
              f'a phone could not get past the block with it', file=sys.stderr)
    if android is not None and not any(e[0].startswith('data/things/') and e[0].lower().endswith('.dat')
                                       and not android_excluded(e[0], android) for e in entries):
        print('warning: no data/things/*.dat in the phone data list (a phone could not start from this update)',
              file=sys.stderr)
    summary = (f'{len(entries)} files, {len(blobs)} distinct, {total / 1024 / 1024:.1f} MB, version {version}'
               + (f', native package {args.native_package} ({len(native_entries)} files)' if native else '')
               + (f' (package baseline {baseline})' if baseline else '') + ', '
               f'min_version {min_version}, min_package {args.min_package}, parallel {args.parallel}'
               + (f', app update {apk["version_name"]} (code {apk["version_code"]})' if apk else '')
               + (f', phone data {sum(1 for e in entries if not android_excluded(e[0], android))} files'
                  if android is not None else ''))
    if args.dry_run:
        # the blob hashes need the key: the payload rules are checked with stand-ins
        stand_in = [(p, h, s, h, s + BLOB_OVERHEAD) for p, h, s in entries]
        err = check_payload(json.loads(make_payload(stand_in, version, min_version, args.min_package, args.parallel,
                                                    args.channel, created, native, android, apk)))
        if err:
            sys.exit('internal: ' + err)
        print('dry run (unsigned, unencrypted, nothing written):', summary)
        return 0

    if not args.dev and args.min_package < ENCRYPTED_MIN_PACKAGE:
        sys.exit(f'--min-package {args.min_package}: encrypted updates need --min-package {ENCRYPTED_MIN_PACKAGE} or '
                 f'more (older clients cannot decrypt them and must download the new client)')
    key_path = args.key or os.environ.get('CHAOS_UPDATE_KEY')
    if not key_path:
        sys.exit('no private key: give --key PATH or set CHAOS_UPDATE_KEY to its path (or use --dry-run)')
    seed = read_seed(key_path)
    public = public_from_seed(seed)
    ckey, dev = blob_key(args, need=True)
    uc = crypt()

    out = os.path.abspath(args.out)
    if inside_this_repo(out):
        sys.exit(f'refused: {out} is inside the repository; publish to the website folder')
    files_dir = os.path.join(out, 'files')
    os.makedirs(files_dir, exist_ok=True)
    # encrypt each distinct file once (reusing verified identical blobs from out/manifest.json); the blob is addressed
    # by its own SHA-256 (the bytes the web server holds)
    reuse = _load_reusable_blobs(out, files_dir, uc, ckey, dev)
    enc, new, pending = {}, 0, []
    for h, (src, size) in sorted(blobs.items()):
        reused = reuse.get((h, size))
        if reused is not None:
            enc[h] = reused
        else:
            pending.append((h, src, size))
    if pending:
        workers = min(8, os.cpu_count() or 2)
        if len(pending) > 1:
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
                results = list(pool.map(lambda it: _encrypt_blob(files_dir, uc, ckey, dev, *it), pending))
        else:
            results = [_encrypt_blob(files_dir, uc, ckey, dev, *pending[0])]
        for h, c, csize, added in results:
            enc[h] = (c, csize)
            new += added
    full = [(p, h, s) + enc[h] for p, h, s in entries]
    payload = make_payload(full, version, min_version, args.min_package, args.parallel, args.channel, created, native,
                           android, apk)
    err = check_payload(json.loads(payload))
    if err:
        sys.exit('internal: ' + err)
    # plain native blobs first, like the encrypted ones: the manifest is written last
    publish_native(out, native_entries or [], native_src)
    publish_apk(out, apk, apk_src)
    signature = sign(seed, payload.encode('ascii'))
    if not verify_sig(public, payload.encode('ascii'), signature):
        sys.exit('internal: the new signature does not verify')
    fd, tmp = tempfile.mkstemp(dir=out, prefix='.manifest.')
    with os.fdopen(fd, 'w', encoding='ascii') as f:
        f.write(make_envelope(payload, public.hex(), signature.hex()))
    os.chmod(tmp, 0o644)
    os.replace(tmp, os.path.join(out, 'manifest.json'))
    removed = prune_blobs(files_dir, {c for c, _ in enc.values()})
    removed += prune_blobs(os.path.join(out, NATIVE_DIR), {h for _, h, _ in native_entries or []})
    removed += prune_apks(out, apk)
    print(f'published {summary}; encrypted ({"DEVELOPMENT key" if dev else KEY_ENV}); {new} new blob(s), '
          f'{removed} old file(s) removed; public key {public.hex()}')
    return 0


def read_native(args):
    """([(name, sha256, size)], {sha256: abspath}) of --native-dir, or exits with the reason."""
    if args.native_package is None:
        sys.exit('--native-dir needs --native-package (the package number of these files, Services.update.package)')
    if args.native_package < args.min_package:
        sys.exit(f'--native-package {args.native_package} is below --min-package {args.min_package}: the launcher '
                 f'would leave the player on a package the manifest calls too old')
    nd = os.path.abspath(args.native_dir)
    if not os.path.isdir(nd):
        sys.exit(f'{nd}: not a folder')
    files, problems = collect_native(nd)
    if problems:
        for p in problems:
            print('refused:', p, file=sys.stderr)
        sys.exit(f'{len(problems)} native file(s) the launcher would refuse')
    if not files:
        sys.exit(f'{nd}: no .exe .dll .pack files')
    entries, src, chunk_map = [], {}, {}
    tasks = []
    for name, full in files:
        size = os.path.getsize(full)
        csize = args.native_chunk if args.native_chunk and size > args.native_chunk else 0
        tasks.append((name, full, size, csize))
    if len(tasks) > 1:
        workers = min(8, os.cpu_count() or 2)
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            hashed = list(pool.map(lambda it: hash_file_and_chunks(it[1], it[3]), tasks))
    else:
        hashed = [hash_file_and_chunks(it[1], it[3]) for it in tasks]
    for (name, full, size, _), (h, chunks) in zip(tasks, hashed):
        entries.append((name, h, size))
        src.setdefault(h, full)
        if chunks is not None:
            chunk_map.setdefault(h, chunks)
    names = {n.lower() for n, _, _ in entries}
    if args.native_game.lower() not in names:
        sys.exit(f'--native-game {args.native_game}: not in {nd}')
    if args.native_launcher and args.native_launcher.lower() not in names:
        sys.exit(f'--native-launcher {args.native_launcher}: not in {nd}')
    native = make_native(entries, args.native_package, args.native_game, args.native_launcher,
                         args.native_chunk, src, chunk_map=chunk_map)
    err = check_native(native)
    if err:
        sys.exit('refused: ' + err)
    return entries, src, native


def publish_native(out, entries, src):
    """copies the plain native blobs to OUT/native/<sha[:2]>/<sha> (atomic per file; a present blob is kept)"""
    for _, h, size in entries:
        dst = native_blob_path(out, h)
        if os.path.isfile(dst) and os.path.getsize(dst) == size:
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(dst), prefix='.native.')
        try:
            with os.fdopen(fd, 'wb') as f, open(src[h], 'rb') as s:
                shutil.copyfileobj(s, f, 1 << 20)
            os.chmod(tmp, 0o644)
            os.replace(tmp, dst)
        except BaseException:
            if os.path.exists(tmp):
                os.remove(tmp)
            raise


def prune_blobs(files_dir, keep):
    """removes every file of PUBLISH_DIR/files/ the new manifest does not name (older blobs, the plain blobs of a
    publish before build 13, leftovers) and the folders left empty. Returns how many files went."""
    removed = 0
    if not os.path.isdir(files_dir):
        return 0
    for dirpath, dirnames, filenames in os.walk(files_dir, topdown=False):
        for name in filenames:
            if name not in keep or os.path.basename(dirpath) != name[:2]:
                os.remove(os.path.join(dirpath, name))
                removed += 1
        if dirpath != files_dir and not os.listdir(dirpath):
            os.rmdir(dirpath)
    return removed


def verify(args):
    out = os.path.abspath(args.publish_dir)
    try:
        env = json.load(open(os.path.join(out, 'manifest.json'), encoding='utf-8'))
    except (OSError, ValueError) as e:
        sys.exit(f'manifest.json: {e}')
    if env.get('format') != FORMAT or not isinstance(env.get('payload'), str):
        sys.exit('manifest.json: not a Cinders of Chaos update envelope')
    if not re.fullmatch(r'[0-9a-f]{64}', args.public or ''):
        sys.exit('--public: 64 lowercase hex digits')
    if not re.fullmatch(r'[0-9a-f]{128}', str(env.get('signature'))):
        sys.exit('refused: the manifest is not signed')
    if not verify_sig(bytes.fromhex(args.public), env['payload'].encode('utf-8'), bytes.fromhex(env['signature'])):
        sys.exit('refused: bad signature')
    m = json.loads(env['payload'])
    err = check_payload(m)
    if err:
        sys.exit('refused: ' + err)
    found = blob_key(args, need=False)
    uc = crypt() if found else None
    workers = min(8, os.cpu_count() or 2)

    def check_blob(b):
        blob = os.path.join(out, 'files', b[:2], b)
        if not os.path.isfile(blob):
            return b, -1, None, None
        dsize = os.path.getsize(blob)
        dsha = sha256_file(blob)
        if not found or dsha != b:
            return b, dsize, dsha, None
        try:
            return b, dsize, dsha, uc.decrypt_file(blob, found[0])[1]
        except uc.BlobError as e:
            return b, dsize, dsha, 'error: ' + str(e)

    uniq_blobs = list(dict.fromkeys(f['blob'] for f in m['files']))
    if len(uniq_blobs) > 1:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            blob_rows = list(pool.map(check_blob, uniq_blobs))
    else:
        blob_rows = [check_blob(b) for b in uniq_blobs]
    blob_info = {b: (dsize, dsha, plain_res) for b, dsize, dsha, plain_res in blob_rows}
    bad = 0
    for f in m['files']:
        dsize, dsha, plain_res = blob_info[f['blob']]
        if dsize < 0 or dsize != f['blob_size'] or dsha != f['blob']:
            print('bad blob for', f['path'], file=sys.stderr)
            bad += 1
            continue
        if found:
            if plain_res != f['sha256']:
                why = plain_res if plain_res.startswith('error') else 'another SHA-256'
                print('bad blob for', f['path'], f'(does not decrypt to the signed content: {why})', file=sys.stderr)
                bad += 1
    nat = m.get('native')
    nat_files = (nat or {}).get('files', [])

    def check_nat(nf):
        blob = native_blob_path(out, nf['sha256'])
        if not os.path.isfile(blob) or os.path.getsize(blob) != nf['size']:
            return 'bad native file', nf['path']
        chunk = nf['chunk'] if 'chunks' in nf else 0
        whole, chunks = hash_file_and_chunks(blob, chunk)
        if whole != nf['sha256']:
            return 'bad native file', nf['path']
        if 'chunks' in nf and chunks != nf['chunks']:
            return 'bad chunk hashes of native file', nf['path']
        return None

    if len(nat_files) > 1:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            nat_results = list(pool.map(check_nat, nat_files))
    else:
        nat_results = [check_nat(nf) for nf in nat_files]
    for err_msg in nat_results:
        if err_msg is not None:
            print(err_msg[0], err_msg[1], file=sys.stderr)
            bad += 1
    apk = m.get('android_apk')
    if apk:
        blob = apk_blob_path(out, apk['sha256'])
        if not os.path.isfile(blob) or os.path.getsize(blob) != apk['size'] or sha256_file(blob) != apk['sha256']:
            print('bad APK file', apk['url'], file=sys.stderr)
            bad += 1
    if bad:
        sys.exit(f'{bad} blob(s) missing or changed')
    print(f'ok: version {m["version"]}, {len(m["files"])} files, '
          + (f'{len(nat["files"])} native files (package {nat["package"]}), ' if nat else '')
          + (f'{m["android"]["count"]} phone files, ' if m.get('android') else '')
          + (f'app update {apk["version_name"]} (code {apk["version_code"]}), ' if apk else '') + 'signature good, '
          + ('every blob decrypts to its signed content' if found else
             f'blobs checked as ciphertext only (no {KEY_ENV}: plaintext not checked)'))
    return 0


def set_apk(args):
    out = os.path.abspath(args.publish_dir)
    if not (args.apk or args.remove or args.apk_min_version_code is not None):
        sys.exit('set-apk needs --apk with --apk-info, --remove, or --apk-min-version-code')
    if args.apk and args.remove:
        sys.exit('--apk and --remove together')
    if args.apk_info and not args.apk:
        sys.exit('--apk-info needs --apk')
    key_path = args.key or os.environ.get('CHAOS_UPDATE_KEY')
    if not key_path:
        sys.exit('no private key: give --key PATH or set CHAOS_UPDATE_KEY to its path')
    seed = read_seed(key_path)
    public = public_from_seed(seed)
    try:
        env = json.load(open(os.path.join(out, 'manifest.json'), encoding='utf-8'))
        m = json.loads(env['payload'])
        old_sig = bytes.fromhex(env['signature'])
    except (OSError, ValueError, KeyError, TypeError) as e:
        sys.exit(f'manifest.json: {e}')
    if env.get('key') != public.hex() or not verify_sig(public, env['payload'].encode('utf-8'), old_sig):
        sys.exit('refused: the published manifest is not signed by this key')
    args.no_apk = args.remove
    apk, src = decide_apk(args, out)
    if apk is None:
        m.pop('android_apk', None)
    else:
        m['android_apk'] = apk
    err = check_payload(m)
    if err:
        sys.exit('internal: ' + err)
    payload = json.dumps(m, sort_keys=True, separators=(',', ':'), ensure_ascii=True)
    publish_apk(out, apk, src)
    signature = sign(seed, payload.encode('ascii'))
    if not verify_sig(public, payload.encode('ascii'), signature):
        sys.exit('internal: the new signature does not verify')
    fd, tmp = tempfile.mkstemp(dir=out, prefix='.manifest.')
    with os.fdopen(fd, 'w', encoding='ascii') as f:
        f.write(make_envelope(payload, public.hex(), signature.hex()))
    os.chmod(tmp, 0o644)
    os.replace(tmp, os.path.join(out, 'manifest.json'))
    removed = prune_apks(out, apk)
    print(f'manifest version {m["version"]} signed again: '
          + (f'app update {apk["version_name"]} (code {apk["version_code"]}, minimum {apk["min_version_code"]})'
             if apk else 'no app update') + f'; {removed} old file(s) removed')
    return 0


def check_pack_name(n):
    """None for a safe relative file name inside a pack, else the reason"""
    if not n or n.startswith('/') or '\\' in n or ':' in n or '\0' in n:
        return 'unsafe path'
    if any(p in ('', '.', '..') for p in n.split('/')):
        return 'unsafe path'
    return None


THINGS_LIST = 'chaos_things.txt'  # O901: the list of the sprite pair volumes in a pack (pack_client.py THINGS_LIST)
THINGS_HEADER = 'chaos-things 1'


def parse_things_list(text):
    """chaos_things.txt -> [(name, size)]; None unless every line is right (pack_client.parse_things_list, the
    engine's chaosthings::parseList of base patch 0240)."""
    lines = text.split('\n')
    if lines and lines[-1] == '':
        lines.pop()
    lines = [x[:-1] if x.endswith('\r') else x for x in lines]
    if len(lines) < 2 or lines[0] != THINGS_HEADER or len(lines) > 100:
        return None
    out = []
    for i, line in enumerate(lines[1:], 1):
        parts = line.split(' ')
        if len(parts) != 2 or parts[0] != 'chaos_things_%02d.pack' % i:
            return None
        num = parts[1]
        if not (num.isascii() and num.isdigit()) or num[0] == '0' or len(num) > 10 or int(num) >= 1 << 31:
            return None
        out.append((parts[0], int(num)))
    return out


def unpack(args):
    """chaos.pack -> DEST with the key of CHAOS_CLIENT_KEY that opens it (streamed: the ZIP goes through a temporary
    file beside DEST, the ~900 MB pack is never held in memory)"""
    uc = crypt()
    import zipfile
    dest = os.path.abspath(args.dest)
    if os.path.exists(dest) and os.listdir(dest):
        sys.exit(f'{dest}: not empty')
    try:
        flags = uc.header_flags(args.pack, uc.PACK)
    except (OSError, uc.BlobError) as e:
        sys.exit(f'{args.pack}: {e}')
    if flags & uc.FLAG_DEV and not args.dev:
        sys.exit(f'{args.pack} is a DEVELOPMENT pack (public key, an allow_dev_key build): refused without --dev')
    keys = client_keys(args.dev)
    if not keys:
        sys.exit(f'no {KEY_ENV}: a packed client (chaos.pack) opens only with the client guard secret it was built '
                 f'with (on the VPS: /etc/chaos/chaos.env)')
    os.makedirs(dest, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(dest), prefix='.pack-')
    os.close(fd)
    index = None
    try:
        for i, key in keys:
            try:
                with open(tmp, 'wb') as f:
                    uc.decrypt_file(args.pack, key, f, uc.PACK)
                index = i
                break
            except uc.BlobError:
                continue
        if index is None:
            sys.exit(f'{args.pack}: no key of {KEY_ENV} opens it (another build key, or a damaged file)')
        volumes = []
        with zipfile.ZipFile(tmp) as z:
            if THINGS_LIST in z.namelist():
                listed = parse_things_list(z.read(THINGS_LIST).decode('ascii', 'replace'))
                if listed is None:
                    sys.exit(f'{args.pack}: a bad {THINGS_LIST}')
                for name, size in listed:
                    vp = os.path.join(os.path.dirname(os.path.abspath(args.pack)), name)
                    if not os.path.isfile(vp) or os.path.getsize(vp) != size:
                        sys.exit(f'{vp}: missing or not {size} bytes (the pack names it: the sprite pair volume, O901)')
                    volumes.append(vp)
            for info in z.infolist():
                n = info.filename
                if n.endswith('/') or n == THINGS_LIST:
                    continue
                if check_pack_name(n):
                    sys.exit(f'{args.pack}: refused entry {n!r}')
                target = os.path.join(dest, *n.split('/'))
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with z.open(info) as src, open(target, 'xb') as dst:
                    shutil.copyfileobj(src, dst, 1 << 20)
        # the plain store-only volumes beside the pack: only data/things/ files, never one the pack already gave
        for vp in volumes:
            with zipfile.ZipFile(vp) as z:
                for info in z.infolist():
                    n = info.filename
                    if n.endswith('/'):
                        continue
                    if check_pack_name(n) or not n.startswith('data/things/'):
                        sys.exit(f'{vp}: refused entry {n!r}')
                    target = os.path.join(dest, *n.split('/'))
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    with z.open(info) as src, open(target, 'xb') as dst:
                        shutil.copyfileobj(src, dst, 1 << 20)
    finally:
        os.remove(tmp)
    print(f'unpacked {args.pack} -> {dest}' + (' (development key)' if args.dev else '') +
          (f' with {len(volumes)} sprite pair volumes' if volumes else ''))
    print(f'key-index={index}')
    return 0


def keygen(args):
    for path in filter(None, (args.private, args.public)):
        if inside_git(path) or inside_this_repo(path):
            sys.exit(f'refused: {path} is inside a git work tree; keep keys outside the repository')
    if os.path.exists(args.private):
        sys.exit(f'{args.private} exists; not overwritten')
    seed = os.urandom(32)
    public = public_from_seed(seed)
    fd = os.open(args.private, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w', encoding='ascii') as f:
        f.write(seed.hex() + '\n')
    if args.public:
        with open(args.public, 'w', encoding='ascii') as f:
            f.write(public.hex() + '\n')
    print('private key:', os.path.abspath(args.private), '(mode 600, back it up offline)')
    print('public key :', public.hex())
    print('put the public key in init.lua: Services.update.publicKey')
    return 0


def pubkey(args):
    print(public_from_seed(read_seed(args.private)).hex())
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    k = sub.add_parser('keygen')
    k.add_argument('--private', required=True)
    k.add_argument('--public')
    pk = sub.add_parser('pubkey')
    pk.add_argument('--private', required=True)
    b = sub.add_parser('build')
    b.add_argument('client_dir')
    b.add_argument('--out')
    b.add_argument('--key')
    b.add_argument('--version', type=int)
    b.add_argument('--min-version', type=int)
    b.add_argument('--min-package', type=int, default=0)
    b.add_argument('--parallel', type=int, default=8, choices=range(1, 9), metavar='1..8')
    b.add_argument('--channel', default='live')
    b.add_argument('--roots', default=','.join(DEFAULT_ROOTS))
    b.add_argument('--dry-run', action='store_true')
    b.add_argument('--with-single-spr', action='store_true',
                   help='ship a single .spr next to its shard set (for clients built before base patch 0048)')
    b.add_argument('--native-dir', help='folder with the package program files for the game launcher (O314)')
    b.add_argument('--native-package', type=int, help='package number of the native files')
    b.add_argument('--native-game', default='Chaos.exe')
    b.add_argument('--native-launcher', help='file name of the launcher itself in --native-dir')
    b.add_argument('--native-chunk', type=int, default=NATIVE_CHUNK_DEFAULT,
                   help='piece size in bytes of the chunk hashes of the native files (default 32 MiB, 0 off; 1 to 128 MiB)')
    b.add_argument('--no-android', action='store_true', help='leave the "android" (phone data) section out')
    b.add_argument('--android-exclude', action='append', metavar='PREFIX',
                   help='a folder the phone does not download, e.g. data/images/streamer/ (repeatable; desktop-only art)')
    b.add_argument('--apk', help='the signed release APK for the Android app update (O313 step 8)')
    b.add_argument('--apk-info', help='JSON next to the APK: version_code, version_name, signer_sha256 (android-client.yml)')
    b.add_argument('--apk-min-version-code', type=int, help='phones below this code cannot play until they update the app')
    b.add_argument('--no-apk', action='store_true', help='remove the published "android_apk" entry')
    b.add_argument('--dev', action='store_true',
                   help='encrypt with the public development key (tests, allow_dev_key packages; never for players)')
    b.add_argument('--key-index', type=int, help=f'which key of {KEY_ENV} ("old,new"), 1-based')
    v = sub.add_parser('verify')
    v.add_argument('publish_dir')
    v.add_argument('--public', required=True)
    v.add_argument('--dev', action='store_true')
    v.add_argument('--key-index', type=int)
    sa = sub.add_parser('set-apk')
    sa.add_argument('publish_dir')
    sa.add_argument('--key')
    sa.add_argument('--apk')
    sa.add_argument('--apk-info')
    sa.add_argument('--apk-min-version-code', type=int)
    sa.add_argument('--remove', action='store_true')
    u = sub.add_parser('unpack')
    u.add_argument('pack')
    u.add_argument('dest')
    u.add_argument('--dev', action='store_true')
    args = ap.parse_args(argv)
    if args.cmd == 'build' and not args.dry_run and not args.out:
        ap.error('build needs --out (or --dry-run)')
    if args.cmd == 'build' and (args.native_package is not None or args.native_launcher) and not args.native_dir:
        ap.error('--native-package and --native-launcher need --native-dir')
    if args.cmd == 'build' and args.native_chunk and not NATIVE_CHUNK_MIN <= args.native_chunk <= NATIVE_CHUNK_MAX:
        ap.error('--native-chunk: 0 (off) or 1 MiB to 128 MiB in bytes')
    if args.cmd == 'build' and args.apk_info and not args.apk:
        ap.error('--apk-info needs --apk')
    if args.cmd == 'build' and args.apk and args.no_apk:
        ap.error('--apk and --no-apk together')
    if args.cmd == 'build' and not re.fullmatch(r'[a-z0-9-]{1,32}', args.channel):
        ap.error('--channel: lowercase letters, digits and dashes')
    return {'keygen': keygen, 'pubkey': pubkey, 'build': build, 'verify': verify, 'unpack': unpack,
            'set-apk': set_apk}[args.cmd](args)


if __name__ == '__main__':
    sys.exit(main())
