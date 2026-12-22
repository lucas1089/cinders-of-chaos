"""Cross-check the disposable server's finished casts against the film."""
import re
import sys
from pathlib import Path


def verify(client, server):
    casts = list(map(int, re.findall(r'spelltour: cast (\d+) ', client)))
    packets = list(map(int, re.findall(r'spelltour: confirmed (\d+) cooldown [1-9]\d*', client)))
    rows = [tuple(map(int, row)) for row in re.findall(
        r'\[showcase cast\] (\d+) (\d+) (\d+) (\d+) (\d+) (\d+)', server)]
    if not casts or casts[0] != 248 or casts != packets or casts != [r[0] for r in rows]:
        raise ValueError(f'cast/packet/server mismatch: {casts}, {packets}, {rows}')
    expected = []
    for sid in range(301, 310):
        if 306 <= sid <= 308:
            expected.extend([(sid, 0, 0, 0, 0)] * 2)
        else:
            awake = int(sid in (301, 303, 309))
            expected.extend((sid, 20, first, 0, 0) for first in (0, 1, 2))
            expected.append((sid, 20, 2, awake, awake))
    actual = []
    for sid, wolves, *state in rows:
        if sid in (248, 301, 303) and not wolves:
            raise ValueError(f'no live wolf for {sid}')
        if sid != 248:
            actual.append((sid, *state))
    if actual != expected:
        raise ValueError(f'incomplete script or wrong spell state: {actual}')
    return rows


if __name__ == '__main__':
    try:
        for row in verify(*(Path(f).read_text(errors='replace') for f in sys.argv[1:])):
            print('  cast %d wolves %d rank %d forms %d/%d awake %d' % row)
    except ValueError as error:
        print(error)
        sys.exit(1)
