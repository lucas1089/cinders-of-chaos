#!/usr/bin/env python3
"""The craft bar over the art the new spells send, with a versioned list of exceptions (gate F2, docs/FIGURAS_MAGIAS_F2.md).

    python3 -I new_spell_craft.py check                    # no pair: the list against the sent ids and the document
    python3 -I new_spell_craft.py live DAT SPR             # the pair: every sent figure passes craft_check or is on the list
    python3 -I new_spell_craft.py live DAT SPR --write     # the measured rows of the figures already on the list, and the document
    python3 -I new_spell_craft.py doc                      # writes the list's table into the document

The sent figures are the ids of server/data/lib/chaos_new_spell_pack_ids.lua (O993: the effects, every heading, the missiles), read
by craft_check.read_thing: every frame, the first frame with enough drawing, a missile in its eight directions, at most ALLOW rows off.

The list is art_import/new_spell_craft_exceptions.csv, one row a figure and failing direction (`dir` empty for an effect):
  kind, id, name, spell   the figure, its nsf_ name without the prefix, the spells that send it
  status                  accepted (the owner accepted the figure knowing it fails), review (under evaluation), pending
  swap                    the id that takes or took this one's place under the same name: the figure may be off the sent table
                          while that id is on it (never both). It lets the list hold before and after a swap is merged.
  off                     `metric=value` of each row off
`live` measures the sent and the listed figures and fails on: a figure that fails and is not listed; a listed one with another
failing direction, another metric or another value; a listed one, or a direction of it, that fails no more; an id no spell sends.
Being listed is not being accepted: only `accepted` rows are, the rest are printed as open. A new figure and a status are typed by
hand; --write never adds a figure. The list is of one pair (PAIR): `check` fails when client_pair.PAIR_ASSETS is another, and asks for a new measurement.
"""
import argparse
import csv
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'server', 'tools'))

LIST = os.path.join(HERE, 'art_import', 'new_spell_craft_exceptions.csv')
SENT = os.path.join(ROOT, 'server', 'data', 'lib', 'chaos_new_spell_pack_ids.lua')
DRAWN = os.path.join(ROOT, 'server', 'data', 'lib', 'chaos_new_spell_fx_ids.lua')
DOC = os.path.join(ROOT, 'docs', 'FIGURAS_MAGIAS_F2.md')
PAIR = 121
ALLOW = 3
FIELDS = ('kind', 'id', 'name', 'spell', 'status', 'swap', 'dir', 'off')
KINDS = {'effect': 'e', 'missile': 'm'}
STATUS = {'accepted': 'aceita pelo dono', 'review': 'em avaliação', 'pending': 'pendente'}
DIR_ORDER = ('', 'nw', 'n', 'ne', 'e', 'se', 's', 'sw', 'w')
DIR_PT = {'': '', 'nw': 'noroeste', 'n': 'norte', 'ne': 'nordeste', 'e': 'leste', 'se': 'sudeste', 's': 'sul', 'sw': 'sudoeste',
          'w': 'oeste'}
KIND_PT = {'effect': 'efeito', 'missile': 'míssil'}
BEGIN, END = '<!-- new_spell_craft.py: início da lista -->', '<!-- new_spell_craft.py: fim da lista -->'
EPS = 0.0015                       # the numbers are rounded to three places; another numpy may round the last one the other way


# ----------------------------------------------------------------------------------------------------------------- the inputs
def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def sent_ids(text):
    """{(kind, id): {names}} of the generated Lua table: effects, every heading of heads, missiles"""
    head, tail = text.split('\tmissiles = {', 1)
    out = {}
    for kind, part in (('effect', head), ('missile', tail)):
        name = None
        for line in part.splitlines():
            m = re.match(r'\t\tnsf_(\w+) = \{', line)
            if m:
                name = m.group(1)
            for i in re.findall(r'\bid = (\d+)', line):
                out.setdefault((kind, int(i)), set()).add(name)
    return out


def names_of(text):
    return set(re.findall(r'\bnsf_(\w+) = \{', text))


def parse_off(text):
    return {k: float(v) for k, v in (p.split('=') for p in text.split())}


