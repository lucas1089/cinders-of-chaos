#!/usr/bin/env python3
"""check_tests_run.py: what counts as run on made-up workflows, the two tables, and the real workflows read in full.
python3 -I tools/ci/check_tests_run_test.py"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_tests_run as C  # noqa: E402

failures = []


def check(name, cond):
    if not cond:
        failures.append(name)
        print('FAIL: ' + name)


def flow(run, extra=''):
    body = ''.join('          %s\n' % line for line in run.strip('\n').split('\n'))
    return 'on:\n  push:\n    paths:\n      - tools/p_test.py\njobs:\n  a:\n    steps:\n      - name: runs tools/n_test.py\n%s        run: |\n%s' % (extra, body)


def left(tests, *texts, via=None, excepted=None, files=None):
    return C.problems(tests, list(texts), (files or {}).__getitem__, via or {}, excepted or {})


def runs(path, run, extra=''):
    return left([path], flow(run, extra)) == []


# 1. what counts as run
check('a path', runs('server/tools/a_test.py', 'python3 -I server/tools/a_test.py'))
check('the second command of a line', runs('tools/a_test.py', 'python3 -I tools/b.py --check && python3 -I tools/a_test.py'))
check('after cd', runs('server/tests/a_test.lua', 'cd server\nluajit tests/a_test.lua'))
check('cd in a group', runs('server/tests/a_test.lua', '(cd server && luajit tests/a_test.lua)'))
check('a folder named by a step above', not runs('website/a_test.py', 'cd server\npython3 -I a_test.py'))
check('a glob of set --', runs('server/tests/a_test.lua', 'cd server\nset -- tests/*_test.lua\nprintf x "$@"'))
check('a glob stays in its folder', not runs('server/tests/deep/a_test.lua', 'cd server\nset -- tests/*_test.lua'))
check('a glob of a loop', runs('website/tests/a_test.php', 'for t in website/tests/*_test.php; do php "$t"; done'))
check('the words of a loop', runs('m/b_core_test.cpp', 'for t in a b; do\n  g++ "m/${t}_core_test.cpp" -o x\ndone'))
check('a word that is not in the loop', not runs('m/c_core_test.cpp', 'for t in a b; do\n  g++ "m/${t}_core_test.cpp" -o x\ndone'))
check('the part behind the colon', runs('m/b_test.cpp', 'for h in 01-x:a 02-y:b; do\n  n="${h#*:}"\n  g++ "m/${n}_test.cpp"\ndone'))
check('over a backslash', runs('t/a_test.cpp', 'g++ -I x \\\n  t/a_test.cpp -o y'))
check('a checkout in the folder chaos', runs('server/tools/a_test.py', 'SRC_TREE=x python3 -I chaos/server/tools/a_test.py'))
check('working-directory', runs('desktop/tools/a_test.py', 'python3 -I tools/a_test.py', '        working-directory: desktop\n'))
one = '    steps:\n      - name: one\n        run: python3 -I tools/a_test.py\n      - name: two\n        working-directory: unity\n        run: dotnet run\n'
check('a one-line run, the folder of the next step left alone', left(['tools/a_test.py'], one) == [])
java = 'app/src/test/java/com/x/PayTest.java'
check('a Java test by its class', runs(java, 'javac -d o %s\njava -cp o com.x.PayTest' % java))
check('a Java test only compiled', not runs(java, 'javac -d o ' + java))

# 2. what does not
check('nothing at all', left(['tools/a_test.py'], flow('echo hi')) == ['tools/a_test.py: no workflow runs it'])
check('a paths filter', not runs('tools/p_test.py', 'echo hi'))
check('a step name', not runs('tools/n_test.py', 'echo hi'))
check('a comment', not runs('tools/a_test.py', '# python3 -I tools/a_test.py\ntrue  # tools/a_test.py'))
check('only read', not runs('t/a_test.sh', 'shellcheck t/a_test.sh\nbash -n t/a_test.sh\ngrep -q x t/a_test.sh'))
check('its tool alone', not runs('tools/a_test.py', 'python3 -I tools/a.py --check'))
check('the same name in another folder', not runs('server/a_test.py', 'python3 -I client/a_test.py'))
check('files that are no tests', C.test_files(['a/b_test.json', 'a/test.py', 'a/latest_x.py', 'a/contest_a.py']) == [])
check('the kinds of names', len(C.test_files(['a_test.py', 'a_test.lua', 'a_test.php', 'a_test.js', 'a_test.sh', 'a_test.cpp',
                                              'test_a.py', 'ATest.java', 'ATests.cs'])) == 9)

# 3. the tables
via = {'t/b_test.lua': 't/start.sh'}
name = {'t/start.sh': 'lua t/b_test.lua\n'}
check('started by another file', left(['t/b_test.lua'], flow('bash t/start.sh'), via=via, files=name) == [])
check('its starter runs nowhere', 'no workflow runs t/start.sh' in ' '.join(left(['t/b_test.lua'], flow('true'), via=via, files=name)))
check('its starter names it no more', 'does not name it' in ' '.join(
    left(['t/b_test.lua'], flow('bash t/start.sh'), via=via, files={'t/start.sh': '# t/b_test.lua\n'})))
check('run by itself now', 'out of VIA' in ' '.join(left(['t/b_test.lua'], flow('lua t/b_test.lua\nbash t/start.sh'), via=via, files=name)))
check('excepted by a folder', left(['unity/x/ATests.cs'], flow('true'), excepted={'unity/**': 'why'}) == [])
check('excepted by its path', left(['t/a_test.py'], flow('true'), excepted={'t/a_test.py': 'why'}) == [])
check('an exception that is run now', 'out of EXCEPT' in ' '.join(left(['t/a_test.py'], flow('python3 t/a_test.py'), excepted={'t/a_test.py': 'why'})))
check('rows of files that are gone', len(left(['t/a_test.py'], flow('python3 t/a_test.py'), via={'t/z_test.py': 'x'}, excepted={'u/**': 'why'})) == 2)
check('every exception has a reason', all(len(why) > 20 for why in C.EXCEPT.values()))

for text, want in (('on:\n  push:\n    branches: [main]\njobs:\n', True), ('on:\n  # by hand\n  workflow_dispatch:\n    inputs:\n      x:\n        default: "1"\njobs:\n  push:\n', False),
                   ('on: [push, pull_request]\n', True), ('on: workflow_dispatch  # not on push\n', False), ('on:\n  schedule:\n    - cron: "1 2 * * *"\n', True)):
    check('starts by itself %s: %r' % (want, text), C.automatic(text) == want)

# 4. the real workflows: a test they run is not left alone, and the check would name each of them without its line
with open(os.path.join(C.ROOT, '.github', 'workflows', 'ci.yml'), encoding='utf-8') as f:
    ci = f.read()
for path, line in (('client/tools/sprites/big_bosses_test.py', 'client/tools/sprites/big_bosses_test.py'),
                   ('server/tools/testers_counted_patch_test.py', 'server/tools/testers_counted_patch_test.py'),
                   ('android/app/src/test/java/com/cindersofchaos/admin/CastMathTest.java', 'com.cindersofchaos.admin.CastMathTest'),
                   ('tools/mapstudio/tools/test_clean.py', 'run.py tools/test_clean.py')):
    check('ci.yml runs ' + path, left([path], ci) == [])
    without = '\n'.join(x for x in ci.split('\n') if not x.rstrip().endswith(line))
    check('without its line it is named: ' + path, left([path], without) == [path + ': no workflow runs it'])
r = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'check_tests_run.py')], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
check('the command says ok or names files, never a traceback', r.returncode in (0, 1) and 'check_tests_run: ' in r.stdout and 'Traceback' not in r.stdout)

if failures:
    print('check_tests_run_test: %d failed' % len(failures))
    sys.exit(1)
print('check_tests_run_test: ok')
