---
title: "Distributed tracing"
kind: "explanation"
audience: [contributor, maintainer, operator, agent]
canonical_for: [distributed_tracing]
requires: []
---

# Distributed tracing

This page evaluates how distributed trace context should travel from a publishing service,
through pachinko, to a consuming service, and whether pachinko itself should emit spans.
It is an analysis for the maintainer's ruling, not a decision record: nothing here is
adopted until the maintainer rules, and the recommendation below is the executor's
recommendation alone. Every external specification, queue and broker cited here is sourced
in [Prior art](prior-art.md#evidence-for-distributed-tracing-across-queues-and-brokers);
this page links inward only.

This page uses the project's words for this queue: pocket, record, rank, supersede, lease,
consumer, publisher and dead letter ([Terminology](../project/terminology.md)). Words from
outside specifications and brokers (such as message, producer, job or workflow) appear
strictly when describing those external specifications or systems.

## Current state

The workspace carries `tracing` and `tracing-subscriber` in `crates/pachinko` solely for
structured log lines formatted to standard error (`fmt` only, no `#[instrument]`; see
[Decision 0007](../decisions/0007-dependency-policy.md)). No OpenTelemetry crate is a
dependency anywhere in the workspace, and `libpachinko` has no tracing or telemetry
dependency.

Four facts about today's specification and service bound every option below:

- **Records carry no headers or metadata.** In
  [`pachinko.allium`](../specs/pachinko.allium), a `Record` holds a key, a rank and an
  opaque `payload` whose bytes pachinko never reads. A `Pocket` holds no headers or
  metadata either.
- **No trace header is extracted.** On the HTTP surface
  ([HTTP API](../reference/http-api.md)), `BoundedJson` inspects `Content-Length` against
  `--max-body-bytes` and `axum`'s `Json` extractor checks `Content-Type`; no route reads
  `traceparent`, `tracestate` or `baggage`.
- **Unknown JSON fields are refused.** Every JSON request body carries
  `#[serde(deny_unknown_fields)]` and refuses any unexpected field with `400 bad_request`
  before applying anything (`POST /records` reports serde's 0-based `records[n]` path for
  an unknown field inside a row, and no row index for an unknown field on the batch
  envelope). Callers therefore cannot attach trace fields outside `payload` without a
  wire-format change.
- **Observed HTTP/1.1 header behaviour (`axum` 0.8.9 and `hyper` 1.12.0).** A live probe
  against `pachinko serve` on 2026-12-11 confirmed that a valid `traceparent`, a
  W3C-invalid `traceparent` and duplicate `traceparent` headers are all silently ignored
  today (`200 OK`), while HTTP-syntactically invalid headers (a control byte in a value or
  a space in a name) are rejected by `hyper`'s parser with an empty-body `400 Bad Request`
  before any `axum` handler runs, and exceeding `hyper`'s default 100-header limit
  (`DEFAULT_MAX_HEADERS`) returns an empty-body `431 Request Header Fields Too Large`. In
  the same probe, a single 450,000-byte `tracestate` header was accepted (`200 OK`)
  despite `hyper`'s 417,792-byte `DEFAULT_MAX_BUFFER_SIZE` constant; that interaction was
  not explained from local source and stays noted as observed behaviour.

Any change to publish, pull, lease view or settle bodies also intersects pending tickets:
record-name and single-publish route changes (`PUT /records/{*name}` and `pocket_key` on
`ack`/`nack`), action answer shapes, decision 0025's named refusal ordering, the signed
64-bit rank bound, and the deferred read-only shed-queue listing ruling discussed under
[Shed retention](#shed-retention).

## Best-practice synthesis (Question 1)

Six primary standards and specifications were read on 2026-12-11
([Prior art](prior-art.md#standards-and-specifications)). Their maturity levels differ
sharply and decide which guidance applies to pachinko.

### Applicability by specification maturity

- **W3C Trace Context (Level 1 Recommendation; Level 2 Candidate Recommendation Draft).**
  This is the sole stable, interoperable format for trace propagation: a fixed
  55-character lowercase hexadecimal `traceparent` (`version-trace_id-parent_id-trace_flags`,
  version `00`, forbidding `ff` and all-zero `trace-id` or `parent-id`) paired with an
  optional `tracestate` list (up to 32 vendor entries, minimum 512 characters propagated,
  whole-entry truncation). Its validation, pass-through forwarding and Denial-of-Service
  rules apply directly to pachinko.
- **W3C Baggage (Candidate Recommendation Snapshot).** Independent of Trace Context,
  carrying arbitrary application key-value pairs up to at least 64 entries and 8,192 bytes.
  Its own security and privacy sections restrict baggage to a single trust boundary and
  warn against storing user-identifiable or confidential data. Because pachinko exposes an
  unauthenticated HTTP surface with no tenant isolation
  ([Security model](security-model.md#the-network-surface)), W3C Baggage is a poor fit for
  storage inside the queue.
- **W3C Trace Context AMQP and MQTT protocol drafts (Abandoned).** Both documents carry
  the explicit notice `"This document was abandoned. DO NOT USE."` as of 4 November 2025
  and hold zero normative standing. Only two historical observations remain useful:
  immutable publisher origin belongs apart from mutable intermediary hop annotations, and
  long-lived stored trace fields carry stricter privacy risks than transient in-flight
  headers.
- **OpenTelemetry messaging semantic conventions (Development) and Trace SDK (Stable).**
  The messaging conventions remain in `Development` status (attribute and operation names
  may still change), whereas the Trace SDK specification (`LinkCountLimit` default 128,
  `AttributePerLinkCountLimit` default 128, default sampler `ParentBased(root=AlwaysOn)`)
  is `Stable`. The architectural model — a per-item *creation context* separated from
  transport-layer tracing, with **span links as the default** across `send`, `receive`,
  `process` and `settle`, and varying per-item batch attributes placed on the links —
  applies cleanly to pachinko's batched, leased queue. Its `Development` status argues
  against baking volatile semantic-convention attribute names into `libpachinko`'s core
  domain contract.
- **CloudEvents distributed-tracing extension (Unversioned, non-normative).** Reinforces
  the same architectural boundary: the carried `traceparent` and `tracestate` attributes
  must record the starting trace of the transmission and must not replace or be replaced
  by per-hop transport headers (as illustrated by HTTP binary mode sending
  `ce-traceparent` alongside the HTTP hop's `traceparent`).

### Who emits each span

Under the OpenTelemetry messaging model, span ownership splits cleanly by role:

| Role | Spans emitted | Relationship to origin context |
| --- | --- | --- |
| Publishing service | `create` (`PRODUCER`, one per logical record in a mixed batch) or single-publish `send` (`PRODUCER`), plus batch `send` (`CLIENT`) wrapping the HTTP publish call | Creates the record's **origin context** and injects it with the record; a batch `send` links to each row's origin context |
| Pachinko service *(Option D / E only)* | HTTP `SERVER` span per request; optional internal spans for publish, pull, ack, nack, release and tick/lapse | HTTP `SERVER` parents to the inbound **per-hop HTTP** `traceparent`; queue-operation spans link to affected records' origin contexts |
| Consuming service | `receive` (`CLIENT`) around `POST /consumers/{consumer_id}/pull` (and lease recovery `GET`), `process` (`CONSUMER`) per pulled record, and `settle` (`CLIENT`) around `ack`, `nack` or `release` | `receive` links to every returned record's origin context; each `process` links to its record's origin context (default, not parented by default); `settle` may link to the settled record's origin context |

### Separating origin context from per-hop HTTP transport context

A publishing or consuming request over HTTP/1.1 has **two distinct trace contexts** that
must not be conflated:

1. **Per-hop HTTP transport context** travels in the HTTP `traceparent` and `tracestate`
   request headers. It correlates the publisher's HTTP client with reverse proxies and
   pachinko's HTTP listener (or the consumer's HTTP client with proxies and pachinko).
   Intermediaries legitimately rewrite `traceparent` at every hop.
2. **Origin (creation) context** identifies the publishing work that produced one version
   of a record. It must survive reverse proxies and dwell time in pachinko untouched — as
   the OpenTelemetry messaging conventions, CloudEvents' `ce-traceparent` separation and
   NATS Server `v2.14.0` (which stopped mutating `traceparent`) all recognise — and must
   travel per record so one `POST /records` batch can carry up to 1,000 rows from
   different upstream traces and one pull can return them intact.

## Attachment point and shed retention

Per the maintainer's 2026-12-11 clarification, the 2026-12-10 request's phrase "stored
with the pocket" meant the record. Accordingly, this section compares **one version of a
record** (the primary candidate) against **the record slot**, and does not study
pocket-level attachment.

### Per-version vs record-slot attachment

| Rule in [`pachinko.allium`](../specs/pachinko.allium) | One version of a record *(primary candidate)* | Record slot *(single context field on `Record`)* |
| --- | --- | --- |
| `PublishIntoNewPocket`, `PublishNewKey` | Stores the publish's origin context on the queued version | Same: stores the publish's origin context on the record |
| `Supersede` (unheld queued version) | Queued version takes the new publish's context; superseded version keeps the old context if shed retention keeps it | Record slot takes the new publish's context; old context is lost unless copied to `SupersededRecord` before overwrite |
| `DeferBehindHeldVersion` | Held version A keeps `O_A`; deferred version B stores `O_B` separately. Two versions coexist cleanly while the lease lasts | **Structural conflict.** Either B overwrites `O_A` (corrupting A's lease view, settle attribution and dead-letter attribution while A is still held) or A keeps `O_A` and drops `O_B` (losing B's origin when B is later delivered) |
| `DropStalePublish`, equal-rank rejection | No state changes; incoming context is discarded | Same: no state changes; incoming context is discarded |
| `RequeueUnsettledRecord` | Unsettled version A returns to queued with `O_A` intact | Same when no deferred version exists |
| `SupersedeUnsettledHeldVersion`, `ConsumeAckedVersionQueueDeferred`, `DeadLetterNackedVersionQueueDeferred` | Held version A retires with `O_A` (to `SupersededRecord`, consumed or `DeadLetter`), and deferred version B becomes queued with `O_B` | Fails whenever Case 1 above occurred: either A retired under B's context or B is now queued under A's context |

Because `pachinko.allium` explicitly models a held version and a deferred higher-ranked
version on the same `Record` simultaneously (`held_rank` / `held_payload` alongside
`rank` / `deferred_payload`), **one version of a record** is the only attachment point
that matches the domain model without corrupting attribution during
`DeferBehindHeldVersion`.

### Shed retention

On 2026-11-24 the maintainer ruled on shed-queue reading: *"An operator lists both shed
queues, read-only. There is no replay and no consuming."* (recorded in the deferred shed
ticket; the shed reader itself remains an open question in
[`pachinko.allium`](../specs/pachinko.allium)). Comparing the two choices:

- **Retain trace context on `SupersededRecord` and `DeadLetter` (primary candidate).**
  Each shed entry keeps the bounded trace context of the version that was superseded or
  dead-lettered, and clears it when `SupersededDecay` / `DeadLetterDecay` expires the
  entry or when `NeverRefusedForCapacity` reclaims shed entries early. Because an operator
  inspects shed queues read-only to diagnose why work was dead-lettered or overtaken,
  retaining the version's `traceparent` (55 bytes) lets the operator jump directly into
  the publishing trace without replaying or consuming the record. Retaining context on
  shed entries does not settle the deferred shed reader's wire interface.
- **Drop trace context on shed.** Shed entries hold only key, rank, payload and shed
  metadata, keeping zero trace bytes in `SupersededRecord` and `DeadLetter`.
  - **Strongest case for dropping:** per-version caps plus TTL decay do **not** bound
    aggregate retained memory under `NeverRefusedForCapacity`, because live records
    themselves stay unbounded ([Security model](security-model.md#request-shape-limits)),
    and shed entries accumulate under high churn until reclaimed (early shed reclamation
    is not yet implemented in `crates/pachinko`). Moreover, because shed entries are never
    replayed or consumed, vendor-specific `tracestate` (up to 512 bytes) has little value
    on a dead letter or superseded record compared with the fixed 55-byte `traceparent`.
- **Hybrid variant under retention:** retain only the 55-byte `traceparent` on
  `SupersededRecord` and `DeadLetter` and drop `tracestate` on shed, cutting worst-case
  per-shed-entry trace overhead by roughly 90% while preserving direct trace lookup.

## Options

Every option below is evaluated against the prior-art evidence in
[Prior art](prior-art.md#is-opentelemetry-first-class-across-queues-and-brokers) — where
`0 / 15` surveyed queues enable OpenTelemetry client tracing by default, `1 / 15`
(Temporal, off by default) emits server-side OpenTelemetry spans, and every traceable
queue separates per-item context from opaque payload bytes — and against pachinko's
invariants ([Architecture](architecture.md)).

### Option A — None (callers put context inside `payload`)

Callers wrap their application bytes in their own envelope (for example a CloudEvents
JSON object) carrying `traceparent` and `tracestate` inside the base64 `payload`.

- **Upsides:** zero changes to `pachinko.allium`, `libpachinko`, `crates/pachinko`,
  `double/` or the HTTP wire format; zero extra memory in pachinko; zero new dependencies.
- **Downsides:** violates payload opacity for every caller; forces every publisher and
  consumer across languages to share a custom envelope codec instead of standard
  propagator middleware; impossible for read-only shed inspection or any future service
  diagnostics to see trace IDs without decoding private payloads; T54's
  `#[serde(deny_unknown_fields)]` already prevents smuggling trace fields outside
  `payload`.
- **Repository impact:** none beyond documentation.

### Option B — Opaque bounded metadata map

Add an optional bounded `metadata: map<string, string>` per version (or per record slot)
on publish, returned on pull and `GET /consumers/{consumer_id}/lease`. Mirrors Kafka
headers, SQS/Pub/Sub attributes, River `JobRow.Metadata` and Oban `Job.meta`.

- **Upsides:** protocol- and tracing-standard-agnostic; callers plug in any W3C or custom
  `TextMapPropagator` without pachinko parsing `traceparent`; also serves general
  correlation headers if callers want them.
- **Downsides:** opens a general-purpose user metadata map on an unauthenticated service,
  inviting scope creep (routing hints, tenant labels, PII or baggage stored in memory
  under `NeverRefusedForCapacity`); requires specifying key count caps, key/value byte
  caps, allowed characters and reserved key prefixes (`pachinko.*`); makes shed-entry
  memory overhead higher and harder to reason about than a fixed trace field.
- **Repository impact:** `docs/specs/pachinko.allium`, `quint/pachinko.qnt`,
  `crates/libpachinko` (`Publication`, `Record`, `HeldRecord`, `MarkedRecord`,
  `PocketRecords`, optional shed structs), `crates/pachinko` (JSON bodies, validation,
  flags), `double/`, `docs/reference/http-api.md`, `docs/explanation/security-model.md`.

### Option C — First-class structured trace-context field (no service-side spans)

Add an optional, validated W3C `trace_context` field
(`{ "traceparent": "...", "tracestate": "..." }`) attached to one version of a record (or
the record slot), accepted on publish and returned on pull and
`GET /consumers/{consumer_id}/lease`, without pachinko emitting OpenTelemetry spans itself.

- **Upsides:** cleanly separates per-version trace context from opaque `payload` bytes
  without opening an arbitrary metadata surface; keeps `libpachinko` pure with zero new
  dependencies and zero new effect traits; keeps `crates/pachinko` free of OpenTelemetry
  crate dependencies and avoids decision 0019's hot-path allocation and export overhead;
  tightly caps stored bytes per version (`55` bytes for `traceparent`, up to `512` bytes
  for `tracestate`); matches the prior-art majority (`14 / 15` surveyed queues and
  brokers emit no server-side OpenTelemetry spans, with one unknown).
- **Downsides:** trace waterfalls show publisher `send` and consumer `receive`/`process`
  linked across the queue, without pachinko-internal server spans showing owner-task wait
  time, deferral or lapse ticks; tied to W3C Trace Context rather than arbitrary key-value
  propagation (though W3C Trace Context is the universal standard across all surveyed
  systems).
- **Repository impact:** same data-model and HTTP wire touch points as Option B (smaller
  validation surface, no reserved-key namespace), zero new crates in `Cargo.toml` /
  `Cargo.lock`, zero new effect traits.

### Option D — Option C plus service-side OpenTelemetry spans

Combines Option C's stored per-version `trace_context` with opt-in OpenTelemetry spans
emitted by pachinko for HTTP routes and queue operations (publish, pull, ack, nack,
release and tick/lapse), with messaging attributes and span links. [Service-side spans
and the effects boundary](#service-side-spans-and-the-effects-boundary-question-6)
compares its two sub-architectures: **D1** (service-only spans in `crates/pachinko`
driven by pure `libpachinko` outcomes) and **D2** (a new `libpachinko` effect trait).

- **Upsides:** gives full end-to-end broker visibility in trace waterfalls, including
  queue dwell time, owner-task channel wait, deferrals and lease lapses; mirrors Temporal
  Server's opt-in OTLP tracing (`1 / 15` in the prior-art survey).
- **Downsides:** adds OpenTelemetry SDK and OTLP exporter dependencies to `crates/pachinko`
  (and potentially richer pure outcome data or an effect trait to `libpachinko`); adds
  exporter/sampler configuration surface; introduces hot-path span allocation and sampling
  DoS risk on an unauthenticated API; requires throughput benchmarking against decision
  0019's baseline before shipping (a throwaway spike does not measure production
  throughput or RSS overhead).
- **Repository impact:** Option C's changes plus `crates/pachinko` instrumentation,
  new crates in `Cargo.toml` / `Cargo.lock` (decision 0007 notes), CLI flags in
  `docs/reference/configuration.md`, security-model sampling notes, and — under D2 only —
  a decision record under decision 0003 and a mechanical ban plus proving fixture line
  under decision 0008.

### Option E *(found by research)* — Option C carrier plus an opt-in pluggable telemetry hook

Directly observed across three surveyed systems: BullMQ (`v5.22.0` core `Telemetry`
interface with separate companion `bullmq-otel`), River ("River core has no OpenTelemetry
dependency", with official Go companion `rivercontrib/otelriver`), and RabbitMQ's Java
clients (`ObservationCollector` defaulting to `NO_OP`). In pachinko's two-crate layout,
`libpachinko` stays pure with Option C's structured `trace_context` data (and richer pure
outcomes if needed), while `crates/pachinko` puts OpenTelemetry span emission behind an
opt-in Cargo feature (off by default at compile time) and an opt-in runtime flag (off by
default at run time), or exposes a service-side observer hook.

- **Upsides:** delivers Option C immediately with zero OTel dependency cost for default
  builds, while preserving a clean, zero-overhead opt-in path to D1 service-side spans
  without committing `libpachinko` to OpenTelemetry or an effect trait.
- **Downsides:** Cargo feature matrices add build/CI test combinations (`just check`
  feature coverage) and keep OTel exporter dependencies in the workspace lockfile once the
  feature exists.
- **Repository impact:** Option C first; D1 added later behind a feature flag and runtime
  flag in `crates/pachinko` alone.

### Executor's recommendation

**Status:** this is the executor's recommendation, not a ruling. The maintainer decides at
Stop 4.

The executor recommends **Option C** with **per-version attachment** and **bounded shed
retention** (retaining `traceparent` — or `traceparent` plus capped `tracestate` — on
`SupersededRecord` and `DeadLetter`, cleared on decay), staged so **Option D1 / Option E**
(service-only opt-in spans in `crates/pachinko` driven by pure outcomes, never a
`libpachinko` effect trait) can be layered later if operators ask for broker-internal
spans.

Why Option C first:

1. **Matches the empirical baseline:** `0 / 15` surveyed queues turn OpenTelemetry client
   tracing on by default, and `14 / 15` (`1` unknown) emit no server-side OpenTelemetry
   spans; what every traceable queue shares is a per-item trace carrier beside the opaque
   payload.
2. **Matches `pachinko.allium` cleanly:** per-version attachment is the only model that
   preserves accurate attribution across `DeferBehindHeldVersion`, and a structured W3C
   field avoids Option B's open-ended key-value metadata and baggage-smuggling surface on
   an unauthenticated service.
3. **Protects throughput and purity:** decision 0019 showed how sensitive the single
   owner task is to per-request logging; shipping Option C first gives publishers and
   consumers full end-to-end trace correlation with zero owner-task span overhead, zero
   new crates and zero new effect traits.

## Supersede, deferral, redelivery, dead-lettering and recovery (Question 4)

In [`pachinko.allium`](../specs/pachinko.allium), a `Nack` marks the held version so it
becomes a `DeadLetter` at lease end (`DeadLetterNacked*`) and is **never redelivered**.
Redelivery of the same version occurs only when an unsettled held version returns to
queued on release or lapse (`RequeueUnsettledRecord`), whereas a newer version deferred
behind an acked, nacked or unsettled held version becomes new queued work at lease end
(`*VersionQueueDeferred`).

Every worked case below names three things separately — **(i) the publisher's origin
context**, **(ii) the consumer's processing attempt**, and **(iii) the HTTP or settle
spans** — under **per-version attachment** (primary candidate), and shows what breaks
under **record-slot attachment**.

### Case 1 — Version A held while newer version B is deferred (`DeferBehindHeldVersion`)

Consumer 1 holds Lease 1 over version A (`rank = 1`, origin `O_A`). While Lease 1 is
active, Publisher 2 publishes `(p1, k1, rank = 2)` with origin `O_B`, triggering
`DeferBehindHeldVersion`.

- **Publisher's origin context:** version A keeps `O_A`; deferred version B stores `O_B`.
  They are distinct stored fields under per-version attachment.
- **Consumer's processing attempt:** Consumer 1's active `process` span `P_A1` links to
  `O_A` and never sees `O_B`.
- **HTTP and settle spans:** Publisher 2's publish HTTP `CLIENT` span (and pachinko's
  `SERVER` span under Option D) uses Publisher 2's per-hop HTTP context and answers
  `{"outcome": "superseded"}`. Consumer 1's `ack`, `nack`, `renew` or `release` HTTP
  `CLIENT` / `settle` spans carry Consumer 1's per-hop HTTP context and refer only to A
  (`O_A`), never to `O_B`.
- **Record-slot limitation:** a single slot on `Record` must either overwrite `O_A` with
  `O_B` (corrupting any lease-view read, settle link or dead-letter record for A) or
  discard `O_B` (losing B's origin permanently).

### Case 2 — Later delivery of B after lease end

Lease 1 ends by release or lapse, firing `SupersedeUnsettledHeldVersion`,
`ConsumeAckedVersionQueueDeferred` or `DeadLetterNackedVersionQueueDeferred`. Version A
retires (to `SupersededRecord`, consumed, or `DeadLetter`, retaining `O_A` if shed
retention is chosen), and deferred version B becomes queued. Consumer 2 later pulls B.

- **Publisher's origin context:** B's winning publish origin `O_B` wins and is returned on
  Consumer 2's pull. `O_A` is **not** carried onto B, because B is a distinct state
  version whose publisher superseded A.
- **Consumer's processing attempt:** Consumer 2's `process` span `P_B1` links to `O_B`
  (not `O_A`, and not parented to `P_A1`). Under Option D, a service-side supersede or
  reconcile span may optionally link both `O_A` and `O_B`.
- **HTTP and settle spans:** Consumer 2's `pull` (`receive`) and subsequent `ack`
  (`settle`) spans use Consumer 2's per-hop HTTP context; `receive` links to `O_B`.
- **Record-slot limitation:** if Case 1 kept `O_A` to protect held A, Consumer 2 now
  receives B misattributed to `O_A`.

### Case 3 — Stale arrival (`DropStalePublish`) and equal-rank arrival (rejected)

Stored version B has `rank = 2` and origin `O_B`. Publisher 3 sends `rank = 1` with origin
`O_stale` (`DropStalePublish`, answering `200 {"outcome": "stale"}`) or `rank = 2` with
origin `O_eq` (rejected: `409 equal_rank` on single `PUT`, or `"equal_rank"` for that row
on `POST /records`).

- **Publisher's origin context:** stored origin remains `O_B` under both attachments;
  `O_stale` and `O_eq` are discarded and never overwrite `O_B`.
- **Consumer's processing attempt:** unchanged; any consumer pulling B still links to
  `O_B`.
- **HTTP and settle spans:** Publisher 3's HTTP `CLIENT` span (and pachinko's HTTP
  `SERVER` span under Option D) records the `stale` or `equal_rank` outcome on Publisher
  3's per-hop HTTP trace alone.

### Case 4 — Winning publish carrying no trace context

Stored version A has `rank = 1` and origin `O_A`. Publisher 2 publishes `rank = 2` with
**no** `trace_context` field (omitted or absent).

- **Publisher's origin context:** the winning publish's absent context (`None`) **wins**
  for version B — pachinko clears/omits `trace_context` on B and **never inherits `O_A`**
  from the superseded version, because inheriting `O_A` would fabricate a false causal
  link to Publisher 1. Under per-version attachment, held A still retains `O_A` until
  Lease 1 ends; under record-slot attachment, clearing the slot immediately strips `O_A`
  from held A.
- **Consumer's processing attempt:** when Consumer 2 pulls B, `trace_context` is absent,
  so Consumer 2 starts a fresh root `process` span `P_B1` with no origin span link.
- **HTTP and settle spans:** Consumer 2's `receive` and `settle` spans carry only
  Consumer 2's own per-hop HTTP trace with zero origin links for B.

### Case 5 — Release or lapse redelivery of the same unsettled version (`RequeueUnsettledRecord`)

Version A (`rank = 1`, origin `O_A`) is pulled by Consumer 1 (attempt 1: `P_A1` links to
`O_A`), left unsettled, and returned to queued when Lease 1 releases or lapses
(`RequeueUnsettledRecord`). Consumer 2 later pulls A (attempt 2).

- **Publisher's origin context:** remains `O_A`, immutable. Pachinko never replaces `O_A`
  with Consumer 1's failed attempt context.
- **Consumer's processing attempt:** Consumer 2 starts a **new** `process` span `P_A2`
  linked to `O_A` (not a child of `P_A1`). Both `P_A1` and `P_A2` appear linked to `O_A`
  in the trace backend, making retries visible without distorting parent-child trees or
  spanning hours of backoff in a single parent chain (the same link-over-parent rationale
  verified in River's `otelriver` and OpenTelemetry's messaging conventions).
- **HTTP and settle spans:** Consumer 1's release (or pachinko's lapse tick under Option
  D) and Consumer 2's pull and settle calls each carry their own per-hop HTTP context,
  with `receive` (and optionally `settle`) linking to `O_A`.

### Case 6 — Consumer recovery via `GET /consumers/{consumer_id}/lease` after a lost pull reply

Consumer 1 calls `POST /consumers/{consumer_id}/pull`; the owner task grants Lease 1
holding version A (`O_A`), but the HTTP response is lost (network drop or
`408 request_timeout`) before reaching Consumer 1. Consumer 1 calls
`GET /consumers/{consumer_id}/lease`.

- **Active-lease caveat (`crates/pachinko/src/actor.rs`):** recovery applies **only** to a
  pull that took effect while Lease 1 is still active. If Consumer 1 disconnected before
  the owner task handled the pull command, the owner skipped the pull, no lease was
  granted, and `GET /consumers/{consumer_id}/lease` answers `204 No Content` with no
  records and no trace context.
- **Publisher's origin context:** when Lease 1 is active, `GET /consumers/{consumer_id}/lease`
  returns every held record **with its stored held origin context (`O_A`)**, so recovery
  preserves trace continuity identically to a normal pull reply.
- **Consumer's processing attempt:** Consumer 1 extracts `O_A` from the lease view and
  links its `process` span `P_A1` to `O_A`.
- **HTTP and settle spans:** the lost pull, the recovery `GET /consumers/{consumer_id}/lease`,
  and subsequent `ack`/`nack`/`release` calls each have their own per-hop HTTP spans; the
  recovery read and settle spans may link to `O_A`.
- **Record-slot limitation:** if Publisher 2 deferred version B (`O_B`) before Consumer 1
  called `GET /consumers/{consumer_id}/lease`, record-slot overwrite would hand Consumer 1
  `O_B` for held version A.

## Batch publish and batch pull (Question 5)

### Mixed-context batch example

On `POST /records`, rows apply in order and independently within one owner-task command,
and an `equal_rank` row answers `"equal_rank"` for that row alone without undoing earlier
rows ([HTTP API](../reference/http-api.md#batch-publish)). Consider one `POST /records`
request with an HTTP transport header `traceparent: 00-<batch-hop>-01` carrying four rows
for pocket `tenant-a`:

| Row | Key and rank | Row `trace_context` | Batch outcome | Stored effect under per-version attachment |
| --- | --- | --- | --- | --- |
| 0 | `k1`, `rank = 1` | `O_1` (`trace_id = t1`) | `"created"` | `k1` queued with `rank = 1`, origin `O_1` |
| 1 | `k1`, `rank = 2` | `O_2` (`trace_id = t2`) | `"superseded"` | `k1` queued with `rank = 2`, origin `O_2`; row 0 (`O_1`) moves to `SupersededRecord` |
| 2 | `k1`, `rank = 2` | `O_eq` (`trace_id = t3`) | `"equal_rank"` | Rejected for row 2 alone; `k1` stays `rank = 2`, `O_2`; `O_eq` discarded |
| 3 | `k2`, `rank = 1` | *(omitted)* | `"new_key"` | `k2` queued with `rank = 1`, no `trace_context` |

The publisher's batch `send` (`CLIENT`) span carries the HTTP hop context `<batch-hop>`
and attaches span links to the distinct creation contexts sent (`O_1`, `O_2`, `O_eq`),
placing varying per-row attributes (such as `record_key` or `rank`) on each link per the
OpenTelemetry messaging conventions.

When a consumer subsequently calls `POST /consumers/{consumer_id}/pull` with `{"limit": 10}`,
the reply returns each held record with its own winning origin context:

- `k1` (`rank = 2`) carries `trace_context: O_2` (never `O_1`, never `O_eq`, and never
  `<batch-hop>`).
- `k2` (`rank = 1`) carries no `trace_context` field.

The consumer's batch `receive` (`CLIENT`) span links to `O_2` (skipping `k2`). Each
record's `process` (`CONSUMER`) span handles one item: `process k1` links to `O_2`, and
`process k2` starts with no origin link. Under record-slot attachment, per-row origins
across distinct keys (`k1` vs `k2`) also survive in this unheld batch, diverging from
per-version attachment only once a held record has a deferred successor.

### Link-truncation policy (`--max-batch-rows` and `--max-pull-batch` vs SDK `LinkCountLimit`)

The OpenTelemetry Trace SDK defaults `LinkCountLimit` (`OTEL_SPAN_LINK_COUNT_LIMIT`) to
**128** links per span and `AttributePerLinkCountLimit` to **128**, discarding excess
links and logging at most once per span while incrementing `DroppedLinksCount`
([Prior art](prior-art.md#standards-and-specifications)). Pachinko's `--max-batch-rows`
defaults to **1,000** (nearly eight times `128`), and `--max-pull-batch` defaults to
**100** (within `128` by default, but operator-configurable above `128`).

Recommended link-truncation policy:

1. **Never drop stored wire or queue context due to span limits.** Every row in a
   1,000-row publish and every record in a pull or lease reply keeps its full stored
   `trace_context`.
2. **Deduplicate before capping on batch spans.** On a batch `send`, `receive` or
   service-side `publish` span, deduplicate identical `(trace_id, span_id)` origins first
   (when one upstream workflow publishes 1,000 rows under one creation span, deduplication
   collapses 1,000 links to 1).
3. **Cap deterministically at the SDK limit (default 128) and record the drop count.** If
   more than 128 distinct origins remain in one batch, attach the first 128 in row/return
   order rather than silently raising `OTEL_SPAN_LINK_COUNT_LIMIT` to 1,000 (which bloats
   exported spans and collector payloads), and expose total vs dropped link counts via the
   SDK's `DroppedLinksCount` (or a span attribute such as `pachinko.batch.links_total`).
4. **Per-record `process` spans never truncate.** Because each `process` span handles one
   record, it attaches at most one origin link regardless of batch size.

## Service-side spans and the effects boundary (Question 6)

If the maintainer chooses Option D (or Option E's later opt-in spans) over Option C, two
architectures exist for emitting spans from pachinko:

| Dimension | Architecture D1: service-only in `crates/pachinko` driven by pure outcomes | Architecture D2: a new `libpachinko` effect trait |
| --- | --- | --- |
| `libpachinko` purity and gates | Zero new crates, zero new effect traits, zero changes to `scripts/check-effects.sh` or `crates/libpachinko/clippy.toml` | Requires a new decision record first ([Decision 0003](../decisions/0003-effects-behind-traits.md)), a spec-named trait in `pachinko.allium`, a deterministic fake, a service adapter, and a mechanical ban in `libpachinko` (either a `clippy.toml` `disallowed-*` entry or a crate ban in `scripts/check-effects.sh`) **plus** a proving fixture line in `tests/fixtures/effects-violation/` ([Decision 0008](../decisions/0008-std-library.md)) |
| Coupling and specification impact | Keeps tracing out of `pachinko.allium` and `quint/pachinko.qnt`, and keeps `libpachinko`'s module graph inside gate 7's coupling limits ([Architecture](architecture.md#the-library)) | Pulls observability concerns into `pachinko.allium` and adds another seam module / generic parameter to `Queue<R, C, L, ...>` |
| Outcome granularity today | `crates/pachinko/src/actor.rs` already logs from `TickReport`; however, `PublishOutcome::Superseded` currently folds `Supersede` and `DeferBehindHeldVersion` into one variant, and `Queue::release` / `TickReport` return aggregate counts rather than per-record `Freed` transitions. Rule-level spans or per-record lapse links need richer pure outcome data returned by `libpachinko` (still plain values, no effect) | Can emit callbacks inline during `Queue` rules without widening return types, at the cost of mixing side-effect hooks into every state transition |
| Owner-task channel crossing | HTTP handlers send a `Command` + `oneshot` across `actor.rs`'s bounded 1,024-slot tokio `mpsc` channel. Carrying the handler's span/context on `Command` lets the owner task link HTTP receive time to queue application without holding a lock | Still requires threading the caller's span/context into every `Queue` method call across the same `mpsc` channel |
| Throughput sensitivity ([Decision 0019](../decisions/0019-service-runtime-tokio-and-http.md)) | Decision 0019 measured that one per-request `INFO` log line cut publish throughput by roughly a third. Under D1, span emission can stay completely disabled by default (zero allocation on the owner task) and run exporter I/O asynchronously off the owner task | Passing a trait object or generic observer into every `Queue` operation still touches the serialized owner task on every rule, and any non-noop implementation pays allocation cost inside the critical section |

**Comparison conclusion:** if pachinko ever emits service-side spans, **D1 (service-only
instrumentation driven by richer pure `libpachinko` outcomes)** is strictly better aligned
with decisions 0003, 0008 and 0019 than D2. A throwaway spike proves trace shape and API
ergonomics, not production throughput or memory overhead; any future adoption of D1 must
be gated by a benchmark comparing disabled and enabled tracing against decision 0019's
baseline.

## Wire format, validation, limits, sampling and baggage (Question 7)

The eight points below complete the wire and runtime contract for Options B, C and D.

### 1. Precedence when both an HTTP header and a JSON field are present

The JSON field is the **origin context**; the HTTP `traceparent`/`tracestate` header is
the **per-hop transport context**.

- **Recommended rule:** when both are present, the explicit JSON `trace_context` field
  always wins for stored origin context (matching AWS SQS's verified rule that
  `AWSTraceHeader` overrides HTTP `X-Amzn-Trace-Id`, and CloudEvents' `ce-traceparent`
  separation).
- **Single publish (`PUT`) vs batch publish (`POST /records`) when JSON omits `trace_context`:**
  on `POST /records`, never fall back from a missing row `trace_context` to the HTTP
  request header (doing so would silently stamp a transport hop onto rows that explicitly
  sent no origin context, breaking Case 4 and mixed batches). On single `PUT`, compare two
  clean choices at Stop 4: **(i) uniform JSON-only origin** (recommended: single `PUT` and
  `POST /records` obey the exact same rule, with zero proxy-rewrite ambiguity) vs
  **(ii) optional HTTP header fallback on single `PUT` only** when JSON omits
  `trace_context` (ergonomic for `curl` or auto-instrumented HTTP clients, but risks
  storing a reverse proxy's rewritten hop span instead of the publisher's creation span).

### 2. Reserved keys in a metadata map (Option B)

Option C avoids a general key-value namespace altogether. If the maintainer instead picks
Option B (`metadata: map<string, string>`), reserve:

- the lowercase W3C names `traceparent` and `tracestate` (validated if present, or left
  opaque with `baggage` explicitly discouraged);
- a service-owned prefix (`pachinko.` or `x-pachinko-`) rejected from caller writes so
  future service metadata can never collide with caller keys;
- strict shape caps: at most 16 entries per version, key length at most 64 printable ASCII
  bytes, value length at most 512 bytes, total serialized map size at most 1,024 bytes.

### 3. Duplicate or missing fields and repeated headers

- **JSON body (`Option C`):** if `trace_context` is omitted or `null`, the version carries
  no origin context (Case 4). If `trace_context` is an object, `traceparent` is required;
  an object carrying `tracestate` without `traceparent` is invalid and refused with
  `400 bad_request` (matching W3C Trace Context's rule that a lone `tracestate` is invalid
  and must be discarded). Duplicate keys in one JSON object should be refused (or
  documented explicitly, noting `serde_json`'s default last-value behaviour unless a
  duplicate-key deserializer is used).
- **HTTP request headers:** per W3C Trace Context Section 3.3.1.1, multiple `tracestate`
  headers are combined in order with `,` before parsing; multiple `traceparent` headers
  have no list grammar and must be treated as invalid and ignored for HTTP transport
  tracing.

### 4. HTTP-valid header with W3C-invalid value vs HTTP parser rejection

Step 2's live probe separated two distinct failure layers:

- **HTTP parser rejection (`hyper`):** syntactically invalid HTTP headers (control bytes,
  illegal header-name characters) fail in `hyper` with empty-body `400 Bad Request` before
  routing; more than 100 headers fail with empty-body `431 Request Header Fields Too Large`.
  Pachinko's JSON error envelope never runs for these.
- **HTTP-valid, W3C-invalid value:** reaches `axum` intact.
  - On an **HTTP transport header** (used for Option D's HTTP `SERVER` span), W3C Trace
    Context Sections 3.2.2.3, 3.2.2.4 and 4.3 mandate **ignoring** an invalid
    `traceparent` (and not parsing `tracestate`) and starting a fresh local span — never
    failing the business HTTP request because an upstream proxy mangled a trace header.
  - On a **JSON `trace_context` field** (stored data in Option C), strict
    **`400 bad_request` refusal** is recommended (consistent with T54's strict JSON input
    contract and base64 validation), rejecting malformed hex, uppercase letters, version
    `ff`, all-zero `trace-id`/`parent-id`, invalid `tracestate` characters, or `tracestate`
    without `traceparent` before any row applies. (An alternative is silent drop-to-none,
    which hides caller bugs.)

### 5. Refusal order at transport against the domain

[Decision 0025](../decisions/0025-caller-contract.md) draws a sharp line between
**transport/wire-shape refusals** (checked before the owner task runs) and **domain
refusals** (checked by `libpachinko` in rule order). On `POST /records` today, transport
checks run in order: `413 body_too_large` -> JSON deserialization
(`400 bad_request`, `records[n]` path) and non-empty `records` -> `413 too_many_rows` ->
base64 decode (`400 bad_request`, `row N:`) -> `413 payload_too_large` (`row N`)
([HTTP API](../reference/http-api.md#batch-publish)).

Validating `trace_context` syntax and byte caps as a **transport wire-shape check** (right
beside JSON deserialization and base64 decoding, answering `400 bad_request` before
anything reaches the owner task) keeps domain refusals clean and matches decision 0025.
If the maintainer instead wants a specification-level refusal (mirroring `RankOutOfRange`
from T48), it becomes a named domain refusal ordered alongside T52's refusals.

### 6. Byte limits per version, per reply and aggregate memory under `NeverRefusedForCapacity`

- **Per stored version (Option C):** `traceparent` is fixed at **55 ASCII bytes** for
  version `00` (if future-version forward-parsing per W3C Section 3.2.4 is allowed, cap
  raw length at 128 bytes and store normalized version `00` or the bounded string);
  `tracestate` capped at **512 bytes** (W3C's minimum recommended propagation length,
  either refusing longer JSON values with `400 bad_request` or truncating whole entries
  over 128 characters first, then right-most). Maximum stored trace payload per version:
  **567 bytes** (or `0` when omitted).
- **Per reply:** at default `--max-pull-batch` (100), worst-case trace JSON adds ~60 KiB
  to a pull or lease reply; at `--max-batch-rows` (1,000), worst-case publish input adds
  ~600 KiB inside the 16 MiB `--max-body-bytes` default.
- **Aggregate retained memory under `NeverRefusedForCapacity`:** per-version caps and shed
  TTL decay do **not** bound total memory, because `NeverRefusedForCapacity` forbids
  refusing publishes or bounding live records
  ([Security model](security-model.md#request-shape-limits)). At 1,000,000 live records
  carrying full 567-byte trace contexts, stored trace fields add ~567 MiB of RAM (versus
  ~55 MiB for 55-byte `traceparent` alone, or 0 bytes when callers omit it). Keeping
  `tracestate` tightly capped at 512 bytes (and considering `traceparent`-only or drop on
  shed) limits the multiplier per record, while aggregate RAM remains bounded only by
  deployment limits.

### 7. Sampling and whether a remote `sampled` flag drives local export

- **Under Option C:** pachinko emits no spans and preserves `traceparent` (including its
  `trace-flags` byte) verbatim, so the publishing and consuming services coordinate
  sampling end-to-end without pachinko mutating `trace-flags`.
- **Under Option D (service-side spans):** pachinko is an unauthenticated service
  ([Security model](security-model.md#the-network-surface)). W3C Trace Context Section 7.2
  warns explicitly that naively continuing any incoming `sampled=1` trace on a public API
  (which OpenTelemetry's default `ParentBased(root=AlwaysOn)` sampler does) lets an
  unauthenticated caller force 100% span recording, exhaust CPU/memory, forge trace-id
  collisions or run up tracing-backend bills. Any future Option D implementation must
  therefore keep tracing **off by default**, and when enabled apply a local rate-capped or
  ratio-bounded sampler that treats the remote `sampled` flag as a hint rather than an
  unconditional command, while still preserving each stored version's `traceparent`
  unchanged.

### 8. W3C Baggage policy

**Recommended policy: do not store, return or export W3C `baggage` in pachinko.** Ignore
inbound `baggage` HTTP headers and include no `baggage` field in Option C.

Four primary-source facts back this choice:

1. W3C Baggage requires propagating up to **8,192 bytes** and 64 entries per request —
   over 14 times the 567-byte budget of `traceparent` + `tracestate` — amplifying
   unbounded memory growth under `NeverRefusedForCapacity`.
2. W3C Baggage Sections 4.1 and 5.1 restrict baggage to a single trust boundary and warn
   that it may carry user-identifiable or confidential properties.
3. Temporal's OpenTelemetry v2 documentation explicitly warns operators not to put
   credentials, tokens or personal data into baggage because persisted queue headers live
   far longer than a single RPC.
4. Pachinko has no authentication, TLS or tenant isolation
   ([Security model](security-model.md#the-network-surface)), so storing baggage inside
   records or read-only shed queues would risk cross-caller data exposure without adding
   distributed trace correlation.

## Related pages

- [Prior art](prior-art.md#evidence-for-distributed-tracing-across-queues-and-brokers),
  which holds the primary-source citations for every standard, queue and broker discussed
  here
- [Architecture](architecture.md), the two-crate split, owner task and effects boundary
- [Security model](security-model.md), the unauthenticated HTTP surface and
  `NeverRefusedForCapacity` memory bounds
- [HTTP API](../reference/http-api.md), the publish, pull, lease and settle routes
- [Configuration](../reference/configuration.md), the service flags including
  `--max-body-bytes`, `--max-batch-rows` and `--max-pull-batch`
- [Terminology](../project/terminology.md), the project vocabulary
- [Decision 0003](../decisions/0003-effects-behind-traits.md), effects behind traits
- [Decision 0008](../decisions/0008-std-library.md), mechanical effect bans in
  `libpachinko`
- [Decision 0019](../decisions/0019-service-runtime-tokio-and-http.md), the tokio owner
  task and logging throughput measurements
- [Decision 0025](../decisions/0025-caller-contract.md), transport vs domain refusals
- [`pachinko.allium`](../specs/pachinko.allium), the root specification