def read_list(text):
    """({(kind, id): {name, spell, status, swap, dirs: {dir: {metric: value}}}}, [faults of the file])"""
    out, bad = {}, []
    rows = csv.DictReader(io.StringIO(text))
    if tuple(rows.fieldnames or ()) != FIELDS:
        return {}, ['the list has the columns %s, not %s' % (rows.fieldnames, ', '.join(FIELDS))]
    for r in rows:
        key = (r['kind'], int(r['id']))
        who = '%s %d' % key
        head = {k: r[k] for k in ('name', 'spell', 'status')}
        head['swap'] = int(r['swap']) if r['swap'] else None
        e = out.setdefault(key, dict(head, dirs={}))
        if any(e[k] != head[k] for k in head):
            bad.append('%s: two rows disagree on the name, spell, status or swap' % who)
        if r['kind'] not in KINDS or r['status'] not in STATUS or r['dir'] not in DIR_ORDER or not r['off']:
            bad.append('%s: unknown kind, status or direction, or nothing off' % who)
        if r['dir'] in e['dirs']:
            bad.append('%s: the direction %r twice' % (who, r['dir']))
        e['dirs'][r['dir']] = parse_off(r['off'])
    return out, bad


def number(v):
    return ('%.3f' % v).rstrip('0').rstrip('.')


def list_text(entries):
    f = io.StringIO()
    w = csv.writer(f, lineterminator='\n')
    w.writerow(FIELDS)
    for (kind, i), e in sorted(entries.items()):
        for d in sorted(e['dirs'], key=DIR_ORDER.index):
            w.writerow((kind, i, e['name'], e['spell'], e['status'], e['swap'] or '', d,
                        ' '.join('%s=%s' % (k, number(v)) for k, v in sorted(e['dirs'][d].items()))))
    return f.getvalue()


# --------------------------------------------------------------------------------------------------------------------- rules
def on_table(entries, sent):
    """what the sent table says of the list: a listed id is sent under its name, or its swap is (one of the two, never both)"""
    bad = []
    for (kind, i), e in sorted(entries.items()):
        who = '%s %d %s' % (kind, i, e['name'])
        here = e['name'] in sent.get((kind, i), ())
        other = e['swap'] is not None and e['name'] in sent.get((kind, e['swap']), ())
        if here and other:
            bad.append('%s: sent together with its swap %d' % (who, e['swap']))
        elif not here and not other:
            bad.append('%s: stale, no new spell sends it' % who)
    return bad


def compare(entries, sent, measured):
    """the faults of a measurement {(kind, id): {dir: {metric: value}} of the directions that fail} against the list"""
    bad = on_table(entries, sent)
    for key in sorted(set(sent) | set(entries)):
        who = '%s %d' % key
        if key not in measured:
            bad.append('%s: not measured' % who)
            continue
        got, e = measured[key], entries.get(key)
        if e is None:
            for d in got:
                bad.append('%s%s: fails and is not on the list: %s' % (who, d and ' ' + d, ' '.join(sorted(got[d]))))
            continue
        for d in sorted(set(got) | set(e['dirs']), key=DIR_ORDER.index):
            at = '%s %s%s' % (who, e['name'], d and ' ' + d)
            new, old = got.get(d), e['dirs'].get(d)
            if new is None:
                bad.append('%s: listed and fails no more, take the row off the list' % at)
            elif old is None:
                bad.append('%s: a new failing direction: %s' % (at, ' '.join(sorted(new))))
            elif set(new) != set(old):
                bad.append('%s: other metrics off: new %s, gone %s' % (at, ' '.join(sorted(set(new) - set(old))) or '-',
                                                                       ' '.join(sorted(set(old) - set(new))) or '-'))
            else:
                bad += ['%s: %s was %s and is %s' % (at, m, number(old[m]), number(new[m]))
                        for m in sorted(new) if abs(new[m] - old[m]) > EPS]
    return bad


def counts(entries, sent):
    """{status: sent figures of the list}"""
    return {s: sum(1 for k, e in entries.items() if k in sent and e['status'] == s) for s in STATUS}


# ------------------------------------------------------------------------------------------------------------------ document
def table(entries):
    """the list as the document shows it; nothing of it depends on the sent table, so a merged swap leaves it as it is"""
    out = ['| Figura | Magia | Situação | Medidas fora da faixa |', '|---|---|---|---|']
    for (kind, i), e in sorted(entries.items()):
        by = {}
        for d in sorted(e['dirs'], key=DIR_ORDER.index):
            t = ', '.join('`%s` %s' % (m, number(v).replace('.', ',')) for m, v in sorted(e['dirs'][d].items()))
            by.setdefault(t, []).append(DIR_PT[d])
        cell = '; '.join(('%s: %s' % (', '.join(ds), t)) if ds != [''] else t for t, ds in by.items())
        state = STATUS[e['status']] + (', par de troca do %d' % e['swap'] if e['swap'] else '')
        out.append('| %s %d `%s` | %s | %s | %s |' % (KIND_PT[kind], i, e['name'], e['spell'], state, cell))
    return '\n'.join(out)


