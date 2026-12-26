---
id: QM14
title: "A server that could not bind is reported as \"did not start\""
status: done
depends_on: [QM04]
parallel_with: []
branch: ticket/qm14-bind-failure-report
estimated_size: S
---

# QM14: A server that could not bind is reported as "did not start"

## Context

`just verify-quint` (`Justfile` lines 491 to 502) runs `scripts/verify-quint.sh`, which
verifies `quint/pachinko.qnt` in one process: the static checks, then for each instance
the canary run, one pass over every property and one run per witness, then one run per
mutant (`scripts/verify-quint.sh` lines 7 to 18). CI's `quint` job runs it once
(`.github/workflows/ci.yml` lines 183 to 205). QM03 built both, and QM04 left the model
at 28 properties, 9 witnesses and 10 mutants, 21 runs.

Every one of those runs goes through one function, `run_verify`
(`scripts/verify-quint.sh` lines 406 to 457). It has the OS assign a free loopback port
P, probes it, runs `just quint verify` with `--server-endpoint=localhost:<P>`, waits
for P to be free again (`wait_free`, line 427), and then requires the run's log to
hold Quint's three launch lines and Apalache's
`The Apalache server is running on port <P>. Press Ctrl-C to stop.`, once each (lines
430 to 456). It sets the run's exit status and returns. Its four callers then read the
log, each for the one outcome it wants: a counterexample to `Canary`, `[ok]`, an
observation, a counterexample to a mutant's property.

Apalache prints its running line before it binds the port, as the script's header
already says (lines 45 to 47). So when the bind fails, the launch check passes, the
run exits 1 with no result, and the caller reports the absence of its own outcome. That
happened twice, both times on one arm64 Mac (measured on 2026-12-02 and 2026-12-03 by
QM05's builder; QM05's hand-back, Departures, 17, and Verification). Nothing else ran
beside the first run; what ran beside the second is not recorded.

- On 2026-12-02 a run of the whole recipe on a scratch copy of QM05's model stopped at
  its sixteenth run, the second mutant's. The recipe printed
  `verify-quint: FAILED: qm03-claim-leaves-pocket-queued: not a counterexample to OneActiveLeasePerPocket`
  and the detail `exit 1`.
- On 2026-12-03 the first attempt at QM05's Verification, on the tracked model at
  `5aba6f6`, stopped at its second run, the pass. The recipe printed
  `verify-quint: FAILED: pachinko_walk: the pass is not '[ok] No violation found'`, the
  detail `exit 1`, and exited 1 after 63 s. The script was run again whole and passed.

Each time the cause was at the foot of the forty lines the recipe shows of the log,
under a first line that named something else. The two logs' own lines, from Quint's
first to its last, less two lines that hold local paths:

```text
No running Apalache server found, launching...
Using existing Apalache distribution in .quint/apalache-dist-0.62.4/apalache/bin/apalache-mc
Launching Apalache server on localhost:65357
Spawning: .quint/apalache-dist-0.62.4/apalache/bin/apalache-mc
Started Apalache server on pid=73057
# Usage statistics is OFF. We care about your privacy.
# If you want to help our project, consider enabling statistics with config --enable-stats=true.

# APALACHE version: 0.62.4 | build: 7954daf                       I@23:43:17.193
Starting checker server on port 65357...                          I@23:43:17.194
The Apalache server is running on port 65357. Press Ctrl-C to stop.
Error while starting Apalache server: Failed to bind to address 0.0.0.0/0.0.0.0:65357: Address already in use E@23:43:17.544
Apalache server exited with code 1, exiting as well
```

```text
No running Apalache server found, launching...
Using existing Apalache distribution in .quint/apalache-dist-0.62.4/apalache/bin/apalache-mc
Launching Apalache server on localhost:51695
Spawning: .quint/apalache-dist-0.62.4/apalache/bin/apalache-mc
Started Apalache server on pid=60136
# Usage statistics is OFF. We care about your privacy.
# If you want to help our project, consider enabling statistics with config --enable-stats=true.

# APALACHE version: 0.62.4 | build: 7954daf                       I@16:52:50.796
Starting checker server on port 51695...                          I@16:52:50.798
The Apalache server is running on port 51695. Press Ctrl-C to stop.
Error while starting Apalache server: Failed to bind to address 0.0.0.0/0.0.0.0:51695: Address already in use E@16:52:51.143
Apalache server exited with code 1, exiting as well
```

The recipe failed closed both times and named the wrong cause. What each caller prints
today for such a run, with the script's lines as they read at QM04's tip, `0774928`;
"seen" is one of the two runs above, "read" is the caller's last branch followed by
hand with an exit status of 1 and none of the lines the caller looks for:

| The run | The caller | The FAILED line today | Known how |
| --- | --- | --- | --- |
| The canary | lines 761 to 782 | `<instance>: the canary run is not a counterexample to Canary` | read |
| The pass | lines 786 to 807 | `<instance>: the pass is not '[ok] No violation found'` | seen, 2026-12-03 |
| A witness | lines 811 to 823 | `<instance>: the run of <witness> is not an observation` | read |
| A mutant | lines 837 to 849 | `<slug>: not a counterexample to <property>` | seen, 2026-12-02 |

A reader of the second line is sent to the model, and a reader of the fourth to a
mutant. `wait_free` ran before the launch check both times and found P free on
loopback within its ten seconds; had the port's holder still listened there, the
recipe would have said `port <P> is still in use 10 s after <label>`, which also names
no bind.

This ticket goes first in a chain of six that splits the recipe into parts and across
CI jobs, by the maintainer's ruling of 2026-12-03 that the recipe is split across CI
jobs, the pass by property with nothing left out, and that QM05 does not merge before
it. The later tickets make many more runs, on shared CI runners, and each of their
timing runs and CI legs should name the right cause when a server cannot bind. This
ticket builds none of them:

- QM15 runs the pass as shards the helper cuts.
- QM16 adds parts, receipts and the join.
- QM17 runs the mutants in shards.
- QM18 gives each part a CI job.
- QM19 sizes QM05's shards and rebases QM05.

Read these:

- `.scratch/quint-model/README.md`: ruling 2; "Claims the tickets check", row 8; shared
  rules 9, 10, 12 and 13.
- `.scratch/quint-model/QM03-verify-recipe-and-ci.md`: point 4; step 6's two lists of
  branches without a control; in the hand-back, "Design rulings", rulings 6, 9, 10 and
  12; Open points, "Branches without a control", "Two worktrees" and "Quint's
  connection and the spawned process".
- `.scratch/quint-model/QM05-pull-and-held-set.md`, if the base holds its hand-back:
  Departures, 17, and the last Open point but one.
- `scripts/verify-quint.sh`, whole.
- `tools/quint/node_modules/@informalsystems/quint/dist/src/apalache.js` in the
  installed CLI: the function that launches the server and `stopWithQuint`.
- `docs/decisions/0021-project-managed-quint-cli.md`: the paragraph that begins "That
  is the gate needing `quint verify`", and "What stays open".
- `docs/how-to/work-with-the-specs.md`, "Verify the Quint model".
- `tickets/CONVENTIONS.md` §11 and §14.

## Goal

A run whose server reported that it could not bind fails with one
`verify-quint: FAILED:` line that says so, whichever of the four callers made the run:

```text
verify-quint: FAILED: <label>: did not start: the Apalache server Quint launched on localhost:<P> could not bind
```

Apalache's own line follows as a detail, with the advice to run the recipe again. No
caller reads the log of such a run, so none of the four lines in the table above is
printed for it. Nothing else the recipe prints changes, and nothing is retried.

At the end a reader can run two things. Verification's smoke runs the committed
script's own functions on the two logs above and prints the new line for each, under
`/bin/sh` and under `dash`. `just verify-quint` on the committed `quint/` prints what
it printed at the base, seconds and ports aside: 28 properties, 9 witnesses, 10
mutants, 21 runs.

### Owns

| Kind | Names |
| --- | --- |
| Rules | none |
| Invariants | none |
| Guarantees | none |
| Partial or extended, not counted | none. The recipe runs every property, witness and mutant the base has; it adds no definition to the model |

## Design proposed in this ticket

These are proposals. The maintainer confirms or changes them at the **Stop** in step 4,
with checkpoint 1's findings in hand, and the hand-back records the ruling. After that
the builder does not reopen them. Each point gives the recommended answer, the
alternative, and what each gives up. QM03's rulings stand: nothing here changes how a
run gets its port or what the launch check requires.

1. **The bind failure's report.** Recommended: fix the report, and nothing else.
   Straight after the run, before the wait for the port (`wait_free`, line 427) and
   before the launch check, so before any caller reads the log, `run_verify` fails on
   Apalache's line with
   `did not start: the Apalache server Quint launched on localhost:<P> could not bind`,
   Apalache's line as a detail, and the advice to run the recipe again. No retry. The
   label is the one `run_verify` was given: the instance for the canary, the pass and a
   witness, and the slug for a mutant. The last forty lines of the log follow, as for
   every other failed run.
   - *Where the check sits.* It comes first because each of the two checks that follow
     the run today would speak before it. If the port's holder still listens on
     loopback ten seconds after the run, `wait_free` exits with
     `port <P> is still in use 10 s after <label>` (lines 387 to 400). If a server
     fails while starting before it prints its running line, the launch check exits
     with `did not start its own Apalache server` and the line it missed (lines 430 to
     456). Neither names what Apalache said. A run whose log holds none of point 2's
     three lines passes through the check and meets the wait and the launch check as
     it does today, and a run the check fails ends the recipe before the wait, as a
     run the launch check fails ends it today. It gives up one thing: for a server
     that exited with no start error before all its launch lines were printed, point
     2's third row speaks in place of the launch check's line, which names the missing
     line; the forty lines of log follow either way. *Alternative: last, after the
     launch check*, as the last command of `run_verify`. The wait and the launch check
     then speak first, as today. It gives up the bind's own name whenever the port is
     still held after ten seconds, and the second row of point 2 whenever the running
     line is missing, so the report would be right only for the two logs seen.
   - *Alternative: retry once on a fresh port.* No verification ran, so a retry weakens
     no check. It gives up a run that either happened or failed, adds a branch no
     control reaches to the path every run takes, and would hide how often the race
     occurs.
   - *Alternative: leave it.* A flaky run then tells the reader to look at a mutant or
     at the model, as it did twice.
