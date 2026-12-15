---
title: "Decision 0033: Distributed tracing: per-version W3C trace context, no service spans"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_distributed_tracing]
requires: []
---

# Decision 0033: Distributed tracing: per-version W3C trace context, no service spans

> **Status: accepted, not yet implemented (ruled 2026-12-12 under
> `tickets/T69-distributed-tracing-research.md`).** Pachinko adopts **Option C**: a
> first-class, optional W3C Trace Context field (`trace_context`) attached to **one
> version of a record**, retained on `SupersededRecord` and `DeadLetter` until decay or
> early reclaim, carried only in JSON publish bodies and returned on pull and lease reads,
> with no service-side spans and no OpenTelemetry dependency. One vertical follow-up
> ticket (`T70`, after `tickets/T60-record-names-and-put-route.md`) lands this contract
> end to end; `T69` changed no specification, crate, double, Quint model, `Cargo.toml` or
> `Cargo.lock`, and the throwaway spike (`spike/t69-trace-propagation` at `46b28f1`) is
> evidence only and is never merged or cherry-picked.

## Context

On 2026-12-10 the maintainer asked how distributed traces should travel from a publishing
service, through pachinko, to a consuming service — covering W3C Trace Context, W3C
Baggage, OpenTelemetry messaging conventions, comparable queues and brokers, supersede
and redelivery semantics, batch publish and pull, service-side spans across the
`libpachinko` effects boundary, and wire-format validation, limits and sampling.

Before this decision:

- `crates/pachinko` uses `tracing` and `tracing-subscriber` solely for structured log
  lines to standard error (`fmt` only, no `#[instrument]`; see
  [Decision 0007](0007-dependency-policy.md)). No OpenTelemetry crate is a dependency
  anywhere in the workspace, and `libpachinko` carries no tracing or telemetry dependency.
- In [`pachinko.allium`](../specs/pachinko.allium), a `Record` has no header or metadata
  field: beside its key, rank and opaque `payload` (bytes pachinko never reads), it holds
  only queue state (`position`, `status`, `held_rank`, `held_payload`, `mark`, `nacked_at`
  and `deferred_position`).
- Every JSON request body carries `#[serde(deny_unknown_fields)]` and refuses unknown
  fields with `400 bad_request`, and no HTTP route extracts `traceparent`, `tracestate` or
  `baggage` headers ([HTTP API](../reference/http-api.md)).

