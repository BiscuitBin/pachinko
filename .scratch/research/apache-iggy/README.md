# Apache Iggy as prior art

Four reference reports on [Apache Iggy](https://github.com/apache/iggy), a persistent message
streaming platform written in Rust. They record what Iggy does and how that differs from
pachinko today. They recommend nothing and decide nothing: any conclusion for pachinko belongs
in a separate ticket.

Iggy is a partitioned, append-only log, not a queue of leased pockets, so its core model
differs from pachinko's. The survey of systems closer to that model is
[Prior art](../../../docs/explanation/prior-art.md).

## The reports

| Report | Covers |
| --- | --- |
| [Durability and recovery](durability-and-recovery.md) | Write-ahead logs, disk formats, what an acknowledged write survives, failed syncs, crash recovery, checkpoints, state kept across a restart, deterministic replay, tiered storage, upgrades |
| [Correctness and testing](correctness-and-testing.md) | The deterministic simulator, fault injection, invariants, model checkers, the clock seam, SDK conformance, chaos tests, CI gates, bugs those tools found |
| [Runtime, replication and scale](runtime-replication-and-scale.md) | One thread per core, `io_uring`, messages between threads, back-pressure, Viewstamped Replication, read consistency, shutdown, single-node mode |
| [Consumer model, API and operations](consumer-model-api-and-operations.md) | Consumer groups, fencing and liveness, offsets, publishing and retries, wire protocols, errors, long polling, security, configuration, metrics, benchmarks |

Each report opens with a summary and a table of terms, and closes with a comparison with
pachinko, the limits Iggy records itself, what the report does not establish, and the files most
worth opening.

## Where to start

| Question | Section |
| --- | --- |
| What does an acknowledged write survive? | [What an acknowledged write survives](durability-and-recovery.md#what-an-acknowledged-write-survives) |
| What happens when a sync fails? | [Handling write and sync failures](durability-and-recovery.md#handling-write-and-sync-failures) |
| How is a damaged end of log treated at boot? | [Torn tails](durability-and-recovery.md#startup-recovery-and-tail-verification) |
| Which ids, counters, sessions and leases outlive a restart? | [State restoration across restarts](durability-and-recovery.md#state-restoration-across-restarts) |
| How do time and randomness stay out of replay? | [Replay determinism](durability-and-recovery.md#replay-determinism-time-and-randomness) |
| How does production code run inside a simulator? | [Simulator architecture and seams](correctness-and-testing.md#deterministic-simulator-architecture-and-seams) |
| What is a stale consumer stopped from doing, and how? | [Exclusivity, liveness, and fencing](consumer-model-api-and-operations.md#exclusivity-liveness-and-fencing) |
| What does a client see under overload? | [Back-pressure](runtime-replication-and-scale.md#back-pressure-queue-bounds-and-overload-shedding) |
| How does a consumer wait for new messages? | [Deferred polling](consumer-model-api-and-operations.md#deferred-polling-and-waiting-for-messages) |

## How to read them

- **The pin.** Every Iggy citation is a path and line at commit
  `9dd8a454f0aea89c19c649f32d164528fdc0a8ff` (2026-12-29, server `0.10.1-edge.17`). To open one,
  put the path after
  `https://github.com/apache/iggy/blob/9dd8a454f0aea89c19c649f32d164528fdc0a8ff/` and turn
  `:88-131` into `#L88-L131`.
- **Other prefixes.** `server-0.10.0:` cites the latest release, commit `91e0206`. `pachinko:`
  cites this repository at `2ea0c5f`.
- **Status labels.** Master was far ahead of the release when this was read, so each mechanism is
  marked:

| Label | Meaning |
| --- | --- |
| `[released]` | In `server-0.10.0` and part of the server there |
| `[master]` | In the server at the pin, but absent from the release or materially different in it |
| `[unwired]` | Code exists at the pin, but no path from the server to it was found |
| `[test-only]` | Used only by tests, the simulator or tooling |
| `[documented]` | Stated in Iggy's docs or an RFC, with no implementing code found |

- **"Not found"** means the searches named in the report found nothing. It is not proof of
  absence.

## How they were made, and how far to trust them

Gemini Neon (`gemini-4-neon-xhigh`, through `agy`) researched and wrote the reports on
2026-12-29. Claude directed and reviewed the work, wrote this index, and made a few small wording
fixes and added three caveats at the end. Nothing from Iggy was built or run, so every statement
about its behaviour is a reading of source, documentation or commit history.

- A script confirmed that every citation points to an existing file and line. That does not show
  that the line supports the sentence.
- Four separate checkers, one for each report, then tried to refute the drafts. They tested about
  545 claims and raised 103 problems, including missing mechanisms. A second pass over the
  revisions raised 61 more, mostly in newly written summary sentences.
- Neon corrected the reports after each pass. The last corrections were read by the reviewer
  against the findings, but had no third independent check.
- The checkers covered the summaries, comparison tables and recorded limits in full, and roughly
  60 to 70 percent of the remaining claims. A `[released]` label often rests on finding the
  mechanism in the release, not on tracing it from the server's entry point.

Reopen the cited lines before building on a detail, and expect master to have moved.
