#!/usr/bin/env python3
"""bot.py handle_report and catch_up with stand-ins for discord.py and anthropic (python3 -I bot_test.py; no network,
no Discord). Audit 2026-12-19: a message counted as seen before Claude classified it, so a report sent while the Claude
API was down was never read again. Now: seen only once classified or skipped on purpose; a failed one is kept and the
catch-up reads it again, then it is classified once."""
import asyncio
import os
import sys
import tempfile
import types
from types import SimpleNamespace as NS

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


class _Any:
    """Anything: attribute, call, decorator, base class."""
    def __init__(self, *a, **k):
        pass

    def __getattr__(self, name):
        return _Any()

    def __call__(self, *a, **k):
        if len(a) == 1 and callable(a[0]) and not k:
            return a[0]
        return _Any()


def _module(name, **attrs):
    m = types.ModuleType(name)
    m.__getattr__ = lambda n: _Any()
    for k, v in attrs.items():
        setattr(m, k, v)
    return m


class _Base:
    def __init__(self, *a, **k):
        pass

    def add_item(self, item):
        pass

    def __init_subclass__(cls, **k):
        pass


class Thread:
    """A forum post: edit like discord.py (returns the thread), refused while archived unless archived=False."""
    def __init__(self, tid=0, name='', parent_id=0, archived=False):
        self.id, self.name, self.parent_id, self.archived, self.edits = tid, name, parent_id, archived, []

    async def edit(self, **kw):
        if self.archived and kw.get('archived') is not False:
            raise HTTPException('archived')
        self.edits.append(kw)
        self.name = kw.get('name', self.name)
        self.archived = kw.get('archived', self.archived)
        return self


class ForumChannel:
    def __init__(self, cid=0, name='', threads=()):
        self.id, self.name, self.threads = cid, name, list(threads)

    async def archived_threads(self, limit):
        for t in ():
            yield t


class TextChannel:
    def __init__(self, cid=0, name=''):
        self.id, self.name = cid, name


class HTTPException(Exception):
    pass


class NotFound(HTTPException):
    pass


ui = _module('discord.ui', View=_Base, Modal=_Base, button=lambda *a, **k: (lambda f: f))
app_commands = _module('discord.app_commands')
discord = _module('discord', Client=_Base, ui=ui, app_commands=app_commands, Thread=Thread, ForumChannel=ForumChannel,
                  TextChannel=TextChannel,
                  HTTPException=HTTPException, Forbidden=HTTPException, NotFound=NotFound, Object=lambda id: NS(id=id))
sys.modules.update({'discord': discord, 'discord.ui': ui, 'discord.app_commands': app_commands})


class BadRequestError(Exception):
    pass


sys.modules['anthropic'] = _module('anthropic', BadRequestError=BadRequestError)
sys.modules.setdefault('claude_client', _module('claude_client', ClaudeClient=_Base))

import bot  # noqa: E402
import bot_core as core  # noqa: E402
import suggest_core as sc  # noqa: E402

fails = 0


def check(ok, what):
    global fails
    if not ok:
        fails += 1
        print('FAIL', what)


class Claude:
    def __init__(self):
        self.down, self.calls = True, 0

    async def classify(self, text, images, open_bugs, history, tz):
        self.calls += 1
        if self.down:
            raise ConnectionError('the API is down')
        return {'kind': 'bug', 'title': 'Baú não abre', 'summary': 's', 'severity': 'baixo', 'repro_steps': [],
                'duplicate_of': None}


class Msg:
    def __init__(self, mid, content):
        self.id, self.content, self.channel = mid, content, NS(id=5)
        self.author = NS(id=9, bot=False, mention='@p')
        self.attachments, self.embeds, self.jump_url, self.replies = [], [], 'https://x/%d' % mid, []

    async def add_reaction(self, e):
        pass

    async def reply(self, text, **k):
        self.replies.append(text)


