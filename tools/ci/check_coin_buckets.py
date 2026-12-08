#!/usr/bin/env python3
"""Every Chaos Coin credit names its bucket: bought, earned or pass (O919, owner 2026-12-07; pass owner 2026-12-08).

server/README.md "Bought and earned coins across seasons (O919)": coins bought with real money never expire, coins earned in
game carry 25% (at most 500) into the next season, the season pass premium track's coins back (bucket "pass") are kept whole. A credit that does not say which kind it is would land as the wrong kind:
earned coins protected by mistake, or bought coins lost at a rollover. This check is the grep that finds such a credit first.

Rules:
  1. A call of the store's credit, ChaosShop.addCoins( / Shop.addCoins( in server/data Lua, has a third argument that is a
     bucket: "bought", "earned", "pass", "refund", a split a spend returned (a name with `split`) or a split table {bought = ...}.
  2. No code adds to the balance by hand: an SQL `coins` = `coins` + ... (or `chaos_shop_coins`.`coins` + ...) in server/data
     Lua, server/sql, website PHP, server/deploy and server/tools is refused, except in the files of DOORS (the one door,
     ChaosCoinBuckets.creditSql of coin_buckets_core.lua, and the named exceptions with the reason). Lua raw credits go through
     ChaosCoinBuckets.creditSql(table, account, amount, bucket).
  3. The website's bazaar credit ($this->give() of bazaar_lib.php) names its bucket ('earned' or 'refund').
  4. Every file of DOORS still has such an add (a stale row is refused).

python3 -I tools/ci/check_coin_buckets.py   (exit 1 and the lines when one breaks a rule)
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# where a hand-written add to the balance may stand, and why
DOORS = {
    "server/data/scripts/chaos/coin_buckets_core.lua": "the one door: ChaosCoinBuckets.creditSql, every bucket",
    "website/overlay/plugins/chaos/bazaar_lib.php": "ChaosBazaar::give(account, amount, bucket): the website's own door, "
                                                     "'earned' (a sale) or 'refund' (escrow back), the same rule as the Lua door",
    "server/sql/chaos_zz_emote_removal.sql": "O564 one-time refund of the retired emotes (ran before the buckets; no bought "
                                              "column written: the coins count as earned)",
    "server/sql/chaos_zz_killfx_removal.sql": "the same one-time refund for the retired kill effects: earned",
}

SCAN = [
    ("server/data", (".lua",)),
    ("server/sql", (".sql",)),
    ("server/deploy", (".sh", ".py", ".php", ".sql")),
    ("server/tools", (".py", ".lua", ".sql")),
    ("website/overlay", (".php", ".sql")),
]

CALL_RE = re.compile(r"\b(?:ChaosShop|Shop)\.addCoins\s*\(")
DEF_RE = re.compile(r"function\s+(?:ChaosShop|Shop)\.addCoins\s*\(")
BUCKET_RE = re.compile(r'^\s*(?:"(?:bought|earned|pass|refund)"|\'(?:bought|earned|pass|refund)\'|\w*[sS]plit\w*(?:\s+or\s+"refund")?|'
                       r'\{\s*bought\s*=.*|.*\band\s+\{\s*bought\s*=.*\bor\s+"refund")\s*$', re.S)
RAW_RE = re.compile(r"`?coins`?\s*=\s*(?:`?chaos_shop_coins`?\.)?`?coins`?\s*\+", re.I)
GIVE_RE = re.compile(r"\$this->give\s*\(")


def strip_lua(text):
    """Lua comments blanked (same length, same line breaks); strings kept (the buckets are strings)."""
    out = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c in "\"'":
            j = i + 1
            while j < n and text[j] != c and text[j] != "\n":
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        elif text.startswith("--", i):
            m = re.match(r"--\[(=*)\[", text[i:])
            if m:
                end = text.find("]" + m.group(1) + "]", i)
                end = n if end < 0 else end + len(m.group(1)) + 2
            else:
                end = text.find("\n", i)
                end = n if end < 0 else end
            out.append(re.sub(r"[^\n]", " ", text[i:end]))
            i = end
        else:
            out.append(c)
            i += 1
    return "".join(out)


def call_args(text, start):
    """The top-level arguments of the call whose '(' is at text[start - 1]; None when unbalanced."""
    depth, args, cur, i = 1, [], [], start
    quote = None
    while i < len(text):
        c = text[i]
        if quote:
            cur.append(c)
            if c == "\\":
                cur.append(text[i + 1:i + 2])
                i += 2
                continue
            if c == quote:
                quote = None
        elif c in "\"'":
            quote = c
            cur.append(c)
        elif c in "({[":
            depth += 1
            cur.append(c)
        elif c in ")}]":
            depth -= 1
            if depth == 0:
                args.append("".join(cur))
                return args
            cur.append(c)
        elif c == "," and depth == 1:
            args.append("".join(cur))
            cur = []
        else:
            cur.append(c)
        i += 1
    return None


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


def check_lua_calls(name, text):
    bad = []
    code = strip_lua(text)
    for m in CALL_RE.finditer(code):
        if DEF_RE.match(code, max(0, m.start() - 9)) or code[max(0, m.start() - 9):m.start()].endswith("function "):
            continue
        args = call_args(code, m.end())
        if args is None:
            bad.append("%s:%d: addCoins call not closed" % (name, line_of(code, m.start())))
            continue
        if len(args) < 3 or not BUCKET_RE.match(args[2]):
            bad.append("%s:%d: addCoins without a bucket (\"bought\", \"earned\", \"pass\", \"refund\" or a spend's split): %s" % (
                name, line_of(code, m.start()), code[m.start():m.end()] + ", ".join(a.strip() for a in args) + ")"))
    return bad


def check_raw(name, text, doors):
    code = strip_lua(text) if name.endswith(".lua") else text
    hits = [line_of(code, m.start()) for m in RAW_RE.finditer(code)]
    if name in doors:
        return [] if hits else ["%s: listed in DOORS but adds to the balance nowhere any more" % name]
    return ["%s:%d: adds to the coin balance by hand: use ChaosCoinBuckets.creditSql (a bucket) or name the file in DOORS" % (
        name, n) for n in hits]


def check_give(name, text):
    bad = []
    for m in GIVE_RE.finditer(text):
        args = call_args(text, m.end())
        if args is None or len(args) < 3 or args[2].strip() not in ("'earned'", "'refund'", '"earned"', '"refund"'):
            bad.append("%s:%d: $this->give() without a bucket ('earned' or 'refund')" % (name, line_of(text, m.start())))
    return bad


def check_files(files, doors=DOORS):
    """files: {path relative to the root: text}. The list of problems."""
    bad = []
    for name, text in sorted(files.items()):
        if name.endswith(".lua") and name.startswith("server/data/"):
            bad += check_lua_calls(name, text)
        bad += check_raw(name, text, doors)
        if name.endswith(".php"):
            bad += check_give(name, text)
    for name in sorted(doors):
        if name not in files:
            bad.append("%s: listed in DOORS but the file is gone" % name)
    return bad


def is_test(name):
    base = os.path.basename(name)
    return "_test." in base or base.startswith("test_")


def load(root=ROOT):
    files = {}
    for sub, exts in SCAN:
        base = os.path.join(root, sub)
        for d, _, names in os.walk(base):
            for n in names:
                if n.endswith(exts):
                    p = os.path.join(d, n)
                    rel = os.path.relpath(p, root).replace(os.sep, "/")
                    if is_test(rel):
                        continue
                    with open(p, encoding="utf-8", errors="replace") as f:
                        files[rel] = f.read()
    return files


def main():
    bad = check_files(load())
    for b in bad:
        print(b)
    if bad:
        print("check_coin_buckets: %d problem(s)" % len(bad))
        return 1
    print("check_coin_buckets: every coin credit names its bucket")
    return 0


if __name__ == "__main__":
    sys.exit(main())
