#!/usr/bin/env python3
"""Guard for engine src-patch 0106: a retry on the login waiting list renews the timeout, never the guid (S4).

An entry of the list is std::pair<int64_t timeout, uint32_t guid>. The base's clientLogin wrote the new timeout of a
player who still has to wait into `second`, the guid: the next retry no longer found the player, who went back to the
end of the list. Without a source tree this test
  - checks the patch shape (one file, one changed line) and applies it to a file rebuilt from its own hunk, in pure
    Python and, when there is one, with the patch program (--fuzz=0);
  - runs a model of clientLogin that writes the pair member the line before and after the patch really names: the old
    line must lose the places, the new one must keep them.
SRC_TREE=DIR (a base server folder with 0001-0105, 0106 applied or not; ci.yml, job live-pair, makes one from
windows-assets) also checks the patch and every use of the pair on the real protocolgame.cpp and, with a g++, compiles
the real waiting list code of before and after the patch with stubs and runs the same scenario on both.

Run: python3 -I server/tools/login_queue_expiry_patch_test.py   (Windows too: needs neither patch nor g++)
"""
import os
import re
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHES = os.path.join(HERE, '..', 'src-patches')
NAME = '0106-login-queue-renew-timeout.patch'
RENEW = re.compile(r'std::get<1>\(result\)->(first|second) = OTSYS_TIME\(\) \+ \(getTimeout\(currentSlot\) \* 1000\);')
FAILS = []


def check(ok, what):
    if not ok:
        FAILS.append(what)
        print('FAIL:', what, file=sys.stderr)


def hunks(text):
    """[(old start, old lines, new lines)] of a one-file patch."""
    out, cur = [], None
    for line in text.splitlines():
        m = re.match(r'^@@ -(\d+)(?:,\d+)? \+\d+(?:,\d+)? @@', line)
        if m:
            cur = (int(m.group(1)), [], [])
            out.append(cur)
        elif cur is not None:
            if line[:1] in (' ', '-'):
                cur[1].append(line[1:])
            if line[:1] in (' ', '+'):
                cur[2].append(line[1:])
    return out


def swap(lines, parts):
    """lines with the one exact match of each hunk's old lines replaced by its new lines; None when a hunk has no
    match or more than one."""
    for old, new in parts:
        at = [i for i in range(len(lines) - len(old) + 1) if lines[i:i + len(old)] == old]
        if len(at) != 1:
            return None
        lines = lines[:at[0]] + new + lines[at[0] + len(old):]
    return lines


def renewed_member(text):
    """'first' or 'second': the member of the pair that the renew line writes (None unless there is one such line)."""
    found = RENEW.findall(text)
    return found[0] if len(found) == 1 else None


# ---------------------------------------------------------------------------------------------------- the model
def run_model(member):
    """clientLogin with one list (cleanupList, findClient of 0105, getTimeout of the first places) on a full server
    (2 of 2 online). Three players join, all log in again every 5 s, ten times. Returns (the places of each round, the
    longest list, the places of round 11 with one seat free, the list 21 s after the last retry)."""
    wait, online, now, longest = [], [2], [0], [0]

    def login(guid):
        wait[:] = [e for e in wait if e['first'] > now[0]]
        if not wait and online[0] < 2:
            return 0
        i = next((i for i, e in enumerate(wait) if e['second'] == guid), None)
        if i is not None:
            if online[0] + i + 1 <= 2:
                del wait[i]
                online[0] += 1
                return 0
            wait[i][member] = now[0] + 20000
            return i + 1
        wait.append({'first': now[0] + 20000, 'second': guid})
        longest[0] = max(longest[0], len(wait))
        return len(wait)

    rounds = []
    for _ in range(11):
        rounds.append([login(g) for g in (101, 102, 103)])
        now[0] += 5000
    online[0] -= 1
    freed = [login(g) for g in (101, 102, 103)]
    now[0] += 21000
    login(104)
    return rounds, longest[0], freed, [e['second'] for e in wait]


def good(result):
    rounds, longest, freed, left = result
    # with 101 in, 102 and 103 move up; 21 s without a retry drop both, so only the new player is left
    return rounds == [[1, 2, 3]] * 11 and longest == 3 and freed == [0, 1, 2] and left == [104]