class Source:
    def __init__(self, msgs):
        self.msgs = msgs

    async def _gen(self, after):
        for m in self.msgs:
            if m.id > after.id:
                yield m

    def history(self, after, oldest_first, limit):
        return self._gen(after)


def fake_bot(store, claude, channel):
    async def nothing(*a, **k):
        return None
    b = object.__new__(bot.BugBot)
    vars(b).update(store=store, suggest=sc.SuggestionStore(), claude=claude, user=NS(id=1), tz=None, ignored_seen={},
                   cfg=NS(bugs_channel_id=5, suggestions_channel_id=None, owner_id=77, admin_role_id=None),
                   suggest_channel_id=None, lock=asyncio.Lock(), catch_lock=asyncio.Lock(), dm_lock=asyncio.Lock(),
                   limiter=core.RateLimiter(100), reading=set(), get_channel=lambda cid: channel, warn_failure=nothing,
                   dm_owner=nothing, bot_role_ids=lambda m: [])

    async def read_shots(mid, atts, urls, room):
        return [], 0
    b.read_shots = read_shots
    return b


async def scenario():
    store, claude = core.Store(), Claude()
    base = core.snowflake_at(__import__('time').time() - 3600)
    m1, m2 = Msg(base + 10, 'o baú do templo não abre quando clico'), Msg(base + 20, 'ok')
    m3 = Msg(base + 30, 'a loja trava ao vender poções')
    ch = Source([m1, m2, m3])
    b = fake_bot(store, claude, ch)
    await b.handle_report(m1)                       # Claude down
    await b.handle_report(m2)                       # too short: skipped on purpose
    check(core.failed_ids(store) == {m1.id}, 'the failed report is kept: %s' % core.failed_ids(store))
    check(int(store.meta_get(core.LAST_SEEN_KEY, 0)) == m2.id, 'the skipped one counts as seen')
    check(not core.already_handled(store, m1.id) and claude.calls == 1, 'no report stored while Claude is down')
    claude.down = False
    await b.handle_report(m3)                       # Claude back: a later report passes it
    check(int(store.meta_get(core.LAST_SEEN_KEY, 0)) == m3.id, 'last seen moves past the failed one')
    calls = claude.calls
    await bot.BugBot.catch_up(b)                    # the restart or the retry loop
    check(core.already_handled(store, m1.id) and m1.replies, 'the failed report is read again and answered')
    check(claude.calls == calls + 1, 'only the failed one is classified again (%d calls)' % (claude.calls - calls))
    check(core.failed_ids(store) == set(), 'nothing left to retry')
    calls = claude.calls
    await bot.BugBot.catch_up(b)
    check(claude.calls == calls and len(m1.replies) == 1, 'a second catch-up reads nothing again')

    # a message that always fails (a permanent error): tried FAILED_TRIES times in all, then given up
    claude.down = True
    m4 = Msg(base + 40, 'o portal do ato dois some depois do chefe')
    ch.msgs.append(m4)
    await b.handle_report(m4)
    for _ in range(core.FAILED_TRIES + 3):          # restarts and retry rounds
        await bot.BugBot.catch_up(b)
    check(claude.calls == calls + core.FAILED_TRIES, 'a permanent failure is tried %d times, not for ever (%d)'
          % (core.FAILED_TRIES, claude.calls - calls))
    check(core.failed_ids(store) == set(), 'nothing keeps the retry loop going')


