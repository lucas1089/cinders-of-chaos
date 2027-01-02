#!/usr/bin/env python3
"""Every test file of the repository is run by a workflow (six passing ones were in none, 2026-12-24) that starts by itself:
on a push, a pull request or a schedule.

A test file is named *_test.py, .lua, .php, .js, .sh or .cpp, test_*.py, .lua, .js or .sh, *Test.java or *Tests.cs. It counts as
run when a `run:` block of a file in .github/workflows names it in a command: by its path, by a glob (`tests/*_test.lua` after
`cd server`) or through the words of a `for` loop; a Java test by its class on a `java` line. A comment, a step name, a `paths:`
filter and a command that only reads the file (shellcheck, grep, bash -n) do not count.

What no block names stands in one of two tables, each row with its reason: VIA (another file starts it, and a workflow runs that
file) or EXCEPT. A row that is not needed any more fails too.

  python3 -I tools/ci/check_tests_run.py          exit 1 and the files no workflow runs. A new file not yet committed counts too.
"""
import fnmatch
import os
import posixpath
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
from check_workflow_steps import run_blocks  # noqa: E402

TEST_RE = re.compile(r'(?:.*_test\.(?:py|lua|php|js|sh|cpp)|test_.*\.(?:py|lua|js|sh)|.*Test\.java|.*Tests?\.cs)\Z')
ONE_LINE_RE = re.compile(r'^\s*(?:- )?run:\s*(?![|>][-+]?\s*$)(\S.*)$')
WORKDIR_RE = re.compile(r'^\s*working-directory:\s*(\S+)\s*$')
FOR_RE = re.compile(r'^\s*for (\w+) in (.*?);?\s*(?:;\s*do\b.*)?$')
TAIL_RE = re.compile(r'^\s*(\w+)="?\$\{(\w+)#\*:\}"?$')      # n="${h#*:}": the part behind the colon of each word
WORD_RE = re.compile(r'''[^\s"'();|&<>=]+''')
READERS = {'shellcheck', 'grep', 'ls', 'cat', 'git', 'cp', 'mv', 'rm', 'echo', 'printf', 'javac', 'chmod', 'sha256sum', 'head', 'tail', 'wc'}

# test -> the file that starts it. The checker holds both halves: a workflow runs the starter, and the starter names the test
VIA = {
    'tools/ci/ui_tour_login_test.lua': 'tools/ci/ui_tour_test.sh',
    'tools/forge/editor_core_test.js': 'tools/forge/editor_test.py',
    'tools/forge/monlab_test.js': 'tools/forge/forge_test.py',
    'tools/forge/model3d_test.js': 'tools/forge/forge_test.py',
    'tools/forge/cutscene_test.js': 'tools/forge/cutscene_test.py',
    'server/tools/chaoslogintail_test.cpp': 'server/tools/login_tail_patch_test.py',
    'server/tools/chaostxn_test.cpp': 'server/tools/lost_transaction_patch_test.py',
    'server/tools/private_creatures_world_test.cpp': 'server/tools/private_creatures_patch_test.py',
}
# glob -> why no workflow runs it
EXCEPT = {
    'unity/**': 'the Unity client is out of CI (owner 2026-12-02, paused 2026-12-09); its own manual workflow runs some of them',
    'client/android/**': 'the Android game client is out of CI (owner 2026-12-02, paused 2026-12-09)',
    'client/tools/make_unity_manifest_test.py': 'the Unity client is out of CI; unity-prototype.yml, started by hand, runs it',
    'tools/ci/check_unity_opcodes_test.py': 'the Unity client is out of CI; unity-prototype.yml, started by hand, runs it',
    'client/tools/art_studio/magictools/test_kit.py': 'needs the npm packages of its package-lock.json, installed by hand only',
}


def test_files(paths):
    return sorted(p for p in paths if TEST_RE.match(posixpath.basename(p)))


def glob_match(path, glob):
    """`**` at the end: anything below; `*`: inside one folder name"""
    if glob.endswith('/**'):
        return path.startswith(glob[:-2])
    a, b = path.split('/'), glob.split('/')
    return len(a) == len(b) and all(fnmatch.fnmatchcase(x, y) for x, y in zip(a, b))


def no_comment(line):
    """the line up to a `#` that starts a comment (at the start or behind a space, outside quotes)"""
    quote = None
    for i, c in enumerate(line):
        if quote:
            if c == quote:
                quote = None
        elif c in '\'"':
            quote = c
        elif c == '#' and (i == 0 or line[i - 1] in ' \t;'):
            return line[:i]
    return line


def joined(body):
    """the lines of a block without comments, a trailing backslash joined with the next line"""
    out, part = [], ''
    for line in body:
        line = part + no_comment(line)
        if line.rstrip().endswith('\\'):
            part = line.rstrip()[:-1] + ' '
            continue
        out.append(line)
        part = ''
    return out + ([part] if part else [])


def expand(word, names):
    """the word once for each value of the loop variables it holds"""
    m = re.search(r'\$\{(\w+)\}|\$(\w+)', word)
    if not m or (m.group(1) or m.group(2)) not in names:
        return [word]
    return [w for v in names[m.group(1) or m.group(2)] for w in expand(word[:m.start()] + v + word[m.end():], names)]


