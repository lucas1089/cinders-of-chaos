#!/usr/bin/env python3
"""Unit tests for world_release_meta.py and .github/workflows/world-release.yml (O1292)."""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
ROOT = os.path.dirname(SERVER)
META = os.path.join(HERE, 'world_release_meta.py')
WORKFLOW = os.path.join(ROOT, '.github', 'workflows', 'world-release.yml')

sys.path.insert(0, HERE)
import install_world  # noqa: E402
import world_release_meta  # noqa: E402


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def test_metadata_and_install_world_compat():
    otbm_bytes = b'OTBM-WORLD-DATA-V1'
    spawn_bytes = b'<spawns><spawn centerx="100" centery="100" centerz="7"/></spawns>'
    house_bytes = b'<houses><house name="H1" houseid="1"/></houses>'
    commit = '4aad6c89deadbeef0123456789abcdef01234567'
    date_utc = '2026-12-29T14:30:00Z'

    with tempfile.TemporaryDirectory() as tmp:
        wdir = os.path.join(tmp, 'camp')
        os.makedirs(wdir)
        with open(os.path.join(wdir, 'camp.otbm'), 'wb') as f:
            f.write(otbm_bytes)
        with open(os.path.join(wdir, 'camp-spawn.xml'), 'wb') as f:
            f.write(spawn_bytes)
        with open(os.path.join(wdir, 'camp-house.xml'), 'wb') as f:
            f.write(house_bytes)
        with open(os.path.join(wdir, 'camp.json'), 'w', encoding='utf-8') as f:
            json.dump({'schema': 'chaos-world/1', 'id': 'camp', 'name': 'Camp', 'seed': 1}, f)

        notes = os.path.join(tmp, 'release-notes.md')
        ghenv = os.path.join(tmp, 'github.env')
        r = subprocess.run(
            [
                sys.executable, '-I', META,
                '--world-dir', wdir,
                '--id', 'camp',
                '--spec', 'campaign_world.json',
                '--commit', commit,
                '--notes-out', notes,
                '--github-env', ghenv,
                '--date', date_utc,
            ],
            capture_output=True, text=True, timeout=30,
        )
        check(r.returncode == 0, 'world_release_meta failed: ' + r.stdout + r.stderr)

        otbm_sha = sha256_bytes(otbm_bytes)
        spawn_sha = sha256_bytes(spawn_bytes)
        house_sha = sha256_bytes(house_bytes)
        content_sha = world_release_meta.compute_content_sha256(wdir)
        expected_base = 'camp-20261229-' + content_sha[:8]

        # RELEASE_INFO.txt inside the world directory
        info_path = os.path.join(wdir, 'RELEASE_INFO.txt')
        check(os.path.isfile(info_path), 'RELEASE_INFO.txt must be written inside world_dir')
        kv = dict(line.split('=', 1) for line in open(info_path, encoding='utf-8').read().splitlines() if '=' in line)
        check(kv.get('world') == 'camp', 'world field mismatch: %r' % (kv,))
        check(kv.get('spec') == 'campaign_world.json', 'spec field mismatch')
        check(kv.get('commit') == commit, 'commit field mismatch')
        check(kv.get('date') == date_utc, 'date field mismatch')
        check(kv.get('otbm_sha256') == otbm_sha, 'otbm_sha256 mismatch')
        check(kv.get('spawn_xml_sha256') == spawn_sha, 'spawn_xml_sha256 mismatch')
        check(kv.get('house_xml_sha256') == house_sha, 'house_xml_sha256 mismatch')
        check(kv.get('content_sha256') == content_sha, 'content_sha256 mismatch')
        check(kv.get('archive') == expected_base + '.tar.gz', 'archive name mismatch: %r' % (kv.get('archive'),))

        # Release notes contain commit, OTBM hash, XML hashes, content hash, date, and archived copy name
        notes_txt = open(notes, encoding='utf-8').read()
        for needle, label in (
            (commit, 'commit'),
            (date_utc, 'date'),
            (otbm_sha, 'otbm hash'),
            (spawn_sha, 'spawn xml hash'),
            (house_sha, 'house xml hash'),
            (content_sha, 'content hash'),
            (expected_base + '.tar.gz', 'archive name'),
        ):
            check(needle in notes_txt, 'release notes missing %s: %s' % (label, notes_txt))

        # GITHUB_ENV output
        env_kv = dict(line.split('=', 1) for line in open(ghenv, encoding='utf-8').read().splitlines() if '=' in line)
        check(env_kv.get('WORLD_ARCHIVE_BASE') == expected_base, 'WORLD_ARCHIVE_BASE mismatch: %r' % (env_kv,))
        check(env_kv.get('WORLD_OTBM_SHA256') == otbm_sha, 'WORLD_OTBM_SHA256 mismatch')
        check(env_kv.get('WORLD_CONTENT_SHA256') == content_sha, 'WORLD_CONTENT_SHA256 mismatch')

        # install_world.find_world still accepts the directory with RELEASE_INFO.txt present
        found = install_world.find_world(wdir)
        check(found['id'] == 'camp', 'install_world.find_world failed after RELEASE_INFO.txt')


