"""Apply the release selection to the assembled client only. The overlay stays complete."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'server' / 'tools'))
import new_spells as NS  # noqa: E402

CATALOGS = (
    'game_chaosspells/spelldata.lua',
    'game_spellbook/spellpreview_data.lua',
    'game_spellranks/forms_data.lua',
    'game_spellranks/awakened_data.lua',
    'game_helperrotation/autorotation_data.lua',
)
# Generated records occupy one line. Rotation presets also pair each id with a creature count.
ROW = re.compile(r'^\s*(?:\{ id = |\[)(\d+)(?:,|\] = )')
PRESET = re.compile(r'spells = \{ ([\d, ]+) \}, creatures = \{ ([\d, ]+) \}')
EXTRAS = re.compile(r'(extras|ultimates) = \{ ([\d, ]+) \}')


def filter_catalog(text, disabled):
    def preset(match):
        spells, counts = (part.split(', ') for part in match.groups())
        if len(spells) != len(counts):
            raise ValueError('unpaired rotation preset')
        keep = [(sid, count) for sid, count in zip(spells, counts) if int(sid) not in disabled]
        return 'spells = { %s }, creatures = { %s }' % (
            ', '.join(s for s, _ in keep), ', '.join(c for _, c in keep))

    def extras(match):
        return '%s = { %s }' % (match[1], ', '.join(s for s in match[2].split(', ') if int(s) not in disabled))

    rows = []
    for line in text.splitlines(True):
        row = ROW.match(line)
        if row and int(row[1]) in disabled:
            continue
        rows.append(EXTRAS.sub(extras, PRESET.sub(preset, line)))
    return ''.join(rows)


def apply(modules, disabled):
    if disabled:
        for name in CATALOGS:
            path = modules / name
            text = filter_catalog(path.read_text(encoding='utf-8'), disabled)
            path.write_text(text, encoding='utf-8')


if __name__ == '__main__':
    apply(Path(sys.argv[1]), NS.disabled_ids(NS.disabled_lines()))