Research across six primary standards and fifteen split queues and brokers (including paid
and Pro editions) is recorded in
[Prior art](../explanation/prior-art.md#evidence-for-distributed-tracing-across-queues-and-brokers),
and the full design analysis is in
[Distributed tracing](../explanation/distributed-tracing.md). Three empirical findings
shaped the decision:

1. Across the 15 surveyed queues and brokers observed on 2026-12-11, none was found to
   enable OpenTelemetry client tracing by default (`0 / 15`), and Temporal (`1 / 15`, off
   by default) was the only server found emitting OpenTelemetry spans itself (Google Cloud
   Pub/Sub's managed service was not verified; Azure Service Bus's was not found).
2. Every system with official or contrib end-to-end propagation stores trace context in a
   slot kept apart from the application's body or arguments.
3. OpenTelemetry's messaging conventions and CloudEvents' distributed-tracing extension
   both separate the **origin (creation) context** attached per record from the **per-hop
   HTTP transport context**. OpenTelemetry's conventions alone also default to **span
   links** rather than parent-child edges across queued or batched work; the CloudEvents
   extension says which context is carried and sets no span topology.

On 2026-12-11, at Stop 1 of `tickets/T69-distributed-tracing-research.md`, the maintainer
clarified that the 2026-12-10 request's phrase "stored with the pocket" meant the record,
narrowing the attachment comparison to **one version of a record** vs **the record slot**
(pocket-level attachment was not studied) and confirming a comparison of retaining vs
dropping context on shed entries (retaining as the primary candidate). A throwaway Option C
spike on `spike/t69-trace-propagation` (forked from `b750c55`, tested clean at `46b28f1`,
with `opentelemetry 0.31.0` and `opentelemetry_sdk 0.31.0` as dev-dependencies on the spike
branch alone) then proved end-to-end trace propagation across `pachinko`'s HTTP router and
owner task without adding any effect trait or telemetry call to `libpachinko`, and surfaced
five implementation lessons (recorded in `tickets/T69-distributed-tracing-research.md`).

Before the Stop 4 ruling, an outside read from Codex Astra (`gpt-6-astra`) on fit with
encoded intent agreed with the options and policies 1 to 8 as ruled below.

## Options considered

Five architecture options were weighed in
[Distributed tracing](../explanation/distributed-tracing.md#options), beside the attachment
point and shed-retention choices:

| Option | Summary | Why chosen or not taken |
| --- | --- | --- |
| **A — None** | Callers wrap trace context inside the opaque base64 `payload`. | Not taken: counts toward `--max-payload-bytes` and retained memory, forces a custom cross-language envelope codec instead of standard propagation, and hides trace IDs from future read-only shed inspection. |
| **B — Opaque metadata map** | Bounded `metadata: map<string, string>` per version (or record slot). | Not taken: opens a general-purpose caller metadata surface on an unauthenticated service (inviting baggage, PII or routing-hint sprawl under `NeverRefusedForCapacity`) and requires reserved-key rules and larger caps. |
| **C — First-class W3C `trace_context` field (adopted)** | Structured optional `{ "traceparent", "tracestate" }` per version, returned on pull and lease reads; pachinko emits no spans and takes no OTel dependency. | **Chosen:** cleanly separates per-version origin context from opaque payloads, tightly bounds per-version bytes, preserves `libpachinko` purity and owner-task throughput, and matches the prior-art baseline. |
| **D — Option C plus service-side OTel spans** | Adds opt-in pachinko HTTP/queue spans via **D1** (service-only in `crates/pachinko` driven by pure outcomes) or **D2** (a `libpachinko` effect trait). | Not taken now: adds OTel SDK/exporter dependencies, hot-path span allocation and sampling DoS surface on an unauthenticated API; D2 would also require a new effect decision under [Decision 0003](0003-effects-behind-traits.md) and a mechanical ban plus proving fixture under [Decision 0008](0008-std-library.md). |
| **E — Option C plus opt-in pluggable hook** *(found by research)* | Option C carrier plus either **E1** (D1 behind a Cargo feature and runtime flag) or **E2** (a replaceable service-side observer trait). | Deferred as the future path if service-side spans are ever wanted: a later, separate decision would adopt the **E1** shape (driven by pure outcomes, never a `libpachinko` effect trait). |

For attachment point, **record-slot attachment** (a single context field on `Record`) was
rejected because `DeferBehindHeldVersion` holds version A and deferred version B on the
same `Record` simultaneously: one slot must either overwrite A's context while A is still
held (corrupting lease reads, settle links and dead-letter attribution) or drop B's origin.
For shed entries, **dropping context on shed** and a **hybrid `traceparent`-only shed
variant** were weighed against **retaining both `traceparent` and `tracestate`**, carrying
forward the maintainer's 2026-11-24 ruling on shed queues ("An operator lists both shed
queues, read-only. There is no replay and no consuming.", recorded in deferred
`tickets/T39-decide-q2-q6.md`).

## Decision

**Ruled by the maintainer on 2026-12-12**, at Stop 4 (step 11) of
`tickets/T69-distributed-tracing-research.md`. Every answer below is quoted verbatim from
the Stop 4 question dialog; "(Recommended)" marks the option suggested in the dialog.

| Stop 4 item | Ruling (2026-12-12) | Summary |
| --- | --- | --- |
| 1. Option | `"C now (Recommended)"` | First-class W3C `trace_context` field; pachinko emits no spans and takes no OTel dependency. Any future service spans are a separate decision (E1 shape, pure outcomes, never a `libpachinko` effect trait). |
| 2. Attachment and shed | `"Version; retain both fields (Recommended)"` | One context per version; `SupersededRecord` and `DeadLetter` keep both `traceparent` and `tracestate` until decay or early reclaim. |
| 3. Semantics | `"Adopt as written (Recommended)"` | Adopt the six worked cases and the batch link and truncation policy in [Distributed tracing](../explanation/distributed-tracing.md) as written. |
| 4. Wire | `"JSON only, 400, no baggage (Recommended)"` | Origin travels only in JSON publish bodies (single `PUT` and batch rows); HTTP trace headers describe the hop and are never stored; malformed `trace_context` is refused `400`; invalid HTTP trace headers are ignored; flags preserved, consumer samples; no W3C Baggage. |
| 5. Values | `"Verbatim, caps, 400 over (Recommended)"` | Store W3C-valid values verbatim byte for byte; version `00` is 55 bytes, future versions capped at 128 bytes; `tracestate` capped at 512 bytes and 32 members counting empties; over either cap is `400`. Local policy, not W3C validity limits. |
| 6. Refusals | `"Route 400, lease read uncapped (Recommended)"` | Shape at deserialisation; W3C and byte checks as a route check after `413 payload_too_large` before any batch row applies; plain `400 bad_request` (with row path in a batch); no new specification refusal; lease read returns the whole held set, uncapped. |
| 7. Record | `"Write 0033 now (Recommended)"` | Write Decision `0033` in `T69`, accepted and not yet implemented. |
| 8. Follow-ups | `"One T70 after T60 (Recommended)"` | One vertical follow-up ticket `T70`, depending on `T60`, landing Option C end to end; `T71` is unused. |

**Follow-up wire rulings by the maintainer on 2026-12-15** (during `T69-2` review of
`tickets/T69-distributed-tracing-research.md`, quoted verbatim from the question dialog):

- **Explicit `"tracestate": null` inside `trace_context`:** `"Refuse with 400 (Recommended)"`
  (refused `400 bad_request` at deserialisation).
- **Characters after the 55-byte prefix of a future-version `traceparent`:**
  `"Header-safe ASCII only (Recommended)"` — printable ASCII (`0x20` to `0x7E`, space
  included) and horizontal tab (`0x09`) stored uninterpreted; any other character refused
  `400 bad_request` in the route check.

### The contract as decided

1. **Architecture — Option C, no service spans, no OTel dependency.**
   Pachinko stores and returns a structured, optional W3C `trace_context` value per
   record version, emits no distributed trace spans itself, and adds zero OpenTelemetry
   dependencies to `Cargo.toml` or `Cargo.lock`. `libpachinko` adds no new tracing effect
   trait and no telemetry call, keeping only its existing `Clock` and `LeaseIds` effect
   traits ([Decision 0003](0003-effects-behind-traits.md),
   [Decision 0008](0008-std-library.md)). If pachinko ever emits service-side spans in the
   future, that requires a separate decision record taking the **E1** shape (opt-in
   service-only instrumentation in `crates/pachinko` driven by pure `libpachinko`
   outcomes, never a `libpachinko` effect trait); feature/flag design, duplicate HTTP
   header handling, rate-capped sampling and any benchmark gate against
   [Decision 0019](0019-service-runtime-tokio-and-http.md) are inputs to that future
   decision, not settled here.
2. **Per-version attachment and shed retention.**
   Once `T70` lands, each version of a record carries its own `Option<TraceContext>`
   (`traceparent` and optional `tracestate`):
   - A queued version carries its winning publish's origin context (or none).
   - While a record is held and a newer version is deferred behind it
     (`DeferBehindHeldVersion`), the held version keeps its own origin context and the
     deferred version keeps its own separately.
   - When a version is superseded, dropped as stale (`DropStalePublish`) or dead-lettered
     at lease end (`DeadLetterNacked*`), the resulting `SupersededRecord` or `DeadLetter`
     is expected to retain **both** `traceparent` and `tracestate` until decay
     (`SupersededRecordDecays` / `DeadLetterDecays`) or early capacity reclamation under
     `NeverRefusedForCapacity` (`T69` did not exercise shed retention; `T70` implements
     and tests it). An acked version is consumed and recorded nowhere.
3. **Propagation semantics and batch link policy.**
   The six worked cases in
   [Distributed tracing](../explanation/distributed-tracing.md#supersede-deferral-redelivery-dead-lettering-and-recovery-question-4)
   and the batch link-truncation policy in
   [Batch publish and batch pull](../explanation/distributed-tracing.md#batch-publish-and-batch-pull-question-5)
   are adopted as written:
   - Held version A never inherits deferred version B's context; when B is promoted at
     lease end, B carries only `O_B`, never `O_A`.
   - `DropStalePublish` leaves the stored version's context untouched and attaches the
     stale arrival's context to the `SupersededRecord` (`reason = stale`); an equal-rank
     rejection changes nothing and discards the incoming context.
   - A winning publish carrying no `trace_context` clears the context on the new version
     and never inherits the superseded version's context.
   - Release or lapse redelivery of an unsettled version (`RequeueUnsettledRecord`) keeps
     the publisher's origin context immutable so each consumer attempt links a fresh
     `process` span to that origin.
   - `GET /consumers/{consumer_id}/lease` returns each held record with its held origin
     context (subject to the active-lease caveat in `crates/pachinko/src/actor.rs`: a pull
     skipped before the owner task ran grants no lease and changes nothing).
   - Stored wire and queue `trace_context` values are never dropped for SDK span-link
     limits; client batch spans deduplicate only identical `(origin, link-attributes)` pairs
     and cap deterministically at the SDK limit (default `128`), recording total and
     dropped counts as span attributes.
4. **Wire format, HTTP headers, sampling and W3C Baggage.**
   - **JSON-only origin:** `trace_context` travels solely as an optional JSON field on
     single publish (once `T60` lands, `PUT /records/{*name}`) and on each row of
     `POST /records`, and is returned on each record in `POST /consumers/{consumer_id}/pull`
     batches and `GET /consumers/{consumer_id}/lease` replies (omitted when absent).
   - **No HTTP header fallback or merge:** HTTP `traceparent` and `tracestate` headers
     describe the per-hop HTTP transport only and are never stored as record origin, with
     no fallback on single `PUT` or batch rows and no merge with JSON `trace_context`.
     Invalid or duplicate HTTP trace headers are ignored (never failing the HTTP request,
     beyond `hyper`'s HTTP/1.1 syntax and header-count parser rejections).
   - **Strict JSON rejection:** on publish, `trace_context` omitted or `null` stores no
     context. Any other value must be a JSON **object**: an array, string, number or
     boolean is refused `400 bad_request`. The object requires a string `traceparent` (a
     lone `tracestate` is refused `400 bad_request`), refuses an explicit
     `"tracestate": null` with `400 bad_request` (ruled 2026-12-15:
     `"Refuse with 400 (Recommended)"`; a derived `Option<String>` reads `null` as absent,
     so the deserializer must refuse it explicitly), and refuses unknown fields and
     duplicate keys (`400 bad_request`). A derived serde struct with
     `#[serde(deny_unknown_fields)]` gives the missing-field, unknown-field and
     duplicate-key refusals but is not enough alone: serde's derive also reads a JSON
     array as the fields in order, so the implementation must refuse an array explicitly.
   - **Sampling:** pachinko preserves `traceparent` (including its `trace-flags` byte)
     verbatim and emits no spans; the consumer's sampler decides local export.
   - **No W3C Baggage:** pachinko never stores, returns or exports W3C `baggage`. Inbound
     `baggage` HTTP headers are ignored, and `trace_context` carries no `baggage` field.
5. **Verbatim value storage and local caps.**
   W3C-valid values are stored and returned **verbatim byte for byte** — never normalised
   or silently truncated — including `trace-flags` values above `02` (such as W3C Level 2
   flags), empty comma-separated `tracestate` members and optional whitespace (`OWS`).
   Three **local policy caps** (explicitly local pachinko policy, not W3C validity limits)
   bound per-version memory and wire size, with any excess refused `400 bad_request`:
   - **Version `00` `traceparent`:** exact `55` ASCII bytes
     (`00-<32 lowercase hex>-<16 lowercase hex>-<2 lowercase hex>`, forbidding all-zero
     `trace-id` and all-zero `parent-id`).
   - **Future `traceparent` versions (`01`–`fe`, version `ff` forbidden):** accepted under
     W3C Trace Context Section 3.2.4 forward-compatible parsing — a valid `55`-byte
     four-field prefix ending either immediately at byte `55` (end of string) or followed
     by `-` and further characters, which pachinko stores and never interprets — capped at
     **`128` bytes**. Ruled 2026-12-15 (`"Header-safe ASCII only (Recommended)"`): after
     the `-`, only printable ASCII (`0x20` to `0x7E`, space included) and horizontal tab
     (`0x09`) are accepted and stored uninterpreted; any other character is refused
     `400 bad_request` in the route check.
   - **`tracestate`:** empty or whitespace-only values are accepted; capped at **`512`
     bytes** (matching W3C's minimum recommended propagation length) and **`32`
     list-members**, **counting empty members**
     (`list = list-member 0*31( OWS "," OWS list-member )`), with valid W3C key/value
     syntax and no duplicate keys.
   - **Why these caps:** worst-case stored raw trace bytes per version are `567` bytes
     (version `00`) or `640` bytes (future version), keeping per-record encoded trace JSON
     near `1.1 KiB` (version `00`) or `1.25 KiB` (a 128-byte future version whose suffix
     is printable ASCII that JSON must escape) without opening an unbounded string field
     or silently altering caller trace data.
6. **Refusal order against [Decision 0025](0025-caller-contract.md) and uncapped lease
   read.**
   - **Transport vs domain boundary:** [Decision 0025](0025-caller-contract.md) puts
     wire-shape and encoding refusals on the transport side and queue-state / action-value
     refusals in [`pachinko.allium`](../specs/pachinko.allium). Under this ruling,
     `trace_context` adds **no new refusal in [`pachinko.allium`](../specs/pachinko.allium)**
     and leaves `Publishing`'s named refusal order untouched.
   - **Placement of the two new transport checks (relative to each endpoint's own landed
     order):**
     1. **Shape check at JSON deserialisation:** `trace_context` absent, `null`, or a
        JSON object (never an array) with required string `traceparent`, optional string
        `tracestate` (never `null`, ruled 2026-12-15), and no unknown or duplicate keys is
        checked at each route's deserialisation stage (`400 bad_request`, naming serde's
        0-based `records[n]` path on `POST /records`).
     2. **W3C syntax and local byte/member-cap check:** runs as a route check **after
        `413 payload_too_large`** and before any batch row is applied, answering plain
        `400 bad_request` (naming the row path on `POST /records`, refusing the whole
        batch before any row reaches the owner task).
     `tickets/T60-record-names-and-put-route.md` settles the single-publish
     `PUT /records/{*name}` route's own landed check order; this ruling places only the
     two stages above relative to each endpoint's landed order rather than fixing a single
     combined sequence across both routes.
   - **Uncapped lease read:** `GET /consumers/{consumer_id}/lease` returns the lease's
     entire held set with each record's stored `trace_context`, uncapped, so Case 6
     recovery never drops held records.
7. **What is not built yet.**
   This record is accepted and **not yet implemented**. `T69` makes no edit to
   `docs/specs/`, `crates/`, `quint/`, `double/`, `Cargo.toml` or `Cargo.lock`. One
   vertical follow-up ticket (`T70`, depending on `T60` and `T69`, leaving `T71` unused)
   will land the specification, Quint model, `libpachinko` (using a pure `Version` value
   struct with no context-dropping `PocketRecords` trait defaults), `double/`,
   `crates/pachinko` (with a `thiserror` validation error enum), tests, scenario catalog
   and handbook updates.

## Consequences

What improves:

- **End-to-end trace propagation with zero OTel runtime overhead.** Publishers and
  consumers propagate W3C Trace Context across single and batched publishes, pulls,
  deferrals, redeliveries and lease-read recoveries while `crates/pachinko` takes zero
  OpenTelemetry dependencies and incurs zero owner-task span allocation or exporter I/O.
- **Purity and invariants preserved.** `libpachinko` adds no new tracing effect trait and
  no telemetry crate (keeping only its existing `Clock` and `LeaseIds` effect traits under
  [Decision 0003](0003-effects-behind-traits.md) and
  [Decision 0008](0008-std-library.md)), `pachinko.allium` gains no new named refusal
  ([Decision 0025](0025-caller-contract.md)), and opaque `payload` bytes stay untouched.
- **Accurate per-version attribution.** Held versions, deferred versions and shed entries
  each keep their own origin context without cross-version corruption during
  `DeferBehindHeldVersion`.
- **Clean upgrade path to service spans.** Nothing here forecloses a future separate
  decision adopting Option E1 in `crates/pachinko`.

What hurts and honest limits:

- **Aggregate memory remains unbounded under `NeverRefusedForCapacity`.** Per-version caps
  (`567` bytes for version `00`, `640` bytes for future versions) and TTL decay bound the
  per-version multiplier, **not** total resident memory: live records stay unbounded under
  `NeverRefusedForCapacity` ([Security model](../explanation/security-model.md#request-shape-limits)),
  and early shed reclamation is not yet implemented in `crates/pachinko`. Keeping both
  `traceparent` and `tracestate` on `SupersededRecord` and `DeadLetter` increases shed
  memory proportionally under high supersede or nack churn.
- **The shed reader is unlanded.** Once `T70` lands, `SupersededRecord` and `DeadLetter`
  are expected to store both trace fields until decay or early reclaim, while the
  operator's read-only shed listing (`tickets/T39-decide-q2-q6.md`, deferred; open
  question 2 in [`pachinko.allium`](../specs/pachinko.allium)) does not exist yet. Until
  `T39` lands, shed trace context will be exercised through `libpachinko`'s `testing`
  inspection seam rather than an HTTP route (`T69` did not exercise shed retention).
- **Pinned `opentelemetry_sdk 0.31.0` cannot read every verbatim value stored.** Storing
  W3C-valid values verbatim means pachinko stores and returns `trace-flags` above `02`
  and empty or whitespace-padded `tracestate` members byte for byte. Reading the pinned
  source during the spike's review (the spike's scenarios send neither kind of value)
  found two distinct extraction losses in `opentelemetry_sdk 0.31.0`'s
  `TraceContextPropagator`:
  - **Version `00` `trace-flags` above `02`:** the extractor rejects the **entire**
    context, so the origin link is lost completely.
  - **`tracestate` parse errors (for example an interior empty member or whitespace-padded
    members):** the pinned SDK drops all `tracestate` vendor state **only** when
    `tracestate` parsing returns an error, while `trace_id` and `span_id` (and therefore
    the origin span link) survive; a trailing empty member (`"v=x,"`) is tolerated and
    `v=x` is kept.
  Consumers relying on that SDK version will see those drops on affected non-canonical
  valid inputs unless they upgrade or pre-normalise.
- **Uncapped lease read replies.** Because `GET /consumers/{consumer_id}/lease` returns
  the whole held set uncapped, a consumer that pulls many batches under one active lease
  receives a response whose trace JSON scales with the held set (worst case per held
  record about 1.1 KiB for version `00` and 1.25 KiB for a future version whose suffix is
  printable ASCII).
- **No pachinko-internal server spans.** Trace waterfalls connect publisher `send` to
  consumer `receive`/`process` via span links without showing owner-task queue wait,
  deferral dwell or tick lapses as pachinko spans.
- **W3C-only first-class format.** Callers using non-W3C trace formats (for example native
  AWS X-Ray headers) must bridge to W3C Trace Context or carry their own envelope inside
  `payload`.
- **Cross-layer work in `T70`.** Landing Option C changes `docs/specs/pachinko.allium`,
  `quint/pachinko.qnt`, `libpachinko`'s public types (`Publication`, `HeldRecord`,
  `MarkedRecord`, `PocketRecords`, shed inspection structs), `double/`, `crates/pachinko`,
  the scenario catalog and the handbook together, and waits on `T60` so the single-publish
  wire format (`PUT /records/{*name}`) is settled first.

## What would reopen this

- Operator demand for pachinko-internal spans (owner-task wait, deferral dwell, tick
  lapses), opening a separate decision for Option E1 (opt-in service-only spans driven by
  pure outcomes, never a `libpachinko` effect trait; feature/flag wiring, duplicate HTTP
  header handling, rate-capped sampling and a benchmark gate against
  [Decision 0019](0019-service-runtime-tokio-and-http.md) are inputs for that future
  decision to settle).
- Demand for general caller metadata or non-W3C trace carriers beyond `trace_context`,
  reopening Option B alongside authentication and reserved-key rules.
- Adding authentication, TLS or tenant isolation to the HTTP surface, which would change
  the trust boundary that currently rules out W3C Baggage storage and unauthenticated
  sampling trust.
- Landing persistence / WAL, early shed reclamation or `tickets/T39-decide-q2-q6.md`'s
  read-only shed reader if shed memory pressure warrants dropping `tracestate` on shed
  entries or revising shed-entry layout.
- Adding a second non-HTTP transport or requiring malformed `trace_context` to be a
  specification-level domain refusal, revisiting the transport-vs-domain boundary of
  [Decision 0025](0025-caller-contract.md).
- Operational evidence that uncapped `GET /consumers/{consumer_id}/lease` replies exceed
  practical size bounds for large held sets.

## Related pages

- [Distributed tracing](../explanation/distributed-tracing.md), the options analysis,
  worked cases, batch policy and wire analysis behind this ruling
- [Prior art](../explanation/prior-art.md#evidence-for-distributed-tracing-across-queues-and-brokers),
  the primary-source survey of standards, queues and brokers
- [`pachinko.allium`](../specs/pachinko.allium), the root specification
- [HTTP API](../reference/http-api.md), the publish, pull, lease and settle wire contract
- [Security model](../explanation/security-model.md), the unauthenticated HTTP surface and
  `NeverRefusedForCapacity` memory limits
- [Configuration](../reference/configuration.md), the request-shape flags
- [Testing](../reference/testing.md), the scenario catalog
- [Decision 0003: Effects behind traits](0003-effects-behind-traits.md)
- [Decision 0007: Dependency policy: caret ranges and `Cargo.lock`](0007-dependency-policy.md)
- [Decision 0008: A std library, with effects kept out mechanically](0008-std-library.md)
- [Decision 0019: The service runtime: tokio, one owner task and HTTP/JSON](0019-service-runtime-tokio-and-http.md)
- [Decision 0025: The caller contract](0025-caller-contract.md)
- [Decision 0027: No joining: a consumer is the id it sends](0027-no-joining.md)
