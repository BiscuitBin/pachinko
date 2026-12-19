---
id: T70
title: "Land per-version trace_context carry-through across the specification, library, double, service, catalog and handbook (decision 0033)"
status: done
depends_on: [T60, T71]
parallel_with: []
branch: ticket/t70-trace-context-propagation
estimated_size: M
---

# T70: Land per-version `trace_context` carry-through across the specification, library, double, service, catalog and handbook (decision 0033)

## Context

On 2026-12-18 the maintainer reviewed the distributed tracing research under
`.scratch/tickets/T71-review-tracing-research.md` and adopted
`docs/decisions/0033-distributed-tracing-context-propagation.md`: pachinko treats trace
propagation as a transport and carries an optional per-version `trace_context` object
untouched, checked only for JSON shape, decoded byte length and safe ASCII characters,
with no W3C syntax parser, no broker spans, no OpenTelemetry dependency, no new effect
trait and no Quint model change.

The prior research sits in `docs/explanation/prior-art.md` ("Evidence for distributed
tracing across queues and brokers") and `.scratch/tickets/T69-distributed-tracing-research.md`.
The throwaway branch `spike/t69-trace-propagation`
(`b750c55..46b28f1a0420888a6dcb4c06c725b4b7120fc622`, commits
`adf467009fe18c58e84822478acb07619cb423c5` and
`46b28f1a0420888a6dcb4c06c725b4b7120fc622`) is evidence only and is never merged or
cherry-picked into this branch. Nothing in this ticket reopens Decision `0033`.

### Integration base

The integration base is the remote-tracking branch named at pickup (`origin/quint-spec`
today, or `origin/main` under `CONVENTIONS.md` §11 once `quint-spec` merges). Step 0
exports `T70_BASE` and confirms that `T60`, `T71` and
`docs/decisions/0033-distributed-tracing-context-propagation.md` are present on that
exact base ref, and step 7 verifies them again at close.

### Adopted contract (Decision `0033`)

Every point below is settled by `docs/decisions/0033-distributed-tracing-context-propagation.md`:

1. **Wire field, JSON shape and batch refusal reporting.** `trace_context` is an optional
   JSON object on `PUT /records/{*name}` and on each row of `POST /records`, carrying a
   required string `traceparent` and an optional string `tracestate`. An absent or `null`
   `trace_context` means no context. Any non-object value (including a JSON array of any
   length), a missing or non-string `traceparent`, an explicit `"tracestate": null`, or an
   unknown or duplicate key answers `400 bad_request` at deserialisation and refuses the
   entire batch before any row applies. In a batch, a shape error names serde's
   `records[n]` path (0-based) and a bounds error names `row N:` (1-based). Each check of
   point 3 runs over the whole batch before the next one starts, so the answer is the
   earliest failing check's, and it names the first row that fails that check, whichever
   field fails.
2. **Bounds and verbatim carry-through.** Bounds count decoded bytes, not JSON spelling
   (so 128 `\u0041` escapes count as 128 decoded bytes and are accepted). `traceparent`
   must be 1 to 128 decoded bytes of printable ASCII (`0x20` to `0x7E`, space included, no
   horizontal tab). `tracestate` must be 0 to 512 decoded bytes of printable ASCII (`0x20`
   to `0x7E`) and horizontal tab (`0x09`); the empty string is accepted because the
   OpenTelemetry SDK's default injection sends it (`T69` `K03`). W3C syntax is not
   checked, no entry count applies, and every accepted value is stored and returned byte
   for byte. Any value outside these bounds answers plain `400 bad_request` and refuses
   the entire batch before any row applies.
3. **Check order.** Relative to each endpoint's landed check order in
   `docs/reference/http-api.md`, checks run in this order: `413 body_too_large`, JSON
   shape `400 bad_request`, `413 payload_too_large`, and then `trace_context` bounds
   `400 bad_request`. No new refusal is added to `docs/specs/pachinko.allium`.
4. **Replies and HTTP headers.** Stored `trace_context` is returned with each record by
   `POST /consumers/{consumer_id}/pull` and by uncapped `GET /consumers/{consumer_id}/lease`,
   and is omitted when absent. Inside a returned `trace_context` object, an absent
   `tracestate` is omitted, never `null`, so a returned `trace_context` can be published
   again unchanged. HTTP `traceparent`, `tracestate` and `baggage` headers are never read
   or stored, never fall back into JSON `trace_context`, and never fail a request when
   invalid or duplicated (beyond `hyper`'s own HTTP/1.1 framing rules).
5. **Specification and Quint form.** In `docs/specs/pachinko.allium`, a version's opaque
   content is defined as its payload bytes plus the optional trace context sent with them,
   so `payload` and `held_payload` carry both as one unit across every rule, including
   `SupersededRecord` and `DeadLetter`. No Quint change is made because
   `quint/pachinko.qnt`'s `Payload` already stands for the whole opaque version content;
   `just quint-needed` decides whether local `just verify-quint` is owed.
6. **No spans, no OpenTelemetry dependency, no new effect trait, no early reclaim.**
   Pachinko emits no spans, adds zero OpenTelemetry crates to `Cargo.toml` or `Cargo.lock`,
   adds no new effect trait to `crates/libpachinko` (keeping only `Clock` and `LeaseIds`),
   and does not build early shed reclamation (early reclaim is specified but not yet
   built, so shed entries end only at expiry today).
7. **Consumer guidance and batch-link policy in documentation.** Handbook text states that
   a failed extraction yields no origin and must never fall back to the consumer's ambient
   span (with an OpenTelemetry propagator, extract against an empty context), that
   consumers should attach the extracted origin as a span link rather than a parent span,
   and that on a batch span clients merge two links only when origin and per-row
   attributes are both identical, cap links in order at the SDK limit and record total and
   dropped counts, while a record's own `process` span carries at most one origin link.

### Worked scenarios and which layer pins what

Because `docs/specs/pachinko.allium` treats payload bytes and optional trace context as
one opaque unit, `just plan-spec pachinko` plans no separate trace-context obligations.
Catalog rows in `docs/reference/testing.md` (each naming both a Rust owner and a Python
double mirror) plus dedicated HTTP integration tests in
`crates/pachinko/tests/trace_context.rs` must therefore pin every scenario in the layer
that can observe it:

- **Library (`crates/libpachinko`) and Python double (`double/`)** pin every domain
  lifecycle transition, `HeldCopiesAgree` (`crates/libpachinko/tests/queue/fixture.rs:694`
  and `double/pachinko_double/invariants.py:199`, extended to compare trace context beside
  payload bytes, with a negative control in `double/tests/test_invariants.py:182` that
  differs only in trace context), and all shed, dead-letter and decay assertions through
  each layer's inspection seam (HTTP cannot observe shed entries, dead letters or decay).
- **HTTP (`crates/pachinko/tests/trace_context.rs` and existing HTTP suites)** pins wire
  round trips, omitted `tracestate` re-publishability, JSON shape and bounds errors
  (including decoded-byte counting and the row a batch refusal names), HTTP check
  order, ignored HTTP headers, uncapped lease reads, lost-pull recovery and observable
  pull/lease lifecycle behaviour (the library does not see HTTP headers, JSON shape or
  HTTP check order).

Scenarios to pin across the appropriate layers:

1. **Publish, pull and ack across both pull rules (library, double, HTTP):**
   `PullClaimsFrontPocket` and `PullWithinLease` each project the held version's
   `trace_context` identically, omitting absent `tracestate` (never `null`) so a returned
   `trace_context` can be published again unchanged; an acked version is consumed and kept
   nowhere. The round-trip probe test publishes one record by `PUT /records/{*name}` and
   another by `POST /records`, and compares both in the pull reply and in the lease read.
2. **Queued supersede (library, double, HTTP for pull; library and double for shed):** a
   higher-ranked publish replaces a queued version's `trace_context`, and the losing
   version moves to `SupersededRecord` retaining both `traceparent` and `tracestate`
   verbatim until `SupersededRecordDecays`.
3. **Deferral behind a held version (`DeferBehindHeldVersion`) and promotion (library,
   double, HTTP):** version A is held with `O_A` and version B arrives deferred with
   `O_B`. Marking A acked, marking A nacked, or leaving A unsettled does not end the
   lease: a lease read still returns A with `O_A` and never `O_B`. Ending the lease by
   release, and separately by lapse, retires A with `O_A` and promotes B so the next pull
   returns B with `O_B`, never `O_A`. Run both orders: B arrives and then A is marked, and
   A is marked and then B arrives.
4. **Superseding an already-deferred version while A stays held (`K14`; library, double,
   HTTP):** while version A stays held with `O_A` and B is deferred with `O_B`, version C
   arrives at a higher rank with `O_C` (and separately with no context). Version A keeps
   `O_A`, B is shed at once to `SupersededRecord` retaining `O_B` (library and double), C
   becomes the deferred version, and after the lease ends the next pull returns C with
   `O_C` (or none), never `O_B` or `O_A`.
5. **Untraced winner over a traced version (`K14`; library, double, HTTP):** a winning
   publish carrying no `trace_context` (`None`) clears context and never inherits the
   replaced or held version's context, tested separately for (a) queued replacement, (b)
   deferred replacement behind a held version (asserting promotion too: after the lease
   ends, the next pull returns C with `None`, never `O_B` or `O_A`), and (c) first
   deferral behind a traced held version (A keeps `O_A`, deferred B has `None`, promoted B
   has `None`).
6. **Stale arrival (`DropStalePublish`; library, double, HTTP for stored copy; library and
   double for shed):** run both against a queued record and with A held and B deferred (a
   publish at A's rank is stale). Neither stored copy changes, and the stale arrival is
   shed to `SupersededRecord` (`reason = stale`) retaining its own `traceparent` and
   `tracestate` until decay.
7. **Equal-rank refusal (library, double, HTTP):** run both against a queued record and
   with A held and B deferred (a publish at B's rank is `equal_rank`). Neither stored copy
   changes and the incoming `trace_context` is discarded (409 `equal_rank` on single
   `PUT`, `equal_rank` row outcome on `POST /records`).
8. **Redelivery on release, lapse and pocket revival (`RequeueUnsettledRecord`; library,
   double, HTTP):** when an unsettled held version has no deferred successor, release and
   lapse both return it to queued with `O_A` immutable so the next pull receives `O_A`.
   Also cover the parking path: with `max_consecutive_expiries = 1`, a traced unsettled
   record lapses and its pocket parks, a publish of another key revives the pocket, and
   pulling returns the first record with its own `O_A`. Separately, a higher-ranked publish
   of the same key revives the pocket, and pulling returns the winner with its own context
   or none.
9. **Dead-lettering by release and by lapse (`K12`; library and double):** a nacked
   version moved to `DeadLetter` at lease end via `Queue::release` and via tick lapse
   (exercising `src/queue/renew.rs`'s `keep_ended`, both with and without a deferred
   successor) retains both `traceparent` and `tracestate` verbatim until
   `DeadLetterDecays`.
10. **Shed entry retention across all shed causes (`K12`; library and double):**
    `SupersededRecord` retains both `traceparent` and `tracestate` verbatim until
    `SupersededRecordDecays` for queued supersede, deferred supersede, unsettled-held
    supersede (release and lapse) and stale arrival.
11. **Lease read (`GET /consumers/{consumer_id}/lease`) and lost-pull caveat (HTTP):**
    with `--max-pull-batch 1`, pulling multiple records across `PullClaimsFrontPocket` and
    `PullWithinLease` (with distinct contexts, one omitted `tracestate` and one omitted
    `trace_context`, plus ack and nack marks) returns the entire uncapped held set with
    exact contexts; and a lease read after a lost pull verifies the existing `actor.rs`
    caveat (a `200` on an already-active lease returns that lease's held set without
    implying a skipped pull took effect).
12. **Mixed-context batch, HTTP headers and large batch (HTTP):** `POST /records` carries
    distinct per-row contexts (including supersede within a batch, `equal_rank`, untraced
    rows, and a batch with more than 128 distinct origins pulled with `--max-pull-batch`
    above 128), while inbound HTTP `traceparent`, `tracestate` and `baggage` headers are
    ignored and never stored.

### Obligations carried from `T69`

- **`K05` (verbatim byte-for-byte round trips):** prove byte-for-byte storage and return
  of both W3C-valid values and W3C-invalid values within bounds (for example
  `"not-a-traceparent"`, uppercase hex, `trace-flags` above `02`, empty `tracestate` `""`,
  whitespace-only `tracestate`, horizontal tab `\t` in `tracestate`, exact 1-byte and
  128-byte printable-ASCII `traceparent`, a `traceparent` written as 128 `\u0041` JSON
  escapes proving decoded-byte counting, and exact 0-byte and 512-byte `tracestate`),
  paired with failing controls (empty `traceparent` `""`, 129-byte `traceparent`, 129
  `\u0041` escapes, horizontal tab `\t` in `traceparent`, 513-byte `tracestate`, control
  bytes `\u0000`, `\r`, `\n`, `\u007f` and non-ASCII UTF-8 in either field).
- **`K10` (deterministic tests):** all tests use fixed deterministic strings with zero
  dependency on environment variables or OpenTelemetry SDK crates.
- **`K12` (shed and dead-letter retention):** explicit library and double tests prove
  `SupersededRecord` and `DeadLetter` keep both fields verbatim until decay.
- **`K14` (supersede and untraced-winner edge cases):** explicit tests cover deferred
  supersede (C replacing B while A is held, through promotion) and all three
  untraced-winner paths.
- **`K15` (pure `Version` struct, no context-dropping defaults):** `crates/libpachinko`
  groups a version's data (`rank`, `payload`, `trace_context`) in a pure `Version` struct
  so `PocketRecords` stays under Clippy's 5-argument limit without default methods that
  silently discard context, and `PocketRecords::supersede` returns the full losing
  `Version` (context included).
- **`K16` (doctests on every new public item):** every new or changed public type, field
  and method in `crates/libpachinko` carries an asserting doctest passing `just test` and
  `just test-doc-default`, and `src/queue.rs`'s `RcRecords` `compile_fail` doctest is
  updated while still failing to compile for `Send + Sync`.
- **`K17` (`thiserror` bounds error enum):** bounds validation returns a `thiserror` error
  enum mapped cleanly into `400 bad_request` (with 1-based `row N:` in batches), never raw
  `String` errors.

### What exists today

Read on `origin/quint-spec` at `6bde9f7` (with `T60`, `T67`, `T68`, `T69`, `T72`, `T78`
and `T87` landed, and `T71` adding `docs/decisions/0033-distributed-tracing-context-propagation.md`):

- **Specification (`docs/specs/pachinko.allium`):** Vocabulary line 85 defines `Payload`
  as the opaque bytes a record carries. `Record`, `SupersededRecord` and `DeadLetter`
  carry `payload` (and `held_payload` on `Record`).
- **Quint (`quint/pachinko.qnt`):** models queued supersede and stale shedding (`Payload`,
  `Record`, `HandedRecord`, `SupersededRecord`), with Decision `0031`'s `mutant-shards=4`
  and Decision `0028`'s `just quint-needed`. Not changed by `T70`.
- **Library (`crates/libpachinko/`):** `src/ids.rs` (`Payload`, `HeldRecord`,
  `MarkedRecord`), `src/records.rs` (`PocketRecords`, `RecordView`, `EndedVersion`),
  `src/queue/types.rs` (`Publication`, `SupersededRecord`, `DeadLetter`),
  `src/queue/renew.rs` (`Queue::release`, `keep_ended`), `src/queue.rs` (`RcRecords`
  `compile_fail` doctest), `tests/queue/fixture.rs:694` (`held_copies_agree`), and
  `tests/queue/counting.rs`. `thiserror` is already the sole normal dependency.
- **Python double (`double/`):** `model.py` defines `Record`, `SupersededRecord` and
  `DeadLetter`; `invariants.py:199` checks `HeldCopiesAgree` on payload bytes only;
  `tests/test_invariants.py:182` holds its negative control; `tests/test_coverage.py` pins
  `SCENARIO_COUNT = 115` and rejects any scenario tag without a matching row in
  `docs/reference/testing.md`.
- **Service (`crates/pachinko/`):** `src/http.rs` and `src/http/batch.rs` serve
  `PUT /records/{*name}` (`T60`) and `POST /records` wrapped in `JsonObject<T>` (`T72`),
  which already refuses positional JSON arrays on request bodies and batch rows. Nested
  `trace_context` still needs an object-only decoder refusing arrays and explicit
  `"tracestate": null`.
- **Catalog and loadgen:** `docs/reference/testing.md` holds scenarios up to `S117` (`115`
  rows). `loadgen/src/client.rs` omits optional publish fields and reads pull replies, but
  its current fixtures contain no `trace_context`.

### Open implementation details to confirm at step 2

Step 1 trials the specification wording and prepares the API proposal, `T70-1` reviews
them before step 2, and step 2 confirms these narrow details with the maintainer (none
reopens Decision `0033`):

1. **Exact one-unit wording in `docs/specs/pachinko.allium`:** confirm the verified trial
   wording for the Vocabulary entry (`Payload`) and `Publishing` / `Consuming` surfaces
   together with `just check-specs`, `just analyse-specs` and `just plan-spec pachinko`
   output. If the one-unit form fails or requires a new field, stop at step 1 before
   proceeding.
2. **`libpachinko` public API shape (`TraceContext`, `Version`, `K15`–`K17`):** confirm the
   `#[non_exhaustive]` struct shapes, accessors and re-exports. **Recommendation:** give
   `TraceContext` a fallible constructor in `crates/libpachinko` that enforces the
   128-byte and 512-byte ASCII bounds and returns the `thiserror` error enum (`K17`),
   which `crates/pachinko` maps to `400 bad_request`, so direct Rust library callers
   cannot bypass the bounds either; because it is a property of the value type,
   `docs/specs/pachinko.allium` still gains no refusal. Confirm the `Version` struct
   grouping `rank`, `payload` and `trace_context` and the updated fields on `Publication`,
   `HeldRecord`, `MarkedRecord`, `RecordView`, `EndedVersion`, `SupersededRecord` and
   `DeadLetter`.
3. **`400 bad_request` wire messages and `configuration.md` note:** confirm the wire error
   text for each `thiserror` bounds variant (including 1-based `row N:` in batches) and
   confirm whether `docs/reference/configuration.md` adds a brief note that the 128-byte
   and 512-byte trace bounds are fixed constants with no CLI flag.

### Risks (`CONVENTIONS.md` §13)

- **Specification moves first (`AGENTS.md` invariant 1).** Trial the one-unit wording at
  step 1 and stop if the Allium checker rejects it or requires a new field.
- **Toolchain shadowing (`CONVENTIONS.md` §13).** Put `$HOME/.cargo/bin` ahead of `.pixi`
  on `PATH` before `just initialize` and `just check-toolchain`.
- **Never merge or cherry-pick `spike/t69-trace-propagation`.** Verification fails closed
  on both spike commits and zero OpenTelemetry crates in `Cargo.toml` and `Cargo.lock`.
- **Silent context loss (`K12`, `K14`, `K15`, `HeldCopiesAgree`).** Use `Version` across
  `PocketRecords` with no context-dropping defaults, return the full losing `Version` from
  `supersede`, preserve held context in `keep_ended`, and extend `HeldCopiesAgree` in both
  Rust and the Python double with a context-only negative control.
- **Nested `trace_context` shape decoding and refusal precedence.** `T72`'s `JsonObject<T>`
  does not cover nested `trace_context`: use a map-only decoder that also refuses explicit
  `"tracestate": null`, and run bounds validation after `413 payload_too_large` so bounds
  never outrank `413 too_many_rows`, base64 decode or `413 payload_too_large`.
- **Effects boundary, dependencies and coverage.** Zero new crates, zero new effect traits
  (`just effects` passes), line coverage at or above 90%, asserting doctests (`K16`), and
  POSIX `grep`/`awk` plus the canonical `just quint-needed` conditional in shell fences.

## Goal

Land Decision `0033` end to end across `docs/specs/pachinko.allium`, `crates/libpachinko`,
`double/`, `crates/pachinko`, `loadgen/`, `docs/reference/testing.md` and the handbook:
per-version optional `trace_context` (`traceparent` 1–128 decoded bytes printable ASCII
`0x20`–`0x7E`, optional `tracestate` 0–512 decoded bytes printable ASCII `0x20`–`0x7E`
and tab `0x09`) carried untouched with `payload`, omitting absent `tracestate` on replies
(never `null`), JSON-only origin on `PUT /records/{*name}` and `POST /records`, shape
`400` (`records[n]`) at deserialisation and bounds `400` (`row N:`, first failing row)
after `413 payload_too_large`, ignored HTTP trace/baggage headers, uncapped lease reads,
no new specification refusal, no Quint change, no spans and zero OpenTelemetry crates.

## Non-goals

- No W3C syntax parser, no 32-member `tracestate` cap, and no normalisation or truncation.
- No Quint change (`quint/pachinko.qnt`, `quint/mutants/`, `quint/verify.txt` untouched).
- No service spans, no OpenTelemetry crate in `Cargo.toml` or `Cargo.lock`, and no new
  effect trait in `crates/libpachinko`.
- No HTTP `traceparent`, `tracestate` or `baggage` header reading, fallback or merge.
- No new refusal in `docs/specs/pachinko.allium`, no cap on
  `GET /consumers/{consumer_id}/lease`, no shed HTTP route (`T39` stays deferred), no
  early shed reclamation (specified but not yet built), and no merging or cherry-picking
  of `spike/t69-trace-propagation`.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `docs/specs/pachinko.allium` | shared, own lines | One-unit opaque content wording in Vocabulary (`Payload`) and `Publishing` / `Consuming` surfaces; no new fields or refusals |
| `crates/libpachinko/src/ids.rs`, `src/trace_context.rs` (optional), `src/lib.rs`, `src/queue.rs`, `src/queue/types.rs`, `src/queue/renew.rs`, `src/records.rs`, `src/records/memory.rs`, `src/records/contract.rs`, `src/queue/publish.rs`, `src/queue/pull.rs`, `src/queue/pockets.rs`, `src/queue/shed.rs`, `src/queue/expiry.rs`, `src/queue/inspect.rs` | new / shared, own lines | `#[non_exhaustive]` `TraceContext` (fallible constructor owning 128/512-byte ASCII bounds and `thiserror` error enum per step 2) and `Version` with asserting doctests (`K16`); `PocketRecords` taking `Version` with no context-dropping defaults (`K15`) and `supersede` returning full losing `Version`; updated `RcRecords` `compile_fail`; context carried through all record/shed types and `keep_ended` |
| `crates/libpachinko/tests/records_contract.rs`, `tests/queue/counting.rs`, `tests/queue/publish.rs`, `pull.rs`, `lease.rs`, `settle.rs`, `expiry.rs`, `decay.rs`, `invariants.rs`, `fixture.rs`, `walk.rs`, `walk/model.rs` | shared, own lines | Updated `Counting` store; extended `HeldCopiesAgree` (`fixture.rs:694`); deterministic tests (`K10`) pinning domain scenarios 1–10, `K12` (including `shed_and_dead_letter_entries_retain_trace_context_until_decay`), `K14` and `K15` |
| `crates/pachinko/src/trace_context.rs` (if service helpers needed), `src/lib.rs`, `src/http.rs`, `src/http/batch.rs`, `src/http/lease_read.rs`, `src/actor.rs` | new / shared, own lines | Object-only nested `trace_context` decoder refusing arrays, missing `traceparent`, explicit `"tracestate": null`, unknown/duplicate keys; bounds mapped to `400 bad_request` (first failing row `row N:`) after `413 payload_too_large`; JSON-only origin; omitted absent `tracestate` on replies; uncapped lease read |
| `crates/pachinko/tests/trace_context.rs`, `tests/http.rs`, `tests/batch_publish.rs` | new / shared, own lines | New `tests/trace_context.rs` holding fixed probe tests (`trace_context_round_trips_byte_for_byte_through_pull_and_lease_read`, `trace_context_held_a_deferred_b_replaced_by_c_promotes_c`, `trace_context_bounds_refusal_leaves_batch_unapplied`) plus `K05` verbatim/decoded-byte (`128` `\u0041`) controls, omitted `tracestate` re-publish, raw JSON shape fixtures, HTTP header ignore, refusal precedence, uncapped lease recovery, lost-pull caveat and `> 128` distinct-origins batch |
| `loadgen/src/client.rs` | shared, own lines | Traced pull-reply unit fixture proving `loadgen` parses replies carrying `trace_context` under `just test-loadgen` |
| `double/pachinko_double/model.py`, `publish.py`, `pull.py`, `lease_end.py`, `consuming.py`, `queue.py`, `invariants.py`, `inspection.py`, `__init__.py` | shared, own lines | Frozen `TraceContext` dataclass, per-version carry-through, and extended `HeldCopiesAgree` (`invariants.py:199`) |
| `double/tests/test_publish.py`, `test_pull.py`, `test_deferral.py`, `test_lease_end.py`, `test_endings.py`, `test_expiry.py`, `test_invariants.py`, `test_interface.py`, `test_coverage.py`, `double/README.md`, `double/SPEC-NOTES.md` | shared, own lines | Mirror every new catalog row (landed in `docs/reference/testing.md` at step 4), context-only `HeldCopiesAgree` negative control (`test_invariants.py:182`), updated `SCENARIO_COUNT`, `double/README.md` and `double/SPEC-NOTES.md` |
| `docs/reference/testing.md`, `docs/reference/http-api.md`, `docs/explanation/security-model.md`, `docs/reference/configuration.md`, `docs/reference/api.md`, `docs/explanation/architecture.md`, `docs/decisions/0033-distributed-tracing-context-propagation.md`, `docs/decisions/README.md`, `crates/libpachinko/README.md`, `CHANGELOG.md` | shared, own lines | New `SNNN` rows (Rust owner + Python double mirror, landed at step 4); wire contract, check order, consumer contract and batch-link policy; security limits; optional fixed-constants note; `libpachinko` API docs; landed status in `0033` and `docs/decisions/README.md`; `Unreleased` changelog entries |
| `.scratch/tickets/README.md` | shared, own lines | `T70`'s Status cell |
| `.scratch/tickets/T70-trace-context-propagation.md` | ticket | `status:` and hand-back notes |

## Steps

**Adversarial review models (`CONVENTIONS.md` §14):** at `T70-1` and `T70-2`, run Codex
Sol (`gpt-6.2-sol`) and Codex Astra (`gpt-6-astra`), both lenses (`conformance` and
`breakage`), read-only, with separate triage unless the maintainer names other models.

0. **Worktree, base check, toolchain check and baseline.** Export
   `T70_BASE="<confirmed-base-ref>"`, fetch it (network, authorised), and confirm `T60`
   (`status: done`), `T71` (`status: done`) and
   `docs/decisions/0033-distributed-tracing-context-propagation.md` exist on `"${T70_BASE:?}"`
   (stop if any is missing). Create `ticket/t70-trace-context-propagation` in its own
   worktree from `"${T70_BASE:?}"`, put `$HOME/.cargo/bin` ahead of `.pixi` on `PATH`, run
   `just initialize` (network, authorised), `just check-toolchain` and `just check`
   untouched, quoting its last line as baseline.
1. **Trial the one-unit specification wording and draft the API proposal (`plan-change`
   skill).** Read Decision `0033`, `docs/specs/pachinko.allium`, `docs/reference/http-api.md`,
   `docs/reference/testing.md` (recording next free `SNNN` IDs), both crates, `double/`
   and `loadgen/src/client.rs`. Save `just plan-spec pachinko` output, trial the one-unit
   wording in `docs/specs/pachinko.allium` through `just check-specs`, `just analyse-specs`
   and `just plan-spec pachinko`, save the trial as `ai_tmp/t70-spec-trial.diff` with
   `git diff docs/specs/pachinko.allium`, then restore with
   `git restore docs/specs/pachinko.allium`.
   **Stop for the maintainer** if the one-unit form fails or needs a new field. Draft the
   `TraceContext`, `Version` and `thiserror` bounds-error proposal for step 2.

   **Adversarial review** (`CONVENTIONS.md` §14, checkpoint `T70-1`, Codex Sol + Codex
   Astra, both lenses, before step 2's authorisation stop): review the trialled
   wording (`ai_tmp/t70-spec-trial.diff`) and API proposal against Decision `0033` and the base tree.
2. **Authorisation required (Stop 1):** put the three open implementation details
   (verified one-unit wording, `TraceContext` / `Version` API shape with recommended
   fallible `libpachinko` constructor, and `thiserror` wire messages plus optional
   `configuration.md` note) to the maintainer and quote the dated answers in the hand-back.
3. **Specification edit (`spec-change` skill).** Apply the confirmed one-unit wording to
   `docs/specs/pachinko.allium` (touching no Quint file) and run `just check-specs`,
   `just analyse-specs` and `just plan-spec pachinko`.
4. **Catalog rows and red-first tests (`K05`, `K10`, `K12`, `K14`).** Land the new `SNNN`
   rows in `docs/reference/testing.md` and update `SCENARIO_COUNT` in
   `double/tests/test_coverage.py` here (because `test_coverage.py` rejects untagged
   scenarios). Write deterministic failing tests in each layer that can observe them:
   - Library and double: domain scenarios 1–10 (including
     `shed_and_dead_letter_entries_retain_trace_context_until_decay` in
     `crates/libpachinko/tests/queue/decay.rs`), extended
     `HeldCopiesAgree` (`fixture.rs:694`, `invariants.py:199`) with the context-only
     negative control (`test_invariants.py:182`), `PocketRecords` contract (`K15`) and
     `thiserror` bounds unit tests (`K17`).
   - HTTP (`crates/pachinko/tests/trace_context.rs` and existing suites): the three fixed
     probe tests (`trace_context_round_trips_byte_for_byte_through_pull_and_lease_read`,
     `trace_context_held_a_deferred_b_replaced_by_c_promotes_c`,
     `trace_context_bounds_refusal_leaves_batch_unapplied`), `K05` verbatim and
     decoded-byte (`128` and `129` `\u0041`) controls, omitted `tracestate` re-publish,
     raw JSON shape fixtures (`records[n]`), batch bounds naming the first failing row
     (`row N:`), a batch whose row 1 fails its bounds and whose row 2 fails an earlier
     check (the earlier check answers),
     HTTP header ignore, refusal precedence (paired conflicting rows in both orders,
     malformed shape plus oversized payload, separate batch atomicity), uncapped
     `--max-pull-batch 1` lease recovery, lost-pull caveat and `> 128` origins batch.
   - Loadgen (`loadgen/src/client.rs`): one traced pull-reply unit fixture. It passes from
     the start, because the parser ignores fields it does not read; it guards that.
5. **Library, double, service and loadgen implementation (`rust-change` skill).** Never
   merge or cherry-pick `spike/t69-trace-propagation`. Implement `TraceContext`, `Version`,
   asserting doctests (`K16`), updated `RcRecords` `compile_fail` and zero
   context-dropping defaults (`K15`) in `crates/libpachinko` (zero new crates or effect
   traits); matching carry-through and `HeldCopiesAgree` in `double/`; and HTTP wiring in
   `crates/pachinko` (zero changes to `Cargo.toml` or `Cargo.lock`). Run `just fmt-check`,
   `just clippy`, `just test`, `just test-doc-default`, `just test-loadgen`,
   `just coverage`, `just doc`, `just effects` and `just python-double`.
6. **Handbook and changelog (`review-docs` skill).** Update `docs/reference/http-api.md`
   (wire schema, omitted `tracestate`, check order, the row a batch refusal names,
   consumer contract and batch-link policy), `docs/explanation/security-model.md`,
   `docs/reference/configuration.md` (per step 2), `docs/reference/api.md`,
   `crates/libpachinko/README.md`, `docs/explanation/architecture.md`, `double/README.md`,
   `double/SPEC-NOTES.md`, `docs/decisions/0033-distributed-tracing-context-propagation.md`
   (Status callout to `accepted, landed <YYYY-MM-DD> under .scratch/tickets/T70-trace-context-propagation.md`
   and pending prose updated), `docs/decisions/README.md` (`landed by T70 on <YYYY-MM-DD>`,
   no `not yet implemented`), and `CHANGELOG.md` (noting breaking `libpachinko` API
   changes). Run `just check-docs` and `just python-double`.
7. **Close (`project-check` skill).** Fetch `"${T70_BASE:?}"` and
   `refs/heads/spike/t69-trace-propagation:refs/remotes/origin/spike/t69-trace-propagation`
   (network, authorised; fail closed), merge or rebase onto `"${T70_BASE:?}"`, and confirm
   `T60`, `T71` and Decision `0033` remain present. Write hand-back notes while `todo`,
   run `.pixi/envs/default/bin/prek run shell-fences --files .scratch/tickets/T70-trace-context-propagation.md --verbose`
   and quote its nonzero fence count, and commit the closing candidate cleanly.

   **Adversarial review** (`CONVENTIONS.md` §14, checkpoint `T70-2`, Codex Sol + Codex
   Astra, both lenses) over the committed closing candidate before the final commit:
   verify non-empty diff against `"${T70_BASE:?}"`, no spike hunks copied, zero
   OpenTelemetry crates, no Quint edits, `K15`–`K17`, `HeldCopiesAgree` negative control,
   omitted `tracestate` re-publish, decoded-byte bounds, the row a batch refusal names,
   scenarios 1–12 pinned in their observable layers, traced `loadgen` fixture passing, and
   Decision `0033` plus `docs/decisions/README.md` landed. Apply valid fixes (re-running
   `prek run shell-fences` while `todo` if any fence changed), record `T70-2`, set
   `status: done` here and in `.scratch/tickets/README.md`, commit, run Verification at
   final `HEAD`, and quote its output with `git status --short --untracked-files=all`
   empty. **Authorisation required:** pushing and opening the PR are asked separately.

## Acceptance criteria

- `T70_BASE` exported at step 0; `T60` (`status: done`), `T71` (`status: done`) and
  Decision `0033` verified on `"${T70_BASE:?}"` at pickup and close; `just check-toolchain`
  and untouched `just check` passed as baseline.
- Step 1 trial passed (or stopped for the maintainer), `T70-1` ran before step 2, and
  step 2's answers are quoted dated in the hand-back.
- `docs/specs/pachinko.allium` states the one-unit rule with no new refusal;
  `just check-specs`, `just analyse-specs` and `just plan-spec pachinko` pass; no Quint
  file changed (`just verify-quint` gated by `just quint-needed`).
- `crates/libpachinko` and `double/` pin domain scenarios 1–10 (including
  `shed_and_dead_letter_entries_retain_trace_context_until_decay`), extend
  `HeldCopiesAgree` (`fixture.rs:694`, `invariants.py:199`) with the context-only negative
  control (`test_invariants.py:182`), satisfy `K12` and `K14`–`K17`, add zero crates or
  effect traits (`just effects`, `just test-doc-default`, `just python-double` pass), and
  every new `docs/reference/testing.md` row names both a Rust owner and a double mirror.
- `crates/pachinko/tests/trace_context.rs` and HTTP suites pass the three fixed probe
  tests plus `K05` verbatim/decoded-byte (`128` `\u0041`) controls, omitted `tracestate`
  re-publish, raw JSON shape refusals (`records[n]`), first-failing-row batch bounds
  (`row N:`) after `413 payload_too_large`, HTTP header ignore, uncapped lease recovery,
  lost-pull caveat and `> 128` origins batch.
- `loadgen/src/client.rs` carries a traced pull-reply fixture and `just test-loadgen`
  passes; zero OpenTelemetry crates exist in `Cargo.toml` or `Cargo.lock`; neither spike
  commit is an ancestor of `HEAD` or `"${T70_BASE:?}"`.
- Decision `0033`, `docs/decisions/README.md`, handbook pages and `CHANGELOG.md` are
  updated and `just check-docs` passes; `T70-1` and `T70-2` ran; `prek run shell-fences`
  ran while `todo`; Verification exited `0` at final `HEAD`; `just check` ends
  `All checks passed and the worktree is unchanged.`; worktree is clean.

## Verification

Export `T70_BASE` to the integration base ref confirmed at pickup (`origin/quint-spec`
today, or `origin/main` once merged). `just verify-quint` runs through the canonical
`just quint-needed` conditional (`CONVENTIONS.md` §11). Run with `$HOME/.cargo/bin` ahead
of `.pixi` on `PATH` (`CONVENTIONS.md` §13).

```bash
set -o pipefail
fail=0
: "${T70_BASE:?set T70_BASE to the integration base ref confirmed at pickup}"
spike_fork="b750c55"
spike_tip="46b28f1a0420888a6dcb4c06c725b4b7120fc622"
spike_expected=(
  "adf467009fe18c58e84822478acb07619cb423c5"
  "46b28f1a0420888a6dcb4c06c725b4b7120fc622"
)

mkdir -p ai_tmp || fail=1
rm -f ai_tmp/t70-just-check.txt ai_tmp/t70-just-test.txt ai_tmp/t70-base-scenarios.txt ai_tmp/t70-new-scenarios.txt ai_tmp/t70-spike-commits.txt ai_tmp/t70-0033-status.txt ai_tmp/t70-0033-joined.txt ai_tmp/t70-readme-0033.txt ai_tmp/t70-base-t60.txt ai_tmp/t70-base-t71.txt || fail=1

just check-toolchain; rc=$?; echo "check-toolchain: exit $rc"; if [ "$rc" -ne 0 ]; then fail=1; fi
just check-docs; rc=$?; echo "check-docs: exit $rc"; if [ "$rc" -ne 0 ]; then fail=1; fi
just check-specs; rc=$?; echo "check-specs: exit $rc"; if [ "$rc" -ne 0 ]; then fail=1; fi
just analyse-specs; rc=$?; echo "analyse-specs: exit $rc"; if [ "$rc" -ne 0 ]; then fail=1; fi
just plan-spec pachinko; rc=$?; echo "plan-spec: exit $rc"; if [ "$rc" -ne 0 ]; then fail=1; fi
just check-quint; rc=$?; echo "check-quint: exit $rc"; if [ "$rc" -ne 0 ]; then fail=1; fi
if v=$(just quint-needed branch "${T70_BASE:?}") && [ "$v" = "verify-quint=false" ]; then echo "verify-quint: not owed"; else just verify-quint; fi; rc=$?; echo "verify-quint: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi
just effects; rc=$?; echo "effects: exit $rc"; if [ "$rc" -ne 0 ]; then fail=1; fi

just test 2>&1 | tee ai_tmp/t70-just-test.txt; rc=$?; echo "test: exit $rc"; if [ "$rc" -ne 0 ]; then fail=1; fi
for probe_test in \
  'pachinko::trace_context trace_context_round_trips_byte_for_byte_through_pull_and_lease_read' \
  'pachinko::trace_context trace_context_held_a_deferred_b_replaced_by_c_promotes_c' \
  'pachinko::trace_context trace_context_bounds_refusal_leaves_batch_unapplied' \
  'libpachinko::queue decay::shed_and_dead_letter_entries_retain_trace_context_until_decay'
do
  grep -E -n "PASS \[[^]]*\] +(\([^)]*\) +)?${probe_test}\$" ai_tmp/t70-just-test.txt
  probe_rc=$?; echo "nextest PASS probe ${probe_test}: exit $probe_rc"
  if [ "$probe_rc" -ne 0 ]; then fail=1; fi
done

just test-doc-default; rc=$?; echo "test-doc-default: exit $rc"; if [ "$rc" -ne 0 ]; then fail=1; fi
just test-loadgen; rc=$?; echo "test-loadgen: exit $rc"; if [ "$rc" -ne 0 ]; then fail=1; fi
just python-double; rc=$?; echo "python-double: exit $rc"; if [ "$rc" -ne 0 ]; then fail=1; fi

git show "${T70_BASE:?}:docs/reference/testing.md" | awk '/^\| S[0-9]+ \|/{print $2}' >| ai_tmp/t70-base-scenarios.txt
base_ids_rc=$?; echo "read base catalog ids: exit $base_ids_rc"
if [ "$base_ids_rc" -ne 0 ] || [ ! -s ai_tmp/t70-base-scenarios.txt ]; then echo "base catalog ids nonzero: exit 1"; fail=1; fi
awk 'NR==FNR{base[$1]=1; next} /^\| S[0-9]+ \|/ && !($2 in base){print $2}' ai_tmp/t70-base-scenarios.txt docs/reference/testing.md >| ai_tmp/t70-new-scenarios.txt
cat_diff_rc=$?; echo "extract new catalog ids: exit $cat_diff_rc"
if [ "$cat_diff_rc" -ne 0 ] || [ ! -s ai_tmp/t70-new-scenarios.txt ]; then
  echo "new catalog ids nonzero: exit 1"; fail=1
else
  echo "new catalog ids nonzero: exit 0"
  while IFS= read -r sid; do
    grep -E -q "^\| ${sid} \|" docs/reference/testing.md; in_cat_rc=$?
    grep -E -q "(^|[^A-Za-z0-9_])${sid}([^A-Za-z0-9_]|\$)" double/tests/*.py; in_dbl_rc=$?
    echo "catalog id ${sid}: testing.md=$in_cat_rc double/tests=$in_dbl_rc"
    if [ "$in_cat_rc" -ne 0 ] || [ "$in_dbl_rc" -ne 0 ]; then fail=1; fi
  done < ai_tmp/t70-new-scenarios.txt
fi

frontmatter_status() {
  awk '
    BEGIN { closed = 0; seen = 0; bad = 0; val = "" }
    NR == 1 { if ($0 != "---") { bad = 1; exit 1 } next }
    $0 == "---" { closed = 1; exit 0 }
    /^status:/ {
      if (seen) { bad = 1; exit 1 }
      seen = 1; line = substr($0, 8)
      if (line !~ /^[ \t]+/) { bad = 1; exit 1 }
      sub(/^[ \t]+/, "", line); sub(/[ \t]+$/, "", line); val = line
    }
    END { if (bad || !closed || !seen) exit 1; print val; if (val != "done") exit 1 }
  ' "$1"
}

git merge-base --is-ancestor "${T70_BASE:?}^{commit}" HEAD; rc=$?; echo "base ancestor of HEAD: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi
git show "${T70_BASE:?}:.scratch/tickets/T60-record-names-and-put-route.md" >| ai_tmp/t70-base-t60.txt; rc=$?
if [ "$rc" -ne 0 ]; then echo "read T60 on base: exit $rc"; fail=1; else
  t60_status=$(frontmatter_status ai_tmp/t70-base-t60.txt); s_rc=$?
  echo "T60 status on base: '${t60_status}' (exit $s_rc, want done)"
  if [ "$s_rc" -ne 0 ] || [ "$t60_status" != "done" ]; then fail=1; fi
fi
git show "${T70_BASE:?}:.scratch/tickets/T71-review-tracing-research.md" >| ai_tmp/t70-base-t71.txt; rc=$?
if [ "$rc" -ne 0 ]; then echo "read T71 on base: exit $rc"; fail=1; else
  t71_status=$(frontmatter_status ai_tmp/t70-base-t71.txt); s_rc=$?
  echo "T71 status on base: '${t71_status}' (exit $s_rc, want done)"
  if [ "$s_rc" -ne 0 ] || [ "$t71_status" != "done" ]; then fail=1; fi
fi
git cat-file -e "${T70_BASE:?}:docs/decisions/0033-distributed-tracing-context-propagation.md"; rc=$?
echo "decision 0033 on base: exit $rc"; if [ "$rc" -ne 0 ]; then fail=1; fi

for tracing_file in Cargo.toml crates/pachinko/Cargo.toml Cargo.lock; do
  grep -F -c 'tracing' "$tracing_file"; rc=$?; echo "tracing positive control ${tracing_file}: exit $rc"
  if [ "$rc" -ne 0 ]; then fail=1; fi
done
otel_hits=$(grep -n -i 'opentelemetry' Cargo.toml crates/libpachinko/Cargo.toml crates/pachinko/Cargo.toml Cargo.lock)
otel_rc=$?; printf '%s\n' "$otel_hits"
if [ "$otel_rc" -eq 1 ] && [ -z "$otel_hits" ]; then echo "no-opentelemetry-crates: exit 0"; else echo "no-opentelemetry-crates: exit 1 (rc=$otel_rc)"; fail=1; fi

shallow=$(git rev-parse --is-shallow-repository); shallow_rc=$?
echo "shallow repository: '${shallow}' (exit $shallow_rc, want false)"
if [ "$shallow_rc" -ne 0 ] || [ "$shallow" != false ]; then fail=1; fi
git rev-list "${spike_fork}^{commit}..${spike_tip}^{commit}" >| ai_tmp/t70-spike-commits.txt; spike_list_rc=$?
echo "spike rev-list: exit $spike_list_rc"
if [ "$spike_list_rc" -ne 0 ] || [ ! -s ai_tmp/t70-spike-commits.txt ]; then fail=1; fi
for expected_sha in "${spike_expected[@]}"; do
  expected_type=$(git cat-file -t "$expected_sha"); obj_rc=$?
  if [ "$obj_rc" -ne 0 ] || [ "$expected_type" != "commit" ]; then echo "spike object ${expected_sha}: exit 1"; fail=1; fi
  grep -F -x -q "$expected_sha" ai_tmp/t70-spike-commits.txt; rc=$?; echo "spike range contains ${expected_sha}: exit $rc"
  if [ "$rc" -ne 0 ]; then fail=1; fi
done
if [ "$spike_list_rc" -eq 0 ] && [ -s ai_tmp/t70-spike-commits.txt ]; then
  while IFS= read -r spike_commit; do
    object_type=$(git cat-file -t "$spike_commit"); obj_rc=$?
    if [ "$obj_rc" -ne 0 ] || [ "$object_type" != "commit" ]; then echo "spike read ${spike_commit}: exit 1"; fail=1; continue; fi
    git merge-base --is-ancestor "$spike_commit" HEAD; h_rc=$?
    git merge-base --is-ancestor "$spike_commit" "${T70_BASE:?}^{commit}"; b_rc=$?
    echo "spike ${spike_commit} not ancestor (HEAD=$h_rc, base=$b_rc; want 1,1)"
    if [ "$h_rc" -ne 1 ] || [ "$b_rc" -ne 1 ]; then fail=1; fi
  done < ai_tmp/t70-spike-commits.txt
fi

awk '/^> \*\*Status:/{flag=1} flag{print} flag && /^$/{exit}' docs/decisions/0033-distributed-tracing-context-propagation.md \
  | sed 's/^> *//' | tr '\n' ' ' | tr -s ' ' >| ai_tmp/t70-0033-status.txt
rc=$?; printf '\n' >> ai_tmp/t70-0033-status.txt || fail=1
if [ "$rc" -ne 0 ] || [ ! -s ai_tmp/t70-0033-status.txt ]; then echo "extract 0033 status: exit 1"; fail=1; fi
grep -F -q 'Status: accepted' ai_tmp/t70-0033-status.txt; rc=$?; echo "0033 status positive control: exit $rc"; if [ "$rc" -ne 0 ]; then fail=1; fi
grep -n -i 'not yet implemented' ai_tmp/t70-0033-status.txt; rc=$?; echo "0033 status no stale pending: exit $rc (want 1)"; if [ "$rc" -ne 1 ]; then fail=1; fi
grep -E -n '^\*\*Status: accepted, landed [0-9]{4}-[0-9]{2}-[0-9]{2} under' ai_tmp/t70-0033-status.txt; rc=$?; echo "0033 landed status line: exit $rc"; if [ "$rc" -ne 0 ]; then fail=1; fi

sed 's/^> *//' docs/decisions/0033-distributed-tracing-context-propagation.md | tr '\n' ' ' | tr -s ' ' >| ai_tmp/t70-0033-joined.txt
rc=$?; printf '\n' >> ai_tmp/t70-0033-joined.txt || fail=1
if [ "$rc" -ne 0 ] || [ ! -s ai_tmp/t70-0033-joined.txt ]; then echo "join 0033 body: exit 1"; fail=1; fi
grep -F -q 'Decision 0033' ai_tmp/t70-0033-joined.txt; rc=$?; echo "0033 body positive control: exit $rc"; if [ "$rc" -ne 0 ]; then fail=1; fi
grep -n -i 'not yet implemented' ai_tmp/t70-0033-joined.txt; rc=$?; echo "0033 body no pending claims: exit $rc (want 1)"; if [ "$rc" -ne 1 ]; then fail=1; fi

awk '/^Decision 0033 /{flag=1; print; next} flag && (/^Decision [0-9]+ / || /^The next decision / || /^$/){exit} flag{print}' docs/decisions/README.md \
  | tr '\n' ' ' | tr -s ' ' >| ai_tmp/t70-readme-0033.txt
rc=$?; printf '\n' >> ai_tmp/t70-readme-0033.txt || fail=1
if [ "$rc" -ne 0 ] || [ ! -s ai_tmp/t70-readme-0033.txt ]; then echo "extract README 0033: exit 1"; fail=1; fi
grep -F -q 'Decision 0033' ai_tmp/t70-readme-0033.txt; rc=$?; echo "README 0033 positive control: exit $rc"; if [ "$rc" -ne 0 ]; then fail=1; fi
grep -n -i 'not yet implemented' ai_tmp/t70-readme-0033.txt; rc=$?; echo "README 0033 no stale pending: exit $rc (want 1)"; if [ "$rc" -ne 1 ]; then fail=1; fi
grep -E -n 'landed by T70 on [0-9]{4}-[0-9]{2}-[0-9]{2}' ai_tmp/t70-readme-0033.txt; rc=$?; echo "README 0033 landed text: exit $rc"; if [ "$rc" -ne 0 ]; then fail=1; fi

just check 2>&1 | tee ai_tmp/t70-just-check.txt; rc=$?; echo "just check: exit $rc"
last_line=$(tail -n 1 ai_tmp/t70-just-check.txt)
if [ "$rc" -eq 0 ] && [ "$last_line" = 'All checks passed and the worktree is unchanged.' ]; then echo "just check final line: exit 0"; else echo "just check final line: exit 1"; fail=1; fi
status_out=$(git status --short --untracked-files=all); status_rc=$?
if [ "$status_rc" -eq 0 ] && [ -z "$status_out" ]; then echo "worktree clean: exit 0"; else echo "worktree clean: exit 1"; fail=1; fi
echo "verification aggregate: exit $fail"
exit "$fail"
```

## Hand-back notes

A remote Gemini builder (`gemini-4-neon-xhigh`, Antigravity) wrote steps 4 to 6. The
manager (Claude Code) ran every gate quoted here locally, committed step 3, ran the
reviews and wrote these notes.

### Step 0: baseline (at `0f88174`, 2026-12-18)

- `T70_BASE=origin/quint-spec` at `0f88174`, holding `T60` (`done`), `T71` (`done`) and
  Decision `0033`.
- With `PATH="$HOME/.cargo/bin:$PATH"`: `just initialize`, `just install-allium` and
  `just check-toolchain` exit `0`. `just check` on the untouched worktree exit `0`, last
  line `All checks passed and the worktree is unchanged.`

### Step 1: the specification trial (at `0f88174` with uncommitted changes, 2026-12-18)

The one-unit form passed, so step 1's conditional Stop did not apply. With the final
wording, `just check-specs`, `just analyse-specs`, `just check-quint`,
`just python-double` and `just plan-spec pachinko` exit `0`. The plan differs from the
base's only in source offsets: 285 obligations before and after.

### Checkpoint T70-1 (2026-12-18)

Codex Sol (`gpt-6.2-sol`) and Codex Astra (`gpt-6-astra`), both lenses, on the trial and
the API proposal. Triage by a separate Claude Code subagent:
`ai_tmp/review/T70-1/verdicts.md`. 21 findings in 12 entries, 10 valid and 2 invalid.

| Entry | Verdict | Outcome |
| --- | --- | --- |
| E1 constructor callers outside Files touched | valid, high | four files added by ruling 4 |
| E2 "until it decays" contradicts `NeverRefusedForCapacity` | valid, medium | "for as long as the entry exists" |
| E3 a contract with `None` everywhere hides a dropped context | valid, medium | distinct contexts in `records/contract.rs` |
| E4 the vocabulary named a storage layout | valid, low | removed |
| E5 doctests, and a stale `RcRecords` signature | valid, low | done in step 5 |
| E6 which copy a winner replaces | valid, low | reworded |
| E7 two more specification places | valid, low | ruling 1 |
| E8 the wire helper's path | valid, low | ruling 4 |
| E9 `held_payload` named on a batch | valid, low | reworded |
| E10 keep the payload-only Python control | valid, low | both controls kept |
| E11 "only its rank and payload change" | invalid | base text; the next sentence gives the position |
| E12 shape errors and `Debug` echo values | invalid | as every existing field does, and nothing logs them |

All four reviews and the triage preferred a nested `Version` to the builder's flat fields.
A high finding was valid, so a second round ran over the fixes (Sol and Astra, both lenses
in one brief): `ai_tmp/review/T70-1-2/verdicts.md`. Nothing high. Accepted inline: required
Python fields must be keyword-only, `dataclasses.replace` keeps an old context silently,
the sentence on a first publish, the doctest list, and the vocabulary point under Open
points. Sol repeated E11; the triage verdict stands and Astra agreed with it.

### Step 2: Stop 1 rulings (maintainer, 2026-12-18)

Put by the manager through the question dialog, with a page of diagrams.

- **Wording.** "Adopt, all five places (Recommended)": `Payload`, `Publishing` and
  `Consuming`, and also the `Excludes` list and the `HeldCopiesAgree` comment.
- **Rust API.** "Nested Version (Recommended)": one `version: Version` in all seven
  carriers; the JSON replies stay flat.
- **Messages.** "Both as drafted (Recommended)": the five `TraceContextError` messages and
  the sentence in `configuration.md`.
- **Extra files.** "Allow all of them (Recommended)": in `crates/libpachinko`,
  `benches/workloads.rs`, `tests/queue/identity.rs`, `src/error.rs` and
  `src/queue/settle.rs`; `docs/project/terminology.md`; in `double/tests`, `fixtures.py`,
  `test_ack_nack.py`, `test_decay.py`, `test_inspection.py` and `test_queue.py`; and
  `crates/pachinko/src/http/trace_context.rs` for the wire helper.

### Step 4: red first (at `75ba24c`, 2026-12-18)

- `just python-double`: exit `1`, `Ran 362 tests`, `FAILED (failures=5, errors=12)`, the
  errors being the missing `TraceContext`.
- `cargo test --locked -p libpachinko --all-features --test queue --no-run`: exit `101`,
  53 errors (`TraceContext`, `Version` and the `version` field do not exist).
- `cargo test --locked -p pachinko --test trace_context`: exit `101`, `0 passed; 14
  failed`, the service answering `400` with ``unknown field `trace_context` ``.
- `just test-loadgen`: exit `0`, as the ticket expects of that fixture.
- New catalog rows `S118` to `S127`; `SCENARIO_COUNT` is `125`.

### Steps 5 and 6: green (at `11ada5b`, 2026-12-18)

- `just check` exit `0`, last line `All checks passed and the worktree is unchanged.`
- `just python-double`, `just test-loadgen`, `just check-specs` and `just analyse-specs`
  exit `0`; the plan holds the same obligations as the base.
- `just quint-needed branch origin/quint-spec`: `verify-quint=false`, so no local
  `just verify-quint` is owed.
- The `RcRecords` `compile_fail` example was checked by hand with `Arc` in place of `Rc`:
  it then compiles (`Test compiled successfully, but it's marked compile_fail`), so
  `Send + Sync` is the only reason it fails. The file was restored.
- `Cargo.toml`, `Cargo.lock` and `quint/` are unchanged.

### Checkpoint T70-2 (at `fb9bf18`, 2026-12-18)

Codex Sol (`gpt-6.2-sol`) and Codex Astra (`gpt-6-astra`), both lenses, over the committed
candidate. Triage by a separate Claude Code subagent, with mutations on a copy of the tree:
`ai_tmp/review/T70-2/verdicts.md`. 64 findings in 30 entries: 19 valid (5 medium, 14 low),
11 invalid, nothing high, so no second round was owed. No production code was found wrong.
The builder applied the fixes in `4b04602` and `40ad6bd`.

| Entry | Verdict | Outcome |
| --- | --- | --- |
| V1 the lost-pull test lost no pull | valid, medium | a new test in `src/http.rs` loses one on an active lease |
| V2 header isolation | valid, medium | valid, duplicated and invalid headers, on both routes, with and without a JSON context |
| V3 first failing row, whichever field | valid, medium | two mixed-field batches |
| V4 the HTTP deferral matrix had 2 of 12 cases | valid, medium | all 12 |
| V5 no ordinary lapse over HTTP, parking not shown | valid, medium | both added |
| V6 a batched tie against a deferred version | valid, low | added |
| V7 retention up to expiry | valid, low | checked one millisecond before and at each expiry, in both layers |
| V8 a full context in a within-lease pull | valid, low | added in all three layers |
| V9 no member cap | valid, low | a 33-member `tracestate` |
| V10 `.ok()` in the contract fixture | valid, low | asserted |
| V11 proxy variables reach the tests | valid, low | `.proxy(None)` in T70's tests |
| V12 catalog rows without their Python mirror | valid, low | named in `S118` to `S127` |
| V13 doctests on the error fields | valid, low | added |
| V14 to V17 handbook and double notes | valid, low | reworded |
| V18 quoted commands, and a `grep` option POSIX lacks | valid, low | corrected in this file |
| V19 two stale module lists | valid, low | fixed, see the ruling below |
| I1 five lines shared with the spike | invalid | the check order forces a separate size pass, shaped like the base64 pass above it; `crates/pachinko/src/http/batch.rs:85-89` equals `46b28f1`'s `:72-76` |
| I2 recovery text after a 408 | invalid for T70 | base text, under Open points |
| I3 ack consumption over HTTP | invalid | the release answers `idle`, so no record is left |
| I4 rank beside the untraced winner | invalid | at least five tests catch it |
| I5 more precedence permutations | invalid | the pairs the ticket asks for are present |
| I6 shape controls at the route | invalid | the route probe catches a positional decoder |
| I7 keys beside the 130 contexts | invalid | record order is pinned elsewhere |
| I8 a Python default on the `Publish` trigger | invalid | `K15` binds `crates/libpachinko`; stored fields are required |
| I9 wall-clock leases | invalid | as the landed suites do |
| I10 the survey and decision 0030 | invalid | dated records, still true |
| I11 the Verification block's plan and spike checks | invalid | the criteria ask no more |

**Ruling on V19 (maintainer, 2026-12-18):** "Yes, fix both in T70 (Recommended)", which
allows `docs/explanation/layering.md` and `docs/project/repository-map.md`.

The manager ran four of the surviving mutants again, on a copy of `4b04602`, with
`cargo test --offline --locked -p pachinko --lib --test trace_context`. Unmodified: exit
`0`. A lost pull applied to an active lease, every `traceparent` checked before any
`tracestate`, a lone header filling an untraced `PUT`, and a header overriding a JSON
context: exit `101` each, one failing test each, the one written for it.

### Step 7: close (2026-12-18)

- At `4b04602`: `just check` exit `0`, last line
  `All checks passed and the worktree is unchanged.`; `just python-double` exit `0`.
- `origin/quint-spec` had moved to `2ea0c5f` (`T81`). It was merged as `ba176ba` without
  conflicts and shares no file with this ticket. `spike/t69-trace-propagation` was fetched
  at `46b28f1` and never merged.
- At `ba176ba`: `just quint-needed branch origin/quint-spec` exit `0`,
  `verify-quint=false`.
- At `ba176ba` with uncommitted changes to this file, while `status: todo`,
  `.pixi/envs/default/bin/prek run shell-fences --files
  .scratch/tickets/T70-trace-context-propagation.md --verbose` exit `0`:
  `shell-fences: checked 1 fence across 1 in-scope file (0 done skipped)`.

### Verification (at `012969c`, 2026-12-18)

The block above, run with `T70_BASE=origin/quint-spec` (`2ea0c5f`), exited `0`:

- `check-toolchain`, `check-docs`, `check-specs`, `analyse-specs`, `plan-spec`,
  `check-quint`, `effects`, `test`, `test-doc-default`, `test-loadgen` and
  `python-double`: `exit 0` each.
- `verify-quint: not owed`, then `verify-quint: exit 0`.
- The four `nextest PASS probe` lines: `exit 0` each.
- `S118` to `S127`: `testing.md=0 double/tests=0` each.
- `T60 status on base: 'done'`, `T71 status on base: 'done'`, `decision 0033 on base: exit 0`.
- `no-opentelemetry-crates: exit 0`; both spike commits
  `not ancestor (HEAD=1, base=1; want 1,1)`.
- `0033 landed status line: exit 0`, `README 0033 landed text: exit 0`, and the three
  searches for stale pending text `exit 1 (want 1)`.
- `just check: exit 0`, `just check final line: exit 0`, `worktree clean: exit 0`,
  `verification aggregate: exit 0`.

The commit that adds this quote changes only this file.

## Open points

- The specification's vocabulary, and the matching rows of `docs/project/terminology.md`,
  say a superseded record and a dead letter are kept visible "until it decays", while
  `NeverRefusedForCapacity` allows earlier removal. That text predates this ticket and early
  reclamation is not built, so it is left for whoever builds it (`T70-1`, round 2).
- `docs/reference/http-api.md` says a pull answered 408 still holds its records. A pull given
  up before the owner reaches it is skipped (`crates/pachinko/src/actor.rs`), so it holds
  nothing new. That text predates this ticket (`T70-2`, I2).
- The older HTTP suites (`http`, `batch_publish`, `record_names`) still read proxy variables
  from the environment (`T70-2`, V11).
