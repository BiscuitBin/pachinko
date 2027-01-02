---
id: T116
title: "Write-ahead log spike: comparison, report, and proposed decision"
status: todo
depends_on: [T113, T115]
parallel_with: []
branch: ticket/t116-write-ahead-log-comparison
estimated_size: M
---

# T116: Write-ahead log spike: comparison, report, and proposed decision

## Context

`T112` (bench and B), `T113` (A), `T114` (C), and `T115` (SlateDB with B and C) ran on unmerged
prototype branches; `T112` holds the full table of forms A, B, and C. This ticket merges
`T113`'s and `T115`'s prototype commits onto `prototype/write-ahead-log` (which then holds A,
B, C, both yardsticks, and SlateDB), reruns all checks on one commit and one machine, writes
the comparison report, and drafts proposed decision text. Follow
`.scratch/tickets/CONVENTIONS.md`.

### Ruled by the maintainer on 2027-01-02

Deliver measured evidence on one commit and one machine, a short report, and a proposed
decision text; no prototype code merges to `main`. Throughput comes first after correctness and
durability; waiting time above 200 ms alone does not rule a form out, and the maintainer sets
any waiting-time limit from real figures. The spike kept the whole board in memory; the report
must explain for each form how hard it is to move old records out later. The maintainer decides
from this report, and the real log is built clean afterwards.

**Leases when the service comes back from its log: "Full time again (Recommended)".** The option
read: "Every lease gets its full time from the moment the service is back. One rule, no new
setting, and no clock reading from before the outage decides anything. Price: a dead consumer's
pocket waits up to 5 minutes more, and longer if the service keeps restarting. The specification
says so." The team's reading: the specification changes in a ticket of its own, with the recovery
from the log, and not in `T112` to `T116`.

**A disk that hangs for longer than a lease while the service runs: "Decide after T116".** The
option read: "The log team first measures how each form behaves with a hanging disk."

## Goal and non-goals

**Goal:** Run the unified suite on one commit and machine, and write
`.scratch/research/write-ahead-log/README.md` (path proposed by the team).
**Non-goals:** No edits under `crates/`, `docs/`, `Justfile`, or `scripts/` on the ticket
branch; no Google runs; do not decide for the maintainer.

## What the report must contain (proposed by the team)

1. **Run metadata:** unified prototype commit SHA, merged `T113`/`T115` SHAs, machine specs
   (OS, CPU, RAM, disk, `rustc --version`), Docker image digest, `just` commands, and caveats.
2. **Side-by-side figures on one commit and one machine:**
   - Throughput (**requests/s and records/s first**) and wait (p50, p99 ms) for A, B, C, and
     grouped on-thread save across 0, 5, 50, and 150 ms delays, with **no log** in its own row
     and what stopped each figure named. Sweep loads and group limits once, then repeat the
     best point of each form and delay three times; show both single runs and medians/ranges.
   - **Short control runs (proposed by the team), repeated, in changing order** (A B C, then
     C B A, then B A C), the first four for A, B, and C. They stand beside the main load and never
     replace it:
     - **No refused publishes.** Form A logs a refused publish with its whole payload, and B logs
       nothing for it. In `T112` and `T113` A wrote about 1,866 bytes for each record and B 1,757,
       so where writing is the limit, up to about 6% of a lead of B comes from that choice alone.
     - **Answers sent from the board's thread in every form.** In A the board's thread sends each
       answer; in B the log's thread does.
     - **A set arrival rate**, the same rates for each form. In the main load a caller sends the
       next wave only after the last answer, so the waits follow the number of callers, and a
       stall hides behind callers that stop sending. Without this load no limit for waiting time
       can be named.
     - **Eight threads for the callers** and not four, at the best point of each form. If that
       gives at least 5% more, the callers were the limit, and the first figure ranks no form.
     - **One save at once**, for B at 0 ms with a real sync, at 50 and at 150 ms, with the largest
       groups. It has two uses. Beside the row that saves on the board's thread it shows what a
       thread of its own gives; four saves at once give more for another reason. And it is **the
       row for the real service, if the draft design stays as it is:** that design allows one save
       at a time, and what the board does meanwhile forms the next group. The main load allows four,
       so its figures do not hold for that design. A and C run the same row, since the order of
       the forms could change with it. Where the largest group is full, say that the limit of the
       bench set the figure.
   - Cold restart time (2 board sizes x 2 history lengths, median and range of 3 runs) plus
     snapshot cost across A, B, and C, and C's draft code and peak memory overhead.
   - Single-run summary on the final merged commit for the whole crash/leak suite (A, B, C),
     the long-stall trial from `T112` (full inbox for waiting renewals; free places, a
     deliverable record, and one lapse below parking for the two-pull case — taking the form's
     name, run once each for A, B, and C, and only then compared), handover, and SlateDB B/C
     checks (disk, Docker GCS, failure/reopen, old writer that finishes late, hanging save, clock,
     `prototype-wal-deps`).
   - **Crash, stop, and hanging disk, for each form (added):** how many requests one crash of the
     board can lose and what each of their callers hears; one ordinary stop with a save under
     way; one disk that hangs (`T114`, trial 4).
   - **Limits of the bench (added):** it runs its own small host and not Kameo, which the
     maintainer chose for the board actor. When its board dies, requests that still wait in the
     inbox are given up, while Kameo keeps them. So no trial shows that recovery from the log ends
     before the first waiting request runs.
   - **Leases after a restart, under the ruling (added; how it is done is proposed by the team):**
     the bench still ends a saved lease at its saved end, and that stays. So leases that it loses
     through an outage speak against no form. Say that the real service renews every active lease
     when it comes back, and what that costs each form, by reading and not by a new trial: what it
     writes (one entry for each time it comes back, or one for each lease), whether the first
     answer has to wait for that save, and what a second crash right after it leaves.
     **Say also what a failed save means under this rule.** In the bench B then drops its board
     and loads it again from the log, while A and C keep theirs. If that counts as coming back,
     each failed save gives every lease its full time again in B alone. A draft design for the real
     service, which nobody has chosen, lets every form come back from its log after a failed save.
     Then the forms do not differ here, and A and C give up keeping their board.
   - **Hanging disk and leases (added):** for each form, from the long-stall trial and the trial of
     a hanging disk: how many answers are held back, which leases are lost although their
     consumers called in time, what ends the stall, and how long it then takes until the service
     answers again.