2. **Which line gives which words.** The two lines at the foot of each log are not the
   same evidence. `Error while starting Apalache server: Failed to bind to address` is
   Apalache's, passed through Quint's output, and it is the only line that says bind.
   `Apalache server exited with code <n>, exiting as well` is Quint's: its handler for
   the exit of the server it spawned prints it and exits 1, whatever made the server
   exit (`apalache.js`, lines 517 to 524 of the installed CLI 0.34.0, read on
   2026-12-03, not run). Quint's own exit handler removes that listener before it stops
   the server (lines 439 to 442), so by that reading a run that ends in the ordinary
   way prints neither line. Recommended, three cases in this order, each a failure of
   the run with the matched lines as details:

   | The log holds | The FAILED line, after the label, a colon and a space |
   | --- | --- |
   | a line that begins `Error while starting Apalache server: Failed to bind to address` | `did not start: the Apalache server Quint launched on localhost:<P> could not bind` |
   | any other line that begins `Error while starting Apalache server:` | `did not start: the Apalache server Quint launched on localhost:<P> failed while starting` |
   | neither, and `Apalache server exited with code <n>, exiting as well` | `the Apalache server Quint launched on localhost:<P> exited before the run ended` |

   Only the first case has been seen. The second and third are read, and the smoke of
   point 3 is all that runs them. The advice to run the recipe again goes with the
   first case alone: nothing shows that the other two pass on a second try.
   - *Alternative: one message for either line*, the first row's. It is simpler. It
     gives up the right cause for a server that died for another reason, a JVM out of
     memory for one, which would be told that it could not bind.
