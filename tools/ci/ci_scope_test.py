#!/usr/bin/env python3
"""Tests of tools/ci/ci_scope.py (O799): the pull request cases, the forced full run, and the table held to ci.yml.

python3 -I tools/ci/ci_scope_test.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import check_tests_run as T  # noqa: E402
import ci_scope as C  # noqa: E402

CI_YML = os.path.join(ROOT, '.github', 'workflows', 'ci.yml')
EVERY = {j: True for j in C.JOBS}


def read(path):
    with open(path, encoding='utf-8') as fh:
        return fh.read()


def run(files, **kw):
    return C.scope(files, **kw)


def ran(s):
    return {j for j in C.JOBS if s['jobs'][j]}


def whole(s):
    return {j for j in C.JOBS if s['all'][j]}


class Cases(unittest.TestCase):
    def assertFull(self, s):
        self.assertTrue(s['full'], s['reason'])
        self.assertEqual(ran(s), set(C.JOBS))
        self.assertEqual(whole(s), set(C.JOBS))
        self.assertEqual(s['areas'], list(C.AREAS))

    def test_android_only(self):
        s = run(['android/app/src/main/java/com/cindersofchaos/admin/PayInfo.java',
                 'android/app/src/test/java/com/cindersofchaos/admin/PayInfoTest.java'])
        self.assertFalse(s['full'])
        self.assertEqual(s['areas'], ['android'])
        self.assertEqual(whole(s), set())
        # checks (quick + the javac step, the locale check) and native (check_desktop_commands reads android/)
        self.assertEqual(ran(s), {'checks', 'native'})

    def test_docs_only(self):
        s = run(['docs/IDEAS.md', 'docs/GAME_GUIDE.md', 'docs/drafts/a.md', 'HANDOFF.md'])
        self.assertFalse(s['full'])
        self.assertEqual(s['areas'], [])
        self.assertEqual(whole(s), set())
        self.assertEqual(ran(s), {'checks'})   # the quick steps only
        self.assertIn('quick', s['reason'])

    def test_docs_read_by_a_check_are_not_plain_text(self):
        self.assertEqual(whole(run(['docs/CLASSES.md'])), {'server-tests', 'checks', 'models', 'audits', 'areaplan', 'campaign-audit', 'mapeditor'})
        self.assertEqual(whole(run(['docs/SPELL_UPGRADES.md'])), {'server-tests', 'checks', 'models', 'audits', 'areaplan', 'campaign-audit', 'mapeditor'})
        self.assertEqual(whole(run(['docs/HUNT_AUDIT.md'])), {'server-tests', 'checks', 'models', 'audits', 'areaplan', 'campaign-audit', 'mapeditor'})
        self.assertEqual(run(['docs/ADMIN_APP.md'])['areas'], ['desktop'])
        self.assertEqual(whole(run(['docs/SPRITE_STYLE.md'])), {'art', 'art-sprites'})
        self.assertEqual(whole(run(['docs/SPELL_VIDEO_AUDIT.md'])), {'art', 'art-sprites'})
        self.assertEqual(run(['ROADMAP.md'])['areas'], ['news'])
        self.assertEqual(ran(run(['ROADMAP.md'])), {'checks'})
        # a docs file that is no markdown (images, vectors, brand art) is read by tools: everything
        self.assertFull(run(['docs/build_code_vectors.txt']))
        self.assertFull(run(['docs/brand/cinders_logo.png']))

    def test_server_lua(self):
        s = run(['server/data/scripts/chaos/arena_core.lua', 'server/tests/arena_test.lua'])
        self.assertFalse(s['full'])
        self.assertEqual(whole(s), {'server-tests', 'art', 'art-sprites', 'checks', 'models', 'audits', 'areaplan', 'campaign-audit', 'mapeditor', 'live-pair'})
        self.assertEqual(ran(s), {'server-tests', 'art', 'art-sprites', 'checks', 'models', 'audits', 'areaplan', 'campaign-audit', 'mapeditor', 'live-pair'})
        self.assertFalse(s['jobs']['native'])

    def test_server_tools_and_docs(self):
        game = {'server-tests', 'art', 'art-sprites', 'checks', 'models', 'audits', 'areaplan', 'campaign-audit', 'mapeditor', 'live-pair'}
        self.assertEqual(whole(run(['server/tools/install_all.py', 'server/README.md', 'client/MANIFEST.md'])), game)
        self.assertEqual(whole(run(['server/deploy/chaos_update.sh'])), game)
        # chaos-ctl.sh is read by the desktop app check of the native job
        s = run(['server/deploy/chaos-ctl.sh'])
        self.assertEqual((whole(s), s['areas'], s['jobs']['native']), (game, ['desktop'], True))

    def test_native_inputs_run_everything(self):
        # the native job builds the C++ headers of the engine patches against the tests in server/tools, client/tools
        self.assertFull(run(['server/src-patches/0097-testers-counted-switch.patch']))
        self.assertFull(run(['server/tools/chaostesterscounted_test.cpp']))
        self.assertFull(run(['server/tools/fuzz/gen_corpus.py']))
        self.assertFull(run(['server/tools/rsa_key.py']))
        self.assertFull(run(['server/tools/proxyprotocol_stubs/a.h']))
        self.assertFull(run(['server/services/clientservices-rs/src/lib.rs']))
        self.assertFull(run(['client/tools/ambient_light_patch_test.py']))
        self.assertFull(run(['client/tools/gen_module_hashes.py']))
        self.assertFull(run(['client/overlay/modules/game_chaosguard/integrity.lua']))
        self.assertFull(run(['client/tools/sprites/drawn_wings/anchor_fixtures.txt']))

    def test_client_module(self):
        s = run(['client/overlay/modules/game_hotbar/hotbar.lua', 'client/overlay/modules/game_hotbar/hotbar.otui'])
        self.assertFalse(s['full'])
        self.assertEqual(whole(s), {'server-tests', 'art', 'art-sprites', 'checks', 'models', 'audits', 'areaplan', 'campaign-audit', 'mapeditor', 'live-pair'})
        self.assertFalse(s['jobs']['native'])

    def test_client_tools_and_engine(self):
        self.assertEqual(whole(run(['client/tools/gen_aura_art.py'])), {'server-tests', 'art', 'art-sprites', 'checks', 'models', 'audits', 'areaplan', 'campaign-audit', 'mapeditor', 'live-pair'})
        self.assertFull(run(['client/base-patches/0219-head-cape-shift.patch']))
        self.assertFull(run(['client/overlay/src/framework/rml/rmlinputlogic.cpp']))
        self.assertEqual(whole(run(['client/android/app/build.gradle'])), set())

    def test_ci_yml_runs_everything(self):
        self.assertFull(run(['.github/workflows/ci.yml']))
        self.assertFull(run(['docs/IDEAS.md', 'tools/ci/check_names.py']))
        self.assertFull(run(['CLAUDE.md']))

    def test_unknown_path_runs_everything(self):
        s = run(['docs/IDEAS.md', 'somewhere/new/file.bin'])
        self.assertFull(s)
        self.assertIn('somewhere/new/file.bin', s['reason'])
        self.assertFull(run(['.gitattributes']))
        self.assertFull(run(['video/promo/plan.json']))

    def test_credits_run_everything_that_generates_from_it(self):
        # gen_credits.py (client and website), gen_unity_credits.py, check_credits.py, the editor release: everything
        s = run(['docs/CREDITS.md'])
        self.assertFull(s)
        self.assertIn('credits', s['reason'])

    def test_parts(self):
        self.assertEqual(run(['desktop/src/main.rs'])['areas'], ['desktop'])
        self.assertEqual(ran(run(['desktop/src/main.rs'])), {'checks', 'native', 'art'})
        self.assertEqual(run(['launcher/src/ticket.rs'])['areas'], ['launcher'])
        self.assertEqual(run(['crates/selfupdate/src/lib.rs'])['areas'], ['desktop', 'launcher'])
        self.assertEqual(whole(run(['launcher/assets/app.ico'])), {'checks', 'models', 'audits', 'areaplan', 'campaign-audit', 'mapeditor'})
        w = run(['website/tests/chaos_seo_test.php'])
        self.assertEqual((w['areas'], whole(w), ran(w)), (['website'], set(), {'checks', 'art'}))
        self.assertEqual(whole(run(['website/overlay/plugins/chaos/legal_lib.php'])), {'server-tests'})
        self.assertEqual(whole(run(['website/tools/gen_sprite_images.py'])), {'art', 'art-sprites', 'live-pair'})
        self.assertEqual(whole(run(['unity/Client/Assets/Chaos/Core/Protocol.cs'])), set())
        self.assertEqual(whole(run(['mapeditor/tools/upstream.py'])), {'checks', 'models', 'audits', 'areaplan', 'campaign-audit', 'mapeditor'})

    def test_mixed_takes_the_union(self):
        s = run(['android/app/x.java', 'website/tests/a_test.php', 'docs/IDEAS.md'])
        self.assertEqual(s['areas'], ['website', 'android'])
        self.assertEqual(ran(s), {'checks', 'native', 'art'})

    def test_push_and_manual_runs_are_full(self):
        self.assertFull(run(['docs/IDEAS.md'], event='push'))
        self.assertFull(run([], event='workflow_dispatch'))

    def test_forced_full_run(self):
        self.assertFull(run(['docs/IDEAS.md'], labels='bug ci-full'))
        self.assertFull(run(['docs/IDEAS.md'], force_text='Fix the docs [CI full]'))
        self.assertFull(run(['android/app/x.java'], force_text='title\nbody\nhead commit message [ci full]'))
        self.assertFalse(run(['docs/IDEAS.md'], labels='ci-fuller', force_text='ci full')['full'])

    def test_empty_pull_request_runs_the_quick_steps(self):
        s = run([''])
        self.assertEqual((s['full'], ran(s)), (False, {'checks'}))

    def test_match(self):
        self.assertTrue(C.match('docs/a.md', 'docs/*.md'))
        self.assertFalse(C.match('docs/x/a.md', 'docs/*.md'))
        self.assertTrue(C.match('docs/x/a.md', 'docs/**/*.md'))
        self.assertTrue(C.match('a.md', '*.md'))
        self.assertFalse(C.match('server/a.md', '*.md'))
        self.assertTrue(C.match('server/data/a/b/c.lua', 'server/data/**'))
        self.assertFalse(C.match('server/database.txt', 'server/data/**'))

    def test_outputs_and_cli(self):
        with tempfile.TemporaryDirectory() as d:
            files = os.path.join(d, 'files.txt')
            out = os.path.join(d, 'out')
            summary = os.path.join(d, 'summary')
            with open(files, 'w') as fh:
                fh.write('android/app/x.java\ndocs/IDEAS.md\n')
            self.assertEqual(C.main(['--files', files, '--github-output', out, '--summary', summary]), 0)
            kv = dict(line.split('=', 1) for line in read(out).splitlines())
            self.assertEqual(kv['areas'], ' android ')
            self.assertEqual((kv['checks'], kv['checks_all'], kv['native'], kv['art'], kv['live_pair']),
                             ('true', 'false', 'true', 'false', 'false'))
            self.assertEqual(kv['full'], 'false')
            self.assertIn('| native | yes | android |', read(summary))


def jobs_of(text):
    """{job id: [lines of the job]} of a workflow file (2-space job ids under `jobs:`)."""
    out = {}
    cur = None
    in_jobs = False
    for line in text.split('\n'):
        if line == 'jobs:':
            in_jobs = True
            continue
        m = re.match(r'^  ([a-z][a-z0-9-]*):$', line)
        if in_jobs and m:
            cur = m.group(1)
            out[cur] = []
        elif cur:
            out[cur].append(line)
    return out


class HeldToWorkflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = read(CI_YML)
        cls.jobs = jobs_of(cls.text)

    def test_every_job_needs_scope(self):
        self.assertEqual(set(self.jobs), {'scope'} | set(C.JOBS))
        for j in C.JOBS:
            head = '\n'.join(self.jobs[j][:12])
            key = j.replace('-', '_')
            self.assertIn('needs: scope', head, j)
            self.assertIn("github.event_name != 'pull_request'", head, j)
            self.assertIn("needs.scope.outputs.%s == 'true'" % key, head, j)
            self.assertIn('!cancelled()', head, j)

    def test_scope_outputs_cover_what_the_script_writes(self):
        scope = '\n'.join(self.jobs['scope'])
        keys = [line.split('=', 1)[0] for line in C.outputs(C.scope(['x']))]
        for k in keys:
            if k == 'reason':
                continue
            self.assertIn('      %s: ${{ steps.scope.outputs.%s }}' % (k, k), scope, k)
        self.assertIn('tools/ci/ci_scope.py', scope)
        self.assertIn('fetch-depth: 2', scope)

    def test_step_areas_are_known_to_the_job(self):
        used = set()
        for j, lines in self.jobs.items():
            body = '\n'.join(lines)
            areas = set(re.findall(r"contains\(env\.CI_AREAS, ' (\w+) '\)", body))
            used |= areas
            if 'env.CI_ALL' in body:
                key = j.replace('-', '_')
                self.assertIn("CI_ALL: ${{ github.event_name != 'pull_request' || needs.scope.outputs.%s_all == 'true' }}"
                              % key, body, j)
                self.assertIn('CI_AREAS: ${{ needs.scope.outputs.areas }}', body, j)
            self.assertTrue(areas <= set(C.JOB_AREAS.get(j, ())), '%s: steps name %s, JOB_AREAS has %s'
                            % (j, sorted(areas), C.JOB_AREAS.get(j)))
            # every area the table gives a job has a step there, or the job would run for nothing
            self.assertEqual(areas, set(C.JOB_AREAS.get(j, ())), j)
        self.assertEqual(used, set(C.AREAS))

    def test_step_ifs_have_one_form(self):
        for line in self.text.split('\n'):
            if line.startswith('        if: '):
                # the scope form, or a test of the outputs of the job's own steps only (the plan cache save of campaign-audit)
                self.assertRegex(line, r"^        if: (env\.CI_ALL == 'true'( \|\| contains\(env\.CI_AREAS, ' \w+ '\))*"
                                       r"|steps\.[\w-]+\.outputs\.[\w-]+ != steps\.[\w-]+\.outputs\.[\w-]+)$")

    def test_quick_steps_always_run(self):
        checks = self.jobs['checks']
        for name in ('No references to other servers or clients', 'No merge conflict markers left in a tracked file',
                     'Every test file is run by a workflow', 'CI scope rules', 'A failing command of a run block fails its step'):
            i = next(n for n, line in enumerate(checks) if line.startswith('      - name: ' + name))
            self.assertFalse(checks[i + 1].startswith('        if:'), name)

    def steps(self):
        """(job, the area names of its `if:`, needs the whole job, what it runs) of every step of ci.yml"""
        out = []
        for job, lines in self.jobs.items():
            step = []
            for line in lines + ['      - end']:
                if line.startswith('      - ') and step:
                    text = '\n'.join(step)
                    cond = next((x for x in step if x.startswith('        if: ')), '')
                    found, classes = T.run_by([text])
                    found = {w for w in found if T.test_files([w])}
                    out.append((job, re.findall(r"CI_AREAS, ' (\w+) '", cond), 'env.CI_ALL' in cond, (found, classes)))
                    step = []
                if step or line.startswith('      - '):
                    step.append(line)
        return out

    def missed(self, pairs):
        """`changed file: test` of each (changed file, test) where a pull request with that one file runs no step with the test"""
        steps = [x for x in self.steps() if x[0] in C.JOBS]
        where = {}
        bad = []
        for changed, test in pairs:
            if test not in where:
                where[test] = [x[:3] for x in steps if T.is_run(test, *x[3])]
            s = run([changed])
            if where[test] and not any(s['jobs'][job] and (not whole_only or s['all'][job] or set(areas) & set(s['areas']))
                                       for job, areas, whole_only in where[test]):
                bad.append('%s: %s' % (changed, test))
        return bad

    def tracked(self):
        out = subprocess.run(['git', 'ls-files'], cwd=ROOT, stdout=subprocess.PIPE, text=True, check=True).stdout.split('\n')
        return [f for f in out if f and os.path.exists(os.path.join(ROOT, f))]

    def test_a_docs_file_runs_the_tests_that_open_it(self):
        # a document a test holds to the code passed as plain text on the pull request and went red on main (2026-12-24)
        files = self.tracked()
        docs = {f for f in files if f.startswith('docs/') and f.endswith('.md')}
        opens = re.compile(r"\b(open|read|readFile|read_text|file_get_contents|join|Path)\b|^\s*[A-Z_]+ = ")
        name = re.compile(r"""docs['"]?\s*[,/]\s*['"]?((?:[\w.-]+/)*[\w.-]+\.md)\b""")
        pairs = set()
        for test in T.test_files(files) + [f for f in files if re.match(r'tools/ci/check_\w+(?<!_test)\.py$', f)]:
            with open(os.path.join(ROOT, test), encoding='utf-8', errors='replace') as fh:
                for line in fh:
                    if line.lstrip().startswith(('#', '--', '//', '*')) or 'docs' not in line or not opens.search(line):
                        continue
                    pairs.update(('docs/' + d, test) for d in name.findall(line) if 'docs/' + d in docs)
        self.assertGreater(len(pairs), 5)
        self.assertEqual(self.missed(sorted(pairs)), [])

    def test_a_tool_and_its_test_run_the_test(self):
        # mapeditor/tools/group_by_look.py ran the checks jobs, its one test runs in art-sprites
        files = self.tracked()
        have = set(files)
        pairs = []
        for test in T.test_files(files):
            tool = re.sub(r'_test(\.\w+)$', r'\1', test)
            pairs += [(test, test)] + ([(tool, test)] if tool != test and tool in have else [])
        self.assertEqual(self.missed(pairs), [])

    def test_concurrency_and_timeouts_kept(self):
        self.assertIn('concurrency:\n  group: ci-${{ github.ref }}\n  cancel-in-progress: true', self.text)
        for j, lines in self.jobs.items():
            self.assertTrue(any(line.startswith('    timeout-minutes: ') for line in lines), j)


if __name__ == '__main__':
    unittest.main(verbosity=1)
