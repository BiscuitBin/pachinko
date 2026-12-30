---
title: "API reference"
kind: "reference"
audience: [user, contributor, maintainer, agent]
canonical_for: [api_reference]
requires: []
---

# API reference

The API reference is the one rustdoc generates from the doc comments of both crates,
`libpachinko` and `pachinko`. This page does not copy it: a list of items written out
here would be wrong after the first change. It says how to build the reference, where it
lands, where it is hosted, what the public API promises, and what a doc example is for.

## Building it

`just doc` runs `cargo doc` over the workspace with every feature, no dependencies and
`--locked`, with `RUSTDOCFLAGS="-D warnings --cfg docsrs"`. The result opens at
`target/doc/libpachinko/index.html` for the library and `target/doc/pachinko/index.html`
for the service. It is gate 12 of `just check`, so a broken intra-doc link, a link to a
private item or an undocumented public item fails the gate rather than producing a page
with a hole in it.

## What is documented

`missing_docs` is set to warn in the `[workspace.lints.rust]` table, and both `just doc`
and `just clippy` turn warnings into errors. Removing the doc comment from one public
item fails both recipes with a `missing documentation for` error naming its kind. So
every public item carries documentation, and each crate root carries the overview. The
rustdoc lints in `[workspace.lints.rustdoc]` add broken and private intra-doc links,
which fail outright, and a missing crate-level doc and unescaped backticks, which warn.

## Doc examples are tests

[The agent contract](agent-contract.md) asks for an example on every public item, and
every public item of both crates carries one. `just test-doc` (gate 10) compiles and runs each
example, so an example that stops being true stops the gate. Examples are not counted
toward the coverage floor, because the coverage tooling cannot measure doctests on a
stable toolchain. The division of labour follows: an example shows the contract to a
reader and proves it, and a unit test earns the coverage. See [Testing](testing.md).

## Hosted

The reference for `main` is hosted at <https://biscuitbin.github.io/pachinko/>, and a
push to `main` republishes it. It documents `main`, not a release, so it may describe an
item no release has. `just site` builds what is hosted: an empty `target/doc`, then
`just doc` with the flags above, then a root `index.html` that links to both crates'
pages, because stable rustdoc writes none. `just site` is not a gate; `just doc` is.
[Deploy to GitHub Pages](../how-to/deploy-to-github-pages.md) has the workflow and the
rollback, and
[decision 0013](../decisions/0013-api-reference-on-github-pages.md) records why the
reference is hosted there.

## docs.rs

`crates/libpachinko/Cargo.toml` and `crates/pachinko/Cargo.toml` each carry a
`[package.metadata.docs.rs]` table: every feature, `--cfg docsrs`, and one target,
`x86_64-unknown-linux-gnu`. This is prospective. Both crates are `publish = false`
([decision 0006](../decisions/0006-apache-2-0.md)), so nothing is on docs.rs, and the
release process ([decision 0016](../decisions/0016-release-process.md)) keeps it so: a
tag cuts a GitHub Release, not a registry publish. Only a later, separately authorised
decision to publish would put a crate on docs.rs; until then the hosted site is the only
API reference.

## What the API promises

> **Status: not implemented.** The code this section describes was removed on 2026-12-29
> ([decision 0037](../decisions/0037-clean-slate.md)). Trace context was implemented only
> on pull request 118 (commit `3d2fef2`), which was not merged with its code. Today the
> stub crates expose only `libpachinko::version` and `pachinko::run`. The design below is
> kept as input for the MVP. Where it and
> [`docs/specs/pachinko.allium`](../specs/pachinko.allium) disagree, the specification
> wins.

Every public type is `Send + Sync + 'static`, `Clone` and `Debug`, so a caller may move
a value between threads, copy it or print it. Public structs and enums are
`#[non_exhaustive]`, so a field or variant added later breaks no caller. These are
invariants of [the agent contract](agent-contract.md). Every refusal is a variant of a
`thiserror` enum for its operation (`PublishError`, `PullError`, `LeaseActionError`,
`ConfigError`), and an outcome that is not a refusal, such as
`NoPocketAvailable` or `NothingClaimed`, is a variant of the operation's outcome instead. A start whose config
breaks one or more specification bounds fails with
`ConfigError::ConfigRefused(ConfigViolations)`, whose `bounds()` lists every broken
`ConfigBound` in the specification's declared order; `ConfigBuilder` and `Config::check`
share that one checked construction path, and a successful `Queue::new` starts at
`next_position = 0`, `latest = Timestamp::from_millis(0)` (`earliest_timestamp()`, with
no clock read) and `last_lease_id = 0`. A pull that
claims a pocket can fail with `PullError::LeaseId`, which carries a `LeaseIdError`
(a source defect or claim-time boundary rather than a contract refusal): `Exhausted`
when no version 7 UUID exists above the last granted id, `TimestampOutOfRange` when the
claim's held time `at` is at or past `2^48` milliseconds, `NotAboveLast` when the source returns
an id at or below the last granted id, and `NotUuidV7` when the source returns an id
whose version is not 7 or whose variant is not `0b10`.