def in_doc(doc, entries):
    if doc.count(BEGIN) != 1 or doc.count(END) != 1:
        raise SystemExit('the document has no single pair of list marks')
    a, rest = doc.split(BEGIN)
    return a + BEGIN + '\n' + table(entries) + '\n' + END + rest.split(END)[1]


def explained(doc):
    """the figures with a reason outside the generated table: rows `| efeito 7503 ...` / `| míssil 330 ...`"""
    a, rest = doc.split(BEGIN)
    text = a + rest.split(END)[1]
    back = {v: k for k, v in KIND_PT.items()}
    return {(back[k], int(i)) for k, i in re.findall(r'^\| (efeito|míssil) (\d+)\b', text, re.M)}


def doc_faults(doc, entries):
    bad = []
    if in_doc(doc, entries) != doc:
        bad.append("the document's table is not the list: run new_spell_craft.py doc")
    why = explained(doc)
    bad += ['%s %d: on the list, no reason in the document' % k for k in sorted(set(entries) - why)]
    bad += ['%s %d: a reason in the document, not on the list' % k for k in sorted(why - set(entries))]
    return bad


# ----------------------------------------------------------------------------------------------------------------------- run
def static():
    """(entries, sent, faults) of what the repository alone can say"""
    import client_pair
    entries, bad = read_list(read(LIST))
    sent = sent_ids(read(SENT))
    if list_text(entries) != read(LIST):
        bad.append('the list is not in its written order and form')
    if client_pair.PAIR_ASSETS != PAIR:
        bad.append('the shipped pair is %d and the list was measured on pair %d: measure again and set PAIR'
                   % (client_pair.PAIR_ASSETS, PAIR))
    loose = names_of(read(DRAWN)) - {n for v in sent.values() for n in v}
    if loose:
        bad.append('names that send the code art and are not measured: %s' % ', '.join(sorted(loose)))
    return entries, sent, bad + on_table(entries, sent) + doc_faults(read(DOC), entries)


def measure(dat, spr, keys, bar):
    import craft_check as CC
    out = {}
    for kind, i in keys:
        got = {}
        for r in CC.read_thing(dat, spr, KINDS[kind], i):
            if r['metrics'] is None:
                got[r['dir']] = {'empty': 0.0}
                continue
            off = {m: float(v) for m, v, _lo, _hi, ok, _fix in CC.check(r['metrics'], r['kind'], bar) if not ok}
            if len(off) > ALLOW:
                got[r['dir']] = off
        out[(kind, i)] = got
    return out


def verdict(bad, entries, sent, what):
    for b in bad:
        print('FAIL  ' + b)
    n = counts(entries, sent)
    print('new spell craft (%s): %d sent figures, %d on the list: accepted by the owner %d, under evaluation %d, pending %d: %s'
          % (what, len(sent), sum(n.values()), n['accepted'], n['review'], n['pending'], 'NOT OK' if bad else 'ok'))
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('check')
    sub.add_parser('doc')
    p = sub.add_parser('live')
    p.add_argument('dat')
    p.add_argument('spr')
    p.add_argument('--write', action='store_true')
    a = ap.parse_args(argv)
    if a.cmd == 'doc':
        text = in_doc(read(DOC), read_list(read(LIST))[0])
        with open(DOC, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
        return 0
    if a.cmd == 'check':
        entries, sent, bad = static()
        return verdict(bad, entries, sent, 'list, sent ids and document; no pair read')
    import craft_check as CC
    import datspr
    entries, bad = read_list(read(LIST))
    sent = sent_ids(read(SENT))
    measured = measure(datspr.Dat(a.dat), datspr.Spr(a.spr), sorted(set(sent) | set(entries)), CC.load_bar())
    if a.write:
        for k, e in list(entries.items()):
            e['dirs'] = measured[k]
            if not e['dirs']:
                del entries[k]
        with open(LIST, 'w', encoding='utf-8', newline='\n') as f:
            f.write(list_text(entries))
        main(['doc'])
    return verdict(bad + compare(entries, sent, measured), entries, sent, 'measured on the pair')


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main())
