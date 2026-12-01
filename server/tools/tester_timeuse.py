#!/usr/bin/env python3
"""Bots act like players: a time budget, needs put aside, talk in passing, the idle and crowd guards (O819, server/README.md
"Bots act like players (O819)"; tests: tester_timeuse_test.py).

The owner (live run, 2026-11-30): about 20 testers of level 1200+ stood still in one temple for 30 minutes at full health, crowding one
spot, and others stood talking ("e ai", "salve salve", "oi") the whole time. A test run is worthless while they stand. The causes in the
code (testers.py, the O803 to O818 needs):

  * every town need (shops, codex, daily, market, bank, guild ...) pulled the bot to town on its own and none of them gave way to the hunt:
    `TesterBot.decide` weighed a dozen of them each pick, the walk back to the hunt (`back`) was one of three best at most, and every errand
    ended in the temple with `hunt_since` cleared, so the next pick was another town need
  * a need that could not act (closed mode off, nothing due, a refusal) returned at once without moving its own timer, and was picked again
    a second later, in the temple
  * talk (`pm`) was a behaviour of its own: picked, a line said, back to the pick, all standing; the greeting of a tester near came every
    5 s to the next tester in sight, once per ten minutes per pair, so a crowd of 20 greeted itself round
  * the stand watch (tester_explore.IdleWatch) only counted: nothing moved a bot that stood, and a cast in the temple reset it

This file holds the pure parts the decide loop uses against that:

  * BUDGET: the shares and caps in one place, each with its reason
  * bucket_of(): field / town / talk / rest / other of a behaviour
  * Budget: per bot, field stints and town trips; town needs wait for the trip (an urgent one starts it), the trip bunches the errands and
    ends, the stint after it is sized so the field share comes back to the target
  * Aside: a need that could not act is put aside for a cool-off that grows on repeats, with its reason for the report
  * Greetings: one greeting per pair of bots per hour, one answer to it, no greeting back and forth
  * SpotWatch: the seconds a bot stood within a few tiles outside a fight, a window it needs, a group wait or a rest it needs
  * crowd_leavers(): who leaves a temple crowd first (no town errand first)
  * Stats: the run's table (run.json `timeuse`) and report_lines() for the section "Time use (O819)"

Standard library only.
"""

# ------------------------------------------------------------------------------------------------ the budget, in one place
BUDGET = {
    # a player out of town spends most of the session at its hunt; the owner asked for about two thirds to three quarters in the field
    'field_target': 0.70,
    'field_min': 0.65,
    'field_max': 0.75,
    # a stint in the field between two town trips: under 5 minutes a hunt never warms up, over 30 the bag and the potions run out
    'stint_min': 300.0,
    'stint_max': 1800.0,
    # a town trip: at most this long and this many errands, then the bot leaves again (a person sells, banks, buys, looks at a window or two)
    'trip_max': 420.0,
    'trip_errands': 6,
    # the length a trip is assumed to take before any was seen (sizes the first stint)
    'trip_guess': 300.0,
    # a town need below this score is not worth a trip of its own, and a trip ends when none above it is left; while the field share is above
    # the target the small errands (a look at a window now and then) are worth it too: the low score
    'trip_min_score': 15.0,
    'trip_min_low': 4.0,
    # a town need at or above this score goes now, also in the middle of a stint (potions under the mark, a full bag, an invite, a deal
    # that waits for its move, the daily reward of a new day): it starts the trip, and the other errands due go with it
    'urgent_score': 50.0,
    # in a trip the walk back and the hunt wait until the errands are done (the trip's end sends the bot out), the other field needs are held
    # under trip_back_cap, so the errands go first (a quest or a dungeon taken anyway is done and the errands go on after it); an explicit
    # walk back after a rest does not wait, nor a need where someone waits for the bot (an invite, a match, a deal at or above waiting_score)
    'trip_back_cap': 30.0,
    # while the field share is above the target the field needs of a trip are held lower still: the errands are the time off the field
    'trip_back_cap_low': 8.0,
    'waiting_score': 85.0,
}
ASIDE = {
    # a need that could not act waits this long, doubled on each repeat, up to the cap; a success clears its count
    'base': 120.0,
    'grow': 2.0,
    'cap': 1800.0,
    'reasons_kept': 4,
}
TALK = {
    # one greeting per pair of bots per hour, one answer to it within this window, never one back and forth
    'greet_every': 3600.0,
    'answer_window': 60.0,
    # a line said in passing (on the walk, at the hunt, in the party): at most one per bot in this many seconds, with this chance per pick
    'side_every': (90.0, 240.0),
    'side_p': 0.05,
    # a talk never holds the bot longer than this (the send is at once; the guard checks the behaviour's own time)
    'hold_max': 3.0,
}
IDLE = {
    # a bot that stood within RADIUS tiles for LIMIT seconds outside a fight, a window it needs, a group wait or a rest it needs is a finding
    # and is sent hunting; GRACE seconds of standing go to the idle bucket of the time use
    'radius': 3,
    'limit': 60.0,
    'grace': 20.0,
    # a window or an errand that holds the bot in place is exempt this long at one spot, then it counts again (a shop is not a home)
    'exempt_max': 180.0,
    # the position is asked from the helper this often when the staff map does not ask it already
    'poll': 15.0,
}
CROWD = {
    # more testers than this standing in one temple area: the ones with no town errand leave first
    'max': 5,
    'radius': 10,
    'every': 10.0,
}
SPOTS_KEPT = 200
FIELD = frozenset({'hunt', 'back', 'explore', 'grouprun', 'groupwait', 'quest', 'event', 'pvp', 'party', 'loot'})
TOWN = frozenset({'shop', 'shops', 'exchange', 'depot', 'bank', 'house', 'market', 'trade', 'auction', 'codex', 'achieve', 'daily', 'weekly',
                  'craft', 'wager', 'style', 'keep', 'npc', 'town', 'relog', 'opcodes', 'guild'})
