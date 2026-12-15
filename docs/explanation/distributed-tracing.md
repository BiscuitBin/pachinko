---
title: "Distributed tracing"
kind: "explanation"
audience: [contributor, maintainer, operator, agent]
canonical_for: [distributed_tracing]
requires: []
---

# Distributed tracing

This page evaluates how distributed trace context travels from a publishing service,
through pachinko, to a consuming service, and whether pachinko itself should emit spans.
On 2026-12-12 the maintainer ruled **Option C** (a first-class optional W3C
`trace_context` field per record version, retained on shed entries, JSON-only origin,
verbatim storage within local caps, plain `400 bad_request` route validation, no
service-side spans and no OpenTelemetry dependency):
[Decision 0033](../decisions/0033-distributed-tracing-context-propagation.md) owns that
ruling (accepted, not yet implemented). This page stays as the record of the options,
worked cases and trade-offs that were weighed, and labels the recommendation below as the
one that was put to the maintainer. Every external specification, queue and broker cited
here is sourced in
[Prior art](prior-art.md#evidence-for-distributed-tracing-across-queues-and-brokers); this
page links inward only.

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
  [`pachinko.allium`](../specs/pachinko.allium), a `Record` has no header or metadata field:
  beside its key, its rank and an opaque `payload` whose bytes pachinko never reads, it
  holds only queue state (`position`, `status`, the held version's `held_rank` and
  `held_payload`, `mark`, `nacked_at` and `deferred_position`). A `Pocket` holds no
  headers or metadata either.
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

Action answer shapes (`T51`), the signed 64-bit rank bound (`T48`), `PullClaimsNothing`
(`T46`) and `StartDeployment` config bounds (`T47`) have landed; any change to publish,
pull, lease view or settle bodies still intersects pending or deferred tickets:
record-name and single-publish route changes (`T60`: `PUT /records/{*name}` and
`pocket_key` on `ack`/`nack`), decision 0025's named refusal ordering (`T52`), and the
deferred read-only shed-queue listing ruling (`T39`) discussed under
[Shed retention](#shed-retention).

## Best-practice synthesis (Question 1)

Six primary standards and specifications were read on 2026-12-11
([Prior art](prior-art.md#standards-and-specifications)). Their maturity levels differ
sharply and decide which guidance applies to pachinko.

### Applicability by specification maturity

- **W3C Trace Context (Level 1 Recommendation; Level 2 Candidate Recommendation Draft).**
  This is the sole stable, interoperable format for trace propagation: a 55-character
  lowercase hexadecimal `traceparent` for version `00`
  (`version-trace_id-parent_id-trace_flags`, forbidding version `ff` and all-zero
  `trace-id` or `parent-id`; later versions may append fields, Section 3.2.4) paired with
  an optional `tracestate` list (up to 32 vendor entries, at least 512 characters SHOULD be
  propagated, truncated only by whole entries, oversized entries first and then from the
  right as recommended). Its validation, pass-through forwarding and Denial-of-Service
  rules apply directly to pachinko.
- **W3C Baggage (Candidate Recommendation Snapshot).** Independent of Trace Context,
  carrying arbitrary application key-value pairs up to at least 64 entries and 8,192 bytes.
  Its security and privacy sections describe baggage as meant for systems within the same
  trust boundary, note that it can carry user-identifiable data, and tell application
  owners either to keep proprietary or confidential information out of it or to keep it
  off requests that cross trust boundaries. Because pachinko exposes an unauthenticated
  HTTP surface with no tenant isolation
  ([Security model](security-model.md#the-network-surface)), W3C Baggage is a poor fit for
  storage inside the queue (pachinko's own policy, stricter than the standard; see point 8
  below).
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
  transport-layer tracing, with span links to the creation context as the default for
  `send` (when the creation context comes from a `create` span or a custom context),
  `receive` and `process`, a `settle` span that MAY link, and varying per-item batch
  attributes placed on the links — applies cleanly to pachinko's batched, leased queue.
  Its `Development` status argues against baking volatile semantic-convention attribute
  names into `libpachinko`'s core domain contract. The required and recommended messaging
  attributes were not recorded in this survey
  ([Prior art](prior-art.md#what-this-page-does-not-establish)).
- **CloudEvents distributed-tracing extension (Unversioned, non-normative).** Reinforces
  the same architectural boundary: in a multi-hop transmission the carried `traceparent`
  and `tracestate` attributes must carry the starting trace of the transmission and must
  not replace or be replaced by per-hop transport headers (as illustrated by HTTP binary
  mode sending `ce-traceparent` alongside the HTTP hop's `traceparent`).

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
record** (the primary candidate weighed, adopted on 2026-12-12 in
[Decision 0033](../decisions/0033-distributed-tracing-context-propagation.md)) against
**the record slot**, and does not study pocket-level attachment.

### Per-version vs record-slot attachment

| Rule in [`pachinko.allium`](../specs/pachinko.allium) | One version of a record *(adopted, Decision 0033)* | Record slot *(single context field on `Record`)* |
| --- | --- | --- |
| `PublishIntoNewPocket`, `PublishNewKey` | Stores the publish's origin context on the queued version | Same: stores the publish's origin context on the record |
| `Supersede` (unheld queued version) | Queued version takes the new publish's context; superseded version keeps both `traceparent` and `tracestate` on `SupersededRecord` until decay or early reclaim | Record slot takes the new publish's context; old context is lost unless copied to `SupersededRecord` before overwrite |
| `Supersede` (held version A with deferred version B, new publish C) | Deferred B is shed at once to `SupersededRecord`, keeping `O_B` (both `traceparent` and `tracestate`) until decay or early reclaim; the deferred version becomes C with `O_C`; held A keeps `O_A` | Follows the `DeferBehindHeldVersion` choice: if the slot kept `O_A`, `O_B` is already lost and `O_C` must either overwrite `O_A` while A is held or be dropped; if the slot holds `O_B`, it can be copied to B's shed entry before `O_C` overwrites the slot |
| `DeferBehindHeldVersion` | Held version A keeps `O_A`; deferred version B stores `O_B` separately. Two versions coexist cleanly while the lease lasts | **Structural conflict.** Either B overwrites `O_A` (corrupting A's lease view, settle attribution and dead-letter attribution while A is still held) or A keeps `O_A` and drops `O_B` (losing B's origin when B is later delivered) |
| `DropStalePublish` | The incoming lower-ranked version is shed at once to `SupersededRecord` (reason `stale`); that shed entry keeps the incoming context (both `traceparent` and `tracestate`) until decay or early reclaim, and the stored version keeps its own | Same for the shed entry; the record slot keeps the stored version's context |
| Equal-rank rejection | No state changes; incoming context is discarded | Same: no state changes; incoming context is discarded |
| `RequeueUnsettledRecord` | Unsettled version A returns to queued with `O_A` intact | Same when no deferred version exists |
| `SupersedeUnsettledHeldVersion`, `ConsumeAckedVersionQueueDeferred`, `DeadLetterNackedVersionQueueDeferred` | Held version A retires with `O_A` (to `SupersededRecord`, consumed or `DeadLetter`), and deferred version B becomes queued with `O_B` | Fails whenever Case 1 above occurred: either A retired under B's context, or B is now queued under A's context, or (if the slot kept `O_A` and is cleared when B is promoted) B is queued with no context, which is loss without false attribution |

Because `pachinko.allium` explicitly models a held version and a deferred higher-ranked
version on the same `Record` simultaneously (`held_rank` / `held_payload` alongside
`rank` / `payload`, with `deferred_position` set while a version is deferred), **one
version of a record** is the only attachment point that matches the domain model without
corrupting attribution during `DeferBehindHeldVersion`.

### Shed retention

On 2026-11-24 the maintainer ruled on shed-queue reading: *"An operator lists both shed
queues, read-only. There is no replay and no consuming."* (recorded in the deferred shed
ticket; the shed reader itself remains an open question in
[`pachinko.allium`](../specs/pachinko.allium)). On 2026-12-12 the maintainer ruled
retaining both `traceparent` and `tracestate` on `SupersededRecord` and `DeadLetter` until
decay or early reclaim
([Decision 0033](../decisions/0033-distributed-tracing-context-propagation.md)). The
choices weighed were:

- **Retain trace context on `SupersededRecord` and `DeadLetter` (adopted, both fields).**
  Once implemented in T70 (shed retention was not exercised by T69), each shed entry is
  expected to keep the bounded trace context of the version that was superseded or
  dead-lettered, and clear it when `SupersededRecordDecays` / `DeadLetterDecays` expires
  the entry or when `NeverRefusedForCapacity` reclaims shed entries early. Because an
  operator inspects shed queues read-only to diagnose why work was dead-lettered or
  overtaken, retaining the version's `traceparent` (55 bytes for version `00`, at most 128
  for a future version) lets the operator jump directly into the publishing trace without
  replaying or consuming the record. Retaining
  context on shed entries does not settle the deferred shed reader's wire interface.
- **Drop trace context on shed (not taken).** Shed entries hold only key, rank, payload and shed
  metadata, keeping zero trace bytes in `SupersededRecord` and `DeadLetter`.
  - **Strongest case for dropping:** per-version caps plus TTL decay do **not** bound
    aggregate retained memory under `NeverRefusedForCapacity`, because live records
    themselves stay unbounded ([Security model](security-model.md#request-shape-limits)),
    and shed entries accumulate under high churn until reclaimed (early shed reclamation
    is not yet implemented in `crates/pachinko`). Moreover, because shed entries are never
    replayed or consumed, vendor-specific `tracestate` (up to 512 bytes) has little value
    on a dead letter or superseded record compared with the `traceparent` (55 bytes for
    version `00`, at most 128 for a future version).
- **Hybrid variant under retention (not taken):** retain only the `traceparent` on
  `SupersededRecord` and `DeadLetter` and drop `tracestate` on shed, cutting worst-case
  per-shed-entry trace bytes by roughly 90% for version `00` (567 to 55) and 80% for a
  future version (640 to 128) while preserving direct trace lookup.

## Options

Every option below is evaluated against the prior-art evidence in
[Prior art](prior-art.md#is-opentelemetry-first-class-across-queues-and-brokers) — where
none of the 15 surveyed queues and brokers was found to turn OpenTelemetry client tracing
on by default in the clients read; Temporal (`1 / 15`, off by default) is the only server
found emitting OpenTelemetry spans (Google Cloud Pub/Sub's managed service was not
verified, Azure Service Bus's was not found, and none was found on the other twelve
rows); and every system with official or contrib end-to-end propagation carries
the context in a slot kept apart from the application's body or arguments — and against
pachinko's invariants ([Architecture](architecture.md)).

### Option A — None (callers put context inside `payload`)

Callers wrap their application bytes in their own envelope (for example a CloudEvents
JSON object) carrying `traceparent` and `tracestate` inside the base64 `payload`.

- **Upsides:** zero changes to `pachinko.allium`, `libpachinko`, `crates/pachinko`,
  `double/` or the HTTP wire format; zero new queue fields or validation; zero new
  dependencies; pachinko still treats the whole envelope as opaque bytes, so payload
  opacity is kept.
- **Downsides:** the envelope's bytes are stored payload bytes, so they count toward
  `--max-payload-bytes` (a payload already near the 1 MiB default can cross it and be
  refused `413 payload_too_large`) and toward retained memory for every live record and
  shed entry; every publisher and consumer across languages must share a custom envelope
  codec instead of standard propagator middleware; read-only shed inspection or any future
  service diagnostics cannot see trace IDs without decoding payloads; T54's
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
  crate dependencies and adds no span allocation or export work to the owner task, which
  decision 0019's logging measurement suggests is throughput-sensitive (0019 measured a
  log line, not spans);
  tightly caps stored bytes per version (`55` bytes for a version `00` `traceparent`, up to
  `128` for a future version, and up to `512` bytes for `tracestate`); matches what the
  survey found: Temporal is the only one of the 15
  rows found emitting server-side OpenTelemetry spans (Google Cloud Pub/Sub's managed
  service not verified, Azure Service Bus's not found on the pages read).
- **Downsides:** trace waterfalls show publisher `send` and consumer `receive`/`process`
  linked across the queue, without pachinko-internal server spans showing owner-task wait
  time, deferral or lapse ticks; tied to W3C Trace Context rather than arbitrary key-value
  propagation; W3C Trace Context is what most surveyed OpenTelemetry integrations inject,
  but it is not universal: AWS SQS carries X-Ray's `AWSTraceHeader`, AWS SNS passes X-Ray
  trace context through, Azure Service Bus falls back to `Diagnostic-Id`, and no official
  Redis Streams entry propagation was found.
- **Repository impact:** same data-model and HTTP wire touch points as Option B (smaller
  validation surface, no reserved-key namespace), zero new crates in `Cargo.toml` /
  `Cargo.lock`, zero new effect traits.

### Option D — Option C plus service-side OpenTelemetry spans

Combines Option C's stored `trace_context` (per version or per record slot, as for C) with
opt-in OpenTelemetry spans
emitted by pachinko for HTTP routes and queue operations (publish, pull, ack, nack,
release and tick/lapse), with OpenTelemetry messaging attributes (the required and
recommended set was not recorded in this survey and must be read before any Option D work)
and span links. [Service-side spans and the effects
boundary](#service-side-spans-and-the-effects-boundary-question-6) compares its two
sub-architectures: **D1** (service-only spans in `crates/pachinko` driven by pure
`libpachinko` outcomes) and **D2** (a new `libpachinko` effect trait).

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
interface with separate companion `bullmq-otel`), River (whose Metrics page says, in its
TypeScript section, "River core has no OpenTelemetry dependency", and whose official Go
companion is `rivercontrib/otelriver`), and RabbitMQ's Java clients
(`ObservationCollector` defaulting to `NO_OP`). In pachinko's two-crate layout,
`libpachinko` stays pure with Option C's structured `trace_context` data (and richer pure
outcomes if needed), while `crates/pachinko` puts OpenTelemetry span emission behind an
opt-in Cargo feature (off by default at compile time) and an opt-in runtime flag (off by
default at run time), or exposes a service-side observer hook. These are two variants:
**E1** compiles D1's OpenTelemetry instrumentation behind the feature and the flag
(another backend still needs a service change, as under D1), while **E2** defines a
replaceable service-side observer interface in `crates/pachinko`, with OpenTelemetry as
one implementation. Choosing E means choosing E1 or E2.

- **Upsides:** delivers Option C immediately with zero OTel dependency cost for default
  builds, while preserving a clean, zero-overhead opt-in path to D1 service-side spans
  without committing `libpachinko` to OpenTelemetry or an effect trait.
- **Downsides:** Cargo feature matrices add build/CI test combinations (`just check`
  feature coverage) and keep OTel exporter dependencies in the workspace lockfile once the
  feature exists.
- **Repository impact:** Option C first; D1 added later behind a feature flag and runtime
  flag in `crates/pachinko` alone.

### Recommendation put to the maintainer

**Status:** the recommendation below was put by the executor before Stop 4. On 2026-12-12
the maintainer adopted **Option C** with **per-version attachment** and **shed retention
of both `traceparent` and `tracestate`** in
[Decision 0033](../decisions/0033-distributed-tracing-context-propagation.md) (which owns
the ruling; accepted, not yet implemented).

The recommendation put to the maintainer was **Option C** with **per-version attachment**
and **bounded shed retention** (retaining `traceparent` — or `traceparent` plus capped
`tracestate` — on `SupersededRecord` and `DeadLetter`, cleared on decay), staged so
**Option D1 / Option E** (service-only opt-in spans in `crates/pachinko` driven by pure
outcomes, never a `libpachinko` effect trait) could be layered later if operators ask for
pachinko-internal spans.

Why Option C first:

1. **Matches the empirical baseline:** none of the 15 surveyed queues and brokers was
   found to turn OpenTelemetry client tracing on by default in the clients read, and
   Temporal is the only server found emitting OpenTelemetry spans (Google Cloud Pub/Sub
   not verified, Azure Service Bus not found, none found on the other twelve rows); what
   every system with end-to-end propagation shares is a per-item trace carrier kept apart
   from the application's body.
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
(`ConsumeAckedVersionQueueDeferred` or `DeadLetterNackedVersionQueueDeferred` after an
acked or nacked held version, `SupersedeUnsettledHeldVersion` after an unsettled one).

Every worked case below names three things separately — **(i) the publisher's origin
context**, **(ii) the consumer's processing attempt**, and **(iii) the HTTP or settle
spans** — under **per-version attachment** (adopted on 2026-12-12 in
[Decision 0033](../decisions/0033-distributed-tracing-context-propagation.md)), and shows
what breaks under **record-slot attachment**.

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
  `{"outcome": "superseded"}`. Consumer 1's `ack` or `nack` (`settle`) spans carry
  Consumer 1's per-hop HTTP context, name A and may link only `O_A`, never `O_B`. A
  `renew` extends Lease 1 and settles no record. A `release` ends Lease 1 for its whole
  held set (every record held under it, not A alone) and is what later promotes B
  (Case 2).
- **Record-slot limitation:** a single slot on `Record` must either overwrite `O_A` with
  `O_B` (corrupting any lease-view read, settle link or dead-letter record for A) or
  discard `O_B` (losing B's origin permanently).

### Case 2 — Later delivery of B after lease end

Lease 1 ends by release or lapse, firing `SupersedeUnsettledHeldVersion`,
`ConsumeAckedVersionQueueDeferred` or `DeadLetterNackedVersionQueueDeferred`. Version A
retires: unsettled, to `SupersededRecord`, or nacked, to `DeadLetter`, each retaining `O_A`
until decay or early reclaim; acked, it is consumed and recorded nowhere, and `O_A` goes
with it. Deferred version B becomes queued. Consumer 2 later pulls B.

- **Publisher's origin context:** B's winning publish origin `O_B` wins and is returned on
  Consumer 2's pull. `O_A` is **not** carried onto B, because B is a distinct state
  version whose publisher superseded A.
- **Consumer's processing attempt:** Consumer 2's `process` span `P_B1` links to `O_B`
  (not `O_A`, and not parented to `P_A1`). Under Option D, a service-side supersede or
  reconcile span may optionally link both `O_A` and `O_B`.
- **HTTP and settle spans:** Consumer 2's `pull` (`receive`) and subsequent `ack`
  (`settle`) spans use Consumer 2's per-hop HTTP context; `receive` links to `O_B`.
- **Record-slot limitation:** if Case 1 kept `O_A` to protect held A, Consumer 2 receives
  B either misattributed to `O_A` (false attribution) or, if the slot is cleared when B is
  promoted, with no context (loss without false attribution); neither recovers `O_B`.

### Case 3 — Stale arrival (`DropStalePublish`) and equal-rank arrival (rejected)

Stored version B has `rank = 2` and origin `O_B`. Publisher 3 sends `rank = 1` with origin
`O_stale` (`DropStalePublish`, answering `200 {"outcome": "stale"}`) or `rank = 2` with
origin `O_eq` (rejected: `409 equal_rank` on single `PUT`, or `"equal_rank"` for that row
on `POST /records`).

- **Publisher's origin context:** the stored version keeps `O_B` under both attachments,
  and neither `O_stale` nor `O_eq` overwrites it. The two arrivals differ:
  `DropStalePublish` sheds the incoming `rank = 1` version at once as a `SupersededRecord`
  (reason `stale`) and advances `queue.latest`, so that shed entry retains `O_stale` until
  decay or early reclaim; the equal-rank publish is rejected, creates no shed entry and
  changes nothing, so `O_eq` is discarded.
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
  so Consumer 2's `process` span `P_B1` carries no origin link (it is a root span, or a
  child of Consumer 2's own context such as its `receive` span).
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
- **HTTP and settle spans:** Consumer 1's release call carries its own per-hop HTTP
  context. A lapse has no HTTP request: it is the owner task's tick
  (`crates/pachinko/src/actor.rs`), so under Option D it would be an internal lapse span
  with no HTTP parent, linking `O_A`. Consumer 2's pull and settle calls carry their own
  per-hop HTTP context, with `receive` (and optionally `settle`) linking to `O_A`. If the
  lapse reaches `--max-consecutive-expiries` (default `3`), the pocket parks, and A is not
  pulled again until a publish revives the pocket.

### Case 6 — Consumer recovery via `GET /consumers/{consumer_id}/lease` after a lost pull reply

Consumer 1 calls `POST /consumers/{consumer_id}/pull`; the owner task grants Lease 1
holding version A (`O_A`), but the HTTP response is lost (network drop or
`408 request_timeout`) before reaching Consumer 1. Consumer 1 calls
`GET /consumers/{consumer_id}/lease`.

- **Active-lease caveat (`crates/pachinko/src/actor.rs`):** recovery applies **only** to a
  pull that took effect while its lease is still active. If Consumer 1 disconnected before
  the owner task handled the pull, the owner skipped it. When that pull would have claimed
  Lease 1 (Consumer 1 held no lease), no lease was granted, and
  `GET /consumers/{consumer_id}/lease` answers `204 No Content`. When Consumer 1 already
  held an active lease, the skipped pull changed nothing, but the lease read still answers
  `200` with the lease's current held set and marks, records from earlier pulls included.
  A `200` therefore does not show that the lost pull took effect, and the consumer must not
  treat those records as the lost pull's batch.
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
record's `process` (`CONSUMER`) span handles one record: `process k1` links to `O_2`, and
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

Link-truncation policy (adopted as written on 2026-12-12 in
[Decision 0033](../decisions/0033-distributed-tracing-context-propagation.md)):

1. **Never drop stored wire or queue context due to span limits.** Every row in a
   1,000-row publish and every record in a pull or lease reply keeps its full stored
   `trace_context`.
2. **Deduplicate before capping on batch spans, without losing attribution.** On a batch
   `send`, `receive` or service-side `publish` span, merge links only when their origin
   `(trace_id, span_id)` and their per-row link attributes are identical. When rows share
   an origin but differ in key or rank, keep one link per distinct attribute set, because
   one link cannot carry several keys or ranks; the cap in item 3 then applies to those
   links.
3. **Cap deterministically and count drops in the application.** If more distinct links
   remain than the configured `LinkCountLimit` (default 128), attach the first ones in
   row or return order rather than silently raising `OTEL_SPAN_LINK_COUNT_LIMIT` to 1,000
   (which bloats exported spans and collector payloads), and set span attributes for the
   total and for the number the application dropped (for example
   `pachinko.batch.links_total` and `pachinko.batch.links_dropped`). The SDK's
   `DroppedLinksCount` counts only links dropped after they reach the SDK, so it reports
   zero for links the application left out.
4. **Per-record `process` spans carry at most one origin link** whatever the batch size,
   so batch size never truncates them; an operator who sets `OTEL_SPAN_LINK_COUNT_LIMIT=0`
   still drops that link.

## Service-side spans and the effects boundary (Question 6)

On 2026-12-12 the maintainer adopted Option C without service-side spans and ruled that
any future service-side spans would require a separate decision taking the E1 shape
(driven by pure outcomes, never a `libpachinko` effect trait;
[Decision 0033](../decisions/0033-distributed-tracing-context-propagation.md)). The two
architectures weighed for emitting spans from pachinko (Option D, with Option E keeping
emission in `crates/pachinko`, D1 by construction) are:

| Dimension | Architecture D1: service-only in `crates/pachinko` driven by pure outcomes | Architecture D2: a new `libpachinko` effect trait |
| --- | --- | --- |
| `libpachinko` purity and gates | Zero new crates, zero new effect traits, zero changes to `scripts/check-effects.sh` or `crates/libpachinko/clippy.toml` | Requires a new decision record first ([Decision 0003](../decisions/0003-effects-behind-traits.md)), a spec-named trait in `pachinko.allium`, a deterministic fake, a service adapter, and a mechanical ban in `libpachinko` (either a `clippy.toml` `disallowed-*` entry or a crate ban in `scripts/check-effects.sh`) **plus** a proving fixture line in `tests/fixtures/effects-violation/` ([Decision 0008](../decisions/0008-std-library.md)) |
| Coupling and specification impact | Keeps tracing out of `pachinko.allium` and `quint/pachinko.qnt`, and keeps `libpachinko`'s module graph inside gate 7's coupling limits ([Architecture](architecture.md#the-library)); but richer pure outcomes that change a settled result are a specification change: `TickReport` is fixed by `@guarantee TickReportsLeasesAndCounts` (the lapsed leases and two decay counts, "and nothing else"), so per-record lapse links need either a separate pure observation value or a ruling to change that guarantee | Pulls observability concerns into `pachinko.allium` and adds another seam module / generic parameter to `Queue<R, C, L, ...>` |
| Outcome granularity today | `crates/pachinko/src/actor.rs` already logs from `TickReport`; however, `PublishOutcome::Superseded` currently folds `Supersede` and `DeferBehindHeldVersion` into one variant; `Queue::release` returns `(PocketFate, LeaseId)` and `TickReport` returns the lapsed leases plus counts of decayed superseded records and dead letters; neither names the records each lease end freed (the per-record `Freed` transitions). Rule-level spans or per-record lapse links need richer pure outcome data returned by `libpachinko` (still plain values, no effect) | Can emit callbacks inline during `Queue` rules without widening return types, at the cost of mixing side-effect hooks into every state transition |
| Owner-task channel crossing | HTTP handlers send a `Command` + `oneshot` across `actor.rs`'s bounded 1,024-slot tokio `mpsc` channel. Carrying the handler's span/context on `Command` lets the owner task link HTTP receive time to queue application without holding a lock | Still requires threading the caller's span/context into every `Queue` method call across the same `mpsc` channel |
| Throughput sensitivity ([Decision 0019](../decisions/0019-service-runtime-tokio-and-http.md)) | Decision 0019 measured that one per-request `INFO` log line cut publish throughput by roughly a third. That measured a log line; it does not measure span allocation or export cost under either architecture. Under D1, span emission can stay completely disabled by default (zero allocation on the owner task) and run exporter I/O asynchronously off the owner task | Passing a trait object or generic observer into every `Queue` operation still touches the serialized owner task on every rule, and whatever the observer does runs inside the serialized owner task; whether it allocates (a counter or a preallocated buffer need not) and what it costs are benchmark questions for the chosen implementation |

**Comparison conclusion:** if pachinko ever emits service-side spans, **D1 (service-only
instrumentation driven by richer pure `libpachinko` outcomes)** is strictly better aligned
with decisions 0003, 0008 and 0019 than D2. A throwaway spike proves trace shape and API
ergonomics, not production throughput or memory overhead; as an input to any future Option
E1 decision (not settled by
[Decision 0033](../decisions/0033-distributed-tracing-context-propagation.md)), adopting
service-side spans should be gated by a benchmark comparing disabled and enabled tracing
against decision 0019's baseline.

## Wire format, validation, limits, sampling and baggage (Question 7)

The eight points below set out the wire and runtime contract weighed for Options B, C and
D; the 2026-12-12 ruling for Option C is owned by
[Decision 0033](../decisions/0033-distributed-tracing-context-propagation.md).

### 1. Precedence when both an HTTP header and a JSON field are present

The JSON field is the **origin context**; the HTTP `traceparent`/`tracestate` header is
the **per-hop transport context**.

- **Ruled ([Decision 0033](../decisions/0033-distributed-tracing-context-propagation.md)):**
  origin travels **only** in the JSON `trace_context` field, uniformly on single `PUT` and
  on each `POST /records` row. HTTP `traceparent` and `tracestate` headers describe the
  hop only and are never stored, with no fallback and no merge (matching AWS SQS's
  separation of `AWSTraceHeader` from the HTTP header and CloudEvents' `ce-traceparent`
  separation).
- **Alternative weighed and not taken:** on `POST /records`, falling back to the HTTP
  request header was rejected from the outset because it would silently stamp a transport
  hop onto rows that sent no origin context (breaking Case 4 and mixed batches). On single
  `PUT`, an optional HTTP header fallback when JSON omits `trace_context` (ergonomic for
  `curl` or auto-instrumented HTTP clients, but risking storage of a reverse proxy's
  rewritten hop span instead of the publisher's creation span) was weighed and not taken.

### 2. Reserved keys in a metadata map (Option B, not taken)

Option C (adopted in
[Decision 0033](../decisions/0033-distributed-tracing-context-propagation.md)) avoids a
general key-value namespace altogether. Under Option B (`metadata: map<string, string>`,
weighed and not taken), a map would have needed to reserve:

- the lowercase W3C names `traceparent` and `tracestate`, either left opaque (keeping
  Option B's no-parsing upside) or validated if present (giving that upside up for these
  two keys);
- `baggage`, refused with `400 bad_request` if a caller writes it, consistent with point 8
  (merely discouraging it would still let a caller store baggage and get it back within
  the map's caps);
- a service-owned prefix (`pachinko.` or `x-pachinko-`) rejected from caller writes so
  future service metadata can never collide with caller keys;
- strict shape caps: at most 16 entries per version, key length at most 64 printable ASCII
  bytes, value length at most 512 bytes, total serialized map size at most 1,024 bytes.

### 3. Duplicate or missing fields and repeated headers

- **JSON body (`Option C`, ruled in [Decision 0033](../decisions/0033-distributed-tracing-context-propagation.md)):**
  if `trace_context` is omitted or `null`, the version carries no origin context (Case 4).
  Any other value must be an object; an array, string, number or boolean is refused with
  `400 bad_request`. If `trace_context` is an object, `traceparent` is required and an
  explicit `"tracestate": null` is refused with `400 bad_request` (ruled 2026-12-15 in
  [Decision 0033](../decisions/0033-distributed-tracing-context-propagation.md)); an
  object carrying
  `tracestate` without `traceparent` is invalid and refused with `400 bad_request`
  (matching W3C Trace Context's rule that a lone `tracestate` is invalid and must be
  discarded). A duplicate key or unknown field in one JSON object is refused with
  `400 bad_request` at deserialization using a derived struct (`#[derive(Deserialize)]`
  with `deny_unknown_fields`, as every existing request body uses; serde's derived
  `duplicate_field` rejects duplicate keys where a map or `serde_json::Value` would keep
  the last value). The derive alone also reads a JSON array as the fields in order and
  reads `"tracestate": null` as absent when typed `Option<String>`, so both the array
  refusal and the `"tracestate": null` refusal need explicit checks in the deserializer.
- **HTTP request headers:** per W3C Trace Context Section 3.3.1.1, multiple `tracestate`
  headers are combined in order with `,` before parsing; W3C Trace Context says nothing
  about multiple `traceparent` headers. Under Option C, HTTP trace headers are never
  stored and invalid or duplicate HTTP trace headers are ignored; how any future Option E1
  transport-span reader handles duplicate `traceparent` headers (for example treating them
  as invalid and ignoring them) is an input to that future decision, not settled by
  [Decision 0033](../decisions/0033-distributed-tracing-context-propagation.md).

### 4. HTTP-valid header with W3C-invalid value vs HTTP parser rejection

Step 2's live probe separated two distinct failure layers:

- **HTTP parser rejection (`hyper`):** syntactically invalid HTTP headers (control bytes,
  illegal header-name characters) fail in `hyper` with empty-body `400 Bad Request` before
  routing; more than 100 headers fail with empty-body `431 Request Header Fields Too Large`.
  Pachinko's JSON error envelope never runs for these.
- **HTTP-valid, W3C-invalid value:** reaches `axum` intact.
  - On an **HTTP transport header**, W3C Trace Context Sections 3.2.2.3 and 3.2.2.4
    require **ignoring** an invalid `traceparent` (and not parsing `tracestate`), and
    Section 4.3 describes the vendor creating a new `traceparent` — never failing the
    business HTTP request because an upstream proxy mangled a trace header.
    [Decision 0033](../decisions/0033-distributed-tracing-context-propagation.md) rules that
    invalid HTTP trace headers are ignored.
  - On a **JSON `trace_context` field** (stored data in Option C),
    [Decision 0033](../decisions/0033-distributed-tracing-context-propagation.md) rules
    strict **`400 bad_request` refusal** (consistent with T54's strict JSON input
    contract and base64 validation), rejecting malformed hex, uppercase letters, version
    `ff`, all-zero `trace-id`/`parent-id`, invalid `tracestate` characters, or `tracestate`
    without `traceparent` before any row applies. (The alternative weighed — silent
    drop-to-none, which hides caller bugs — was not taken.)

### 5. Refusal order at transport against the domain

[Decision 0025](../decisions/0025-caller-contract.md) draws a sharp line between
**transport/wire-shape refusals** (checked before the owner task runs) and **domain
refusals** (checked by `libpachinko` in rule order). On `POST /records` today, transport
checks run in order: `413 body_too_large` -> JSON deserialization (`400 bad_request`,
including unknown fields and out-of-range or non-integer ranks, `records[n]` path) and
non-empty `records` -> `413 too_many_rows` -> base64 decode (`400 bad_request`,
`row N:`) -> `413 payload_too_large` (`row N`)
([HTTP API](../reference/http-api.md#batch-publish)).

Ruled in [Decision 0033](../decisions/0033-distributed-tracing-context-propagation.md):
the shape of `trace_context` (absent, `null`, or an object, never an array, with a string
`traceparent` and an optional string `tracestate`, never `null`, ruled 2026-12-15) is
checked at deserialization (`400 bad_request` with its
`records[n]` path). W3C syntax and local byte/member caps are a route check **after**
`413 payload_too_large` and before any batch row is applied, refusing the first failing
row with plain `400 bad_request` naming the row (`row N:`), so every existing refusal
keeps its precedence and there is **no new refusal in
[`pachinko.allium`](../specs/pachinko.allium)**. Two alternatives were weighed and not
taken: checking syntax inside a custom deserializer (which would make a W3C-invalid value
outrank `413 too_many_rows` and the base64 checks) and adding a specification-level named
domain refusal alongside T52's refusals.

### 6. Byte limits per version, per reply and aggregate memory under `NeverRefusedForCapacity`

- **Per stored version (Option C, ruled in [Decision 0033](../decisions/0033-distributed-tracing-context-propagation.md)):**
  W3C-valid values are stored **verbatim byte for byte** (including `trace-flags` above
  `02`, empty `tracestate` members and optional whitespace), bounded by three local policy
  caps (not W3C validity limits) with `400 bad_request` above any cap:
  - a version `00` `traceparent` is exactly **55 ASCII bytes**;
  - a future-version `traceparent` (`01`–`fe`, version `ff` forbidden) is accepted under
    W3C Section 3.2.4 forward-compatible parsing — a valid 55-byte four-field prefix
    ending either immediately at byte 55 (end of string) or followed by `-` and further
    characters — ruled 2026-12-15 in
    [Decision 0033](../decisions/0033-distributed-tracing-context-propagation.md) to allow
    only header-safe ASCII (printable ASCII `0x20`–`0x7E`, space included, and horizontal
    tab `0x09`), stored and never interpreted, refusing any other character with
    `400 bad_request` in the route check — and capped at **128 bytes** (the
    alternative weighed — normalising later versions to 55-byte version `00`, giving up
    byte-for-byte preservation — was not taken);
  - `tracestate` is capped at **512 bytes** (W3C's minimum recommended propagation length)
    and **32 list-members counting empties**, refusing values over either cap with
    `400 bad_request` (the alternative weighed — silent whole-entry truncation — was not
    taken).
  - Maximum stored trace bytes per version: **567** with a 55-byte `traceparent`, **640**
    with a raw 128-byte future-version one (or `0` when omitted).
- **Per reply, encoded:** `tracestate` values may contain `"` and `\`, which JSON escapes
  to two bytes each, so a 512-byte `tracestate` can encode to about 1 KiB; with field
  names and a version `00` `traceparent`, allow about 1.1 KiB per record, or about 1.25 KiB
  with a 128-byte future-version one whose suffix is printable ASCII that also needs
  escaping (horizontal tab `0x09` also escapes to two bytes, and all other control
  characters are refused `400` under the 2026-12-15 ruling). A pull reply holds at most
  `max(0, min(limit, --max-pull-batch))` records (default cap 100): about 110 KiB of trace
  JSON in the worst case for version `00`, or about 124 KiB for future versions.
  **A lease read is not bounded by `--max-pull-batch`:**
  `GET /consumers/{consumer_id}/lease` returns the lease's whole held set. That set grows
  with each pull under the lease that hands out records (a `limit: 0` pull adds none),
  because acked and nacked records stay held until the lease ends, so its trace JSON grows
  with it (four pulls of 100 give 400 records, about 440 KiB in the worst case for version
  `00`, or about 496 KiB for future versions) and has no
  cap today. Recovery needs the complete held set, so capping the lease read like a pull
  would drop records Case 6 promises to return;
  [Decision 0033](../decisions/0033-distributed-tracing-context-propagation.md) rules that
  the lease read returns the whole held set, uncapped.
  On publish, `--max-batch-rows` (1,000) rows of trace JSON with ordinary escaping add
  about 1.1 MiB (version `00`) to 1.2 MiB (future versions) inside the 16 MiB
  `--max-body-bytes` default; a client may escape any
  character as `\uXXXX` (six bytes), so the encoded size of the same stored trace bytes is
  bounded only by `--max-body-bytes` (`413 body_too_large`).
- **Aggregate retained memory under `NeverRefusedForCapacity`:** per-version caps and shed
  TTL decay do **not** bound total memory, because `NeverRefusedForCapacity` forbids
  refusing publishes or bounding live records
  ([Security model](security-model.md#request-shape-limits)). At 1,000,000 live records
  carrying full 567-byte trace contexts, stored trace strings add about 541 MiB of raw
  data (about 52 MiB for a 55-byte `traceparent` alone, or 0 bytes when callers omit it),
  before allocation overhead. Keeping `tracestate` tightly capped at 512 bytes limits the
  multiplier per record, while aggregate RAM remains bounded only by deployment limits.

### 7. Sampling and whether a remote `sampled` flag drives local export

- **Under Option C (ruled in [Decision 0033](../decisions/0033-distributed-tracing-context-propagation.md)):**
  pachinko emits no spans and preserves `traceparent` (including its `trace-flags` byte)
  as stored, so the publisher's sampled flag reaches the consumer.
  Preserving the flag does not coordinate sampling across a span link: a consumer's
  `process` span is a root, or a child of the consumer's own context, so the consumer's
  sampler decides. With the default `ParentBased(root=AlwaysOn)`, a root `process` span is
  recorded even when the linked publisher span was not sampled, while a `process` span
  created under the consumer's own parent follows that parent's sampled flag (an unsampled
  local parent means it is dropped). A consumer that wants to
  follow the publisher's decision must read the stored flag itself (for example in a
  custom sampler), so sampling stays the publishing and consuming services'
  responsibility.
- **Under Option D / future Option E1 (service-side spans, not adopted):** pachinko is an
  unauthenticated service
  ([Security model](security-model.md#the-network-surface)). W3C Trace Context Section 7.2
  warns explicitly that naively continuing any incoming `sampled=1` trace on a public API
  (which OpenTelemetry's default `ParentBased(root=AlwaysOn)` sampler does) lets an
  unauthenticated caller force 100% span recording, exhaust CPU/memory, forge trace-id
  collisions or run up tracing-backend bills. As inputs to any future Option E1 decision
  (not settled by
  [Decision 0033](../decisions/0033-distributed-tracing-context-propagation.md)),
  service-side tracing would therefore stay **off by default**, and when enabled would
  apply a local rate-capped sampler (a fixed ratio bounds the share recorded, not the
  absolute export volume, which still grows with request rate) treating the remote
  `sampled` flag as a hint rather than an unconditional command, while still preserving
  each stored version's `traceparent` unchanged.

### 8. W3C Baggage policy

**Ruled policy ([Decision 0033](../decisions/0033-distributed-tracing-context-propagation.md)):
do not store, return or export W3C `baggage` in pachinko.** Ignore inbound `baggage` HTTP
headers and include no `baggage` field in Option C.

Four primary-source facts back this choice:

1. W3C Baggage requires propagating up to **8,192 bytes** and 64 entries per request —
   over 12 times the 640-byte worst-case budget of `traceparent` + `tracestate` (14 times
   the 567-byte one for version `00`) — amplifying
   unbounded memory growth under `NeverRefusedForCapacity`.
2. W3C Baggage Sections 4.1 and 5.1 describe baggage as meant for systems within the same
   trust boundary, note that it can carry user-identifiable data, and tell application
   owners either to keep confidential information out of it or to keep it off requests
   that cross trust boundaries. Refusing to store it is pachinko's own, stricter policy,
   not a W3C restriction.
3. Temporal's OpenTelemetry v2 documentation explicitly warns operators not to put
   credentials, tokens or personal data into baggage because persisted queue headers live
   far longer than a single RPC.
4. Pachinko has no authentication, TLS or tenant isolation
   ([Security model](security-model.md#the-network-surface)), so storing baggage inside
   records or read-only shed queues would risk cross-caller data exposure without adding
   distributed trace correlation.

## Related pages

- [Decision 0033: Distributed tracing: per-version W3C trace context, no service spans](../decisions/0033-distributed-tracing-context-propagation.md),
  the accepted ruling (not yet implemented) owned by this work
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