`libpachinko`'s public API has three surfaces, and each item has one path. The crate
root is the caller's, and one `use libpachinko::{…}` names all of it: `version`, `Config`,
`ConfigBuilder`, `ConfigBound`, `ConfigViolations`,
and `Queue` with `publish`, `pull`, `lease_view`, the four lease actions and `tick`,
beside every value those take, return or refuse with. The seam modules hold the
effect traits `clock::Clock` and `lease_ids::LeaseIds` beside their fakes
`clock::FakeClock` and `lease_ids::CountingLeaseIds`, and the store seam
`records::PocketRecords` with `records::MemoryRecords`.
[Architecture](../explanation/architecture.md#the-library) lists what each surface holds.
`pachinko`'s public API is `run`.

`publish` takes a `Publication` carrying a `Version` (`rank`, `payload`, and optional
`trace_context`) and names no publisher. `TraceContext::new` validates the fixed decoded
byte bounds and ASCII character ranges (`MAX_TRACEPARENT_BYTES`, 128 bytes of printable
ASCII `0x20`–`0x7E`; optional `tracestate` up to `MAX_TRACESTATE_BYTES`, 512 bytes of
printable ASCII `0x20`–`0x7E` and tab `0x09`) without parsing W3C syntax, returning a
`thiserror` `TraceContextError` on failure; `Version` travels as one nested `version`
field on `Publication`, `HeldRecord`, `MarkedRecord`, `records::RecordView`,
`records::RecordStatus::Held`, `testing::SupersededRecord` and `testing::DeadLetter`,
and `records::PocketRecords` takes and returns `Version` (`supersede` returning the full
losing `Version`) with no default method bodies that could drop a context, adding no new
effect trait ([decision 0033](../decisions/0033-distributed-tracing-context-propagation.md)).
Before checking ranks or reading
the clock, `publish` validates the pair `(pocket_key, record_key)` against the
specification's record-name rules ([decision 0030](../decisions/0030-record-names-and-put-route.md))
and refuses an invalid name with `PublishError::InvalidRecordName { pocket_key, record_key }`
(and a publish at the stored rank with `PublishError::EqualRank { pocket_key, key, rank }`).
`PocketKey::new` and `RecordKey::new` still accept any `String` so `ack` and `nack`
preserve `LeaseActionRefusals` order; callers that want to check a name beforehand can call
`validate_record_name(pocket_key, record_key)` (or `validate_pocket_key(pocket_key)`), which
allocates nothing and returns the first broken `RecordNameError` rule in documented order
against `MAX_RECORD_NAME_BYTES` (1,024). A `ConsumerId` is whatever the caller sends: nothing registers it, so `pull`
accepts an id the first time it is sent, and `lease_view` returns `None` for any id with
no active lease and refuses nothing.

The lease actions each name the consumer id and the `LeaseId` its pull returned, and
each refuses with `LeaseActionError`. `ack` and `nack` also take a `&PocketKey` and a
`&RecordKey`, check `pocket_key` after `LeaseNotActive` and `LeaseNotYours` (answering
`RecordNotHeld { pocket_key, record_key }` for another pocket or malformed keys), mark
the held record and return the lease's new `expires_at`, a `Timestamp`, for a first
mark and a repeat alike; the other mark is refused with
`MarkConflict { pocket_key, record_key }`. The record stays
held, and `lease_view` exposes the active lease's `lease_id` beside its pocket key,
expiry and each held record's `Version` and `Mark` in a `MarkedRecord`, until the lease ends. `renew`
also returns the lease's new `expires_at`, a `Timestamp`. `release` returns a pair of
`PocketFate`, `Queued` or `Idle`, and the ended lease's `LeaseId`; the ended `Lease`
itself is not returned there, though a lapse still puts ended `Lease`s in `TickReport`.
`tick` advances the queue's
latest time to `max(now, latest)`, lapses due leases earliest `expires_at` first with
ties in grant order, decays due superseded records then dead letters earliest
`expires_at` first then creation order, refuses nothing, and returns a `TickReport`: the
leases that lapsed in lapse order and how many superseded records and dead letters
decayed. `pachinko`'s `SystemClock` anchors `SystemTime::now()` once at startup and adds
monotonic `Instant::elapsed()`.

`libpachinko` has one feature, `testing`, which no normal build turns on. It adds the
`testing` module and two `Queue` methods, `snapshot` and `tick_with_cost`, for tests, and
nothing it adds changes what the other two surfaces hold;
[Testing](testing.md#tests-from-the-specifications) says what each is for. The library's
one normal dependency is `thiserror`; `pachinko` depends only on `libpachinko`, and
divan, the library's benchmark harness, is a development dependency only.

## Related pages

- [Deploy to GitHub Pages](../how-to/deploy-to-github-pages.md)
- [Architecture](../explanation/architecture.md)
- [Testing](testing.md)
- [Purpose and scope](../project/purpose-and-scope.md)
- [Decision 0013: The API reference on GitHub Pages](../decisions/0013-api-reference-on-github-pages.md)
- [Decision 0033: Distributed tracing: carry per-version trace context untouched, no service spans](../decisions/0033-distributed-tracing-context-propagation.md)
