---
title: "Decision 0037: One binary crate, with the queue as its one deep object"
kind: "decision"
audience: [contributor, maintainer, operator, agent]
canonical_for: [decision_one_crate_one_queue]
requires: []
---

# Decision 0037: One binary crate, with the queue as its one deep object

> **Status: in force with the code since 2026-12-26; its choices are not yet ruled one by
> one.** The maintainer asked for the rebuild, and for the repository's support structures
> to be kept around it. The choices below were made in the rebuild, by the agents that
> carried it out, and [Choices to overrule](#choices-to-overrule) lists the ones a
> maintainer may want to decide otherwise.
>
> Supersedes decisions [0001](0001-library-and-service.md),
> [0003](0003-effects-behind-traits.md), [0008](0008-std-library.md) and
> [0013](0013-api-reference-on-github-pages.md), and what still stood in
> [0014](0014-service-runtime-deferred.md). Supersedes in part decisions
> [0009](0009-rust-quality-gate.md), [0012](0012-metrics-gate.md),
> [0017](0017-mutation-bench-and-fuzz.md) and
> [0019](0019-service-runtime-tokio-and-http.md). Amends decisions
> [0007](0007-dependency-policy.md), [0011](0011-tool-manager.md),
> [0015](0015-container-image.md), [0016](0016-release-process.md),
> [0018](0018-renovate.md), [0021](0021-project-managed-quint-cli.md),
> [0022](0022-quint-model-of-the-queue.md), [0025](0025-caller-contract.md),
> [0026](0026-clock-model.md),
> [0028](0028-ci-quint-exempt-paths.md), [0030](0030-record-names-and-put-route.md),
> [0031](0031-quint-cost-cut-and-ceiling.md) and
> [0033](0033-distributed-tracing-context-propagation.md).

## Context

The queue the specification describes is small: 33 rules over a handful of entities. The
code around it was not. It was two crates and a fuzz crate. The library had a public API of
its own, two effect traits with fakes, a store trait with a contract suite, builders, and
error enums for each operation; the service had an owner task with two channels, a flag
parser, a request timeout, a shutdown bound and readiness plumbing, all written here. Four
gates existed to police the boundary between the two crates.

That boundary was drawn before the domain was known, for callers that never arrived. The
library had one caller, the service; the store trait had one implementation; nothing was
published. Everyone who changed a rule paid for the seams, and nobody used them.

The maintainer asked for the server to be rebuilt to the specification, small and simple,
with one deep object rather than many shallow ones, and with maintained dependencies in
place of code owned here. The specification did not change, and neither did the Quint model
or the Python double: this record is about how the behaviour is built.

## Decision

**One binary crate at the root.** The package is `pachinko`. `src/main.rs` holds the
flags, the listener, the signals and the ticker; `src/http.rs` the wire; `src/queue.rs` and
`src/queue/` the domain. There is no library target and nothing is `pub` beyond the crate.

**`Queue` is the one deep object.** It holds the state, the clock, the lease-id source and
the configuration behind one mutex, and answers messages: `start`, `publish`,
`publish_batch`, `pull`, `ack`, `nack`, `renew`, `release`, `lease` and `tick`. Each message
takes the lock once and is one step of the specification, a batch of publishes included, so
no other message runs between two rows. No lock is held across an await, and no guard,
state or time escapes. The owner task and its two channels, which decision 0019 chose to
serialise the same work, are gone.

**The clock is tokio's, anchored once.** At start the queue reads the wall clock, and from
then on its time is that anchor plus the elapsed time of `tokio::time::Instant`, held at
`queue.latest`. This is decision 0026's ruling as it stands. The `Clock` trait and its fake
are gone: a test pauses and advances tokio's own clock. A machine whose wall clock reads
before 1970 now starts, anchored at zero, where the old service refused to.

**A tick is a message, and a small ticker sends it.** `main` runs a loop that sleeps
`--sweep-ms` and calls `Queue::tick`, which lapses and decays in the ruled order and returns
the ruled report. Nothing reads the report in production; the tests do.

**Lease ids are `uuid`'s own version 7 ids**, from its `ContextV7`, stamped with the
queue's time. Within one process they rise strictly, as decision 0025 requires. The library's own
generator and its refusals are gone, and with them the bit layout decision 0025's follow-up
gave the id.

**`clap` reads the flags**, and prints the help, the version and the usage errors.
`pachinko --version` replaces the line the bare binary printed.

**axum's stock machinery carries the wire.** Its body limit, its graceful shutdown and its
JSON extractor do what the service's own bounded reader, connection tracking and shutdown
timer did. One wrapper stays, because serde alone would accept a positional array as a
request body or a batch row.

**The lint table, `unsafe_code = "forbid"`, the coverage floor, the metrics thresholds and
the specification gates stay as they were.** No threshold was lowered.

### What the removed transport machinery costs

| Removed | What a caller or an operator now meets |
| --- | --- |
| The shutdown bound | After SIGTERM or ctrl-c the service refuses new connections, closes idle ones and waits for every request in progress. A client that stalls part-way through sending a request holds the process open until it closes the connection or a supervisor kills the process. Stop the service under a supervisor with a kill timeout. |
| The `Content-Length` check | 413 `body_too_large` is sent once the bytes read pass `--max-body-bytes`, not from the declared length. A client that declares a long body and waits is not refused, and one that sends `Expect: 100-continue` is told to continue. |
| `--request-timeout-ms` and `request_timeout` | There is no 408. A request that stalls while it is sent stays open for as long as its connection does. |
| `--log-level` and the log | The service writes one line, `listening on <address>`, and errors that stop it. Requests, sweeps, lapses and decays are not reported, so an operator who wants a request log puts a proxy in front. |
| `--max-payload-bytes`, `--max-batch-rows` and their codes `payload_too_large` and `too_many_rows` | `--max-body-bytes` is the one limit on a publish's size. |
| 503 `not_ready` | `/readyz` answers 204 whenever anything answers. The queue exists before the listener does. |
| The flag parser | A flag given twice is an error, where the last one used to win. Usage errors exit 2, where they exited 1; a configuration the queue refuses, or an address it cannot bind, still exits 1. |
| The library's message texts | A refused record name quotes both keys and does not say which rule it broke; `body_too_large` does not state the limit; a malformed lease id is not quoted back; and an object's keys come out in alphabetical order. The error codes and the shapes that remain are unchanged. |
| The owner's skipping of a pull whose client has gone | A pull is applied once its request has been read, whether or not its client is still there, so a lease can be granted to nobody. Its records are held until it lapses, `--lease-ttl-ms` after the grant, and `GET /consumers/{consumer_id}/lease` shows it until then. |
| The index from consumer to lease | A pull or a lease read looks through the active leases, so its cost grows with their number. A review of the rebuild measured about 0.09 ms for a pull with no lease active, 0.5 ms with 20,000 and 1.7 ms with 100,000, on one container; the old service stayed flat at about 0.12 ms. |

### The gates and recipes removed

A gate went only where its subject no longer exists. `effects`, with its script and its
fixture, watched a library that is gone. `features` built combinations of features the
crate does not have. `test-doc` and `test-doc-default` ran doctests, which cargo does not
run for a binary crate.
`snapshots-check` compared snapshots no test had ever taken, and the recipes
`snapshots-review` and `snapshots-accept` went with it. Outside the gate, `semver`
compared a public API, `bench` timed the library, `fuzz` ran the smoke target, and `site`
built the API reference for GitHub Pages; the `fuzz` and `pages` workflows went with them.
The rest of `just check` is unchanged, and
[Quality gates](../reference/quality-gates.md) lists it.

The gates after `metrics`, gate 7, moved up. `check-quint` is gate 16, where decisions
0021, 0022 and 0031 and a comment in `quint/pachinko.qnt` call it gate 21, and
`test-ci-changes` is gate 17, where decisions 0022, 0028 and 0031 call it gate 22. The
comment waits for the next change to the model, because an edit to that file owes
`just verify-quint`.

### Fuzzing becomes a property test

The fuzz crate's one target checked that its harness ran. In its place, a proptest walk
inside the crate, `queue::tests::walk`, sends random messages to queues with random
configurations and checks every invariant after each one. It runs with the other tests, in
`just coverage` and in CI.

## Consequences

The ones that hurt come first.

- **What the compiler and the gates used to prove, review now holds.** `Queue` can reach
  the clock and randomness directly, and does. Nothing mechanical stops a rule from being
  written in `src/http.rs`; the rule that it is not is
  [Layering](../explanation/layering.md)'s. `just toml-check` no longer catches an unsorted
  dependency, because taplo does not sort across the comment each one carries.
- **There is nothing to depend on.** A second Rust program that wants the queue in-process
  has no crate to name; it speaks HTTP, or the domain is split out again.
- **The operator loses the log** and with it the only outside sight of a sweep.
- **Idle pockets are kept for ever**, as they were, so memory grows with the number of
  distinct pocket keys ever published. The specification gives no rule to remove one.
- **The release and the dev profile both abort on a panic.** A panic in the middle of a
  message would otherwise leave a half-changed queue behind the mutex. A restart loses the
  queue, which it does anyway.
- **The binary builds on Unix alone**, because it listens for SIGTERM. `just deny` still
  checks the crates `Cargo.lock` pins for Windows alone.
- **The last API reference deployed may still be served.** Removing `pages.yml` stops new
  deployments and withdraws nothing. Turning GitHub Pages off, and removing the
  `github-pages` environment, are repository settings and the maintainer's to change.
- Every rule is in one place, and one test module drives it through the same messages the
  wire does.
- Decision 0033's trace context, accepted and not yet built, names library types; its
  ticket now lands in `src/queue/` and `src/http.rs`.

## Choices to overrule

Each of these can be reversed without undoing the rest.

1. **No bound on shutdown.** A timer around axum's graceful shutdown would restore one.
2. **413 only as the body is read.** Comparing `Content-Length` with the limit first is a
   few lines in the body extractor.
3. **No log.** One subscriber and one middleware would restore the request log; a line per
   sweep that did work needs only the report `tick` already returns.
4. **No request timeout**, so a slow sender costs a connection for as long as it likes.
5. **A scan for a consumer's lease.** An ordered map from consumer to lease makes it flat
   again and adds an invariant to keep.
6. **One size limit**, where there were three.
7. **`panic = "abort"`.** Unwinding would keep the process up, serving a queue in whatever
   state the panic left it.
8. **No hosted API reference, no benchmark, no fuzz crate.**
9. **`/readyz` kept although it cannot fail**, so that an existing probe still works.

## What would reopen this

A second consumer of the domain inside a Rust program, which would bring back a library and
the question of its API. A store behind the queue, which would need a seam where the state
is now a private struct. A deployment with many thousands of consumers at once, which would
make the scan visible. Two queues in one process, which would ask for the owner decision
0019 described.

## Related pages

- [Architecture](../explanation/architecture.md)
- [HTTP API](../reference/http-api.md)
- [Configuration](../reference/configuration.md)
- [Quality gates](../reference/quality-gates.md)
- [Decision 0019: The service runtime](0019-service-runtime-tokio-and-http.md)
- [Decision 0026: The clock model](0026-clock-model.md)
