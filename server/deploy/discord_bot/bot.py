#!/usr/bin/env python3
"""Cinders of Chaos Discord bot (O324): bug reports, suggestions (O1096) and patch notes. The thin Discord layer.

The rules are in bot_core.py and suggest_core.py (pure, unit tested) and the Claude calls in claude_client.py. This
file only connects them to discord.py: the bugs and suggestions channels, the owner's DMs, the scheduled posts
(announce_core.py), the /bugs, /sugestoes, /anuncios and /patch commands. Settings come from the
environment (the systemd unit reads /etc/chaos/discord-bot.env, mode 600); see .env.example and README.md.

Logging: ids and counters only. A message's text, a token or a key is never logged.

usage: python3 -I bot.py        (the unit does this)
"""
import asyncio
import datetime
import io
import logging
import os
import sys
import time
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import anthropic  # noqa: E402
import discord  # noqa: E402
from discord import app_commands  # noqa: E402

import announce_core as ac  # noqa: E402
import bot_core as core  # noqa: E402
import suggest_core as sc  # noqa: E402
from claude_client import ClaudeClient  # noqa: E402

log = logging.getLogger('chaosbot')
NO_PINGS = discord.AllowedMentions.none()
STATUS_CHOICES = [app_commands.Choice(name=core.STATUS_LABEL[s], value=s) for s in core.STATUSES]
LIST_CHOICES = [app_commands.Choice(name='Abertos', value='abertos'),
                app_commands.Choice(name='Todos', value='todos')] + STATUS_CHOICES
DECISION_CHOICES = [app_commands.Choice(name=sc.STATUS_LABEL[s], value=s) for s in sc.STATUSES]
ANNOUNCEMENTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'announcements.json')
SUGGEST_LIMIT = 300  # messages per channel or post the first read of the suggestions goes through


class PatchSession:
    """Notes waiting for Publicar / Editar / Cancelar. seen_shas: the commits of the changes file the notes were made
    from (marked as covered at Publicar; None: no file). auto: the automatic preview DM'd to the owner (its buttons
    survive a restart: meta 'auto_pending', message_id). image: the launcher picture of /patch gerar or /patch
    escrever `imagem` (JPEG bytes of core.encode_launcher_image, O552) or None; the automatic patch has none."""

    def __init__(self, version, date, pt, en, bug_ids, seen_shas=None, newest_sha='', summary='', auto=False):
        self.version, self.date, self.pt, self.en, self.bug_ids = version, date, pt, en, bug_ids
        self.seen_shas, self.newest_sha, self.summary, self.auto = seen_shas, newest_sha, summary, auto
        self.message_id = None
        self.image = None
        self.publishing = False  # Publicar was pressed: the other buttons and a second click are refused
        self.posted = 0          # messages of the post already in the channel (a try again goes on after them)

    def busy_text(self):
        """Why this session takes no click or edit now, or None."""
        if self.publishing:
            return 'Este patch já está sendo publicado. Espere a mensagem mudar.'
        if self.posted:
            return 'Parte deste patch já está no canal. Use Publicar para mandar o resto.'
        return None

    def to_dict(self):
        return {'version': self.version, 'date': self.date, 'pt': self.pt, 'en': self.en, 'bug_ids': self.bug_ids,
                'seen_shas': self.seen_shas, 'newest_sha': self.newest_sha, 'summary': self.summary}

    @classmethod
    def from_dict(cls, d):
        return cls(d['version'], d['date'], d['pt'], d['en'], d['bug_ids'], d['seen_shas'], d['newest_sha'],
                   d['summary'], auto=True)


SITE_URL = ''  # O951: DISCORD_BOT_SITE_URL (main sets it): the news page link and the logo of the post


def post_of(session):
    """The post's messages (core.render_post): each {'content', 'embeds'} within Discord's limits."""
    return core.render_post(session.pt, session.version, session.date, SITE_URL)


def embeds_of(session):
    """The first message of the post as discord.Embed objects (the preview shows it)."""
    return [discord.Embed.from_dict(e) for e in post_of(session)[0]['embeds']]


def preview_text(session, channel_id):
    n = len(post_of(session))
    s = 'Prévia do patch. Vai para <#%d>. Bugs corrigidos incluídos: %d.' % (channel_id, len(session.bug_ids))
    if session.summary:
        s += ' ' + session.summary
    if session.image:
        s += ' ' + core.launcher_image_text(session.image)
    if n > 1:
        s += ' A prévia mostra a primeira de %d mensagens.' % n
    return s


class EditModal(discord.ui.Modal):
    """Edit or write the notes by hand: one bullet per line, 'Lead :: text' gives a bullet a lead."""

    def __init__(self, bot, session, view, title='Editar patch notes'):
        super().__init__(title=title, timeout=900)
        self.bot, self.session, self.view_ = bot, session, view
        cur = core.notes_to_fields(session.pt) if session.pt else {s: '' for s in core.SECTIONS}
        self.ftitle = discord.ui.TextInput(label='Título', default=(session.pt or {}).get('title', ''),
                                           max_length=100, required=True)
        self.add_item(self.ftitle)
        self.fields = {}
        for s, label in (('new', 'Novidades (uma por linha)'), ('changes', 'Mudanças (uma por linha)'),
                         ('fixes', 'Correções (uma por linha)'), ('balance', 'Balanceamento (uma por linha)')):
            ti = discord.ui.TextInput(label=label, style=discord.TextStyle.paragraph, required=False,
                                      max_length=4000, default=cur[s] or None,
                                      placeholder='Destaque :: texto   (ou só o texto)')
            self.fields[s] = ti
            self.add_item(ti)

    async def on_submit(self, interaction):
        why = self.session.busy_text()
        if why:
            await interaction.response.send_message(why, ephemeral=True)
            return
        try:
            notes = core.parse_hand_written(self.ftitle.value, {s: t.value for s, t in self.fields.items()})
        except core.BotError as e:
            await interaction.response.send_message('Não deu: %s.' % e, ephemeral=True)
            return
        notes['intro'] = (self.session.pt or {}).get('intro', '')
        self.session.pt = notes
        self.session.en = None  # the English twin is made again at Publicar
        if self.session.auto:
            self.bot.save_auto_pending(self.session)
        await interaction.response.edit_message(content=preview_text(self.session, self.bot.cfg.patch_channel_id),
                                                embeds=embeds_of(self.session), view=self.view_)


class PatchView(discord.ui.View):
    """persistent: the automatic preview; no timeout and fixed custom ids, so bot.add_view() after a restart binds
    the buttons of the stored message again."""

    def __init__(self, bot, session, persistent=False):
        super().__init__(timeout=None if persistent else 900)
        self.bot, self.session = bot, session
        if persistent:
            for item in self.children:
                item.custom_id = 'chaospatch:auto:' + {'Publicar': 'publish', 'Editar': 'edit'}.get(item.label, 'cancel')

    async def interaction_check(self, interaction):
        return await self.bot.guard(interaction)

    @discord.ui.button(label='Publicar', style=discord.ButtonStyle.success)
    async def publish(self, interaction, button):
        s = self.session
        if s.publishing:
            await interaction.response.send_message(s.busy_text(), ephemeral=True)
            return
        s.publishing = True  # before the first await: a second click runs while this one waits
        try:
            await interaction.response.defer()
            if s.auto and not self.bot.auto_pending_is(s.message_id):
                self.stop()
                await interaction.edit_original_response(content='Esta prévia não vale mais: outro patch saiu depois '
                                                         'dela. Use /patch gerar.', embeds=[], view=None)
                return
            msg = await self.bot.publish(s)
        except Exception as e:
            s.publishing = False
            log.error('publish failed: %s', type(e).__name__)
            await interaction.followup.send('Não consegui publicar (%s). Nada foi marcado como publicado.%s'
                                            % (type(e).__name__, ' %d mensagem(ns) já estão no canal: Publicar de novo '
                                               'manda só o resto.' % s.posted if s.posted else ''), ephemeral=True)
            return
        self.stop()
        await interaction.edit_original_response(content=msg, embeds=[], view=None)

    @discord.ui.button(label='Editar', style=discord.ButtonStyle.secondary)
    async def edit(self, interaction, button):
        why = self.session.busy_text()
        if why:
            await interaction.response.send_message(why, ephemeral=True)
            return
        await interaction.response.send_modal(EditModal(self.bot, self.session, self))

    @discord.ui.button(label='Cancelar', style=discord.ButtonStyle.danger)
    async def cancel(self, interaction, button):
        if self.session.publishing:
            await interaction.response.send_message(self.session.busy_text(), ephemeral=True)
            return
        self.stop()
        if self.session.auto:
            self.bot.clear_auto_pending()
        await interaction.response.edit_message(content='Cancelado. ' + (
            '%d mensagem(ns) do patch já estão no canal: apague à mão se precisar.' % self.session.posted
            if self.session.posted else 'Nada foi publicado.'), embeds=[], view=None)