async def restart_while_reading():
    """A restart in the middle of a classification: the report is read again, although a later short message moved the
    last seen id. A live message the catch-up finds too is read once."""
    base = core.snowflake_at(__import__('time').time() - 3600)
    m1, m2 = Msg(base + 10, 'o baú do templo não abre quando clico'), Msg(base + 20, 'ok')
    ch, store, gate = Source([m1, m2]), core.Store(), asyncio.Event()

    class Slow(Claude):
        async def classify(self, *a):
            await gate.wait()
            return await Claude.classify(self, *a)
    slow = Slow()
    slow.down = False
    b = fake_bot(store, slow, ch)
    task = asyncio.ensure_future(b.handle_report(m1))
    await asyncio.sleep(0)
    await b.handle_report(m2)
    task.cancel()                                   # the bot stops here
    await asyncio.gather(task, return_exceptions=True)
    check(int(store.meta_get(core.LAST_SEEN_KEY, 0)) == m2.id and not core.already_handled(store, m1.id),
          'stopped: the later message is seen, the report is not stored')
    claude = Claude()
    claude.down = False
    b = fake_bot(store, claude, ch)
    await b.catch_up()
    check(core.already_handled(store, m1.id) and claude.calls == 1 and core.failed_ids(store) == set(),
          'after the restart the report is read (%d calls)' % claude.calls)

    m3 = Msg(base + 30, 'a loja trava ao vender poções')
    ch.msgs.append(m3)
    slow.calls = 0
    b = fake_bot(store, slow, ch)
    task = asyncio.ensure_future(b.handle_report(m3))
    await asyncio.sleep(0)
    back = asyncio.ensure_future(b.catch_up())
    await asyncio.sleep(0)
    gate.set()
    await asyncio.gather(task, back)
    check(slow.calls == 1 and len(m3.replies) == 1, 'read live and by the catch-up at once: one call (%d)' % slow.calls)


async def outage_over_the_limit():
    """Hours of one player's reports are read in one minute at the start: the hourly limit is for live messages only."""
    base = core.snowflake_at(__import__('time').time() - 4 * 3600)
    msgs = [Msg(base + 10 * i, 'o baú número %d do templo não abre' % i) for i in range(1, 26)]
    store, claude = core.Store(), Claude()
    claude.down = False
    b = fake_bot(store, claude, Source(msgs))
    b.limiter = core.RateLimiter(20)
    await b.catch_up()
    check(all(core.already_handled(store, m.id) for m in msgs), 'the catch-up stores all 25 (%d calls)' % claude.calls)
    live = [Msg(base + 1000 + i, 'a loja trava ao vender poções %d' % i) for i in range(25)]
    for m in live:
        await b.handle_report(m)
    check(sum(core.already_handled(store, m.id) for m in live) == 20, 'live the limit still holds')


async def publish_twice():
    """Publicar, then Publicar, Editar and Cancelar while the translation runs: one post, one record, no swap."""
    pt = core.parse_hand_written('Patch', {'new': 'Baú novo', 'changes': '', 'fixes': '', 'balance': ''})
    gate, posts = asyncio.Event(), []

    class Translator(Claude):
        async def translate_patch(self, notes):
            self.calls += 1
            await gate.wait()
            return notes

    class PatchChannel:
        fail = 0

        async def send(self, text='', embeds=None, **k):
            if PatchChannel.fail and len(posts) == PatchChannel.fail:
                PatchChannel.fail = 0
                raise HTTPException('down')
            posts.append(text or embeds)
    with tempfile.TemporaryDirectory() as tmp:
        store, claude = core.Store(), Translator()
        b = fake_bot(store, claude, PatchChannel())
        b.cfg.patch_channel_id, b.cfg.patchnotes_dir = 8, tmp
        plain, core.render_plain = core.render_plain, lambda *a: ['um', 'dois', 'três']
        dis, bot.post_of = bot.post_of, lambda s: []
        embed_ok = NS(guild=NS(me=1), permissions_for=lambda me: NS(embed_links=False))
        PatchChannel.guild, PatchChannel.permissions_for = embed_ok.guild, lambda self, me: NS(embed_links=False)
        try:
            s = bot.PatchSession('1.0', '2026-12-26', pt, None, [])
            view = object.__new__(bot.PatchView)
            view.bot, view.session, stops = b, s, []
            view.stop = lambda: stops.append(1)

            def click():
                i = Interaction(1)
                i.edits = []

                async def edit(**k):
                    i.edits.append(k.get('content'))
                i.edit_original_response = i.response.edit_message = edit
                return i
            clicks = [click() for _ in range(4)]
            PatchChannel.fail = 2                    # the third message fails the first time
            first = asyncio.ensure_future(view.publish(clicks[0], None))
            await asyncio.sleep(0)
            await view.publish(clicks[1], None)
            await view.edit(clicks[2], None)
            await view.cancel(clicks[3], None)
            check(all('sendo publicado' in ' '.join(c.log) for c in clicks[1:]) and clicks[2].modal is None and not stops,
                  'while it publishes the buttons answer so: %s' % [c.log for c in clicks])
            gate.set()
            await first
            check(posts == ['um', 'dois'] and not s.publishing and 'só o resto' in clicks[0].log[0],
                  'an error after two messages: said, and open again: %s %s' % (posts, clicks[0].log))
            again = click()
            await view.publish(again, None)
            check(posts == ['um', 'dois', 'três'] and claude.calls == 1 and again.edits and stops == [1],
                  'the second try sends only the rest: %s' % posts)
            late = click()
            await view.publish(late, None)
            check(len(posts) == 3 and store.db.execute('SELECT COUNT(*) FROM patches').fetchone()[0] == 1
                  and len(os.listdir(tmp)) == 2, 'one patch row, two note files: %s' % os.listdir(tmp))
        finally:
            core.render_plain, bot.post_of = plain, dis