# ---------------------------------------------------------------------------------------------------- the real code
STUBS_CPP = r"""
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <deque>
#include <functional>
#include <iterator>
#include <tuple>
#include <utility>
#include <vector>

static int64_t fakeNow = 1700000000000;
static int64_t OTSYS_TIME() { return fakeNow; }
enum { PlayerFlag_CanAlwaysLogin, ACCOUNT_TYPE_NORMAL, ACCOUNT_TYPE_GAMEMASTER };
struct Player {
	uint32_t guid;
	bool premium;
	bool hasFlag(int) const { return false; }
	int getAccountType() const { return ACCOUNT_TYPE_NORMAL; }
	bool isChaosTester() const { return false; }
	bool isPremium() const { return premium; }
	uint32_t getGUID() const { return guid; }
};
struct IOLoginData {
	static bool isChaosTester(uint32_t) { return false; } // patch 0115 (tester_queue_patch_test.py)
};
struct ConfigManager {
	enum { MAX_PLAYERS };
	int64_t getNumber(int) const { return 2; }
} g_config;
struct Game {
	std::size_t online = 2;
	std::size_t getPlayersOnline() const { return online; }
	std::size_t getPlayersCounted() const { return online; }
} g_game;

namespace {
"""
MAIN_CPP = r"""
}

// exit 0: every place kept; 1: a place was lost
int main()
{
	// two free players and a premium one, who stands before them
	const std::vector<Player> players = {{101, false}, {102, false}, {103, true}};
	clientLogin(players[2]);
	clientLogin(players[0]);
	clientLogin(players[1]);
	const std::vector<std::size_t> places = {2, 3, 1};
	for (int round = 0; round < 10; ++round) {
		fakeNow += 5000;
		for (std::size_t i = 0; i < players.size(); ++i) {
			const std::size_t place = clientLogin(players[i]);
			if (place != places[i] || priorityWaitList.size() + waitList.size() != 3) {
				std::printf("round %d: player %u at place %zu, not %zu, %zu in the lists\n", round + 1, players[i].guid,
					place, places[i], priorityWaitList.size() + waitList.size());
				return 1;
			}
		}
	}
	// one seat free: the first in line gets it
	fakeNow += 5000;
	g_game.online = 1;
	if (clientLogin(players[0]) == 0 || clientLogin(players[2]) != 0) {
		std::printf("the freed seat did not go to the first in line\n");
		return 1;
	}
	g_game.online = 2;
	// nobody retries any more: every entry expires, the next player is first
	fakeNow += 21000;
	if (clientLogin({104, false}) != 1) {
		std::printf("an entry nobody renews did not expire\n");
		return 1;
	}
	return 0;
}
"""


def queue_code(source):
    """the waiting list code of protocolgame.cpp: from the WaitList type to the end of clientLogin"""
    start = source.index('using WaitList = ')
    login = source.index('std::size_t clientLogin(const Player& player)', start)
    return source[start:source.index('\n}\n', login) + 3]


