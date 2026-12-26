---
title: "Decision 0033: Distributed tracing: carry per-version trace context untouched, no service spans"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_distributed_tracing]
requires: []
---

# Decision 0033: Distributed tracing: carry per-version trace context untouched, no service spans

> **Status: accepted, not yet implemented (ruled 2026-12-18 under
> `.scratch/tickets/T71-review-tracing-research.md`; landed by
> `.scratch/tickets/T70-trace-context-propagation.md`).**

**Note, 2026-12-26 (amended by [decision 0037](0037-one-crate-one-queue.md)).** The ruling
stands and is still not implemented. Where it names the library or the service's limits,
it now lands in `src/queue/` and `src/http.rs`, and `--max-body-bytes` is the one limit
left.

## Context

On 2026-12-10 the maintainer asked how distributed traces should travel from publishers,
through pachinko, to consumers. Research across six primary standards and fifteen split
queues and brokers is recorded in
[Prior art](../explanation/prior-art.md#evidence-for-distributed-tracing-across-queues-and-brokers),
followed by an unmerged proof-of-concept spike (`spike/t69-trace-propagation` at
`46b28f1`, evidence only and never merged) under
`.scratch/tickets/T69-distributed-tracing-research.md`. Three findings shaped the ruling:

1. Across the fifteen surveyed queues and brokers read on 2026-12-11, none was found to
   enable OpenTelemetry client spans by default, and Temporal (off by default) was the
   only server found emitting OpenTelemetry spans itself.
2. Every surveyed system with official or community end-to-end trace propagation carries
   trace context in a slot kept apart from the application body.
3. OpenTelemetry messaging conventions and the CloudEvents distributed-tracing extension
   both separate per-item origin context from per-hop HTTP transport headers, and
   OpenTelemetry defaults to span links rather than parent-child edges across queued or
   batched work.

Before this decision, pachinko carries no trace context on any record or shed entry,
serves single publish at `PUT /records/{*name}`
([Decision 0030](0030-record-names-and-put-route.md)), requires every JSON request body
and batch row to be a JSON object refusing unknown fields
([HTTP API](../reference/http-api.md)), and ignores inbound HTTP trace headers. On
2026-12-18 the maintainer reviewed the evidence under
`.scratch/tickets/T71-review-tracing-research.md` and ruled on the design, specification
form and bounds below.

## Options considered

- **Nothing now:** defer or decline trace propagation; not taken because the maintainer
  wants trace carry-through for the minimum viable product.
- **Option A (caller envelope inside `payload`):** callers wrap context inside opaque
  payload bytes; not taken because it consumes `--max-payload-bytes`, forces cross-language
  envelope handling and hides trace context inside encoded payload bytes on shed entries.
- **Option B (bounded metadata map):** general `map<string, string>` per version; not
  taken because it opens an unauthenticated metadata surface with reserved-key rules and
  baggage or privacy risk.
- **Option C — carry untouched (adopted):** optional per-version JSON `trace_context`
  carrying `traceparent` and optional `tracestate`, checked only for JSON shape, byte
  length and safe ASCII characters, with no broker spans. Strict W3C `400` validation
  (which can reject an entire batch over an optional tracing field and does not prevent
  consumer fallback bugs) and silent drop-to-none (which alters caller values and requires
  a parser) were weighed inside Option C and not taken.
- **Option D (Option C plus service spans now):** adds OpenTelemetry dependencies,
  hot-path span work and an unauthenticated sampling denial-of-service surface; not taken.
- **Option E (Option C plus pluggable hook):** identical to Option C until a feature
  exists; service-side spans stay deferred to a separate future decision in the E1 shape.
- **Bare single identifier:** a bare span identifier gives neither trace lookup nor span
  links, and a bare trace identifier supports trace lookup alone without span links; not
  taken.

## Decision

1. **Wire field, shape and refusal rules.** `trace_context` is an optional JSON object on
   `PUT /records/{*name}` and on each row of `POST /records`, holding a required string
   `traceparent` and an optional string `tracestate`. An absent or `null` `trace_context`
   means no context. A non-object (including a JSON array), a missing or non-string
   `traceparent`, an explicit `"tracestate": null`, an unknown or duplicate key, or a
   value outside the bounds below answers `400 bad_request` and, in a batch, refuses the
   entire batch before any row applies. In a batch, a shape error names serde's
   `records[n]` path (0-based) and a bounds error names `row N:` (1-based). Each check of
   point 3 runs over the whole batch before the next one starts, so the answer is the
   earliest failing check's, and it names the first row that fails that check, whichever
   field fails.
2. **Bounds and verbatim carry-through.** Bounds count decoded bytes, not JSON spelling.
   `traceparent` must be 1 to 128 decoded bytes of printable ASCII (`0x20` to `0x7E`,
   space included, no tab). `tracestate` must be 0 to 512 decoded bytes of printable ASCII
   (`0x20` to `0x7E`) and horizontal tab (`0x09`); the empty string is accepted because
   the OpenTelemetry SDK's default injection sends it. W3C syntax is not checked, no entry
   count applies, and values are stored and returned byte for byte.
3. **Check order.** Relative to each endpoint's existing checks, validation runs in this
   order: `413 body_too_large`, JSON shape `400 bad_request`, `413 payload_too_large`, and
   then `trace_context` bounds `400 bad_request`.
4. **Replies and HTTP headers.** Stored `trace_context` is returned with each record by
   `POST /consumers/{consumer_id}/pull` and by uncapped `GET /consumers/{consumer_id}/lease`,
   and is omitted when absent. Inside a returned `trace_context` object, an absent
   `tracestate` is omitted, never `null`, so a returned `trace_context` can be published
   again unchanged. HTTP `traceparent`, `tracestate` and `baggage` headers are never read
   or stored, and invalid or duplicate HTTP trace headers are ignored.
5. **Per-version lifecycle.** `trace_context` belongs to one version and moves with that
   version's payload through every rule: deferral behind a held version, queued and
   deferred supersede, stale arrival, requeue on release or lapse, and dead-lettering on
   release or lapse. A winning publish without `trace_context` carries none and never
   inherits a replaced or held version's context. An `equal_rank` refusal changes nothing
   and discards the incoming context.
6. **Specification and Quint form.** In [`pachinko.allium`](../specs/pachinko.allium), a
   version's opaque content is its payload bytes plus the optional trace context sent with
   them; `payload` and `held_payload` carry both as one unit everywhere, including on
   `SupersededRecord` and `DeadLetter`. No Quint model change is required because
   `quint/pachinko.qnt`'s `Payload` already stands for the whole opaque version content.
7. **No spans, no OpenTelemetry dependency, no new effect trait, no new specification
   refusal.** Pachinko emits no distributed trace spans, adds no OpenTelemetry crate to
   `Cargo.toml` or `Cargo.lock`, adds no new effect trait to `libpachinko`
   ([Decision 0003](0003-effects-behind-traits.md),
   [Decision 0008](0008-std-library.md)), and adds no new refusal to
   [`pachinko.allium`](../specs/pachinko.allium) ([Decision 0025](0025-caller-contract.md)).
   Service-side spans would require a separate decision taking the E1 shape (opt-in spans
   in `crates/pachinko` behind a Cargo feature and runtime flag, driven by pure outcomes).
8. **Consumer contract and batch-link policy.** A failed extraction yields no origin and
   must never fall back to the consumer's ambient span (with an OpenTelemetry propagator,
   extract against an empty context). Consumers should attach the extracted origin as a
   span link rather than a parent span. On a batch span, clients merge two links only when
   origin and per-row attributes are both identical, cap links in order at the SDK limit
   and record total and dropped counts; a record's own `process` span carries at most one
   origin link.

