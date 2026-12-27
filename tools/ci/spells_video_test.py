#!/usr/bin/env python3
"""Tests of the spell showcase video (O692): tools/ci/spells_video.sh, .github/workflows/spells-video.yml, the UL_SPELL_SHOWCASE part of
tools/ci/unity_live_check.sh, the test-only client module test_spelltour and the combo bursts of the server.

  python3 -I tools/ci/spells_video_test.py

The script run (`SpellsVideoRun`) uses a fake client (a shell script that writes the module's log lines) and the real Xvfb and ffmpeg; it is
skipped when either is missing. On a CI runner (CI=true) nothing is skipped: a missing tool or module fails the test. No server, no client
build, no sprite.
"""
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import testskip  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as f:
        return f.read()


def read_path(path):
    with open(path, encoding='utf-8', errors='replace') as f:
        return f.read()


CLASSES = {'elementalist': 5, 'deadeye': 7, 'illusionist': 10}


class Static(unittest.TestCase):
    def test_workflow_is_manual_and_secret_free(self):
        wf = read('.github', 'workflows', 'spells-video.yml')
        self.assertRegex(wf, r'(?m)^on:\n  workflow_dispatch:')
        self.assertNotRegex(wf, r'(?m)^  (push|pull_request|schedule|workflow_run):')
        self.assertNotIn('secrets.', wf, 'no repository secret: the guard key is made in the run')
        self.assertIn('::add-mask::$key', wf)
        self.assertRegex(wf, r'(?m)^permissions:\n  contents: read')
        self.assertNotIn('git push', wf)
        self.assertNotIn('windows-assets\n          path: assets\n          push', wf)
        for line in wf.splitlines():
            m = re.match(r'^\s*- name: (.*)$', line)
            if m:
                self.assertNotIn(': ', m.group(1), 'a step name with ": " breaks the YAML: ' + m.group(1))
        up = wf[wf.index('actions/upload-artifact'):]
        paths = re.findall(r'\$\{\{ runner\.temp \}\}/spells-video/(\S+)', up)
        self.assertEqual(sorted(paths), ['*.mp4', 'client-log-*.txt', 'films-report.txt', 'spells-report.txt'], 'only the mp4s, the reports and the client logs are uploaded')
        self.assertIn("|| 'spells-video' }}", up)
        self.assertIn("UL_SPELL_SHOWCASE: ${{ inputs.mode != 'teaser' && '1' || '0' }}", wf)
        self.assertIn('tools/ci/spells_video.sh', wf)
        self.assertIn('test -f game/modules/test_spelltour/spelltour.lua', wf)
        for c in CLASSES:
            self.assertIn('spell-%s.env' % c, wf)
        try:
            import yaml
        except ImportError:
            self.skipTest(testskip.skip('PyYAML', 'the workflow inputs'))
        d = yaml.safe_load(wf)
        self.assertEqual(list(d[True]), ['workflow_dispatch'])
        inputs = d[True]['workflow_dispatch']['inputs']
        self.assertEqual(inputs['seconds']['default'], '900')

    def test_script_limits(self):
        sh = read('tools', 'ci', 'spells_video.sh')
        self.assertIn('SV_SECONDS:-900', sh)
        self.assertIn('-gt 1800', sh)
        self.assertIn('-pix_fmt yuv420p', sh)
        self.assertIn('-c:v libx264', sh)
        self.assertIn('-crf 20', sh)
        self.assertIn('-movflags +faststart', sh)
        self.assertIn('-video_size "${W}x${H}"', sh)
        self.assertIn('SV_WIDTH:-1280', sh)
        self.assertIn('SV_HEIGHT:-720', sh)

    def test_module_is_armed_by_its_variable_only(self):
        glue = read('client', 'overlay', 'modules', 'test_spelltour', 'spelltour.lua')
        logic = read('client', 'overlay', 'modules', 'test_spelltour', 'spelltourlogic.lua')
        self.assertIn("L.ENV_ON = 'CHAOS_SPELLTOUR'", logic)
        self.assertIn("get(L.ENV_ON) ~= '1'", logic)
        self.assertRegex(glue, r"if not cfg then\n\s+if err ~= 'off'")
        for word in ('addTab', 'g_ui.loadUI', 'bindKeyPress', 'registerTopBar', 'ChaosTopbar'):
            self.assertNotIn(word, glue, 'the test module must not add a window, hotkey or hub card')
        for l in glue.splitlines():
            if 'log(' in l:
                self.assertNotIn('password', l.lower(), 'the password is never logged: ' + l.strip())
        otmod = read('client', 'overlay', 'modules', 'test_spelltour', 'test_spelltour.otmod')
        self.assertIn('autoload: true', otmod)
        self.assertIn('@onLoad: ChaosSpellTour.init()', otmod)

    def test_opcode_is_the_servers(self):
        logic = read('client', 'overlay', 'modules', 'test_spelltour', 'spelltourlogic.lua')
        self.assertIn('L.OPCODE = 168', logic)
        consts = read('server', 'data', 'scripts', 'chaos', 'chaos_constants.lua')
        self.assertRegex(consts, r'spellRanks\s*=\s*168')

    def test_live_check_switch(self):
        sh = read('tools', 'ci', 'unity_live_check.sh')
        self.assertIn('UL_SPELL_SHOWCASE', sh)
        inst = re.search(r"install_spell_showcase\(\) \{.*?^\}", sh, re.S | re.M).group(0)
        self.assertIn('$SERVER/data/scripts/chaos/spell_ranks_config.lua', inst, 'the switch is turned in the run copy only')
        self.assertNotIn('$REPO/server/data', inst, 'the repository file is never the one edited')
        self.assertIn('zz_spell_showcase.lua', inst)
        self.assertIn('zz_spell_showcase_core.lua', inst)
        # the showcase is installed after the helper and before the server starts (set_xp_rate and install_switches may sit between)
        self.assertRegex(sh, r'install_tester_helper\ninstall_loadtest_scripts\ninstall_spell_showcase\ninstall_film_stage\n(install_walk_stage\n)?(set_xp_rate\n)?(install_switches\n)?start_tfs')
        chars = re.search(r"new_showcase\(\) \{.*?^\}", sh, re.S | re.M).group(0)
        self.assertIn("'$PN', 6,", chars, 'a showcase character is a group 6 staff character')
        self.assertIn('VALUES (\'$PA\', SHA1(\'$PP\'), 6', chars)
        self.assertNotIn('7102900', chars, 'a showcase character is not a tester')
        self.assertIn('Showcase $title', chars)
        setup = re.search(r"setup_spell_showcase\(\) \{.*?^\}", sh, re.S | re.M).group(0)
        got = dict((c, int(v)) for c, v in re.findall(r'"(\w+) (\d+) \d+"', setup))
        self.assertEqual(got, CLASSES)
        envf = re.search(r"showcase_env\(\) \{.*?^\}", sh, re.S | re.M).group(0)
        self.assertIn('CHAOS_SPELLTOUR_CLASS', envf)
        self.assertIn('CHAOS_SPELLTOUR_MODE', envf)
        self.assertIn('umask 077', envf)
        self.assertIn('chmod 600', envf)
        self.assertNotIn('git ', setup)
        # the vocation ids are the server's
        xml = read('server', 'data', 'XML', 'chaos_vocations.xml')
        for name, vid in (('Elementalist', 5), ('Deadeye', 7), ('Illusionist', 10)):
            self.assertRegex(xml, r'<vocation id="%d" clientid="\d+" name="%s"' % (vid, name))
        # the ranks switch of the repository is on since O709; the install step accepts a copy with either value
        cfg = read('server', 'data', 'scripts', 'chaos', 'spell_ranks_config.lua')
        self.assertRegex(cfg, r'(?m)^\tenabled = true,')
        self.assertIn('^\tenabled = false,', inst)
        self.assertIn('enabled = \\(false\\|true\\),', inst)

    def test_new_stage_removes_native_spawns_before_start(self):
        sh = read('tools', 'ci', 'unity_live_check.sh')
        inst = re.search(r"install_spell_showcase\(\) \{.*?^\}", sh, re.S | re.M).group(0)
        new = inst.split('UL_SPELL_SHOWCASE_MODE:-forms}" = new ]; then')[1].split('  fi')[0]
        self.assertIn('showcase_stage.py" "$SERVER/data/world" "$SHOWCASE_AT"', new)
        isolate = runpy.run_path(os.path.join(ROOT, 'tools', 'ci', 'showcase_stage.py'))['isolate']
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, 'map-spawn.xml')
            path.write_text('<spawns><spawn centerx="32369" centery="32214" centerz="8">'
                            '<monster name="Rat" x="-7" y="0" spawntime="20"/>'
                            '<monster name="Rat" x="0" y="3" spawntime="60"/>'
                            '<npc name="Guide"/></spawn>'
                            '<spawn centerx="32409" centery="32214" centerz="8">'
                            '<monster name="Rat" x="-35" y="0"/><monster name="Far"/></spawn>'
                            '<spawn centerx="32369" centery="32214" centerz="9">'
                            '<monster name="Below"/></spawn></spawns>')
            self.assertEqual(isolate(path.parent, '32369,32214,8'), 4)
            tree = ET.parse(path)
            self.assertEqual(len(tree.findall('spawn')), 2)
            self.assertEqual([m.get('name') for m in tree.findall('spawn/*')], ['Guide', 'Far'])
            with self.assertRaises(ValueError):
                isolate(path.parent, '32369,32214,8')

    def test_new_render_and_recording_boundary(self):
        workflow = read('.github', 'workflows', 'spells-video.yml')
        self.assertIn('if [ "$SV_MODE" = new ]; then\n            (cd game && git apply ../chaos/tools/ci/showcase_render.patch)', workflow)
        patch = read('tools', 'ci', 'showcase_render.patch')
        self.assertLess(patch.index('onSpellFilmFrame'), patch.index('map->drawSelf'))
        self.assertIn('caption->drawSelf', patch)
        self.assertNotIn('drawChildren', patch)
        sh = read('tools', 'ci', 'spells_video.sh').split('# the tour ends the film:')[1]
        self.assertLess(sh.index('wait "$FFPID"'), sh.index('still running after the tour'))
        self.assertIn("grep -q 'spelltour: invalid frame'", sh)
        self.assertIn("! grep -q 'spelltour: frame guard active'", sh)

    def test_beastmaster_staff_cooldowns(self):
        sh = read('tools', 'ci', 'unity_live_check.sh')
        inst = re.search(r"install_spell_showcase\(\) \{.*?^\}", sh, re.S | re.M).group(0)
        self.assertIn('showcase_cooldowns.py" "$SERVER/data/XML/groups.xml"', inst)
        enable = runpy.run_path(os.path.join(ROOT, 'tools', 'ci', 'showcase_cooldowns.py'))['enable']
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, 'groups.xml')
            with open(path, 'w') as f:
                f.write('<groups><group id="5"><flags><flag hasnoexhaustion="1"/></flags></group>'
                        '<group id="6" access="1"><flags><flag hasnoexhaustion="1"/>'
                        '<flag ignorespellcheck="1"/></flags></group></groups>')
            enable(path)
            enable(path)
            tree = ET.parse(path)
            other, staff = tree.getroot()
            self.assertEqual(other[0][0].get('hasnoexhaustion'), '1')
            self.assertEqual(staff.get('access'), '1')
            self.assertEqual(staff[0][0].get('hasnoexhaustion'), '0')
            self.assertEqual(staff[0][1].get('ignorespellcheck'), '1')
            staff.set('flags', str(1 << 12))
            tree.write(path)
            with self.assertRaises(ValueError):
                enable(path)

    def test_wolf_packets_match_server(self):
        # Check the Lua replay against both the server catalog and the live tester's wire decoder.
        scan = runpy.run_path(os.path.join(ROOT, 'server', 'tools', 'tester_core.py'))['scan_cooldowns']
        xml = ET.fromstring("<spells>" + read('server', 'data', 'spells', 'chaos', 'spells_chaos.xml') + "</spells>")
        lua = read('client', 'overlay', 'modules', 'test_spelltour', 'spelltour_test.lua')
        packets = dict(re.findall(r"\['([^']+)'\] = \{(164,[\d,]+)\}", lua))
        for sid in (248, *range(301, 310)):
            spell = xml.find(".//instant[@spellid='%d']" % sid)
            packet = bytes(map(int, packets[spell.get('words')].split(',')))
            self.assertEqual(scan(packet, first=248), [(sid, int(spell.get('cooldown')))])

    def test_beastmaster_finished_casts(self):
        verify = runpy.run_path(os.path.join(ROOT, 'tools', 'ci', 'check_beast_film.py'))['verify']
        rows = [(248, 2, 0, 0, 0, 0)]
        for sid in range(301, 310):
            if sid in (306, 307, 308):
                rows += [(sid, 2, 0, 0, 0, 0)] * 2
            else:
                for pick in (0, 1, 2, 2):
                    rows.append((sid, 2, 20, pick, 0, 0))
                if sid in (301, 303, 309):
                    rows[-1] = (sid, 2, 20, 2, 1, 1)
        client = ''.join(f'spelltour: cast {r[0]} test\nspelltour: confirmed {r[0]} cooldown 9000\n' for r in rows)
        server = ''.join('[showcase cast] %d %d %d %d %d %d\n' % r for r in rows)
        self.assertEqual(verify(client, server), rows)
        for bad in (server.replace('301 2 20', '301 0 20'), server.replace('2 1 1', '2 1 0'),
                    server.rsplit('[showcase cast]', 1)[0], server + server):
            with self.assertRaises(ValueError):
                verify(client, bad)
        with self.assertRaises(ValueError):
            verify(client.replace('confirmed 307', 'confirmed 306'), server)

    def test_new_spells_film(self):
        # O982: mode new films the new spells of each class; the vocation ids are the server's, the keys those of the client module
        sh = read('tools', 'ci', 'unity_live_check.sh')
        table = re.search(r'NEW_SHOWCASE_VOCATIONS="([^"]*)"', sh).group(1)
        got = dict((c, int(v)) for c, v in re.findall(r'(\w+):(\d+)', table))
        self.assertEqual(len(got), 21)
        xml = ''.join(read('server', 'data', 'XML', f) for f in os.listdir(os.path.join(ROOT, 'server', 'data', 'XML'))
                      if f.startswith('chaos_vocations') and f.endswith('.xml'))
        names = dict((name.replace(' ', '').lower(), int(vid)) for vid, name in re.findall(r'<vocation id="(\d+)" clientid="\d+" name="([^"]+)"', xml))
        for c, v in got.items():
            self.assertEqual(names.get(c), v, 'vocation of ' + c)
        logic = read('client', 'overlay', 'modules', 'test_spelltour', 'spelltourlogic.lua')
        order = re.search(r'L\.NEW_CLASS_ORDER = \{(.*?)\}', logic, re.S).group(1)
        self.assertEqual(sorted(re.findall(r"'(\w+)'", order)), sorted(got))
        setup = re.search(r"setup_spell_showcase\(\) \{.*?^\}", sh, re.S | re.M).group(0)
        self.assertIn('UL_WIDE_SPELL_IDS:-0}" = 1 ] || die', setup, 'the new spells need the wide ids on the run server')
        self.assertIn('spell-new-$class.env', setup)
        wf = read('.github', 'workflows', 'spells-video.yml')
        self.assertIn("UL_WIDE_SPELL_IDS: ${{ inputs.mode == 'new' && '1' || '0' }}", wf)
        self.assertIn('spell-new-$c.env', wf)
        self.assertIn('-gt 8', wf, 'at most 8 classes a run: the job has 240 minutes')
        for c in got:
            self.assertIn(' %s ' % c, wf)

    def test_classes_of_the_module_match(self):
        logic = read('client', 'overlay', 'modules', 'test_spelltour', 'spelltourlogic.lua')
        got = dict((c, int(v)) for c, v in re.findall(r'(\w+) = \{\n    vocation = (\d+),', logic))
        self.assertEqual(got, CLASSES)

    def test_all_new_scenes_have_a_single_target_in_range(self):
        helper = read('server', 'tools', 'spell_showcase.lua')
        self.assertIn('if C.NEW then', helper)
        self.assertIn('UL_SPELL_SHOWCASE_MODE', read('server', 'tools', 'spell_showcase_core.lua'))
        distances = {int(i): int(d) for i, d in re.findall(r'\[(\d+)\]=(\d+)', helper)}
        data = read('client', 'overlay', 'modules', 'game_chaosspells', 'spelldata.lua')
        rows = re.findall(r'id = (\d+), name = "([^"]+)".*?needTarget = (\w+), range = (\d+)', data)
        audit = read('docs', 'SPELL_VIDEO_AUDIT.md')
        seen = set()
        for raw, name, targeted, limit in rows:
            i = int(raw)
            if not 256 <= i <= 444:
                continue
            seen.add(i)
            d = distances.get(i, 2)
            self.assertTrue(1 <= d <= (int(limit) if targeted == 'true' else 3), name)
            self.assertRegex(audit, rf'(?m)^\| {i} \| {re.escape(name)} \| [^|]+ \| {d} \|')
        self.assertEqual(seen, set(range(256, 445)))
        for i in (260, 267, 269, 274, 277, 278, 358, 419, 440):
            self.assertEqual(distances[i], 1)

    @unittest.skipUnless(testskip.which('awk'), 'needs awk')
    def test_templar_stage_matches_client_casts(self):
        sh = read('tools', 'ci', 'spells_video.sh')
        program = sh.split('if ! awk -v key=')[1].split("'")[1]
        with tempfile.TemporaryDirectory() as tmp:
            server, client = (os.path.join(tmp, name) for name in ('server', 'client'))
            with open(client, 'w') as f:
                f.write('info spelltour: cast 421 Dawn Seal\ninfo spelltour: cast 422 Ember Dawn Judgment\n')
            for ids, expected in [([], 1), ([421], 1), ([422, 421], 1), ([421, 422], 0), ([421, 422, 423], 1), ([421, 422, None], 1)]:
                with open(server, 'w') as f:
                    for spell in ids:
                        if spell is None:
                            f.write('[showcase stage error] templar blocked\n')
                        else:
                            f.write('[showcase stage] templar %d\n[showcase finished] templar %d\n' % (spell, spell))
                    f.write('[showcase stage] warrior 256\n[showcase finished] warrior 256\n')
                self.assertEqual(subprocess.call(['awk', '-v', 'key=templar', program, server, client]), expected, ids)

    def test_showcase_helper_is_test_only(self):
        inst = read('server', 'tools', 'install_all.py')
        self.assertNotIn('spell_showcase', inst, 'the pack helper is never an install step')
        for f in ('spell_showcase.lua', 'spell_showcase_core.lua'):
            self.assertTrue(os.path.isfile(os.path.join(ROOT, 'server', 'tools', f)))
            self.assertFalse(os.path.exists(os.path.join(ROOT, 'server', 'data', 'scripts', 'chaos', f)))
        lua = read('server', 'tools', 'spell_showcase.lua')
        pack, stage = lua.split('local function stage(player, id)')
        for word in ('setMaxHealth', 'addHealth', 'setHealth', 'setTarget'):
            self.assertNotIn(word, pack, 'the ordinary pack changes no health and no target')
        self.assertNotIn('player:setHealth', stage)
        self.assertIn('rat:setMaxHealth(5000000)', stage)


