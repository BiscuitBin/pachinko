---
id: T109
title: "Research how single-owner in-memory systems handle failure and a full inbox"
status: todo
depends_on: []
parallel_with: []
branch: ticket/t109-owner-failure-and-full-inbox-research
estimated_size: M
---

# T109: Research how single-owner in-memory systems handle failure and a full inbox

## Context

`T110` spikes the in-memory board as one actor on a dedicated thread with a supervisor. The
real board actor is a later ticket after the board slices; the write-ahead log has a spike of
its own (no order is set between them). This research precedes `T110`. Repository facts hold
at `39e5d65`. Follow `.scratch/tickets/CONVENTIONS.md`.

## Decided by the maintainer (2027-01-02)

- Run this research before `T110`; `T110` waits for it, and findings can shape `T110` freely.
- Survey RabbitMQ, Redis, NATS JetStream, Kafka, and TigerBeetle; check first how each fits.
  Apache Iggy is already done.
- Decide full-inbox behaviour after this research; part of `T110` stays open until `T109` merges.
- Standing context: one board actor on its own thread with a supervisor; on failure, restart
  empty and make it visible (in-flight calls fail clearly, `/readyz` answers `503` until
  ready, error logged, repeated failures stop the service); no old command runs after restart.

Starting points, paths, and the options below are the team's proposal.

## Already answered on main (do not repeat)

- **Apache Iggy:** `.scratch/research/apache-iggy/runtime-replication-and-scale.md`
  ("Shutdown, panics, and supervision", "Back-pressure, queue bounds, and overload shedding"),
  `consumer-model-api-and-operations.md` ("Error model and size limits", "Reconnection,
  timeouts, and retries"), and `durability-and-recovery.md` ("State restoration across
  restarts") cover fail-stop on shard panic, `TransientNotAccepted` at shard admission (HTTP
  `503`), a separate per-session HTTP `429` write cap, and priority ticks. Cite, do not repeat.
- **Overflow and metadata:** `.scratch/research/prior-art.md` ("Capacity"),
  `.scratch/research/highest-rank/prior-art.md` ("Lessons for retaining highest ranks"), and
  `.scratch/research/pocket-and-pocket-queue/prior-art.md` ("What they gave up, and why").