## Consequences

- Publishers and consumers gain per-version trace carry-through across single publish,
  batch publish, pull, deferral, redelivery and lease recovery with zero OpenTelemetry
  runtime dependencies, no W3C parser in the publish path, and no new effect trait.
- Because the specification states payload bytes and optional trace context as one opaque
  unit, `just plan-spec pachinko` plans no separate trace-context obligations. Catalog
  scenarios in [Testing](../reference/testing.md) must therefore pin trace context across
  every lifecycle case, while the payload size limit (`--max-payload-bytes`) remains
  distinct from the trace-context bounds.
- A value that is invalid under W3C Trace Context syntax but within the length and
  character bounds is accepted at publish and surfaces only at the consumer, where a
  failed extraction must yield no origin and never fall back to the ambient span.
- Existing `PocketRecords` implementations must change their signatures to accept and
  return the new version value carrying trace context. On HTTP, trace bytes count toward
  `--max-body-bytes`, so a batch near that cap can now answer `413 body_too_large`.
- Origins are caller-asserted on an unauthenticated API
  ([Security model](../explanation/security-model.md#request-shape-limits)), aggregate
  resident memory remains unbounded under `NeverRefusedForCapacity` (up to 640 raw trace
  bytes per live or shed version), and `GET /consumers/{consumer_id}/lease` replies remain
  uncapped.
- No shed reader exists until deferred `.scratch/tickets/T39-decide-q2-q6.md` lands (open
  question 2 in [`pachinko.allium`](../specs/pachinko.allium)). Early shed reclamation is
  specified but not yet built, so shed entries end only at expiry today and `T70` does not
  build early reclamation.

## What would reopen this

- Operator demand for pachinko-internal spans, opening a separate decision in the E1
  shape.
- Operational evidence that malformed carried values break real consumers or need
  publish-time W3C syntax checks (reopening drop-to-none or strict `400`).
- Demand for general caller metadata or W3C Baggage alongside authentication and trust
  boundaries.
- Shed memory pressure once `T70` lands (and again if persistence or
  `.scratch/tickets/T39-decide-q2-q6.md` lands), or a need to drop or trim `tracestate`
  independently on shed entries (which would reopen separate trace fields in
  [`pachinko.allium`](../specs/pachinko.allium)).

## Related pages

- [Prior art](../explanation/prior-art.md#evidence-for-distributed-tracing-across-queues-and-brokers)
- [`pachinko.allium`](../specs/pachinko.allium)
- [HTTP API](../reference/http-api.md)
- [Security model](../explanation/security-model.md)
- [Testing](../reference/testing.md)
- [Decision 0003: Effects behind traits](0003-effects-behind-traits.md)
- [Decision 0008: A std library, with effects kept out mechanically](0008-std-library.md)
- [Decision 0025: The caller contract](0025-caller-contract.md)
- [Decision 0030: Slash-delimited record names, InvalidRecordName and PUT /records/{*name}](0030-record-names-and-put-route.md)