async def marks():
    """Forum posts of a bug: "(em análise)" when read, "(resolvido)" and archived when Corrigido, back when reopened."""
    store, claude = core.Store(), Claude()
    claude.down = False
    post = Thread(700007, 'Baú do templo não abre', parent_id=5)
    chans = {700007: post, 500005: NS(id=500005)}
    b = fake_bot(store, claude, None)
    b.get_channel = lambda cid: chans.get(cid)

    async def fetch_channel(cid):
        raise NotFound('gone')
    b.fetch_channel = fetch_channel
    m = Msg(700007, 'o baú do templo não abre quando clico')
    m.channel, m.jump_url = post, 'https://discord.com/channels/1/700007/700007'
    await b.handle_report(m)
    check(post.name == '(em análise) Baú do templo não abre' and not post.archived, 'read: %r' % post.name)
    tick = lambda: bot.BugBot.thread_marks_tick(b)
    await tick()
    check(len(post.edits) == 1, 'nothing more while open: %r' % post.edits)
    bug = store.list('todos')[0]
    store.set_status(bug['id'], 'corrigido')
    await tick()
    check(post.name == '(resolvido) Baú do templo não abre' and post.archived, 'fixed: %r %s' % (post.name, post.archived))
    n = len(post.edits)
    await tick()
    check(len(post.edits) == n, 'marked once')
    store.set_status(bug['id'], 'aberto')
    await tick()
    check(post.name == '(em análise) Baú do templo não abre' and not post.archived, 'reopened: %r' % post.name)
    # a report in a text channel: noted, never edited
    m2 = Msg(800008, 'a loja trava ao vender poções no templo')
    m2.jump_url = 'https://discord.com/channels/1/500005/800008'
    await b.handle_report(m2)
    await tick()
    check(core.thread_marks(store).get('500005') == core.NOT_A_POST, 'text channel noted: %r' % core.thread_marks(store))
    # a post that is gone: noted, never asked again
    store.add_report(bug['id'], 901109, 9, 'https://discord.com/channels/1/901109/901109')
    await tick()
    check(core.thread_marks(store).get('901109') == core.NOT_A_POST, 'gone post noted')


