#!/usr/bin/env python3
"""Every chaos_* table the code touches is created somewhere, and the launch wipe names it (O950 A).

A query on a table that nothing creates fails at runtime only, on the first player who reaches it. A table the launch
wipe policy (server/deploy/launch_wipe_tables.json) does not name stops the wipe with exit 2 on launch day.

Touched (the references):
  - SQL written out in a Lua or PHP string: FROM, INTO, UPDATE, JOIN, TABLE followed by a `chaos_*` name;
  - a table name constant in Lua: a key named T, T_*, *table*, tbl* given a "chaos_*" string (TABLE = "chaos_x",
    cfg.table = "chaos_x", T.daily = "chaos_x" inside a T = { } block counts by its own key, see CONST_KEY);
  - every name of Chaos.tables in chaos_constants.lua.
Created:
  - CREATE TABLE with a literal name in server/sql/*.sql, the server Lua and the website installer / plugins;
  - a system that builds its CREATE TABLE from a variable (`CREATE TABLE IF NOT EXISTS `" .. T.x .. "`` or `%s`)
    creates the table name constants of its own files (one system = one stem: foo.lua, foo_core.lua, foo_config.lua).

Scans server/sql, server/data and server/tools (Lua), website/overlay and website/setup (PHP, SQL). Tests and fixtures
(*_test.*, tests/ folders) are not read. A legitimate exception goes into ALLOWED with its reason.

python3 -I tools/ci/check_sql_tables.py   (exit 1 and the list when a table has no CREATE or no launch wipe decision)
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ROOTS = ("server/sql", "server/data", "server/tools", "website/overlay", "website/setup")
POLICY = "server/deploy/launch_wipe_tables.json"
CONSTANTS = "server/data/scripts/chaos/chaos_constants.lua"

CREATE_RE = re.compile(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[`\"']?(chaos_[a-z0-9_]+)")
DYN_CREATE_RE = re.compile(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?`?(?:\"\s*\.\.|'\s*\.\.|%s)")
REF_RE = re.compile(r"\b(?:FROM|INTO|UPDATE|JOIN|TABLE(?:\s+IF\s+(?:NOT\s+)?EXISTS)?)\s+[`\"]?(chaos_[a-z0-9_]+)")
CONST_RE = re.compile(r"([A-Za-z_][A-Za-z_0-9]*)\s*=\s*[\"'](chaos_[a-z0-9_]+)[\"']")
CONST_KEY = re.compile(r"(?i)^(?:t|t_\w+|\w*table\w*|tbl\w*)$")
STEM_SUFFIX = re.compile(r"_(?:core|config|engine|lib)$")

# name -> reason: a reference that is no table of ours, or one the base creates
ALLOWED = {
}


def stem(path):
    """the system a file belongs to: foo.lua, foo_core.lua and foo_config.lua are all foo"""
    base = os.path.basename(path).rsplit(".", 1)[0]
    return STEM_SUFFIX.sub("", base)


def is_test(rel):
    parts = rel.replace("\\", "/").split("/")
    return "tests" in parts or os.path.basename(rel).rsplit(".", 1)[0].endswith("_test")


def iter_files(root):
    """(relative path, text) of every .sql / .lua / .php under ROOTS, tests left out"""
    for top in ROOTS:
        base = os.path.join(root, top)
        for d, dirs, files in os.walk(base):
            dirs.sort()
            for f in sorted(files):
                if not f.endswith((".sql", ".lua", ".php")):
                    continue
                path = os.path.join(d, f)
                rel = os.path.relpath(path, root)
                if is_test(rel):
                    continue
                with open(path, encoding="utf-8", errors="replace") as fh:
                    yield rel, fh.read()


def constants_tables(text):
    """the names of Chaos.tables in chaos_constants.lua"""
    names = set()
    start = text.find("Chaos.tables = {")
    if start >= 0:
        end = text.find("\n}", start)
        names |= set(re.findall(r"\"(chaos_[a-z0-9_]+)\"", text[start:end if end > 0 else len(text)]))
    names |= set(re.findall(r"^Chaos\.tables\.\w+ = \"(chaos_[a-z0-9_]+)\"", text, re.M))
    return names


def scan(files):
    """files: iterable of (rel, text) -> (created set, {name: set of files that touch it})"""
    created, refs, consts, dyn_stems = set(), {}, {}, set()
    for rel, text in files:
        for m in CREATE_RE.finditer(text):
            created.add(m.group(1))
        if rel.endswith(".sql"):
            continue
        if DYN_CREATE_RE.search(text):
            dyn_stems.add(stem(rel))
        for m in REF_RE.finditer(text):
            refs.setdefault(m.group(1), set()).add(rel)
        if rel.endswith(".lua"):
            for m in CONST_RE.finditer(text):
                if CONST_KEY.match(m.group(1)):
                    consts.setdefault(m.group(2), set()).add(rel)
            if rel.replace("\\", "/").endswith(CONSTANTS):
                for name in constants_tables(text):
                    refs.setdefault(name, set()).add(rel)
    for name, where in consts.items():
        refs.setdefault(name, set()).update(where)
        if any(stem(p) in dyn_stems for p in where):
            created.add(name)
    return created, refs


def problems(created, refs, policy, allowed=None):
    """-> list of lines: touched and never created, known and not in the launch wipe policy, stale exceptions"""
    allowed = ALLOWED if allowed is None else allowed
    out = []
    for name in sorted(refs):
        if name in created or name in allowed:
            continue
        out.append("%s: touched by %s, no CREATE TABLE anywhere (add server/sql/%s.sql or a reason in ALLOWED)"
                   % (name, ", ".join(sorted(refs[name])[:3]), name))
    for name in sorted((created | set(refs)) - set(allowed)):
        if name not in policy:
            out.append("%s: not in %s (the launch wipe stops on an unknown table: wipe, keep or partial)"
                       % (name, POLICY))
    for name in sorted(allowed):
        if name in created:
            out.append("%s: in ALLOWED but a CREATE TABLE makes it now (drop the exception)" % name)
        elif name not in refs:
            out.append("%s: in ALLOWED but nothing touches it (drop the exception)" % name)
    return out


def load_policy(root):
    with open(os.path.join(root, POLICY), encoding="utf-8") as fh:
        return json.load(fh)["tables"]


def main(argv=None):
    root = (argv or [None])[0] if argv else ROOT
    created, refs = scan(iter_files(root))
    out = problems(created, refs, load_policy(root))
    for line in out:
        print(line)
    if out:
        print("check_sql_tables: %d problem(s)" % len(out))
        return 1
    print("check_sql_tables: %d tables touched, %d created, all in the launch wipe policy" % (len(refs), len(created)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