- **Tokio actors:** `.scratch/research/tokio-actors-and-supervisors/README.md` ("5. Fit
  Assessment for `pachinko`", argues for plain Tokio and fail-stop) and
  `.scratch/research/tokio-actors/README.md` ("7. Fit with `pachinko`'s constraints", neutral).

## Questions and scope

Starting points: non-durable RabbitMQ queue, Redis, memory-storage NATS JetStream, Kafka's
request queue, and TigerBeetle. For each, first name **the owner**, **what fails as one
unit**, and **the queue in front of it**. Drop a system only if it answers none of these three
questions (in one sourced sentence):

1. **Owner failure:** restart the owner or stop the process? How many restarts are allowed,
   and in what time window?
2. **Caller view:** what do callers see during and after failure, and how do they learn state
   is gone?
3. **Full inbox:** wait, refuse at once, or slow the sender? Does one rule fit publish, pull,
   and ack or renew, or do commands differ?

## Decision at the end

Today `docs/specs/pachinko.allium` (`NeverRefusedForCapacity`) never refuses a publish for
capacity, and `docs/reference/http-api.md` ("Error codes", "Timeout and lost pull replies")
promises requests wait, no code means full, and `408` leaves the outcome unknown after
admission. Present options known before the research plus any others found:

1. **Wait:** keeps `http-api.md` unchanged; moves memory growth to waiting handlers, and
   overload still hits `408`.
2. **Turn away at once:** refuses clearly before admission (`503`/`429`); post-admission `408`
   stays open; changes `http-api.md` and clarifies `NeverRefusedForCapacity`.
3. **Wait briefly, then turn away:** absorbs short bursts before refusing; adds a wait-budget
   setting, changes `http-api.md`, and leaves post-admission `408` open.

This ticket may propose edits to any part of `T110` (or flag another ruling for review). Show
the full-inbox options and any proposed `T110` edits in one question to the maintainer; apply
only agreed edits to `.scratch/tickets/T110-board-actor-spike.md` in this pull request.

## Deliverable, steps, and done when

No code, benchmark, running surveyed systems, or edits under `crates/` or `docs/`. Write
`.scratch/research/state-owner-failure/README.md`: one page answering first, one
system-by-question table (with an Iggy row citing existing reports), and `What T110 should try
differently`. Primary sources only, whole-page URLs as code spans, date read, reader grades
(`one reader`, `second reader`, `source read`), and "not found" apart from "not verified".
**Files touched:** that report, `.scratch/tickets/T110-board-actor-spike.md`, and this ticket.

1. Pick up per `.scratch/tickets/CONVENTIONS.md` §11 (`just initialize`, baseline `just check`;
   pickup authorises public web reading for the five systems).
2. Name each owner, failure unit, and front queue; answer questions 1–3; write the report.
3. Ask the maintainer for the full-inbox rule and any `T110` edits; record dated rulings and
   update `.scratch/tickets/T110-board-actor-spike.md`.
4. Run one `CONVENTIONS.md` §14 review (`breakage` re-reads cited URLs for `second reader`),
   run `just check`, record notes, commit `status: done`, and ask before `just check-links-online`
   or pushing.

- [x] Every system has an answer or "not found" for each question.
- [ ] The maintainer's choice and the agreed changes are in `T110`.
- [ ] Only the three files changed, and `just check` passes.

## Hand-back notes

**Not done yet.** The research is finished, and two points wait for the maintainer. Until both are
ruled on, the status stays `todo` and `T110` keeps its `[OPEN]` mark.

| Waits for the maintainer | Where it stands |
| --- | --- |
| What a command does when the inbox is full, and the two extras | Report, "The options for the full inbox": rules A1 to A4, extras B1 and B2. Open |
| The edits to `T110` | Report, "What T110 should try differently". Proposed by the team, not chosen; `T110` is unchanged |

- **Outcome:** `.scratch/research/state-owner-failure/README.md`. Of the five systems, only RabbitMQ
  restarts a failed owner inside the process with its messages lost. At a full inbox, RabbitMQ
  and NATS treat commands differently; Redis, Kafka and TigerBeetle do not.
- **How it was checked:** two agents collected the claims. One reader checked every claim on code
  and another every claim on documentation, each at the cited place. None was dropped; many were
  narrowed. The late ack in RabbitMQ was traced by two readers, each on their own, and not run.
- **Left for the ticket of the real board:** a limit on connections or on bodies being read, a limit
  in bytes, a mark of the board's start, a test with a lease id from before the restart, and
  whether the lease read waits with the rest.

Where this ticket's text was not followed:

| Asked | Done | Decided by |
| --- | --- | --- |
| Ask the maintainer, then review (steps 3 and 4) | The report was reviewed first, so that the choice rests on checked text. The edits to `T110` get a check of their own once they are agreed | The team |
| `breakage` re-reads the cited URLs | It did, in round 1: all 24 opened. In round 2 another reader had this lens | The team |
| `just check-links-online` | Not run: a `network` recipe, and it needs the maintainer's leave | |

- **Review record:** two rounds of §14 on the report. Written by Antigravity CLI with Gemini 4
  Neon. Triage by a Claude Opus 5.6 session that neither wrote nor reviewed.
  - Round 1, `ai_tmp/review/T109-1/verdicts.md`: conformance by Codex CLI with gpt-6.2-sol, 9
    findings; breakage by Claude Code with Claude Opus 5.6, 12; a second Gemini 4 Neon as the second
    reader for RabbitMQ and NATS, 6. All valid, some narrowed. The high ones: the draft credited
    two options with a limit on memory that no option gives; a fourth rule was missing; NATS marks
    a fresh start as well; kept places and the order inside are two choices.
  - Round 2, `ai_tmp/review/T109-1-2/verdicts.md`: conformance by Codex CLI, 6 findings; breakage by
    Gemini 4 Neon, 4. Nine valid, one valid in part: trial 1 compares all rules only until the
    maintainer has chosen. Two were high: the wait ends with the request's own timeout, and no
    setting limits how long an accepted ack takes.