FAKE_CLIENT = """#!/usr/bin/env bash
# a client that writes the log lines of test_spelltour, no window
echo "env: account $CHAOS_LIVE_ACCOUNT password $CHAOS_LIVE_PASSWORD class $CHAOS_SPELLTOUR_CLASS seconds $CHAOS_SPELLTOUR_SECONDS key $CHAOS_CLIENT_KEY"
if [ "${FAKE_NO_READY:-0}" = 1 ]; then exec sleep 600; fi
if [ -n "${FAKE_LEAVE_ONCE:-}" ] && [ ! -e "$FAKE_LEAVE_ONCE" ]; then : > "$FAKE_LEAVE_ONCE"; echo "[info] spelltour: fail in the game, then out again within 6 s"; exit 0; fi
if [ "${FAKE_BROKEN_CLASS:-}" = "$CHAOS_SPELLTOUR_CLASS" ]; then echo "[info] spelltour: fail in the game, then out again within 6 s"; exit 0; fi
echo "[info] spelltour: armed: account $CHAOS_LIVE_ACCOUNT, class $CHAOS_SPELLTOUR_CLASS, at most $CHAOS_SPELLTOUR_SECONDS s of film"
sleep 1
echo "[info] spelltour: class $CHAOS_SPELLTOUR_CLASS: 3 actions, 5 s long; Form kinds: AFTERMATH DELAY; combos: steam_burst"
echo "[info] spelltour: ready"
sleep 1
echo "[info] spelltour: phase forms"
echo "[info] spelltour: caption Falling Pyre, no Form"
echo "[info] spelltour: cast 204 Falling Pyre"
sleep 2
echo "[info] spelltour: caption Combo Steam Burst: Rime Bloom, then Witchfire Bolt"
echo "[info] spelltour: cast 200 Rime Bloom (combo steam_burst part 1)"
echo "[info] spelltour: no monster to target for Witchfire Bolt"
sleep 2
echo "[info] spelltour: done ok script played"
"""


