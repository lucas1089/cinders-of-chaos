#!/usr/bin/env python3
"""Unit tests for check_rust_bin_compat.py and windows-package.yml Rust prebuilt packaging (O1304)."""
import os
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
WORKFLOW = os.path.join(ROOT, '.github', 'workflows', 'windows-package.yml')

sys.path.insert(0, HERE)
import check_rust_bin_compat as compat  # noqa: E402


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)


def test_glibc_version_parsing_and_limits():
    sample_2204 = (
        "  0x0020:   Name: GLIBC_2.34  Flags: none  Version: 5\n"
        "  0x0030:   Name: GLIBC_2.35  Flags: none  Version: 6\n"
        "  0x0040:   Name: GLIBC_2.2.5  Flags: none  Version: 2\n"
    )
    vers = compat.parse_glibc_versions(sample_2204)
    check(vers == [(2, 2, 5), (2, 34, 0), (2, 35, 0)], 'unexpected versions: %r' % (vers,))
    highest = compat.check_glibc_limit('wsbridge-rs', sample_2204, compat.parse_version('2.39'))
    check(highest == (2, 35, 0), 'expected highest 2.35: %r' % (highest,))

    # Rejects binary requiring GLIBC newer than Ubuntu 24.04 (2.39)
    sample_too_new = "  0x0020:   Name: GLIBC_2.40  Flags: none  Version: 7\n"
    failed = False
    try:
        compat.check_glibc_limit('wsbridge-rs', sample_too_new, compat.parse_version('2.39'))
    except ValueError as exc:
        failed = 'GLIBC_2.40' in str(exc)
    check(failed, 'must refuse GLIBC_2.40 when max is 2.39')


def test_ldd_and_elf_checks():
    check(compat.check_ldd_output('bin', 1, '\tnot a dynamic executable\n') is True, 'musl/static must pass')
    check(compat.check_ldd_output('bin', 0, '\tstatically linked\n') is True, 'statically linked must pass')
    check(compat.check_ldd_output('bin', 0, '\tlibc.so.6 => /lib/x86_64-linux-gnu/libc.so.6\n') is False, 'dynamic ok')
    failed = False
    try:
        compat.check_ldd_output('bin', 0, '\tlibfoo.so.1 => not found\n')
    except ValueError as exc:
        failed = 'missing shared libraries' in str(exc)
    check(failed, 'must refuse missing shared library')

    with tempfile.TemporaryDirectory() as tmp:
        good = os.path.join(tmp, 'good.elf')
        with open(good, 'wb') as f:
            f.write(b'\x7fELF' + bytes([2, 1, 1, 0]) + b'\x00' * 8 + struct.pack('<HH', 3, 62))
        compat.check_elf_x86_64(good)

        bad = os.path.join(tmp, 'arm.elf')
        with open(bad, 'wb') as f:
            f.write(b'\x7fELF' + bytes([2, 1, 1, 0]) + b'\x00' * 8 + struct.pack('<HH', 3, 183))
        refused = False
        try:
            compat.check_elf_x86_64(bad)
        except ValueError:
            refused = True
        check(refused, 'must refuse non-x86_64 ELF')


def test_windows_package_workflow_invariants():
    txt = open(WORKFLOW, encoding='utf-8').read()
    for needle, label in (
        ('wsbridge-rs/build.sh "$RUNNER_TEMP/wsbridge-rs-linux-x86_64"', 'builds wsbridge-rs'),
        ('clientservices-rs/build.sh "$RUNNER_TEMP/clientservices-rs-linux-x86_64"', 'builds clientservices-rs'),
        ('check_rust_bin_compat.py', 'checks Ubuntu 24.04 glibc compatibility'),
        ('wsbridge-rs-linux-x86_64.sha256', 'writes/uploads wsbridge-rs sha256'),
        ('clientservices-rs-linux-x86_64.sha256', 'writes/uploads clientservices-rs sha256'),
        ('line wsbridge-rs-linux-x86_64', 'documents wsbridge-rs in release notes'),
        ('line clientservices-rs-linux-x86_64', 'documents clientservices-rs in release notes'),
    ):
        check(needle in txt, 'windows-package.yml missing %s (%s)' % (label, needle))


def main():
    test_glibc_version_parsing_and_limits()
    test_ldd_and_elf_checks()
    test_windows_package_workflow_invariants()
    print('check_rust_bin_compat_test: ok')


if __name__ == '__main__':
    main()
