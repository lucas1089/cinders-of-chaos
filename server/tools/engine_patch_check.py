"""Shared parts of the engine patch tests 0111-0115 (server/tools/*_patch_test.py): read a patch, apply it on its own
context, cut functions out of the engine source and run them in a small C++ program. Standard library only."""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.append(os.path.join(ROOT, 'tools', 'ci'))
import testskip  # noqa: E402

PATCHES = os.path.join(ROOT, 'server', 'src-patches')


class Test:
    """The checks of one patch. Every method adds to `fails`; done() prints the verdict and gives the exit code."""

    def __init__(self, patch, tree):
        self.fails, self.name = [], os.path.basename(sys.argv[0])[:-3]
        self.path = os.path.join(PATCHES, patch)
        with open(self.path, encoding='utf-8', newline='') as f:
            self.text = f.read()
        self.check('\r' not in self.text, 'LF line endings')
        same = [f for f in os.listdir(PATCHES) if f.startswith(patch[:5])]
        self.check(same == [patch], 'only one patch has this number: %s' % same)
        self.files = hunks(self.text)
        body = [l for l in self.text.splitlines() if not l.startswith(('+++', '--- '))]
        self.added = '\n'.join(l[1:] for l in body if l.startswith('+'))
        self.removed = '\n'.join(l[1:] for l in body if l.startswith('-'))
        self.tree = tree    # testskip.given('SRC_TREE', ...): a base server folder with every src-patch applied, or None
        self.applies()

    def check(self, ok, what):
        if not ok:
            self.fails.append(what)
            print('FAIL', what)

    def applies(self):
        """The patch on files made of its own old text (--fuzz=0); with SRC_TREE the lines it adds are in the real files."""
        if self.tree:
            for name, blocks in added_blocks(self.text).items():
                src = self.source(name)
                self.check(all(b in src for b in blocks), '%s: the added lines are in SRC_TREE' % name)
        if not testskip.which('patch', part='the apply'):
            return
        with tempfile.TemporaryDirectory() as tmp:
            for name, parts in self.files.items():
                if not any(old for old, _ in parts):
                    continue    # a file the patch creates
                os.makedirs(os.path.join(tmp, os.path.dirname(name)), exist_ok=True)
                with open(os.path.join(tmp, name), 'w', encoding='utf-8') as f:
                    f.write('\n'.join('\n'.join(old) + '\n' + '\n' * 200 for old, _ in parts))
            r = subprocess.run(['patch', '-p1', '--fuzz=0', '-d', tmp, '-i', self.path], capture_output=True, text=True)
            self.check(r.returncode == 0, 'applies on its own context: ' + r.stdout + r.stderr)

    def source(self, name):
        with open(os.path.join(self.tree, name), encoding='utf-8', errors='replace') as f:
            return f.read()

    def undo(self, code, new, old=''):
        """code without the fix: its one `new` replaced by `old`. The case it closes must then fail."""
        self.check(code.count(new) == 1, 'the fix is in the code once: %s' % new.strip().splitlines()[0])
        return code.replace(new, old)

    def program(self, what, code, headers=None, good=True):
        """Compile and run code. good: it must exit 0. Else it must build and exit 1 (the code without the fix)."""
        gxx = testskip.which('g++', part=what)
        if not gxx:
            return
        with tempfile.TemporaryDirectory() as tmp:
            for name, text in dict(headers or {}, **{'t.cpp': code}).items():
                with open(os.path.join(tmp, name), 'w', encoding='utf-8', newline='\n') as f:
                    f.write(text)
            exe = os.path.join(tmp, 't')
            r = subprocess.run([gxx, '-std=c++17', '-Wall', '-Wextra', '-I', tmp, os.path.join(tmp, 't.cpp'), '-o', exe],
                               capture_output=True, text=True)
            if r.returncode:
                self.check(False, '%s: does not compile\n%s' % (what, r.stderr[:3000]))
                return
            r = subprocess.run([exe], capture_output=True, text=True, timeout=60)
            if good:
                self.check(r.returncode == 0, '%s (exit %d)\n%s' % (what, r.returncode, r.stdout + r.stderr))
            else:
                self.check(r.returncode == 1 and 'FAIL' in r.stdout, '%s: not caught (exit %d)\n%s' % (what, r.returncode, r.stdout))
                if r.returncode == 1 and 'FAIL' in r.stdout:    # the proof in the log: which cases the old code fails
                    print('%s: %s: caught, as it must be:\n%s' % (self.name, what, r.stdout.replace('FAIL', '  fails:').rstrip()))

    def done(self):
        if self.fails:
            print('%s: %d failure(s)' % (self.name, len(self.fails)))
            return 1
        print('%s: OK' % self.name)
        return 0


def hunks(text):
    """{file: [(old lines, new lines)]} of a unified diff"""
    out, cur = {}, None
    for line in text.splitlines():
        if line.startswith('+++ '):
            cur = out.setdefault(line[4:].split()[0].split('/', 1)[1], [])
        elif line.startswith('@@') and cur is not None:
            cur.append(([], []))
        elif line.startswith('diff --git '):
            cur = None
        elif cur:
            if line[:1] in (' ', '-'):
                cur[-1][0].append(line[1:])
            if line[:1] in (' ', '+'):
                cur[-1][1].append(line[1:])
    return out


def added_blocks(text):
    """{file: [the added lines that stand together]}: what a later patch leaves alone, unlike the context of a hunk"""
    out, name, block = {}, None, []
    for line in text.splitlines() + ['']:
        if line.startswith('+') and not line.startswith('+++ '):
            block.append(line[1:])
            continue
        if block:
            out[name].append('\n'.join(block))
            block = []
        if line.startswith('+++ '):
            name = line[4:].split()[0].split('/', 1)[1]
            out[name] = []
    return out


def new_file(patch, name):
    """the text of a file that a patch creates"""
    with open(os.path.join(PATCHES, patch), encoding='utf-8') as f:
        return '\n'.join('\n'.join(new) for _, new in hunks(f.read())[name]) + '\n'


def swap(text, parts):
    """text after the hunks [(old lines, new lines)], each at its one exact match"""
    for old, new in parts:
        old, new = '\n'.join(old), '\n'.join(new)
        if text.count(old) != 1:
            raise ValueError('%d matches of a hunk: %s' % (text.count(old), old[:200]))
        text = text.replace(old, new)
    return text


def function(source, start):
    """a function or a struct of the engine source, from the text `start` to its closing brace at column 0"""
    at = [m.start() for m in re.finditer(re.escape(start), source)]
    if len(at) != 1:
        raise ValueError('%d times in the source: %s' % (len(at), start))
    return source[at[0]:source.index('\n}', at[0]) + 2] + '\n'
