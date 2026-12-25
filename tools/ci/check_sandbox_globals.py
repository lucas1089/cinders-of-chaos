#!/usr/bin/env python3
"""python3 -I tools/ci/check_sandbox_globals.py [ROOT] : no client script looks for a module's own global where it never is.

A client module with `sandboxed: true` runs in an environment of its own: a plain global of its scripts (`ChaosX = {}`)
is a field of that environment, read as `ChaosX` inside the module and as `modules.NAME.ChaosX` outside. The real _G never
has it, so `rawget(_G, 'ChaosX')` and `_G.ChaosX` are nil in the game. A test that loads the scripts with dofile puts
everything into the real _G and passes, which hid this fault several times.

Two faults, for every script of client/overlay/modules (tests left out) and every Lua line a client base patch adds:
  1. `rawget(_G, 'X')`, `_G.X` or `_G['X']` reads a name that only sandboxed modules set, as a plain global;
  2. a plain `X` reads a global that only other sandboxed modules set, and no read of `.X` off a module table is near
     (within NEAR lines: `modules.a and modules.a.X or X` is the right read with a fallback for the plain Lua tests).
A name that anything puts into the real _G is fine: `_G.X = `, `rawset(_G, 'X', ...)`, a plain global of a module without a
sandbox, the same in a base patch.
"""
import glob
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
MODULES = 'client/overlay/modules'
PATCHES = 'client/base-patches'
NEAR = 4  # lines between a plain read and the read off the module table that makes it a fallback

TOKEN = re.compile(r'''
    (?P<skip>\s+|--(?!\[=*\[)[^\n]*)
  | (?P<lcomment>--\[(?P<ceq>=*)\[.*?(?:\](?P=ceq)\]|\Z))
  | (?P<lstring>\[(?P<seq>=*)\[.*?(?:\](?P=seq)\]|\Z))
  | (?P<string>"(?:\\.|[^"\\\n])*"?|'(?:\\.|[^'\\\n])*'?)
  | (?P<name>[A-Za-z_]\w*)
  | (?P<number>\.?\d(?:[eEpP][+-]|[\w.])*)
  | (?P<op>\.\.\.|\.\.|==|~=|<=|>=|::|//|<<|>>|.)
''', re.X | re.S)
KEYWORDS = set('and break do else elseif end false for function goto if in local nil not or repeat return then true until '
               'while'.split())


def tokens(text):
    """[(kind, value, line)] of a Lua text; kind: name, keyword, string, number, op."""
    out, line = [], 1
    for m in TOKEN.finditer(text):
        kind, value = m.lastgroup, m.group()
        if m.group('lcomment') is not None:
            kind = 'skip'
        elif m.group('lstring') is not None:
            kind = 'string'
            value = '"' + value.strip('[]=') + '"'
        if kind == 'name' and value in KEYWORDS:
            kind = 'keyword'
        if kind not in ('skip', 'ceq', 'seq'):
            out.append((kind, value, line))
        line += m.group().count('\n')
    return out


