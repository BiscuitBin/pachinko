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

- [ ] Every system has an answer or "not found" for each question.
- [ ] The maintainer's choice and the agreed changes are in `T110`.
- [ ] Only the three files changed, and `just check` passes.
