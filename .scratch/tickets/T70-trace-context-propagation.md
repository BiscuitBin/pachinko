---
id: T70
title: "Land per-version trace_context carry-through across the specification, library, double, service, catalog and handbook (decision 0033)"
status: todo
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
untouched, checked only for JSON shape, byte length and safe ASCII characters, with no
W3C syntax parser, no broker spans, no OpenTelemetry dependency, no new effect trait and
no Quint model change.

The prior research sits in `docs/explanation/prior-art.md` ("Evidence for distributed
tracing across queues and brokers") and `.scratch/tickets/T69-distributed-tracing-research.md`.
The throwaway proof-of-concept branch `spike/t69-trace-propagation`
(`b750c55..46b28f1a0420888a6dcb4c06c725b4b7120fc622`, containing commits
`adf467009fe18c58e84822478acb07619cb423c5` and
`46b28f1a0420888a6dcb4c06c725b4b7120fc622`) is evidence only and is never merged or
cherry-picked into this branch. Nothing in this ticket reopens Decision `0033`.

### Integration base

The integration base is the remote-tracking branch the maintainer names at pickup
(`origin/quint-spec` today, or `origin/main` under `CONVENTIONS.md` §11 once
`quint-spec` merges). Step 0 exports `T70_BASE` and confirms that `T60`, `T71` and
`docs/decisions/0033-distributed-tracing-context-propagation.md` are all present on that
exact base ref before starting, and step 7 verifies them again at close.

### Adopted contract (Decision `0033`)

Every point below is settled by `docs/decisions/0033-distributed-tracing-context-propagation.md`:

1. **Wire field and JSON shape.** `trace_context` is an optional JSON object on
   `PUT /records/{*name}` and on each row of `POST /records`, carrying a required string
   `traceparent` and an optional string `tracestate`. An absent or `null` `trace_context`
   means no context. Any non-object value (including a JSON array of any length), a
   missing or non-string `traceparent`, an explicit `"tracestate": null`, or an unknown or
   duplicate key answers `400 bad_request` at deserialisation (naming serde's 0-based
   `records[n]` path on a batch) and refuses the entire batch before any row applies.
2. **Bounds and verbatim carry-through.** `traceparent` must be 1 to 128 bytes of
   printable ASCII (`0x20` to `0x7E`, space included, no horizontal tab). `tracestate`
   must be 0 to 512 bytes of printable ASCII (`0x20` to `0x7E`) and horizontal tab
   (`0x09`); the empty string is accepted because the OpenTelemetry SDK's default
   injection sends it (`T69` `K03`). W3C syntax is not checked, no entry count applies,
   and every accepted value is stored and returned byte for byte. Any value outside these
   bounds answers plain `400 bad_request` (naming 1-based `row N:` in a batch) and refuses
   the entire batch before any row applies.
3. **Check order.** Relative to each endpoint's landed check order in
   `docs/reference/http-api.md`, checks run in this order: `413 body_too_large`, JSON
   shape `400 bad_request`, `413 payload_too_large`, and then `trace_context` bounds
   `400 bad_request`. No new refusal is added to `docs/specs/pachinko.allium`.
4. **Replies and HTTP headers.** Stored `trace_context` is returned with each record by
   `POST /consumers/{consumer_id}/pull` and by uncapped `GET /consumers/{consumer_id}/lease`,
   and is omitted when absent. HTTP `traceparent`, `tracestate` and `baggage` headers are
   never read or stored, never fall back into JSON `trace_context`, and never fail a
   request when invalid or duplicated (beyond `hyper`'s own HTTP/1.1 framing rules).
5. **Specification and Quint form.** In `docs/specs/pachinko.allium`, a version's opaque
   content is defined as its payload bytes plus the optional trace context sent with them,
   so `payload` and `held_payload` carry both as one unit across every rule, including
   `SupersededRecord` and `DeadLetter`. No Quint model change is required because
   `quint/pachinko.qnt`'s `Payload` already stands for the whole opaque version content;
   an optional comment in `quint/pachinko.qnt` noting that is permitted, and
   `just quint-needed` decides whether local `just verify-quint` is owed.
6. **No spans, no OpenTelemetry dependency and no new effect trait.** Pachinko emits no
   spans, adds zero OpenTelemetry crates to `Cargo.toml` or `Cargo.lock`, and adds no new
   effect trait to `crates/libpachinko` (keeping only `Clock` and `LeaseIds`).
7. **Consumer guidance in documentation.** Handbook text states that consumers must
   extract `trace_context` against an empty context and treat failed extraction as no
   origin, and should attach the origin as a span link rather than a parent span.

### Worked scenarios to pin

Because `docs/specs/pachinko.allium` treats payload bytes and optional trace context as
one opaque unit, `just plan-spec pachinko` plans no separate trace-context obligations.
Every scenario below must therefore be pinned explicitly across `crates/libpachinko`,
`double/`, `docs/reference/testing.md` (each new `SNNN` row naming both a Rust owner and a
Python double mirror) and `crates/pachinko` HTTP tests, including the cases the `T69`
spike never ran:

1. **Publish, pull and ack across both pull rules:** `PullClaimsFrontPocket` and
   `PullWithinLease` each project the held version's `trace_context` identically; an acked
   version is consumed and kept nowhere.
2. **Queued supersede:** a higher-ranked publish replaces a queued version's
   `trace_context`, and the losing version moves to `SupersededRecord` retaining both
   `traceparent` and `tracestate` verbatim until `SupersededRecordDecays`.
3. **Deferral behind a held version (`DeferBehindHeldVersion`) and promotion:** version A
   is held with `O_A` and version B arrives deferred with `O_B`. While A stays held, lease
   reads return `O_A` and never `O_B`. When the lease ends (by ack, nack or unsettled
   supersede), A retires with `O_A` and promoted B carries only `O_B`, never `O_A`.
4. **Superseding an already-deferred version while A stays held (`K14`):** while version A
   stays held with `O_A` and B is deferred with `O_B`, version C arrives at a higher rank
   with `O_C` (and separately with no context). Version A keeps `O_A`, B is shed at once
   to `SupersededRecord` retaining `O_B`, and C becomes the deferred version with `O_C`
   (or none).
5. **Untraced winner over a traced version (`K14`):** a winning publish carrying no
   `trace_context` (`None`) clears context and never inherits the replaced or held
   version's context, tested separately for (a) queued replacement, (b) deferred
   replacement behind a held version, and (c) first deferral behind a traced held version
   (A keeps `O_A`, deferred B has `None`, promoted B has `None`).
6. **Stale arrival (`DropStalePublish`):** the stored version keeps its own context
   unchanged, and the stale arrival is shed to `SupersededRecord` (`reason = stale`)
   retaining its own `traceparent` and `tracestate` until decay.
7. **Equal-rank refusal:** a publish at the stored rank changes nothing and discards the
   incoming `trace_context` (409 `equal_rank` on `PUT /records/{*name}`, `equal_rank` row
   outcome on `POST /records`).
8. **Redelivery on release and on lapse (`RequeueUnsettledRecord`):** when an unsettled
   held version has no deferred successor, release and lapse both return it to queued with
   `O_A` immutable so the next pull receives `O_A`.
9. **Dead-lettering by release and by lapse (`K12`):** a nacked version moved to
   `DeadLetter` at lease end via `Queue::release` and via tick lapse (exercising
   `src/queue/renew.rs`'s `keep_ended`, both with and without a deferred successor) retains
   both `traceparent` and `tracestate` verbatim until `DeadLetterDecays`.
10. **Shed entry retention across all shed causes (`K12`):** `SupersededRecord` retains
    both `traceparent` and `tracestate` verbatim until `SupersededRecordDecays` for queued
    supersede, deferred supersede, unsettled-held supersede (release and lapse) and stale
    arrival.
11. **Lease read (`GET /consumers/{consumer_id}/lease`) and lost-pull caveat:** with
    `--max-pull-batch 1`, pulling multiple records across `PullClaimsFrontPocket` and
    `PullWithinLease` (with distinct contexts and one omitted context, plus ack/nack
    marks) returns the entire uncapped held set with exact contexts; and a lease read
    after a lost pull documents and verifies the existing `actor.rs` caveat (a `200` on an
    already-active lease returns that lease's held set and does not prove a skipped pull
    took effect).
12. **Mixed-context batch, HTTP headers and large batch:** `POST /records` carries distinct
    per-row contexts (including supersede within a batch, `equal_rank`, untraced rows, and
    a batch with more than 128 distinct origins pulled with `--max-pull-batch` above 128),
    while inbound HTTP `traceparent`, `tracestate` and `baggage` headers are ignored and
    never stored.

### Obligations carried from `T69`

Every engineering obligation from `T69`'s spike review applies here, adapted to Decision
`0033`:

- **`K05` (verbatim byte-for-byte round trips):** prove byte-for-byte storage and return of
  both W3C-valid values and W3C-invalid values that pass the bounds (for example
  `"not-a-traceparent"`, uppercase hex, `trace-flags` above `02`, empty `tracestate` `""`,
  whitespace-only `tracestate`, horizontal tab `\t` in `tracestate`, exact 1-byte and
  128-byte printable-ASCII `traceparent`, and exact 0-byte and 512-byte `tracestate`),
  paired with one-over and forbidden-byte failing controls (empty `traceparent` `""`,
  129-byte `traceparent`, horizontal tab `\t` in `traceparent`, 513-byte `tracestate`,
  control bytes `\u0000`, `\r`, `\n`, `\u007f` and non-ASCII UTF-8 in either field).
- **`K10` (deterministic tests):** all library, double and HTTP tests use fixed
  deterministic strings with zero dependency on environment variables or OpenTelemetry SDK
  crates.
- **`K12` (shed and dead-letter retention):** explicit library and double tests prove
  `SupersededRecord` and `DeadLetter` keep both fields verbatim until decay.
- **`K14` (supersede and untraced-winner edge cases):** explicit tests cover deferred
  supersede (C replacing B while A is held) and all three untraced-winner paths.
- **`K15` (pure `Version` struct, no context-dropping defaults):** `crates/libpachinko`
  groups a version's data (`rank`, `payload`, `trace_context`) in a pure `Version` struct
  so `PocketRecords` stays under Clippy's 5-argument limit without default methods that
  silently discard context, and `PocketRecords::supersede` returns the full losing
  `Version` (context included).
- **`K16` (doctests on every new public item):** every new or changed public type, field
  and method in `crates/libpachinko` carries an asserting doctest passing both `just test`
  and `just test-doc-default`, and `src/queue.rs`'s `RcRecords` `compile_fail` doctest is
  updated to the new `PocketRecords` signature while still failing to compile for its
  intended `Send + Sync` reason.
- **`K17` (`thiserror` bounds error enum):** `crates/pachinko`'s `trace_context` bounds
  validator returns a `thiserror` error enum mapped cleanly into `400 bad_request` (with
  1-based `row N:` in batches), never raw `String` errors.

### What exists today

Read on `origin/quint-spec` at `6bde9f7` (with `T60`, `T67`, `T68`, `T69`, `T72`, `T78`
and `T87` landed, and `T71` adding `docs/decisions/0033-distributed-tracing-context-propagation.md`):

- **Specification (`docs/specs/pachinko.allium`):** Vocabulary line 85 defines `Payload`
  as the opaque bytes a record carries. `Record` holds `rank`, `payload`, `position`,
  `status`, `held_rank`, `held_payload`, `mark`, `nacked_at` and `deferred_position`;
  `SupersededRecord` and `DeadLetter` hold `pocket`, `key`, `rank` and `payload`.
- **Quint model (`quint/pachinko.qnt`):** models queued supersede and stale shedding
  (`Payload`, `Record`, `HandedRecord`, `SupersededRecord`), and does not model dead
  letters (`QM06`), deferral or held supersede (`QM07`), lapse (`QM08`) or decay (`QM09`).
  `quint/verify.txt` sets `mutant-shards=4`, cut by `quint/costs.txt` under Decision
  `0031`, and Decision `0028` (as amended by `T68`) provides `just quint-needed` so local
  `just verify-quint` runs only when Quint inputs change.
- **Library (`crates/libpachinko/`):** `src/ids.rs` defines `Payload`, `HeldRecord` and
  `MarkedRecord`; `src/records.rs` defines `PocketRecords` (`supersede` returning
  `Option<(Rank, Payload)>`), `RecordView` and `EndedVersion`; `src/queue/types.rs`
  defines `Publication`, `SupersededRecord` and `DeadLetter`; `src/queue/renew.rs`
  defines `Queue::release` and `keep_ended`; `src/queue.rs` holds the `RcRecords`
  `compile_fail` doctest; `tests/queue/counting.rs` defines the `Counting` store.
  `Cargo.toml` has `thiserror` as its sole normal dependency and only `Clock` and
  `LeaseIds` as effect traits.
- **Python double (`double/`):** `double/pachinko_double/model.py` defines frozen
  dataclasses `Record`, `SupersededRecord` and `DeadLetter`; `double/tests/test_coverage.py`
  pins `SCENARIO_COUNT = 115`.
- **Service (`crates/pachinko/`):** `src/http.rs` and `src/http/batch.rs` serve
  `PUT /records/{*name}` (`T60`, Decision `0030`) and `POST /records`, wrapped in
  `JsonObject<T>` (`T72`), which already refuses positional JSON arrays on request bodies
  and batch rows with `400 bad_request`. Nested `trace_context` still needs an object-only
  decoder (refusing a nested JSON array and an explicit `"tracestate": null`). `T60`'s
  multi-segment `PUT` HTTP test lives in `crates/pachinko/tests/record_names.rs`
  (`valid_multi_segment_and_reserved_record_names_work_across_put_and_batch`).
- **Catalog (`docs/reference/testing.md`):** holds scenarios up to `S117` (`115` rows).
- **Load generator (`loadgen/`):** omits optional publish fields and reads pull reply JSON
  objects; compatibility is verified with `just test-loadgen`.

### Open implementation details to confirm at step 2

Step 1 trials the specification wording first, and step 2 confirms these narrow details
with the maintainer before editing code (none reopens Decision `0033`):

1. **Exact one-unit wording in `docs/specs/pachinko.allium`:** present the verified trial
   wording for the Vocabulary entry and the `Publishing` and `Consuming` surfaces, and
   confirm `just check-specs`, `just analyse-specs` and `just plan-spec pachinko` output.
   If the one-unit form does not pass or needs a new field, stop at step 1 and report to
   the maintainer before proceeding.
2. **`libpachinko` public API shape (`TraceContext` and `Version`, addressing `K15` and
   `K16`):** confirm the exact `#[non_exhaustive]` struct shapes, constructors, accessors
   and re-exports for `TraceContext` (opaque `(traceparent, Option<tracestate>)`) and
   `Version` (grouping `rank`, `payload` and `trace_context`), plus the updated fields on
   `Publication`, `HeldRecord`, `MarkedRecord`, `RecordView`, `EndedVersion`,
   `SupersededRecord` and `DeadLetter`.
3. **Exact `thiserror` error variants (`K17`) and `configuration.md` note:** confirm the
   bounds error variants and `400 bad_request` wire messages in
   `crates/pachinko/src/trace_context.rs`, and confirm whether
   `docs/reference/configuration.md` notes that the 128-byte and 512-byte trace bounds are
   fixed constants with no CLI flag.

### Risks (`CONVENTIONS.md` §13)

- **Specification moves first (`AGENTS.md` invariant 1).** Trial the one-unit wording in
  `docs/specs/pachinko.allium` at step 1 and stop if the Allium checker rejects it or
  needs a new field.
- **Toolchain shadowing (`CONVENTIONS.md` §13).** Put `$HOME/.cargo/bin` ahead of `.pixi`
  on `PATH` before `just initialize` and `just check-toolchain`.
- **Never merge or cherry-pick `spike/t69-trace-propagation`.** Verification checks that
  neither `adf467009fe18c58e84822478acb07619cb423c5` nor
  `46b28f1a0420888a6dcb4c06c725b4b7120fc622` is an ancestor of `HEAD` or `"${T70_BASE:?}"`
  and that zero OpenTelemetry crates appear in `Cargo.toml` or `Cargo.lock`.
- **Silent context loss (`K12`, `K14`, `K15`).** Use `Version` on every `PocketRecords`
  write method with no context-dropping defaults, return the full losing `Version` from
  `supersede`, and preserve held context in `src/queue/renew.rs`'s `keep_ended`.
- **Nested `trace_context` shape decoding.** `T72`'s `JsonObject<T>` covers request bodies
  and batch rows, not a nested `trace_context` field. A derived serde struct accepts a
  JSON array as positional fields and a derived `Option<String>` reads `"tracestate": null`
  as absent; wrap `trace_context` in a map-only `Deserialize` decoder (reusing or
  mirroring `JsonObject<T>`) that also explicitly refuses `"tracestate": null`.
- **Refusal precedence.** Put only JSON shape in `Deserialize` and run the length and
  character bounds check after `413 payload_too_large` so a bounds failure never outranks
  `413 too_many_rows`, base64 decode or `413 payload_too_large`.
- **No separate `plan-spec` trace obligations.** Because payload and trace context are one
  unit in the specification, untested lifecycle paths can silently drop context unless the
  worked scenarios above are pinned in Rust, the Python double and the catalog.
- **Effects boundary, dependencies and coverage.** Zero new crates, zero new effect traits
  (`just effects` passes), line coverage stays at or above 90%, and every new public item
  has an asserting doctest (`K16`).
- **`lychee`, `typos` and `shell-fences`.** Keep paths as code spans in tickets, use POSIX
  `grep`/`awk` in shell fences, and keep the canonical `just quint-needed` conditional.

## Goal

Decision `0033` is landed end to end across `docs/specs/pachinko.allium`,
`crates/libpachinko`, `double/`, `crates/pachinko`, the scenario catalog and the handbook.
Each record version carries an optional `trace_context` object (`traceparent` 1 to 128
bytes of printable ASCII `0x20` to `0x7E`, optional `tracestate` 0 to 512 bytes of
printable ASCII `0x20` to `0x7E` and horizontal tab `0x09`), stored and returned byte for
byte with no W3C syntax check, isolated between held and deferred versions, cleared when a
winning publish omits it, immutable across requeue, and retained on `SupersededRecord` and
`DeadLetter` until decay or early reclaim. On HTTP, origin travels only in JSON bodies on
`PUT /records/{*name}` and `POST /records` and returns on `pull` and uncapped
`GET /consumers/{consumer_id}/lease`; HTTP `traceparent`, `tracestate` and `baggage`
headers are ignored; JSON shape is checked at deserialisation and bounds are checked after
`413 payload_too_large`, answering `400 bad_request` (refusing an entire batch before any
row applies), with no new specification refusal, no Quint model change, no service-side
spans and zero OpenTelemetry dependencies.

## Non-goals

- No W3C Trace Context syntax parser, no 32-member `tracestate` limit, and no normalisation
  or silent truncation of carried values.
- No Quint model change (`Payload` already stands for the whole opaque version content; a
  clarifying comment in `quint/pachinko.qnt` is optional).
- No service-side OpenTelemetry spans, no OpenTelemetry crate in `Cargo.toml` or
  `Cargo.lock`, and no new effect trait in `crates/libpachinko`.
- No HTTP `traceparent`, `tracestate` or `baggage` header reading, fallback or merge.
- No new named refusal in `docs/specs/pachinko.allium`, no cap on
  `GET /consumers/{consumer_id}/lease`, no shed HTTP route (`T39` stays deferred), and no
  merging or cherry-picking of `spike/t69-trace-propagation`.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `docs/specs/pachinko.allium` | shared, own lines | One-unit opaque content wording in Vocabulary (`Payload`) and `Publishing` / `Consuming` surfaces; no new fields and no new refusal |
| `quint/pachinko.qnt` | shared, own lines, optional | Optional comment only noting `Payload` stands for the whole opaque version content (no model change) |
| `crates/libpachinko/src/ids.rs`, `src/trace_context.rs` (optional), `src/lib.rs`, `src/queue.rs`, `src/queue/types.rs`, `src/queue/renew.rs`, `src/records.rs`, `src/records/memory.rs`, `src/records/contract.rs`, `src/queue/publish.rs`, `src/queue/pull.rs`, `src/queue/pockets.rs`, `src/queue/shed.rs`, `src/queue/expiry.rs`, `src/queue/inspect.rs` | new / shared, own lines | Pure `TraceContext` and `Version` `#[non_exhaustive]` value structs with asserting doctests (`K16`); `PocketRecords` taking `Version` with zero context-dropping defaults (`K15`) and `supersede` returning the full losing `Version`; updated `RcRecords` `compile_fail` doctest; context carried through `Publication`, `HeldRecord`, `MarkedRecord`, `RecordView`, `EndedVersion`, `SupersededRecord`, `DeadLetter` and `keep_ended` |
| `crates/libpachinko/tests/records_contract.rs`, `tests/queue/counting.rs`, `tests/queue/publish.rs`, `pull.rs`, `lease.rs`, `settle.rs`, `expiry.rs`, `decay.rs`, `invariants.rs`, `fixture.rs`, `walk.rs`, `walk/model.rs` | shared, own lines | Updated `Counting` store and deterministic tests (`K10`) pinning all twelve worked scenarios, `K12`, `K14` and `K15` |
| `crates/pachinko/src/trace_context.rs`, `src/lib.rs`, `src/http.rs`, `src/http/batch.rs`, `src/http/lease_read.rs`, `src/actor.rs` | new / shared, own lines | `thiserror` bounds error enum (`K17`) checking `traceparent` (1 to 128 bytes printable ASCII `0x20`–`0x7E`) and `tracestate` (0 to 512 bytes printable ASCII `0x20`–`0x7E` and `0x09`); object-only nested `trace_context` decoder refusing arrays, missing `traceparent`, explicit `"tracestate": null`, and unknown or duplicate keys; route check after `413 payload_too_large`; JSON-only origin; uncapped lease read |
| `crates/pachinko/tests/http.rs`, `tests/batch_publish.rs` | shared, own lines | Raw JSON fixtures on `PUT /records/{*name}` and `POST /records`, `K05` verbatim round trips (including W3C-invalid values and boundary controls), HTTP header ignore, refusal precedence (paired conflicting rows in both orders, malformed shape plus oversized payload, separate batch atomicity), uncapped `--max-pull-batch 1` lease recovery, lost-pull caveat test, and `> 128` distinct-origins batch |
| `double/pachinko_double/model.py`, `publish.py`, `pull.py`, `lease_end.py`, `consuming.py`, `queue.py`, `invariants.py`, `inspection.py`, `__init__.py` | shared, own lines | Frozen `TraceContext` dataclass and per-version carry-through matching the library and worked scenarios |
| `double/tests/test_publish.py`, `test_pull.py`, `test_deferral.py`, `test_lease_end.py`, `test_endings.py`, `test_expiry.py`, `test_invariants.py`, `test_interface.py`, `test_coverage.py`, `double/README.md`, `double/SPEC-NOTES.md` | shared, own lines | Mirror every new catalog scenario, update `SCENARIO_COUNT`, `double/README.md` and `double/SPEC-NOTES.md` |
| `docs/reference/http-api.md`, `docs/explanation/security-model.md`, `docs/reference/configuration.md`, `docs/reference/testing.md`, `docs/reference/api.md`, `docs/explanation/architecture.md`, `docs/decisions/0033-distributed-tracing-context-propagation.md`, `docs/decisions/README.md`, `crates/libpachinko/README.md`, `CHANGELOG.md` | shared, own lines | Wire contract and check-order updates, security limits (caller-asserted origins, unbounded memory, uncapped lease read, no baggage), optional fixed-constants note in `configuration.md`, new `SNNN` catalog rows (Rust owner plus Python double mirror), `libpachinko` API docs, updated landed status in `0033` and `docs/decisions/README.md`, and `Unreleased` changelog entries |
| `.scratch/tickets/README.md` | shared, own lines | `T70`'s Status cell |
| `.scratch/tickets/T70-trace-context-propagation.md` | ticket | `status:` and hand-back notes |

## Steps

**Adversarial review models (`CONVENTIONS.md` §14):** at every **Adversarial review**
checkpoint (`T70-1`, `T70-2`), run Codex Sol (`gpt-6.2-sol`) and Codex Astra
(`gpt-6-astra`), each on both lenses (`conformance` and `breakage`), read-only, with
separate triage (unless the maintainer names other models on the day).

0. **Worktree, base check, toolchain check and baseline.** Confirm the integration base
   ref named at pickup (`origin/quint-spec` today, or `origin/main` once merged) and
   `export T70_BASE="<confirmed-base-ref>"`. Fetch that exact ref (network, authorised)
   and verify on `"${T70_BASE:?}"` that `T60` (`status: done`), `T71` (`status: done`),
   and `docs/decisions/0033-distributed-tracing-context-propagation.md` are present (stop
   and report if any is missing). Create `ticket/t70-trace-context-propagation` in its own
   worktree from `"${T70_BASE:?}"`, put `$HOME/.cargo/bin` ahead of `.pixi` on `PATH`, run
   `just initialize` (network, authorised) and `just check-toolchain`, run `T60`'s
   multi-segment `PUT` test
   (`INSTA_UPDATE=no cargo test --locked -p pachinko --all-features --test record_names -- --exact valid_multi_segment_and_reserved_record_names_work_across_put_and_batch`),
   and run `just check` untouched, quoting its last line as the baseline.
1. **Trial the one-unit specification wording (`plan-change` skill).** Read
   `docs/decisions/0033-distributed-tracing-context-propagation.md`,
   `docs/specs/pachinko.allium`, `docs/reference/http-api.md`, `docs/reference/testing.md`
   (recording the next free `SNNN` IDs), `crates/libpachinko/`, `crates/pachinko/` and
   `double/`. Run `just plan-spec pachinko` and save the before list. Trial the candidate
   one-unit wording in `docs/specs/pachinko.allium` (stating in the Vocabulary entry and
   `Publishing`/`Consuming` surfaces that a version's opaque content is its payload bytes
   plus the optional trace context sent with them) through `just check-specs`,
   `just analyse-specs` and `just plan-spec pachinko`, then restore the file with
   `git restore docs/specs/pachinko.allium`. **Stop for the maintainer** if the one-unit
   form does not pass `just check-specs` / `just analyse-specs` or needs a new field.
2. **Authorisation required (Stop 1):** put the three open implementation details
   (verified one-unit specification wording, `libpachinko` `TraceContext`/`Version` API
   shape, and `thiserror` bounds error variants plus optional `configuration.md` note) to
   the maintainer and quote the dated answers in the hand-back.
3. **Specification edit (`spec-change` skill).** Apply the confirmed one-unit wording to
   `docs/specs/pachinko.allium` (and, if desired, a comment in `quint/pachinko.qnt` noting
   `Payload` stands for the whole opaque content). Run `just check-specs`,
   `just analyse-specs` and `just plan-spec pachinko`.

   **Adversarial review** (`CONVENTIONS.md` §14, checkpoint `T70-1`, Codex Sol + Codex
   Astra, both lenses): over the specification diff and design plan before writing code.
4. **Red-first tests across library, double and HTTP (`K05`, `K10`, `K12`, `K14`).** Write
   failing deterministic tests covering every one of the twelve worked scenarios above,
   all `K05` verbatim byte-for-byte round trips (including W3C-invalid values, empty
   `tracestate`, exact bounds and one-over / forbidden-byte controls), raw JSON shape
   fixtures on both `PUT /records/{*name}` and `POST /records` (nested arrays of every
   length, missing `traceparent`, explicit `"tracestate": null`, unknown and duplicate
   keys), HTTP header ignore, refusal precedence (paired conflicting rows in both orders,
   malformed shape plus oversized payload, separate batch atomicity), `PocketRecords`
   contract tests (`K15`), and `thiserror` bounds unit tests (`K17`).
5. **Library, double and service implementation (`rust-change` skill).** Never merge or
   cherry-pick `spike/t69-trace-propagation`. Implement `TraceContext` and `Version` in
   `crates/libpachinko` (`#[non_exhaustive]`, `Send + Sync + 'static`, `Clone`, `Debug`,
   `PartialEq`, `Eq`, `Hash`, asserting doctests on every new public item [`K16`], updated
   `RcRecords` `compile_fail` doctest, zero context-dropping defaults [`K15`], zero new
   crates or effect traits). Implement matching carry-through in `double/`. Implement
   `crates/pachinko/src/trace_context.rs` (`thiserror` bounds enum [`K17`]) and wire
   `PUT /records/{*name}`, `POST /records`, `pull`, `lease_read` and `actor.rs` with zero
   changes to `Cargo.toml` or `Cargo.lock`. Run `just fmt-check`, `just clippy`,
   `just test`, `just test-doc-default`, `just test-loadgen`, `just coverage`, `just doc`,
   `just effects` and `just python-double`.
6. **Handbook, catalog and changelog (`review-docs` skill).** Update
   `docs/reference/http-api.md`, `docs/explanation/security-model.md`,
   `docs/reference/configuration.md` (as settled at step 2), `docs/reference/testing.md`
   (each new `SNNN` row naming both a Rust owner and a Python double mirror) and
   `double/tests/test_coverage.py` (`SCENARIO_COUNT`), `docs/reference/api.md`,
   `crates/libpachinko/README.md`, `docs/explanation/architecture.md`, `double/README.md`,
   `double/SPEC-NOTES.md`, `docs/decisions/0033-distributed-tracing-context-propagation.md`
   (Status callout updated to `accepted, landed <YYYY-MM-DD> under .scratch/tickets/T70-trace-context-propagation.md`
   and pending prose updated), `docs/decisions/README.md` (Decision `0033` paragraph
   updated to `landed by T70 on <YYYY-MM-DD>` with `not yet implemented` removed), and
   `CHANGELOG.md` (both `Unreleased` sections, noting breaking `libpachinko` public API
   changes). Run `just check-docs` and `just python-double`.
7. **Close (`project-check` skill).**
   - Fetch `"${T70_BASE:?}"` AND
     `refs/heads/spike/t69-trace-propagation:refs/remotes/origin/spike/t69-trace-propagation`
     (network, authorised; fail closed on error), merge or rebase onto `"${T70_BASE:?}"`,
     and confirm `T60`, `T71` and Decision `0033` remain present on `"${T70_BASE:?}"`.
   - Write hand-back notes while still `status: todo`, run
     `prek run shell-fences --files .scratch/tickets/T70-trace-context-propagation.md` and
     quote its nonzero fence count, then commit the closing candidate with a clean
     worktree.
   - **Adversarial review** (`CONVENTIONS.md` §14, checkpoint `T70-2`, Codex Sol + Codex
     Astra, both lenses) over the committed closing candidate before the final commit.
     Verify: non-empty diff against `"${T70_BASE:?}"` with no spike hunks copied and zero
     OpenTelemetry crates; no context-dropping `PocketRecords` defaults and `supersede`
     returning the full losing `Version`; asserting doctests and `RcRecords` `compile_fail`
     intact; nested `trace_context` array and `"tracestate": null` refused `400`; bounds
     checked after `413 payload_too_large`; W3C-invalid bounded strings round-tripped byte
     for byte; all twelve worked scenarios pinned in Rust, double and catalog; and
     Decision `0033` plus `docs/decisions/README.md` updated to landed.
   - Apply valid findings (re-running `prek run shell-fences` while `todo` if any fence
     changed), record `T70-2` verdicts, set `status: done` here and in
     `.scratch/tickets/README.md`, commit, run Verification at that final `HEAD`, and quote
     its output with `git status --short --untracked-files=all` empty.
   - **Authorisation required:** pushing and opening the pull request are each asked for
     separately.

## Acceptance criteria

- `T70_BASE` was exported at step 0; `T60` (`status: done` and multi-segment `PUT` test
  passing), `T71` (`status: done`) and
  `docs/decisions/0033-distributed-tracing-context-propagation.md` were verified on
  `"${T70_BASE:?}"` at pickup and close; and `just check-toolchain` and untouched
  `just check` passed as baseline.
- Step 1's specification trial passed `just check-specs` and `just analyse-specs` (or
  stopped for the maintainer), and step 2's answers are quoted dated in the hand-back.
- `docs/specs/pachinko.allium` states the one-unit opaque content rule with no new
  refusal; `just check-specs`, `just analyse-specs` and `just plan-spec pachinko` pass.
- No Quint model change was introduced, and `just verify-quint` was gated by
  `just quint-needed` per `CONVENTIONS.md` §11.
- `crates/libpachinko` uses `#[non_exhaustive]` `TraceContext` and `Version` structs with
  zero context-dropping `PocketRecords` defaults (`K15`), asserting doctests on every new
  public item (`K16`, passing `just test-doc-default`), updated `RcRecords` `compile_fail`
  doctest, zero new dependencies or effect traits (`just effects` passes), and tests
  covering all twelve worked scenarios, `K12` and `K14`.
- `double/` mirrors the behaviour and passes `just python-double` with updated
  `SCENARIO_COUNT`, and every new `docs/reference/testing.md` row names both a Rust owner
  and a Python double mirror.
- `crates/pachinko` uses a `thiserror` bounds error enum (`K17`), refuses nested
  `trace_context` arrays, missing `traceparent`, explicit `"tracestate": null`, unknown
  and duplicate keys at deserialisation (`400`), checks bounds after
  `413 payload_too_large` (`traceparent` 1 to 128 bytes `0x20`–`0x7E`; `tracestate` 0 to
  512 bytes `0x20`–`0x7E` and `0x09`), round-trips W3C-invalid bounded values byte for
  byte (`K05`), ignores HTTP trace and baggage headers, keeps `GET /consumers/{consumer_id}/lease`
  uncapped, and passes `just test-loadgen`.
- Zero OpenTelemetry crates appear in `Cargo.toml` or `Cargo.lock`, and neither spike
  commit (`adf467009fe18c58e84822478acb07619cb423c5`,
  `46b28f1a0420888a6dcb4c06c725b4b7120fc622`) is an ancestor of `HEAD` or `"${T70_BASE:?}"`.
- Decision `0033`, `docs/decisions/README.md`, the handbook pages and `CHANGELOG.md` are
  updated and `just check-docs` passes.
- Both §14 adversarial reviews (`T70-1`, `T70-2`) ran, `prek run shell-fences` ran while
  `todo`, Verification exited `0` at final `HEAD`, `just check` ends
  `All checks passed and the worktree is unchanged.`, and
  `git status --short --untracked-files=all` is empty.

## Verification

Export `T70_BASE` to the integration base ref confirmed at pickup (`origin/quint-spec`
today, or `origin/main` once merged). `just verify-quint` runs through the canonical
`just quint-needed` conditional of `CONVENTIONS.md` §11. Run with `$HOME/.cargo/bin`
ahead of `.pixi` on `PATH` per `CONVENTIONS.md` §13.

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

mkdir -p ai_tmp; rc=$?; echo "mkdir ai_tmp: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi
rm -f ai_tmp/t70-just-check.txt ai_tmp/t70-spike-commits.txt ai_tmp/t70-0033-status.txt ai_tmp/t70-readme-0033.txt ai_tmp/t70-base-t60.txt ai_tmp/t70-base-t71.txt ai_tmp/t70-t60-put-test.txt
rc=$?; echo "rm scratch: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi

just check-toolchain; rc=$?; echo "check-toolchain: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi
just check-docs; rc=$?; echo "check-docs: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi
just check-specs; rc=$?; echo "check-specs: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi
just analyse-specs; rc=$?; echo "analyse-specs: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi
just plan-spec pachinko; rc=$?; echo "plan-spec: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi
just check-quint; rc=$?; echo "check-quint: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi
if v=$(just quint-needed branch "${T70_BASE:?}") && [ "$v" = "verify-quint=false" ]; then echo "verify-quint: not owed"; else just verify-quint; fi; rc=$?; echo "verify-quint: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi
just effects; rc=$?; echo "effects: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi
just test; rc=$?; echo "test: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi
just test-doc-default; rc=$?; echo "test-doc-default: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi
just test-loadgen; rc=$?; echo "test-loadgen: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi
just python-double; rc=$?; echo "python-double: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi

frontmatter_status() {
  awk '
    BEGIN { closed = 0; seen = 0; bad = 0; val = "" }
    NR == 1 { if ($0 != "---") { bad = 1; exit 1 } next }
    $0 == "---" { closed = 1; exit 0 }
    /^status:/ {
      if (seen) { bad = 1; exit 1 }
      seen = 1
      line = substr($0, 8)
      if (line !~ /^[ \t]+/) { bad = 1; exit 1 }
      sub(/^[ \t]+/, "", line)
      sub(/[ \t]+$/, "", line)
      val = line
    }
    END {
      if (bad || !closed || !seen) exit 1
      print val
      if (val != "done") exit 1
    }
  ' "$1"
}

git merge-base --is-ancestor "${T70_BASE:?}^{commit}" HEAD
base_head_rc=$?; echo "base ancestor of HEAD (${T70_BASE:?}): exit $base_head_rc"
if [ "$base_head_rc" -ne 0 ]; then fail=1; fi
git show "${T70_BASE:?}:.scratch/tickets/T60-record-names-and-put-route.md" >| ai_tmp/t70-base-t60.txt
t60_show_rc=$?; echo "read T60 on base: exit $t60_show_rc"
if [ "$t60_show_rc" -ne 0 ]; then
  fail=1
else
  t60_status=$(frontmatter_status ai_tmp/t70-base-t60.txt)
  t60_status_rc=$?; echo "T60 status on base: '${t60_status}' (exit $t60_status_rc, want done)"
  if [ "$t60_status_rc" -ne 0 ] || [ "$t60_status" != "done" ]; then fail=1; fi
fi
INSTA_UPDATE=no cargo test --locked -p pachinko --all-features --test record_names -- --exact valid_multi_segment_and_reserved_record_names_work_across_put_and_batch 2>&1 | tee ai_tmp/t70-t60-put-test.txt
put_test_rc=$?; echo "T60 multi-segment PUT test run: exit $put_test_rc"
grep -E -n 'test result: ok\. 1 passed; 0 failed; 0 ignored;' ai_tmp/t70-t60-put-test.txt
put_passed_rc=$?; echo "T60 multi-segment PUT test passed: exit $put_passed_rc"
if [ "$put_test_rc" -ne 0 ] || [ "$put_passed_rc" -ne 0 ]; then fail=1; fi

git show "${T70_BASE:?}:.scratch/tickets/T71-review-tracing-research.md" >| ai_tmp/t70-base-t71.txt
t71_show_rc=$?; echo "read T71 on base: exit $t71_show_rc"
if [ "$t71_show_rc" -ne 0 ]; then
  fail=1
else
  t71_status=$(frontmatter_status ai_tmp/t70-base-t71.txt)
  t71_status_rc=$?; echo "T71 status on base: '${t71_status}' (exit $t71_status_rc, want done)"
  if [ "$t71_status_rc" -ne 0 ] || [ "$t71_status" != "done" ]; then fail=1; fi
fi
git cat-file -e "${T70_BASE:?}:docs/decisions/0033-distributed-tracing-context-propagation.md"
decision_0033_on_base_rc=$?; echo "decision 0033 on base: exit $decision_0033_on_base_rc"
if [ "$decision_0033_on_base_rc" -ne 0 ]; then fail=1; fi

for tracing_file in Cargo.toml crates/pachinko/Cargo.toml Cargo.lock; do
  grep -F -c 'tracing' "$tracing_file"
  rc=$?; echo "tracing positive control ${tracing_file}: exit $rc"
  if [ "$rc" -ne 0 ]; then fail=1; fi
done
otel_hits=$(grep -n -i 'opentelemetry' Cargo.toml crates/libpachinko/Cargo.toml crates/pachinko/Cargo.toml Cargo.lock)
otel_rc=$?
printf '%s\n' "$otel_hits"
if [ "$otel_rc" -eq 1 ] && [ -z "$otel_hits" ]; then
  echo "no-opentelemetry-crates: exit 0"
else
  echo "no-opentelemetry-crates: exit 1 (rc=$otel_rc)"
  fail=1
fi

shallow=$(git rev-parse --is-shallow-repository)
shallow_rc=$?; echo "shallow repository: '${shallow}' (exit $shallow_rc, want false)"
if [ "$shallow_rc" -ne 0 ] || [ "$shallow" != false ]; then fail=1; fi
git rev-list "${spike_fork}^{commit}..${spike_tip}^{commit}" >| ai_tmp/t70-spike-commits.txt
spike_list_rc=$?; echo "spike rev-list: exit $spike_list_rc"
if [ "$spike_list_rc" -ne 0 ] || [ ! -s ai_tmp/t70-spike-commits.txt ]; then fail=1; fi
for expected_sha in "${spike_expected[@]}"; do
  expected_type=$(git cat-file -t "$expected_sha")
  expected_object_rc=$?
  if [ "$expected_object_rc" -ne 0 ] || [ "$expected_type" != "commit" ]; then
    echo "spike expected object ${expected_sha}: exit 1 (rc=$expected_object_rc, type=$expected_type)"
    fail=1
  fi
  grep -F -x -q "$expected_sha" ai_tmp/t70-spike-commits.txt
  expected_rc=$?; echo "spike range contains ${expected_sha}: exit $expected_rc"
  if [ "$expected_rc" -ne 0 ]; then fail=1; fi
done
if [ "$spike_list_rc" -eq 0 ] && [ -s ai_tmp/t70-spike-commits.txt ]; then
  while IFS= read -r spike_commit; do
    object_type=$(git cat-file -t "$spike_commit")
    object_rc=$?
    if [ "$object_rc" -ne 0 ] || [ "$object_type" != "commit" ]; then
      echo "spike object read ${spike_commit}: exit 1 (rc=$object_rc, type=$object_type)"
      fail=1
      continue
    fi
    git merge-base --is-ancestor "$spike_commit" HEAD
    head_ancestor_rc=$?
    if [ "$head_ancestor_rc" -eq 1 ]; then
      echo "spike ${spike_commit} not ancestor of HEAD: exit 0"
    else
      echo "spike ${spike_commit} not ancestor of HEAD: exit 1 (rc=$head_ancestor_rc)"
      fail=1
    fi
    git merge-base --is-ancestor "$spike_commit" "${T70_BASE:?}^{commit}"
    base_ancestor_rc=$?
    if [ "$base_ancestor_rc" -eq 1 ]; then
      echo "spike ${spike_commit} not ancestor of base: exit 0"
    else
      echo "spike ${spike_commit} not ancestor of base: exit 1 (rc=$base_ancestor_rc)"
      fail=1
    fi
  done < ai_tmp/t70-spike-commits.txt
fi

awk '/^> \*\*Status:/{flag=1} flag{print} flag && /^$/{exit}' docs/decisions/0033-distributed-tracing-context-propagation.md >| ai_tmp/t70-0033-status.txt
awk_0033_rc=$?; echo "extract Decision 0033 status callout: exit $awk_0033_rc"
if [ "$awk_0033_rc" -ne 0 ] || [ ! -s ai_tmp/t70-0033-status.txt ]; then fail=1; fi
grep -n -i 'not yet implemented' ai_tmp/t70-0033-status.txt
stale_0033_rc=$?; echo "decision 0033 status no stale not-yet-implemented: exit $stale_0033_rc (want 1)"
if [ "$stale_0033_rc" -ne 1 ]; then fail=1; fi
grep -E -n '^> \*\*Status: accepted, landed [0-9]{4}-[0-9]{2}-[0-9]{2} under' ai_tmp/t70-0033-status.txt
status_0033_rc=$?; echo "decision 0033 landed status line: exit $status_0033_rc"
if [ "$status_0033_rc" -ne 0 ]; then fail=1; fi

awk '/^Decision 0033 /{flag=1; print; next} flag && (/^Decision [0-9]+ / || /^The next decision / || /^$/){exit} flag{print}' docs/decisions/README.md >| ai_tmp/t70-readme-0033.txt
readme_awk_rc=$?; echo "extract Decision 0033 text from decisions README: exit $readme_awk_rc"
if [ "$readme_awk_rc" -ne 0 ] || [ ! -s ai_tmp/t70-readme-0033.txt ]; then fail=1; fi
grep -n -i 'not yet implemented' ai_tmp/t70-readme-0033.txt
readme_stale_rc=$?; echo "decisions README 0033 no stale not-yet-implemented: exit $readme_stale_rc (want 1)"
if [ "$readme_stale_rc" -ne 1 ]; then fail=1; fi
grep -E -n 'landed by T70 on [0-9]{4}-[0-9]{2}-[0-9]{2}' ai_tmp/t70-readme-0033.txt
readme_landed_rc=$?; echo "decisions README 0033 landed status text: exit $readme_landed_rc"
if [ "$readme_landed_rc" -ne 0 ]; then fail=1; fi

grep -n -i 'not yet implemented' docs/decisions/0033-distributed-tracing-context-propagation.md
pending_rc=$?; echo "no pending T70 claims in 0033: exit $pending_rc (want 1)"
if [ "$pending_rc" -ne 1 ]; then fail=1; fi

just check 2>&1 | tee ai_tmp/t70-just-check.txt; rc=$?; echo "just check: exit $rc"
last_line=$(tail -n 1 ai_tmp/t70-just-check.txt)
if [ "$rc" -eq 0 ] && [ "$last_line" = 'All checks passed and the worktree is unchanged.' ]; then
  echo "just check final line: exit 0"
else
  echo "just check final line: exit 1"
  fail=1
fi
status_out=$(git status --short --untracked-files=all)
status_rc=$?
if [ "$status_rc" -eq 0 ] && [ -z "$status_out" ]; then
  echo "worktree clean: exit 0"
else
  echo "worktree clean: exit 1"
  fail=1
fi
echo "verification aggregate: exit $fail"
exit "$fail"
```

## Hand-back notes

## Open points

- **One-unit specification wording:** trialled at step 1 against `just check-specs`,
  `just analyse-specs` and `just plan-spec pachinko`, and confirmed at step 2 (stopping at
  step 1 if the one-unit form does not pass or requires a new field).
- **`libpachinko` `TraceContext` and `Version` public API shape (`K15`, `K16`):**
  confirmed at step 2.
- **`thiserror` bounds error variants (`K17`) and optional `docs/reference/configuration.md`
  fixed-constants note:** confirmed at step 2.