class Script:
    """What one Lua file does with globals.

    plain_set   names set as a plain global (`X = `, `function X(`)
    real_set    names put into the real _G by name (`_G.X = `, `rawset(_G, 'X'`)
    real_read   {name: [line]} reads of the real _G by name
    plain_read  {name: [line]} reads of a plain global
    field_read  {name: [line]} reads of `.name` or rawget(t, 'name') off something else than _G
    """

    def __init__(self, text):
        self.plain_set, self.real_set = set(), set()
        self.real_read, self.plain_read, self.field_read = {}, {}, {}
        self._walk(tokens(text))

    @staticmethod
    def _add(table, name, line):
        table.setdefault(name, []).append(line)

    def _walk(self, toks):
        n = len(toks)
        end = (None, None, 0)
        stack = [['block', set()]]  # ['block' | 'for' | 'bracket', the locals of the scope]

        def at(i):
            return toks[i] if 0 <= i < n else end

        def is_local(name):
            return any(name in names for _, names in stack)

        def push(kind, names=()):
            stack.append([kind, set(names)])

        def pop():
            if len(stack) > 1:
                stack.pop()

        def field_of(i):
            """(owner is _G, name, tokens used) when an index by name starts at token i (`.X` or `['X']`)."""
            if at(i)[1] == '.' and at(i)[0] == 'op' and at(i + 1)[0] == 'name':
                return at(i + 1)[1], 2
            if at(i)[1] == '[' and at(i + 1)[0] == 'string' and at(i + 2)[1] == ']':
                return at(i + 1)[1].strip('\'"'), 3
            return None, 0

        i = 0
        while i < n:
            kind, value, line = toks[i]
            if kind == 'keyword':
                if value == 'local':
                    i += 1
                    if at(i)[1] == 'function':
                        stack[-1][1].add(at(i + 1)[1])
                        i = self._function(toks, i + 2, push)
                        continue
                    late = []
                    while at(i)[0] == 'name':
                        late.append(at(i)[1])
                        i += 1
                        if at(i)[1] == '<':  # an attribute: <const>
                            i += 3
                        if at(i)[1] != ',':
                            break
                        i += 1
                    # `local X = X or ...` reads the global X: only the first name of the value is looked at
                    if at(i)[1] == '=' and at(i + 1)[0] == 'name' and at(i + 1)[1] in late and not is_local(at(i + 1)[1]) \
                            and at(i + 1)[1] != '_G':
                        self._add(self.plain_read, at(i + 1)[1], at(i + 1)[2])
                    stack[-1][1].update(late)
                    if at(i)[1] == '=':
                        i += 1
                    continue
                if value == 'function':
                    if at(i + 1)[0] == 'name':  # a statement: function a.b:c(
                        first = at(i + 1)
                        i += 2
                        name, used = field_of(i)
                        if first[1] == '_G' and used:
                            if at(i + used)[1] == '(':
                                self.real_set.add(name)
                            else:
                                self._add(self.real_read, name, first[2])
                        elif not used and at(i)[1] == '(' and not is_local(first[1]):
                            self.plain_set.add(first[1])
                        elif first[1] != '_G' and not is_local(first[1]):
                            self._add(self.plain_read, first[1], first[2])
                        method = False
                        while at(i)[1] in ('.', ':'):
                            method = at(i)[1] == ':'
                            i += 2
                        i = self._function(toks, i, push, method)
                    else:
                        i = self._function(toks, i + 1, push)
                    continue
                if value == 'for':
                    names = []
                    i += 1
                    while at(i)[0] == 'name' or at(i)[1] == ',':
                        if at(i)[0] == 'name':
                            names.append(at(i)[1])
                        i += 1
                    push('for', names)
                    continue
                if value == 'do':
                    if stack[-1][0] == 'for':
                        stack[-1][0] = 'block'
                    else:
                        push('block')
                elif value in ('then', 'repeat'):
                    push('block')
                elif value == 'else':
                    pop()
                    push('block')
                elif value in ('elseif', 'end', 'until'):
                    pop()
                i += 1
                continue
            if kind == 'op':
                if value in ('{', '(', '['):
                    push('bracket' if value == '{' else 'paren')
                elif value in ('}', ')', ']'):
                    pop()
                i += 1
                continue
            if kind != 'name':
                i += 1
                continue

            before = at(i - 1)[1] if at(i - 1)[0] == 'op' else None
            if before in ('.', ':'):  # a field or a method
                if before == '.' and not self._assigned(toks, i + 1, stack):
                    self._add(self.field_read, value, line)
                i += 1
                continue
            if value in ('rawget', 'rawset') and at(i + 1)[1] == '(' and at(i + 2)[0] == 'name' and at(i + 3)[1] == ',' \
                    and at(i + 4)[0] == 'string' and at(i + 5)[1] in (')', ','):
                name = at(i + 4)[1].strip('\'"')
                if at(i + 2)[1] != '_G':
                    if value == 'rawget':
                        self._add(self.field_read, name, line)
                elif value == 'rawget':
                    self._add(self.real_read, name, line)
                else:
                    self.real_set.add(name)
                i += 1
                continue
            if is_local(value):
                i += 1
                continue
            if value == '_G':
                name, used = field_of(i + 1)
                if used:
                    if self._assigned(toks, i + 1 + used, stack):
                        self.real_set.add(name)
                    else:
                        self._add(self.real_read, name, line)
                    i += 1 + used
                    continue
                i += 1
                continue
            if stack[-1][0] == 'bracket' and at(i + 1)[1] == '=' and before in ('{', ',', ';'):
                i += 1  # a key of a table
                continue
            if self._assigned(toks, i + 1, stack):
                self.plain_set.add(value)
            else:
                self._add(self.plain_read, value, line)
            i += 1

    @staticmethod
    def _assigned(toks, i, stack):
        """Is the name that ends before token i the target of an assignment: `X = ` or `X, y.z[1] = `?"""
        if stack[-1][0] in ('bracket', 'paren'):
            return False

        def at(j):
            return toks[j][1] if j < len(toks) and toks[j][0] == 'op' else None

        while at(i) == ',':
            i += 1
            if i >= len(toks) or toks[i][0] != 'name':
                return False
            i += 1
            while at(i) in ('.', '['):
                if at(i) == '.':
                    i += 2
                    continue
                depth = 0
                while i < len(toks):
                    depth += {'[': 1, ']': -1}.get(at(i), 0)
                    i += 1
                    if depth == 0:
                        break
        return at(i) == '='

    @staticmethod
    def _function(toks, i, push, method=False):
        """Token i is the `(` of the parameters: opens the function's scope, returns the token after `)`."""
        names = ['self'] if method else []
        i += 1
        while i < len(toks) and toks[i][1] != ')':
            if toks[i][0] == 'name':
                names.append(toks[i][1])
            i += 1
        push('block', names)
        return i + 1


def read(path):
    with open(path, encoding='utf-8', errors='replace') as f:
        return f.read()


