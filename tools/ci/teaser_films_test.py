#!/usr/bin/env python3
"""Tests of the teaser films (O1114): tools/ci/teaser_films.sh with a stand-in recorder, and one list of films in the script, the workflow and
the client module. No client, no server. Run: python3 -I tools/ci/teaser_films_test.py"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
FILMS = ['ranger-after', 'ranger-before', 'brenmoor', 'varn', 'grael']
FAKE = '''#!/usr/bin/env bash
echo "$CLIP_SHOTS $2 ${CLIP_WIDTH}x$CLIP_HEIGHT" >> "$FAKE_CALLS"
echo film > "$3/$CLIP_SHOTS.mp4"
echo log > "$3/client-log.txt"
echo frame > "$3/frame.png"
[ "$CLIP_SHOTS" != "${FAKE_FAIL:-}" ]
'''


def read(*p):
    with open(os.path.join(REPO, *p), encoding='utf-8') as f:
        return f.read()


class Teaser(unittest.TestCase):
    def run_it(self, films, fail=''):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        shutil.copy(os.path.join(HERE, 'teaser_films.sh'), d)
        for name, text in (('clip_tour.sh', FAKE), ('ffprobe', '#!/bin/sh\necho 1280,720,30/1,11.0\n')):
            with open(os.path.join(d, name), 'w', encoding='utf-8') as f:
                f.write(text)
            os.chmod(os.path.join(d, name), 0o755)
        with open(os.path.join(d, 'tfs.log'), 'w', encoding='utf-8') as f:
            f.write('secret line\n[film] report: alive\n')
        env = dict(os.environ, FAKE_CALLS=os.path.join(d, 'calls'), FAKE_FAIL=fail, FILM_RETRY_WAIT='0', UL_TFS_LOG=os.path.join(d, 'tfs.log'),
                   PATH=d + os.pathsep + os.environ['PATH'])
        out = os.path.join(d, 'out')
        r = subprocess.run(['bash', os.path.join(d, 'teaser_films.sh'), d, out, films, 'ranger.env', 'places.env'],
                           env=env, capture_output=True, text=True)
        with open(os.path.join(d, 'calls'), encoding='utf-8') as f:
            calls = f.read().split('\n')[:-1]
        with open(os.path.join(out, 'films-report.txt'), encoding='utf-8') as f:
            report = f.read()
        return r.returncode, calls, sorted(os.listdir(out)), report

    def test_order_and_files(self):
        rc, calls, files, report = self.run_it('grael,ranger-before,ranger-after')
        self.assertEqual(rc, 0)
        self.assertEqual(calls, ['ranger-after ranger.env 1280x720', 'ranger-before ranger.env 1280x720', 'grael places.env 1280x720'])
        self.assertEqual([f for f in files if not f.startswith('client-log-')],
                         ['films-report.txt', 'grael.mp4', 'ranger-after.mp4', 'ranger-before.mp4'])
        self.assertIn('[film] report: alive', report)
        self.assertNotIn('secret', report)

    def test_a_failed_film_is_red_and_the_rest_runs(self):
        rc, calls, files, report = self.run_it('ranger-after,varn', fail='ranger-after')
        self.assertEqual(rc, 1)
        self.assertEqual([c.split()[0] for c in calls], ['ranger-after', 'ranger-after', 'varn'])  # one more try, no third
        self.assertIn('ranger-after: the first session failed, one more try', report)
        self.assertIn('varn.mp4', files)

    def test_one_list(self):
        logic = read('client', 'overlay', 'modules', 'test_cliptour', 'cliptourlogic.lua')
        block = logic[logic.index('L.FILMS = {'):logic.index('function L.shotIds()')]
        self.assertEqual(re.findall(r"\{id = '([a-z-]+)'", block), FILMS)
        flow = read('.github', 'workflows', 'spells-video.yml')
        self.assertIn('|'.join(FILMS) + ') ;;', flow)
        self.assertIn(', '.join(FILMS), flow)

    def test_the_stage_is_never_installed(self):
        self.assertNotIn('film_stage', read('server', 'tools', 'install_all.py'))
        self.assertIn('UL_FILM', read('tools', 'ci', 'unity_live_check.sh'))


if __name__ == '__main__':
    unittest.main()