3. **SlateDB scope and open speed question:** state what the spike proved about SlateDB
   (interface, failure, clock, dependencies), state plainly that **speed on Google Cloud stays
   open**, and name the trial that closes it (a timed run on Google).
4. **Moving old records out of memory later:** for each of A, B, and C, assess how hard it is
   to spill cold records, payloads, and shed queues (retained 12 hours by default,
   `docs/specs/pachinko.allium`) beyond RAM later, and note how never-dropped remembered ranks
   affect stored size and restart time (team analysis).
5. **What each result speaks for (fixed before figures exist):**

   | Observed pattern (uncapped by group limit or driver) | What it speaks for |
   | --- | --- |
   | A form fails the crash or leak test, and it cannot be mended in the spike | Speaks against that form, whatever its throughput |
   | The ranges overlap at a delay | Throughput does not separate the forms at that delay |
   | One form leads cleanly, stopped by board CPU or bytes written | Speaks for that form on throughput |
   | One form stands out badly on lost leases, restart time, failed saves, memory, or code | Speaks against that form, to be weighed against its throughput |
   | A form cannot start again after one saved request panicked (added) | Speaks against that form; the report says how such a request could be marked and skipped, and how its caller would learn of it |

6. **Proposed decision text and questions for the maintainer:** draft decision text inside the
   report (never written into `docs/decisions/` here), listing any changes needed to decisions
   `0019`, `0020`, `0025`, or `0026` and suggested clean build tickets.
   **List every page and decision to change before any code (added):** besides those four,
   decision `0003` (files behind a trait), `docs/reference/http-api.md` (unknown outcome, full
   inbox, readiness during recovery, a hanging save, shutdown), `docs/reference/configuration.md`,
   `docs/specs/pachinko.allium` (recovery, which it leaves to a recovery ticket that does not
   exist), and `README.md`. Name the ticket that makes each change.
   For each form, assess what keeps a later way out to a client from going round that gate
   (the one durability gate of the bench, `T112`).
   End with five explicit questions for the maintainer: **(1) which form**, **(2) which limit for
   waiting time**, **(3) which storage engine, and why** (added: a tested package, or a log of our
   own, each with its evidence; say which form was tried on which engine), **(4) what happens when
   the disk hangs for longer than a lease** (added: for instance, name it as a limit, or let a board
   that cannot save stop and come back from its log, which needs a time limit for a save), and
   **(5) what stays open**. For (3) start from
   `.scratch/research/storage-durability/options-and-gcp-costs.md`, which
   compares seven engines and finds two that fit, SlateDB and a log of our own. Say what has
   changed since: versions, the choice of Kameo, and the weak point of our own log format (`T112`,
   "Known limits").

### Added on 2027-01-02

A reading of the whole plan found steps that no ticket covered. The maintainer allowed adding them
to `T113` to `T116`. How each one is done is proposed by the team.

Item 2 gets the three added rows, item 5 one more line, and item 6 two more questions and a list of
every page and decision that has to change.

From `T111`'s report: item 6, on the one gate for answers.
The maintainer's answer on all four of its proposed changes: "All four (Recommended)".

## Files touched

- `ticket/t116-write-ahead-log-comparison`: `.scratch/research/write-ahead-log/README.md` and
  `.scratch/tickets/T116-write-ahead-log-comparison.md` (`status:` and hand-back notes).
- `prototype/write-ahead-log` (unmerged): merged `prototype/wal/` and `Justfile` adding
  `prototype-wal-all`. No new crates or Docker images fetched (reuses `T115`'s image digest).

## Steps

1. Pick up after `T113` and `T115` merge to `main` with both named prototype commits at hand
   (`CONVENTIONS.md` §11: `just initialize`, baseline `just check`). On
   `prototype/write-ahead-log` in a second worktree, merge `T113` and `T115`, add
   `just prototype-wal-all`, and run the full crash test, the long-stall trial (both cases,
   taking the form's name, once each for A, B, and C), the three added rows for each form, and
   SlateDB B/C checks **once**. Sweep
   loads and group limits once, then repeat the best point of each form and delay **three
   times**, run the control runs, and repeat restart/snapshot times **three times** (rerun after any merge fix).
2. Write `.scratch/research/write-ahead-log/README.md` in plain language (ISO 24495-1:2023),
   separating rulings, measured figures, team analysis, proposed decision text, and the five
   questions for the maintainer.
3. Run `just check` on both branches and one §14 review (same commit pair and both diffs).
   Record commit pair, outputs, and verdicts in hand-back notes, commit `status: done`, and ask
   before pushing.

## Acceptance criteria

- On one merged commit of `prototype/write-ahead-log` and one machine, the whole crash suite,
  long-stall trial (A, B, C), and SlateDB B/C checks ran once; loads/limits were swept once,
  the best point of each form and delay ran three times, the control runs of item 2 ran,
  and restart/snapshot times ran three times through `just prototype-wal-all`.
- `.scratch/research/write-ahead-log/README.md` covers all six required items without deciding.
- Only the two listed files change on the ticket branch, one §14 review ran on the commit pair,
  `just check` passes, and `git status --short` is empty.
