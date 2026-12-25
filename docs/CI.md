# CI

The main workflow is `.github/workflows/ci.yml`. The other workflows have their own `paths` filters or run by hand.

## CI scope on pull requests (O799)

A push to main runs every job and every step. So does a manual run (workflow_dispatch). Nothing changes there.

A pull request runs only what its changed files need.

- The first job, `scope`, checks out the merge commit with `fetch-depth: 2`.
- It lists the changed files with `git diff --name-only --no-renames HEAD^1 HEAD`. Parent 1 is the base branch, parent 2 the pull request head.
- `tools/ci/ci_scope.py` maps each path to the jobs and steps that read it. Its test is `tools/ci/ci_scope_test.py`.
- Every other job has `needs: scope` and an `if:` on the scope outputs.
- A step with an `if:` runs when its job runs whole (`env.CI_ALL`), or when its area is asked (`contains(env.CI_AREAS, ' website ')`).
- A step with no `if:` runs whenever its job runs.

Jobs: `server-tests`, `art`, `art-sprites`, `native`, `checks`, `models`, `audits`, `areaplan`, `campaign-audit`, `mapeditor`, `live-pair`.
`models` and `audits` hold the balance models, spell FX checks, upgrade/today parity checks and server audits split out of `checks` (O799). `areaplan` holds the area planner and world generator tests, `campaign-audit` runs the full campaign world audit on its own runner with parallel zone compilation, and `mapeditor` holds the map editor C++ core and brush tests split out of `checks`. All five run whenever `checks` runs whole. `art-sprites` holds the second half of the art generators and sprite checks of `art` (a runner has 4 cores; the one step took 6.7 min) and runs whenever `art` runs whole. Heavy independent checks inside `art`, `art-sprites`, `checks` (tester bots and syntax), `models`, `audits`, `areaplan`, `mapeditor` and `live-pair` run across all runner CPU cores via `tools/ci/run_parallel.py`.

### Rules

The first rule that matches a path wins. A path no rule names runs everything.

| Paths | What runs |
|---|---|
| `.github/**`, `tools/**`, `CLAUDE.md`, `docs/CREDITS.md` | everything |
| engine patches, `server/services/**`, the native tests of `server/tools` and `client/tools` (C++, fuzz, key tools, patch guards), `client/base-patches/**`, `client/overlay/src/**`, `game_chaosguard` | everything |
| other `server/**` (data, Lua, tests, sql, tools, deploy, README), other `client/overlay/**` and `client/tools/**`, `client/MANIFEST.md`, `client/BASE.md` | every job but `native` |
| `server/deploy/chaos-ctl.sh` | every job but `native`, plus the desktop app step |
| `android/**` | the admin app Java tests, the locale check, the desktop app check |
| `desktop/**`, `docs/ADMIN_APP.md`, `docs/PAYMENTS.md` | the desktop steps (cargo, admin art) |
| `launcher/**` | the launcher steps (cargo, ticket vector, manifests, art); `launcher/assets/**` also all of `checks` |
| `crates/**` | the desktop and launcher steps |
| `website/**` | the website steps; `website/overlay/**` and `website/setup/**` also `server-tests`; `website/tools/**` also `art`, `art-sprites` and `live-pair` |
| `unity/**`, `client/android/**` (out of CI, O842 / O843) | the quick steps only |
| `mapeditor/**` | `checks`, `models`, `audits`, `areaplan`, `campaign-audit`, `mapeditor`; `mapeditor/tools/group_by_look*` also `art` and `art-sprites` |
| docs a check reads: `docs/CLASSES.md`, `BETA.md`, `HUNT_*.md`, `SPELL_UPGRADES.md`, `ROTEIRO_QUEST_PRINCIPAL.md` | `server-tests`, `checks`, `models`, `audits`, `areaplan`, `campaign-audit`, `mapeditor` |
| `docs/BETA_READINESS.md` | `checks`, `models`, `audits`, `areaplan`, `campaign-audit`, `mapeditor` |
| `docs/SPRITE_STYLE.md`, `docs/SPELL_VIDEO_AUDIT.md`, `docs/FIGURAS_MAGIAS_F2.md`, `docs/UI_DESIGN_SYSTEM.md` | `art`, `art-sprites` |
| `docs/PROMO.md`, `docs/legal/**`, root `README.md` | the website steps (`docs/legal` also `server-tests`) |
| `ROADMAP.md` | the news page check |
| other `*.md` under `docs/`, at the root or in `.claude/` | the quick steps only |
| anything else, docs files that are not markdown included | everything |

The quick steps always run in `checks`: the names check, the merge conflict marker grep, the run block rule and `ci_scope_test.py`.
The Lua, Python and shell syntax checks run for every area but plain docs.

`python3 -I tools/ci/ci_scope.py --explain PATH...` prints the rule of each path.

### A full run on a pull request

Any of these makes a pull request run everything:

- the label `ci-full`;
- `[ci full]` in the title or the body;
- `[ci full]` in the message of the head commit.

The scope is computed when the run starts. Add the label, then push a commit or reopen the pull request.

### Skipped jobs

main has no branch protection and no required checks. A skipped job blocks nothing.
The merge flow counts a check as fine when its conclusion is success or skipped.

### Adding a step