class SugClaude(Claude):
    """Each text maps to an answer; unknown: a new suggestion titled by the text."""
    def __init__(self, answers=None):
        super().__init__()
        self.down, self.answers, self.seen = False, answers or {}, []

    async def suggest(self, text, images, known, history, tz, place='', about=None):
        self.calls += 1
        if self.down:
            raise ConnectionError('the API is down')
        self.seen.append((text, place, about))
        a = {'kind': 'suggestion', 'title': text, 'summary': text, 'duplicate_of': None}
        a.update(self.answers.get(text, {}))
        return a


class DM:
    """The owner's DM channel and user."""
    def __init__(self):
        self.sent, self.down, self.dm_channel = [], False, self

    async def send(self, text, view=None, **k):
        if self.down:
            raise HTTPException('closed')
        m = NS(id=9000 + len(self.sent), text=text, view=view)

        async def edit(content=None, view=None, **k):
            m.text, m.view = content, view
        m.edit = edit
        self.sent.append(m)
        return m

    def get_partial_message(self, mid):
        return next(m for m in self.sent if m.id == mid)


class Interaction:
    def __init__(self, message_id, user_id=77):
        self.message, self.user, self.log, self.modal = NS(id=message_id), NS(id=user_id, roles=[]), [], None

        async def send_message(text='', **k):
            self.log.append(text)

        async def defer(**k):
            pass

        async def send_modal(m):
            self.modal = m
        self.response = NS(is_done=lambda: False, send_message=send_message, defer=defer, send_modal=send_modal)
        self.followup = NS(send=send_message)


def sug_bot(claude, chans):
    b = fake_bot(core.Store(), claude, None)
    b.suggest_channel_id = 6
    b.dm = DM()
    b.decision_view = bot.SuggestionView(b)

    async def fetch_user(uid):
        return b.dm

    async def fetch_channel(cid):
        raise NotFound('gone')
    b.get_channel, b.fetch_channel, b.fetch_user = chans.get, fetch_channel, fetch_user
    return b


class Channel(Source):
    def __init__(self, cid, msgs):
        super().__init__(msgs)
        self.id = cid
        for m in msgs:
            m.channel, m.jump_url, m.reactions = self, 'https://discord.com/channels/1/%d/%d' % (cid, m.id), []
            m.add_reaction = lambda e, m=m: self._react(m, e)

    async def _react(self, m, e):
        m.reactions.append(e)

    async def fetch_message(self, mid):
        return next(m for m in self.msgs if m.id == mid)


async def suggestions():
    """O1096: a message of the suggestions channel is read, answered, sent to the owner; the button's decision goes
    back to the player."""
    base = core.snowflake_at(__import__('time').time() - 3600)
    a, c, d = Msg(base + 1, 'leilão de montarias'), Msg(base + 2, 'a loja trava quando vendo'), Msg(base + 3, 'valeu pessoal!')
    ch = Channel(600006, [a, c, d])
    claude = SugClaude({c.content: {'kind': 'bug'}, d.content: {'kind': 'chat'}})
    b = sug_bot(claude, {6: ch, 600006: ch})
    b.suggest_channel_id = 600006
    for m in ch.msgs:
        await b.on_message(m)
    check(len(a.replies) == 1 and 'Sugestão #1' in a.replies[0] and a.reactions, 'read: answered with its number')
    check(len(c.replies) == 1 and '<#5>' in c.replies[0], 'a bug is sent to the bugs channel: %s' % c.replies)
    check(d.replies == [] and d.reactions == [], 'chat: silent')
    check(b.store.list('todos') == [], 'nothing in the bug list')
    check(len(b.dm.sent) == 1 and 'leilão' in b.dm.sent[0].text and b.dm.sent[0].view is b.decision_view, 'one DM with buttons')

    other = Interaction(b.dm.sent[0].id, 5)
    await b.decision_view.yes(other, None)
    check(b.suggest.get(1)['status'] == 'nova' and 'Só o dono' in other.log[0], 'only the owner decides')
    await b.decision_view.yes(Interaction(b.dm.sent[0].id), None)
    check(b.suggest.get(1)['status'] == 'aceita' and 'vai entrar' in a.replies[-1], 'Entra: the player knows')
    check(b.dm.sent[0].view is None and 'Entra' in b.dm.sent[0].text, 'the DM shows the decision, no buttons')
    n = len(a.replies)
    await b.decision_view.yes(Interaction(b.dm.sent[0].id), None)
    check(len(a.replies) == n, 'a second click answers nothing')
    i = Interaction(b.dm.sent[0].id)
    await b.decision_view.no(i, None)
    i.modal.reason = NS(value='quebra a economia')
    await i.modal.on_submit(Interaction(b.dm.sent[0].id))
    check(b.suggest.get(1)['status'] == 'recusada' and 'quebra a economia' in a.replies[-1], 'Não entra: with the reason')
    lost = Interaction(1)
    await b.decision_view.yes(lost, None)
    check('/sugestoes' in lost.log[0], 'a DM the bot does not know')


