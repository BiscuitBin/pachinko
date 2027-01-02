---
id: T111
title: "Write-ahead log prior art: hiding unsaved changes, save failure, backpressure, and restart"
status: done
depends_on: []
parallel_with: []
branch: ticket/t111-write-ahead-log-prior-art
estimated_size: M
---

# T111: Write-ahead log prior art: hiding unsaved changes, save failure, backpressure, and restart

## Context

`docs/specs/pachinko.allium` (`Excludes`, text before `StartDeployment`) leaves storage and
recovery to implementation. A future write-ahead log is meant to keep leases and board state
across restarts. Decisions `0019`, `0020`, `0025`, and `0026` add one owner task without a
mutex, one-step lease ends, rising UUIDv7 lease IDs across restarts, and saved `board.latest`.
`.scratch/research/storage-durability/options-and-gcp-costs.md` compared storage engines and
Google Cloud costs. Baseline facts below were checked at `39e5d65`; `origin/main` (`a5600a0`)
also holds `.scratch/tickets/T108-board-slice-1.md`,
`.scratch/tickets/T109-owner-failure-and-full-inbox-research.md`, and
`.scratch/tickets/T110-board-actor-spike.md`. Follow `.scratch/tickets/CONVENTIONS.md`.

### Ruled by the maintainer on 2027-01-02

- **Two rules:** a client gets a reply only after its change is in the log; no client sees
  another request's change before that change is in the log.
- **Unsaved work:** a request may use an unsaved change if no client sees it before the save.
  Service logs and metrics may run ahead of the log.
- **Separate log writer:** log writes do not run on the board's thread.
- **Priority and recovery:** throughput comes first after correctness and durability. Recovery
  brings back remembered ranks, even for keys whose records have left their pockets.
- **Order, systems, and decision:** this research runs first, before `T112`–`T116`. Approved
  findings may update `T112`–`T116`. Cover seven systems: **Taquba**, **etcd**, **Redis**,
  **Kafka's coordinators**, **NATS JetStream**, **Apache Iggy**, and **RabbitMQ**. The
  maintainer decides after `T116`.

### The three forms under study (proposed by the team)

| Form | What one save holds | Order |
| --- | --- | --- |
| **A, log first** | The request and its outside inputs (time, IDs, ticks, settings) | Save, change the board, reply |
| **B, board first** | The whole outcome of the change | Change the board, save, reply (every answer waits) |
| **C, plan first** | The whole outcome, as in B | Plan without changing the board, save, apply, reply |

`T112` holds the full table of A, B, and C.

## Goal and non-goals

**Goal:** Write a primary-source report at `.scratch/research/write-ahead-log/prior-art.md`
(path proposed by the team) answering five questions across the seven systems, and apply any
maintainer-approved updates to `T112`–`T116`.
**Non-goals:** No product or prototype code; no edits under `crates/` or `docs/`; no decision
record; no option treated as decided; do not install, build, or run any surveyed system.

## Systems and target releases (releases proposed by the team)

Use these proposed pins. Nothing blocks `T111`; if `T109`'s report has merged, reuse matching
findings and name any version difference.

| System | Release | Commit | Commit date |
| --- | --- | --- | --- |
| RabbitMQ | `4.4.2` | `9ece0b3d054e805f36f769de1b0412b94cdc7244` | 2026-12-07 |
| Redis | `8.12.2` | `048c952b2e2625af56ed152431a18556804a322d` | 2026-12-08 |
| NATS server | `2.15.4` | `0045630c9d65e23d6173642b071d4c5d78d0de87` | 2026-12-15 |
| Kafka | `4.4.0` | `1156b2752aaa28eafc0b4c4d387e63356793268d` | 2026-10-06 |
| Taquba | checkout declaring `0.17.0` (on SlateDB `0.19.0`, `v0.19.0`, `53c649b`) | `3e81bbb` | 2026-12-31 |
| Apache Iggy | Existing reports' versions (`server-0.10.0` `91e02063`, pin `9dd8a454`) | As in `.scratch/research/apache-iggy/` | — |
| etcd | Newest stable release at pickup | Named by author at pickup | — |

## Five questions the research must answer

For each of the seven systems, answer from primary sources:

1. **Hiding unsaved changes:** How does it keep an unsaved change out of answers, refusals,
   reads, and timer actions (such as lease expiry)?
2. **Save failure and stalls:** What happens to memory, waiting callers, and the writer when a
   save fails, is unclear, or hangs?
3. **Log falling behind:** What happens when the queue before the log writer fills? Does the
   owner wait, reject, drop, or stall timers?
4. **Restart:** What comes back after a restart, what drives restart time, and how do rising
   time (`latest`) and non-repeating IDs come back?
5. **Placement form:** Which of A, B, or C (or hybrid) the system uses, from primary sources.

**Scope for Apache Iggy:** start from all three existing reports —
`.scratch/research/apache-iggy/durability-and-recovery.md`,
`.scratch/research/apache-iggy/runtime-replication-and-scale.md`, and
`.scratch/research/apache-iggy/consumer-model-api-and-operations.md`. Do not repeat what they
cover: cite it, and read the source for the rest. The maintainer asked to cover Iggy again, so
it gets an answer to all five questions, like the other six systems (above all: how refusals,
reads, and timers behave while a write waits to be saved, and backpressure when the log writer
falls behind).

## Evidence rules (proposed by the team)

