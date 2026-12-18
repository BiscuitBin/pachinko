---
id: T70
title: "Land per-version W3C trace_context propagation (Option C) across the specification, Quint model, library, double, service, catalog and handbook (draft, held for T71)"
status: todo
depends_on: [T60, T71]
parallel_with: []
branch: ticket/t70-trace-context-propagation
estimated_size: L
---

# T70: Land per-version W3C `trace_context` propagation (Option C) across the specification, Quint model, library, double, service, catalog and handbook (draft, held for T71)

## Context

**DRAFT on hold (2026-12-15):** this ticket is a draft on hold. Its design comes from
`T69`'s 2026-12-12 and 2026-12-15 answers, which `.scratch/tickets/T71-review-tracing-research.md`
reviews before any design is adopted.
`docs/decisions/0033-distributed-tracing-context-propagation.md` and
`docs/explanation/distributed-tracing.md` do **not** exist today (both were withdrawn from
`T69` on 2026-12-15 and remain readable at `1bdc169` for `T71`'s review). `T71` writes
them if it adopts the design, and `T70` starts only after `T71` and `T60` have merged,
revised to whatever `T71` decides. Below, "Decision `0033`" means the record `T71` would
write. If `T71` adopts a design without one of the two documents, its revision of this
ticket drops the checks that require it.

`.scratch/tickets/T69-distributed-tracing-research.md` researched distributed trace propagation
across six primary standards and fifteen split queues and brokers
(`docs/explanation/prior-art.md`, "Evidence for distributed tracing across queues and
brokers"), drafted an options analysis (withdrawn on 2026-12-15; readable at
`1bdc169:docs/explanation/distributed-tracing.md`), and proved end-to-end propagation in a
throwaway Option C spike on `spike/t69-trace-propagation` (forked at `b750c55`, containing
commits `adf467009fe18c58e84822478acb07619cb423c5` and
`46b28f1a0420888a6dcb4c06c725b4b7120fc622`). The maintainer's 2026-12-12 Stop 4 and
2026-12-15 answers in `T69`'s hand-back are input to `T71`, not settled decisions.

Today `docs/specs/pachinko.allium` gives a `Record`, `SupersededRecord` and `DeadLetter`
no trace-context field; `crates/libpachinko` carries no trace context on `Publication`,
`HeldRecord`, `MarkedRecord`, `RecordView`, `EndedVersion`, `SupersededRecord` or
`DeadLetter`; `double/` models no trace context; and `crates/pachinko` refuses any
unknown JSON field (`#[serde(deny_unknown_fields)]`, `T54`) with `400 bad_request` and
extracts no trace header.

Once `T71` adopts a decision record (`docs/decisions/0033-distributed-tracing-context-propagation.md`
if `0033` remains free) and revises this ticket to match, nothing in this ticket reopens
that decision. The throwaway branch `spike/t69-trace-propagation`
(`b750c55..46b28f1a0420888a6dcb4c06c725b4b7120fc622`) is **evidence only** and is **never
merged or cherry-picked** into this ticket's branch. Where a narrow implementation detail
is left open by the adopted decision record, step 2 puts it to the maintainer before
editing the specification or code, and never guesses.

### Integration base

The integration base is the remote-tracking branch the maintainer names at pickup
(`origin/quint-spec` today, matching `T60` and `T71`), with `origin/main` as the default
under `CONVENTIONS.md` §11 once `quint-spec` merges. Step 0 verifies that `T60`, `T71`,
`docs/decisions/0033-distributed-tracing-context-propagation.md` and
`docs/explanation/distributed-tracing.md` are all present on that exact base ref before
starting, and step 7 verifies them on that same ref again at close.

### Draft contract from `T69` (unadopted, held for `T71`)

Drafted from the maintainer's 2026-12-12 Stop 4 and 2026-12-15 answers in
`.scratch/tickets/T69-distributed-tracing-research.md` (`"(Recommended)"` marks the option
suggested in the question dialog). These answers are **input** to
`.scratch/tickets/T71-review-tracing-research.md` and are **not settled decisions**; `T71` writes
`docs/decisions/0033-distributed-tracing-context-propagation.md` and
`docs/explanation/distributed-tracing.md` and revises this section if it adopts the design:

1. **Option (`"C now (Recommended)"`):** a first-class optional W3C `trace_context` field
   (`{ "traceparent": "...", "tracestate": "..." }`). Pachinko emits **no** spans and
   takes **no** OpenTelemetry dependency (neither runtime nor dev dependency in
   `Cargo.toml` / `Cargo.lock`). `libpachinko` adds no new tracing effect trait (keeping
   only its existing `Clock` and `LeaseIds` effect traits). Service-side spans would be a
   later, separate decision (`E1` shape, driven by pure outcomes, never a `libpachinko`
   effect trait, if ever adopted).
2. **Attachment and shed (`"Version; retain both fields (Recommended)"`):** one context
   per **version** of a record (`Record` holds separate active/deferred and held contexts
   during `DeferBehindHeldVersion`). `SupersededRecord` and `DeadLetter` retain **both**
   `traceparent` and `tracestate` until decay (`SupersededRecordDecays` /
   `DeadLetterDecays`) or early capacity reclaim under `NeverRefusedForCapacity` (expected
   `T70` behaviour; `T69` did not exercise shed retention).
3. **Semantics (`"Adopt as written (Recommended)"`):** the six worked cases and the batch
   link and truncation policy drafted in `T69` (readable at
   `1bdc169:docs/explanation/distributed-tracing.md`, to be placed in
   `docs/explanation/distributed-tracing.md` if `T71` adopts the design):
   - Case 1 (`DeferBehindHeldVersion`): held version A keeps `O_A`, deferred version B
     keeps `O_B`; lease views and settle actions on A never carry `O_B`.
   - Case 2 (later promotion of B after lease end via `SupersedeUnsettledHeldVersion`,
     `ConsumeAckedVersionQueueDeferred` or `DeadLetterNackedVersionQueueDeferred`): A
     retires with `O_A` (consumed, or to `SupersededRecord`/`DeadLetter` retaining `O_A`),
     and B becomes queued carrying only `O_B`, never `O_A`.
   - Case 3 (`DropStalePublish` and equal-rank rejection): the stored version keeps its
     own context; `DropStalePublish` sheds the incoming stale arrival to
     `SupersededRecord` (`reason = stale`) with the incoming context; an equal-rank
     rejection changes nothing and discards the incoming context.
   - Case 4 (winning publish carrying no context): absent (`None`) wins for the new
     version; pachinko clears/omits `trace_context` and **never inherits** the replaced
     version's context.
   - Case 5 (`RequeueUnsettledRecord` on release or lapse): the unsettled version returns
     to queued with `O_A` immutable.
   - Case 6 (`GET /consumers/{consumer_id}/lease` recovery): when the lease is active,
     every held record is returned with its stored held `trace_context` (subject to the
     existing `crates/pachinko/src/actor.rs` skipped-pull caveat).
   - Batch mixed contexts: per-row origin travels on each row of `POST /records` and
     returns per record on `POST /consumers/{consumer_id}/pull`, never dropped for SDK
     link limits.
4. **Wire (`"JSON only, 400, no baggage (Recommended)"`):**
   - Origin travels **only** in the JSON body, on single `PUT` (`PUT /records/{*name}`
     after `T60`) and on each row of `POST /records`, and is returned on each record in
     `pull` batches and `GET /consumers/{consumer_id}/lease` replies (omitted when
     absent).
   - HTTP `traceparent` and `tracestate` headers describe the per-hop HTTP transport only
     and are never stored, with no fallback and no merge. Invalid or duplicate HTTP trace
     headers are ignored.
   - A malformed `trace_context` JSON field is refused `400 bad_request`, including any
     value that is neither an object nor `null` (an array included), a missing
     `traceparent` (lone `tracestate`), an explicit `"tracestate": null` (2026-12-15 `T69`
     answer: `"Refuse with 400 (Recommended)"`, subject to `T71`), and duplicate or
     unknown keys. A derived serde struct with `#[serde(deny_unknown_fields)]` does not
     refuse an array (and a derived `Option<String>` accepts `"tracestate": null` as
     absent); see "Shape decoding" under Risks.
   - `trace-flags` are preserved verbatim and the consumer samples.
   - W3C `baggage` is never stored, returned or exported (inbound `baggage` HTTP headers
     are ignored; `trace_context` carries no `baggage` field).
5. **Values (`"Verbatim, caps, 400 over (Recommended)"`):**
   - W3C-valid values are stored and returned **verbatim byte for byte** (never
     normalised or silently truncated), including `trace-flags` above `02`, empty
     `tracestate` members and optional whitespace (`OWS`). Note review finding `K05`, read
     from the pinned source and not exercised by the spike, which separates two extraction
     losses in `opentelemetry_sdk 0.31.0`: version `00` `trace-flags` above `02` make the
     extractor reject the entire context (dropping the origin link completely), whereas
     `tracestate` parse errors (for example an interior empty member or whitespace-padded
     members) drop all vendor state **only** when `tracestate` parsing returns an error,
     while `trace_id` and `span_id` survive; a trailing empty member (`"v=x,"`) is
     tolerated and `v=x` is kept.
   - Version `00` `traceparent` is exact `55` ASCII bytes (`00-<32 hex>-<16 hex>-<2 hex>`,
     lowercase hex, forbidding all-zero `trace-id` and all-zero `parent-id`).
   - Future `traceparent` versions (`01`–`fe`, version `ff` forbidden) are accepted per
     W3C Trace Context Section 3.2.4 forward-compatible parsing — a valid `55`-byte
     four-field prefix ending either immediately at byte `55` (end of string) or followed
     by `-` and further characters — 2026-12-15 `T69` answer
     (`"Header-safe ASCII only (Recommended)"`, subject to `T71`): printable ASCII (`0x20`
     to `0x7E`, space included) and horizontal tab (`0x09`) stored uninterpreted, any other
     character refused `400 bad_request` in the route check — capped at **`128` bytes**.
   - `tracestate` accepts empty and whitespace-only values, enforces W3C key/value syntax
     and unique keys, and is capped at **`512` bytes** and **`32` list-members counting
     empties** (`list = list-member 0*31( OWS "," OWS list-member )`).
   - Exceeding any cap answers `400 bad_request`. These caps are **local policy**, not
     W3C validity limits.
6. **Refusals (`"Route 400, lease read uncapped (Recommended)"`):**
   - Relative to each endpoint's own landed check order (`T60` settles
     `PUT /records/{*name}`'s own order), the two new transport checks sit as follows:
     (i) JSON shape is checked at deserialisation (`400 bad_request`, naming serde's
     0-based `records[n]` path on `POST /records`); and (ii) W3C syntax and local
     byte/member-cap checks run as a **route check after `413 payload_too_large`** and
     before any batch row is applied, answering plain `400 bad_request` (naming 1-based
     `row N:` in a batch, refusing the whole batch).
   - **No new refusal in `docs/specs/pachinko.allium`** (keeping Decision `0025`'s
     transport-vs-domain boundary intact).
   - `GET /consumers/{consumer_id}/lease` returns the whole held set, uncapped.
7. **Record (`"Write 0033 now (Recommended)"` — withdrawn on 2026-12-15; held for `T71`):**
   `docs/decisions/0033-distributed-tracing-context-propagation.md` does not exist today;
   if `T71` adopts the design and writes Decision `0033`, this ticket updates both Decision
   `0033`'s Status callout line and its status text in `docs/decisions/README.md` once
   landed.
8. **Follow-ups (`"One T70 after T60 (Recommended)"` — updated 2026-12-15):** this draft
   ticket is held on `T60` and `T71` (`.scratch/tickets/T71-review-tracing-research.md`, which
   reviews `T69`'s research results before `T70` starts).

### Obligations carried from `T69-1b` ("Notes for Stop 4")

Every engineering obligation surfaced by `T69`'s spike review (`T69-1b`, recorded in
`.scratch/tickets/T69-distributed-tracing-research.md`, "Notes for Stop 4") is mandatory here:

- **`K12` (shed and dead-letter retention tests):** write explicit `libpachinko` and
  `double/` unit and integration tests proving that `SupersededRecord` (queued supersede,
  deferred supersede, unsettled-held supersede and `stale`) and `DeadLetter` (via both
  release and lapse) retain both `traceparent` and `tracestate` verbatim until
  `SupersededRecordDecays` / `DeadLetterDecays`.
- **`K14` (missing supersede edge cases):** test both (i) superseding an already deferred
  version B with C while version A stays held (`Supersede`, held with deferred: A keeps
  `O_A`, B is shed at once to `SupersededRecord` with `O_B`, deferred becomes C with
  `O_C`), and (ii) a winning publish carrying **no** `trace_context` (`None`) tested
  **separately** for queued replacement, deferred replacement and first deferral
  (`DeferBehindHeldVersion` behind a traced held version) without inheriting the loser's
  or held version's context.
- **`K15` (pure `Version` value struct, no context-dropping defaults):** in
  `crates/libpachinko`, model a record version's data (`rank`, `payload`, `trace_context`)
  in a pure `Version` value struct so `PocketRecords` stays under Clippy's 5-argument
  threshold without introducing `*_with_trace` default methods that silently drop
  context, and return the full loser `Version` (context included) from
  `PocketRecords::supersede`.
- **`K16` (doctests on every new public item):** every new or changed public type, field
  and method in `crates/libpachinko` carries an asserting `///` doctest that runs under
  both `just test` and `just test-doc-default` (`AGENTS.md`), and `src/queue.rs`'s
  `RcRecords` `compile_fail` doctest is updated to the new `PocketRecords` signature while
  still failing to compile for its intended `Send + Sync` reason.
- **`K17` (`thiserror` validation error enum):** `crates/pachinko`'s W3C `trace_context`
  validator returns a `thiserror` error enum (invariant 10) mapped cleanly into
  `400 bad_request` (and batch `row N:` messages), never raw `String` errors.
- **`K05` (verbatim storage tests):** explicitly test byte-for-byte round-tripping of
  `trace-flags` above `02` (such as `03` and `ff`), version `00` `traceparent` at exact
  `55` bytes, future `traceparent` versions `01`–`fe` at exact `55` bytes (no suffix) and
  at exact `128` bytes (with `-` suffix), empty `tracestate` `""`, whitespace-only
  `tracestate`, empty comma-separated members (`"a=1,,b=2"`), optional whitespace
  (`" a=1 , b=2 "`), and exact boundary values (`512` bytes and `32` list-members) paired
  with one-over failing controls (`129` bytes, `513` bytes, `33` members).
- **`K10` (deterministic tests):** all library, double and HTTP wire tests use fixed,
  deterministic W3C test vectors with zero dependency on environment variables or
  OpenTelemetry SDK crates.

### What exists today

Read on `origin/quint-spec` at `9fd59fc` (which holds `T36`, `T46`, `T47` and its
follow-up, `T48`, `T49`, `T50`, `T51`, `T52`, `T54`, `T55` and `T56` [Decision `0028`],
with `T60`, `T69` and `T71` still to merge before this ticket starts). Step 1 re-reads
every path below on the merged base holding `T60` and `T71`:

- **Specification (`docs/specs/pachinko.allium`):** `Record` carries `rank`, `payload`,
  `position`, `status`, `held_rank`, `held_payload`, `mark`, `nacked_at`,
  `deferred_position`, with `HeldCopiesAgree` equating `held_payload = payload` when
  `deferred_position = null`. `SupersededRecord` and `DeadLetter` carry `pocket`, `key`,
  `rank`, `payload` plus shed/dead-letter metadata. `Publish` takes
  `(queue, pocket_key, record_key, rank, payload)`. `Consuming` exposes `record.key`,
  `record.held_rank`, `record.held_payload`, `record.mark`.
- **Quint model (`quint/pachinko.qnt`) and CI classifier (Decision `0028`):** defines
  `type HandedRecord = { key: str, held_rank: int, held_payload: Payload }` inside `Batch`
  alongside `Record` and `SupersededRecord`, carrying no trace context. At `9fd59fc`,
  `quint/pachinko.qnt` **lacks** dead letters (`QM06`), deferral
  (`DeferBehindHeldVersion`, `QM07`), held supersede (`QM07`), lapse (`QM08`) and decay
  (`QM09`) (check `quint/pachinko.qnt` and the `QM` tickets at step 1 in case any `QM`
  ticket merged before `T70`). `quint/verify.txt` fixes `max-steps=5`, `pass-shards=22`
  and `mutant-shards=3` (`QM17`, landed by `T56`; never lowered);
  `.github/workflows/ci.yml` (`quint-part` matrix) runs 26 legs (`22` pass shards, `1`
  witnesses and `3` mutant shards) under Decision `0022`'s 20-minute ceiling. Under
  Decision `0028` (`docs/decisions/0028-ci-quint-exempt-paths.md`), CI's `changes` job
  runs `just ci-changes` (`scripts/ci_quint_exempt.py`, `scripts/quint-exempt-paths.txt`,
  tested by gate 22 `just test-ci-changes`) and skips `quint-part` and `quint` only when
  every changed path is exempt; because `T70` edits `quint/`, CI runs all Quint legs, and
  any change that makes a Quint job read a currently exempt path must remove that path
  from `scripts/quint-exempt-paths.txt` and update `scripts/tests/test_ci_quint_exempt.py`
  together. `T67` (CI leg ceiling) and `T68` (local Quint verify recipe) are unblocked
  (`depends_on: [T56]`, `status: todo` at `9fd59fc`); re-check both at step 1 if either
  has landed.
- **Library (`crates/libpachinko/`):** `src/ids.rs` defines `HeldRecord` and
  `MarkedRecord`; `src/records.rs` defines `PocketRecords` (`insert_queued`, `supersede`
  returning `Option<(Rank, Payload)>`, `defer_behind_held`, `hold_oldest`, `mark`,
  `end_lease`, `held`, `lookup`, `record_count`), `RecordView` and `EndedVersion`;
  `src/queue/types.rs` defines `Publication`, `SupersededRecord`, `DeadLetter`;
  `src/queue/renew.rs` defines `Queue::release` (returning
  `Result<(PocketFate, LeaseId), LeaseActionError>`) and `keep_ended` (constructing both
  `SupersededRecord` and `DeadLetter` on release and lapse);
  `src/queue.rs` carries the `RcRecords` `compile_fail` doctest implementing
  `PocketRecords`; `src/records/memory.rs` and `src/records/contract.rs` hold the
  in-memory store and contract test harness; `tests/queue/counting.rs` defines the
  `Counting` store; `crates/libpachinko/Cargo.toml` has `thiserror` as its sole normal
  dependency and keeps only its existing `Clock` and `LeaseIds` effect traits.
- **Python double (`double/`):** `double/pachinko_double/model.py` defines frozen
  dataclasses `Record`, `SupersededRecord` and `DeadLetter` with `__post_init__`
  held-only validation; `publish.py`, `pull.py`, `lease_end.py`, `consuming.py`,
  `queue.py`, `invariants.py` and `inspection.py` mirror `pachinko.allium`;
  `double/tests/test_coverage.py` pins `SCENARIO_COUNT`.
- **Service (`crates/pachinko/`):** `src/http.rs`, `src/http/batch.rs`,
  `src/http/lease_read.rs` and `src/actor.rs` handle `PUT /records/{*name}` (after
  `T60`), `POST /records`, `POST /consumers/{consumer_id}/pull` and
  `GET /consumers/{consumer_id}/lease`. `src/config.rs` holds `BATCH_ENVELOPE_BYTES`.
  `crates/pachinko/Cargo.toml` carries `tracing` and `tracing-subscriber` (`fmt` only)
  and zero OpenTelemetry crates. Today, serde's derived `Deserialize` on request structs
  (`PublishBody`, `BatchBody`, `BatchRow` and sibling request structs) also accepts
  positional JSON arrays (for example `{"records": [["p", "k", 1, "YQ=="]]}`), which is
  existing service behaviour that `T69` did not change.
- **Load generator (`loadgen/`):** compatibility without code changes is expected `T70`
  behaviour (not exercised by `T69`; `loadgen/src/client.rs` omits optional publish
  fields and reads `record_key` from pull reply JSON objects), confirmed via
  `just test-loadgen`.
- **Catalog (`docs/reference/testing.md`):** holds scenarios up to `S115` at `9fd59fc`
  (`T60` adds further rows before `T70` starts).

### Open details to put to the maintainer at step 2

Before editing `docs/specs/pachinko.allium` or any code, step 1 trials the Allium 3.6.1
and Quint forms on the merged base (`T60` + `T71`) and step 2 confirms these narrow
implementation details (none of which reopens the decision adopted in `T71`):

1. **Allium 3.6.1 representation of `TraceContext`:** trial
   `value TraceContext { traceparent: String, tracestate: String? }` (optional on
   `Record`, `Record` held state via `when status = held`, `SupersededRecord`,
   `DeadLetter` and `Publish`) through `just check-specs`, `just analyse-specs` and
   `just plan-spec pachinko`, restoring the file afterwards. Present the exact verified
   excerpt and every new or shifted obligation ID; stop rather than falling back to prose
   if a trial form fails `just check-specs`.
2. **`libpachinko` public API shape (`TraceContext` and `Version`, addressing `K15` and
   `K16`):** confirm the exact `#[non_exhaustive]` struct shapes, constructors/accessors
   and crate-root re-exports for `TraceContext` (pure opaque `(traceparent, tracestate)`
   strings in `libpachinko`, validated by the HTTP transport per Decision `0033`) and
   `Version` (grouping `rank`, `payload`, `trace_context` across `PocketRecords` with no
   context-dropping default methods and `supersede` returning the full loser `Version`),
   plus `Publication` builder/setter and `HeldRecord` / `MarkedRecord` / `RecordView` /
   `EndedVersion` / `SupersededRecord` / `DeadLetter` fields.
3. **Quint model scope, finite domain, mutants and CI shard budget:** state clearly what
   `quint/pachinko.qnt` currently models on the merged base (noting which transitions —
   dead letters, deferral, held supersede, lapse, decay — are absent unless a `QM` ticket
   landed them), which trace properties and mutant patch(es) cover the **reachable**
   transitions (putting origin on each `HandedRecord`, modelling both absence `NoTrace`
   and distinguishable origins `TraceA`/`TraceB`), and whether any unmodelled transition
   requires a scope decision (never silently expand Quint scope). Measure against
   `quint/verify.txt`'s budget (`max-steps=5`, `pass-shards=22`, `mutant-shards=3`)
   without lowering `max-steps`; if `pass-shards` or `mutant-shards` would change,
   present the `.github/workflows/ci.yml` matrix change and per-job timings under
   Decision `0022`'s 20-minute ceiling, and confirm whether Decision `0028`'s
   `scripts/quint-exempt-paths.txt` maintenance rule is affected.
4. **Exact `400 bad_request` validation error messages (`K17`) and `configuration.md`
   note:** confirm the `thiserror` error variants in `crates/pachinko/src/trace_context.rs`
   and their `400 bad_request` wire messages (and 1-based `row N:` prefix on
   `POST /records`), and confirm whether `docs/reference/configuration.md` adds a brief
   sentence noting that Option C's local trace caps are fixed source constants with no
   new CLI flag (leaving `BATCH_ENVELOPE_BYTES` untouched because `trace_context` is
   optional).
5. **Existing positional JSON array acceptance on derived request structs (`PublishBody`
   and `BatchRow`):** derived `BatchRow`, `PublishBody` and sibling request structs accept
   a positional JSON array today (existing service behaviour, not `T69`'s to change).
   `T70` requires that a positional array body (`PUT /records/{*name}`) or positional
   array row (`POST /records`) **cannot** set `trace_context`. Confirm with the
   maintainer whether to use a map-only `Deserialize` decoder on `PublishBody` and
   `BatchRow` (refusing every positional array on those routes with `400 bad_request`,
   Recommended) or to preserve existing positional arrays that omit `trace_context` while
   explicitly refusing any positional array carrying a `trace_context` element, backed in
   either case by rejection tests on both `PUT` and `POST /records` (and note whether
   other older derived request structs stay outside `T70`).

### The other tickets

- **`T60` (`.scratch/tickets/T60-record-names-and-put-route.md`)** lands `PUT /records/{*name}`,
  `InvalidRecordName`, decision `0030` and `pocket_key` on `ack`/`nack`, and transitively
  requires `T48`, `T50`, `T51`, `T52` and `T53` (all five are already merged on
  `origin/quint-spec` at `9fd59fc`; `T60` must merge before `T70` starts). `T70` builds
  directly on `T60`'s single-publish route and batch precheck table.
- **`T71` (`.scratch/tickets/T71-review-tracing-research.md`) and `T69`
  (`.scratch/tickets/T69-distributed-tracing-research.md`, `done`):** `T69` provides the research
  in `docs/explanation/prior-art.md`, the hand-back record and the unmerged evidence
  branch `spike/t69-trace-propagation` (`b750c55..46b28f1`). `T71` reviews those results
  and decides whether to write
  `docs/decisions/0033-distributed-tracing-context-propagation.md` and
  `docs/explanation/distributed-tracing.md` and how to revise `T70`. `T71` must merge
  (with the decision record and explanation page if adopted) before `T70` starts.
- **`T56` (`.scratch/tickets/T56-ci-run-what-changed.md`, `done`, Decision `0028`)** landed
  `quint/verify.txt`'s `mutant-shards=3` (26-leg `quint-part` matrix), the CI exempt-path
  classifier (`scripts/ci_quint_exempt.py`, `scripts/quint-exempt-paths.txt`,
  `just ci-changes`) and gate 22 `just test-ci-changes`. Because `T70` edits `quint/`, CI
  runs the Quint jobs; any change to `pass-shards` or `mutant-shards` updates
  `.github/workflows/ci.yml` in the same ticket, and any change making a Quint job read
  an exempt path updates `scripts/quint-exempt-paths.txt` and
  `scripts/tests/test_ci_quint_exempt.py` together under Decision `0028`'s maintenance
  rule.
- **`T67` (`.scratch/tickets/T67-quint-leg-ceiling.md`) and `T68`
  (`.scratch/tickets/T68-quint-verify-only-for-quint-work.md`)**: both are unblocked (`todo` at
  `9fd59fc`, `depends_on: [T56]`); if either has landed on `T70`'s base before pickup,
  step 1 re-checks its CI-leg-ceiling or local-Quint-verify contract and obeys it.
- **`T54` (`.scratch/tickets/T54-reject-unknown-fields.md`, `done`)** sets
  `#[serde(deny_unknown_fields)]` on every JSON request body; `T70` keeps it on the
  derived fields struct behind `TraceContextWire` so unknown or duplicate keys fail at
  deserialisation with `400 bad_request` and serde's 0-based `records[n]` path.
- **`T55` (`.scratch/tickets/T55-land-clock-model.md`, `done`)** ensures a refused publish does
  not read or advance `queue.latest`; route-level `trace_context` refusal runs before the
  owner task, so `queue.latest` is untouched.
- **`T39` (`.scratch/tickets/T39-decide-q2-q6.md`, `deferred`)** will expose read-only shed queue
  listing later; `T70` stores both `traceparent` and `tracestate` on `SupersededRecord`
  and `DeadLetter` without inventing `T39`'s wire route.

### Risks (`CONVENTIONS.md` §13)

- **The specification moves first (`AGENTS.md`, invariant 1).**
  `docs/specs/pachinko.allium` passes `just check-specs` and `just analyse-specs` before
  any code edit, and `quint/pachinko.qnt` moves in the same change.
- **Toolchain shadowing (`CONVENTIONS.md` §13).** `pixi`'s rust shadows `rustup` in a
  shell that does not source `~/.cargo/env` (or put `$HOME/.cargo/bin` first on `PATH`);
  `just check-toolchain` is the alarm and runs before the baseline at step 0 and in
  Verification.
- **Never merge or cherry-pick `spike/t69-trace-propagation` (`b750c55..46b28f1`).** The
  spike added OpenTelemetry dev-dependencies, used context-dropping `PocketRecords`
  defaults (`K15`), lacked doctests (`K16`) and returned `String` validation errors
  (`K17`). Verification fails closed across the full spike commit range
  (`adf467009fe18c58e84822478acb07619cb423c5`,
  `46b28f1a0420888a6dcb4c06c725b4b7120fc622`), checking that no commit is an ancestor of
  `HEAD` or the integration base and that zero OpenTelemetry crates appear in `Cargo.toml`
  or `Cargo.lock`; `T70-3` adds an explicit provenance diff against the spike to catch
  cherry-picked hunks.
- **Silent context loss on `PocketRecords`, `keep_ended` or deferral/supersede (`K12`,
  `K14`, `K15`).** Every `PocketRecords` write method takes `Version` (no default
  `*_with_trace` methods), `PocketRecords::supersede` returns the full loser `Version`,
  `src/queue/renew.rs`'s `keep_ended` preserves held context onto `SupersededRecord` and
  `DeadLetter`, and dedicated tests pin shed/dead-letter retention, supersede-of-deferred
  while held, and untraced winners across all three replacement/deferral paths.
- **Refusal order regression against Decision `0025` and `T60`.** Putting W3C syntax
  validation inside a custom serde deserializer would wrongly outrank `413 too_many_rows`,
  base64 decode and `413 payload_too_large`. Keeping only the shape in `Deserialize` and
  W3C/cap validation as a route check after `413 payload_too_large` preserves every
  endpoint's precedence order, proven by paired conflicting-row tests in both row orders
  and a malformed-shape + oversized-payload pair.
- **Shape decoding: a derived struct accepts a JSON array (and `Option<String>` accepts
  `"tracestate": null`).** serde's derive generates a sequence visitor for a struct, with
  `#[serde(deny_unknown_fields)]` or without, so
  `"trace_context": ["00-<trace-id>-<parent-id>-01", "v=x"]` would be read as the two
  fields, and a one-element array as `traceparent` alone; likewise, a derived
  `Option<String>` reads `"tracestate": null` as `None`. This draft (by the
  2026-12-15 answers, subject to `T71`) accepts an object or `null` for `trace_context` only and refuses an
  explicit `"tracestate": null` with `400 bad_request`. One way that works: a hand-written
  `Deserialize` for `TraceContextWire` that calls `deserialize_map` with a `Visitor`
  implementing `visit_map` and no `visit_seq`, hands the map to the derived fields struct
  through `serde::de::value::MapAccessDeserializer`, and rejects an explicit `null` value
  for `tracestate` while allowing the key to be omitted. Probed in `T69` on `serde 1.0.230`,
  `serde_json 1.0.157` and `serde_path_to_error 0.1.20`, the `visit_map`-only wrapper
  refuses arrays of every length with `records[n].trace_context: invalid type: sequence`
  and keeps the missing-field, unknown-field and duplicate-key refusals. It checks shape
  only, never W3C syntax. For the same reason, derived `PublishBody` and `BatchRow` (and
  other derived request structs) also accept positional JSON arrays today (existing
  service behaviour, not `T69`'s to change); `T70` settles at step 2 whether to give
  `PublishBody` and `BatchRow` a map-only decoder or only reject positional arrays
  carrying `trace_context`, and tests on both `PUT` and `POST /records` that a positional
  array body or row cannot set `trace_context`.
- **Verbatim storage vs accidental normalisation (`K05`).** Trimming `tracestate` OWS,
  dropping empty members, rejecting flags above `02`, or rejecting a 55-byte future
  `traceparent` without a `-` suffix would violate Decision `0033`. Round-trip wire tests
  assert exact byte equality.
- **Effects boundary, dependencies and coverage (`AGENTS.md` invariants 2, 7, 9, 10).**
  `libpachinko` adds zero dependencies and zero new effect traits (keeping only `Clock`
  and `LeaseIds`, `just effects` stays green), `Cargo.toml` / `Cargo.lock` add zero
  crates, every new validation branch is tested keeping line coverage >= 90%, every new
  public item has an asserting doctest, and `src/queue.rs`'s `RcRecords` `compile_fail`
  doctest continues to fail for its intended `Send + Sync` reason.
- **Quint verification budget, CI matrix and Decision `0028` exempt paths.** Never lower
  `quint/verify.txt`; any change to `pass-shards` or `mutant-shards` updates
  `.github/workflows/ci.yml` in the same ticket with per-job timing evidence under
  Decision `0022`'s 20-minute ceiling. If any change makes a Quint job read a path listed
  in `scripts/quint-exempt-paths.txt`, remove it there and update
  `scripts/tests/test_ci_quint_exempt.py` together (Decision `0028`).
- **`lychee` and `typos` over `.scratch/tickets/`.** Paths and URLs in tickets are code spans,
  never links, and shell fences use POSIX `grep`/`awk` without `rg` or `\b`.

## Goal

Decision `0033` (Option C) is landed end to end across `docs/specs/pachinko.allium`,
`quint/pachinko.qnt`, `crates/libpachinko`, `double/`, `crates/pachinko`, the scenario
catalog and the handbook. Each record version carries an optional W3C `trace_context`
(`traceparent` and optional `tracestate`), isolated between held and deferred versions
during `DeferBehindHeldVersion`, projected identically across both `PullClaimsFrontPocket`
and `PullWithinLease`, cleared when a winning publish omits it, immutable across
`RequeueUnsettledRecord`, and retained (both fields) on `SupersededRecord` and
`DeadLetter` until decay or early reclaim. On HTTP, origin travels only in JSON publish
bodies (`PUT /records/{*name}` and `POST /records`) and returns on `pull` batches and
uncapped `GET /consumers/{consumer_id}/lease` replies; HTTP `traceparent`, `tracestate`
and `baggage` headers are never stored and invalid ones are ignored; W3C-valid values are
stored verbatim byte for byte within Decision `0033`'s local policy caps (`55`-byte
version `00`, `128`-byte future versions `01`–`fe` with optional `-` header-safe ASCII
[`0x20`–`0x7E`, `0x09`] suffix, `512`-byte and `32`-member `tracestate` counting empties);
shape is checked at deserialisation (refusing arrays and explicit `"tracestate": null`) and
W3C/cap checks run as a route check after `413 payload_too_large` answering plain
`400 bad_request` (naming 1-based `row N:` in a batch before any row applies), with no
new refusal in `docs/specs/pachinko.allium`, no service-side spans and zero OpenTelemetry
dependencies.

## Non-goals

- No service-side OpenTelemetry spans, no OTLP exporter, no sampler or tracing CLI flags
  (any future service-side spans require a separate decision taking Option E1).
- No OpenTelemetry crate added to root `Cargo.toml`, `crates/libpachinko/Cargo.toml`,
  `crates/pachinko/Cargo.toml` or `Cargo.lock` (neither normal nor dev dependency).
- No new tracing effect trait and no telemetry call in `libpachinko` (Decisions `0003`
  and `0008`; `libpachinko` keeps only its existing `Clock` and `LeaseIds` effect traits).
- No HTTP `traceparent` / `tracestate` header fallback on single `PUT` or batch rows, and
  no merge between HTTP headers and JSON `trace_context`.
- No W3C `baggage` storage, return or export.
- No new named refusal in `docs/specs/pachinko.allium` (Decision `0025` boundary stands).
- No normalisation or silent truncation of W3C-valid values (values over local caps
  answer `400 bad_request`).
- No cap on `GET /consumers/{consumer_id}/lease` replies.
- No read-only shed HTTP route (`.scratch/tickets/T39-decide-q2-q6.md` stays deferred).
- No merging or cherry-picking of `spike/t69-trace-propagation` (`b750c55..46b28f1`).

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `docs/specs/pachinko.allium` | shared, own lines | Vocabulary entry; `TraceContext` value type; per-version `trace_context` and `held_trace_context` on `Record` (`HeldCopiesAgree` extended); `trace_context` on `SupersededRecord` and `DeadLetter`; `Publish`, `HoldRecord`, `PullClaimsFrontPocket`, `PullWithinLease`, `Freed` rules and `Consuming` surface updated; no new refusal |
| `docs/project/terminology.md` | shared, own lines, conditional | Only if `pachinko.allium`'s Vocabulary adds a new domain term row (no `message` or other borrowed domain term) |
| `quint/pachinko.qnt`, `quint/mutants/*.patch`, `quint/verify.txt`, `docs/decisions/0022-quint-model-of-the-queue.md`, plus any trace/replay files present on the merged base | shared, own lines | Finite optional trace-tag domain (`NoTrace` plus distinguishable `TraceA`/`TraceB`) per version on `Record`, `HandedRecord` (inside `Batch`) and `SupersededRecord` (plus any other modelled version-bearing structure on the base); updated properties and mutants for reachable transitions; `verify.txt` never lowered |
| `.github/workflows/ci.yml` | shared, own lines, conditional | Required in this ticket if `quint/verify.txt`'s `pass-shards` or `mutant-shards` changes, keeping every `quint-part` leg under Decision `0022`'s 20-minute ceiling |
| `scripts/quint-exempt-paths.txt`, `scripts/tests/test_ci_quint_exempt.py` | shared, own lines, conditional | Only if a change in `T70` makes a Quint job read a currently exempt path in a way that can change its result (Decision `0028` maintenance rule) |
| `crates/libpachinko/src/ids.rs`, `src/trace_context.rs` (optional new module), `src/lib.rs`, `src/queue.rs`, `src/queue/types.rs`, `src/queue/renew.rs`, `src/records.rs`, `src/records/memory.rs`, `src/records/contract.rs`, `src/queue/publish.rs`, `src/queue/pull.rs`, `src/queue/pockets.rs`, `src/queue/shed.rs`, `src/queue/expiry.rs`, `src/queue/inspect.rs` | new / shared, own lines | Pure `TraceContext` and `Version` `#[non_exhaustive]` value structs with asserting doctests (`K16`); `ids.rs` (`HeldRecord`, `MarkedRecord`), `queue/renew.rs` (`keep_ended` building `SupersededRecord`/`DeadLetter` and `Queue::release` returning `Result<(PocketFate, LeaseId), LeaseActionError>`), `queue.rs` (`RcRecords` `compile_fail` doctest updated and still failing for `Send + Sync`); `PocketRecords` taking `Version` with zero context-dropping default methods (`K15`) and `supersede` returning full loser `Version`; per-version context carried through `Publication`, `HeldRecord`, `MarkedRecord`, `RecordView`, `EndedVersion`, `SupersededRecord` and `DeadLetter` |
| `crates/libpachinko/tests/records_contract.rs`, `tests/queue/counting.rs`, `tests/queue/publish.rs`, `pull.rs`, `lease.rs`, `settle.rs`, `expiry.rs`, `decay.rs`, `invariants.rs`, `fixture.rs`, `walk.rs`, `walk/model.rs` | shared, own lines | `Counting` store updated; red-first and regression tests covering all six Question 4 cases, held-context projection in both `PullWithinLease` and `PullClaimsFrontPocket`, `K12` shed/dead-letter retention, `K14` deferred-supersede and untraced-winner cases (queued replacement, deferred replacement and first deferral separately), `HeldCopiesAgree`, walk oracle and reconciled `plan-spec` obligation tags |
| `crates/pachinko/src/trace_context.rs`, `src/lib.rs`, `src/http.rs`, `src/http/batch.rs`, `src/http/lease_read.rs`, `src/actor.rs` | new / shared, own lines | W3C `trace_context` validator with `thiserror` error enum (`K17`) and Decision `0033` verbatim storage + local caps (`55`B v00, `55`B or `<= 128`B future with optional `-` header-safe ASCII (`0x20`–`0x7E`, `0x09`, ruled 2026-12-15) suffix, `512`B / `32` members `tracestate` counting empties); object-only wire type over a derived `#[serde(deny_unknown_fields)]` fields struct (a JSON array and explicit `"tracestate": null` are refused, ruled 2026-12-15); positional array `PUT` bodies and `POST /records` rows prevented from setting `trace_context` (per step 2); route validation after `413 payload_too_large` answering plain `400 bad_request` (1-based `row N:` on batch); JSON-only origin; uncapped lease read |
| `crates/pachinko/tests/http.rs`, `tests/batch_publish.rs` | shared, own lines | Raw JSON fixtures on `PUT` and batch rows (including positional array rejection tests proving neither a positional `PUT` body nor a positional `POST /records` row can set `trace_context`), exact-boundary and one-over controls (`55`/`128`/`129`B `traceparent`, `512`/`513`B and `32`/`33`-member `tracestate`), verbatim round-trip (`K05`), HTTP header non-fallback/ignore, baggage ignore/refusal, refusal precedence (paired conflicting rows in both orders, malformed-shape + oversized-payload pair, separate batch-atomicity case), uncapped `--max-pull-batch 1` multi-pull lease recovery, and a `> 128` distinct-origins batch round trip (`K10` deterministic fixtures) |
| `double/pachinko_double/model.py`, `publish.py`, `pull.py`, `lease_end.py`, `consuming.py`, `queue.py`, `invariants.py`, `inspection.py`, `__init__.py` | shared, own lines | Frozen `TraceContext` dataclass; per-version `trace_context` / `held_trace_context` on `Record`, `SupersededRecord` and `DeadLetter`; updated rules (`PullClaimsFrontPocket` and `PullWithinLease` included) and `HeldCopiesAgree` invariant |
| `double/tests/test_publish.py`, `test_pull.py`, `test_deferral.py`, `test_lease_end.py`, `test_endings.py`, `test_expiry.py`, `test_invariants.py`, `test_interface.py`, `test_coverage.py`, `double/README.md`, `double/SPEC-NOTES.md` | shared, own lines | Mirror every new catalog scenario (`K12`, `K14`, Question 4 cases, both pull rules), update `SCENARIO_COUNT`, `double/README.md` and `double/SPEC-NOTES.md` |
| `docs/reference/http-api.md`, `docs/explanation/security-model.md`, `docs/reference/configuration.md`, `docs/reference/testing.md`, `docs/reference/api.md`, `docs/explanation/architecture.md`, `docs/decisions/0033-distributed-tracing-context-propagation.md`, `docs/decisions/README.md`, `docs/explanation/distributed-tracing.md`, `crates/libpachinko/README.md`, `CHANGELOG.md` | shared, own lines | Document Option C wire contract, batch precheck table row, local caps / unbounded memory / uncapped lease read / no baggage in `security-model.md`, no new CLI flag note in `configuration.md` (if settled at step 2), new `SNNN` catalog rows (each with both a Rust owner and a Python double mirror), `libpachinko` public API updates, updated landed status text in both `0033` and `docs/decisions/README.md`, implemented note on `distributed-tracing.md`, and both `Unreleased` changelog entries |
| `.scratch/tickets/README.md` | shared, own lines | `T70`'s Status cell |
| `.scratch/tickets/T70-trace-context-propagation.md` | ticket | `status:` and hand-back notes |

## Steps

**Adversarial review models (`CONVENTIONS.md` §14 + maintainer instruction of 2026-12-11):**
At every **Adversarial review** checkpoint below (`T70-1`, `T70-2`, `T70-3`), run both
**Codex Sol** (`gpt-6.2-sol`) and **Codex Astra** (`gpt-6-astra`), each on both lenses
(`conformance` and `breakage`), read-only, with separate triage (unless the maintainer
names other models on the day). Record the models, verdict counts and per-finding actions
in the hand-back.

0. **Worktree, base check, toolchain check and baseline.** Confirm the integration base
   ref named by the maintainer at pickup (`origin/quint-spec` today, or `origin/main` as
   the `CONVENTIONS.md` §11 default once `quint-spec` merges), **set and export**
   `export T70_BASE="<confirmed-base-ref>"`, and record its value in the hand-back (every
   subsequent ref command writes `"${T70_BASE:?}"`). Fetch that exact base ref (network,
   authorised by this step; fail closed on error) and verify on `"${T70_BASE:?}"` that
   `T60` (`.scratch/tickets/T60-record-names-and-put-route.md` with YAML frontmatter closed by
   `---` and `status:` equal to exact `done`), `T71`
   (`.scratch/tickets/T71-review-tracing-research.md` with YAML frontmatter closed by `---` and
   `status:` equal to exact `done`),
   `docs/decisions/0033-distributed-tracing-context-propagation.md`, and
   `docs/explanation/distributed-tracing.md` are all present (**stop and ask** if any is
   missing). Identify `T60`'s own HTTP integration test on
   `"${T70_BASE:?}"` (`crates/pachinko/tests/http.rs`, or the `crates/pachinko/tests/*.rs`
   target `T60` used) that exercises `PUT` on a multi-segment record name, **set and
   export** `export T60_PUT_TEST="<exact-test-name>"`, record it in the hand-back, and
   confirm its function exists in `git show "${T70_BASE:?}:crates/pachinko/tests/http.rs"`
   (**stop and ask** if absent; if `T60` placed it in another integration test target,
   update `--test http` and the `git show` path in Verification before linting and running
   it). Create `ticket/t70-trace-context-propagation` and its dedicated worktree from
   `"${T70_BASE:?}"`. Put `$HOME/.cargo/bin` ahead of `.pixi` on `PATH` **first** (per
   `CONVENTIONS.md` §13, `pixi`'s rust shadows `rustup` unless `~/.cargo/env` is sourced),
   because `just initialize` itself runs `just check-toolchain` and stops when another
   `cargo` comes first. Then run `just initialize` (network, authorised by this step) and
   `just check-toolchain` **before** the baseline (stop and report if red). Verify `T60`'s
   `PUT` behaviour directly on the untouched worktree by running
   `INSTA_UPDATE=no cargo test --locked -p pachinko --all-features --test http -- --exact "${T60_PUT_TEST:?}"`
   and confirming exit `0` with `1 passed` (stop and report if not). Then run `just check`
   on the untouched worktree before any edit and quote its last line as the baseline (stop
   and report if red).
1. **Re-read the merged state and trial the specification and Quint forms (`plan-change`
   skill).** Read `docs/decisions/0033-distributed-tracing-context-propagation.md`,
   `docs/explanation/distributed-tracing.md`, `docs/decisions/0025-caller-contract.md`,
   `docs/decisions/0028-ci-quint-exempt-paths.md`, `scripts/quint-exempt-paths.txt`,
   and the merged state of `docs/specs/pachinko.allium`, `quint/pachinko.qnt`,
   `quint/verify.txt`, the `QM` tickets, `.scratch/tickets/T67-quint-leg-ceiling.md`,
   `.scratch/tickets/T68-quint-verify-only-for-quint-work.md` (obeying either contract if landed),
   `crates/libpachinko/`, `crates/pachinko/`, `double/` and `docs/reference/testing.md`
   (recording the next free `SNNN` scenario IDs). Run `just plan-spec pachinko` and save
   the "before" obligation list. Trial the candidate Allium 3.6.1 representation of
   `TraceContext` and per-version fields in `docs/specs/pachinko.allium` through
   `just check-specs`, `just analyse-specs` and `just plan-spec pachinko`, restoring the
   file with `git restore docs/specs/pachinko.allium` afterwards, and record every added
   or shifted obligation ID. Inspect `quint/pachinko.qnt` and `quint/mutants/` to record
   which transitions are currently modelled (at `23f2ebb`, dead letters, deferral, held
   supersede, lapse and decay are absent), design the finite trace-tag domain (`NoTrace`,
   `TraceA`, `TraceB`) on `Record`, `HandedRecord` and `SupersededRecord` (plus any newly
   modelled structures) and measure against `quint/verify.txt`'s budget (`max-steps=5`,
   `pass-shards=22`, `mutant-shards=3`).
2. **Authorisation required (Stop 1): settle open implementation details before editing.**
   Present the step 1 evidence to the maintainer and ask for confirmation on the five
   items under "Open details to put to the maintainer at step 2": (a) the verified Allium
   3.6.1 `TraceContext` form and obligation mapping; (b) `libpachinko`'s pure
   `TraceContext` and `Version` value structs and `PocketRecords` trait signature (with
   no context-dropping default methods [`K15`], `supersede` returning the full loser
   `Version`, and doctests on every new public item [`K16`]); (c) what `quint/pachinko.qnt`
   models on the base, which trace properties and mutants cover the reachable transitions
   (origin on each `HandedRecord`, modelling absence and distinguishable origins), which
   unmodelled transitions would require a scope decision, any `pass-shards` /
   `mutant-shards` and `.github/workflows/ci.yml` impact with per-job timings under the
   20-minute ceiling, and whether Decision `0028`'s `scripts/quint-exempt-paths.txt`
   maintenance rule is affected; (d) `crates/pachinko`'s `thiserror` error enum (`K17`),
   `400 bad_request` wire messages, and `docs/reference/configuration.md` note; and (e)
   existing positional JSON array acceptance on derived `PublishBody` and `BatchRow` (and
   sibling request structs), confirming whether to move `PublishBody` and `BatchRow` to
   map-only decoders or only reject positional arrays carrying `trace_context`, so a
   positional array body or row can never set `trace_context` on `PUT` or `POST /records`.

   **Adversarial review** (`CONVENTIONS.md` §14, checkpoint `T70-1`, Codex Sol + Codex
   Astra, both lenses) before stopping: verify every claim in the step 2 brief against the
   merged tree and confirm nothing reopens Decision `0033`. Then stop until the
   maintainer answers, and quote the answers in the hand-back, dated.
3. **Specification and Quint model (`spec-change` skill).** Apply the confirmed
   per-version `TraceContext` additions to `docs/specs/pachinko.allium` (adding no new
   refusal and keeping `Never message`, updating `docs/project/terminology.md` only if a
   Vocabulary row changes). Run `just check-specs`, `just analyse-specs` and
   `just plan-spec pachinko`, recording the "after" obligation list and mapping every new
   or shifted obligation ID to an executed test (with a seeded break where practical). In
   the same change, update `quint/pachinko.qnt` (putting origin on each `HandedRecord`
   and modelling both `NoTrace` and distinguishable origins across all confirmed reachable
   transitions), re-cut any affected `quint/mutants/*.patch`, add the new
   trace-propagation mutant patch(es), update
   `docs/decisions/0022-quint-model-of-the-queue.md` (and any landed trace/replay files),
   and if `quint/verify.txt`'s `pass-shards` or `mutant-shards` changed, update
   `.github/workflows/ci.yml`'s `quint-part` matrix in the same commit with per-job timing
   evidence under the 20-minute ceiling — never lowering `quint/verify.txt`'s bound. If
   any change makes a Quint job read a path on `scripts/quint-exempt-paths.txt`, remove it
   there and update `scripts/tests/test_ci_quint_exempt.py` in the same commit (Decision
   `0028`). Run `just check-quint` and run `just verify-quint` through the canonical
   one-line conditional `if v=$(just quint-needed branch "${T70_BASE:?}") && [ "$v" = "verify-quint=false" ]; then echo "verify-quint: not owed"; else just verify-quint; fi; echo "exit $?"`
   (or `tree <commit>` when reusing a standing quoted run under Decision `0028` and
   `.scratch/tickets/CONVENTIONS.md` §11).

   **Adversarial review** (`CONVENTIONS.md` §14, checkpoint `T70-2`, Codex Sol + Codex
   Astra, both lenses): over the specification diff and the Quint diff.
4. **Obligation tags and red-first tests.** Reconcile every new or shifted
   `just plan-spec pachinko` obligation in `crates/` with an executed test (seeding a
   break where practical to prove the test catches it). Write failing tests across
   `crates/libpachinko`, `double/` and `crates/pachinko` (using deterministic fixed W3C
   test vectors [`K10`], with zero OpenTelemetry dependencies) covering:
   - all six Question 4 worked cases (`DeferBehindHeldVersion` isolation of `O_A` and
     `O_B`; promotion of B carrying only `O_B`; `DropStalePublish` keeping stored context
     and shedding stale arrival with its context; equal-rank rejection changing nothing
     and discarding incoming context; `RequeueUnsettledRecord` keeping `O_A` immutable on
     release and lapse; `GET /consumers/{consumer_id}/lease` returning held `O_A` while
     active);
   - held-context projection proven explicitly in **both** `PullClaimsFrontPocket` and
     `PullWithinLease` (across library, double and HTTP);
   - **`K12` shed and dead-letter retention:** `SupersededRecord` (queued supersede,
     deferred supersede, unsettled-held supersede and `stale`) and `DeadLetter` (via
     release and via lapse, exercising `src/queue/renew.rs`'s `keep_ended`) retain both
     `traceparent` and `tracestate` verbatim until `SupersededRecordDecays` /
     `DeadLetterDecays`;
   - **`K14` supersede and untraced-winner edge cases:** (i) superseding an already
     deferred version B with C while A stays held (A keeps `O_A`, B is shed at once to
     `SupersededRecord` with `O_B`, deferred becomes C with `O_C`), and (ii) a winning
     publish carrying **no** `trace_context` (`None`) tested **separately** for queued
     replacement, deferred replacement, and first deferral (`DeferBehindHeldVersion`
     behind a traced held version — A keeps `O_A`, deferred B carries `None`, promoted B
     carries `None`) without inheriting the loser's or held version's context;
   - Question 5 mixed-context `POST /records` batch (two ranks for one key in one
     request, `equal_rank` row, traced `new_key` row, untraced row, alongside a separate
     HTTP `traceparent` header) and per-record pull reply, plus a **separate batch test
     with more than `128` distinct origins** (published and pulled with
     `--max-pull-batch` above `128`) asserting every wire record keeps its own distinct
     `trace_context`;
   - Decision `0033` wire, raw JSON, value (`K05`), boundary, refusal-precedence and
     lease-read rules:
     - **raw JSON fixtures on both `PUT /records/{*name}` and a `POST /records` batch
       row:** omitted `trace_context`, `null` `trace_context`, duplicate outer
       `trace_context` key, duplicate inner keys (`traceparent`, `tracestate`), wrong
       types (`trace_context` as a string, as a number, and as each of the arrays `[]`,
       `["00-11111111111111111111111111111111-2222222222222222-01"]` and
       `["00-11111111111111111111111111111111-2222222222222222-01","v=x"]`, all refused
       `400 bad_request`, the last two being the ones a derived struct accepts; non-string
       `traceparent`/`tracestate`; `null` `traceparent`; explicit `"tracestate": null`
       refused `400 bad_request` per the 2026-12-15 ruling), unknown key or `baggage` key
       inside `trace_context`, lone `tracestate` without `traceparent`, and **positional
       JSON array rejection on both routes** proving neither a positional `PUT` body
       (`[1, "YQ==", {"traceparent": "00-11111111111111111111111111111111-2222222222222222-01"}]`)
       nor a positional `POST /records` row
       (`{"records": [["p", "k", 1, "YQ==", {"traceparent": "00-11111111111111111111111111111111-2222222222222222-01"}]]}`)
       can set `trace_context` (refused `400 bad_request`, plus full map-only rejection
       of positional `PublishBody`/`BatchRow` arrays if settled at step 2);
     - **JSON-only origin and headers:** HTTP `traceparent`/`tracestate`/`baggage` never
       stored, never fall back and never merged on `PUT` or `POST /records`; duplicate
       HTTP trace headers, and HTTP-valid ones whose value W3C calls invalid, ignored (a
       header `hyper` itself refuses, such as one holding a control byte, never reaches the
       route and answers an empty-body `400`, so it is not a vector for this rule);
     - **verbatim byte-for-byte round-trip (`K05`) and exact-boundary controls:**
       `trace-flags` above `02` (`03`, `ff`); `traceparent` at exact `55` bytes (version
       `00` AND a future version such as `01` with no `-` suffix per W3C Section 3.2.4),
       exact `128` bytes (future version with `-` suffix), future versions whose suffix
       holds a space
       (`01-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01-x y`) or a horizontal tab
       (`0x09`, `\t`, stored uninterpreted per the 2026-12-15 ruling), and one-over
       failing control `129` bytes; `tracestate` empty `""`, whitespace-only, empty members
       (`"a=1,,b=2"`), OWS (`" a=1 , b=2 "`), exact `512` bytes (valid) + `513` bytes
       (fails `400`), and exact `32` list-members (valid, including with empty members) +
       `33` list-members (`k=v` + `32` commas, fails `400`);
     - **syntax refusals (`400 bad_request`):** malformed/uppercase hex, version `ff`,
       all-zero `trace-id` or `parent-id`, version `00` != `55` bytes, future version
       missing `-` before trailing characters, suffix characters outside header-safe ASCII
       (`0x20`–`0x7E` and `0x09`, answered 2026-12-15 — including JSON `\u0000`, `\r`, `\n`,
       `\u007f` and non-ASCII UTF-8 vectors, all refused `400 bad_request` in the route
       check), invalid `tracestate` key/value (`Upper=1`, `noequals`, `a=1,a=2`, illegal
       chars);
     - **refusal precedence and atomicity (proven distinctly):**
       1. paired conflicting rows (a W3C-invalid `trace_context` row and an
          oversized-payload row) tested in **both** row orders — both answer
          `413 payload_too_large`;
       2. malformed JSON shape (`trace_context` missing `traceparent` / wrong type /
          unknown key) paired with an oversized payload — answers `400 bad_request`
          pinning serde's 0-based `records[n]` path;
       3. batch atomicity as a separate case — valid row 1 + W3C-invalid `trace_context`
          row 2 answers `400 bad_request` naming `row 2:`, with row 1 NOT applied;
     - **uncapped lease read (`GET /consumers/{consumer_id}/lease`):** start the service
       with `--max-pull-batch 1`, hold several records across multiple pulls
       (`PullClaimsFrontPocket` and `PullWithinLease`) with distinct origins and one
       absent origin (plus ack/nack marks), and assert the lease read returns the **whole
       marked held set** with each record's exact `trace_context` (omitted when absent);
   - `PocketRecords` contract suite covering `Version` (including `supersede` returning
     the full loser `Version`) with no context-dropping defaults (`K15`), updated
     `tests/queue/counting.rs`, updated `src/queue.rs` `RcRecords` `compile_fail` doctest
     (verified still failing for `Send + Sync`), and `crates/pachinko` unit tests over
     every `thiserror` validator variant (`K17`).
5. **Library, double and service implementation (`rust-change` skill).** Never merge or
   cherry-pick `spike/t69-trace-propagation` (`b750c55..46b28f1`). Implement `TraceContext`
   and `Version` in `crates/libpachinko` (`#[non_exhaustive]`, `Send + Sync + 'static`,
   `Clone`, `Debug`, `PartialEq`, `Eq`, `Hash`, asserting doctests on every new public
   item [`K16`]; update `src/ids.rs`, `src/queue/renew.rs` [`keep_ended` and
   `Queue::release`], `src/queue.rs` [`RcRecords` doctest], `src/records.rs` [`Version`
   and `supersede` returning loser `Version`, zero context-dropping defaults `K15`], and
   all store/queue modules; zero new crates and zero new effect traits). Implement the
   matching model and rules in `double/`. Implement `crates/pachinko/src/trace_context.rs`
   (`thiserror` error enum [`K17`]) and wire `PUT /records/{*name}`, `POST /records`,
   `pull`, `lease_read` and `actor.rs` (including preventing positional array `PUT` bodies
   and `POST /records` rows from setting `trace_context`, as settled at step 2) with zero
   changes to `Cargo.toml` or `Cargo.lock`. Run `just fmt-check`, `just clippy`,
   `just test`, `just test-doc-default`, `just test-loadgen`, `just coverage`, `just doc`,
   `just effects` and `just python-double`.
6. **Handbook, catalog and changelog (`review-docs` skill).** Update:
   - `docs/reference/http-api.md` (examples, `trace_context` schema, JSON-only origin,
     route check after `413 payload_too_large`, `bad_request` error row, uncapped lease
     read, no baggage);
   - `docs/explanation/security-model.md` (local per-version caps, unbounded aggregate
     memory under `NeverRefusedForCapacity`, uncapped lease read, no baggage);
   - `docs/reference/configuration.md` (per step 2: fixed local constants, no new CLI
     flag);
   - `docs/reference/testing.md` (new `SNNN` rows, **each** naming both a Rust owner and a
     Python double mirror) and `double/tests/test_coverage.py` (`SCENARIO_COUNT`);
   - `docs/reference/api.md`, `crates/libpachinko/README.md`,
     `docs/explanation/architecture.md`, `double/README.md`, `double/SPEC-NOTES.md`;
   - `docs/decisions/0033-distributed-tracing-context-propagation.md` (update the Status
     callout from `accepted, not yet implemented` to
     `accepted, landed <YYYY-MM-DD> under .scratch/tickets/T70-trace-context-propagation.md`) AND
     `docs/decisions/README.md` (update the `Decision 0033` sentence under
     `## The numbering`, removing `not yet implemented` and changing
     `(landed by T70 after T60)` to `(landed by T70 on <YYYY-MM-DD>)`). In the body of
     `0033`, bring every pending claim up to date and leave the quoted rulings as they are:
     "Once `T70` lands" and "`T70` implements and tests it" in item 2, item 7 ("What is not
     built yet", "**not yet implemented**", "will land"), "The shed reader is unlanded"
     (the fields are now stored; `T39`'s reader still is not there) and "Cross-layer work
     in `T70`" (including "waits on `T60`");
   - `docs/explanation/distributed-tracing.md`: an implemented note, the three
     `not yet implemented` statements (the introduction, "Recommendation put to the
     maintainer" and "Related pages"), "Once implemented in T70" under "Shed retention",
     and "Current state" (including the sentence that callers "cannot attach trace fields
     outside `payload`"), whose four facts and pending-ticket paragraph are rewritten for
     the landed contract (or put in past tense as the state before `T70`, with the date,
     leaving no present-tense claim that callers cannot attach trace fields outside
     `payload`);
   - `CHANGELOG.md` (both `Unreleased` sections, recording breaking `libpachinko` public
     API changes).
   Run `just check-docs` and `just python-double`.
7. **Close (`project-check` skill).**
   - Run exact-ref `git fetch origin` for `"${T70_BASE:?}"` AND
     `refs/heads/spike/t69-trace-propagation:refs/remotes/origin/spike/t69-trace-propagation`
     (network, authorised by this step; fail closed on fetch error). Merge or rebase onto
     `"${T70_BASE:?}"` (`CONVENTIONS.md` §11) and verify again that `T60` (frontmatter
     `status: done` and its multi-segment `PUT` HTTP test `"${T60_PUT_TEST:?}"`), `T71`
     (frontmatter `status: done`),
     `docs/decisions/0033-distributed-tracing-context-propagation.md` and
     `docs/explanation/distributed-tracing.md` are all present on `"${T70_BASE:?}"`.
   - Run `just plan-spec pachinko` and confirm every obligation is reconciled against an
     executed test.
   - Write the hand-back notes on the closing candidate while keeping `status: todo`, and
     lint shell fences while still `todo`: run
     `prek run shell-fences --files .scratch/tickets/T70-trace-context-propagation.md` and quote
     its passing output showing a nonzero count of fences checked for `T70`.
   - **Commit the closing candidate** (still `status: todo`) and confirm
     `git status --short --untracked-files=all` prints nothing, so that the review below
     sees every staged, unstaged and new file.
   - **Adversarial review** (`CONVENTIONS.md` §14, checkpoint `T70-3`, Codex Sol + Codex
     Astra, both lenses) **over that committed candidate BEFORE the final commit**
     (`review-change` questions included). Check specifically:
     - **Spike provenance review:** first confirm `git diff "${T70_BASE:?}...HEAD"` is
       **non-empty** (stop and fail if empty or if anything was left uncommitted), then
       compare that non-empty diff with the spike range
       `b750c55..46b28f1a0420888a6dcb4c06c725b4b7120fc622` to confirm no spike hunks were
       cherry-picked or copied verbatim and no OpenTelemetry crate was added.
     - Does any `PocketRecords` method silently drop context, or does `supersede` fail to
       return the full loser `Version`? Does `RcRecords` still fail to compile for its
       intended `Send + Sync` reason? Does every new public item carry an asserting
       doctest?
     - Does `crates/pachinko` use a `thiserror` validation error enum? Is a JSON array for
       `trace_context` refused `400 bad_request` at every length, is an explicit
       `"tracestate": null` refused `400 bad_request`, and is a positional JSON array `PUT`
       body or `POST /records` batch row prevented from setting `trace_context`, on both
       routes? Can an HTTP header leak into stored origin, or can invalid W3C syntax
       outrank `413 payload_too_large`? Is a 55-byte future `traceparent` without `-`
       accepted, and is a future suffix restricted to header-safe ASCII (`0x20`–`0x7E` and
       `0x09`)?
     - Do `SupersededRecord` and `DeadLetter` retain both `traceparent` and `tracestate`
       verbatim until decay? Does an untraced winning publish ever inherit context across
       queued replacement, deferred replacement or first deferral?
     - Do both Decision `0033` and `docs/decisions/README.md` reflect the landed status?
   - Apply every valid finding from `T70-3`. If any review fix edits a shell fence, keep
     (or flip back) `status: todo` and rerun `prek run shell-fences`, quoting the updated
     nonzero fence count.
   - Record `T70-3` verdicts and actions in the hand-back, set `status: done` here and in
     `.scratch/tickets/README.md`, and make the final commit.
   - Run Verification (including `just check-toolchain` and `just check`) at that
     resulting final `HEAD`, and requote every Verification output headed by it
     (`CONVENTIONS.md` §11), leaving `git status --short --untracked-files=all` empty.
   - **Authorisation required:** pushing the branch and opening the pull request are each
     asked for separately.

## Acceptance criteria

- `T70_BASE` and `T60_PUT_TEST` were set and exported at step 0; `T60` (both strict
  frontmatter `status: done` and its own multi-segment `PUT` HTTP test existing on
  `"${T70_BASE:?}"` and passing with `1 passed`), `T71` (strict frontmatter
  `status: done`), Decision `0033` and `docs/explanation/distributed-tracing.md` were
  verified on `"${T70_BASE:?}"` both at step 0 and at step 7 close; and
  `just check-toolchain` ran green before the untouched baseline `just check`.
- Step 2's answers from the maintainer are quoted and dated in the hand-back before any
  specification or code commit settled open implementation details.
- `docs/specs/pachinko.allium` models optional per-version `TraceContext` on `Record`
  (active/deferred and held), `SupersededRecord` and `DeadLetter`, extends
  `HeldCopiesAgree`, exposes `held_trace_context` on `Consuming` across both
  `PullClaimsFrontPocket` and `PullWithinLease`, adds **no new refusal**, passes
  `just check-specs` and `just analyse-specs`, and every new or shifted
  `just plan-spec pachinko` obligation is reconciled with an executed test (with a
  closing `just plan-spec pachinko` run quoted).
- `quint/pachinko.qnt` and `quint/mutants/` model per-version trace context (origin on
  each `HandedRecord`, modelling both `NoTrace` and distinguishable origins) over the
  step-2-confirmed reachable transitions with new caught mutant(s); `just check-quint`
  and `just verify-quint` (gated by `just quint-needed` under Decision `0028`, with the
  verdict and any `tree` reuse verdicts quoted per `CONVENTIONS.md` §11) pass without
  lowering `quint/verify.txt`; any `pass-shards` or `mutant-shards` change updated
  `.github/workflows/ci.yml` in the same ticket with per-job timing evidence under
  Decision `0022`'s 20-minute ceiling; Decision `0028`'s `scripts/quint-exempt-paths.txt`
  and `scripts/quint-local-paths.txt` maintenance rules are obeyed (and
  `just test-ci-changes` passes); and any landed `T67` contract is satisfied.
- `crates/libpachinko` uses pure `Version` and `TraceContext` value structs
  (`#[non_exhaustive]`, `Send + Sync + 'static`, `Clone`, `Debug`), updates `src/ids.rs`,
  `src/queue/renew.rs` (`keep_ended` and `Queue::release` returning
  `Result<(PocketFate, LeaseId), LeaseActionError>`), `src/queue.rs` (`RcRecords`
  `compile_fail` doctest still failing for `Send + Sync`) and `tests/queue/counting.rs`,
  has zero context-dropping `PocketRecords` default methods (`K15`), returns the full
  loser `Version` from `PocketRecords::supersede`, carries asserting doctests on every new
  public item (`K16`, passing `just test-doc-default`), adds zero dependencies or new
  effect traits (`just effects` passes), proves held-context projection in both
  `PullWithinLease` and `PullClaimsFrontPocket`, and passes `K12` shed/dead-letter
  retention and `K14` deferred-supersede plus all three separate untraced-winner tests.
- `double/` matches `pachinko.allium` and passes `just python-double` with updated
  `SCENARIO_COUNT`, and every new `docs/reference/testing.md` catalog row names both a
  Rust owner and a Python double mirror.
- `crates/pachinko` refuses a JSON array for `trace_context` and an explicit
  `"tracestate": null` with `400 bad_request` on both `PUT` and batch rows (the
  one-element and two-element arrays a derived struct accepts included), prevents a
  positional JSON array `PUT` body or `POST /records` batch row from setting
  `trace_context` (per step 2, with rejection tests on both routes), enforces
  header-safe ASCII (`0x20`–`0x7E` and `0x09`, answered 2026-12-15) on future-version
  `traceparent` suffixes, validates `trace_context` with a `thiserror` error enum (`K17`),
  enforces Decision `0033`'s JSON-only origin, HTTP header non-fallback and ignore,
  no-baggage policy, verbatim byte-for-byte storage (`K05`, including 55-byte future
  `traceparent` without `-`, exact `512`-byte / `32`-member `tracestate` boundaries with
  one-over failing controls, and raw JSON fixtures on both `PUT` and batch rows), refusal
  precedence (paired conflicting rows in both orders, malformed-shape + oversized-payload
  pair, separate batch-atomicity case), uncapped `--max-pull-batch 1` multi-pull lease
  recovery, and a `> 128` distinct-origins batch round trip.
- Zero OpenTelemetry crates appear in `Cargo.toml` or `Cargo.lock`; Verification fails
  closed across the full spike commit range (`b750c55..46b28f1`), proving neither
  `adf467009fe18c58e84822478acb07619cb423c5` nor
  `46b28f1a0420888a6dcb4c06c725b4b7120fc622` is an ancestor of `HEAD` or `"${T70_BASE:?}"`;
  and `T70-3` completed the explicit provenance diff over a non-empty
  `git diff "${T70_BASE:?}...HEAD"` against the spike.
- `docs/reference/http-api.md`, `docs/explanation/security-model.md`,
  `docs/reference/configuration.md` (as settled at step 2), `docs/reference/testing.md`,
  `docs/reference/api.md`, `docs/explanation/architecture.md`,
  `docs/decisions/0033-distributed-tracing-context-propagation.md` (updated Status callout
  and body), `docs/decisions/README.md` (updated Decision `0033` status text),
  `docs/explanation/distributed-tracing.md`, `crates/libpachinko/README.md` and
  `CHANGELOG.md` are updated and `just check-docs` passes.
- `just test-loadgen` passes.
- All three §14 adversarial reviews (`T70-1`, `T70-2`, `T70-3`, Codex Sol + Codex Astra)
  ran (with `T70-3` over the closing candidate before the final commit), valid findings
  were fixed, `prek run shell-fences` ran while `todo`, Verification exited `0` and was
  requoted at the resulting final `HEAD`, `just check` ends with
  `All checks passed and the worktree is unchanged.`, and
  `git status --short --untracked-files=all` prints nothing.

## Verification

Export `T70_BASE` as the integration base ref confirmed at pickup (`origin/quint-spec`
today, or `origin/main` under `CONVENTIONS.md` §11 once `quint-spec` merges) and export
`T60_PUT_TEST` as the exact test name of `T60`'s own HTTP integration test in
`crates/pachinko/tests/http.rs` on `"${T70_BASE:?}"` for `PUT` on a multi-segment record
name; the block stops at once if either is unset, and neither has a default. `just verify-quint`
below runs through `just quint-needed branch "${T70_BASE:?}"` (Decision `0028`); to reuse
a standing quoted green run from commit `<C>` instead of rerunning after a non-Quint fix
round or base merge, quote `just quint-needed tree HEAD 2>&1` as `verify-quint=false` beside
the run (without editing inputs while it runs), run `just quint-needed tree <C> 2>&1` itself
on the later tree and quote its two lines (since the conditional captures the verdict), and
switch the conditional to `tree <C>` (`CONVENTIONS.md` §11). If `T60`
placed its multi-segment `PUT` HTTP test in another `crates/pachinko/tests/*.rs` target,
update the `git show` path and `--test http` flag the same way. Each command's exit status
is quoted (`CONVENTIONS.md` §11, "Checks fail closed"), and the block ends with an
aggregate exit code (`exit "$fail"`). Uses POSIX `grep -E`, `grep -F` and `awk` (never
`rg` and never `\b`). Run with `$HOME/.cargo/bin` ahead of `.pixi` on `PATH` per
`CONVENTIONS.md` §13.

```bash
set -o pipefail
fail=0
: "${T70_BASE:?set T70_BASE to the integration base ref confirmed at pickup}"
: "${T60_PUT_TEST:?set T60_PUT_TEST to the exact name of the T60 multi-segment PUT HTTP test on T70_BASE}"
spike_fork="b750c55"
spike_tip="46b28f1a0420888a6dcb4c06c725b4b7120fc622"
spike_expected=(
  "adf467009fe18c58e84822478acb07619cb423c5"
  "46b28f1a0420888a6dcb4c06c725b4b7120fc622"
)

mkdir -p ai_tmp; rc=$?; echo "mkdir ai_tmp: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi
rm -f ai_tmp/t70-just-check.txt ai_tmp/t70-spike-commits.txt ai_tmp/t70-0033-status.txt ai_tmp/t70-readme-0033.txt ai_tmp/t70-base-t60.txt ai_tmp/t70-base-t71.txt ai_tmp/t70-base-http-tests.txt ai_tmp/t70-t60-put-test.txt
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

# Require YAML frontmatter with a closing --- and a single status value of exactly done.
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

# Base ref check: "${T70_BASE:?}" is an ancestor of HEAD and has T60, T71, decision 0033 and distributed-tracing.md (fail closed).
git merge-base --is-ancestor "${T70_BASE:?}^{commit}" HEAD
base_head_rc=$?; echo "base ancestor of HEAD (${T70_BASE:?}): exit $base_head_rc"
if [ "$base_head_rc" -ne 0 ]; then fail=1; fi
git show "${T70_BASE:?}:.scratch/tickets/T60-record-names-and-put-route.md" >| ai_tmp/t70-base-t60.txt
t60_show_rc=$?; echo "read T60 on base: exit $t60_show_rc"
if [ "$t60_show_rc" -ne 0 ]; then
  fail=1
else
  t60_status=$(frontmatter_status ai_tmp/t70-base-t60.txt)
  t60_status_rc=$?; echo "T60 frontmatter status on base: '${t60_status}' (exit $t60_status_rc, want done)"
  if [ "$t60_status_rc" -ne 0 ] || [ "$t60_status" != "done" ]; then fail=1; fi
fi
# Verify T60's PUT route by behaviour: the base's own multi-segment PUT HTTP test must exist and pass.
if ! grep -E -q '^[A-Za-z_][A-Za-z0-9_]*(::[A-Za-z_][A-Za-z0-9_]*)*$' <<< "${T60_PUT_TEST:?}"; then
  echo "T60_PUT_TEST identifier check: exit 1 (invalid Rust test path '${T60_PUT_TEST:?}')"
  fail=1
else
  t60_put_fn="${T60_PUT_TEST##*::}"
  git show "${T70_BASE:?}:crates/pachinko/tests/http.rs" >| ai_tmp/t70-base-http-tests.txt
  base_http_rc=$?; echo "read base HTTP tests: exit $base_http_rc"
  if [ "$base_http_rc" -ne 0 ]; then
    fail=1
  else
    grep -E -n "fn[[:space:]]+${t60_put_fn}[[:space:]]*[(]" ai_tmp/t70-base-http-tests.txt
    base_put_fn_rc=$?; echo "T60 multi-segment PUT test exists on base (${t60_put_fn}): exit $base_put_fn_rc"
    if [ "$base_put_fn_rc" -ne 0 ]; then fail=1; fi
  fi
  INSTA_UPDATE=no cargo test --locked -p pachinko --all-features --test http -- --exact "${T60_PUT_TEST:?}" 2>&1 | tee ai_tmp/t70-t60-put-test.txt
  put_test_rc=$?; echo "T60 multi-segment PUT test run: exit $put_test_rc"
  grep -E -n 'test result: ok\. 1 passed; 0 failed; 0 ignored;' ai_tmp/t70-t60-put-test.txt
  put_passed_rc=$?; echo "T60 multi-segment PUT test passed (1 passed): exit $put_passed_rc"
  if [ "$put_test_rc" -ne 0 ] || [ "$put_passed_rc" -ne 0 ]; then fail=1; fi
fi
git show "${T70_BASE:?}:.scratch/tickets/T71-review-tracing-research.md" >| ai_tmp/t70-base-t71.txt
t71_show_rc=$?; echo "read T71 on base: exit $t71_show_rc"
if [ "$t71_show_rc" -ne 0 ]; then
  fail=1
else
  t71_status=$(frontmatter_status ai_tmp/t70-base-t71.txt)
  t71_status_rc=$?; echo "T71 frontmatter status on base: '${t71_status}' (exit $t71_status_rc, want done)"
  if [ "$t71_status_rc" -ne 0 ] || [ "$t71_status" != "done" ]; then fail=1; fi
fi
git cat-file -e "${T70_BASE:?}:docs/decisions/0033-distributed-tracing-context-propagation.md"
decision_0033_on_base_rc=$?; echo "decision 0033 on base: exit $decision_0033_on_base_rc"
if [ "$decision_0033_on_base_rc" -ne 0 ]; then fail=1; fi
git cat-file -e "${T70_BASE:?}:docs/explanation/distributed-tracing.md"
explanation_on_base_rc=$?; echo "explanation page on base: exit $explanation_on_base_rc"
if [ "$explanation_on_base_rc" -ne 0 ]; then fail=1; fi

# Positive control: tracing stays in each manifest and the lockfile, one grep per file,
# because one grep over several files exits 0 when any of them matches.
for tracing_file in Cargo.toml crates/pachinko/Cargo.toml Cargo.lock; do
  grep -F -c 'tracing' "$tracing_file"
  rc=$?; echo "tracing positive control ${tracing_file}: exit $rc"
  if [ "$rc" -ne 0 ]; then fail=1; fi
done

# Zero OpenTelemetry crates in manifests or lockfile (grep must exit 1 with empty output).
otel_hits=$(grep -n -i 'opentelemetry' Cargo.toml crates/libpachinko/Cargo.toml crates/pachinko/Cargo.toml Cargo.lock)
otel_rc=$?
printf '%s\n' "$otel_hits"
if [ "$otel_rc" -eq 1 ] && [ -z "$otel_hits" ]; then
  echo "no-opentelemetry-crates: exit 0"
else
  echo "no-opentelemetry-crates: exit 1 (rc=$otel_rc)"
  fail=1
fi

# Fail-closed spike non-merge guard over the full spike range b750c55..46b28f1.
# Step 7 fetched refs/heads/spike/t69-trace-propagation; any missing object or read error fails.
# A shallow boundary hides ancestors, so merge-base would answer 1 for a real one: require full history.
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

# Decision 0033 Status callout and docs/decisions/README.md both reflect landed status (not a bare token).
awk '/^> \*\*Status:/{flag=1} flag{print} flag && /^$/{exit}' docs/decisions/0033-distributed-tracing-context-propagation.md >| ai_tmp/t70-0033-status.txt
awk_0033_rc=$?; echo "extract Decision 0033 status callout: exit $awk_0033_rc"
if [ "$awk_0033_rc" -ne 0 ] || [ ! -s ai_tmp/t70-0033-status.txt ]; then fail=1; fi
grep -n -i 'not yet implemented' ai_tmp/t70-0033-status.txt
stale_0033_rc=$?; echo "decision 0033 status callout no stale not-yet-implemented: exit $stale_0033_rc (want 1)"
if [ "$stale_0033_rc" -ne 1 ]; then fail=1; fi
grep -E -n '^> \*\*Status: accepted, landed [0-9]{4}-[0-9]{2}-[0-9]{2} under' ai_tmp/t70-0033-status.txt
status_0033_rc=$?; echo "decision 0033 landed status line: exit $status_0033_rc"
if [ "$status_0033_rc" -ne 0 ]; then fail=1; fi

awk '/^Decision 0033 /{flag=1} flag{print} flag && /^$/{exit}' docs/decisions/README.md >| ai_tmp/t70-readme-0033.txt
readme_awk_rc=$?; echo "extract Decision 0033 text from decisions README: exit $readme_awk_rc"
if [ "$readme_awk_rc" -ne 0 ] || [ ! -s ai_tmp/t70-readme-0033.txt ]; then fail=1; fi
grep -n -i 'not yet implemented' ai_tmp/t70-readme-0033.txt
readme_stale_rc=$?; echo "decisions README 0033 no stale not-yet-implemented: exit $readme_stale_rc (want 1)"
if [ "$readme_stale_rc" -ne 1 ]; then fail=1; fi
grep -E -n 'landed by T70 on [0-9]{4}-[0-9]{2}-[0-9]{2}' ai_tmp/t70-readme-0033.txt
readme_landed_rc=$?; echo "decisions README 0033 landed status text: exit $readme_landed_rc"
if [ "$readme_landed_rc" -ne 0 ]; then fail=1; fi

# No pending claim about this ticket survives in the body of 0033 or on the analysis page.
grep -n -E 'accepted, not yet implemented|accepted ruling \(not yet implemented\)|\*\*not yet implemented\*\*|Once .T70. lands|Once implemented in T70|cannot attach trace fields outside .payload.|waits on .T60.' \
  docs/decisions/0033-distributed-tracing-context-propagation.md docs/explanation/distributed-tracing.md
pending_rc=$?; echo "no pending T70 claims in 0033 or distributed-tracing: exit $pending_rc (want 1)"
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

- **Allium 3.6.1 representation of `TraceContext`** and any resulting obligation-ID
  changes: trialled at step 1 and confirmed with the maintainer at step 2 before editing
  `docs/specs/pachinko.allium`.
- **`libpachinko` public API shape for `TraceContext` and `Version`** (replacing wide
  `PocketRecords` parameter lists without context-dropping defaults [`K15`], returning
  the full loser `Version` from `supersede`, and adding asserting doctests on every new
  public item [`K16`]): confirmed at step 2.
- **Quint model scope, finite trace-tag domain, mutants and CI shard budget** (noting
  which transitions are unmodelled on the base and whether any need a scope decision,
  putting origin on each `HandedRecord`, keeping every `.github/workflows/ci.yml`
  `quint-part` leg under Decision `0022`'s 20-minute ceiling if `pass-shards` or
  `mutant-shards` moves, and obeying Decision `0028`'s `scripts/quint-exempt-paths.txt`
  maintenance rule): confirmed at step 2.
- **Exact `thiserror` error variants (`K17`), `400 bad_request` wire messages and
  `docs/reference/configuration.md` fixed-constants note:** confirmed at step 2.
- **Existing positional JSON array acceptance on derived request structs (`PublishBody`,
  `BatchBody`, `BatchRow` and sibling request structs):** serde's derive reads
  `{"records": [["p", "k", 1, "YQ=="]]}` as one valid row on `23f2ebb` (a decode probe in
  `T69`, not a request to the service), although `docs/reference/http-api.md` documents
  objects. That existing behaviour is not `T69`'s to change; `T70` puts it to the
  maintainer at step 2 to settle whether `PublishBody` and `BatchRow` move to map-only
  decoders or only refuse positional arrays carrying `trace_context` (with rejection tests
  on both `PUT` and `POST /records` either way), leaving other older request bodies
  outside `T70` unless the maintainer says otherwise.