def scripts_of(otmod):
    """The script names of an .otmod: `scripts: [ a, b ]`, `scripts: a` or a list with one `- a` a line."""
    m = re.search(r'^\s*scripts:[ \t]*(?:\[([^\]]*)\]|([^\s\[][^\n]*)|((?:\n\s*-[^\n]*)+))', otmod, re.M)
    if not m:
        return []
    names = m.group(1).split(',') if m.group(1) is not None else [m.group(2)] if m.group(2) \
        else re.findall(r'-\s*(\S+)', m.group(3))
    return [n.strip().strip('\'"') for n in names if n.strip()]


DOFILE = re.compile(r'\b(?:dofile|loadfile)\s*[(,]\s*["\']([^"\'\n]+)["\']')


def modules_of(root):
    """{module: (sandboxed, [script path])} of the overlay: what the .otmod loads and what those scripts run with dofile (a
    script run that way sets its globals in the module that runs it)."""
    out = {}
    base = os.path.join(root, MODULES)
    for otmod in sorted(glob.glob(os.path.join(glob.escape(base), '*', '*.otmod'))):
        folder, text = os.path.dirname(otmod), read(otmod)
        name = re.search(r'^\s*name:\s*(\S+)', text, re.M)  # the file may be named otherwise (chaos_topbar.otmod)
        mod = name.group(1) if name else os.path.basename(otmod)[:-len('.otmod')]
        paths, todo = [], [(folder, name) for name in scripts_of(text)]
        while todo:
            where, name = todo.pop(0)
            path = os.path.join(base, name[len('/modules/'):]) if name.startswith('/modules/') else os.path.join(where, name)
            path = os.path.normpath(path if path.endswith('.lua') else path + '.lua')
            if path in paths or not os.path.isfile(path):
                continue
            paths.append(path)
            todo += [(os.path.dirname(path), n) for n in DOFILE.findall(read(path))]
        out[mod] = (bool(re.search(r'^\s*sandboxed:\s*true\b', text, re.M)), paths)
    return out


def patch_lines(root):
    """{(patch, file): added Lua text, blank lines where the patch keeps or removes one} of the client base patches."""
    out = {}
    folder = os.path.join(root, PATCHES)
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if not name.endswith('.patch'):
            continue
        target, lines = None, []
        for number, line in enumerate(read(os.path.join(folder, name)).split('\n'), 1):
            if line.startswith('+++ '):
                target = line[6:].split('\t')[0].strip() if line.startswith('+++ b/') else None
                continue
            if target and target.endswith('.lua') and not target.endswith('_test.lua') and line.startswith('+'):
                rows = out.setdefault((PATCHES + '/' + name, target), [])
                rows += [''] * (number - 1 - len(rows)) + [line[1:]]
    return {key: '\n'.join(rows) for key, rows in out.items()}


def check(root=ROOT):
    """[(path, line, text)] of the faults."""
    mods = modules_of(root)
    scripts = []                 # (module, path, Script)
    owners, real = {}, set()     # name -> the sandboxed modules that set it; the names of the real _G
    cache = {}
    for mod, (sandboxed, paths) in mods.items():
        for path in paths:
            s = cache.get(path) or cache.setdefault(path, Script(read(path)))
            scripts.append((mod, os.path.relpath(path, root).replace(os.sep, '/'), s))
            real |= s.real_set
            for name in s.plain_set:
                if sandboxed:
                    owners.setdefault(name, set()).add(mod)
                else:
                    real.add(name)
    patched = {}
    for (patch, target), text in patch_lines(root).items():
        s = Script(text)
        patched[(patch, target)] = s
        real |= s.real_set

    def faults(path, mod, s, prefix=''):
        for name, lines in sorted(s.real_read.items()):
            if name in owners and name not in real:
                for line in lines:
                    yield path, line, advice(name, mod, 'the real _G has no %s' % name)
        for name, lines in sorted(s.plain_read.items()):
            if name.startswith(prefix) and name in owners and name not in real and mod not in owners[name]:
                for line in lines:
                    if not any(abs(line - other) <= NEAR for other in s.field_read.get(name, ())):
                        yield path, line, advice(name, mod, '%s is nil here' % name)

    def advice(name, mod, what):
        own = sorted(owners[name])
        if mod in own:
            return '%s: it is a plain global of this sandboxed module, write %s' % (what, name)
        return '%s: it lives in the sandbox of %s, read modules.%s.%s' % (what, ', '.join(own), own[0], name)

    out = set()
    for mod, path, s in scripts:
        out.update(faults(path, mod, s))
    for (patch, target), s in patched.items():
        parts = target.split('/')
        mod = parts[1] if parts[0] == 'modules' and len(parts) > 2 else None
        # the base module's own globals are not in the repository, so a plain read counts for our names only
        out.update(faults(patch, mod, s, 'Chaos'))
    return sorted(out)


def main(argv):
    root = os.path.abspath(argv[1]) if len(argv) > 1 else ROOT
    bad = check(root)
    for path, line, text in bad:
        print('%s:%d: %s' % (path, line, text))
    print('sandbox globals:', 'OK' if not bad else '%d problem(s)' % len(bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