@unittest.skipUnless(testskip.which('Xvfb') and testskip.which('ffmpeg') and testskip.which('ffprobe'), 'needs Xvfb, ffmpeg and ffprobe')
class SpellsVideoRun(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix='spellsvideo_')
        self.addCleanup(shutil.rmtree, self.d, True)
        self.game = os.path.join(self.d, 'game')
        os.makedirs(self.game)
        client = os.path.join(self.game, 'chaos-client')
        with open(client, 'w') as f:
            f.write(FAKE_CLIENT)
        os.chmod(client, 0o755)
        self.key = 'cd' * 32
        self.envs = []
        self.secrets = [self.key]
        for i, c in enumerate(('elementalist', 'deadeye')):
            path = os.path.join(self.d, 'spell-%s.env' % c)
            account, phrase = 'lcw%d0abc12' % (i + 1), 'Pw0rdSecret%d9' % i  # fake test value of a temp file
            self.secrets += [account, phrase]
            with open(path, 'w') as f:
                f.write("export CHAOS_LIVE_HOST=127.0.0.1\nexport CHAOS_LIVE_ACCOUNT=%s\nexport CHAOS_LIVE_PASSWORD=%s\n"
                        "export CHAOS_LIVE_CHARACTER='Showcase %s'\nexport CHAOS_SPELLTOUR_CLASS=%s\nexport CHAOS_CLIENT_KEY=%s\n"
                        % (account, phrase, c.title(), c, self.key))
            self.envs.append(path)
        self.out = os.path.join(self.d, 'out')

    def run_script(self, extra=None, envs=None, timeout=180):
        env = dict(os.environ, SV_DISPLAY='95', SV_WIDTH='320', SV_HEIGHT='240', SV_SECONDS='30', SV_READY_WAIT='60')
        env.update(extra or {})
        return subprocess.run(['bash', os.path.join(ROOT, 'tools', 'ci', 'spells_video.sh'), self.game, self.out] + (envs or self.envs),
                              capture_output=True, text=True, env=env, timeout=timeout)

    def test_a_class_is_filmed_and_reported(self):
        p = self.run_script()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(sorted(os.listdir(self.out)), ['client-log-deadeye.txt', 'client-log-elementalist.txt', 'deadeye.mp4', 'elementalist.mp4', 'spells-report.txt'],
                         'nothing but the mp4s, the report and the logs is left')
        for c in ('elementalist', 'deadeye'):
            video = os.path.join(self.out, c + '.mp4')
            probe = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=codec_name,pix_fmt,width,height',
                                    '-of', 'csv=p=0', video], capture_output=True, text=True).stdout.strip()
            self.assertEqual(sorted(probe.split(',')), sorted(['h264', 'yuv420p', '320', '240']))
            dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', video], capture_output=True, text=True).stdout)
            self.assertGreater(dur, 3.0)
            self.assertLess(dur, 40.0, 'the recording stops with the tour, not at the time limit')
        report = read_path(os.path.join(self.out, 'spells-report.txt'))
        self.assertIn('elementalist:', report)
        self.assertIn('deadeye:', report)
        self.assertIn('Falling Pyre, no Form', report)
        self.assertIn('Combo Steam Burst: Rime Bloom, then Witchfire Bolt', report)
        self.assertIn('casts: 2', report)
        self.assertIn('warning:', report)
        clog = read_path(os.path.join(self.out, 'client-log-elementalist.txt'))
        self.assertIn('spelltour: done ok script played', clog)
        self.assertIn('class elementalist seconds 30', clog)
        for secret in self.secrets:
            for name, text in (('client log', clog), ('other log', read_path(os.path.join(self.out, 'client-log-deadeye.txt'))), ('report', report),
                               ('stdout', p.stdout), ('stderr', p.stderr)):
                self.assertNotIn(secret, text, '%s shows %s' % (name, secret[:4]))

    def test_a_client_that_never_gets_ready_fails(self):
        p = self.run_script(extra={'FAKE_NO_READY': '1', 'SV_READY_WAIT': '30'}, envs=self.envs[:1])
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn('no ready line', p.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.out, 'elementalist.mp4')))
        self.assertIn('FAILED', read_path(os.path.join(self.out, 'spells-report.txt')))

    def test_a_client_that_leaves_once_gets_one_more_try(self):
        flag = os.path.join(self.d, 'left-once')
        p = self.run_script(extra={'FAKE_LEAVE_ONCE': flag}, envs=self.envs[:1])
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn('one more try', p.stdout)
        self.assertTrue(os.path.isfile(os.path.join(self.out, 'elementalist.mp4')))
        self.assertIn('out again', read_path(os.path.join(self.out, 'client-log-elementalist-try1.txt')))

    def test_a_broken_class_does_not_stop_the_others(self):
        p = self.run_script(extra={'FAKE_BROKEN_CLASS': 'elementalist'})
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.out, 'elementalist.mp4')))
        self.assertTrue(os.path.isfile(os.path.join(self.out, 'deadeye.mp4')), 'the next class is still filmed')
        report = read_path(os.path.join(self.out, 'spells-report.txt'))
        self.assertIn('FAILED: elementalist: no ready line', report)
        self.assertIn('deadeye:', report)

    def test_refused_limits(self):
        for key, value in (('SV_SECONDS', '1801'), ('SV_SECONDS', '29'), ('SV_SECONDS', 'x'), ('SV_READY_WAIT', '5'), ('SV_WIDTH', '321')):
            p = self.run_script(extra={key: value}, envs=self.envs[:1])
            self.assertEqual(p.returncode, 2, '%s=%s: %s' % (key, value, p.stderr))
        p = self.run_script(envs=[os.path.join(self.d, 'nope.env')])
        self.assertEqual(p.returncode, 2)


if __name__ == '__main__':
    unittest.main(verbosity=1)
