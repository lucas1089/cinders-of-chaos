#!/usr/bin/env python3
"""Prepare immutable archive metadata and release notes for .github/workflows/world-release.yml (O1292).

Usage:
  python3 -I server/tools/world_release_meta.py \\
    --world-dir DIR --id ID --spec SPEC --commit SHA --notes-out PATH \\
    [--github-env PATH] [--date YYYY-MM-DDTHH:MM:SSZ]

Reads <id>.otbm, <id>-spawn.xml, <id>-house.xml and <id>.json in DIR, writes
DIR/RELEASE_INFO.txt (ignored by install_world.py, read by chaos-ctl.sh world-fetch),
writes the release notes markdown to --notes-out, and emits KEY=VALUE lines
(also appended to --github-env when given) with WORLD_ARCHIVE_BASE=<id>-<YYYYMMDD>-<content8>.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import os
import re
import sys

PLAIN_ID = re.compile(r'^[A-Za-z0-9_][A-Za-z0-9._-]*$')
ISO_UTC = re.compile(r'^(\d{4})-(\d{2})-(\d{2})T\d{2}:\d{2}:\d{2}Z$')


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def compute_content_sha256(world_dir):
    """Deterministic SHA-256 over all regular files in world_dir (OTBM, XMLs, manifest, NPCs, scripts),
    excluding RELEASE_INFO.txt so repeated runs on the same world produce the same hash."""
    entries = []
    for dirpath, dirnames, filenames in os.walk(world_dir):
        dirnames.sort()
        for fn in sorted(filenames):
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, world_dir).replace(os.sep, '/')
            if rel == 'RELEASE_INFO.txt':
                continue
            if os.path.isfile(full):
                entries.append((rel, full))
    entries.sort(key=lambda item: item[0])
    h = hashlib.sha256()
    for rel, full in entries:
        size = os.path.getsize(full)
        h.update(rel.encode('utf-8'))
        h.update(b'\0')
        h.update(str(size).encode('ascii'))
        h.update(b'\0')
        with open(full, 'rb') as f:
            for chunk in iter(lambda: f.read(1 << 20), b''):
                h.update(chunk)
    return h.hexdigest()


def build_metadata(world_dir, world_id, spec, commit, date_utc=None):
    if not PLAIN_ID.fullmatch(world_id or ''):
        raise ValueError('bad world id: %r' % (world_id,))
    commit = (commit or '').strip()
    if not commit or '\n' in commit or '\r' in commit:
        raise ValueError('bad commit: %r' % (commit,))
    spec = (spec or '').strip()
    if not spec or '\n' in spec or '\r' in spec:
        raise ValueError('bad spec: %r' % (spec,))

    if date_utc is None:
        date_utc = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    m = ISO_UTC.fullmatch(date_utc)
    if not m:
        raise ValueError('date must be UTC ISO-8601 YYYY-MM-DDTHH:MM:SSZ, got %r' % (date_utc,))
    date_compact = ''.join(m.groups())

    required = {
        'manifest': world_id + '.json',
        'otbm': world_id + '.otbm',
        'spawn_xml': world_id + '-spawn.xml',
        'house_xml': world_id + '-house.xml',
    }
    paths = {}
    for key, fname in required.items():
        p = os.path.join(world_dir, fname)
        if not os.path.isfile(p):
            raise FileNotFoundError('missing required world file: %s' % p)
        paths[key] = p

    otbm_sha = sha256_file(paths['otbm'])
    spawn_sha = sha256_file(paths['spawn_xml'])
    house_sha = sha256_file(paths['house_xml'])
    content_sha = compute_content_sha256(world_dir)
    content_short = content_sha[:8]
    archive_base = '%s-%s-%s' % (world_id, date_compact, content_short)

    return {
        'world': world_id,
        'spec': spec,
        'commit': commit,
        'date': date_utc,
        'date_compact': date_compact,
        'otbm_sha256': otbm_sha,
        'spawn_xml_sha256': spawn_sha,
        'house_xml_sha256': house_sha,
        'content_sha256': content_sha,
        'content_short': content_short,
        'archive_base': archive_base,
        'archive_tar': archive_base + '.tar.gz',
    }


def format_release_info(meta):
    lines = [
        'world=' + meta['world'],
        'spec=' + meta['spec'],
        'commit=' + meta['commit'],
        'date=' + meta['date'],
        'otbm_sha256=' + meta['otbm_sha256'],
        'spawn_xml_sha256=' + meta['spawn_xml_sha256'],
        'house_xml_sha256=' + meta['house_xml_sha256'],
        'content_sha256=' + meta['content_sha256'],
        'archive=' + meta['archive_tar'],
    ]
    return '\n'.join(lines) + '\n'


def format_release_notes(meta):
    wid = meta['world']
    lines = [
        'Generated world `%s` (`world_gen.py`, spec `%s`).' % (wid, meta['spec']),
        '',
        '- **Commit:** `%s`' % meta['commit'],
        '- **Date (UTC):** `%s`' % meta['date'],
        '- **OTBM SHA-256 (`%s.otbm`):** `%s`' % (wid, meta['otbm_sha256']),
        '- **Spawn XML SHA-256 (`%s-spawn.xml`):** `%s`' % (wid, meta['spawn_xml_sha256']),
        '- **House XML SHA-256 (`%s-house.xml`):** `%s`' % (wid, meta['house_xml_sha256']),
        '- **Content SHA-256 (all world files):** `%s`' % meta['content_sha256'],
        '- **Archived copy (not overwritten):** `%s`' % meta['archive_tar'],
        '',
        'VPS: admin app **Mundo gerado > Baixar mundo**, or `chaos-ctl.sh world-fetch %s`.' % wid,
    ]
    return '\n'.join(lines) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(description='Write world release metadata and release notes (O1292).')
    ap.add_argument('--world-dir', required=True)
    ap.add_argument('--id', required=True, dest='world_id')
    ap.add_argument('--spec', required=True)
    ap.add_argument('--commit', required=True)
    ap.add_argument('--notes-out', required=True)
    ap.add_argument('--github-env', default='')
    ap.add_argument('--date', default=None)
    args = ap.parse_args(argv)

    try:
        meta = build_metadata(args.world_dir, args.world_id, args.spec, args.commit, args.date)
    except (ValueError, FileNotFoundError) as exc:
        print('world_release_meta: %s' % exc, file=sys.stderr)
        return 1

    info_path = os.path.join(args.world_dir, 'RELEASE_INFO.txt')
    with open(info_path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(format_release_info(meta))

    notes_dir = os.path.dirname(os.path.abspath(args.notes_out))
    if notes_dir:
        os.makedirs(notes_dir, exist_ok=True)
    with open(args.notes_out, 'w', encoding='utf-8', newline='\n') as f:
        f.write(format_release_notes(meta))

    env_lines = [
        'WORLD_ARCHIVE_BASE=' + meta['archive_base'],
        'WORLD_DATE=' + meta['date'],
        'WORLD_OTBM_SHA256=' + meta['otbm_sha256'],
        'WORLD_SPAWN_SHA256=' + meta['spawn_xml_sha256'],
        'WORLD_HOUSE_SHA256=' + meta['house_xml_sha256'],
        'WORLD_CONTENT_SHA256=' + meta['content_sha256'],
    ]
    if args.github_env:
        with open(args.github_env, 'a', encoding='utf-8', newline='\n') as f:
            for line in env_lines:
                f.write(line + '\n')
    for line in env_lines:
        print(line)
    return 0


if __name__ == '__main__':
    sys.exit(main())