async def suggestion_failures():
    """Claude down: read again later. The DM closed: asked later. A first read covers all posts, oldest first."""
    base = core.snowflake_at(__import__('time').time() - 20 * 86400)
    a, c = Msg(base + 1, 'leilão de montarias'), Msg(base + 5, 'casas com jardim')
    late, chat = Msg(base + 9, 'também quero o leilão'), Msg(base + 3, 'mais cor nas casas')

    class Post(Thread, Channel):
        def __init__(self, tid, name, msgs):
            Thread.__init__(self, tid, name, 6)
            Channel.__init__(self, tid, msgs)
            self.last_message_id = msgs[-1].id
    p1, p2 = Post(a.id, 'Leilão', [a, late]), Post(chat.id, 'Casas', [chat, c])
    forum = ForumChannel(6, 'sugestões', [p1, p2])
    claude = SugClaude({late.content: {'duplicate_of': 1}})
    b = sug_bot(claude, {6: forum, p1.id: p1, p2.id: p2})
    claude.down = b.dm.down = True
    await b.catch_up()
    check(b.suggest.known() == [] and len(core.failed_ids(b.suggest)) == 4, 'all kept for later: %s' % core.failed_ids(b.suggest))
    claude.down = False
    await b.catch_up()
    order = [t[0].split('\n')[-1] for t in claude.seen]
    check(order == [a.content, chat.content, c.content, late.content], 'oldest first over the posts: %s' % order)
    check(claude.seen[-1][1] and claude.seen[-1][2] == 1, 'a reply knows its post and its suggestion: %r' % (claude.seen[-1],))
    check(core.failed_ids(b.suggest) == set() and len(b.suggest.known()) == 3, 'read')
    check(p1.name == '(em análise) Leilão', 'the post is marked: %s' % p1.name)
    check(b.dm.sent == [], 'the DM is closed')
    b.dm.down = False
    await b.ask_owner()
    check(len(b.dm.sent) == 3 and b.suggest.without_dm() == [], 'asked once the DM opens')
    await b.decide(1, 'recusada', '')
    check(p1.name == '(não entra) Leilão' and p1.archived, 'refused: marked and closed: %s' % p1.name)
    calls = claude.calls
    await b.catch_up()
    check(claude.calls == calls, 'nothing read twice')
    await b.decide(1, 'nova', '')
    check(len(b.dm.sent) == 4 and b.dm.sent[0].view is None and b.suggest.get(1)['dm_message_id'] == b.dm.sent[3].id,
          'open again: a new DM')
    check(p1.name == '(em análise) Leilão' and not p1.archived, 'and the post is open again')


