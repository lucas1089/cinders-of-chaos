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
[ "${CLIP_DRY:-0}" = 1 ] || echo film > "$3/$CLIP_SHOTS.mp4"
echo log > "$3/client-log.txt"
echo frame > "$3/frame.png"
case "$CLIP_SHOTS" in
  ranger-after) echo "[film] report: 10.0 s, lost 1, healed 1, lowest 40%, alive; health %: 100" >> "$UL_TFS_LOG" ;;
  ranger-before) n=$(grep -c ranger-before "$FAKE_CALLS")
    if [ "$n" -gt "${FAKE_LUCKY:-0}" ]; then end='lowest 0%, died at 8.0 s'; else end='lowest 20%, alive'; fi
    echo "[film] report: 8.0 s, lost 1, healed 1, $end; health %: 100" >> "$UL_TFS_LOG" ;;
esac
[ "$CLIP_SHOTS" != "${FAKE_FAIL:-}" ]
'''


def read(*p):
    with open(os.path.join(REPO, *p), encoding='utf-8') as f:
        return f.read()


class Teaser(unittest.TestCase):
    def run_it(self, films, fail='', lucky=0):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        shutil.copy(os.path.join(HERE, 'teaser_films.sh'), d)
        for name, text in (('clip_tour.sh', FAKE), ('ffprobe', '#!/bin/sh\necho 1280,720,30/1,11.0\n')):
            with open(os.path.join(d, name), 'w', encoding='utf-8') as f:
                f.write(text)
            os.chmod(os.path.join(d, name), 0o755)
        with open(os.path.join(d, 'tfs.log'), 'w', encoding='utf-8') as f:
            f.write('secret line\n')
        env = dict(os.environ, FAKE_CALLS=os.path.join(d, 'calls'), FAKE_FAIL=fail, FAKE_LUCKY=str(lucky), FILM_RETRY_WAIT='0', UL_TFS_LOG=os.path.join(d, 'tfs.log'),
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
        self.assertEqual(calls, ['ranger-dress ranger.env 1280x720', 'ranger-before ranger.env 1280x720', 'ranger-after ranger.env 1280x720', 'grael places.env 1280x720'])
        self.assertEqual([f for f in files if not f.startswith('client-log-')],
                         ['films-report.txt', 'grael.mp4', 'ranger-after.mp4', 'ranger-before.mp4'])
        self.assertIn('died at 8.0 s', report)
        self.assertNotIn('the other way', report)
        self.assertNotIn('secret', report)

    def test_a_failed_film_is_red_and_the_rest_runs(self):
        rc, calls, files, report = self.run_it('ranger-after,varn', fail='ranger-after')
        self.assertEqual(rc, 1)
        self.assertEqual([c.split()[0] for c in calls], ['ranger-dress', 'ranger-after', 'ranger-after', 'varn'])  # one more try, no third
        self.assertIn('ranger-after: the first session failed, one more try', report)
        self.assertIn('varn.mp4', files)

    def test_a_take_that_ends_the_other_way(self):
        rc, calls, _, report = self.run_it('ranger-before', lucky=1)
        self.assertEqual((rc, len(calls)), (0, 3))
        self.assertIn('ranger-before: take 1 ended the other way', report)
        rc, calls, _, report = self.run_it('ranger-before', lucky=9)
        self.assertEqual((rc, len(calls)), (0, 7))  # the gear and six takes at most: then the film is what the game does
        self.assertIn('take 6 ended the other way', report)

    def test_one_list(self):
        logic = read('client', 'overlay', 'modules', 'test_cliptour', 'cliptourlogic.lua')
        block = logic[logic.index('L.FILMS = {'):logic.index('function L.shotIds()')]
        self.assertEqual(re.findall(r"\{id = '([a-z-]+)'", block), ['ranger-dress'] + sorted(FILMS[:2]) + FILMS[2:])  # the gear session is no film
        flow = read('.github', 'workflows', 'spells-video.yml')
        self.assertIn('|'.join(FILMS) + ') ;;', flow)
        self.assertIn(', '.join(FILMS), flow)

    def test_the_stage_is_never_installed(self):
        self.assertNotIn('film_stage', read('server', 'tools', 'install_all.py'))
        self.assertIn('UL_FILM', read('tools', 'ci', 'unity_live_check.sh'))


if __name__ == '__main__':
    unittest.main()
