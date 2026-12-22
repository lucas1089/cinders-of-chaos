"""Remove native cave spawns before starting the disposable new-spell server."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET


def isolate(world, origin):
    x, y, z = map(int, origin.split(','))
    removed = 0
    for path in world.glob('*-spawn.xml'):
        tree = ET.parse(path)
        changed = False
        for spawn in tree.findall('spawn'):
            if abs(int(spawn.attrib['centerz']) - z) > 2:
                continue
            for mob in spawn.findall('monster'):
                dx = int(spawn.attrib['centerx']) + int(mob.get('x', 0)) - x
                dy = int(spawn.attrib['centery']) + int(mob.get('y', 0)) - y
                if max(abs(dx), abs(dy)) <= 32:
                    spawn.remove(mob)
                    changed = True
                    removed += 1
            if not len(spawn):
                tree.getroot().remove(spawn)
        if changed:
            tree.write(path, encoding='utf-8', xml_declaration=True)
    if not removed:
        raise ValueError('no native spawns found around the film stage')
    return removed


if __name__ == '__main__':
    print('Film stage removed %d native spawns' % isolate(Path(sys.argv[1]), sys.argv[2]))
