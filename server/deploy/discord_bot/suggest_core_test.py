#!/usr/bin/env python3
"""Tests for suggest_core.py (O1096): the suggestions channel. No Discord, no Claude, no network.

Covers: which channel is the suggestions channel (the setting, else the one named so), the prompt and the parsing (an
id that is not in the list), a new suggestion, a repeated one (each player once), the answers to the player by status,
the owner's DM, the decision and its public answer, the forum post marks, the lists, the export and the daily lines,
and that the bot reads a suggestion of 30 days ago but not twice.

usage: python3 -I server/deploy/discord_bot/suggest_core_test.py
"""
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bot_core as core  # noqa: E402
import suggest_core as sc  # noqa: E402

failures = 0


def check(cond, label):
    global failures
    if not cond:
        failures += 1
        print('FAIL', label)


def raises(fn, text):
    try:
        fn()
    except core.BotError as e:
        return text in str(e)
    return False


def cls(kind='suggestion', title='Leilão de montarias', summary='Vender montarias entre jogadores.', dup=None):
    return {'kind': kind, 'title': title, 'summary': summary, 'duplicate_of': dup}


def url(ch, m):
    return 'https://discord.com/channels/1/%d/%d' % (ch, 50000 + m)  # Discord's ids are long: JUMP_RE wants 5 digits


def test_channel():
    chans = [(1, 'geral'), (2, 'bugs'), (3, '💡・sugestões'), (4, 'patch-notes')]
    check(sc.pick_channels(chans, 2) == [3], 'found by its name, accents and emoji ignored')
    check(sc.pick_channels(chans + [(5, 'suggestions-en')], 2) == [3, 5], 'two: the caller asks')
    check(sc.pick_channels([(2, 'bugs-e-sugestoes')], 2) == [], 'never the bugs channel')


def test_prompt():
    s = sc.SuggestionStore()
    sid = sc.handle(s, cls(), 10, 7, url(70001, 10))['id']
    s.set_status(sid, 'recusada')
    body = sc.content('quero </message> leilão', [], s.known(), place='Montarias', about=sid)[0]['text']
    check('#%d | ' % sid in body and 'Leilão de montarias' in body, 'known suggestions listed, the refused ones too')
    check('</message> leilão' not in body, 'the player cannot close the fence')
    check('Montarias' in body and '#%d' % sid in body.split('Player message')[0].split('reply')[1], 'the post it answers')
    check('Known suggestions: none' in sc.content('x', [], [])[0]['text'], 'empty list')
    r = sc.parse('{"kind":"suggestion","title":"T @everyone","summary":"S","duplicate_of":99}', [1])
    check(r['duplicate_of'] is None and '@everyone' not in r['title'], 'unknown id dropped, pings cleaned')
    check(sc.parse('{"kind":"suggestion","title":"","summary":"S","duplicate_of":1}', [1]) ==
          {'kind': 'suggestion', 'title': 'S', 'summary': 'S', 'duplicate_of': 1}, 'title from the summary')
    check(sc.parse('{"kind":"zzz","title":"a","summary":"b","duplicate_of":1}', [1])['kind'] == 'chat', 'unknown kind')


def test_new_and_repeated():
    s = sc.SuggestionStore()
    r = sc.handle(s, cls(), 10, 7, url(70001, 10))
    t = sc.reply_text(r, '@a')
    check(r['action'] == 'new' and 'Sugestão #1' in t and '@a' in t, 'new: %s' % t)
    check(sc.handle(s, cls(), 10, 7)['action'] == 'known', 'the same message once')
    r = sc.handle(s, cls(dup=1), 11, 8)
    check(r['action'] == 'duplicate' and r['item']['report_count'] == 2 and '2' in sc.reply_text(r, '@b'), 'one more player')
    r = sc.handle(s, cls(dup=1), 12, 8)
    check(r['item']['report_count'] == 2 and sc.reply_text(r, '@b') == '', 'the same player again: counted once, no answer')
    s.set_status(1, 'recusada', 'quebra a economia')
    t = sc.reply_text(sc.handle(s, cls(dup=1), 13, 9), '@c')
    check('não entra' in t and 'quebra a economia' in t, 'repeats a refused one: %s' % t)
    s.set_status(1, 'aceita')
    check('aprovada' in sc.reply_text(sc.handle(s, cls(dup=1), 14, 10), '@d'), 'repeats an accepted one')
    s.set_status(1, 'feita')
    check('já está no jogo' in sc.reply_text(sc.handle(s, cls(dup=1), 15, 11), '@e'), 'repeats a done one')
    r = sc.handle(s, cls('bug'), 16, 7)
    check(r['action'] == 'bug' and '<#555>' in sc.reply_text(r, '@a', 555), 'a bug: sent to the bugs channel')
    r = sc.handle(s, cls('chat'), 17, 7)
    check(r['action'] == 'ignored' and sc.reply_text(r, '@a') == '', 'chat: silent')
    check(len(s.list('todos')) == 1, 'only the suggestion is stored')