def commands(line):
    """the simple commands of a line, without the ones that only read a file"""
    for part in re.split(r'&&|\|\||[;|]|\$\(|\(', line):
        words = part.split()
        while words and re.match(r'^(?:\w+=\S*|sudo|time|timeout|do|then|if|else|!|\{|set|--|[0-9.]+)$', words[0]):
            if words[0] == 'set':
                break
            words = words[1:]
        if not words or words[0] in READERS or words[:2] == ['bash', '-n']:
            continue
        yield ' '.join(words)


def named(body, workdir=''):
    """(paths and globs, Java class names) the commands of a run block name, a path once for each folder the block goes into"""
    dirs, names, found, classes = [workdir], {}, set(), set()
    for line in joined(body):
        dirs += [posixpath.normpath(posixpath.join(dirs[0], d)) for d in re.findall(r'\bcd "?([\w./-]+)"?', line)]
        m = FOR_RE.match(line)
        if m:
            names[m.group(1)] = m.group(2).split()
        m = TAIL_RE.match(line)
        if m and m.group(2) in names:
            names[m.group(1)] = [w.split(':', 1)[-1] for w in names[m.group(2)]]
        for cmd in commands(line):
            if cmd.startswith('java '):
                classes.update(re.findall(r'\b(?:[a-z]\w*\.)+(\w+Test)\b', cmd))
            for word in WORD_RE.findall(cmd):
                for w in expand(word, names):
                    if '/' in w or 'test' in w.lower():
                        found.update(posixpath.normpath(posixpath.join(d, w)) for d in dirs)
    return found, classes


def run_by(texts):
    """what the workflows (their texts) run: (paths and globs, Java class names)"""
    found, classes = set(), set()
    for text in texts:
        lines = text.split('\n')
        blocks = list(run_blocks(text)) + [(i + 1, [m.group(1)]) for i, m in ((i, ONE_LINE_RE.match(line)) for i, line in enumerate(lines)) if m]
        for start, body in blocks:
            # `working-directory:` stands beside `run:`, in the lines of the same step
            top = start - 1
            while top > 0 and not re.match(r'^\s*- ', lines[top]):
                top -= 1
            end = start - 1 + len(body)
            while end < len(lines) and not re.match(r'^\s*- |^  \S', lines[end]):
                end += 1
            wd = next((m.group(1) for m in map(WORKDIR_RE.match, lines[top:end]) if m), '')
            f, c = named(body, wd)
            found |= f
            classes |= c
    # a job that checks the repository out into a folder names its files as chaos/...
    return found | {w[6:] for w in found if w.startswith('chaos/')}, classes


def automatic(text):
    """the workflow starts by itself: on a push, a pull request or a schedule"""
    m = re.search(r'^["\']?on["\']?:(.*(?:\n(?:[ \t].*|#.*)?(?=\n|\Z))*)', text, re.M)
    return bool(m and re.search(r'^\s*(?:- )?(?:push|pull_request|schedule)\b|[\[ ,](?:push|pull_request)[\], ]?', re.sub(r'#.*', '', m.group(1)), re.M))


def is_run(path, found, classes):
    if path.endswith('.java'):
        return posixpath.basename(path)[:-5] in classes
    return path in found or any('*' in w and glob_match(path, w) for w in found if TEST_RE.match(posixpath.basename(w)))


def problems(paths, texts, read, via=None, excepted=None):
    """the lines to print; `read` gives the text of a repository file"""
    via = VIA if via is None else via
    excepted = EXCEPT if excepted is None else excepted
    tests = test_files(paths)
    found, classes = run_by(texts)
    out = []
    for t in tests:
        why = [g for g in excepted if glob_match(t, g)]
        if is_run(t, found, classes):
            if t in via:
                out.append('%s: a workflow runs it by itself now, take its row out of VIA' % t)
            if t in excepted:
                out.append('%s: a workflow runs it now, take its row out of EXCEPT' % t)
        elif t in via:
            starter = via[t]
            if not any(is_run(starter, *run_by([x])) for x in texts):
                out.append('%s: no workflow runs %s, which starts it (VIA)' % (t, starter))
            elif not any(posixpath.basename(t) in no_comment(line) for line in read(starter).split('\n')):
                out.append('%s: %s does not name it any more (VIA)' % (t, starter))
        elif not why:
            out.append('%s: no workflow runs it' % t)
    out += ['%s: no such test, take its row out of VIA' % t for t in via if t not in tests]
    out += ['%s: no such test, take its row out of EXCEPT' % g for g in excepted if not any(glob_match(t, g) for t in tests)]
    return out


def main():
    def read(path):
        with open(os.path.join(ROOT, path), encoding='utf-8') as f:
            return f.read()
    listed = subprocess.run(['git', 'ls-files', '-co', '--exclude-standard'], cwd=ROOT, stdout=subprocess.PIPE, text=True, check=True).stdout
    paths = [p for p in listed.split('\n') if p and os.path.exists(os.path.join(ROOT, p))]
    flows = [p for p in paths if re.match(r'\.github/workflows/[^/]+\.ya?ml\Z', p)]
    tests = test_files(paths)
    if not flows or not tests:
        print('check_tests_run: %d workflows and %d test files found, nothing checked' % (len(flows), len(tests)))
        return 1
    # a workflow started by hand only (workflow_dispatch) guards nothing
    bad = problems(paths, [t for t in map(read, flows) if automatic(t)], read)
    for line in bad:
        print('FAIL ' + line)
    if bad:
        print('check_tests_run: %d of %d. Add the test to the job of ci.yml where its neighbours run, or give it a row with a reason'
              % (len(bad), len(tests)))
        return 1
    print('check_tests_run: ok, %d test files, %d workflows' % (len(tests), len(flows)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
