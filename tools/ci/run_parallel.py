#!/usr/bin/env python3
"""Run independent CI commands in parallel across runner CPU cores without interleaving logs.

Reads commands from stdin:
  - default (line mode): one shell command per non-empty line, ignoring `#` comments and joining `\\` continuations;
  - block mode (`--sep SEP`, e.g. `--sep ---`): multi-line bash blocks separated by lines equal to SEP.

Each task runs under `bash -euo pipefail -c <cmd>` with its own temp log and `PYTHONDONTWRITEBYTECODE=1`.
Any non-zero exit prints `::group::FAILED ...` with the task's full output and exits 1 (never swallows failures).
A task that passes shows only the parts its tests left out: its lines `SKIPPED ...` of testskip.py.
At the end, prints wall time, total CPU time, speedup and the slowest tasks.
"""
import argparse
import os
import subprocess
import sys
import tempfile
import time


def parse_lines(text):
    """Parse line-mode stdin into [(label, cmd)]. Blank lines and `#` comments are ignored; `\\` joins lines."""
    tasks = []
    buf = []
    for raw in text.splitlines():
        s = raw.strip()
        if not buf and (not s or s.startswith("#")):
            continue
        if s.endswith("\\"):
            buf.append(s[:-1].rstrip())
            continue
        if buf:
            buf.append(s)
            cmd = " ".join(part for part in buf if part)
            buf = []
        else:
            cmd = s
        if cmd:
            tasks.append((label_of(cmd), cmd))
    if buf:
        cmd = " ".join(part for part in buf if part)
        if cmd:
            tasks.append((label_of(cmd), cmd))
    return tasks


def parse_blocks(text, sep):
    """Parse block-mode stdin separated by `sep` lines into [(label, script)]."""
    tasks = []
    cur = []
    label = None
    for raw in text.splitlines():
        if raw.strip() == sep:
            _flush_block(tasks, cur, label)
            cur, label = [], None
            continue
        if label is None and raw.strip().startswith("#"):
            text_comment = raw.strip().lstrip("#").strip()
            if text_comment:
                label = text_comment
        cur.append(raw)
    _flush_block(tasks, cur, label)
    return tasks


def _flush_block(tasks, cur, label):
    body = "\n".join(cur).strip()
    if not body:
        return
    non_comments = [ln.strip() for ln in cur if ln.strip() and not ln.strip().startswith("#")]
    if not non_comments:
        return
    tasks.append((label or label_of(non_comments[0]), body))


def label_of(cmd):
    """Short readable label from a command line."""
    line = cmd.split("#", 1)[0].strip() or cmd.strip()
    return line[:110]


def skipped_lines(out):
    """the parts left out by the tests of a task (tools/ci/testskip.py, .lua, .php)"""
    return [ln for ln in out.splitlines() if ln.startswith("SKIPPED ")]


def run_tasks(tasks, jobs, shell_cmd=None, env_extra=None):
    """Run [(label, cmd)] with up to `jobs` concurrent subprocesses. Returns [(label, rc, dur, output)]."""
    if not tasks:
        return []
    jobs = max(1, int(jobs))
    if shell_cmd is None:
        shell_cmd = ["bash", "-euo", "pipefail", "-c"]
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if env_extra:
        env.update(env_extra)

    pending = list(enumerate(tasks))
    running = {}  # idx -> (label, proc, fh, path, t0)
    results = [None] * len(tasks)

    with tempfile.TemporaryDirectory(prefix="ci_par_") as tmp:
        while pending or running:
            while pending and len(running) < jobs:
                idx, (label, cmd) = pending.pop(0)
                path = os.path.join(tmp, f"t{idx}.log")
                fh = open(path, "w+", encoding="utf-8", errors="replace")
                t0 = time.monotonic()
                proc = subprocess.Popen(
                    shell_cmd + [cmd],
                    stdout=fh,
                    stderr=subprocess.STDOUT,
                    env=env,
                )
                running[idx] = (label, proc, fh, path, t0)

            done = []
            for idx, (label, proc, fh, path, t0) in running.items():
                rc = proc.poll()
                if rc is not None:
                    done.append((idx, label, rc, fh, path, time.monotonic() - t0))
            if not done:
                time.sleep(0.05)
                continue
            for idx, label, rc, fh, path, dur in done:
                fh.close()
                with open(path, encoding="utf-8", errors="replace") as rf:
                    out = rf.read()
                results[idx] = (label, rc, dur, out)
                del running[idx]
    return results


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-j", "--jobs", type=int, default=os.cpu_count() or 4,
                    help="max concurrent tasks (default: CPU count)")
    ap.add_argument("--sep", default="", help="block separator line (empty: one command per line)")
    ap.add_argument("--name", default="parallel", help="batch label for the summary")
    ap.add_argument("--top", type=int, default=5, help="number of slowest tasks to list")
    a = ap.parse_args(argv)

    raw = sys.stdin.read()
    tasks = parse_blocks(raw, a.sep) if a.sep else parse_lines(raw)
    if not tasks:
        print(f"[{a.name}] 0 tasks")
        return 0

    wall0 = time.monotonic()
    results = run_tasks(tasks, a.jobs)
    wall = time.monotonic() - wall0
    cpu = sum(r[2] for r in results)
    failed = [r for r in results if r[1] != 0]

    for label, rc, dur, out in failed:
        print(f"::group::FAILED (rc={rc}, {dur:.1f}s) {label}")
        if out:
            print(out.rstrip())
        print("::endgroup::")

    for label, rc, _, out in results:
        if rc == 0:
            for line in skipped_lines(out):
                print(line)

    speedup = (cpu / wall) if wall > 0 else 1.0
    print(f"[{a.name}] {len(results) - len(failed)}/{len(results)} passed in {wall:.1f}s wall "
          f"({cpu:.1f}s total, {speedup:.2f}x, jobs={a.jobs})")
    slowest = sorted(results, key=lambda r: r[2], reverse=True)[:max(0, a.top)]
    for label, rc, dur, _ in slowest:
        mark = "OK" if rc == 0 else f"FAIL({rc})"
        print(f"  {dur:6.1f}s  [{mark}] {label}")

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