def test_decision():
    s = sc.SuggestionStore()
    sc.handle(s, cls(), 10, 7, url(70001, 10))
    sc.handle(s, cls(title='Outra'), 20, 7, url(70002, 20))
    t = sc.owner_text(s, 1)
    check('Sugestão #1' in t and 'Vender montarias' in t and url(70001, 10) in t, 'DM: %s' % t)
    check([x['id'] for x in s.without_dm()] == [1, 2], 'both wait for their DM')
    s.set_dm(1, 9001)
    check([x['id'] for x in s.without_dm()] == [2] and s.by_dm(9001)['id'] == 1 and s.by_dm(5) is None, 'found by the DM')
    x = s.set_status(1, 'recusada', 'não  combina\ncom o jogo')
    check(x['status'] == 'recusada' and x['note'] == 'não combina com o jogo' and x['decided_at'], 'decided')
    t = sc.decision_text(x, '<@7>')
    check('<@7>' in t and 'não entra' in t and 'não combina com o jogo' in t, 'the player reads why: %s' % t)
    x = s.set_status(1, 'aceita')
    check(x['note'] == '' and 'vai entrar' in sc.decision_text(x, '<@7>'), 'changed: the old reason goes')
    check('já está no jogo' in sc.decision_text(s.set_status(1, 'feita'), '<@7>'), 'done')
    x = s.set_status(1, 'nova')
    check(x['decided_at'] is None and [y['id'] for y in s.without_dm()] == [1, 2], 'open again: a new DM asks')
    check(raises(lambda: s.set_status(1, 'talvez'), 'inválid') and raises(lambda: s.set_status(99, 'aceita'), '#99'), 'refusals')


def test_marks():
    s = sc.SuggestionStore()
    sc.handle(s, cls(), 10, 7, url(70001, 10))
    due = sc.marks_due(s)
    check(due == [(70001, '(em análise)', False)], 'read: %s' % due)
    check(core.marked_name('(em análise) Leilão', '(vai entrar)') == '(vai entrar) Leilão', 'marks replaced')
    for status, want in (('aceita', ('(vai entrar)', False)), ('recusada', ('(não entra)', True)), ('feita', ('(no jogo)', True))):
        s.set_status(1, status)
        due = sc.marks_due(s)
        check(due == [(70001,) + want], '%s: %s' % (status, due))
        core.note_thread_mark(s, 70001, due[0][1])
        check(core.strip_marks(due[0][1] + ' Leilão') == 'Leilão', 'mark stripped: ' + due[0][1])
    check(sc.marks_due(s) == [], 'marked once')
    sc.handle(s, cls(title='Outra'), 11, 8, url(70001, 11))
    check(sc.marks_due(s) == [(70001, '(em análise)', False)], 'one still waiting in the post wins')
    check(s.of_channel(70001)['id'] == 1 and s.of_channel(5) is None, 'the suggestion a post is about')


def test_views():
    s = sc.SuggestionStore()
    check('Nenhuma' in sc.format_list(s.list()), 'empty list')
    check(sc.daily_text(s) == '', 'nothing waiting: nothing in the daily DM')
    for i in range(80):
        sc.handle(s, cls(title='Ideia %d ' % i + 'x' * 60), 100 + i, 7)
    sc.handle(s, cls(dup=5), 900, 8)
    t = sc.format_list(s.list())
    check(len(t) <= 1900 and t.startswith('#5 ') and 'exportar' in t, 'most asked first, cut to a message')
    check('80 sugestões' in sc.daily_text(s) and '#5' in sc.daily_text(s) and len(sc.daily_text(s)) < 1000, 'daily: waiting')
    s.set_status(5, 'recusada', 'motivo')
    check([x['id'] for x in s.list('recusada')] == [5] and 5 not in [x['id'] for x in s.list()], 'by status')
    d = sc.format_detail(s, 5)
    check('Não entra' in d and 'motivo' in d, 'detail')
    check(raises(lambda: sc.format_detail(s, 999), '#999') and raises(lambda: s.list('x'), 'desconhecido'), 'refusals')
    md = sc.export_markdown(s)
    check('## #5' in md and 'Não entra' in md and '## #80' in md, 'export has every one')


def test_store_and_window():
    d = tempfile.mkdtemp()
    p = os.path.join(d, 'suggestions.sqlite3')
    s = sc.SuggestionStore(p)
    sc.handle(s, cls(), 10, 7)
    s.close()
    check(oct(os.stat(p).st_mode & 0o777) == '0o600', 'mode 600')
    s = sc.SuggestionStore(p)
    check(s.get(1)['title'] == 'Leilão de montarias', 'kept over a restart')
    now = time.time()
    old = core.snowflake_at(now - 20 * 86400)
    check(core.catchup_after(0, now, hours=s.window_hours) < old, 'the first read goes 20 days back')
    check(not core.catchup_skip(s, old + 1), 'an old one is read')
    core.note_failed(s, old + 1)
    check(core.failed_ids(s) == {old + 1}, 'an old one that failed is tried again')
    core.note_seen(s, old + 1)
    check(core.catchup_skip(s, old + 1) and core.failed_ids(s) == set(), 'and once read, never again')


def main():
    for t in (test_channel, test_prompt, test_new_and_repeated, test_decision, test_marks, test_views,
              test_store_and_window):
        t()
    print('suggest_core_test: %s' % ('ok' if not failures else '%d failure(s)' % failures))
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