Match `.scratch/research/prior-art.md` and `.scratch/tickets/T100-highest-rank-retention-research.md`:
cite primary sources only (release or commit, whole-page URL or source file and line, date
read, and grade: `one reader`, `second reader`, `source read`). Write `"not found"` or
`"not verified"` when applicable. Separate source facts from conclusions. Merging this ticket
authorises public web reading of primary docs and upstream repositories for the seven systems.
Ask before running `just check-links-online` (a `network` recipe).

## Files touched

- `.scratch/research/write-ahead-log/prior-art.md` (new report, path proposed by the team)
- `.scratch/tickets/T111-write-ahead-log-prior-art.md` (`status:` and hand-back notes)
- `.scratch/tickets/T112-write-ahead-log-bench-and-board-first.md`,
  `.scratch/tickets/T113-write-ahead-log-log-first.md`,
  `.scratch/tickets/T114-write-ahead-log-plan-first.md`,
  `.scratch/tickets/T115-write-ahead-log-slatedb.md`, and
  `.scratch/tickets/T116-write-ahead-log-comparison.md` (only changes approved by the maintainer)

## Steps

1. Pick up per `CONVENTIONS.md` §11 (`just initialize`, baseline `just check` quoted).
2. Read primary sources for the seven systems across all five questions, starting from the
   three Iggy reports, the storage report, and `T109`'s report if merged.
3. Write `.scratch/research/write-ahead-log/prior-art.md` in plain language (ISO 24495-1:2023)
   with one table covering all seven systems and all five questions, plus a list of proposed
   changes to `T112`–`T116`.
4. Run one `CONVENTIONS.md` §14 review checkpoint (`conformance` and `breakage`, with
   `breakage` re-reading cited sources to grade upheld claims `second reader`).
5. Stop for the maintainer's approval on the proposed changes to `T112`–`T116`, apply only the
   approved edits, rerun `just check`, record verification and verdicts in hand-back notes,
   commit `status: done`, and ask before pushing.

## Acceptance criteria

- `.scratch/research/write-ahead-log/prior-art.md` answers all five questions for all seven
  systems in one summary table plus per-system notes, with no option treated as decided.
- Apache Iggy builds on all three existing reports without repeating them.
- Every external claim gives version or commit, primary URL or file and line, date read, and
  reader grade, or states `"not found"` or `"not verified"`.
- One `CONVENTIONS.md` §14 review ran before the maintainer's stop; only maintainer-approved
  edits touch `T112`–`T116`.
- `just check` passes (and `just check-links-online` if authorised), `git diff --name-only
  origin/main...HEAD` stays inside `Files touched`, and `git status --short` is empty.

## Hand-back notes

**Done on 2027-01-02.** The maintainer answered both open points by dialog, after this ticket's pull
request was opened. These lines and the changes to the other tickets are on the branch of `T112`.

| Point | The maintainer's answer | Where it went |
| --- | --- | --- |
| Four changes to `T112`, `T113`, `T114` and `T116` | "All four (Recommended)" | Into those four tickets, in the words of the report |
| What becomes of leases when the service comes back after an outage | "Full time again (Recommended)": every lease gets its full time from the moment the service is back | `T116`. The team's reading: the specification changes in a ticket of its own, and the spike stays as it is |

- **Outcome:** `.scratch/research/write-ahead-log/prior-art.md`. Prior art does not choose between A, B
  and C. RabbitMQ's quorum queues are closest to A, and Redis and Taquba are closest to B. None of
  the seven is a C. Each of the seven had an answer that left before its save, in some mode or
  release. In the paths of RabbitMQ's quorum queues that were checked, none was found.
- **How it was checked:** two agents collected the claims. One reader checked the 84 claims on code
  at the cited place (15 upheld, 69 narrowed, none dropped). Another checked the claims from
  documentation. Nothing was installed, built or run.
- **etcd:** the newest stable release at pickup was `v3.7.5`, with Raft `v3.7.0`.

Where this ticket's text was not followed:

| Asked | Done | Decided by |
| --- | --- | --- |
| Start from `main` after the merge (§11) | Started at `a12026b` while its pull request was open, which merged during the work. `main` was merged in at `905fa92` | The maintainer asked to start at once |
| `just initialize` at pickup | Not run: a `network` recipe, and the worktree was already set up | The team |
| `just check-links-online` | Not run: a `network` recipe, and it needs the maintainer's leave | The team |
| One review checkpoint | Two rounds, because round 1 found two high points. Round 2 read only the changed passages | The team |

- **Verification:**

| Command | Commit | Exit | Result |
| --- | --- | --- | --- |
| `just check` (baseline) | `a12026b` | 0 | "All checks passed and the worktree is unchanged." |
| `just check` | `ea156c7` | 0 | "All checks passed and the worktree is unchanged." Later commits change only wording in the report and these notes |
| `git diff --name-only origin/main...HEAD` | `ea156c7` | 0 | The report and this ticket |

- **Review record:** two rounds of §14 on the report. Written by Antigravity CLI with Gemini 4
  Neon. Triage by a Claude Opus 5.6 session that did not review, and that wrote a few passages.
  - Round 1, `ai_tmp/review/T111-1/verdicts.md`: conformance by Codex CLI with gpt-6.2-sol, 9
    findings; breakage by Claude Code with Claude Opus 5.6, 8. All valid. The high ones: the draft
    said that etcd saved first and still answered early, which its own issue denies; and that an
    outage alone ends every lease.
  - Round 2, `ai_tmp/review/T111-1-2/verdicts.md`, on commit `4f308fa`: conformance by Codex CLI, 7
    findings; breakage by Gemini 4 Neon, 8. All valid. The high one: the lease question still left
    out a clock that comes back behind the saved time.
  - The corrections after round 2 were compared with the findings and not reviewed again.