def test_same_otbm_different_xml_same_day():
    """Two publications on the same day with identical OTBM but different spawn XML must get distinct archive names."""
    otbm_bytes = b'OTBM-SAME-MAP'
    house_bytes = b'<houses><house name="H1" houseid="1"/></houses>'
    date_utc = '2026-12-29T18:00:00Z'
    with tempfile.TemporaryDirectory() as tmp:
        w1 = os.path.join(tmp, 'w1')
        w2 = os.path.join(tmp, 'w2')
        os.makedirs(w1)
        os.makedirs(w2)
        for d, spawn in (
            (w1, b'<spawns><spawn><monster name="Rat"/></spawn></spawns>'),
            (w2, b'<spawns><spawn><monster name="Demon"/></spawn></spawns>'),
        ):
            with open(os.path.join(d, 'camp.otbm'), 'wb') as f:
                f.write(otbm_bytes)
            with open(os.path.join(d, 'camp-spawn.xml'), 'wb') as f:
                f.write(spawn)
            with open(os.path.join(d, 'camp-house.xml'), 'wb') as f:
                f.write(house_bytes)
            with open(os.path.join(d, 'camp.json'), 'w', encoding='utf-8') as f:
                json.dump({'schema': 'chaos-world/1', 'id': 'camp', 'name': 'Camp', 'seed': 1}, f)

        m1 = world_release_meta.build_metadata(w1, 'camp', 'campaign_world.json', '11111111', date_utc)
        m2 = world_release_meta.build_metadata(w2, 'camp', 'campaign_world.json', '22222222', date_utc)
        check(m1['otbm_sha256'] == m2['otbm_sha256'], 'OTBM hashes should match in this test')
        check(m1['spawn_xml_sha256'] != m2['spawn_xml_sha256'], 'spawn XML hashes should differ')
        check(m1['archive_base'] != m2['archive_base'],
              'same-day builds with different XML must produce different archive names: %s == %s'
              % (m1['archive_base'], m2['archive_base']))
        check(m1['archive_tar'] != m2['archive_tar'], 'archive tar names must differ')


def test_refusals():
    with tempfile.TemporaryDirectory() as tmp:
        wdir = os.path.join(tmp, 'bad')
        os.makedirs(wdir)
        notes = os.path.join(tmp, 'notes.md')
        # Missing required files
        r = subprocess.run(
            [sys.executable, '-I', META, '--world-dir', wdir, '--id', 'camp',
             '--spec', 's.json', '--commit', 'abc123', '--notes-out', notes],
            capture_output=True, text=True, timeout=30,
        )
        check(r.returncode == 1, 'expected refusal on missing world files')
        # Bad id
        r = subprocess.run(
            [sys.executable, '-I', META, '--world-dir', wdir, '--id', '../evil',
             '--spec', 's.json', '--commit', 'abc123', '--notes-out', notes],
            capture_output=True, text=True, timeout=30,
        )
        check(r.returncode == 1, 'expected refusal on bad world id')


def test_workflow_invariants():
    txt = open(WORKFLOW, encoding='utf-8').read()
    # Manual-only trigger (no automatic push/schedule publish)
    check('workflow_dispatch:' in txt, 'world-release.yml must be workflow_dispatch')
    m_on = re.search(r'^on:\n(.*?)^\S', txt, re.M | re.S)
    check(m_on is not None, 'could not locate on: block in world-release.yml')
    on_block = m_on.group(1)
    check('push:' not in on_block and 'schedule:' not in on_block,
          'world-release.yml must stay manual-only (no push or schedule trigger)')

    # Calls world_release_meta.py
    check('server/tools/world_release_meta.py' in txt, 'world-release.yml must invoke world_release_meta.py')

    # Current tag contract preserved for world-fetch
    check('tag="world-$WORLD_ID"' in txt, 'world-release.yml must keep world-$WORLD_ID tag')
    check('gh release upload "$tag" "$RUNNER_TEMP/$WORLD_ID.tar.gz" "$RUNNER_TEMP/$WORLD_ID.sha256"' in txt
          and '--clobber' in txt,
          'world-release.yml must keep updating $WORLD_ID.tar.gz and $WORLD_ID.sha256 for world-fetch')

    # Immutable archive copy is never overwritten (checked first, uploaded without --clobber)
    check('"$WORLD_ARCHIVE_BASE.tar.gz" "$WORLD_ARCHIVE_BASE.sha256"' in txt,
          'world-release.yml must upload immutable archive tar and sha256')
    archive_uploads = [line for line in txt.splitlines() if 'gh release upload "$tag" "$RUNNER_TEMP/$asset"' in line]
    check(len(archive_uploads) == 1, 'expected exactly one immutable archive upload line')
    check('--clobber' not in archive_uploads[0], 'immutable archive upload must NOT use --clobber')
    check('grep -qxF "$asset"' in txt, 'world-release.yml must skip existing immutable archive assets')

    # Release notes refreshed on every publish
    check('gh release edit "$tag" -R "$GITHUB_REPOSITORY" --notes-file "$RUNNER_TEMP/release-notes.md"' in txt,
          'world-release.yml must refresh release notes on every publish')


def main():
    test_metadata_and_install_world_compat()
    test_same_otbm_different_xml_same_day()
    test_refusals()
    test_workflow_invariants()
    print('world_release_test: ok')


if __name__ == '__main__':
    main()