async def find_channel():
    texts = []

    async def dm(text):
        texts.append(text)
        return True
    guild = NS(channels=[TextChannel(5, 'bugs'), TextChannel(8, '\U0001F4A1・sugestões'), NS(id=9, name='sugestões de voz')])
    bugs = TextChannel(5, 'bugs')
    bugs.guild = guild
    b = fake_bot(core.Store(), SugClaude(), bugs)
    b.dm_owner = dm
    await b.find_suggestions_channel()
    check(b.suggest_channel_id == 8 and not texts, 'found by its name, text or forum only')
    guild.channels.append(TextChannel(10, 'suggestions'))
    await b.find_suggestions_channel()
    await b.find_suggestions_channel()
    check(b.suggest_channel_id is None and len(texts) == 1 and 'DISCORD_SUGGESTIONS_CHANNEL_ID' in texts[0], 'two: asked once')
    b.cfg.suggestions_channel_id = 10
    await b.find_suggestions_channel()
    check(b.suggest_channel_id == 10, 'the setting wins')
    b.cfg.suggestions_channel_id = 5
    await b.find_suggestions_channel()
    check(b.suggest_channel_id is None, 'never the bugs channel')


async def announcements():
    """O1120: a post goes out once, a refused one is tried again, a doubtful or late one never goes out by itself."""
    import datetime
    texts, sent, fault, files = [], [], [], []

    async def dm(t):
        texts.append(t)
        return True

    class Channel:
        async def send(self, text, **kw):
            check(b.store.meta_get('announce:a') == 'sending', 'marked before the send')
            if fault:
                raise fault[0]
            sent.append(text)
            files.append(kw.get('file'))

    b = bot.BugBot.__new__(bot.BugBot)
    b.dm_owner, b.get_channel = dm, lambda cid: Channel()
    at = datetime.datetime(2026, 12, 27, 18, 0)

    def fresh():
        texts.clear(), sent.clear(), fault.clear(), files.clear()
        b.store = core.Store()
        b.announce_channel_id, b.announce_told = 7, set()
        b.announcements = [{'id': 'a', 'at': at, 'text': 'oi'}]

    fresh()
    for m in (-1, 0, 1, 90):
        await b.announce_tick(at + datetime.timedelta(minutes=m))
    check(sent == ['oi'] and len(texts) == 1, 'sent once')
    fresh()
    fault.append(NotFound('refused'))
    await b.announce_tick(at)
    await b.announce_tick(at)
    check(not sent and len(texts) == 1, 'refused: one DM')
    fault.clear()
    await b.announce_tick(at)
    check(sent == ['oi'], 'refused, then sent')
    fresh()
    fault.append(TimeoutError())
    await b.announce_tick(at)
    fault.clear()
    await b.announce_tick(at)
    check(not sent and b.store.meta_get('announce:a') == 'unsure' and len(texts) == 1, 'doubtful: never again')
    fresh()
    await b.announce_tick(at + datetime.timedelta(hours=5))
    await b.announce_tick(at + datetime.timedelta(hours=5))
    check(not sent and len(texts) == 1 and '/anuncios mudar' in texts[0], 'late: not sent, one DM')
    # owner 2026-12-27: the day's card goes out with the text; without its card the post waits and the owner hears of it
    fresh()
    b.announcements[0]['card'] = 'beta.pt-BR.jpg'
    await b.announce_tick(at)
    check(sent == ['oi'] and files[0] is not None, 'the card is attached')
    fresh()
    b.announcements[0]['card'] = 'missing.jpg'
    await b.announce_tick(at)
    await b.announce_tick(at)
    check(not sent and len(texts) == 1 and 'missing.jpg' in texts[0] and not b.store.meta_get('announce:a'),
          'no card: no text alone, one DM, tried again')


asyncio.run(scenario())
asyncio.run(restart_while_reading())
asyncio.run(outage_over_the_limit())
asyncio.run(publish_twice())
asyncio.run(suggestions())
asyncio.run(suggestion_failures())
asyncio.run(find_channel())
asyncio.run(marks())
asyncio.run(announcements())
print('bot_test: ok' if not fails else 'bot_test: %d failure(s)' % fails)
sys.exit(1 if fails else 0)