- A step that reads only what its job reads needs nothing new.
- A step a job holds for an area gets `if: env.CI_ALL == 'true' || contains(env.CI_AREAS, ' AREA ')`.
  The area must be in `JOB_AREAS` of `ci_scope.py`. The test holds that.
- The only other step `if:` compares outputs of the job's own steps (`steps.A.outputs.X != steps.B.outputs.Y`), as the plan cache save of `campaign-audit`.
- A new kind of path gets a rule in `RULES` and a case in the test.
- The test also asks, for every test file and for the tool it is named after, whether a pull request with that one file runs the test. It asks the same for each document under `docs/` that a test opens.

### Every test runs

`tools/ci/check_tests_run.py` reads the `run:` blocks of all workflows and fails when a test file is named in none of them.
A test file is named `*_test.py`, `.lua`, `.php`, `.js`, `.sh` or `.cpp`, `test_*.py`, `.lua`, `.js` or `.sh`, `*Test.java` or `*Tests.cs`.
A glob and the words of a `for` loop count. A comment, a step name, a `paths:` filter and a command that only reads the file do not.

- A new test goes into the job of `ci.yml` where its neighbours run. The Lua and PHP loops take theirs by themselves.
- A test that another file starts has a row in `VIA`. A test no workflow can run has a row with its reason in `EXCEPT`.
- A row that is not needed any more fails too.

### Skipped tests

A test that lacks a tool, a module or a file never passes in silence. One helper decides: `tools/ci/testskip.py`, with the same rules in `testskip.lua` and `testskip.php`.

- On CI (`CI` is set) the test fails: `SKIP REFUSED: TEST needs KEY for PART`. Install the tool in the job of `ci.yml`.
- A private input (the client base tree, the engine source, a base server) has a row in `tools/ci/allowed_skips.tsv`: test, key and reason. That part prints `SKIPPED TEST [KEY]: PART: REASON` in the log and on the summary page of the run.
- `run_parallel.py` and the Lua loops of `server-tests` hide the log of a passing test. They still print its `SKIPPED` lines.
- Off CI every left out part prints its `SKIPPED` line, and the test goes on.
- After a left out part the verdict of the test reads `PARTIAL`, never `OK` or `passed`.

In a test:

- Python: `testskip.which('luajit', 'lua5.3')`, `testskip.given('BASE_TREE', 'the dry run')`, `testskip.have(cond, key, part)`, `testskip.skip(key, part)`.
- Lua: `SKIP.python("name_test.lua", "the tool part")`, `SKIP.part("name_test.lua", key, part)`.
- PHP: `chaos_test_skip($key, $part)`.
- A file of the repository is always there: a test that does not find it fails.

`tools/ci/check_test_skips.py` reads every test and refuses another way to go on without a tool. A line that only looks like one says `not a skip: REASON`. It also refuses a row of the list whose test or key is gone.

### Compiled plan cache (campaign-audit)

`campaign-audit` keeps the compiled zone plans between runs (`CINDERS_PLAN_CACHE`, `world_gen.compile_or_fail`, O974).

- A compile is a file named by the digest of its plan, its client pair, its plan changes and the floor change ids.
- It lies in a folder of the planner digest, `world_gen.source_digest()`. The digest covers every file the planner
  reads (`world_gen.digest_files()`) and the Python, numpy and Lua versions.
- An edit of any of them makes a new digest. The job then reads none of the old files and compiles all again.
- The world and campaign layers stay out of the digest (`DIGEST_SKIP`, `DIGEST_SKIP_DIRS`). An edit there keeps the compiles.
- `server/tools/plan_cache_test.py` (in `areaplan`) traces a compile of the examples in Python and in the Lua
  generator. Each file it reads must be in the digest. A new input of the planner fails the test until it joins `DIGEST_DATA`.
  A read out of the repo and the runtime (a client pair, a base server elsewhere) fails it too.
- Limit: CI traces 6 examples. The whole campaign (77 compiles) was traced once, by hand, on 2026-12-18: no read out of the digest.
- A plan change (`tries`) takes its values from its closure or defaults only. A module global it reads is not in the key.

The job steps:

1. `Planner digest` prints the digest.
2. `Restore the compiled plans` restores the newest cache of that digest (`campaign-plans-v1-DIGEST-`).
3. The audit runs with `CINDERS_PLAN_CACHE` set. A compile read from disk gets a new mtime.
4. `Keep the compiles this run used` drops the other digests and the files the run did not touch.
5. `Save the compiled plans` saves under the digest and a hash of the kept file names. It skips when the set is the one restored.

A pull request reads the caches of main and of its own branch. To force a cold run, bump `v1` in the keys.

### Times

Measured on pull request runs of 2026-11-28 and 2026-11-29 (wall time of each job):

| Job | Before | After, full run |
|---|---|---|
| checks | 19-33 min | 10-14 min |
| models | (in checks) | 11-20 min |
| art | 10-14 min | 10-14 min |
| native | 5-7 min | 5-7 min |
| live-pair | 6-11 min | 6-11 min |
| server-tests | 3-6 min | 3-6 min |

A full run took the longest job: 20-33 min. After the split it takes about 14-21 min.
A pull request of server data or client modules skips `native`. A docs pull request runs the quick steps in about 3 min.
An android, desktop, launcher or website pull request runs a few steps of `checks`, `native` or `art`: about 4-8 min.
