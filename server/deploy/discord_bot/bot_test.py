#!/usr/bin/env python3
"""bot.py handle_report and catch_up with stand-ins for discord.py and anthropic (python3 -I bot_test.py; no network,
no Discord). Audit 2026-12-19: a message counted as seen before Claude classified it, so a report sent while the Claude
API was down was never read again. Now: seen only once classified or skipped on purpose; a failed one is kept and the
catch-up reads it again, then it is classified once."""
import asyncio
import os
import sys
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
    pass


class HTTPException(Exception):
    pass


class NotFound(HTTPException):
    pass


ui = _module('discord.ui', View=_Base, Modal=_Base, button=lambda *a, **k: (lambda f: f))
app_commands = _module('discord.app_commands')
discord = _module('discord', Client=_Base, ui=ui, app_commands=app_commands, Thread=Thread, ForumChannel=ForumChannel,
                  HTTPException=HTTPException, Forbidden=HTTPException, NotFound=NotFound, Object=lambda id: NS(id=id))
sys.modules.update({'discord': discord, 'discord.ui': ui, 'discord.app_commands': app_commands})


class BadRequestError(Exception):
    pass


sys.modules['anthropic'] = _module('anthropic', BadRequestError=BadRequestError)
sys.modules.setdefault('claude_client', _module('claude_client', ClaudeClient=_Base))

import bot  # noqa: E402
import bot_core as core  # noqa: E402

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
    b = NS(store=store, claude=claude, cfg=NS(bugs_channel_id=5), user=NS(id=1), tz=None, lock=asyncio.Lock(),
           limiter=core.RateLimiter(100), get_channel=lambda cid: channel, warn_failure=nothing, dm_owner=nothing,
           read_shots=None, read_history=None, bot_role_ids=lambda m: [])
    b.handle_report = lambda m: bot.BugBot.handle_report(b, m)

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
    b.mark_thread = lambda cid, mark, archive: bot.BugBot.mark_thread(b, cid, mark, archive)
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


asyncio.run(scenario())
asyncio.run(marks())
print('bot_test: ok' if not fails else 'bot_test: %d failure(s)' % fails)
sys.exit(1 if fails else 0)