TALKING = frozenset({'pm'})
NEVER_ASIDE = frozenset({'hunt', 'back', 'rest', 'wander', 'groupwait', 'checks', 'keytest', 'journey', 'hold'})
# behaviours that hold the bot in place for a reason: a window, a trade, a group wait (exempt from the idle guard up to exempt_max)
HOLDS = frozenset({'shop', 'shops', 'exchange', 'market', 'trade', 'auction', 'bank', 'depot', 'house', 'craft', 'wager', 'groupwait',
                   'grouprun', 'checks', 'keytest', 'journey', 'hold', 'pvp', 'event'})
BUCKETS = ('field', 'town', 'talk', 'rest', 'idle', 'other')


def bucket_of(name, at_hunt=False):
    """the time-use bucket of a behaviour: field (out of town: hunt, dungeons, rifts, quests, the walk there), town (the errands), talk, rest
    (a rest it needs), other (the checks, the journey, the video hold: their own rules)"""
    if name in FIELD:
        return 'field'
    if name == 'wander':
        return 'field' if at_hunt else 'town'
    if name in TOWN:
        return 'town'
    if name in TALKING:
        return 'talk'
    if name == 'rest':
        return 'rest'
    return 'other'


def cheb(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def _pos(p):
    if isinstance(p, (list, tuple)) and len(p) == 3 and all(isinstance(v, int) and not isinstance(v, bool) for v in p):
        return tuple(p)
    return None


# ------------------------------------------------------------------------------------------------ field stints and town trips
class Budget:
    """per bot: mode 'trip' (town errands go, bunched) or 'field' (only the field and the urgent go). A session starts with a trip (the
    errands of the login: the daily reward, a sale); a trip ends after trip_errands errands, trip_max seconds or when no town need is worth
    it, and the stint after it is sized so the field share reaches the target at the end of the next trip"""

    def __init__(self, cfg=None, stats=None):
        self.cfg = dict(BUDGET, **(cfg or {}))
        self.stats = stats   # the run's table (new_stats): trips counted there too
        self.mode = None
        self.since = 0.0
        self.until = 0.0
        self.errands = 0
        self.trips = 0
        self.trip_secs = []
        self.secs = {b: 0.0 for b in BUCKETS}
        self.why = ''

    def add(self, bucket, seconds):
        if seconds > 0 and bucket in self.secs:
            self.secs[bucket] += seconds

    def town_secs(self):
        return sum(v for k, v in self.secs.items() if k not in ('field', 'other'))

    def trip_used(self, now):
        """the seconds of the trip spent off the field (a quest or a dungeon in the middle of it does not count)"""
        return max(0.0, self.town_secs() - getattr(self, 'mark', 0.0))

    def share(self):
        """the field share of the session so far (the other bucket left out: the checks and the journey are not play)"""
        total = sum(v for k, v in self.secs.items() if k != 'other')
        return self.secs['field'] / total if total > 0 else None

    def start(self, now):
        if self.mode is None:
            self.begin_trip(now, 'in game: the errands of the login first')

    def begin_trip(self, now, why, urgent=False):
        self.mode, self.since, self.errands, self.why = 'trip', now, 0, why
        self.mark = self.town_secs()
        self.trips += 1
        if self.stats is not None:
            self.stats['trips'] = int(self.stats.get('trips') or 0) + 1
            if urgent:
                self.stats['urgent_trips'] = int(self.stats.get('urgent_trips') or 0) + 1

    def stint_for(self, now):
        """the next stint: f + s = target * (T + s + trip) -> s, clamped"""
        c = self.cfg
        t = sum(v for k, v in self.secs.items() if k != 'other')
        trip = sum(self.trip_secs[-5:]) / len(self.trip_secs[-5:]) if self.trip_secs else c['trip_guess']
        tg = c['field_target']
        s = (tg * (t + trip) - self.secs['field']) / max(0.05, 1.0 - tg)
        return max(c['stint_min'], min(c['stint_max'], s))

    def end_trip(self, now, why):
        self.trip_secs.append(self.trip_used(now))
        del self.trip_secs[:-10]
        if self.stats is not None:
            self.stats['trip_secs'] = round(float(self.stats.get('trip_secs') or 0) + self.trip_secs[-1], 1)
        self.mode, self.since, self.why = 'field', now, why
        self.until = now + self.stint_for(now)

    def errand_done(self, name):
        if self.mode == 'trip' and name in TOWN:
            self.errands += 1

    def town_due(self, scores, ready):
        """(name, score) of the best town need worth a trip, or None (the small errands too while the field share is above the target)"""
        sh = self.share()
        low = self.cfg['trip_min_low'] if sh is not None and sh > self.cfg['field_target'] else self.cfg['trip_min_score']
        rows = [(v, k) for k, (v, _) in scores.items() if k in TOWN and (ready is None or k in ready) and v >= low]
        return max(rows)[::-1] if rows else None

    def urgent(self, scores, ready):
        rows = [(v, k) for k, (v, _) in scores.items() if k in TOWN and (ready is None or k in ready) and v >= self.cfg['urgent_score']]
        return max(rows)[::-1] if rows else None

    def filter(self, scores, ready, now, want_back=False):
        """-> (scores, ready) for tester_explore.choose: in a stint the town needs wait (an urgent one starts a trip); in a trip the errands
        go first and the hunt waits; the mode changes when its time, its errands or its reasons run out"""
        c = self.cfg
        self.start(now)
        if self.mode == 'field':
            u = self.urgent(scores, ready)
            if u is not None:
                self.begin_trip(now, 'an urgent errand (%s, score %d): a town trip now' % (u[0], round(u[1])), urgent=True)
            elif now >= self.until:
                due = self.town_due(scores, ready)
                if due is not None:
                    self.begin_trip(now, 'the field stint is over: a town trip (%s first)' % due[0])
                else:
                    self.until = now + c['stint_min'] / 2.0   # nothing in town worth it: hunt on
        elif self.mode == 'trip':
            over = None
            if self.errands >= c['trip_errands']:
                over = '%d errands done: back to the field' % self.errands
            elif self.trip_used(now) >= c['trip_max'] or now - self.since >= 3 * c['trip_max']:
                over = 'the town trip took %d s: back to the field' % round(now - self.since)
            elif self.town_due(scores, ready) is None:
                over = 'no town errand left: back to the field'
            if over:
                self.end_trip(now, over)
        out = dict(scores)
        rd = None if ready is None else set(ready)
        if self.mode == 'field':
            for k in list(out):
                if k in TOWN:
                    out.pop(k)
        else:
            sh = self.share()
            cap = c['trip_back_cap_low'] if sh is not None and sh > c['field_target'] else c['trip_back_cap']
            for k in list(out):
                if k in TOWN or k == 'rest' or (k == 'back' and want_back):
                    continue
                if k in ('back', 'hunt'):
                    out.pop(k)
                elif cap < out[k][0] < c['waiting_score']:
                    out[k] = (cap, out[k][1] + ' (after the town errands)')
        return out, rd

    def picked(self, name, now):
        """the need the bot took: a field need in a trip ends the trip (it leaves town)"""
        if self.mode == 'trip' and name in ('back', 'hunt'):
            self.end_trip(now, 'left town for %s' % name)

    def words(self, now):
        sh = self.share()
        share = 'field %d %%' % round(100 * sh) if sh is not None else 'field -'
        if self.mode == 'trip':
            return 'time use: %s, on a town trip (%d errands, %d s)' % (share, self.errands, round(self.trip_used(now)))
        return 'time use: %s, in the field (%d s of the stint left)' % (share, max(0, round(self.until - now)))


# ------------------------------------------------------------------------------------------------ needs that could not act
class Aside:
    """a need that could not act (refused, closed mode off, nothing due, an error) waits base * grow^(n-1) seconds (capped) before it may be
    picked again; a success clears its count"""

    def __init__(self, cfg=None):
        self.cfg = dict(ASIDE, **(cfg or {}))
        self.until = {}
        self.n = {}
        self.why = {}

    def put(self, name, now, why=''):
        if name in NEVER_ASIDE:
            return None
        c = self.cfg
        n = self.n[name] = self.n.get(name, 0) + 1
        wait = min(c['cap'], c['base'] * c['grow'] ** (n - 1))
        self.until[name] = now + wait
        self.why[name] = str(why or 'nothing to do')[:90]
        return wait

    def ok(self, name):
        self.n.pop(name, None)

    def blocked(self, now):
        return {k for k, t in self.until.items() if t > now}


# ------------------------------------------------------------------------------------------------ greetings
class Greetings:
    """the run's greetings by pair of bots: one greeting an hour per pair (whoever greets first), one answer to it"""

    def __init__(self, cfg=None):
        self.cfg = dict(TALK, **(cfg or {}))
        self.at = {}
        self.answered = {}

    @staticmethod
    def key(a, b):
        return (a, b) if a <= b else (b, a)

    def may_greet(self, a, b, now):
        t = self.at.get(self.key(a, b))
        return t is None or now - t >= self.cfg['greet_every']

    def greet(self, a, b, now):
        """True (and noted) when `a` may greet `b` now"""
        if not self.may_greet(a, b, now):
            return False
        k = self.key(a, b)
        self.at[k] = now
        self.answered.pop(k, None)
        return True

    def may_answer(self, a, b, now):
        """True (and noted) when `a` may answer a greeting of `b`: one answer to a greeting of the last answer_window seconds"""
        k = self.key(a, b)
        t = self.at.get(k)
        if t is None:
            self.at[k] = now   # a greeting the run did not note (a real player's word): answered once, the pair is greeted
            self.answered[k] = now
            return True
        if k in self.answered or now - t > self.cfg['answer_window']:
            return False
        self.answered[k] = now
        return True


# ------------------------------------------------------------------------------------------------ standing in one place
class SpotWatch:
    """the seconds the bot stood within IDLE radius of one spot, counting only time that is not exempt (a fight, a rest it needs, a group
    wait; a window or an errand up to exempt_max at one spot)"""

    def __init__(self, cfg=None):
        self.cfg = dict(IDLE, **(cfg or {}))
        self.anchor = None
        self.stood = 0.0
        self.exempt = 0.0
        self.last = None

    def feed(self, now, pos, fight=False, hold=False, need_rest=False):
        """one look: -> the seconds stood (not exempt) at the spot"""
        p = _pos(pos)
        dt = 0.0 if self.last is None else max(0.0, min(5.0, now - self.last))
        self.last = now
        if p is None:
            return self.stood
        if self.anchor is None or p[2] != self.anchor[2] or cheb(p, self.anchor) > self.cfg['radius']:
            self.anchor, self.stood, self.exempt = p, 0.0, 0.0
            return 0.0
        if fight or need_rest:
            self.stood = 0.0
            return 0.0
        if hold and self.exempt < self.cfg['exempt_max']:
            self.exempt += dt
            return self.stood
        self.stood += dt
        return self.stood

    def due(self):
        return self.anchor is not None and self.stood >= self.cfg['limit']

    def idle(self):
        return self.stood >= self.cfg['grace']

    def reset(self):
        self.anchor, self.stood, self.exempt = None, 0.0, 0.0


def crowd_leavers(rows, cap=None):
    """the names that leave a crowd: rows [(name, has_errand, stood_seconds)] of the testers standing in one temple area; when there are more
    than `cap`, the ones with no town errand leave first, the longest standing first, until `cap` are left"""
    cap = CROWD['max'] if cap is None else cap
    rows = list(rows or [])
    if len(rows) <= cap:
        return set()
    order = sorted(rows, key=lambda r: (bool(r[1]), -float(r[2] or 0), r[0]))
    return {r[0] for r in order[:len(rows) - cap]}


def crowd_of(me, pos, others, radius=None):
    """the testers within `radius` tiles of `pos` on its floor (others: [(name, pos, ...)]), `me` included"""
    radius = CROWD['radius'] if radius is None else radius
    p = _pos(pos)
    if p is None:
        return []
    out = []
    for row in others:
        q = _pos(row[1])
        if q is not None and q[2] == p[2] and cheb(p, q) <= radius:
            out.append(row)
    return out


# ------------------------------------------------------------------------------------------------ the run's table and the report
def new_stats():
    return {'secs': {b: 0.0 for b in BUCKETS}, 'by': {}, 'idle_spots': {}, 'aside': {}, 'guards': {'idle': 0, 'crowd': 0},
            'trips': 0, 'trip_secs': 0.0, 'urgent_trips': 0, 'greet_skipped': 0, 'side_lines': 0, 'talk_hold_max': 0.0}


def add_secs(st, bucket, name, seconds):
    if st is None or seconds <= 0:
        return
    st['secs'][bucket] = round(st['secs'].get(bucket, 0.0) + seconds, 2)
    if name:
        st['by'][name] = round(st['by'].get(name, 0.0) + seconds, 2)


def note_idle_spot(st, pos, goal):
    p = _pos(pos)
    if st is None or p is None:
        return
    k = '%d,%d,%d' % p
    row = st['idle_spots'].get(k)
    if row is None:
        if len(st['idle_spots']) >= SPOTS_KEPT:
            return
        row = st['idle_spots'][k] = {'n': 0, 'goals': {}}
    row['n'] += 1
    row['goals'][goal] = row['goals'].get(goal, 0) + 1


def note_aside(st, name, why):
    if st is None:
        return
    row = st['aside'].setdefault(name, {'n': 0, 'why': {}})
    row['n'] += 1
    w = str(why or 'nothing to do')[:90]
    if w in row['why'] or len(row['why']) < ASIDE['reasons_kept']:
        row['why'][w] = row['why'].get(w, 0) + 1


def shares(st):
    secs = (st or {}).get('secs') or {}
    total = sum(v for k, v in secs.items() if k != 'other')
    return {k: (secs.get(k, 0.0) / total if total > 0 else 0.0) for k in ('field', 'town', 'talk', 'rest', 'idle')}, total


def report_lines(st):
    """the section "Time use (O819)" (st: run.json `timeuse`)"""
    out = []
    if not st:
        return out
    sh, total = shares(st)
    out.append('== Time use (O819)')
    out.append('  share of the play time (%.1f bot-hours): field %d %%, town %d %%, talk %d %%, rest %d %%, idle %d %% (target field %d-%d %%)%s' % (
        total / 3600.0, round(100 * sh['field']), round(100 * sh['town']), round(100 * sh['talk']), round(100 * sh['rest']), round(100 * sh['idle']),
        round(100 * BUDGET['field_min']), round(100 * BUDGET['field_max']),
        '' if total <= 0 or BUDGET['field_min'] <= sh['field'] <= BUDGET['field_max'] else ': OUTSIDE THE TARGET'))
    by = st.get('by') or {}
    if by:
        out.append('  time by behaviour: ' + ', '.join('%s %d min' % (k, round(by[k] / 60.0)) for k in sorted(by, key=lambda k: (-by[k], k))[:14]))
    trips = int(st.get('trips') or 0)
    out.append('  town trips: %d (%d started by an urgent errand), %.1f min each on average; lines said in passing: %d; greetings skipped '
               '(the pair greeted within the hour): %d; longest talk hold %.1f s' % (
                   trips, int(st.get('urgent_trips') or 0), (float(st.get('trip_secs') or 0) / trips / 60.0) if trips else 0.0,
                   int(st.get('side_lines') or 0), int(st.get('greet_skipped') or 0), float(st.get('talk_hold_max') or 0)))
    g = st.get('guards') or {}
    out.append('  guards: idle %d (stood over %d s, sent hunting), crowd %d (left a temple crowd of more than %d)' % (
        int(g.get('idle') or 0), round(IDLE['limit']), int(g.get('crowd') or 0), CROWD['max']))
    spots = st.get('idle_spots') or {}
    if spots:
        top = sorted(spots, key=lambda k: (-spots[k]['n'], k))[:8]
        out.append('  top idle spots: ' + '; '.join('%s x%d (%s)' % (k, spots[k]['n'], ', '.join(
            '%s %d' % (gk, gv) for gk, gv in sorted(spots[k]['goals'].items(), key=lambda x: (-x[1], x[0]))[:3])) for k in top))
    aside = st.get('aside') or {}
    if aside:
        out.append('  needs put aside (could not act; a cool-off of %d s doubling to %d min, never picked again at once):' % (
            ASIDE['base'], ASIDE['cap'] // 60))
        for k in sorted(aside, key=lambda k: (-aside[k]['n'], k))[:12]:
            w = aside[k]['why']
            out.append('    %s %d: %s' % (k, aside[k]['n'], '; '.join('%s (%d)' % (x, w[x]) for x in sorted(w, key=lambda x: (-w[x], x)))))
    return out
