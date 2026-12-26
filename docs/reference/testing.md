---
title: "Testing"
kind: "reference"
audience: [contributor, maintainer, agent]
canonical_for: [testing_reference]
requires: []
---

# Testing

## Framework

cargo-nextest runs the tests; `just test` is `cargo nextest run --locked`. A binary crate
has no doctests, so nothing else runs.
`.config/nextest.toml` names the minimum nextest version it needs (the pin itself is in
`pyproject.toml` and `pixi.lock`) and holds the profiles: the default one
stops at the first failure, and a `ci` profile, which runs everything and writes a JUnit
report, is there for a job that wants one; no recipe selects it today. The development
dependencies are proptest, which drives the queue's invariant walk, Tokio's `test-util`,
which pauses the clock, and Tower's `util`, which calls the router without a socket.

## Layout

Every test is a unit test in the crate, beside the module it tests and with access to its
private items.

| Where | What |
| --- | --- |
| `src/main.rs`, `mod tests` | The flags: their defaults, what clap refuses, and a start that breaks the config's bounds. |
| `src/http/tests.rs` | The wire: requests through the router, and the status, body and code of each reply. |
| `src/queue/config.rs`, `src/queue/record.rs`, `src/queue/refusal.rs`, each `mod tests` | The config's bounds, the record name's rules and the refusals' messages. |
| `src/queue/tests/publishing.rs` | Publishing, superseding, and what a lease's end does with each held version. |
| `src/queue/tests/leases.rs` | Pulling, marking, renewing, releasing, the lease read and the lease refusals. |
| `src/queue/tests/timekeeping.rs` | Lapse, parking, decay, the tick's order and report, and the clock. |
| `src/queue/tests/walk.rs` | The property test: random messages over a random config. |
| `src/queue/tests/checked.rs`, `src/queue/tests/invariants.rs` | No test of their own: the queue the four modules above drive, and the invariants it checks. |

This departs from the games' rule that tests are never colocated with the code: in Rust a
unit test can reach a private item only from inside its crate, and
[Decision 0009](../decisions/0009-rust-quality-gate.md) records the deviation. There is
no `tests/` directory, because a binary crate has no public API for one to call.

## Conventions

**Derive a test from the clause it proves, and name it after the clause.** A test named
`lease_expiry_keeps_pocket_at_front` says which rule broke when it fails; a
test named after the function it calls does not.

**Move time by pausing it, never by waiting.** The queue reads Tokio's clock, so a test
under `#[tokio::test(start_paused = true)]` moves it with `tokio::time::advance` and gets
exactly the instant it chose.

**Restriction lints relax inside tests only.** `clippy.toml` allows `unwrap`, `expect`,
`panic`, indexing, `dbg!` and printing inside `#[cfg(test)]` code, and nowhere else, so a
test can fail loudly while the service cannot.

## Tests from the specifications

A specification's clauses are what the tests prove.
`just plan-spec <module>` prints, as JSON, the test obligations the Allium checker
derives from one module under `docs/specs/`: what each rule, invariant, transition and
surface clause would have a test for. It plans that one file and reads no import. The
list is a suggestion for a ticket's test list, not a gate: nothing asserts on it and it
sits outside `just check`. [Work with the specifications](../how-to/work-with-the-specs.md)
covers the workflow. The design itself, rather than the code, is checked by the Quint
model through `just verify-quint` (and in CI, `just verify-quint-part` across `quint-part`
and `just verify-quint-join` in `quint`), which `just check` does
not run; [decision 0022](../decisions/0022-quint-model-of-the-queue.md) says what a green
run proves and what it does not.

The tests of `docs/specs/pachinko.allium` are named after the rule or guarantee each
proves, so the specification's `LeaseExpiryKeepsPocketAtFront` is found by searching for
`lease_expiry_keeps_pocket_at_front`.

- **The queue that checks itself.** The queue tests drive `Checked`, a wrapper over the
  real `Queue`. (The one that races a batch publish against pulls drives the bare queue
  from two threads.) After each message it checks the invariants and that `latest` has not
  gone back. After a refusal, or a pull that finds nothing, it checks that the whole
  state is unchanged; after a claim, that the lease id is a version 7 UUID above the
  last; and after a tick, that nothing due is left.