def run_real(source, gxx, td, name):
    """(exit code, output) of the scenario on the real waiting list code; a compile error is exit 2"""
    cpp, exe = os.path.join(td, name + '.cpp'), os.path.join(td, name)
    with open(cpp, 'w', encoding='utf-8', newline='\n') as f:
        f.write(STUBS_CPP + queue_code(source) + MAIN_CPP)
    r = subprocess.run([gxx, '-std=c++17', '-Wall', '-Wextra', cpp, '-o', exe], capture_output=True, text=True)
    if r.returncode:
        return 2, r.stderr
    r = subprocess.run([exe], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def check_tree(tree, parts):
    with open(os.path.join(tree, 'src', 'protocolgame.cpp'), encoding='utf-8') as f:
        lines = f.read().splitlines()
    after = swap(lines, parts)
    if after is not None:
        before = lines
    else:
        after, before = lines, swap(lines, [(new, old) for old, new in parts])
    check(before is not None, 'SRC_TREE: the patch neither applies nor is applied')
    if before is None:
        return
    before, after = '\n'.join(before) + '\n', '\n'.join(after) + '\n'
    check(renewed_member(before) == 'second', 'SRC_TREE: the line before the patch writes second')
    check(renewed_member(after) == 'first', 'SRC_TREE: the line after the patch writes first')
    code = queue_code(after)
    check('std::deque<std::pair<int64_t, uint32_t>>; // (timeout, player guid)' in code, 'the pair is (timeout, guid)')
    # every use of a pair member in the waiting list code: the guid compared, the timeout compared, the timeout renewed
    uses = re.findall(r'(?:it\.|->)(?:first|second)\b[^;{]*', code)
    check(len(uses) == 3 and uses[0].startswith('it.second == player.getGUID()')
          and uses[1].startswith('->first <= time') and uses[2].startswith('->first = OTSYS_TIME()'),
          'guid is second and timeout is first everywhere (got %s)' % uses)
    pushes = re.findall(r'emplace_back\((.*)\);', code)
    check(len(pushes) == 2 and all(p.startswith('OTSYS_TIME() + ') and p.endswith(', player.getGUID()') for p in pushes),
          'both joins push (timeout, guid) (got %s)' % pushes)
    gxx = testskip.which('g++')
    if not gxx:
        return
    with tempfile.TemporaryDirectory() as td:
        rc, out = run_real(before, gxx, td, 'before')
        check(rc == 1 and 'at place' in out, 'real code before the patch loses a place (exit %d): %s' % (rc, out))
        rc, out = run_real(after, gxx, td, 'after')
        check(rc == 0, 'real code after the patch keeps every place (exit %d): %s' % (rc, out))
    print('real waiting list code compiled and run, before and after')


def main():
    matches = sorted(f for f in os.listdir(PATCHES) if f.startswith('0106-'))
    check(matches == [NAME], 'only %s has number 0106 (got %s)' % (NAME, matches))
    path = os.path.join(PATCHES, NAME)
    with open(path, encoding='utf-8', newline='') as f:
        text = f.read()
    check('\r' not in text, 'LF line endings')
    targets = [l[6:].split()[0] for l in text.splitlines() if l.startswith('+++ b/')]
    check(targets == ['src/protocolgame.cpp'], 'only protocolgame.cpp (got %s)' % targets)
    parts = [(old, new) for _, old, new in hunks(text)]
    check(len(parts) == 1, 'one hunk')
    old_text, new_text = '\n'.join(parts[0][0]), '\n'.join(parts[0][1])
    before, after = renewed_member(old_text), renewed_member(new_text)
    check(before == 'second', 'the removed line writes the guid (got %s)' % before)
    check(after == 'first', 'the added line writes the timeout (got %s)' % after)
    code = [[l for l in side if not l.strip().startswith('// Chaos (patch 0106)')] for side in parts[0]]
    check(len(code[0]) == len(code[1]) and sum(a != b for a, b in zip(*code)) == 1, 'one line of code changes')

    # the patch on a file rebuilt from its own hunk, at the old line number
    start = hunks(text)[0][0]
    base = ['// filler %d' % i for i in range(1, start)] + parts[0][0]
    want = base[:start - 1] + parts[0][1]
    check(swap(base, parts) == want, 'applies on its own context (pure Python)')
    if testskip.which('patch'):
        with tempfile.TemporaryDirectory() as td:
            os.makedirs(os.path.join(td, 'src'))
            target = os.path.join(td, 'src', 'protocolgame.cpp')
            with open(target, 'w', encoding='utf-8', newline='\n') as f:
                f.write('\n'.join(base) + '\n')
            r = subprocess.run(['patch', '-d', td, '-p1', '--fuzz=0', '--binary', '-s', '-i', os.path.abspath(path)],
                               capture_output=True, text=True)
            check(r.returncode == 0, 'applies with --fuzz=0: ' + r.stdout + r.stderr)
            with open(target, encoding='utf-8') as f:
                check(f.read().splitlines() == want, 'the patch program gives the same file')

    if before and after:
        rounds = run_model(before)[0]
        check(rounds[:3] == [[1, 2, 3], [1, 2, 3], [4, 5, 6]],
              'the old line: places kept once, lost at the second retry (got %s)' % rounds[:3])
        check(not good(run_model(before)), 'the old line fails the scenario')
        check(good(run_model(after)), 'the new line keeps every place (got %s)' % (run_model(after),))

    tree = testskip.given('SRC_TREE', 'the run on the real server tree')
    if tree:
        check_tree(tree, parts)

    if FAILS:
        print('%d failure(s)' % len(FAILS))
        return 1
    print('login_queue_expiry_patch_test: OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())