3. **How the branch is controlled.** The branch needs a race for a port the OS has
   just assigned, so no control reaches it through the recipe, as none reaches the five
   conditions of the launch check (QM03, step 6, the first list). It joins those
   branches and is smoked apart from the recipe. Recommended:
   - the check is a function of its own, `server_up <log> <label> <P>`, which
     `run_verify` calls once, on the line before its call of `wait_free` (point 1).
     `checked` and `deadlock` are the same shape;
   - the smoke cuts every function from the committed `scripts/verify-quint.sh` with
     `sed`, never from a retyped copy, and calls `server_up` on eight logs: the two
     above with their own ports and labels, the first with Apalache's line alone, one
     with another start error, one with that error and no running line, which the
     launch check would fail today, one with Quint's line alone (`code 1`), one with
     Quint's line carrying `code null` (signal termination), and one with the launch
     lines and neither failure line, which must pass. It also checks that the
     `run the recipe again` detail appears on the three bind logs and on none of the
     other four failure logs. It runs under `/bin/sh`,
     which on macOS is bash 3.2, and under `dash`, which is `sh` on the CI runner;
   - the smoke also reads where the call sits. In `run_verify` as cut from the
     committed file the call is one line, and the next line is the call of
     `wait_free`, so neither the wait nor the launch check reads the log first;
   - it is Verification's first block, so it is quoted headed by the commit, with each
     log's exit status and FAILED line;
   - the red half is the same block on the untouched script: it stops at its search
     for `server_up() {`, with exit status 1.

   What the smoke does not show: that Apalache or Quint prints these lines in any case
   but the two seen, and that each caller is never reached, which checkpoint 2 reads in
   `run_verify`. It does not run `run_verify` either, so a bind failure on a port that
   is still held ten seconds later is shown by where the call sits and not by a run
   (Open points, "A control through the recipe"). The negative half through the
   recipe is the green run: its 21 runs pass through the check, and none trips it.
   - *Alternative: a test hook in the runner*, such as a variable that makes
     `run_verify` read a given log. QM03 ruled against one (its Open points, "Branches
     without a control"): it would exercise the branch and would also be a way to
     switch a check off.

## Claims this ticket checks

The letter is the one this claim carries in the tickets QM14 to QM19. It is settled by
a read and a run, and quoted. An answer that differs from the one stated is a design
change: stop and bring it to the maintainer.

| # | Claim | Check |
| --- | --- | --- |
| I | `Error while starting Apalache server: Failed to bind to address` is the line of a server that could not bind (seen twice, in the two logs under Context). `Apalache server exited with code <n>, exiting as well` is Quint's line for any exit of the server it spawned, and Quint removes that handler before it stops the server itself (read). A run that started its server and ran to a result prints neither. On 2026-12-03 a search of the 245 logs in QM05's builder's scratch that hold Apalache's running line found either line in two, the two failures; those logs are scratch on one machine and are not on file | step 2: `apalache.js` in the installed CLI at the base, the two handlers quoted with their line numbers. Step 5: the green recipe after the change, whose 21 runs each pass through the check |

## Non-goals

- No change to what the model says: `quint/pachinko.qnt`, every patch under
  `quint/mutants/` and `quint/verify.txt` are not edited. No bound changes.
- No change to `.github/workflows/ci.yml`, to the `Justfile` or to
  `scripts/verify-quint-model.py`.
- No retry of a run, no watchdog, and no process is killed.
- Nothing about how a run gets its port changes: the pick, the probe, the refusal of
  8822 and the wait after a run are as QM03's ruling 6 left them, for every run the
  new check lets through. Widening the probe to the wildcard address is an open point
  and is not proposed.
- No change to the launch check's five conditions, and none to what a caller prints
  for a run whose server did start.
- No test hook in the runner.
- The pass in shards and the partition guard are QM15's. Parts, receipts, the join
  and the recipes `verify-quint-part` and `verify-quint-join` are QM16's. Mutant shards
  are QM17's. The CI jobs, their names and their timeouts are QM18's. The size of
  QM05's shards, `--apalache-config` and the order with QM05 are QM19's.

## Shared rules (QM01 to QM13)

1. **The Allium decides.** `docs/specs/pachinko.allium` is the source of truth for
   behaviour (decision 0002). The model is derived from it and from nothing else. Read
   each rule and invariant in the Allium at the ticket's base, never from a ticket's
   summary of it, a page or a chat. No ticket reads the Rust or the double to decide
   what the model does. A ticket may read them for names, for the walk's domains and
   configuration, and, in QM10 to QM12, to map steps and state.
2. **The model never leads.** A counterexample has one of three causes. The model
   transcribes the Allium wrongly: fix the model. The property transcribes the Allium
   wrongly: fix the property, against the Allium's text. The Allium is wrong or silent:
   stop, write the trace and the question under Open points, and ask the maintainer. Never
   weaken an invariant, narrow a domain, drop a rule or add a guard the Allium does not
   have to make a run pass. Never settle either `open question` in the Allium.
3. **Names are fixed.** The model is `quint/pachinko.qnt`, module `pachinko`. An
   instance is a module `pachinko_<bound>` at its foot; the first is `pachinko_walk`.
   The sum type `Rule` has one variant for each Allium rule the model has so far, spelt
   as the Allium spells it.
   A rule has `guard_<Rule>`, `effect_<Rule>` and `witness_<Rule>`. An Allium invariant
   or guarantee is a property under its Allium name; `FiredMatchesGuards` and
   `UnansweredStepChangesNothing` check the labels. The ghosts are `fired`, `last`,
   `answer` and `prev`. A mutant is `quint/mutants/<ticket>-<slug>.patch`. Top-level
   actions carry `WalkStep`'s names (`crates/libpachinko/tests/queue/walk.rs`) in lower
   camel case. The gate is `just check-quint`, the verify recipe is `just verify-quint`,
   and the trace fixtures live in `quint/traces/`.
4. **One action per cascade, and every step is total.** A pull with its `HoldRecord`
   steps is one action. A lease's end with its `Freed` rules is one action. A publish
   with the revival it causes is one action. A step that no rule answers changes
   nothing and leaves `fired` empty; from QM09, `advance` and a `tick` with nothing due
   move only the clock. No guard and no effect on the state reads a ghost.
5. **The domains are a ruling.** `pachinko_walk` has the walk's domains and
   configuration: 2 publishers, 3 consumers, 3 pockets, 3 record keys, ranks 0 to 3,
   pull limits -1 to 3 (-1 and 0 until QM05), `max_pull_batch` 2 and
   `max_consecutive_expiries` 2. A ticket
   that cannot verify at these inside the CI job's timeout stops and asks. It does not
   shrink a domain or drop an instance. QM03 sets each instance's `--max-steps`; a
   later ticket may raise it and never lowers it.
6. **Verified means this.** From QM03 on, `just verify-quint` shows all of it. `Canary`
   is violated on every instance. Every property passes on every instance, each named
   on the command line. Every rule the ticket owns has its witness reached. Every
   mutant the ticket lists typechecks and is caught by the one property it names, which
   may be any property the recipe checks, and which the unchanged model's pass on that
   instance shows to hold at the same bound. Each check fails closed: zero instances, a
   witness not reached, a patch that does not apply, a mutant that survives, a mutant
   caught by another property, and an error or a deadlock read as a catch are all
   failures. QM02 shows the same by hand for one witness and one mutant. An owned
   invariant that no listed mutant aims at is reported in the hand-back as checked and
   not mutation-tested.
7. **No clock before QM09.** QM02 to QM08 add no `now`, no timestamp field and no TTL.
   While the model has no clock, a specification change that only says when something
   is due changes nothing in the model, as long as the untimed lapse still covers it.
8. **What the model lacks is written down.** A behaviour the Allium allows and the
   model does not yet have is one line in the model's header comment, under "Not yet
   modelled", naming the ticket that adds it. That ticket deletes the line. A property
   that would fail only because of such a gap carries the gap as a named exception, and
   the same ticket removes the exception. A property is transcribed whole, conditions
   included, even where a condition is always true so far.
9. **Quint runs through the recipe.** Every Quint command is `just quint <args>`, run
   from the repository's root, never a bare `quint` on `PATH`. A claim about the CLI's
   behaviour is checked by running the pinned CLI and quoting its output, never from
   memory or from a page.
10. **The network is named, and the checker is the pinned one.** `just initialize`,
    `just install-quint`, `just install-apalache` and `just install-quint-evaluator`
    reach the network, and each is a named, authorised step in the ticket that runs it
    (`tickets/CONVENTIONS.md` §11, "Network"). `just check` reaches none. No step lets
    Quint download anything itself. Before any `verify` run by hand, show that nothing
    is listening on `localhost:8822`; never pass a `--server-endpoint` other than
    `verify-quint`'s own `localhost:<free port>`; never run a `verify`, or any other
    `just quint` command that needs the evaluator, while `just install-apalache` or
    `just install-quint-evaluator` runs; and never run a `verify` by hand while another
    worktree runs one by hand. `just verify-quint` picks and probes a free port of its
    own for each run (QM03, ruling 6). A `verify` talks to an Apalache server over the
    loopback interface, so a network denial used as evidence for a `verify` denies the
    external network and allows loopback, and its negative controls are §11's two `curl`
    commands.
11. **One change carries the model and what depends on it.** A change to
    `quint/pachinko.qnt` re-cuts every mutant patch it breaks, keeping the mutation and
    the property it names, and runs `just verify-quint` once QM03 has landed that recipe.
    Once `quint/traces/` exists it also regenerates the fixtures, before any gate runs,
    because `just check-quint` then compares the model's hash, and keeps both replays
    green: the Rust test in `just test` and, once QM12 has landed, `just python-double`. A
    field or a step the model gains is either mapped in each replay or added to that
    replay's list of what it does not compare, naming the ticket that will map it. A step
    on a replay's list ends that replay of every trace that holds it, so a ticket lists a
    step only with the maintainer's answer on which ticket maps it. The patches, the
    fixtures, their generator and the replays are in the Files touched of every ticket
    that changes the model, and the hand-back lists each patch re-cut. A change to
    `docs/specs/pachinko.allium` that touches a modelled rule, invariant or guarantee
    updates the model in the same change, runs `just check-quint`, and runs
    `just verify-quint` if the recipe exists.
12. **Files.** Edit only the files the ticket lists, plus its own `status:` line and
    hand-back notes. A shared file is listed as `shared, own lines`. A change needed
    elsewhere is handed back, not made (`tickets/CONVENTIONS.md` §11). Scratch goes in
    `ai_tmp/<ticket>/` and is never committed.
13. **Evidence, and the series base.** Each quoted output is headed by the commit it ran
    at and shows its exit status. A check that passes by printing nothing follows its
    positive control (`tickets/CONVENTIONS.md` §11, "Quoted evidence names its commit"
    and "Checks fail closed"). Where §11 says `main`, read the series base the
    maintainer named: for the worktree's start, for the closing fetch and merge, and
    for the evidence quoted afterwards. Pushing and opening a pull request are
    separately authorised.

## Adversarial review

This ticket runs `tickets/CONVENTIONS.md` §14 at each checkpoint it marks: its phases,
its two lenses, its two rounds at most, its scope guard and its record. These deltas
apply, and every ticket of the series carries them word for word.

- **Reviewer.** Codex, Sol, which is `codex exec -m gpt-6.2-sol`. The maintainer named
  Sol for this series on 2026-11-25, in place of the model §14 prints. Confirm
  `codex exec --help` on the day, as §14 asks. Fall back to a fresh-context
  `claude-opus-5-5` subagent only if `codex` is not on `PATH`, and say so in the
  hand-back notes.
- **A usage limit is not a clean review.** If a Codex log ends in a usage-limit error,
  the lens is incomplete. Stop and ask the maintainer whether to wait or to use the
  fallback. Never record it as "no findings".
- **Command.** Run this from the worktree, once per lens:

  ```sh
  dir="$PWD/ai_tmp/review/<id>-<n>"
  mkdir -p "$dir"
  codex exec -m gpt-6.2-sol -s read-only -C "$PWD" \
    -o "$dir/last-<lens>.md" "<brief>" \
    < /dev/null >| "$dir/log-<lens>.txt" 2>&1 &
  pid=$!
  wait "$pid"
  echo "exit $?"
  ```

  `<id>` is the ticket id, `<n>` the checkpoint's number, and `<lens>` the lens. A
  second round uses `<lens>-2` in all three names. `< /dev/null` closes stdin; without
  it the run waits forever. `-o` holds only the last message. `>|` is for a shell with
  `noclobber`. Under `-s read-only` Codex cannot write files, so the brief tells it to
  put its complete findings in its final message, and the runner copies
  `last-<lens>.md` to `findings-<lens>.md` under a first line `Source: last-message`.
  If §14 on the ticket's base already prints a command that redirects stdin from
  `/dev/null`, use §14's, with Sol's model.
- **Completion.** A lens is complete when its process, followed by the process id the
  command captured, has exited 0 and `last-<lens>.md` is not empty. Never wait on a
  file name or a `pgrep` pattern, which can match a run in another worktree. A lens
  that exits non-zero or leaves an empty file runs again, once; a second failure stops
  the ticket.
- **Lenses.** `conformance` and `breakage`, as §14 defines them. A checkpoint marked
  "with a design lens" adds a third reviewer, `design`: does the model say what the
  Allium says, is anything the Allium allows missing without being listed under "Not
  yet modelled", and could a property hold for a reason other than the one claimed.
- **Brief.** It gives the ticket's path, `tickets/CONVENTIONS.md`,
  `docs/specs/pachinko.allium`, the checkpoint's questions, and the artefact. At a plan
  checkpoint the artefact is the plan file. At a checkpoint on a model or a recipe it
  is the files the ticket names there, with the output of the controls run so far. At
  a diff checkpoint it is `git diff "$base"...HEAD` plus the uncommitted changes.
  `base` is the commit step 1 records. The brief never gives the author's reasoning or
  the hand-back's conclusions.
- **Triage and apply.** Separate fresh subagents check each finding by a command or a
  read and write `ai_tmp/review/<id>-<n>/verdicts.md`. They apply valid fixes one
  writer at a time. Before the lead runs `just check` or `just verify-quint`, it
  confirms every writer has stopped.
- **After the last checkpoint.** A merge or a rebase onto the series base, or a fix made
  after the last checkpoint, as after a red CI run, that changes a file under the
  ticket's Files touched was not reviewed. The agent shows that diff
  at the push stop and asks whether the last checkpoint runs over it first.
- **Network.** Each checkpoint authorises its model call (§11, "Network").

`<id>` is `QM14`. Checkpoints:

- Checkpoint 1, the plan, `ai_tmp/qm14/plan.md`: step 3, with the `conformance` and
  `breakage` lenses, before any tracked file changes. The **Stop** for the ruling on
  "Design proposed" follows it, in step 4.
- Checkpoint 2, the diff: step 7, with the same two lenses, before the final commit.

## Files touched

Find each sentence with `rg` at the base. The line numbers in this ticket are of QM04's
tip, `0774928`, and the two scripts, the `Justfile`, `ci.yml` and `quint/verify.txt`
read the same at QM05's tip, `8ce53e2`.

| Path | Class | Content |
| --- | --- | --- |
| `scripts/verify-quint.sh` | shared, own lines | `server_up` and its one call in `run_verify`, on the line before the call of `wait_free`; and the header comment's paragraph on the server (lines 35 to 49), which gains what the recipe reports for a server that could not bind, failed while starting or exited |
| `docs/decisions/0021-project-managed-quint-cli.md` | shared, own lines | the paragraph that lists what the recipe requires of a run's log gains the three lines it now fails on; and the first bullet of "What stays open", which says the recipe does not show that the launched server bound P, gains that a server which reports it could not bind fails the run under that name |
| `docs/how-to/work-with-the-specs.md` | shared, own lines | "Verify the Quint model": the sentence on two runs assigned the same port gains the third outcome, a server that cannot bind, with the line the recipe prints and "run it again" |
| `docs/reference/commands.md`, `docs/explanation/security-model.md`, `docs/decisions/0022-quint-model-of-the-queue.md` | shared, own lines | only a sentence that the change makes false; step 6 reads each and says so if none |
| `.scratch/quint-model/QM14-bind-failure-report.md` | ticket | `status:`, the hand-back notes, a correction to Verification that a run shows is needed, and the lines step 4's ruling replaces, each recorded under Departures |
| `.scratch/quint-model/README.md` | shared, own lines | this ticket's `status` in the index |

## Steps

1. **Worktree and baseline.** Create the worktree on `ticket/qm14-bind-failure-report`
   from the series base the maintainer names, and record its full commit id as `base`.
   The base must hold QM04: `git merge-base --is-ancestor` of QM04's merge, quoted with
   its exit status. QM04's tip, `0774928`, was not an ancestor of the local
   `quint-spec` (`7cfd453`) on 2026-12-03, read with no fetch, so do not assume the
   base: ask. `git ls-files .scratch/quint-model/` must list the README and this
   ticket. Run `just initialize` (network, authorised). Run `just check` on the
   untouched worktree and quote its last line, headed by the commit. With port 8822
   shown free, after the probe's positive control, run `just verify-quint` and keep its
   whole output as `ai_tmp/qm14/baseline.log`, with its exit status: its first line
   must name 28 properties, 9 witnesses and 10 mutants, and its last 21 runs. If the
   counts differ, a ticket landed in between: name it, and have the plan recompute the
   counts this ticket states.
2. **Read and probe before writing.** No tracked file changes in this step. Work in
   `ai_tmp/qm14/`. Read everything under "Read these". Compare `run_verify` and its
   four callers at `base` with the lines this ticket cites, and follow each caller by
   hand for a run that exits 1 with none of the lines it looks for: the table under
   Context must hold, and a caller that prints otherwise is a correction to the table,
   recorded under Departures. Settle claim I's first half: quote the two handlers of
   `apalache.js` with their line numbers at the installed version. Run Verification's
   smoke block on the untouched script and quote its exit status: it must stop at the
   search for `server_up() {`. Write `ai_tmp/qm14/plan.md`:
   - the text of `server_up`, the line of `run_verify` that calls it, and why no
     `return`, no `exit` and no other reading of the log comes between the run and
     that line;
   - each of the three messages with its details, beside the log lines that select it;
   - every line the recipe prints today, and that each is unchanged;
   - the edit to the script's header and to each page in Files touched;
   - the smoke, and what it does not show.
3. **Adversarial review** (checkpoint 1: `conformance` and `breakage`, per
   `tickets/CONVENTIONS.md` §14, over `ai_tmp/qm14/plan.md` with step 2's output,
   before any tracked file changes). Questions:
   - Can a run whose log holds one of the three lines still reach a caller's reading
     of that log, by any path through `run_verify`? Can the wait for the port or the
     launch check end such a run first, under another name?
   - Can the check fail a run that started its server and reached a result: does any
     line a green run, a counterexample, an observation or a deadlock prints match one
     of the three patterns?
   - Does any message name a cause its log line does not show?
   - Does anything retry a run, kill a process, or change the pick, the probe, the
     wait or the launch check?
   - Does the smoke run the committed script's own text, and would it pass on a
     `server_up` that `run_verify` never calls?
4. **Stop for the ruling, then red.** **Stop** and put "Design proposed" to the
   maintainer, with the checkpoint's verdicts, the table under Context as step 2 found
   it, and claim I's quotation. Record the ruling on each of the three points. Where it
   changes a recommended answer, edit the sentences it changes here, Verification's
   lines among them, and quote each under Departures. The red run is step 2's: the
   smoke on the untouched script, exit status 1, with the two logs under Context as
   what the recipe says of them today.
5. **Green.** Add `server_up` and its call. Run `sh -n scripts/verify-quint.sh`. Run
   Verification's smoke block and quote it whole, headed by the commit and "with
   uncommitted changes": eight logs under each of two shells, each with its exit status
   and its FAILED line, and the three line numbers that place the call. With port 8822
   shown free, run `just verify-quint` and quote its whole output and exit status. It
   must be `ai_tmp/qm14/baseline.log`, seconds and ports aside (claim I's second half).
   The script uses no array, no `local` and no `[[`, as its header says.
6. **Words.** Edit the script's header comment and each page in Files touched, then
   run `just check-docs`. Decision 0021 keeps what stays open: the recipe still does
   not show which process answered a run. It gains what is now closed: a launched
   server that reports it could not bind fails the run under its own name.
7. **Adversarial review** (checkpoint 2: `conformance` and `breakage`, per
   `tickets/CONVENTIONS.md` §14, over `git diff "$base"...HEAD` plus the uncommitted
   changes, with the output of steps 2 and 5, before the final commit). Questions:
   - Is the call to `server_up` the first thing `run_verify` does with the log, before
     `wait_free` and the launch check, and is there a `return` or an `exit` path that
     skips it?
   - Can a command in the new code fail and the script go on, or stop with no FAILED
     line? Does it read a log through `count` or `has_match`, as the rest of the
     script does, so that an unreadable log is a failure and not a pass?
   - Would the new code behave the same under dash on the runner as under bash 3.2?
   - Is any line the recipe printed before changed, and does the green run differ
     from the baseline in anything but seconds and ports?
   - Does each page say what the code does, and does any still say that a failure to
     bind goes unseen?
8. **Commit and hand back.** Commit the work. Rerun Verification and quote it, headed
   by the full commit id. Set `status: done` here and in the README's index, write the
   hand-back notes, and commit the record. Then run `just check` once more, on the
   record's commit, and show its last line and an empty `git status --short`. Before
   asking to push, run `git fetch origin` (network, authorised), merge or rebase onto
   the series base, rerun `just check` and Verification, and requote both
   (`tickets/CONVENTIONS.md` §11, "Green"; shared rule 13). If the merge or rebase
   changed a file under Files touched, checkpoint 2 did not see that change: show its
   diff and ask whether it is reviewed first. **Stop** before pushing or opening a
   pull request: both need authorisation (`tickets/CONVENTIONS.md` §11, "Separately
   authorised actions").

## Acceptance criteria

- The smoke is quoted, headed by the commit: under `/bin/sh` and under `dash`, the log
  with neither failure line passes, and each of the other seven fails with exit status
  1 and one FAILED line, which for the two logs under Context reads
  `did not start: the Apalache server Quint launched on localhost:<P> could not bind`
  after the label, with Apalache's line and `run the recipe again` as details (and no
  `run the recipe again` on the four non-bind failures). The log with a start error and no
  running line reads `failed while starting`, and not the launch check's line, and the
  `code null` log reads `exited before the run ended`.
- Step 2's red run is quoted: on the untouched script the smoke stopped with exit
  status 1 at the search for `server_up() {`.
- The call to `server_up` is on the line before `run_verify`'s call of `wait_free`,
  quoted from the committed file with both line numbers, and nothing between the run
  and that call returns, exits or reads the log.
- `just verify-quint` exits 0 on the committed `quint/`, and its quoted output is the
  baseline's, seconds and ports aside: the same roster, `Canary` violated, 28
  properties held, the nine witnesses reached, the ten mutants each caught by the
  property the baseline names, and a last line with 21 runs.
- `quint/`, `scripts/verify-quint-model.py`, the `Justfile`, `pyproject.toml` and
  `.github/workflows/ci.yml` are unchanged: `git diff "$base"...HEAD --stat` names none
  of them.
- Decision 0021, the script's header and "Verify the Quint model" say what the recipe
  reports for a server that could not bind, and `just check-docs` passes.
- Claim I has its outcome recorded with what settled it, and the table under Context
  is confirmed or corrected.
- The ruling on each of the three design points is recorded, with every sentence it
  changed here.
- Both checkpoints are recorded as §14's Record asks, with the series' deltas.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing after the commit, and both hold again on the
  record's commit.

## Verification

Run from a file as one `sh` script, from the repository's root, with
`.pixi/envs/default/bin` first on `PATH`, with `dash` on `PATH`, with `base` set to the
commit step 1 recorded, and with port 8822 free. `ai_tmp/qm14/baseline.log` is step
1's. The
function's name and the three messages are design points 2 and 3's; where step 4's
ruling changed one, the plan lists the replacement and Departures quotes it.

```sh
set -eu
git rev-parse HEAD
: "${base:?set base to the commit step 1 recorded}"
out=ai_tmp/qm14/verify
mkdir -p "$out"

# The smoke. The script's own functions, cut from the file, run on eight logs.
smoke=$out/smoke
rm -rf "${smoke:?}"
mkdir "$smoke"
sed -n '/^[a-z_][a-z_]*() {$/,/^}$/p' scripts/verify-quint.sh >| "$smoke/functions.sh"
grep -Fx 'server_up() {' "$smoke/functions.sh"
grep -Fx 'report() {' "$smoke/functions.sh"
# The check is called once, on the line before the wait for the port and before the
# launch check; control-flow reachability in run_verify is checked by source inspection.
sed -n '/^run_verify() {$/,/^}$/p' "$smoke/functions.sh" >| "$smoke/run_verify.sh"
grep -n -Fx '    server_up "$rv_log" "$rv_label" "$port"' "$smoke/run_verify.sh" >| "$smoke/call.up"
grep -n -Fx '    wait_free "$port" "$rv_label" "$rv_log"' "$smoke/run_verify.sh" >| "$smoke/call.wait"
grep -n -Fx "    count -Fx 'No running Apalache server found, launching...' \"\$rv_log\"" "$smoke/run_verify.sh" >| "$smoke/call.launch"
test "$(wc -l < "$smoke/call.up")" -eq 1
test "$(wc -l < "$smoke/call.wait")" -eq 1
test "$(wc -l < "$smoke/call.launch")" -eq 1
up=$(cut -d : -f 1 "$smoke/call.up")
wf=$(cut -d : -f 1 "$smoke/call.wait")
lc=$(cut -d : -f 1 "$smoke/call.launch")
echo "run_verify calls server_up at its line $up, wait_free at its line $wf, and the launch check at its line $lc"
test "$((up + 1))" -eq "$wf"
test "$wf" -lt "$lc"

# launch <P>: the lines of a run whose server announced itself on <P>.
launch() {
    printf '%s\n' 'No running Apalache server found, launching...' \
        'Using existing Apalache distribution in .quint/apalache-dist-0.62.4/apalache/bin/apalache-mc' \
        "Launching Apalache server on localhost:$1" \
        'Spawning: .quint/apalache-dist-0.62.4/apalache/bin/apalache-mc' \
        'Started Apalache server on pid=73057' \
        '# APALACHE version: 0.62.4 | build: 7954daf                       I@23:43:17.193' \
        "Starting checker server on port $1...                          I@23:43:17.194" \
        "The Apalache server is running on port $1. Press Ctrl-C to stop."
}
bind1='Error while starting Apalache server: Failed to bind to address 0.0.0.0/0.0.0.0:65357: Address already in use E@23:43:17.544'
bind2='Error while starting Apalache server: Failed to bind to address 0.0.0.0/0.0.0.0:51695: Address already in use E@16:52:51.143'
other='Error while starting Apalache server: a scratch error that is not a bind E@00:00:00.000'
exited='Apalache server exited with code 1, exiting as well'
exited_null='Apalache server exited with code null, exiting as well'
{ launch 65357; printf '%s\n' "$bind1" "$exited"; } >| "$smoke/bind-first.log"
{ launch 51695; printf '%s\n' "$bind2" "$exited"; } >| "$smoke/bind-second.log"
{ launch 65357; printf '%s\n' "$bind1"; } >| "$smoke/bind-alone.log"
{ launch 65357; printf '%s\n' "$other" "$exited"; } >| "$smoke/start-error.log"
# The same error from a server that never printed its running line, launch's last.
{ launch 65357 | sed '$d'; printf '%s\n' "$other" "$exited"; } >| "$smoke/start-error-early.log"
grep -c -F 'The Apalache server is running on port' "$smoke/start-error.log"
if grep -F 'The Apalache server is running on port' "$smoke/start-error-early.log"; then exit 1; else test "$?" -eq 1; fi
{ launch 65357; printf '%s\n' "$exited"; } >| "$smoke/exited.log"
{ launch 65357; printf '%s\n' "$exited_null"; } >| "$smoke/exited-null.log"
{ launch 65357; printf '%s\n' '[ok] No violation found (1234ms).'; } >| "$smoke/clean.log"

cat >| "$smoke/driver.sh" <<'EOF'
set -eu
LC_ALL=C
export LC_ALL
tmp=$1
reported=''
. "$tmp/functions.sh"
server_up "$tmp/$2.log" "$3" "$4"
echo 'server_up returned'
EOF

# smoked <name> <label> <P> <text> <detail> <advice:yes|no>: under $shell the check
# fails on the log with one FAILED line (<label>: <text>), <detail> as a detail line,
# and `run the recipe again` iff <advice> is yes.
smoked() {
    if "$shell" "$smoke/driver.sh" "$smoke" "$1" "$2" "$3" >| "$smoke/$1.$tag.out" 2>&1; then st=0; else st=$?; fi
    printf '%s under %s: exit %s\n' "$1" "$shell" "$st"
    test "$st" -eq 1
    grep '^verify-quint: FAILED:' "$smoke/$1.$tag.out" >| "$smoke/$1.$tag.failed"
    test "$(wc -l < "$smoke/$1.$tag.failed")" -eq 1
    grep -Fx -- "verify-quint: FAILED: $2: $4" "$smoke/$1.$tag.failed"
    grep -Fx -- "verify-quint:   $5" "$smoke/$1.$tag.out"
    if [ "$6" = yes ]; then
        grep -Fx -- 'verify-quint:   run the recipe again' "$smoke/$1.$tag.out"
    else
        if grep -Fx -- 'verify-quint:   run the recipe again' "$smoke/$1.$tag.out"; then exit 1; else test "$?" -eq 1; fi
    fi
    if grep -F 'server_up returned' "$smoke/$1.$tag.out"; then exit 1; else test "$?" -eq 1; fi
}
for shell in /bin/sh dash; do
    tag=${shell##*/}
    # The negative control first: the launch lines and neither failure line.
    if "$shell" "$smoke/driver.sh" "$smoke" clean pachinko_walk 65357 >| "$smoke/clean.$tag.out" 2>&1; then st=0; else st=$?; fi
    printf 'clean under %s: exit %s\n' "$shell" "$st"
    test "$st" -eq 0
    printf 'server_up returned\n' | cmp - "$smoke/clean.$tag.out"
    smoked bind-first qm03-claim-leaves-pocket-queued 65357 \
        'did not start: the Apalache server Quint launched on localhost:65357 could not bind' "$bind1" yes
    smoked bind-second pachinko_walk 51695 \
        'did not start: the Apalache server Quint launched on localhost:51695 could not bind' "$bind2" yes
    smoked bind-alone pachinko_walk 65357 \
        'did not start: the Apalache server Quint launched on localhost:65357 could not bind' "$bind1" yes
    smoked start-error pachinko_walk 65357 \
        'did not start: the Apalache server Quint launched on localhost:65357 failed while starting' "$other" no
    smoked start-error-early pachinko_walk 65357 \
        'did not start: the Apalache server Quint launched on localhost:65357 failed while starting' "$other" no
    smoked exited pachinko_walk 65357 \
        'the Apalache server Quint launched on localhost:65357 exited before the run ended' "$exited" no
    smoked exited-null pachinko_walk 65357 \
        'the Apalache server Quint launched on localhost:65357 exited before the run ended' "$exited_null" no
done

# Green, through the recipe: the baseline's output, seconds and ports aside.
status=$(git status --short)
test -z "$status"
sh -n scripts/verify-quint.sh
just check-quint
if just verify-quint >| "$out/green.log" 2>&1; then st=0; else st=$?; fi
echo "green: exit $st"
test "$st" -eq 0
test "$(grep -Ec ', port [0-9]+\)$' "$out/green.log")" -eq 21
if grep -F ', port 8822)' "$out/green.log"; then exit 1; else test "$?" -eq 1; fi
tail -n 1 "$out/green.log" |
    grep -Ex 'verify-quint: quint: verified in [0-9]+ s: 1 instance, 28 properties, 9 witnesses, 10 mutants, 21 runs'
# plain <log>: the log with each run's seconds and port, and the total, taken out.
plain() {
    sed -E 's/ \([0-9]+ s, port [0-9]+\)$//; s/: verified in [0-9]+ s: /: verified: /' "$1"
}
plain ai_tmp/qm14/baseline.log >| "$out/baseline.plain"
plain "$out/green.log" >| "$out/green.plain"
test "$(wc -l < "$out/baseline.plain")" -eq 25
if grep -E 'port [0-9]+\)$|verified in' "$out/green.plain"; then exit 1; else test "$?" -eq 1; fi
cmp "$out/baseline.plain" "$out/green.plain"

# Nothing but the script and the words changed.
if git diff --quiet "$base"...HEAD -- scripts/verify-quint.sh; then exit 1; else test "$?" -eq 1; fi
git diff --quiet "$base"...HEAD -- quint scripts/verify-quint-model.py Justfile pyproject.toml .github

just check-docs
just check
status=$(git status --short)
test -z "$status"
```

The smoke block runs before the test for a clean tree, so that step 2 and step 5 can
run it alone on a tree with uncommitted changes; it writes only under `ai_tmp/`. Each
`if grep … then exit 1; else test "$?" -eq 1; fi` passes by printing nothing, and each
follows its positive control: the running line is counted in the log that has it
before the log without it is searched, `server_up returned` is matched in the clean
log's output first, `run the recipe again` is matched on the three bind logs before its
absence is checked on the four non-bind failure logs, the 21 port lines and the `verified in` line are matched in the raw
log before the search of the stripped one, and the first `git diff --quiet` shows that
the comparison sees a changed file before the second passes on the unchanged ones.
`smoked` looks for its text on the script's own `verify-quint: FAILED:` line, whole, and
requires exactly one such line. The three `grep -n` lines place the call: each must match
exactly one line of `run_verify` as cut from the file, the call of `wait_free` must
be the line after the call of `server_up`, and `wait_free` must precede the first
launch-check `count` line, so moving `server_up` (or both calls together) below the
wait or the launch check fails here; control-flow reachability in `run_verify` is
checked by source inspection in checkpoint 2. The eight logs are built here, from the lines under Context and
`apalache.js`, so the block needs no file from another machine.

The smoke block was run on 2026-12-03, as written here, against a scratch copy of the
script at `8ce53e2` that held a prototype of `server_up`: it passed under `/bin/sh` and
under `dash` on macOS, on the untouched script it stopped at its first `grep` with
exit status 1, and on a copy whose call was the last command of `run_verify` it stopped
at the comparison of the two line numbers. The lines after it, from `sh -n` on, were
written without being run.
The count of 25 lines assumes that the baseline's log holds the recipe's own lines and
nothing else, as QM05's hand-back shows of a run at `0774928` (Baseline). If any line
does not hold at the base, correct it and record the correction under Departures.

## Hand-back notes

### Base and branch

- Branch: `ticket/qm14-bind-failure-report` in worktree `.supacode/repos/pachinko/ticket/qm14-bind-failure-report`.
- Base (`base`): `25425b61e868ee4555f75875735b6f208abc3d91`, merging QM04 (`07749286fd35bff444b59ce988b68d4f7794be75`, `origin/ticket/qm04-publish`) onto `origin/quint-spec` (`df3360476e0caaa669e4dbfd05c27f6edf3c9645`, PR #66 `mk-quint-recipe-tickets`), authorised by the maintainer at step 1.
- Ancestry and tracked ticket files at `25425b61e868ee4555f75875735b6f208abc3d91`:
  - `git merge-base --is-ancestor 0774928 HEAD` -> `exit 0`
  - `git ls-files .scratch/quint-model/` lists `.scratch/quint-model/QM14-bind-failure-report.md` and `.scratch/quint-model/README.md`.
- `PATH="$HOME/.cargo/bin:$PATH" just initialize` (network, authorised) -> `exit 0`.

### Baseline

At `25425b61e868ee4555f75875735b6f208abc3d91` (untouched worktree):

- `PATH="$HOME/.cargo/bin:$PATH" just check` -> `exit 0`, last line:
  `All checks passed and the worktree is unchanged.`
- Port 8822 probe (positive control first):
  `positive control (port 61193 bound): busy` / `port 8822: free` (`exit 0`).
- `PATH="$HOME/.cargo/bin:$PATH" just verify-quint >| ai_tmp/qm14/baseline.log 2>&1` -> `exit 0` (`25` lines):
  - First line: `verify-quint: quint: 1 instance, 28 properties, 9 witnesses, 10 mutants`
  - Last line: `verify-quint: quint: verified in 272 s: 1 instance, 28 properties, 9 witnesses, 10 mutants, 21 runs`

### Claims

- **Claim I (holds, with the `QM14-C01` normal-shutdown qualification).**
  - *First half (read at `25425b6` in `tools/quint/node_modules/@informalsystems/quint/dist/src/apalache.js`, installed Quint CLI `0.34.0`):*
    - `stopWithQuint` / `exitHandler` (lines 438–463): line 442 executes `apalache.removeAllListeners('exit');` before killing the spawned Apalache process on `process.on('exit', exitHandler)` (line 463).
    - Child `'exit'` listener inside `connect` (lines 517–524):

      ```js
      518:             apalache.on('exit', code => {
      519:                 (0, verbosity_1.debugLog)(verbosityLevel, `Apalache server exited with code ${code}, exiting as well`);
      520:                 // Remove 'exit' listeners (`process.exit()` delivers another 'exit' event)
      521:                 process.removeAllListeners('exit');
      522:                 // Exit for real
      523:                 process.exit(1);
      524:             });
      ```

    - Two details confirmed from source: Node passes `code = null` when the child is terminated by a signal (so `server_up` matches `([0-9][0-9]*|null)`), and Quint prints `[violation] Found an issue` (`cliReporting.js:246`) before awaiting the Rust evaluator while `stopWithQuint` removes the child `'exit'` listener at `process.on('exit')`, so an unexpected server exit during post-result reporting can still print Quint's line and trigger `server_up` accurately (`QM14-C01`, recorded under Open points).
  - *Second half (run):* `just verify-quint` passed with `exit 0` in step 5 (`25425b6` with uncommitted changes, `257 s`), step 8 pre-merge (`a8a68e3`, `263 s`), and step 8 post-merge (`121e7038dc4fe7b19197dae366df8380d6f0d939`, `259 s`); all 21 runs passed through `server_up` and none tripped it.
- **Context table confirmed at `25425b6`:** All four callers of `run_verify` in `scripts/verify-quint.sh` match the table verbatim on `st=1` with no expected outcome lines: canary (lines 761–782, `report` at 779), pass (lines 786–807, `report` at 803), witness (lines 811–823, `report` at 820), mutant (lines 837–849, `report` at 846). No correction to the table was needed.

### Design rulings

Maintainer rulings at step 4 (2026-12-04, at `25425b6`, before any tracked file changed):

1. **Design point 1 (bind failure report and placement):** Recommended accepted — fix the report only; `server_up` runs straight after `just quint verify`, on the line immediately before `wait_free` and before the launch check; no retry, no process kill.
2. **Design point 2 (three cases and messages):** Recommended accepted — three cases in order (`could not bind` with `run the recipe again`, `failed while starting`, `exited before the run ended` matching `([0-9][0-9]*|null)`), printing matched diagnostic lines as details via `grep -a -E`.
3. **Design point 3 (how the branch is controlled, and `QM14-C03`/`B03`):** Recommended accepted — extract `server_up` from the committed script and smoke under `/bin/sh` and `dash`, plus the `run_verify` placement check and Checkpoint 2 source inspection of reachability; no test hook and no stand-in `just`.
4. **Checkpoint 1 follow-ups (`QM14-C04`/`B05` and `QM14-C01`/`B01`/`B02`):** Recommended accepted — fold both the bind-only `run the recipe again` advice assertions (positive on bind logs, negative on non-bind logs) and the `exited-null` (`code null`) fixture into Verification (recorded under Departures), and record `QM14-C01`, `QM14-B01` and `QM14-B02` under Open points without changing `server_up`'s scope.

### Checkpoint 1: the plan

- **Harness and model:** `codex exec -m gpt-6.2-sol -s read-only`, lenses `conformance` and `breakage` over `ai_tmp/qm14/plan.md`, `ai_tmp/qm14/step2-output.md` and `ai_tmp/qm14/baseline.log` at `25425b6` (both `exit 0`). Triaged by fresh subagent into `ai_tmp/review/QM14-1/verdicts.md`.
- **Findings and verdicts (11 total: 0 High, 6 Medium, 5 Low; no Round 2):**
  - `QM14-C01` (Med): `valid` — Quint removes the child `'exit'` listener at `process.on('exit')`, not upon printing `[violation]`; qualified Claim I in `plan.md` and recorded under Claims and Open points.
  - `QM14-C02` (Med) & `QM14-B06` (Low): `valid` — `docs/explanation/security-model.md` unconditionally claimed every run reaches the post-run port wait and launch check; scheduled qualifying edit in `plan.md` and applied in step 6.
  - `QM14-C03` (Med) & `QM14-B03` (Med): `valid` — static line-adjacency check does not prove dynamic reachability in `run_verify`; clarified in `plan.md`, ruled at step 4 to keep Checkpoint 2 source inspection.
  - `QM14-C04` (Low) & `QM14-B05` (Low): `valid` — Verification's smoke did not assert bind-only retry advice or `code null`; folded into Verification per step 4 ruling 4.
  - `QM14-C05` (Low): `valid` — Verification redirects `just verify-quint` to `green.log` and uses `git diff --quiet`; added full `green.log` and `git diff "$base"...HEAD --stat` quoting to step 8 hand-back checklist.
  - `QM14-B01` (Med): `valid` — Quint prints multiline string values verbatim on the merged log; qualified `plan.md` and recorded under Open points (`quint/pachinko.qnt` uses only single-line identifiers).
  - `QM14-B02` (Med): `valid` — Apalache inherits stdout/stderr fds and `stopWithQuint` does not wait for the child, so in Decision 0021's competing-listener race a late bind line can land after `server_up` scans; qualified `plan.md` and recorded under Open points.
  - `QM14-B04` (Low): `valid` — a NUL byte elsewhere caused BSD/GNU `grep -E` to print `Binary file ... matches` instead of the matched detail line; switched detail extraction in `plan.md` and `server_up` to `grep -a -E` and verified with a NUL-byte probe under `/bin/sh` and `dash`.
- **Applied:** All plan updates applied to `ai_tmp/qm14/plan.md` before step 4 (no tracked file edited). **Handed back:** none.

### Checkpoint 2: the diff

- **Harness and model:** `codex exec -m gpt-6.2-sol -s read-only`, lenses `conformance` and `breakage` over `ai_tmp/review/QM14-2/diff.patch` (`git diff 25425b6`), `ai_tmp/qm14/step2-output.md`, `ai_tmp/qm14/step5-smoke.log`, `ai_tmp/qm14/step5-green.log` and `ai_tmp/qm14/baseline.log` (both `exit 0`). Triaged and applied by fresh subagent into `ai_tmp/review/QM14-2/verdicts.md`.
- **Findings and verdicts (5 total: 0 High, 1 Medium, 4 Low; zero findings on `scripts/verify-quint.sh`; no Round 2):**
  - `QM14-2-C01` (Low): `valid` — Step 5 still read `seven logs` / `two line numbers` after step 4's ruling; updated to `eight logs` / `three line numbers`.
  - `QM14-2-C02` (Low): `valid` — `docs/decisions/0021-project-managed-quint-cli.md` abbreviated Apalache's line without `Press Ctrl-C to stop.`; completed to the full literal line checked by `count -Fx`.
  - `QM14-2-C03` (Low): `valid` — raw `step5-green.log` lacked commit heading and explicit exit status; quoted with commit heading and explicit exit status in Verification below.
  - `QM14-2-B01` (Med): `valid` — smoke checked `up + 1 == wf` without confirming `wf < launch_count`; tightened Verification's smoke block to also locate `count -Fx 'No running Apalache server found, launching...' "$rv_log"` (`call.launch`), assert `wf < lc`, and state that reachability is checked by source inspection in checkpoint 2.
  - `QM14-2-B02` (Low): `valid` — `docs/how-to/work-with-the-specs.md` implied sequential port reuse causes failure; tightened to overlapping concurrent runs.
- **Applied:** All 4 tracked fixes applied within Files touched; `scripts/verify-quint.sh` was unchanged (both lenses independently confirmed `server_up` and `wait_free` are unconditionally reachable before the launch check). **Handed back:** none.
- **Rerun after Checkpoint 2 fixes:** At `25425b6` with uncommitted changes: updated Verification smoke block `exit 0` (`run_verify calls server_up at its line 20, wait_free at its line 21, and the launch check at its line 24`), `just check-docs` `exit 0` (`Validated 50 pages and 51 canonical topics.`), then full Verification rerun on the committed tree `a8a68e308d7184fce4432a89e7d7f47bc2ed9da4` below.

### Departures

1. **Base commit.** QM04 (`0774928`) was not yet merged into `origin/quint-spec` (`df33604`), and `0774928` alone does not track `QM14-bind-failure-report.md`. With the maintainer's authorisation at step 1, `base` (`25425b61e868ee4555f75875735b6f208abc3d91`) merges `0774928` onto `df33604`.
2. **Ticket text and Verification updated by Step 4 ruling 4 (`QM14-C04`/`B05`) and Checkpoint 2 (`QM14-2-C01`/`B01`):**
   - Design point 3: `calls server_up on seven logs: ... one with Quint's line alone, and one with the launch lines and neither failure line, which must pass.` -> expanded to eight logs (`code 1` and `code null`) plus bind-only `run the recipe again` advice checks.
   - Step 5: `seven logs under each of two shells, each with its exit status and its FAILED line, and the two line numbers that place the call.` -> `eight logs under each of two shells, each with its exit status and its FAILED line, and the three line numbers that place the call.`
   - Acceptance criteria: `each of the other six fails with exit status 1 and one FAILED line ... with Apalache's line as a detail.` -> `each of the other seven fails with exit status 1` with `run the recipe again` on bind failures only and `exited before the run ended` on `code null`.
   - Verification: expanded from 7 to 8 logs (`exited-null.log`), added 6th `yes|no` advice parameter to `smoked`, and added `call.launch` (`test "$wf" -lt "$lc"`) to place `wait_free` before the launch check (`run_verify calls server_up at its line 20, wait_free at its line 21, and the launch check at its line 24`).
3. **Handbook pages checked in step 6:** `docs/explanation/security-model.md` (in Files touched) was qualified per Checkpoint 1 (`QM14-C02`, `QM14-B06`) so it does not claim runs failing `server_up` reach the post-run port wait or launch check. `docs/reference/commands.md` and `docs/decisions/0022-quint-model-of-the-queue.md` were read in full and had no sentence made false by the change, so neither was edited.

### Handed back

None.

### Verification

#### Step 2 red run (untouched script at `25425b61e868ee4555f75875735b6f208abc3d91`)

```text
+ set -eu
+ git rev-parse HEAD
25425b61e868ee4555f75875735b6f208abc3d91
+ : 25425b61e868ee4555f75875735b6f208abc3d91
+ out=ai_tmp/qm14/verify
+ mkdir -p ai_tmp/qm14/verify
+ smoke=ai_tmp/qm14/verify/smoke
+ rm -rf ai_tmp/qm14/verify/smoke
+ mkdir ai_tmp/qm14/verify/smoke
+ sed -n '/^[a-z_][a-z_]*() {$/,/^}$/p' scripts/verify-quint.sh
+ grep -Fx 'server_up() {' ai_tmp/qm14/verify/smoke/functions.sh
red smoke (-x): exit 1
```

#### Step 5 green run (`25425b61e868ee4555f75875735b6f208abc3d91` with uncommitted changes)

- `sh -n scripts/verify-quint.sh && dash -n scripts/verify-quint.sh` -> `exit 0`.
- Smoke (8 logs under `/bin/sh` and `dash`) -> `exit 0` (`run_verify calls server_up at its line 20 and wait_free at its line 21`).
- Supplementary edge checks under `/bin/sh` and `dash`: NUL-byte log (`QM14-B04`) -> `exit 1` with literal detail line `verify-quint:   Error while starting Apalache server: Failed to bind to address 0.0.0.0/0.0.0.0:65357: Address already in use E@23:43:17.544`; missing log -> `exit 1` with `verify-quint: FAILED: grep could not read ai_tmp/qm14/verify/smoke/does-not-exist.log (status 2)`.
- Port 8822 probe: `positive control (port 63531 bound): busy`, `port 8822: free` (`exit 0`).
- `just verify-quint` -> `exit 0` in `257 s`: `verify-quint: quint: verified in 257 s: 1 instance, 28 properties, 9 witnesses, 10 mutants, 21 runs`; `cmp` of stripped output against `ai_tmp/qm14/baseline.log` -> `exit 0` (`25` lines identical).

#### Step 8 post-merge Verification at `121e7038dc4fe7b19197dae366df8380d6f0d939`

After `git fetch origin` (network, authorised), merged `origin/quint-spec` (`d9c32ea`, `Cargo.lock` only) and `origin/ticket/qm04-publish` (`b93444b`, `.scratch/quint-model/QM04-publish.md` and 5 added lines in `docs/decisions/0022-quint-model-of-the-queue.md`), yielding `121e7038dc4fe7b19197dae366df8380d6f0d939`, and reran Verification whole.

Port 8822 probe before run: `positive control (port 50577 bound): busy`, `port 8822: free` (`exit 0`).

Call placement in committed `scripts/verify-quint.sh` (`121e7038dc4fe7b19197dae366df8380d6f0d939`):

```text
468:     rv_t1=$(date +%s) || rv_t1=''
469:     runs=$((runs + 1))
470:     server_up "$rv_log" "$rv_label" "$port"
471:     wait_free "$port" "$rv_label" "$rv_log"
472:     [ -n "$rv_t1" ] || fail "cannot read the clock"
473:     secs=$((rv_t1 - rv_t0))
474:     count -Fx 'No running Apalache server found, launching...' "$rv_log"
```

Verification script (`PATH="$PWD/.pixi/envs/default/bin:$HOME/.cargo/bin:$PATH" base=25425b61e868ee4555f75875735b6f208abc3d91 sh ai_tmp/qm14/verify.sh`) -> `exit 0`:

```text
121e7038dc4fe7b19197dae366df8380d6f0d939
server_up() {
report() {
run_verify calls server_up at its line 20, wait_free at its line 21, and the launch check at its line 24
1
clean under /bin/sh: exit 0
bind-first under /bin/sh: exit 1
verify-quint: FAILED: qm03-claim-leaves-pocket-queued: did not start: the Apalache server Quint launched on localhost:65357 could not bind
verify-quint:   Error while starting Apalache server: Failed to bind to address 0.0.0.0/0.0.0.0:65357: Address already in use E@23:43:17.544
verify-quint:   run the recipe again
bind-second under /bin/sh: exit 1
verify-quint: FAILED: pachinko_walk: did not start: the Apalache server Quint launched on localhost:51695 could not bind
verify-quint:   Error while starting Apalache server: Failed to bind to address 0.0.0.0/0.0.0.0:51695: Address already in use E@16:52:51.143
verify-quint:   run the recipe again
bind-alone under /bin/sh: exit 1
verify-quint: FAILED: pachinko_walk: did not start: the Apalache server Quint launched on localhost:65357 could not bind
verify-quint:   Error while starting Apalache server: Failed to bind to address 0.0.0.0/0.0.0.0:65357: Address already in use E@23:43:17.544
verify-quint:   run the recipe again
start-error under /bin/sh: exit 1
verify-quint: FAILED: pachinko_walk: did not start: the Apalache server Quint launched on localhost:65357 failed while starting
verify-quint:   Error while starting Apalache server: a scratch error that is not a bind E@00:00:00.000
start-error-early under /bin/sh: exit 1
verify-quint: FAILED: pachinko_walk: did not start: the Apalache server Quint launched on localhost:65357 failed while starting
verify-quint:   Error while starting Apalache server: a scratch error that is not a bind E@00:00:00.000
exited under /bin/sh: exit 1
verify-quint: FAILED: pachinko_walk: the Apalache server Quint launched on localhost:65357 exited before the run ended
verify-quint:   Apalache server exited with code 1, exiting as well
exited-null under /bin/sh: exit 1
verify-quint: FAILED: pachinko_walk: the Apalache server Quint launched on localhost:65357 exited before the run ended
verify-quint:   Apalache server exited with code null, exiting as well
clean under dash: exit 0
bind-first under dash: exit 1
verify-quint: FAILED: qm03-claim-leaves-pocket-queued: did not start: the Apalache server Quint launched on localhost:65357 could not bind
verify-quint:   Error while starting Apalache server: Failed to bind to address 0.0.0.0/0.0.0.0:65357: Address already in use E@23:43:17.544
verify-quint:   run the recipe again
bind-second under dash: exit 1
verify-quint: FAILED: pachinko_walk: did not start: the Apalache server Quint launched on localhost:51695 could not bind
verify-quint:   Error while starting Apalache server: Failed to bind to address 0.0.0.0/0.0.0.0:51695: Address already in use E@16:52:51.143
verify-quint:   run the recipe again
bind-alone under dash: exit 1
verify-quint: FAILED: pachinko_walk: did not start: the Apalache server Quint launched on localhost:65357 could not bind
verify-quint:   Error while starting Apalache server: Failed to bind to address 0.0.0.0/0.0.0.0:65357: Address already in use E@23:43:17.544
verify-quint:   run the recipe again
start-error under dash: exit 1
verify-quint: FAILED: pachinko_walk: did not start: the Apalache server Quint launched on localhost:65357 failed while starting
verify-quint:   Error while starting Apalache server: a scratch error that is not a bind E@00:00:00.000
start-error-early under dash: exit 1
verify-quint: FAILED: pachinko_walk: did not start: the Apalache server Quint launched on localhost:65357 failed while starting
verify-quint:   Error while starting Apalache server: a scratch error that is not a bind E@00:00:00.000
exited under dash: exit 1
verify-quint: FAILED: pachinko_walk: the Apalache server Quint launched on localhost:65357 exited before the run ended
verify-quint:   Apalache server exited with code 1, exiting as well
exited-null under dash: exit 1
verify-quint: FAILED: pachinko_walk: the Apalache server Quint launched on localhost:65357 exited before the run ended
verify-quint:   Apalache server exited with code null, exiting as well
check-quint: 1 .qnt file(s) typecheck with Quint 0.34.0
green: exit 0
verify-quint: quint: verified in 259 s: 1 instance, 28 properties, 9 witnesses, 10 mutants, 21 runs
Validated 50 pages and 51 canonical topics.
All checks passed and the worktree is unchanged.
post-merge verification exit 0
```

Full committed `just verify-quint` output (`ai_tmp/qm14/verify/green.log`, at `121e7038dc4fe7b19197dae366df8380d6f0d939`, `exit 0`; `cmp` with stripped `baseline.log` exited `0`):

```text
verify-quint: quint: 1 instance, 28 properties, 9 witnesses, 10 mutants
verify-quint: pachinko_walk: max-steps 6; properties: LeasedHasOneActiveLease UnleasedHasNoActiveLease UniquePublisherId UniqueConsumerId OnePocketPerKey OneRecordPerKeyPerPocket OneActiveLeasePerPocket OneActiveLeasePerConsumer UniquePocketPosition UniqueRecordPosition PocketPositionsBelowNext RecordPositionsBelowNext effect_PublisherJoins effect_ConsumerJoins effect_PublishIntoNewPocket effect_PublishNewKey effect_Supersede effect_DropStalePublish effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release AnsweredStepIsByJoinedParty PublishAnsweredByOneRule QueuedRecordKeepsPosition ShedVersionIsQueued
verify-quint: pachinko_walk: Canary violated (10 s, port 50638)
verify-quint: pachinko_walk: 28 properties hold for 6 steps (70 s, port 50651)
verify-quint: pachinko_walk: witness_PublisherJoins reached (7 s, port 50747)
verify-quint: pachinko_walk: witness_ConsumerJoins reached (7 s, port 50766)
verify-quint: pachinko_walk: witness_PublishIntoNewPocket reached (9 s, port 50782)
verify-quint: pachinko_walk: witness_PublishNewKey reached (8 s, port 50835)
verify-quint: pachinko_walk: witness_Supersede reached (7 s, port 50854)
verify-quint: pachinko_walk: witness_DropStalePublish reached (8 s, port 50870)
verify-quint: pachinko_walk: witness_PullClaimsFrontPocket reached (8 s, port 50882)
verify-quint: pachinko_walk: witness_PullFindsNoPocket reached (8 s, port 50897)
verify-quint: pachinko_walk: witness_ReleaseRequeuesPocket reached (8 s, port 50914)
verify-quint: qm03-claim-ignores-held-lease: caught by OneActiveLeasePerConsumer (10 s, port 50928)
verify-quint: qm03-claim-leaves-pocket-queued: caught by OneActiveLeasePerPocket (10 s, port 50976)
verify-quint: qm04-equal-rank-publish-replaces-payload: caught by UnansweredStepChangesNothing (8 s, port 51000)
verify-quint: qm04-higher-rank-on-leased-pocket-shed-as-stale: caught by ShedVersionIsQueued (9 s, port 51018)
verify-quint: qm04-identical-stale-publish-lost: caught by effect_DropStalePublish (9 s, port 51034)
verify-quint: qm04-new-key-reuses-position: caught by UniqueRecordPosition (7 s, port 51049)
verify-quint: qm04-new-pocket-counter-short: caught by RecordPositionsBelowNext (7 s, port 51066)
verify-quint: qm04-stale-publish-dropped-silently: caught by ShedVersionIsQueued (7 s, port 51082)
verify-quint: qm04-supersede-moves-position: caught by QueuedRecordKeepsPosition (8 s, port 51130)
verify-quint: qm04-unjoined-publisher-opens-pocket: caught by AnsweredStepIsByJoinedParty (7 s, port 51149)
verify-quint: not mutation-tested: LeasedHasOneActiveLease UnleasedHasNoActiveLease UniquePublisherId UniqueConsumerId OnePocketPerKey OneRecordPerKeyPerPocket UniquePocketPosition PocketPositionsBelowNext effect_PublisherJoins effect_ConsumerJoins effect_PublishIntoNewPocket effect_PublishNewKey effect_Supersede effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards ActionsNameTheirLease_release PublishAnsweredByOneRule
verify-quint: quint: verified in 259 s: 1 instance, 28 properties, 9 witnesses, 10 mutants, 21 runs
```

Diff stat (`git diff 25425b61e868ee4555f75875735b6f208abc3d91...121e7038dc4fe7b19197dae366df8380d6f0d939 --stat`, `exit 0`; none of `quint/`, `scripts/verify-quint-model.py`, `Justfile`, `pyproject.toml`, `.github/` changed; `Cargo.lock`, `QM04-publish.md`, and 5 lines of `docs/decisions/0022-quint-model-of-the-queue.md` came from the merges of `origin/quint-spec` and `origin/ticket/qm04-publish`):

```text
 .scratch/quint-model/QM04-publish.md             | 222 ++++++++++++++--
 .scratch/quint-model/QM14-bind-failure-report.md | 310 +++++++++++++++++++++--
 .scratch/quint-model/README.md                   |   2 +-
 Cargo.lock                                       |   4 +-
 docs/decisions/0021-project-managed-quint-cli.md |  25 +-
 docs/decisions/0022-quint-model-of-the-queue.md  |   7 +-
 docs/explanation/security-model.md               |   4 +-
 docs/how-to/work-with-the-specs.md               |   8 +-
 scripts/verify-quint.sh                          |  64 ++++-
 9 files changed, 565 insertions(+), 81 deletions(-)
```

## Open points

- **The series base.** QM04's tip, `0774928`, is not an ancestor of the local
  `quint-spec` (`7cfd453`), read on 2026-12-03 with no fetch. QM04 is open as pull
  request 61 and QM05 as pull request 65, stacked on it. The maintainer names the base
  at step 1.
- **The probe and the wildcard address.** The pick and the probe test loopback
  addresses; both bind failures on file show Apalache binding `0.0.0.0`. A socket on
  another interface, or an outbound connection given the port, would pass the probe
  and take the bind. That is an inference from two logs; nothing was run to show it,
  and why the port was taken either time is not known. Widening the probe, or a port
  from outside the OS's own range, would change QM03's ruling 6 and is not proposed.
  With this ticket each further occurrence is named on the FAILED line, so a
  hand-back that meets one can quote it and the count can be kept. Nobody is assigned.
- **A control through the recipe.** The smoke runs `server_up` and not its callers, and
  it reads where `run_verify` calls the check without running `run_verify`. A
  stand-in `just` first on `PATH`, which answers `just quint verify` with one of the
  logs above and passes every other command to the real `just`, would run the branch
  through `run_verify` and each of its four callers, and would show the four lines of
  the table under Context on the untouched script. With a listener held on the run's
  port past `wait_free`'s ten seconds it would also show the bind's line printed in
  place of `port <P> is still in use`, which here rests on the position of the call.
  It adds no hook to the runner. It was not built or run for this ticket, and a
  stand-in for the tool under test is its own thing to review. Offered to the
  maintainer at the Stop; not proposed.
- **The label of a run.** The canary, the pass and each witness are run under the
  instance's name, so the new line says `pachinko_walk: did not start` and the detail
  lines say which run it was. QM15 gives each pass shard a label of its own. Whether
  the canary and the witnesses should have one is not proposed here.
- **QM03's list of branches without a control.** QM03's ticket is `done` and keeps its
  text. Its first list of seven such branches gains this one in fact; the script's
  header and this ticket's hand-back say so, and no page lists the branches.
- **Checkpoint 1 boundary notes (`QM14-C01`, `QM14-B01`, `QM14-B02`).** Three
  observations from Checkpoint 1 stay open by design (ruling 4): (1) Quint removes its
  child `'exit'` listener at `process.on('exit')`, not upon printing `[violation]`
  before awaiting the Rust evaluator, so an unexpected server exit during post-result
  reporting can still emit Quint's exit line and trip `server_up`; (2) Quint prints
  multiline string values verbatim on the merged log, so a scratch model emitting a
  multiline string starting with one of the three prefixes could trip `server_up`
  (`quint/pachinko.qnt` uses only short single-line identifiers); and (3) Apalache
  inherits Quint's redirected stdout/stderr and `stopWithQuint` does not wait for the
  child, so in Decision 0021's narrow competing-listener race a late bind diagnostic
  could theoretically be written after `server_up` scans the log. Nobody is assigned.