- **The invariants.** `invariants.rs` asserts by name each invariant the state could
  break. Its header lists those the types make impossible to break, and why.
- **The walk.** `invariants_hold_after_every_message` sends up to 119 random messages,
  refused ones included, to a queue with a random config, over three pockets, three
  record keys and three consumers. It also counts where every accepted version has gone:
  consumed, decayed, or still queued, held, deferred or shed. That holds
  `EveryDropIsVisible` and `NothingLostWhileHeld`. proptest draws new cases on each run
  and prints the shrunk sequence of a failure. A failing run also writes its seed under
  `proptest-regressions/`, outside `just check`'s promise that the worktree is
  unchanged; commit the file with the fix, so that the case runs again.

These rules hold for every module the specifications add.

- **The oracle comes from the specification.** Where a test needs to know whether an
  operation should be accepted, the answer is written in the test from the
  rule's `requires` clauses, never taken from the implementation.
- **Invariants are held by property.** A script of arbitrary operations,
  refused ones included, runs against the module, and each invariant holds under its own
  name after every step.
- **What the specification leaves open is pinned as the implementation's choice.** Where
  a specification leaves an order or a tie-break to the implementation, the module
  documents its rule, and a test that pins what that rule gives is a test of the rule. A
  change to the pinned value is a change to the rule and is read as one. Two orders
  that were pinned this way are now the specification's: on 2026-11-24 the maintainer
  ruled that one lease end takes its held records smallest position first, and that
  the lease read lists them so, and `docs/specs/pachinko.allium` states both as the
  `Consuming` guarantee `HeldRecordsOldestFirst`, which
  `held_records_oldest_first_when_a_lease_ends` and
  `hold_record_shows_it_in_the_lease_read_until_the_lease_ends` pin; and on 2026-12-08 in
  [decision 0026](../decisions/0026-clock-model.md) the maintainer ruled a tick's order
  as `Timekeeping`'s guarantee `TickAppliesInOrder`, which
  `tick_applies_in_order_earliest_expiry_first_and_then_in_grant_order` pins:
  lapses first, by `expires_at` then grant order, then superseded records and then dead
  letters, each by `expires_at` then creation order.
- **A test that passed when first run is shown to bite.** The code is broken on purpose
  and the named test is seen to fail; the ticket that built the module lists the breaks.
- **A path no input reaches is called directly.** A conversion that only a refusal
  further down could reach is tested by calling it with every variant.
- **What no test can see is said.** A call to a function, rather than through a
  boundary, leaves no trace a test can observe; a clause about such a call is read from
  the code, and the ticket says so.
- **A test file is split before the metrics gate's limit.** `rustqual.toml` holds test
  code to a thousand lines per file and a hundred per function; a module whose tests
  would pass that divides them between files by what each proves.

## Scenario catalog

The 115 scenarios of the specification, by the ids the
[Python double](../../double/README.md)'s suite tags its tests with: each id has at least
one test there under a `# scenario:` comment, and that suite fails when one has none. The
double is run by `just python-double` and is no gate. The Rust tests carry no scenario
tags; they are named by rule, as above. S104 to S106 turn on a lease-id source that can be
scripted, which the double has; the service's ids come from the `uuid` crate, and
`Checked` tests each one it grants.

Tags: `core`, the scenario a reader would expect; `edge`, a
boundary the rules decide; `wire`, one that shows on the HTTP API too;
`decision:NNNN`, a scenario decision NNNN settled. The ids S009 and S010 named a
publisher's join and a consumer's; both scenarios
went with joining (decision 0027), and the two ids are not reused.