async def read_launcher_image(attachment):
    """The `imagem` attachment -> the launcher picture (JPEG bytes); raises core.BotError with the reason."""
    why = core.check_launcher_attachment(attachment.filename, attachment.content_type, attachment.size)
    if why:
        raise core.BotError(why)
    data = await attachment.read()
    return await asyncio.to_thread(core.encode_launcher_image, data)


class WriteModal(EditModal):
    """/patch escrever: the same fields, empty. attachment: the `imagem` of the command, read at submit."""

    def __init__(self, bot, version, attachment=None):
        self.attachment = attachment
        export = core.load_changes(bot.cfg.changes_path)
        # a hand-written patch also covers the game's changes up to now (the next /patch gerar starts after them)
        session = PatchSession(version, core.note_date(bot.now_local()), None, None, [],
                               [c['sha'] for c in export['commits']] if export else None,
                               export['head'] if export else '')
        super().__init__(bot, session, None, title='Escrever patch notes')

    async def on_submit(self, interaction):
        try:
            self.session.pt = core.parse_hand_written(self.ftitle.value, {s: t.value for s, t in self.fields.items()})
        except core.BotError as e:
            await interaction.response.send_message('Não deu: %s.' % e, ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        if self.attachment is not None:
            try:
                self.session.image = await read_launcher_image(self.attachment)
            except core.BotError as e:
                await interaction.followup.send('A imagem não entrou: %s. O texto segue sem ela.' % e, ephemeral=True)
            except Exception as e:
                log.error('launcher image: %s', type(e).__name__)
                await interaction.followup.send('A imagem não entrou (%s). O texto segue sem ela.' % type(e).__name__,
                                                ephemeral=True)
        view = PatchView(self.bot, self.session)
        await interaction.followup.send(preview_text(self.session, self.bot.cfg.patch_channel_id),
                                        embeds=embeds_of(self.session), view=view, ephemeral=True)


class RefuseModal(discord.ui.Modal):
    """Não entra: an optional reason, which the players read."""

    def __init__(self, bot, sid):
        super().__init__(title='Sugestão #%d: não entra' % sid, timeout=900)
        self.bot, self.sid = bot, sid
        self.reason = discord.ui.TextInput(label='Motivo (opcional, o jogador lê)', required=False, max_length=300,
                                           style=discord.TextStyle.paragraph)
        self.add_item(self.reason)

    async def on_submit(self, interaction):
        await interaction.response.defer()
        await self.bot.decide(self.sid, 'recusada', self.reason.value)


class SuggestionView(discord.ui.View):
    """The buttons under every suggestion DM. One view for all of them (fixed custom ids, no timeout, bot.add_view at
    start): the suggestion is the one whose DM was clicked, so old DMs work after a restart."""

    def __init__(self, bot):
        super().__init__(timeout=None)
        self.bot = bot

    async def suggestion(self, interaction):
        if not await self.bot.guard(interaction):
            return None
        x = self.bot.suggest.by_dm(interaction.message.id)
        if x is None:
            await interaction.response.send_message('Não sei de qual sugestão é esta mensagem. Use /sugestoes decidir.',
                                                    ephemeral=True)
        return x

    @discord.ui.button(label='Entra', style=discord.ButtonStyle.success, custom_id='chaossug:yes')
    async def yes(self, interaction, button):
        x = await self.suggestion(interaction)
        if x:
            await interaction.response.defer()
            await self.bot.decide(x['id'], 'aceita')

    @discord.ui.button(label='Não entra', style=discord.ButtonStyle.danger, custom_id='chaossug:no')
    async def no(self, interaction, button):
        x = await self.suggestion(interaction)
        if x:
            await interaction.response.send_modal(RefuseModal(self.bot, x['id']))


class BugBot(discord.Client):
    def __init__(self, cfg, store, claude, suggest):
        intents = discord.Intents.default()
        intents.message_content = True  # needs "Message Content Intent" on in the Developer Portal (README)
        super().__init__(intents=intents, allowed_mentions=NO_PINGS)
        self.cfg, self.store, self.claude, self.suggest = cfg, store, claude, suggest
        self.suggest_channel_id = None  # find_suggestions_channel
        self.decision_view = None       # setup_hook
        self.announce_channel_id, self.announcements, self.announce_told = None, [], set()  # load_announcements
        self.tree = app_commands.CommandTree(self)
        self.lock = asyncio.Lock()
        self.catch_lock = asyncio.Lock()
        self.dm_lock = asyncio.Lock()
        self.limiter = core.RateLimiter(cfg.per_user_hour)
        self.reading = set()  # ids of the messages read_message works on now
        self.last_fail_dm = 0.0
        self.channels_checked = False
        self.ignored_seen = {}
        self.tz = ZoneInfo(core.TZ_NAME)

    def now_local(self):
        return datetime.datetime.now(self.tz)

    # ---- start
    async def setup_hook(self):
        register_commands(self)
        if self.cfg.guild_id:
            g = discord.Object(id=self.cfg.guild_id)
            self.tree.copy_global_to(guild=g)
            try:
                await self.tree.sync(guild=g)
            except discord.Forbidden:
                # 50001 Missing Access (live 2026-10-31): the bot is not in that server, was invited without the
                # applications.commands scope, or DISCORD_GUILD_ID is not a server id. The bot keeps running (the bug
                # channel works without the slash commands) and says how to fix it.
                log.error('slash commands not registered in server %s: Missing Access. Invite the bot with the link '
                          'of README.md (scope bot applications.commands) and check DISCORD_GUILD_ID '
                          '(right click on the server name > Copy Server ID), then discord-bot restart',
                          self.cfg.guild_id)
        else:
            await self.tree.sync()
        self.restore_auto_pending()
        self.load_announcements()
        self.decision_view = SuggestionView(self)
        self.add_view(self.decision_view)
        self.loop.create_task(self.daily_loop())
        self.loop.create_task(self.auto_loop())
        self.loop.create_task(self.outbox_loop())
        self.loop.create_task(self.retry_loop())
        self.loop.create_task(self.announce_loop())

    async def on_ready(self):
        log.info('ready as bot id %s', self.user.id if self.user else '?')
        if not self.channels_checked:
            self.channels_checked = True
            try:
                await self.find_suggestions_channel()
            except Exception as e:
                log.error('suggestions channel: %s', type(e).__name__)
            try:
                await self.check_channels()
            except Exception as e:
                log.error('channel check failed: %s', type(e).__name__)
            try:
                await self.catch_up()
            except Exception as e:
                log.error('catch-up failed: %s', type(e).__name__)

    async def find_suggestions_channel(self):
        """The suggestions channel: the setting, or the one text or forum channel named so in the server of the bugs
        channel. None or several: the owner gets one DM that names the setting."""
        bugs = self.cfg.bugs_channel_id
        self.suggest_channel_id = self.cfg.suggestions_channel_id
        if self.suggest_channel_id and self.suggest_channel_id != bugs:
            return
        self.suggest_channel_id = None
        ch = self.get_channel(bugs) or await self.fetch_channel(bugs)
        found = sc.pick_channels([(c.id, c.name) for c in ch.guild.channels
                                  if isinstance(c, (discord.TextChannel, discord.ForumChannel))], bugs)
        if len(found) == 1:
            self.suggest_channel_id = found[0]
            log.info('suggestions channel ...%s: found by its name', str(found[0])[-4:])
            return
        log.error('suggestions channel: %d channels are named so, set DISCORD_SUGGESTIONS_CHANNEL_ID', len(found))
        if self.suggest.meta_get('channel_asked') != str(len(found)):
            if await self.dm_owner('Não sei qual é o canal de sugestões (%s). App: Bot do Discord > Guardar ajuste, '
                                   'DISCORD_SUGGESTIONS_CHANNEL_ID com o id do canal, depois Reiniciar.'
                                   % ('achei %d com esse nome' % len(found) if found else 'nenhum tem esse nome')):
                self.suggest.meta_set('channel_asked', len(found))

    async def check_channels(self):
        """At start: can the bot see the bugs, suggestions and patch channels, with the permissions it needs? Logs one
        line per channel and DMs the owner when something is wrong (owner 2026-11-03: the bot read nothing, no hint why)."""
        results = []
        channels = [('Canal de bugs', 'bugs', self.cfg.bugs_channel_id),
                    ('Canal de patch notes', 'patch', self.cfg.patch_channel_id)]
        if self.announce_channel_id:
            channels.append(('Canal de anúncios', 'announce', self.announce_channel_id))
        if self.suggest_channel_id:
            channels.append(('Canal de sugestões', 'suggestions', self.suggest_channel_id))
        for label, role, cid in channels:
            if not cid:
                results.append((label, cid, 'not-set'))
                log.error('%s channel: not set', role)
                continue
            try:
                ch = self.get_channel(cid) or await self.fetch_channel(cid)
            except discord.HTTPException as e:
                results.append((label, cid, 'missing'))
                log.error('%s channel ...%s: not reachable (%s)', role, str(cid)[-4:], type(e).__name__)
                continue
            guild = getattr(ch, 'guild', None)
            me = guild.me if guild else None
            if me is None:
                results.append((label, cid, 'missing'))
                log.error('%s channel ...%s: not a server channel', role, str(cid)[-4:])
                continue
            perms = ch.permissions_for(me)
            granted = core.granted_permissions(perms)
            forum = isinstance(ch, discord.ForumChannel)
            missing = core.missing_permissions(granted, role if role in ('patch', 'announce') else 'bugs', forum)
            results.append((label, cid, missing or None))
            log.info('%s channel ...%s: %s%s', role, str(cid)[-4:], 'forum' if forum else 'text',
                     ', missing: ' + ', '.join(missing) if missing else ', ok')
        text = core.channel_check_text(results)
        if text:
            await self.dm_owner(text)

    # ---- who may use the commands
    async def guard(self, interaction):
        roles = [r.id for r in getattr(interaction.user, 'roles', [])]
        if core.is_authorized(interaction.user.id, roles, self.cfg.owner_id, self.cfg.admin_role_id):
            return True
        text = 'Só o dono ou a administração pode usar isso.'
        if interaction.response.is_done():
            await interaction.followup.send(text, ephemeral=True)
        else:
            await interaction.response.send_message(text, ephemeral=True)
        return False

    # ---- the owner
    async def send_owner(self, text, **kw):
        """A DM to the owner: the message, or None when Discord refuses it."""
        try:
            user = await self.fetch_user(self.cfg.owner_id)
            return await user.send(text, allowed_mentions=NO_PINGS, **kw)
        except discord.HTTPException as e:
            log.error('could not DM the owner: %s', type(e).__name__)
            return None

    async def dm_owner(self, text):
        return await self.send_owner(text) is not None

    async def dm_owner_parts(self, text):
        for part in core.split_message(text):
            if not await self.dm_owner(part):
                return False
        return True

    async def daily_loop(self):
        await self.wait_until_ready()
        while not self.is_closed():
            try:
                now = self.now_local()
                if core.daily_due(now, self.store.meta_get('daily_last'), self.cfg.daily_hour):
                    text = core.build_daily_summary(self.store, now.timestamp())
                    if await self.dm_owner_parts(text + '\n\n' + sc.daily_text(self.suggest)):
                        self.store.meta_set('daily_last', now.strftime('%Y-%m-%d'))
                        log.info('daily summary sent')
            except Exception as e:
                log.error('daily loop: %s', type(e).__name__)
            await asyncio.sleep(60)

    async def outbox_loop(self):
        """O398: files chaos-ctl.sh drops into DATA/outbox (the season balance report) go to the owner as DMs, then
        are deleted. A file that cannot be sent stays and is tried again a minute later."""
        await self.wait_until_ready()
        while not self.is_closed():
            try:
                for path in core.outbox_files(self.cfg.outbox_dir):
                    if not await self.dm_owner_parts(core.read_outbox(path)):
                        break
                    os.unlink(path)
                    log.info('outbox: %s sent to the owner', os.path.basename(path))
            except Exception as e:
                log.error('outbox: %s', type(e).__name__)
            await asyncio.sleep(60)

    # ---- the scheduled posts of the announcements channel (O1120)
    def load_announcements(self):
        try:
            self.announce_channel_id, self.announcements = ac.load(ANNOUNCEMENTS)
        except ac.AnnounceError as e:
            log.error('announcements: %s', e)

    async def announce_loop(self):
        await self.wait_until_ready()
        for p in ac.recover(self.store, self.announcements):
            log.error('announcement %s: the bot stopped while sending it', p['id'])
            await self.dm_owner('O bot parou enquanto publicava o anúncio `%s`. Confira em <#%d> se ele saiu. Não vou '
                                'publicar de novo.' % (p['id'], self.announce_channel_id))
        while not self.is_closed():
            try:
                await self.announce_tick(self.now_local().replace(tzinfo=None))
            except Exception as e:
                log.error('announcements: %s', type(e).__name__)
            await asyncio.sleep(20)

    async def announce_tick(self, now):
        send, late = ac.plan(self.store, self.announcements, now)
        for p in late:
            ac.set_state(self.store, p['id'], 'late')
            log.error('announcement %s: too late, not sent', p['id'])
            await self.dm_owner('O anúncio `%s` era para %s e não saiu a tempo, então não publiquei. Para publicar: '
                                '`/anuncios mudar` com outra hora.' % (p['id'], ac.label_at(ac.at_of(self.store, p))))
        for p in send:
            try:
                card = ac.read_card(p)  # never the text alone when the post has a card
                ch = self.get_channel(self.announce_channel_id) or await self.fetch_channel(self.announce_channel_id)
            except Exception as e:  # nothing was sent: tried again until the post is late
                await self.announce_failed(p, e)
                continue
            ac.set_state(self.store, p['id'], 'sending')
            try:
                kw = {'file': discord.File(io.BytesIO(card), filename=p['card'])} if card else {}
                await ch.send(p['text'], allowed_mentions=NO_PINGS, **kw)
            except (discord.Forbidden, discord.NotFound) as e:  # refused, so not in the channel
                ac.set_state(self.store, p['id'], '')
                await self.announce_failed(p, e)
            except Exception as e:  # a lost answer: it may be in the channel
                ac.set_state(self.store, p['id'], 'unsure')
                log.error('announcement %s: %s', p['id'], type(e).__name__)
                await self.dm_owner('Não sei se o anúncio `%s` saiu (%s). Confira em <#%d>. Não vou publicar de novo.'
                                    % (p['id'], type(e).__name__, self.announce_channel_id))
            else:
                ac.set_state(self.store, p['id'], 'sent')
                log.info('announcement %s sent', p['id'])
                await self.dm_owner('Publiquei o anúncio `%s` em <#%d>.' % (p['id'], self.announce_channel_id))

    async def announce_failed(self, p, e):
        log.error('announcement %s not sent: %s', p['id'], type(e).__name__)
        if p['id'] not in self.announce_told:
            self.announce_told.add(p['id'])
            await self.dm_owner('Não consegui publicar o anúncio `%s` em <#%d> (%s). O bot precisa de Ver canal, Enviar '
                                'mensagens e Anexar arquivos nesse canal. Tento de novo até %d minutos depois da hora.'
                                % (p['id'], self.announce_channel_id,
                                   e if isinstance(e, ac.AnnounceError) else type(e).__name__, ac.LATE_MINUTES))

    async def retry_loop(self):
        """Messages whose classification failed (the Claude API down) are read again every 10 minutes (audit
        2026-12-19: they counted as seen and were lost)."""
        await self.wait_until_ready()
        while not self.is_closed():
            await asyncio.sleep(600)
            if self.channels_checked and (core.failed_ids(self.store) or core.failed_ids(self.suggest)):
                try:
                    await self.catch_up()
                except Exception as e:
                    log.error('retry: %s', type(e).__name__)

    # ---- the bugs and suggestions channels
    async def catch_up(self):
        """At start: read what was posted in both channels while the bot was off. Messages answered before are
        skipped; messages whose classification failed are read again (also every 10 minutes while there are any:
        retry_loop, which passes while a read is still going on)."""
        if self.catch_lock.locked():
            return
        async with self.catch_lock:
            for name, store, cid, handle, limit in (
                    # no hourly limit here: hours of messages are read in one minute (CATCHUP_LIMIT holds the cost)
                    ('bugs', self.store, self.cfg.bugs_channel_id,
                     lambda m: self.handle_report(m, limited=False), core.CATCHUP_LIMIT),
                    ('suggestions', self.suggest, self.suggest_channel_id,
                     lambda m: self.handle_suggestion(m, limited=False), SUGGEST_LIMIT)):
                if not cid:
                    continue
                try:
                    await self.read_back(name, store, cid, handle, limit)
                except Exception as e:
                    log.error('catch-up of the %s channel failed: %s', name, type(e).__name__)

    async def read_back(self, name, store, cid, handle, limit):
        """At most the store's window back and limit messages per channel or forum post, the oldest first over all the
        posts: note_seen keeps one id for the channel, so post by post a newer post would hide an older message."""
        ch = self.get_channel(cid) or await self.fetch_channel(cid)
        after = core.catchup_after(store.meta_get(core.LAST_SEEN_KEY, 0), time.time(), hours=store.window_hours,
                                   failed=core.failed_ids(store))
        sources = []
        if isinstance(ch, discord.ForumChannel):
            threads = list(ch.threads)
            try:
                threads += [th async for th in ch.archived_threads(limit=limit // 2)]
            except discord.HTTPException as e:
                log.info('catch-up: archived posts not readable (%s)', type(e).__name__)
            seen = set()
            for th in threads:
                if th.id not in seen and (th.last_message_id or th.id) > after:
                    seen.add(th.id)
                    sources.append(th)
        else:
            sources.append(ch)
        found = []
        for src in sources:
            found += [m async for m in src.history(after=discord.Object(id=after), oldest_first=True, limit=limit)
                      if not m.author.bot and not core.catchup_skip(store, m.id, time.time())]
        found.sort(key=lambda m: m.id)
        for m in found:
            if not core.catchup_skip(store, m.id, time.time()):  # answered live since the list was made
                await handle(m)
        log.info('catch-up: %d message(s) read from the %s channel since id %s', len(found), name, after)

    async def on_message(self, m):
        if m.author.bot:
            return
        thread = m.channel if isinstance(m.channel, discord.Thread) else None
        parent = thread.parent_id if thread else None
        if core.in_bugs_channel(m.channel.id, parent, self.suggest_channel_id):
            await self.handle_suggestion(m)
            return
        if not core.in_bugs_channel(m.channel.id, parent, self.cfg.bugs_channel_id):
            # one line per channel an hour, ids only: shows a wrong DISCORD_BUGS_CHANNEL_ID (owner 2026-11-03)
            key = parent or m.channel.id
            if time.time() - self.ignored_seen.get(key, 0) > 3600:
                self.ignored_seen[key] = time.time()
                log.info('message in channel %s%s ignored: the bugs channel is %s', m.channel.id,
                         ' (thread of %s)' % parent if parent else '', self.cfg.bugs_channel_id or 'not set')
            return
        await self.handle_report(m)

    async def _fetch_embed_image(self, url):
        """Download a Discord-proxied embed image under MAX_IMAGE_BYTES using discord.py's HTTP session."""
        session = getattr(self.http, '_HTTPClient__session', None)
        if session is None:
            return None
        try:
            async with session.get(url) as resp:
                if resp.status != 200:
                    return None
                clen = resp.headers.get('Content-Length')
                if clen and clen.isdigit() and int(clen) > core.MAX_IMAGE_BYTES:
                    return None
                data = await resp.read()
                return data if 0 < len(data) <= core.MAX_IMAGE_BYTES else None
        except Exception as e:
            log.warning('embed image download failed: %s', type(e).__name__)
            return None

    async def read_shots(self, mid, attachments, urls, room):
        """Download and prepare at most `room` screenshots: the attachments, then the embed images.
        -> (images, dropped)."""
        images, dropped = [], 0
        for i, att in enumerate(attachments):
            if len(images) >= room:
                return images, dropped
            try:
                raw = await att.read()
            except Exception as e:
                dropped += 1
                log.warning('message %s: attachment %d read failed: %s', mid, i, type(e).__name__)
                continue
            shot = await asyncio.to_thread(core.prepare_screenshot, raw)
            if shot:
                images.append(shot)
            else:
                dropped += 1
                log.warning('message %s: attachment %d dropped (type=%s size=%d)', mid, i,
                            att.content_type or '?', len(raw or b''))
        for url in urls:
            if len(images) >= room:
                break
            raw = await self._fetch_embed_image(url)
            shot = await asyncio.to_thread(core.prepare_screenshot, raw) if raw else None
            if shot:
                images.append(shot)
            else:
                dropped += 1
        return images, dropped

    def bot_role_ids(self, m):
        """The bot's own role in the server (typing @bot may insert it instead of the bot's user)."""
        me = getattr(getattr(m, 'guild', None), 'me', None)
        return [r.id for r in getattr(me, 'roles', None) or () if r.is_bot_managed()]

    async def read_history(self, m, thread):
        """O1057: the conversation before a message that tags the bot: the message it replies to and the last
        HISTORY_LIMIT messages of the channel or forum post (core.select_history). [] when Discord refuses."""
        before, replied = [], None
        try:
            before = [h async for h in m.channel.history(limit=core.HISTORY_LIMIT, before=m)]
        except discord.HTTPException as e:
            log.warning('message %s: history not readable: %s', m.id, type(e).__name__)
        ref = getattr(m, 'reference', None)
        # a reply (not a forward) in the same channel: Discord sends the message along, or the bot fetches it
        if ref is not None and ref.message_id and ref.channel_id == m.channel.id \
                and getattr(ref, 'type', discord.MessageReferenceType.default) == discord.MessageReferenceType.default:
            replied = ref.resolved if isinstance(ref.resolved, discord.Message) else None
            if replied is None:
                try:
                    replied = await m.channel.fetch_message(ref.message_id)
                except discord.HTTPException as e:
                    log.info('message %s: replied message not readable: %s', m.id, type(e).__name__)
        return core.select_history(before, m, self.user.id if self.user else None, replied,
                                   thread.name if thread else None, thread.id if thread else None,
                                   self.bot_role_ids(m))

    async def read_message(self, m, store, ask, apply, where, limited=True):
        """_read_message, once at a time for one message: the catch-up may find one that is being read live."""
        if m.id in self.reading:
            return None
        self.reading.add(m.id)
        try:
            return await self._read_message(m, store, ask, apply, where, limited)
        finally:
            self.reading.discard(m.id)

    async def _read_message(self, m, store, ask, apply, where, limited):
        """One message of the bugs or the suggestions channel (live or read back at start) -> what apply made of it, or
        None when it was skipped or failed. ask(text, images, history, thread): the Claude call; apply(cls): stores the
        answer. A message that tags the bot also sends the conversation before it (O1057). limited: counts against the
        author's hourly limit."""
        thread = m.channel if isinstance(m.channel, discord.Thread) else None
        # content, attachments and embeds of the message and of any Discord forwarded snapshots
        body, attachments, embeds = core.message_parts(m)
        bot_id = self.user.id if self.user else None
        roles = self.bot_role_ids(m)
        tagged = core.tags_bot(m.content, bot_id, roles)
        if tagged:
            body = core.strip_bot_tag(body, bot_id, roles)
        # a forum post: the starter message has the thread's id; its title goes in front of the text
        text = core.report_text(body, thread.name if thread else None, bool(thread) and m.id == thread.id)
        idx = core.pick_images([(a.filename, a.content_type, a.size) for a in attachments])
        embed_urls = core.discord_embed_image_urls(embeds, max(0, core.MAX_IMAGES - len(idx)))
        # seen only once classified or skipped on purpose; a failed classification is read again (note_failed)
        if not tagged and len(text.strip()) < 6 and not idx and not embed_urls:
            core.note_seen(store, m.id)
            return None
        if limited and not self.limiter.allow(m.author.id, time.time()):
            log.info('message %s: author over the hourly limit, skipped', m.id)
            core.note_seen(store, m.id)
            return None
        core.note_pending(store, m.id)  # a restart from here on reads it again
        async with self.lock:  # one at a time, so two reports of one bug in a row are seen as duplicates
            history = []
            try:
                images, dropped = await self.read_shots(m.id, [attachments[i] for i in idx], embed_urls,
                                                        core.MAX_IMAGES)
                if tagged:
                    history = await self.read_history(m, thread)
                    for h in core.history_image_order(history):  # numbered after the message's own
                        if len(images) >= core.MAX_IMAGES:
                            break
                        shots, d = await self.read_shots(h['id'], h['atts'], h['urls'], core.MAX_IMAGES - len(images))
                        h['images'] = list(range(len(images) + 1, len(images) + len(shots) + 1))
                        images += shots
                        dropped += d
                if not images and len(text.strip()) < 6 and not history:
                    log.warning('message %s: skipped, %d image(s) dropped and no text', m.id, dropped)
                    core.note_seen(store, m.id)
                    return None
                try:
                    cls = await ask(text, images, history, thread)
                except anthropic.BadRequestError as e:
                    log.error('message %s: classify refused (%s): %s', m.id, len(images), getattr(e, 'message', ''))
                    if not images or (len(text.strip()) < 6 and not history):
                        raise
                    for h in history:
                        h['images'] = []
                    cls = await ask(text, [], history, thread)  # no images
                result = apply(cls)
            except Exception as e:
                log.error('message %s: classify failed: %s', m.id, type(e).__name__)
                if core.note_failed(store, m.id):
                    log.error('message %s: given up after %d failed attempts', m.id, core.FAILED_TRIES)
                await self.warn_failure(type(e).__name__, where)
                return None
            core.note_seen(store, m.id)
        log.info('message %s: kind=%s action=%s id=%s images=%d dropped=%d history=%s', m.id, cls['kind'],
                 result['action'], result.get('bug_id', result.get('id', '-')), len(images), dropped,
                 len(history) if tagged else '-')
        return result

    async def answer(self, m, emoji, text):
        """The reaction and the reply under a player's message; either may be empty."""
        try:
            if emoji:
                await m.add_reaction(emoji)
            if text:
                await m.reply(text, mention_author=False, allowed_mentions=discord.AllowedMentions(users=[m.author]))
        except discord.HTTPException as e:
            log.error('message %s: could not react or reply: %s', m.id, type(e).__name__)

    async def handle_report(self, m, limited=True):
        """One message of the bugs channel."""
        result = await self.read_message(
            m, self.store,
            lambda text, images, history, _: self.claude.classify(text, images, self.store.list('abertos'), history,
                                                                  self.tz),
            lambda cls: core.handle_classification(self.store, cls, m.id, m.author.id, m.jump_url), 'bugs',
            limited)
        if result is None:
            return
        emoji = {'new': '\U0001F41E', 'duplicate': '\U0001F501'}.get(result['action'])
        if not emoji:
            return
        await self.answer(m, emoji, core.reply_text(result, m.author.mention))
        thread = m.channel if isinstance(m.channel, discord.Thread) else None
        if thread is not None:  # the post read: "(em análise)" in front of its title, or as its bug's status asks
            b = self.store.get(result['bug_id']) if result.get('bug_id') else None
            mark = core.mark_for_status(b['status']) if b else core.MARK_REVIEW
            if mark:
                await self.mark_thread(thread.id, mark, mark == core.MARK_DONE)
        if result['notify_owner']:
            await self.dm_owner(core.owner_alert(result['bug'], m.jump_url))

    async def handle_suggestion(self, m, limited=True):
        """One message of the suggestions channel (O1096): stored, answered, and a new one sent to the owner."""
        def ask(text, images, history, thread):
            in_post = thread is not None and m.id != thread.id  # a reply inside a forum post
            about = self.suggest.of_channel(thread.id) if in_post else None
            return self.claude.suggest(text, images, self.suggest.known(), history, self.tz,
                                       core.strip_marks(thread.name) if in_post else '', about['id'] if about else None)
        result = await self.read_message(
            m, self.suggest, ask, lambda cls: sc.handle(self.suggest, cls, m.id, m.author.id, m.jump_url), 'sugestões',
            limited)
        if result is None:
            return
        emoji = {'new': '\U0001F4A1', 'duplicate': '\U0001F501'}.get(result['action'])
        await self.answer(m, emoji, sc.reply_text(result, m.author.mention, self.cfg.bugs_channel_id))
        if emoji and isinstance(m.channel, discord.Thread):
            await self.suggestion_marks_tick()
        if result['action'] == 'new':
            await self.ask_owner()

    async def ask_owner(self):
        """The DM with the buttons for each suggestion the owner was not asked about yet, 10 at a time (every new one,
        and every 5 minutes for those Discord refused)."""
        async with self.dm_lock:
            for x in self.suggest.without_dm()[:10]:
                m = await self.send_owner(sc.owner_text(self.suggest, x['id']), view=self.decision_view)
                if m is None:
                    return
                self.suggest.set_dm(x['id'], m.id)

    async def decide(self, sid, status, note=''):
        """The owner's decision, from the DM or /sugestoes decidir: stored, answered to the players, shown in the DM
        and on the forum post. The same decision again answers nobody. -> the suggestion."""
        old = self.suggest.get(sid)
        x = self.suggest.set_status(sid, status, note)
        if (old['status'], old['note']) == (x['status'], x['note']):
            return x
        log.info('suggestion %d: %s', x['id'], x['status'])
        if x['status'] != 'nova':
            await self.answer_reports(self.suggest, x['id'], lambda who: sc.decision_text(x, who),
                                      '' if x['status'] == 'recusada' else '\u2705')
        if old['dm_message_id']:
            try:
                user = await self.fetch_user(self.cfg.owner_id)
                dm = user.dm_channel or await user.create_dm()
                await dm.get_partial_message(old['dm_message_id']).edit(content=sc.owner_text(self.suggest, x['id']),
                                                                        view=None)
            except discord.HTTPException as e:
                log.info('suggestion %d: DM not edited: %s', x['id'], type(e).__name__)
        await self.suggestion_marks_tick()
        if x['status'] == 'nova':
            await self.ask_owner()
        return x

    async def answer_reports(self, store, item_id, text_of, emoji='\u2705'):
        """Answers the players of a bug or a suggestion under their messages, each player once, at most 5."""
        seen = set()
        for channel_id, message_id, author_id in core.report_targets(store, item_id):
            if author_id in seen:
                continue
            seen.add(author_id)
            try:
                ch = self.get_channel(channel_id) or await self.fetch_channel(channel_id)
                m = await ch.fetch_message(message_id)
                if emoji:
                    await m.add_reaction(emoji)
                await m.reply(text_of('<@%d>' % author_id), mention_author=False,
                              allowed_mentions=discord.AllowedMentions(users=[discord.Object(id=author_id)]))
            except Exception as e:
                log.info('item %d: report %s not answered: %s', item_id, message_id, type(e).__name__)

    async def warn_failure(self, kind, where='bugs'):
        if time.time() - self.last_fail_dm > 3600:
            self.last_fail_dm = time.time()
            await self.dm_owner('Falha ao classificar uma mensagem do canal de %s (%s). Veja os logs: '
                                'chaos-ctl discord-bot logs. Vou avisar de novo só daqui a uma hora.' % (where, kind))

    # ---- patch notes
    async def publish(self, s):
        """Posts the notes and writes the files of the site and the game. The translation comes first, so nothing slow
        runs after the post; s.posted lets a try after an error go on where the post stopped."""
        en_error = None
        if s.en is None:
            try:
                s.en = await self.claude.translate_patch(s.pt)
            except Exception as e:
                en_error = e
        ch = self.get_channel(self.cfg.patch_channel_id) or await self.fetch_channel(self.cfg.patch_channel_id)
        try:
            can_embed = ch.permissions_for(ch.guild.me).embed_links
        except Exception:
            can_embed = True
        if can_embed:
            for i, m in enumerate(post_of(s)):
                if i < s.posted:
                    continue
                embeds = [discord.Embed.from_dict(e) for e in m['embeds']]
                if i == 0 and s.image and embeds:  # the launcher picture under the first card too (O552)
                    embeds[0].set_image(url='attachment://patch.jpg')
                    await ch.send(embeds=embeds, file=discord.File(io.BytesIO(s.image), filename='patch.jpg'),
                                  allowed_mentions=NO_PINGS)
                else:
                    await ch.send(embeds=embeds, allowed_mentions=NO_PINGS)
                s.posted = i + 1
        else:  # no Insert links in the channel: the same post as plain text (O951)
            log.warning('patch channel: no embed_links permission, posting plain text')
            for i, text in enumerate(core.render_plain(s.pt, s.version, s.date, SITE_URL)):
                if i < s.posted:
                    continue
                await ch.send(text, allowed_mentions=NO_PINGS, suppress_embeds=True)
                s.posted = i + 1
        note = ''
        nid = ''
        try:
            if en_error is not None:
                raise en_error
            nid = core.write_site_files(self.cfg.patchnotes_dir, s.date, s.pt, s.en, s.image)
            note = (' Arquivos do site: %s.md e %s.pt-br.md%s (o jogo recebe em até 5 minutos; na hora: Levar patch '
                    'notes ao jogo).' % (nid, nid, ', imagem do launcher %s.jpg' % nid if s.image else ''))
        except Exception as e:
            log.error('site files not written: %s', type(e).__name__)
            note = ' Os arquivos do site NÃO foram gravados (%s).' % type(e).__name__
        self.store.mark_patched(s.bug_ids, s.version or nid or s.date)
        self.store.record_patch(s.version or '', nid, s.bug_ids)
        if s.seen_shas is not None:
            self.store.mark_changes_seen(s.seen_shas, s.newest_sha)
        if s.auto or s.seen_shas is not None:
            self.clear_auto_pending()  # a pending automatic preview is out of date now: its Publicar refuses
        return 'Publicado em <#%d>.%s' % (self.cfg.patch_channel_id, note)

    # ---- the game's changes and the automatic patch (O385)
    def changes_for_patch(self):
        """(export, changes, since, block, used, left_out) for the next patch."""
        export = core.load_changes(self.cfg.changes_path)
        changes, since = core.select_changes(export, self.store.changes_seen(), self.store.patch_last_at(), time.time())
        block, used, left = core.changes_block(changes)
        return export, changes, since, block, used, left

    def session_from(self, version, notes, fixed, export, since, used, left, auto=False):
        return PatchSession(version, core.note_date(self.now_local()), notes['pt'], notes['en'],
                            [b['id'] for b in fixed], [c['sha'] for c in export['commits']] if export else None,
                            export['head'] if export else '', core.changes_summary(used, left, since, export, self.tz),
                            auto=auto)

    def save_auto_pending(self, session):
        self.store.meta_set('auto_pending', core.pending_to_json(session.to_dict(), session.message_id))

    def clear_auto_pending(self):
        self.store.meta_set('auto_pending', '')

    def auto_pending_is(self, message_id):
        return core.pending_message_id(self.store.meta_get('auto_pending')) == message_id

    def restore_auto_pending(self):
        """At start: the buttons of a stored automatic preview work again."""
        raw = self.store.meta_get('auto_pending')
        if not raw:
            return
        data, mid = core.pending_from_json(raw)
        if not data:
            self.clear_auto_pending()
            return
        s = PatchSession.from_dict(data)
        s.message_id = mid
        self.add_view(PatchView(self, s, persistent=True), message_id=mid)
        log.info('automatic preview %s: buttons restored', mid)

    async def auto_loop(self):
        await self.wait_until_ready()
        while not self.is_closed():
            try:
                await self.close_fixed_tick()  # first, so the patch notes of the same update name the bugs
            except Exception as e:
                log.error('fixed bugs: %s', type(e).__name__)
            try:
                await self.thread_marks_tick()  # after the fixed bugs' answers, which would unarchive the post
            except Exception as e:
                log.error('thread marks: %s', type(e).__name__)
            try:
                await self.suggestion_marks_tick()
                await self.ask_owner()
            except Exception as e:
                log.error('suggestions: %s', type(e).__name__)
            try:
                await self.auto_patch_tick()
            except Exception as e:
                log.error('auto patch: %s', type(e).__name__)
            await asyncio.sleep(300)

    async def close_fixed_tick(self):
        """The bugs the commits on the server fix (trailer Fixes-Discord-Bug: N, changes.json `fixes`) become
        Corrigido; each report gets an answer in the channel and the owner a DM."""
        export = core.load_changes(self.cfg.changes_path)
        if not export or not export['fixes']:
            return
        closed = core.apply_fixes(self.store, export['fixes'])
        if not closed:
            return
        for b in closed:
            log.info('bug %d closed by commit (fixed)', b['id'])
            await self.answer_reports(self.store, b['id'], lambda who: core.fixed_reply_text(b, who))
        await self.dm_owner(core.fixed_owner_text(closed))

    async def thread_marks_tick(self):
        """Posts whose title mark is not the one their bugs' status asks for (a fix by commit, /bugs status, the admin
        app's Fechar): "(resolvido)" and archived, or "(em análise)" and open again."""
        for channel_id, mark, archive in core.thread_marks_due(self.store):
            await self.mark_thread(channel_id, mark, archive)

    async def suggestion_marks_tick(self):
        """The same for the suggestions forum: "(vai entrar)", "(não entra)" and "(no jogo)" by the decision."""
        if not self.suggest_channel_id:
            return
        for channel_id, mark, archive in sc.marks_due(self.suggest):
            await self.mark_thread(channel_id, mark, archive, self.suggest, self.suggest_channel_id)

    async def mark_thread(self, channel_id, mark, archive, store=None, parent_id=None):
        """Puts mark in front of a forum post's title and archives it or opens it again; store, parent_id: the bugs'
        unless given. A channel that is no post of that forum is noted and left alone; a refusal (Gerenciar
        threads missing) is tried next time."""
        store, parent_id = store or self.store, parent_id or self.cfg.bugs_channel_id
        try:
            ch = self.get_channel(channel_id) or await self.fetch_channel(channel_id)
        except discord.NotFound:
            core.note_thread_mark(store, channel_id, core.NOT_A_POST)
            return
        except discord.HTTPException as e:
            log.info('post ...%s: not read (%s)', str(channel_id)[-4:], type(e).__name__)
            return
        if not isinstance(ch, discord.Thread) or ch.parent_id != parent_id:
            core.note_thread_mark(store, channel_id, core.NOT_A_POST)
            return
        name = core.marked_name(ch.name, mark)
        try:
            if ch.archived and (name != ch.name or not archive):
                ch = await ch.edit(archived=False)  # Discord refuses any other change to an archived thread
            kw = {}
            if name != ch.name:
                kw['name'] = name
            if bool(ch.archived) != archive:
                kw['archived'] = archive
            if kw:
                await ch.edit(**kw)
        except discord.HTTPException as e:
            log.info('post ...%s: not marked (%s)', str(channel_id)[-4:], type(e).__name__)
            return
        core.note_thread_mark(store, channel_id, mark)
        log.info('post ...%s: %s%s', str(channel_id)[-4:], mark, ', archived' if archive else '')

    async def auto_patch_tick(self):
        export = core.load_changes(self.cfg.changes_path)
        seen, last_at = self.store.changes_seen(), self.store.patch_last_at()
        plan = core.auto_patch_plan(self.cfg.patch_auto, export, self.store.meta_get('auto_head'), seen, last_at,
                                    time.time())
        if plan['action'] == 'none':
            return
        self.store.meta_set('auto_head', plan['head'])  # one attempt per head: never twice for the same changes
        if plan['action'] == 'skip':
            log.info('auto patch: head %s has no new player-facing change', plan['head'][:12])
            return
        block, used, left = core.changes_block(plan['changes'])
        fixed = self.store.fixed_unpatched()
        version = core.auto_version(self.now_local())
        try:
            notes = await self.claude.write_patch(fixed, version, '', block)
        except Exception as e:
            log.error('auto patch: notes not written: %s', type(e).__name__)
            await self.dm_owner('Não consegui escrever o patch automático (%s). Use /patch gerar.' % type(e).__name__)
            return
        if notes is None:
            log.info('auto patch: head %s, %d changes, nothing players notice', plan['head'][:12], used)
            self.store.mark_changes_seen([c['sha'] for c in export['commits']], export['head'])
            return
        s = self.session_from(version, notes, fixed, export, plan['since'], used, left, auto=True)
        if plan['publish']:
            try:
                msg = await self.publish(s)
            except Exception as e:
                log.error('auto patch: publish failed: %s', type(e).__name__)
                await self.dm_owner('O patch automático não foi publicado (%s). Use /patch gerar.' % type(e).__name__)
                return
            log.info('auto patch: published %s (%d changes)', version, used)
            await self.dm_owner('Patch automático %s depois da atualização do servidor. %s' % (version, msg))
            return
        await self.retire_auto_preview()
        user = await self.fetch_user(self.cfg.owner_id)
        view = PatchView(self, s, persistent=True)
        text = 'Patch automático depois da atualização do servidor. ' + preview_text(s, self.cfg.patch_channel_id)
        m = await user.send(text, embeds=embeds_of(s), view=view, allowed_mentions=NO_PINGS)
        s.message_id = m.id
        self.save_auto_pending(s)
        log.info('auto patch: preview %s sent to the owner (%d changes)', version, used)

    async def retire_auto_preview(self):
        """A newer automatic preview replaces the old one: its message loses the buttons."""
        raw = self.store.meta_get('auto_pending')
        if not raw:
            return
        self.clear_auto_pending()
        mid = core.pending_message_id(raw)
        if mid is None:
            return
        try:
            user = await self.fetch_user(self.cfg.owner_id)
            ch = user.dm_channel or await user.create_dm()
            old = await ch.fetch_message(mid)
            await old.edit(content='Substituída por uma prévia mais nova (abaixo).', embeds=[], view=None)
        except Exception as e:
            log.info('old automatic preview not edited: %s', type(e).__name__)


def register_commands(bot):
    bugs = app_commands.Group(name='bugs', description='Bugs relatados pelos jogadores', guild_only=True)
    patch = app_commands.Group(name='patch', description='Patch notes', guild_only=True)
    store, claude = bot.store, bot.claude

    async def fail(interaction, e):
        text = str(e) if isinstance(e, core.BotError) else 'Erro (%s). Veja os logs.' % type(e).__name__
        if not isinstance(e, core.BotError):
            log.error('command failed: %s', type(e).__name__)
        if interaction.response.is_done():
            await interaction.followup.send(text, ephemeral=True)
        else:
            await interaction.response.send_message(text, ephemeral=True)

    @bugs.command(name='lista', description='Lista de bugs por gravidade e número de relatos')
    @app_commands.describe(status='Qual lista (padrão: abertos)')
    @app_commands.choices(status=LIST_CHOICES)
    async def lista(interaction: discord.Interaction, status: app_commands.Choice[str] = None):
        if not await bot.guard(interaction):
            return
        try:
            rows = store.list(status.value if status else 'abertos')
            await interaction.response.send_message(core.format_bug_list(rows), ephemeral=True)
        except Exception as e:
            await fail(interaction, e)

    @bugs.command(name='ver', description='Detalhes de um bug')
    @app_commands.describe(id='Número do bug')
    async def ver(interaction: discord.Interaction, id: int):
        if not await bot.guard(interaction):
            return
        try:
            emb = discord.Embed(description=core.format_bug_detail(store, id), color=core.EMBED_COLOR)
            await interaction.response.send_message(embed=emb, ephemeral=True)
        except Exception as e:
            await fail(interaction, e)

    @bugs.command(name='status', description='Muda o status de um bug')
    @app_commands.describe(id='Número do bug', novo_status='Novo status', duplicado_de='Número do bug original (para duplicado)',
                           nota='Nota curta (aparece em /bugs ver)')
    @app_commands.choices(novo_status=STATUS_CHOICES)
    async def status(interaction: discord.Interaction, id: int, novo_status: app_commands.Choice[str],
                     duplicado_de: int = None, nota: str = None):
        if not await bot.guard(interaction):
            return
        try:
            b = store.set_status(id, novo_status.value, duplicado_de, nota)
            await interaction.response.send_message('Bug #%d agora está **%s**.' % (b['id'], core.STATUS_LABEL[b['status']]),
                                                    ephemeral=True)
        except Exception as e:
            await fail(interaction, e)

    @bugs.command(name='exportar', description='Baixa os bugs em Markdown')
    @app_commands.describe(incluir_fechados='Inclui corrigidos, duplicados e não-bugs')
    async def exportar(interaction: discord.Interaction, incluir_fechados: bool = False):
        if not await bot.guard(interaction):
            return
        try:
            data = core.export_markdown(store, incluir_fechados).encode('utf-8')
            await interaction.response.send_message('Exportado.', ephemeral=True,
                                                    file=discord.File(io.BytesIO(data), filename='bugs.md'))
        except Exception as e:
            await fail(interaction, e)

    @bugs.command(name='resumo', description='O Claude sugere prioridades e bugs com causa provável em comum')
    async def resumo(interaction: discord.Interaction):
        if not await bot.guard(interaction):
            return
        try:
            await interaction.response.defer(ephemeral=True)
            rows = store.list('abertos')
            if not rows:
                await interaction.followup.send('Nenhum bug aberto.', ephemeral=True)
                return
            await interaction.followup.send(await claude.priorities(rows), ephemeral=True)
        except Exception as e:
            await fail(interaction, e)

    @patch.command(name='gerar', description='Escreve patch notes a partir dos bugs corrigidos')
    @app_commands.describe(versao='Versão ou nome do patch (ex.: 0.9.3)', extras='Outras mudanças para incluir (texto livre)',
                           imagem='Imagem do card no launcher (PNG, JPEG ou WebP; vira 872x400)')
    async def gerar(interaction: discord.Interaction, versao: str, extras: str = '',
                    imagem: discord.Attachment = None):
        if not await bot.guard(interaction):
            return
        try:
            await interaction.response.defer(ephemeral=True)
            image = await read_launcher_image(imagem) if imagem is not None else None
            fixed = store.fixed_unpatched()
            export, changes, since, block, used, left = bot.changes_for_patch()
            if not fixed and not extras.strip() and not changes:
                await interaction.followup.send(core.nothing_new_text(since or store.patch_last_at(), bot.tz),
                                                ephemeral=True)
                return
            notes = await claude.write_patch(fixed, versao, extras, block)
            if notes is None:
                await interaction.followup.send('O Claude não achou nada que os jogadores notem nas %d mudanças do '
                                                'jogo. Passe o texto em extras se quiser um patch mesmo assim.' % used,
                                                ephemeral=True)
                return
            s = bot.session_from(core.clean_line(versao, 40), notes, fixed, export, since, used, left)
            s.image = image
            await interaction.followup.send(preview_text(s, bot.cfg.patch_channel_id), embeds=embeds_of(s),
                                            view=PatchView(bot, s), ephemeral=True)
        except Exception as e:
            await fail(interaction, e)

    @patch.command(name='escrever', description='Escreve patch notes à mão, com prévia')
    @app_commands.describe(versao='Versão ou nome do patch (opcional)',
                           imagem='Imagem do card no launcher (PNG, JPEG ou WebP; vira 872x400)')
    async def escrever(interaction: discord.Interaction, versao: str = '', imagem: discord.Attachment = None):
        if not await bot.guard(interaction):
            return
        why = core.check_launcher_attachment(imagem.filename, imagem.content_type, imagem.size) if imagem else None
        if why:  # refused before the form, so nothing typed is lost
            await interaction.response.send_message('A imagem não serve: %s.' % why, ephemeral=True)
            return
        await interaction.response.send_modal(WriteModal(bot, core.clean_line(versao, 40), imagem))

    sug = app_commands.Group(name='sugestoes', description='Sugestões dos jogadores', guild_only=True)

    @sug.command(name='lista', description='Lista de sugestões, as mais pedidas primeiro')
    @app_commands.describe(decisao='Qual lista (padrão: esperando decisão)')
    @app_commands.choices(decisao=DECISION_CHOICES + [app_commands.Choice(name='Todas', value='todos')])
    async def sug_lista(interaction: discord.Interaction, decisao: app_commands.Choice[str] = None):
        if not await bot.guard(interaction):
            return
        try:
            rows = bot.suggest.list(decisao.value if decisao else 'nova')
            await interaction.response.send_message(sc.format_list(rows), ephemeral=True)
        except Exception as e:
            await fail(interaction, e)

    @sug.command(name='ver', description='Detalhes de uma sugestão')
    @app_commands.describe(id='Número da sugestão')
    async def sug_ver(interaction: discord.Interaction, id: int):
        if not await bot.guard(interaction):
            return
        try:
            emb = discord.Embed(description=sc.format_detail(bot.suggest, id), color=core.EMBED_COLOR)
            await interaction.response.send_message(embed=emb, ephemeral=True)
        except Exception as e:
            await fail(interaction, e)

    @sug.command(name='decidir', description='Decide uma sugestão; o bot responde aos jogadores no canal')
    @app_commands.describe(id='Número da sugestão', decisao='A decisão', motivo='Motivo (o jogador lê)')
    @app_commands.choices(decisao=DECISION_CHOICES)
    async def sug_decidir(interaction: discord.Interaction, id: int, decisao: app_commands.Choice[str],
                          motivo: str = ''):
        if not await bot.guard(interaction):
            return
        try:
            await interaction.response.defer(ephemeral=True)
            x = await bot.decide(id, decisao.value, motivo)
            await interaction.followup.send('Sugestão #%d: **%s**.' % (x['id'], sc.STATUS_LABEL[x['status']]),
                                            ephemeral=True)
        except Exception as e:
            await fail(interaction, e)

    @sug.command(name='exportar', description='Baixa todas as sugestões em Markdown')
    async def sug_exportar(interaction: discord.Interaction):
        if not await bot.guard(interaction):
            return
        try:
            data = sc.export_markdown(bot.suggest).encode('utf-8')
            await interaction.response.send_message('Exportado.', ephemeral=True,
                                                    file=discord.File(io.BytesIO(data), filename='sugestoes.md'))
        except Exception as e:
            await fail(interaction, e)

    ann = app_commands.Group(name='anuncios', description='Posts agendados do canal de anúncios')

    @ann.command(name='lista', description='Os posts agendados, com a hora e o estado')
    async def ann_lista(interaction: discord.Interaction):
        if not await bot.guard(interaction):
            return
        try:
            if not bot.announce_channel_id:
                raise core.BotError('o arquivo dos anúncios não abriu; veja os logs')
            text = ac.list_text(bot.store, bot.announcements, bot.announce_channel_id)
            await interaction.response.send_message(text[:2000], ephemeral=True)
        except Exception as e:
            await fail(interaction, e)

    @ann.command(name='mudar', description='Muda a data e a hora de um post que ainda não saiu')
    @app_commands.describe(id='O id em /anuncios lista', quando='DD/MM/AAAA HH:MM, hora de São Paulo')
    async def ann_mudar(interaction: discord.Interaction, id: str, quando: str):
        if not await bot.guard(interaction):
            return
        try:
            t = ac.move(bot.store, bot.announcements, id, quando, bot.now_local().replace(tzinfo=None))
            await interaction.response.send_message('O post `%s` sai em %s.' % (id, ac.label_at(t)), ephemeral=True)
        except ac.AnnounceError as e:
            await fail(interaction, core.BotError(str(e)))
        except Exception as e:
            await fail(interaction, e)

    @ann.command(name='cancelar', description='Cancela um post que ainda não saiu')
    @app_commands.describe(id='O id em /anuncios lista')
    async def ann_cancelar(interaction: discord.Interaction, id: str):
        if not await bot.guard(interaction):
            return
        try:
            ac.cancel(bot.store, bot.announcements, id)
            await interaction.response.send_message('O post `%s` não vai sair.' % id, ephemeral=True)
        except ac.AnnounceError as e:
            await fail(interaction, core.BotError(str(e)))
        except Exception as e:
            await fail(interaction, e)

    bot.tree.add_command(ann)
    bot.tree.add_command(bugs)
    bot.tree.add_command(sug)
    bot.tree.add_command(patch)


def main():
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s: %(message)s')
    try:
        cfg = core.load_config(os.environ)
    except core.BotError as e:
        print('chaosbot: configuração incompleta: %s' % e, file=sys.stderr)
        return 2
    global SITE_URL
    SITE_URL = cfg.site_url
    import anthropic
    store = core.Store(cfg.db_path)
    claude = ClaudeClient(anthropic.AsyncAnthropic(api_key=cfg.api_key), cfg.model, cfg.fallbacks)
    bot = BugBot(cfg, store, claude, sc.SuggestionStore(cfg.suggestions_path))
    log.info('starting; model %s, fallbacks %s', cfg.model, 'on' if cfg.fallbacks else 'off')
    bot.run(cfg.token, log_handler=None)
    return 0


if __name__ == '__main__':
    sys.exit(main())
