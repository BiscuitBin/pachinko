---
title: "Testing"
kind: "reference"
audience: [contributor, maintainer, agent]
canonical_for: [testing_reference]
requires: []
---

# Testing

| Question | Where |
| --- | --- |
| Where tests go | [decision 0009](../decisions/0009-rust-quality-gate.md) |
| How to run and debug tests | `just --list` |
| What each gate proves | [Quality gates](quality-gates.md), [Justfile](../../Justfile) |
| Runner and lint settings | [.config/nextest.toml](../../.config/nextest.toml), [clippy.toml](../../clippy.toml), [rustqual.toml](../../rustqual.toml) |

## Tests from the specifications

`just plan-spec <module>` prints test obligations for one specification module, such as
`pachinko` or `pocket`, covering each rule, invariant, transition and
surface clause. They are a base suggestion list and no gate reads them
([Work with the specifications](../how-to/work-with-the-specs.md)).

The planner emits nothing for these, so write tests by hand:

- Refusal reasons and order (which refusal wins), and every `@guarantee`: list order,
  tick order, tick report.
- Deadlines: the three rules a tick drives.
- What a rule must leave unchanged.
- Black-box functions: `valid_rank`, `valid_record_name`, `new_lease_id`, `min`,
  `min_by`, `max`, `filter`, `is_last_number`.
- The states of a pocket in `pocket.allium`: it works its states out, so the planner sees
  no state change (the planner covers the board's `Pocket` and its six state changes in
  `pachinko.allium`).
- Boundary values and the order of two outcomes.
- Trace context, the wire ([HTTP API](http-api.md)) and the command line.

Name each test after the clause it proves rather than the function it calls. Break the
code to see a new test fail before trusting a passing run.

### Queue suite design and scenarios

> **Partly built:** the start of a board and its publish. The
> [specification](../specs/pachinko.allium) wins where they differ.

- Discards show in the order they were created. Positions show on no public surface, so the
  `testing` feature of `crates/libpachinko` lets a test read the positions of the pockets and
  the board's next number. Later slices add what their tests need.
- Hold the invariants with a property test: run random operations, refused ones included,
  against a model written from the `requires` clauses rather than the code. Check every
  invariant after every step, and fail if the walk misses a state or an outcome.
- Plain `cargo test` compiles away tests behind `testing`, so add one test that fails
  without the feature.

#### Start

- A config at its bounds (limits 1, TTLs 0) starts and reads no clock.
- A bad config is refused as `ConfigRefused`, naming every broken bound in declared
  order, from both the library and the command line.

#### Publish

- Refusals come in order: `RankOutOfRange`, `InvalidRecordName`, `EqualRank`. Each
  changes nothing.
- Ranks compare as signed 64-bit integers and survive JSON exactly: test the minimum,
  -1, 0, the maximum, and a value a float would round.
- Keys and payloads return byte for byte: Unicode is not normalised, and all 256 byte
  values survive. One record key in two pockets is two records.
- A publish onto a held record is judged by the newest rank instead of the held one,
  whether the record is unsettled, acked or nacked.
- Version 1 is held and version 2 waits. Version 3 arrives: 2 is shed at once, 1 stays,
  and 3 takes the position 2 was given.
- A stale or equal-rank publish does not revive a parked pocket. A pull or a tick does
  not revive one either.

#### Order

- A batch holds the oldest records first, up to the smaller of `limit` and
  `max_pull_batch`, or all when fewer are queued. The next pull continues.
- Limits of 0, -1 and the 64-bit minimum return an empty batch inside a lease, which
  extends the lease, and `NothingClaimed` without one.
- Pockets are claimed in the order they entered. A pocket whose lease lapsed keeps its
  place, whichever of two leases lapses first.
- A record keeps its position when superseded, however often, and when a lease end queues
  it unsettled. A publish does not move a queued or held pocket.
- The lease read, and the entries a lease end creates, list held records smallest
  position first.

#### Leases

- Refusals come in order: `LeaseNotActive` (never issued, ended or forgotten),
  `LeaseNotYours`, `RecordNotHeld` (unheld key, wrong or malformed pocket key),
  `MarkConflict`. Each leaves state, marks and expiry alone.
- A consumer claims the same pocket again. Its old lease id is refused, even when the
  key now has a newer rank.
- A repeated ack or nack extends the lease and changes nothing else. A nack keeps its
  first time.
- Two clients that send one consumer id share one lease, and a release by either ends it
  for both. An id never seen before holds no lease.
- A pull or a renew does not reset the count of consecutive lapses.
- With an expiry limit of 1, the first lapse parks the pocket even when every record was
  marked. Dead letters are still made, and a waiting version is still queued.

#### Lease ids

- Ids are UUIDv7, stamped with the lease's grant time, and only rise, including when the
  clock is set back or when no higher id exists at that time. A stepped id does not move
  the queue's time.
- A source that returns a repeated, lower or non-v7 id, a time past 48 bits, or nothing
  makes the claim fail and changes nothing.

#### Time

- A lease lapses, and a shed entry decays, at `expires_at` exactly, never earlier. A
  dead letter's time runs from the lease's end instead of the nack.
- With zero TTLs, a lease lapses on a tick at its grant time, and entries decay in the
  tick that made them. A release at the grant time succeeds.
- Pull, ack, nack, renew and release after `expires_at` each succeed before the tick is
  processed. After the tick, the lease has ended. Test both orders.
- When the clock is set back, stamps, renewals and due times use the queue's latest
  time, and an idle tick does not move it back.
- A refusal, or a rule that reads no clock, leaves the latest time alone. A publish that
  sheds a version moves it on; one that only waits behind a held version does not.

#### Ticks

- Leases lapse by `expires_at`, then in grant order, even when renewed in the opposite
  order. The report lists them in that order.
- Decays follow all lapses: discards, then dead letters, each by `expires_at`, then
  creation order. The report gives two counts only.

#### Wire

- On `PUT /records/` paths, an encoded slash, a bad percent escape, invalid UTF-8 and an
  empty name are refused, while `%252F` is a valid literal. Use a raw socket because
  clients rewrite paths.
- An ack or nack without `pocket_key` is a bad request. A malformed one is judged after
  the lease checks.
- One bad rank or record name refuses the whole batch. An equal rank refuses only its
  row.
- Trace context stays with its version through supersede, deferral, lease end and parking,
  and in both kinds of shed entry. A new version without one inherits none.

## Mutation testing

`just mutants` runs cargo-mutants; see
[decision 0017](../decisions/0017-mutation-bench-and-fuzz.md) for mutation and benchmark
policy.

| Outcome | Meaning | Action |
| --- | --- | --- |
| `caught` | A test failed | None |
| `missed` | Every test still passed | Add the assertion or explain it ([decision 0017](../decisions/0017-mutation-bench-and-fuzz.md)) |
| `unviable` | The mutant did not compile | None |
| `timeout` | A test ran too long | Read the log |

## Snapshots

A snapshot shows a reviewer a value and flags a change. It never proves a clause, so
each clause keeps its own asserting test.

Write snapshots as `.snap` files rather than inline, prefix test names with `snapshot_`,
and use fixed inputs. No test takes a snapshot today, and `insta` is not a dependency.