| Id | Description | Tags |
| --- | --- | --- |
| S001 | Default `lease_ttl` and `max_pull_batch` apply | core |
| S002 | Default parking threshold and decay TTLs apply | core |
| S003 | `max_consecutive_expiries = 0` is refused with `ConfigRefused` naming `ExpiryLimitPositive`; `1` is admitted | edge, decision:0025 |
| S004 | `max_pull_batch = 0` is refused with `ConfigRefused` naming `PullBatchPositive`; `1` is admitted | edge, decision:0025 |
| S005 | Negative TTLs are refused with `ConfigRefused` naming each broken invariant | edge, decision:0025 |
| S006 | A zero `lease_ttl` lapses at the instant of grant | edge |
| S007 | Zero superseded and dead-letter TTLs decay at once, the dead letter at its lease's end | edge |
| S008 | `max_pull_batch = 1` caps every pull at one record | edge |
| S011 | Publish into a new pocket creates a queued pocket and record starting from `StartDeployment`'s `next_position` 0 | core |
| S012 | Publish of a new key appends to an existing pocket | core |
| S013 | The same record key in two pockets is two records | edge |
| S014 | Supersede replaces rank and payload in place | core |
| S015 | Repeated supersede keeps the first slot and sheds every loser | edge |
| S016 | A stale publish is shed, not applied and not an error | core |
| S017 | An equal-rank publish is refused as `EqualRank` | edge |
| S018 | Negative and zero ranks order like integers | edge |
| S019 | Large ranks keep full precision across supersede and stale | wire |
| S020 | Valid multi-segment Unicode keys and all 256 payload bytes round-trip unchanged without normalisation | wire, decision:0030 |
| S021 | Publishing into a leased pocket neither requeues it nor escapes the lease, and sheds no held version | core |
| S022 | Publishing into a queued pocket does not move it in the pocket order | edge |
| S023 | A publish revives an idle pocket at the back | core |
| S024 | A supersede revives a parked pocket | edge |
| S025 | An equal-rank publish is refused as `EqualRank` and does not revive a parked pocket | edge |
| S026 | Only a publish revives a parked pocket | edge |
| S027 | A pull claims the front pocket under a UUIDv7 lease id stamped at the claim's held time, records `last_lease_id` and holds the batch | core |
| S028 | A positive limit returns at most that many, oldest first, under a 36-character hyphenated lower-case UUIDv7 lease id on the wire, and later pulls continue | core, wire |
| S029 | A limit above `max_pull_batch` is capped | edge |
| S030 | A limit above the queued count returns every queued record | edge |
| S031 | A pull with limit 0 and no lease answers NothingClaimed and leaves the pocket queued | edge, wire, decision:0025 |
| S032 | A pull with a negative limit (-1 or i64::MIN) and no lease answers NothingClaimed | edge, decision:0025 |
| S033 | A pull with a positive limit, no active lease and no queued pocket returns `NoPocketAvailable`, not an error | core, wire |
| S034 | Idle, parked and leased pockets are never claimed | edge |
| S035 | A consumer with a lease never gets `NoPocketAvailable` or another pocket | edge |
| S036 | A pull under a lease extends the lease | core |
| S037 | A held record is not handed out again under the same lease | core |
| S038 | Pockets are claimed in the order they entered | core |
| S039 | A second consumer never receives records from a leased pocket | core |
| S040 | An ack marks a held record and removes nothing | core, wire |
| S041 | An ack extends the lease | core |
| S042 | Refused acks change nothing, not even the lease's expiry; a repeat ack is not a refusal | edge |
| S043 | A supersede while the key is held is deferred behind the held version | edge |
| S044 | A version deferred behind an acked version is queued at its arrival position | edge, decision:0020 |
| S045 | Two supersedes while held: only the deferred version is shed, and the held version never is | edge, decision:0020 |
| S046 | A stale check while held compares with the latest rank, not the held one | edge |
| S047 | A nack marks the held version without redelivery, and dead-letters it when the lease ends | core, wire |
| S048 | A version deferred behind a nacked version is queued at its arrival position by the lapse | edge, decision:0020 |
| S049 | Refused nacks change nothing and create no dead letter | edge |
| S050 | A renew extends the lease to now plus `lease_ttl` | core, wire |
| S051 | Renewals do not stack | edge |
| S052 | A renew of an ended lease is refused as `LeaseNotActive` and moves nothing | edge |
| S053 | A release requeues the pocket at the back and its unsettled records in place, and consumes the acked ones | core, wire |
| S054 | A release with only an acked record and its deferred version requeues the pocket rather than idling it | edge |
| S055 | A release idles an empty pocket, which then has no position | core |
| S056 | A release resets the consecutive-expiry count | edge |
| S057 | A second release is refused as `LeaseNotActive`; a release at the grant instant is legal | edge |
| S058 | A released lease never lapses afterwards | edge |
| S059 | A lease lapses exactly at `expires_at` | core |
| S060 | A lapse keeps the pocket at the front and requeues its records | core |
| S061 | A lapse with no records idles the pocket | edge |
| S062 | Three consecutive lapses park the pocket, and a publish revives it | edge |
| S063 | At the threshold an empty pocket parks rather than idling; below it, acks or nacks reset the count and the lapse idles it | edge |
| S064 | A nack resets the expiry count; a pull or a renew does not | edge, wire |
| S065 | A lapse fires once per lease | edge |
| S066 | A renew or release after `expires_at` but before the lapse is processed succeeds (branch A) | decision:0019 |
| S067 | An ack or pull after `expires_at` but before the lapse is processed succeeds (branch A) | decision:0019 |
| S068 | A consumer that re-claims the same pocket cannot use its old lease (`LeaseNotActive`) | edge, wire |
| S069 | After a lapse, the old lease is refused as `LeaseNotActive` even when the key has a newer rank | edge |
| S070 | A consumer cannot act on another consumer's lease (`LeaseNotYours`, checked before `RecordNotHeld`, and `LeaseNotActive` once ended) | edge |
| S071 | A key acked, then published again within the same lease, waits behind the held version until the lease ends | edge, decision:0020 |
| S072 | A key nacked, then published again within the same lease, waits until the lease ends; the dead letter appears then | edge, decision:0020 |
| S073 | Superseded entries decay at `shed_at` plus `superseded_ttl` | core |
| S074 | Dead letters decay at the lease's end plus `dead_letter_ttl` | core |
| S075 | Queued and leased pockets, and records, form one strict, deterministic order | edge |
| S076 | The consumer view exposes only the active lease, its `lease_id` and its held versions, each with its mark | core |
| S077 | An ack resets the consecutive-expiry count | edge, wire |
| S078 | Scenario A: an acked version is consumed at the lease's end, by release or lapse, and the version deferred behind it is queued at its arrival position | core, decision:0020 |
| S079 | Scenario B: a nacked version is dead-lettered at the lease's end, by release or lapse, and the deferred version is queued at its arrival position | core, decision:0020 |
| S080 | Scenario C: v3 is shed when v5 arrives; v1, nacked, is dead-lettered at the end; v5 takes v3's arrival position | edge, decision:0020 |
| S081 | Scenario D: an unsettled held version is superseded at the lease's end, by release or lapse, and the newer version takes its position | core, decision:0020 |
| S082 | A publish onto a held record is judged alike whether it is unsettled, acked or nacked: higher defers, a second higher sheds the deferred version, equal is refused as `EqualRank`, lower is stale | edge, decision:0020 |
| S083 | Publishing again at the held rank is refused as `EqualRank` while nothing is deferred and stale once a newer version is | edge |
| S084 | A repeat ack or nack answers the new `expires_at` like a first mark, extends the lease and changes nothing else | edge, decision:0020 |
| S085 | A changed mark is refused as `MarkConflict` (carrying no standing mark) and changes nothing, not even the lease's expiry, and leaves the latest time alone | edge, wire, decision:0020 |
| S086 | A repeat nack keeps the first nack's time | edge |
| S087 | A pocket whose records were all acked or nacked idles on release and on lapse | edge |
| S088 | A pocket whose records were all acked, one with a deferred version, is queued on release and on lapse | edge |
| S089 | At an expiry limit of 1, a pocket of nacks parks with no records, and its dead letters are created | edge |
| S090 | The lease read carries `lease_id` and shows every held record with its mark, smallest position first | core |
| S091 | The entries one lease end creates come out smallest held position first | edge |
| S092 | A stale publish into a parked pocket leaves it parked with its count, and records the arrival as stale | edge |
| S093 | At an expiry limit of 1, a pocket whose held version was acked or nacked with a newer version deferred behind it parks with that version queued at its arrival position | edge |
| S094 | A pull by a consumer id never seen before claims a pocket | core, wire, decision:0027 |
| S095 | Two callers that send one consumer id share one lease: a pull by either extends it and is handed its batch under it, either can ack, and a release by one ends it for both | edge, wire, decision:0027 |
| S096 | The lease read by a consumer id never seen before answers no lease | edge, wire, decision:0027 |
| S097 | An ack, nack, renew or release by a consumer id never seen before is answered by the lease refusals: not active for a lease that is not active, not yours for another id's active lease | edge, wire, decision:0027 |
| S098 | An equal-rank publish leaves the latest time alone | edge, decision:0026 |
| S099 | Only supersede and drop-stale publish advance the latest time | edge, decision:0026 |
| S100 | Every remaining lease action and claim id refusal leaves the latest time alone | edge, decision:0026 |
| S101 | A tick with nothing due advances latest and holds every clock rule against a backward clock reading | core, decision:0026 |
| S102 | A tick judges due lapses and decays at latest, not a backward clock reading, and zero TTLs drain in the lapse's tick | edge, decision:0026 |
| S103 | Equal-expiry lapses run in grant order and a tick reports lapsed leases and decay counts | core, decision:0026 |
| S104 | Lease ids strictly rise, a set-back clock hands the source the held time, and a counter rollover steps the id's timestamp without moving the queue's time | edge, decision:0025 |
| S105 | A claim reads the clock once, and a non-rising lease id (zero, active repeat, lower id, or forgotten lease id) fails without changing state or held time | edge, decision:0025 |
| S106 | A claim fails on a non-UUIDv7 id (wrong version or variant), a timestamp at or past `2^48` ms, or an exhausted source without changing state or held time | edge, decision:0025 |
| S107 | Every lease has a unique id at or below the last granted (`UniqueLeaseId`, `LeaseIdsBelowLast`) | core, decision:0025 |
| S108 | A publish into a parked pocket with no records revives it | edge |
| S109 | Publishing a key an idle pocket once held and lost answers `NewKey` and revives it at the back | edge |
| S110 | A pull with a limit below 1 and no lease answers NothingClaimed with no pocket queued | edge, decision:0025 |
| S111 | A pull with limit 0, -1 or i64::MIN inside a held lease extends the lease with an empty batch | edge, decision:0025 |
| S112 | A publish with a rank outside signed 64-bit range (`-2^63` to `2^63 - 1`, `RankOutOfRange`) is refused first and changes nothing, on fresh and existing keys and across a whole batch | edge, wire, decision:0025 |
| S113 | Starting a deployment at all five boundary values (limits 1, TTLs 0) creates the Queue with `next_position = 0`, `latest = earliest_timestamp()` without reading the clock, and `last_lease_id = 0` | core, edge |
| S114 | A config breaking several bounds is refused with `ConfigRefused` naming every broken bound in declared module order and creates no Queue | edge, decision:0025 |
| S115 | A lease action naming an id never issued is refused as `LeaseNotActive` (409 `lease_not_active` on the wire) and changes nothing, across ack, nack, renew and release (for ack and nack on both a key the consumer's own lease holds and an unheld key) | edge, wire, decision:0025 |
| S116 | A publish with an invalid record name (`InvalidRecordName`) is refused after `RankOutOfRange` without changing state or reading the clock, and across a whole `POST /records` batch (including alongside an `equal_rank` row); on `PUT /records/{*name}`, raw-URI rejections that yield no valid name (`%2F`/`%2f`, malformed percent escapes, non-UTF-8 segments such as `%FF`, empty tail `PUT /records/`) and `InvalidRecordName` answer 400 `bad_request` after body size, `Content-Type` and `RankOutOfRange` | edge, wire, decision:0030 |
| S117 | `Ack` and `Nack` require `pocket_key` (400 `bad_request` when missing on the wire) and check it after `LeaseNotActive` and `LeaseNotYours`: another well-formed `pocket_key` or malformed keys answer `RecordNotHeld` (404 `record_not_held`, quoting both keys separately) over unmarked and marked held records without changing state, mark, expiry or `latest` | edge, wire, decision:0030 |

## Coverage

cargo-llvm-cov runs every test under instrumentation, and `just coverage` fails
when line coverage over `src/**` falls below 90 per cent. The floor is the
`coverage_floor` variable in the `Justfile`. The recipe also writes
`target/llvm-cov/lcov.info`, which CI keeps as an artifact once the floor has passed.

Distinguish an untested branch from an unreachable one. Defensive code no input can reach
should be deleted rather than covered; see
[Quality philosophy](../explanation/quality-philosophy.md).

## Mutation testing

`just mutants` runs cargo-mutants over the crate, mutating a copy
of the tree and leaving its report in the ignored `mutants.out/`. The previous report
moves to `mutants.out.old`. Gitignored paths are excluded from the copy. Additional
arguments can be passed through the recipe, for example `just mutants --list`.

- **Caught:** the mutation compiled and a test failed.
- **Missed:** the changed program still passed its tests; inspect the missing assertion.
- **Unviable:** the mutation did not compile.
- **Timed out:** the test exceeded its time limit; inspect the log before drawing a conclusion.

Exit 0 means every viable mutant was caught, 2 means a survivor, 3 a timeout and 4 a
failing baseline. A red weekly report asks for investigation; it blocks no merge.
The tool never mutates functions named `new`, so constructor logic still needs tests
written by a person. Test code is excluded too. Equivalent mutants may be excluded
through `exclude_re` in `.cargo/mutants.toml`, with a comment explaining why no
observable behaviour changes. Create that file only when needed; do not add the
`mutants` crate or a skip attribute. The policy is explained in
[Quality philosophy](../explanation/quality-philosophy.md).

## Snapshots

No test takes a snapshot, and the snapshot recipes and gate went with the library
([decision 0037](../decisions/0037-one-crate-one-queue.md)). Each clause has its own test
that asserts.

## Load generation

`just loadgen <workload>` runs the load generator in the `loadgen/` crate,
`pachinko-loadgen`, against a `pachinko serve` that is already running. It speaks HTTP
only and does not depend on `pachinko`. Each client is a std thread with its own `ureq`
agent, so it has its own keep-alive connection. The clients run a closed loop: send, read
the whole reply, parse it, count it, send the next. The workloads are `publish`
(single-record `PUT`, C=64), `batch` (batch publish, b=256 at C=8 by default), `consume`
(an untimed fill, then pull, ack each, release, C=64), `mix` (half the clients publish,
half consume) and `lapse`, the lapse probe. Run `just loadgen --help` for the flags and
their defaults. The fill runs before the timed window, and each run's ids
carry the process id and a nonce, so two runs against one service never collide.

A run fails closed. A reply counts only when its status is 2xx and its body parses and
carries the outcome the workload expects. Anything else is an error, and the run prints
it. A run with any error prints no rate, and the process exits non-zero, so a refused
connection or a 404 route can never produce a number. In `consume`, a `no_pocket`
inside the window ends that consumer's loop. The `lapse` run fails in four
cases: the probe pocket is not the front, no batch landed before `expires_at`, the claim
takes more than 60 s, or the queue still holds a pocket after the drain.

The recipe runs `cargo run --locked` against `loadgen/Cargo.lock`, which `just lock-check`
checks beside the root lockfile. The gates `fmt-check` and `clippy` cover the crate
by `--manifest-path`. `loadgen/Cargo.toml` copies the root lint
table, so keep it aligned. `just test-loadgen` runs the crate's own unit tests, which
`just test` cannot reach, and CI's `loadgen` job runs them; they are not a gate in
`just check`. Nothing runs the load generator itself, because timings measure the
machine.

## Fuzzing

There is no fuzz target. The one there was parsed nothing of the project's
([decision 0017](../decisions/0017-mutation-bench-and-fuzz.md)), and the walk under
[Tests from the specifications](#tests-from-the-specifications) took its place.

## Related pages

- [Test and debug](../how-to/test-and-debug.md)
- [Quality gates](quality-gates.md)
- [Architecture](../explanation/architecture.md)
- [Work with the specifications](../how-to/work-with-the-specs.md)
- [Decision 0009: The Rust quality gate](../decisions/0009-rust-quality-gate.md)
