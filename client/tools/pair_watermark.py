#!/usr/bin/env python3
"""Which release a leaked encrypted sprite pair file came from (O828, client base patch 0227).

  python3 -I client/tools/pair_watermark.py read --file FILE [--json]
  python3 -I client/tools/pair_watermark.py read --dir DIR [--json]      every pair file of a folder (dat, spr, shards)

The release id sits in the last 8 bytes of the CHPR header (encrypt_pair.py --release-id; the workflows write the
client build in the high 32 bits and the workflow run number in the low ones). Every chunk of the file authenticates
the header, so the id cannot be changed without the pair key: a file whose id was edited no longer decrypts. No key is
needed to read it. It names the build only, never a player or an account.

What it does not do: a file that was decrypted (the plain Tibia.dat / .spr) has no header any more, and a sprite
copied out of the game's memory or a screenshot carries no mark. A per-sprite mark in the pixels (low bits) was not
added: the sprites are hard-edged palette art (alpha 0 / 144 / 255, the style check), so any bit change is either
visible or removed by the first recolour, and per-player marks would need a pair per player (docs/CLIENT_HARDENING.md).
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import encrypt_pair as E  # noqa: E402


def read_file(path):
    with open(path, "rb") as f:
        head = f.read(E.HEADER_LEN)
        if head[:4] != E.MAGIC:
            return {"file": os.path.basename(path), "encrypted": False}
        h = E.parse_header(head)
        want = E.stored_file_size(f, h)  # format 2 (O961): the size its chunk table implies
    rid = h["release_id"]
    return {"file": os.path.basename(path), "encrypted": True, "pair": h["pair"], "release_id": rid,
            "build": rid >> 32, "run": rid & 0xFFFFFFFF, "test_key": bool(h["flags"] & E.FLAG_TEST),
            "format": h["version"], "size_ok": os.path.getsize(path) == want}


def line(r):
    if not r["encrypted"]:
        return "%s: not an encrypted pair file (no mark)" % r["file"]
    if not r["release_id"]:
        return "%s: pair %d, no release id (made before O828 or without --release-id)" % (r["file"], r["pair"])
    return "%s: pair %d, release id %d = client build %d, run %d%s%s" % (
        r["file"], r["pair"], r["release_id"], r["build"], r["run"], ", test key" if r["test_key"] else "",
        "" if r["size_ok"] else ", size WRONG (cut or padded)")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("read")
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--file")
    g.add_argument("--dir")
    s.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    try:
        if a.file:
            paths = [a.file]
        else:
            paths = sorted(os.path.join(a.dir, n) for n in os.listdir(a.dir)
                           if n.lower().endswith((".dat", ".spr")) and os.path.isfile(os.path.join(a.dir, n)))
            if not paths:
                raise E.PairError("no .dat or .spr in " + a.dir)
        out = [read_file(x) for x in paths]
    except (E.PairError, OSError) as e:
        print("pair_watermark: %s" % e, file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps(out if a.dir else out[0], sort_keys=True))
    else:
        for r in out:
            print(line(r))
    ids = {r["release_id"] for r in out if r["encrypted"] and r["release_id"]}
    if len(ids) > 1 and not a.json:
        print("note: the files carry %d different release ids (mixed from several builds)" % len(ids))
    return 0


if __name__ == "__main__":
    sys.exit(main())
