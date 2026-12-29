#!/usr/bin/env python3
"""Verify prebuilt Linux x86_64 Rust binaries run on Ubuntu 24.04+ (O1304).

Checks each binary:
  1. Valid ELF64 little-endian x86-64 executable.
  2. Either statically linked (musl / no dynamic interpreter) OR every required
     GLIBC_* symbol version is <= --max-glibc (default 2.39, Ubuntu 24.04) and
     ldd finds no missing shared libraries.
  3. With --run-help, executes `<bin> --help` and requires exit status 0.
"""
import argparse
import os
import re
import struct
import subprocess
import sys

GLIBC_RE = re.compile(r'\bGLIBC_(\d+)\.(\d+)(?:\.(\d+))?\b')


def parse_version(text):
    parts = [int(p) for p in text.strip().split('.')]
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])


def parse_glibc_versions(readelf_output):
    versions = []
    for m in GLIBC_RE.finditer(readelf_output):
        major = int(m.group(1))
        minor = int(m.group(2))
        patch = int(m.group(3) or 0)
        versions.append((major, minor, patch))
    return sorted(set(versions))


def check_elf_x86_64(path):
    with open(path, 'rb') as f:
        hdr = f.read(20)
    if len(hdr) < 20 or hdr[:4] != b'\x7fELF':
        raise ValueError('%s: not an ELF binary' % path)
    elf_class = hdr[4]
    elf_data = hdr[5]
    e_machine = struct.unpack('<H', hdr[18:20])[0]
    if elf_class != 2 or elf_data != 1 or e_machine != 62:
        raise ValueError(
            '%s: expected ELF64 little-endian x86-64 (class=2 data=1 machine=62), got class=%d data=%d machine=%d'
            % (path, elf_class, elf_data, e_machine)
        )


def check_ldd_output(path, ldd_rc, ldd_out):
    lower = ldd_out.lower()
    if 'not a dynamic executable' in lower or 'statically linked' in lower:
        return True  # static binary (e.g. musl)
    if ldd_rc != 0:
        raise ValueError('%s: ldd failed (%d): %s' % (path, ldd_rc, ldd_out.strip()))
    missing = [line.strip() for line in ldd_out.splitlines() if 'not found' in line]
    if missing:
        raise ValueError('%s: missing shared libraries: %s' % (path, '; '.join(missing)))
    return False


def check_glibc_limit(path, readelf_out, max_ver):
    versions = parse_glibc_versions(readelf_out)
    too_new = [v for v in versions if v > max_ver]
    if too_new:
        fmt = lambda v: '%d.%d' % (v[0], v[1]) if v[2] == 0 else '%d.%d.%d' % v
        raise ValueError(
            '%s: requires %s above max %s'
            % (path, ', '.join('GLIBC_' + fmt(v) for v in too_new), fmt(max_ver))
        )
    return versions[-1] if versions else None


def check_binary(path, max_ver, run_help=False):
    if not os.path.isfile(path) or not os.access(path, os.X_OK):
        raise ValueError('%s: missing or not executable' % path)
    check_elf_x86_64(path)
    ldd = subprocess.run(['ldd', path], capture_output=True, text=True, timeout=15)
    is_static = check_ldd_output(path, ldd.returncode, ldd.stdout + '\n' + ldd.stderr)
    highest = None
    if not is_static:
        re_proc = subprocess.run(['readelf', '-V', path], capture_output=True, text=True, timeout=15)
        if re_proc.returncode != 0:
            raise ValueError('%s: readelf -V failed: %s' % (path, re_proc.stderr.strip()))
        highest = check_glibc_limit(path, re_proc.stdout, max_ver)
    if run_help:
        hp = subprocess.run([path, '--help'], capture_output=True, text=True, timeout=10)
        if hp.returncode != 0:
            raise ValueError('%s: --help exited %d: %s' % (path, hp.returncode, (hp.stdout + hp.stderr).strip()))
    if is_static:
        return 'static'
    if highest is None:
        return 'dynamic (no GLIBC version tags)'
    return 'GLIBC_%d.%d' % (highest[0], highest[1]) if highest[2] == 0 else 'GLIBC_%d.%d.%d' % highest


def main(argv=None):
    ap = argparse.ArgumentParser(description='Check Linux x86_64 Rust binary compatibility (O1304).')
    ap.add_argument('binaries', nargs='+')
    ap.add_argument('--max-glibc', default='2.39', help='Maximum allowed GLIBC version (default 2.39, Ubuntu 24.04)')
    ap.add_argument('--run-help', action='store_true', help='Also execute `<bin> --help` and require exit 0')
    args = ap.parse_args(argv)
    max_ver = parse_version(args.max_glibc)
    for b in args.binaries:
        try:
            summary = check_binary(b, max_ver, run_help=args.run_help)
        except ValueError as exc:
            print('check_rust_bin_compat: FAIL: %s' % exc, file=sys.stderr)
            return 1
        print('check_rust_bin_compat: ok %s (%s)' % (os.path.basename(b), summary))
    return 0


if __name__ == '__main__':
    sys.exit(main())
