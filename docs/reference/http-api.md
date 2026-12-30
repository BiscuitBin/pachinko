---
title: "HTTP API"
kind: "reference"
audience: [user, contributor, maintainer, operator, agent]
canonical_for: [http_api]
requires: []
---

# HTTP API

> **Status: not implemented.** The code this page describes was removed on 2026-12-29
> ([decision 0037](../decisions/0037-clean-slate.md)). It is kept as design input for the
> MVP. Where it and [`docs/specs/pachinko.allium`](../specs/pachinko.allium) disagree, the
> specification wins.

`pachinko serve` answers the routes below over HTTP/1.1, one per action of the
`Publishing` and `Consuming` surfaces of `docs/specs/pachinko.allium` that the service
exposes so far. The behaviour behind each route is the specification's; the wire shape
was chosen in [decision 0019](../decisions/0019-service-runtime-tokio-and-http.md) and
amended by [decision 0025](../decisions/0025-caller-contract.md),
[decision 0027](../decisions/0027-no-joining.md),
[decision 0030](../decisions/0030-record-names-and-put-route.md) and
[decision 0033](../decisions/0033-distributed-tracing-context-propagation.md), and this page owns it.
Bodies are JSON, payloads are base64 (the standard alphabet, with padding), optional
per-version trace origins travel in a JSON `trace_context` object
([Trace context](#trace-context)), and single
publishes address records in the path with literal `/` separators and per-segment
percent-encoding. There is no authentication, TLS
or rate limiting; [Security model](../explanation/security-model.md) says what that
exposes. The flags `serve` takes are in [Configuration](configuration.md#service-flags).

## Routes

| Method and path | Body | Surface action | Replies |
| --- | --- | --- | --- |
| `PUT /records/{*name}` | `{"rank": 1, "payload": "aGVsbG8="}` (optional `trace_context`) | `Publish` | 200 `{"outcome": "created"}`, or `"new_key"`, `"superseded"`, `"stale"`; 409 `equal_rank`; 400 `bad_request`; 413 `payload_too_large`, `body_too_large` ([Record names](#record-names), [Trace context](#trace-context)) |
| `POST /records` | `{"records": [{"pocket_key": "tenant-a", "record_key": "k1", "rank": 1, "payload": "aGVsbG8="}]}` (optional `trace_context` per row) | `Publish`, once per row | 200 `{"outcomes": [...]}`, one per row; 400 `bad_request`; 413 `too_many_rows`, `payload_too_large`, `body_too_large` ([Batch publish](#batch-publish)) |
| `POST /consumers/{consumer_id}/pull` | `{"limit": 10}` | `Pull` | 200 with a batch, or 200 `{"outcome": "no_pocket"}`, or 200 `{"outcome": "nothing_claimed"}`; 400 `bad_request` |
| `GET /consumers/{consumer_id}/lease` | none | the `Consuming` surface's `exposes` | 200 with the lease, or 204 with no body when the consumer id holds none |
| `POST /leases/{lease_id}/ack` | `{"consumer_id": "c1", "pocket_key": "tenant-a", "record_key": "k1"}` | `Ack` | 200 `{"expires_at": 1762500300000}`; 409 `lease_not_active`; 403 `lease_not_yours`; 404 `record_not_held`; 409 `mark_conflict`; 400 `bad_request` |
| `POST /leases/{lease_id}/nack` | `{"consumer_id": "c1", "pocket_key": "tenant-a", "record_key": "k1"}` | `Nack` | 200 `{"expires_at": 1762500300000}`; the refusals as ack |
| `POST /leases/{lease_id}/renew` | `{"consumer_id": "c1"}` | `Renew` | 200 `{"expires_at": 1762500300000}`; 409 `lease_not_active`; 403 `lease_not_yours`; 400 `bad_request` |
| `POST /leases/{lease_id}/release` | `{"consumer_id": "c1"}` | `Release` | 200 `{"pocket": "queued", "lease_id": "019a5d3b-6c40-74c3-98c4-dc0c0c073800"}` or `{"pocket": "idle", "lease_id": "..."}`; 409 `lease_not_active`; 403 `lease_not_yours`; 400 `bad_request` |
| `GET /healthz` | none | none | 200 `ok` as text |
| `GET /readyz` | none | none | 204 with no body while serving; 503 `not_ready` otherwise |

`rank` is a JSON number written as a plain integer, with no fraction or exponent, in the
specification's signed 64-bit range (`-2^63` to `2^63 - 1`). A rank outside that range
(`RankOutOfRange`, [decision 0025](../decisions/0025-caller-contract.md)), a number
written with a fraction or an exponent (such as `1.5` or `1e3`, even where its value is
a whole number), `-0` (which the JSON decoder reads as a float) or a quoted string is
refused with 400 `bad_request` before any state changes, and on `POST /records` one such
row refuses the whole batch before any row applies. Every value from
`-9223372036854775808` to `9223372036854775807` round-trips exactly. A `limit` of zero or
less with no active lease claims no pocket and answers 200
`{"outcome": "nothing_claimed"}` whether or not a pocket is queued; inside a held lease,
it extends the lease and returns an empty batch. A `limit` above `--max-pull-batch`
returns at most that many. Finding no pocket and claiming nothing are data, not errors.

No route registers a publisher or a consumer
([decision 0027](../decisions/0027-no-joining.md)). A publish names no publisher. A consumer
id is whatever the caller sends, in the path of a pull or a lease read and in the body
of a lease action, and it is accepted the first time it is sent: a pull by an id the
service has never seen claims a pocket when its `limit` is 1 or more and one is queued, and the lease read answers 204 for every id that
holds no lease, seen before or not. One consumer id holds at most one active lease, so two
workers that send the same consumer id share one lease: the second worker's pull is a
pull within the first's lease, either can ack, nack, renew or release under it, a
release by one ends it for both, and nothing detects or refuses the sharing. Workers
that are each to hold a pocket of their own each send an id of their own.

Every request body, and each row of a `POST /records` batch, is a JSON object: within
`--max-body-bytes`, any other JSON value (such as a positional array, `null`, a number or
a string) is refused with 400 `bad_request` and nothing is applied, while a body over
`--max-body-bytes` is refused with 413 `body_too_large` whatever its shape. Every JSON
request body also refuses any field its route does not read with 400 `bad_request`,
naming the unknown field, and nothing is applied. A client that still sends the
`publisher_id` a publish once required is therefore refused. On `POST /records`, a
non-object row or an unknown field inside a row is named by serde's 0-based path (for
example `records[1]` or `records[1].publisher_id`), and no row in the batch is applied.

A publish above the stored rank answers `superseded` whether or not a consumer holds the
key. When the record is waiting, the version it replaces is shed at once. When the
record is held under a lease, the held version is never shed: the new version waits
behind it until the lease ends, and a later, higher one replaces and sheds only that
waiting version. The publisher need not know which.

A batch is:

```json
{"outcome": "batch", "lease_id": "019a5d3b-6c40-74c3-98c4-dc0c0c073800", "pocket_key": "tenant-a",
 "expires_at": 1762501066784, "records": [{"record_key": "k1", "rank": 1, "payload": "aGVsbG8="}]}
```

Its records are the ones this pull handed out, oldest first. When a record version carries
a `trace_context`, its record object includes `"trace_context": {"traceparent": "..."}`
(with `"tracestate"` included only when present, never `null`); when absent,
`"trace_context"` is omitted. A lease is:

```json
{"lease_id": "019a5d3b-6c40-74c3-98c4-dc0c0c073800", "pocket_key": "tenant-a",
 "expires_at": 1762501066784,
 "records": [{"record_key": "k1", "rank": 1, "payload": "aGVsbG8=", "mark": "acked"}]}
```

Its records are every record the lease holds (uncapped by `--max-pull-batch`), smallest
position first, at the rank, payload and optional `trace_context` each was handed out
with, and each carries its `mark`: `unsettled`, `acked` or
`nacked`. Only the lease read shows the mark; a batch's records have none. `expires_at`
is milliseconds since the Unix epoch. `lease_id` is a 36-character hyphenated lower-case
RFC 9562 version 7 UUID (`8-4-4-4-12`), strictly rising across claims, carried on
batches, `GET /consumers/{consumer_id}/lease` and `POST /leases/{lease_id}/release`, and
named in the path of the four lease routes.

The lease id fences each action to the lease it was pulled under. An ack, nack, renew or
release succeeds only while that lease is active and the consumer's: once a lease has
ended it leaves the service's registry, so an action naming it is `lease_not_active`
even when the same consumer has claimed the same pocket again under a new lease.

An ack or a nack marks a held record and removes nothing, answering the lease's
`expires_at` (`at + --lease-ttl-ms`, where `at` is the later of the clock and the
queue's latest time; milliseconds since the Unix epoch). The record stays in the
lease's held set, on the lease read at the rank and payload it was handed out with,
until the lease ends, and it is not handed out again under that lease. The first mark
stands: for a held record named by its own pocket and record key, a repeat sets
`expires_at` to `at + --lease-ttl-ms` just as a first mark does and answers that
`expires_at`, changing nothing else (a repeat may answer the same `expires_at`, in the
same millisecond or when the clock sits behind the queue's latest time, and nothing in
the answer tells a repeat from a first mark), and the other mark — an ack of a nacked
record or a nack of an acked one — is refused with 409 `mark_conflict` (naming another
pocket is refused with 404 `record_not_held`). The first ack or nack of a record also
resets its pocket's count of consecutive lapses (below) to zero. Ack, nack and renew
each set `expires_at` to `at + --lease-ttl-ms`; a refused action changes and resets
nothing.

A lease's end, by release or by lapse alike, reconciles every held record by its mark,
so a lapse keeps every ack and nack. An unsettled record is queued again at its
position; when a newer version waits behind it, the held version becomes a superseded
record and the newer version takes its position. An acked version is consumed, and a
nacked one becomes a dead letter, so a dead letter appears when the lease ends, never
at the nack; a newer version waiting behind either is queued at the position it
arrived at. A release ends the lease that way, requeues the pocket at the back
(`queued`) or, with no records left, leaves it idle until a publish revives it
(`idle`), and answers that `pocket` fate beside `lease_id`, the ended lease's id. No
action checks `expires_at` against the clock: a late action the owner applies before the
lapse succeeds (decision 0019).

A pull under a lease extends it whatever the batch holds, an empty batch included. A
pull that returns no records, because `limit` is zero or less or the pocket has no
queued record left (each is held, or none remains), still moves `expires_at`
to now plus `--lease-ttl-ms` and keeps the pocket, so a consumer that pulls in a loop
holds its pocket, emptied or not, until it releases the lease, as long as the owner
applies each pull before the lease lapses: once `expires_at` has passed, a lapse applied
first ends the lease as if no pull had come (below), so a loop that pulls less often
than every `--lease-ttl-ms` can lose its pocket. The release is the client's to send. No
pull claims an empty pocket, and no pull with `limit` below 1 claims a pocket: a pull
without a lease and `limit` below 1 claims nothing and answers 200
`{"outcome": "nothing_claimed"}` whether or not a pocket is queued, and one with
`limit` at least 1 claims only a queued pocket, which always has a record, and answers
`no_pocket` when there is none.

A lease nobody pulls under, acks, nacks or renews lapses: the service sweeps every
`--sweep-ms`, and the sweep ends every lease whose `expires_at` has passed, reconciles
its held records as a release does and keeps the pocket at the front of the queue, so
the next pull claims it. After `--max-consecutive-expiries` lapses with no ack, nack,
release or publish revival between them the pocket parks instead, and no pull claims it
until a publish adds a record to it or raises one; a stale publish leaves it parked. A
pocket whose records were all acked or nacked, with no newer version waiting behind
any, has none left and goes idle below that count. The sweep is not instant:
a lease can stay active past `expires_at` for up to one sweep, plus the application of
the sweep in progress and of the command the owner is applying, and a sweep reads the
time once, so a lease expiring while one runs waits for the next. A pull, ack, nack or
renew the owner applies in that window, before the lapse, succeeds and extends the lease,
and a release applied in it succeeds by ending the lease and reconciling its records; neither
is refused for being late (decision 0019). Arrival does not decide: a sweep the owner
takes up first ends the lease, and an ack, nack, renew or release already waiting then
gets `lease_not_active`. Recovery after a consumer dies therefore takes `--lease-ttl-ms`
plus that window. Once the lapse is applied, the old lease is `lease_not_active` to
every lease route, and `GET /consumers/{consumer_id}/lease` answers 204. A pull names no
lease, so one applied after the lapse, already waiting or not, is not refused: at
`limit` below 1 it claims nothing and answers `nothing_claimed`; at `limit` at least 1
it claims a pocket under a new lease and is handed the records the lapse queued, up to
its `limit`, when the lapsed pocket is the one it claims, or answers `no_pocket`.

A lease route applies the transport's checks before anything reaches the owner — body
size, JSON shape (including unknown fields and, on `ack` and `nack`, required
`pocket_key` beside `consumer_id` and `record_key`) and parsing the path's `lease_id` as a
36-character hyphenated lower-case UUID (`8-4-4-4-12`; upper case, mixed case,
unhyphenated or any other shape is refused with 400 `bad_request`) — and then hands the
action to the queue, which checks its contract refusals in `LeaseActionRefusals` order
([decision 0025](../decisions/0025-caller-contract.md), amended by
[decision 0030](../decisions/0030-record-names-and-put-route.md)): an active lease has
`lease_id` (409 `lease_not_active`, for a lease that has ended and an id never issued
alike), that active lease is the consumer id's (403 `lease_not_yours`), and, for ack and
nack, the lease holds the submitted `(pocket_key, record_key)` pair (404
`record_not_held`, quoting both keys separately and never joined with `/`) and — for a
held record named by its own pocket — a repeat succeeds and the other mark is refused
with 409 `mark_conflict`. No record-name syntax precheck
runs ahead of the lease checks on `ack` or `nack`, so a wrong or malformed decoded
`pocket_key` or `record_key` obeys the same order (`lease_not_active`, then
`lease_not_yours`, then `record_not_held`) and leaves state, marks, expiry and `latest`
unchanged. A well-formed 36-character hyphenated lower-case UUID whose version is not 7
(for example a UUIDv4) passes the parser and is answered 409 `lease_not_active`; this
holds unconditionally for every `LeaseIds` implementation plugged into `Queue`, because
the library rejects any id on claim whose version is not 7 or whose variant is not `0b10`.
The consumer id itself is never checked: one the service has never seen is answered by
the same checks, `lease_not_active` for a lease that is not active and `lease_not_yours`
for another id's active lease.

Every command reaches the queue through one owner task, in arrival order. A pull whose
client has disconnected before the owner reaches it is skipped, so no lease is granted
to nobody. A client that disconnects while its pull is being applied, or whose pull is
answered 408, never sees the batch reply, but its held records and `lease_id` are
visible through `GET /consumers/{consumer_id}/lease`. The records of that lost batch
stay held and are not handed out again: the consumer's next pull is a pull within the
same lease, which returns only records newly held, extends the lease and carries its id.
To recover without pulling more records, read `lease_id` and the held set from the lease
read (or pull with `{"limit": 0}`, which extends the lease while it is still active and
answers 200 `{"outcome": "nothing_claimed"}` without claiming a new pocket if it has
already lapsed), then act on the held records or release the lease; otherwise the lease
lapses at its `expires_at` once the consumer stops pulling.

A request body any route reads is at most `--max-body-bytes`, 16 MiB unless set: a longer
body is refused with 413 `body_too_large`, by its `Content-Length` before it is read, or,
without one, once the read passes the limit, whatever its content type. A payload, on
the single `PUT` or on a batch row, is at most `--max-payload-bytes` once decoded, 1 MiB
unless set; a longer one is 413 `payload_too_large`, and the single `PUT` counts as row 1.
These are refusals of a request's shape, never of the queue's room.

## Record names

Every publish names its record by a `(pocket_key, record_key)` pair obeying the
specification's record-name rules
([decision 0030](../decisions/0030-record-names-and-put-route.md)):

- `pocket_key` is one or more non-empty `/`-separated segments (for example `tenant-a` or
  `my-bucket/2026/invoices`).
- `record_key` is one non-empty segment containing no `/` (for example `receipt.pdf`).
- The combined full name `pocket_key + "/" + record_key` is at most 1,024 UTF-8 bytes.
- NUL (`\0`), CR (`\r`), LF (`\n`), and any `/` segment equal to `.` or `..` are refused
  in either key. Segments such as `.hidden` or `receipt.v1.pdf` are valid.
- Nothing is normalised: no case folding, Unicode normalisation, trimming, `\`-to-`/`
  rewriting or dot-segment resolution. Internally `pocket_key` stays one flat string under
  one queue and one pocket order.
- A key whose decoded UTF-8 text literally contains `%2F` (sent as `"x%2Fy"` on
  `POST /records`, or percent-encoded once as `PUT /records/a/x%252Fy`) is valid.

On `PUT /records/{*name}` (for example `PUT /records/my-bucket/2026/invoices/receipt.pdf`),
the service reads the raw request URI path (excluding any `?query` string) after reading
the JSON body, splits `{*name}` on literal `/` keeping empty segments, refuses `%2F` or
`%2f` anywhere in the raw path, percent-decodes each segment once strictly (every `%` must
be followed by two ASCII hex digits, so `k%GG` is refused and never aliases `k%25GG`),
checks UTF-8 (refusing `%FF` and overlong sequences such as `%C0%AF`), splits at the last
literal `/` into `pocket_key` and `record_key`, and applies the record-name rules above.
Callers must percent-encode `#` as `%23` (the `http` crate strips a bare `#` fragment
before the service sees the path), and encode `?`, `%`, spaces and non-ASCII bytes within
each segment while keeping `/` separators literal.

Single `PUT /records/{*name}` runs its checks in this order before reaching the owner:

1. `--max-body-bytes` -> 413 `body_too_large`
2. `Content-Type`, JSON object shape (including nested `trace_context` object shape, missing or non-string `traceparent`, explicit `"tracestate": null`, unknown or duplicate fields), and `rank` (`RankOutOfRange`) -> 400 `bad_request`
3. Raw URI path (`%2F`/`%2f`, percent-decoding, UTF-8, last-`/` split) and record-name rules (`InvalidRecordName`) -> 400 `bad_request`
4. Base64 `payload` decoding -> 400 `bad_request`
5. `--max-payload-bytes` -> 413 `payload_too_large` (naming `row 1`)
6. `trace_context` decoded byte length and ASCII character bounds ([Trace context](#trace-context)) -> 400 `bad_request`
7. Queue owner -> 200 `{"outcome": ...}` or 409 `equal_rank`

`PUT /records/` (empty tail) is routed explicitly so it runs the body checks first (steps
1–2) and then answers a structured JSON 400 `bad_request`. `PUT /records` (no trailing
slash) hits `POST /records` and answers 405 Method Not Allowed before any body check. No
static subroute matching a non-empty tail sits under `/records/` so nothing shadows a
valid record name.

## Batch publish

`POST /records` publishes many records in one request:

```json
{"records": [{"pocket_key": "tenant-a", "record_key": "k1", "rank": 1, "payload": "aGVsbG8="},
             {"pocket_key": "tenant-a", "record_key": "k1", "rank": 1, "payload": "aGVsbG8="}]}
```

It answers 200 with one outcome per row, in row order, each `created`, `new_key`,
`superseded`, `stale` or `equal_rank`:

```json
{"outcomes": ["created", "equal_rank"]}
```

An equal rank is answered for its row alone, where the single `PUT` answers 409
`equal_rank`; the specification refuses a publish at the stored rank (`PublishRefusals`),
whatever its payload.
Rows apply in order and independently, as one command to the owner, so no other request
runs between two rows: a row's outcome never undoes an earlier row, and a batch is never
undone as a set.

The whole request is refused, before any row applies, by the first of these checks that
fails (once the command reaches the owner, a 408 `request_timeout` may still apply if the
owner finishes processing it after the handler times out):

| Check | Refusal |
| --- | --- |
| The body exceeds `--max-body-bytes`, by its `Content-Length` or as read | 413 `body_too_large` |
| The content type is not JSON, the body is not the JSON object the route takes, a row is not a JSON object, a required field is missing, a field is unknown, duplicated or wrongly typed, `trace_context` is neither an object nor `null` or breaks these rules inside (an explicit `"tracestate": null` included), a row's `rank` is outside signed 64-bit range or not written as a plain integer, or `records` is empty | 400 `bad_request`, naming the first error deserialization meets (an unknown field by name and, on a row, with its 0-based `records[n]` path), or saying that `records` is empty |
| More rows than `--max-batch-rows` | 413 `too_many_rows` |
| A row's `(pocket_key, record_key)` breaks the record-name rules (`InvalidRecordName`), the first such row | 400 `bad_request`, naming the row (`row N:`) |
| A row's payload is not base64, the first such row | 400 `bad_request`, naming the row (`row N:`) |
| A row's decoded payload exceeds `--max-payload-bytes`, the first such row | 413 `payload_too_large`, naming the row (`row N`) |
| A row's `trace_context` breaks the decoded byte length or ASCII character bounds, the first such row | 400 `bad_request`, naming the row (`row N:`) |

JSON deserialization errors met while decoding a row (such as a non-object row, a
malformed `trace_context` object, or an unknown, duplicate, missing or wrongly typed
field in a row) name the row using serde's 0-based path (`records[n]`), while a syntax
error between rows (such as a trailing comma) names `records` alone, and the route's own
checks (record names, base64 decoding, payload size and `trace_context` bounds) count
rows from 1 (`row 1`, `row 2`). Each check runs across every row before the next check
starts: record names, then base64 decoding, then payload size, and finally `trace_context`
bounds, so an earlier check on a later row always wins over a later check on an earlier
row, and within one check the first failing row is named. An empty `records` is refused
because a batch carries at least one row: a request that publishes nothing is answered as
malformed, not with 200 and no outcomes. No other check depends on a first row.

The three caps are not chosen to fit together, and the body cap is the outer bound. A
1,000-row batch, the `--max-batch-rows` default, fits under the 16 MiB `--max-body-bytes`
default only when its base64 payloads average under about 16 KiB; a full batch of 1 MiB
payloads would be about 1.3 GiB and is refused as `body_too_large`. Optional
`trace_context` fields sit outside `--max-payload-bytes` and count toward
`--max-body-bytes`. The load check guarantees only that one maximum payload with the
shortest valid names (`"a"`, `"k"`) and no `trace_context` fits in a one-row batch or a
single `PUT`
([Configuration](configuration.md#service-flags)).

## Trace context

> **Status: not implemented.** Trace context was implemented only on pull request 118
> (commit `3d2fef2`), which was not merged with its code.

Both `PUT /records/{*name}` and each row of `POST /records` accept an optional JSON
`trace_context` field carrying that version's distributed trace origin
([decision 0033](../decisions/0033-distributed-tracing-context-propagation.md)):

```json
{"rank": 1, "payload": "aGVsbG8=",
 "trace_context": {"traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01",
                   "tracestate": "rojo=00f067aa0ba902b7"}}
```

- **Shape.** Omitting `trace_context` or sending `"trace_context": null` means no trace
  context. When non-null, `trace_context` must be a JSON object with a required string
  `traceparent` and an optional string `tracestate`. A non-object (including a JSON
  array), a missing or non-string `traceparent`, an explicit `"tracestate": null`, or any
  unknown or duplicate key is refused at deserialization with 400 `bad_request` (naming
  `records[n]` in a batch) before any row applies.
- **Bounds and verbatim carry-through.** Bounds count decoded string bytes, not JSON
  escape spelling, and run after `413 payload_too_large` as fixed library constants with
  no CLI flag:
  - `traceparent`: 1 to 128 decoded bytes (`MAX_TRACEPARENT_BYTES`) of printable ASCII
    (`0x20`–`0x7E`, space included, no horizontal tab).
  - `tracestate`: when present, 0 to 512 decoded bytes (`MAX_TRACESTATE_BYTES`) of
    printable ASCII (`0x20`–`0x7E`) and horizontal tab (`0x09`); the empty string `""` is
    accepted.
  - W3C Trace Context syntax is not parsed, no 32-member `tracestate` cap applies, and
    values are stored and returned byte for byte without normalization or truncation.
- **Replies and HTTP headers.** `POST /consumers/{consumer_id}/pull` and uncapped
  `GET /consumers/{consumer_id}/lease` include `"trace_context"` on each record that
  carries one and omit it when absent. Inside a returned `trace_context` object, an absent
  `tracestate` is omitted, never `null`, so a returned `trace_context` object can be
  re-published unchanged. Inbound HTTP `traceparent`, `tracestate` and `baggage` headers
  (valid, invalid or duplicated) are ignored and never populate `trace_context`. Pachinko
  emits no distributed trace spans of its own.
- **Per-version lifecycle.** `trace_context` travels with its version's payload through
  every rule: queued supersede, deferral behind a held version, stale arrival, requeue on
  release or lapse, parked revival and dead-lettering. A winning publish without
  `trace_context` carries none and never inherits a replaced or held version's context; an
  `equal_rank` refusal leaves stored state unchanged and discards the incoming context.
- **Consumer contract and batch-link policy.** Because pachinko checks only shape and
  ASCII byte bounds, a carried value may fail W3C parsing in the consumer. A failed
  extraction must yield no origin and must never fall back to the consumer's ambient span
  (with an OpenTelemetry propagator, extract against an empty context). Consumers should
  attach an extracted origin as a span link rather than a parent span. On a batch span,
  clients merge two links only when the origin and per-row attributes are both identical,
  cap links in order at the SDK's link limit and record total and dropped counts; a
  record's own `process` span carries at most one origin link.

## `GET /readyz`

`GET /healthz` is liveness: 200 whenever the process serves HTTP. `GET /readyz` is
readiness, the route a load balancer or an orchestrator's probe should read. It reports
the queue owner's state:

| State | Reply |
| --- | --- |
| `starting` | 503 `{"error": "not_ready", "message": "starting"}`: the listener is bound but the owner has not begun taking commands. |
| `serving` | 204 with no body. |
| `stopping` | 503 `{"error": "not_ready", "message": "stopping"}`: shutdown has begun, or a task of the server has ended. |

Neither probe is bounded by the request timeout, and neither is logged above `debug`.

## Request timeout

Every route but `/healthz` and `/readyz` is bounded by `--request-timeout-ms` (30000 by
default). A handler still running at the bound is dropped and answered 408
`request_timeout`. A command the handler already sent to the owner is not withdrawn: the
owner still applies it. A client whose publish timed out may therefore find the record
applied. Retrying is safe. A `stale` outcome, or on the single `PUT` a 409 `equal_rank`
at the same rank, means a record at that rank or higher is already stored, whether the
first attempt or another publish stored it. It does not prove the first attempt landed:
a 408 can come before the command reaches the owner, for example while the body is still
being read. The usual cause is an owner far behind on its commands.

The flag bounds a handler and nothing else. Nothing bounds a connection that sends
nothing, or a request head that trickles in or never completes: the service keeps such a
connection open until the client closes it or the service stops. A request body that
stalls is bounded only by its handler's timeout.
[Security model](../explanation/security-model.md#request-shape-limits) says what to put
in front of an exposed listener.

## Shutdown

On SIGTERM or SIGINT, `GET /readyz` answers 503 `stopping` at once, the listener stops
accepting, and requests in flight finish. After `--shutdown-grace-ms` (5000 by default)
the service stops waiting for the connections still open, and the owner stops taking
commands. The service does not close such a connection: it lasts until its request has
been answered, its client closes it, or the process exits, which closes it without a
reply. Until then the request is handled as at any other time, the request timeout
included, with one difference: a command it sends once the owner has stopped is refused
503 `not_ready`. Any of the service's tasks still running one more grace period later
is aborted, and `serve` exits non-zero. A grace of 0 stops waiting at once and gives the
service's tasks up to 1 second to end before aborting what is left, so a clean stop still
exits 0. A client that sees a 503, a refused connection or a closed connection during
the window retries once the service is back. The queue is in memory, so a restarted
service starts empty.

## Errors

Every refusal has the body `{"error": "<code>", "message": "<text>"}`, and one
exhaustive map in `crates/pachinko/src/http.rs` gives each code its status. Where a
message quotes submitted pocket or record keys (`bad_request` on an invalid record name,
`equal_rank`, `record_not_held` and `mark_conflict`), each key is quoted separately —
whole up to 1,024 UTF-8 bytes (covering every valid key), and when longer cut on a UTF-8
character boundary at or below 1,024 bytes followed by its byte length (so even an
all-control-character key such as `U+007F`, whose escapes grow sixfold in the message and
sevenfold once JSON-escaped, keeps a two-key reply within ~14.7 KiB):

| Code | Status | When |
| --- | --- | --- |
| `equal_rank` | 409 | The rank equals the stored record's (`PublishRefusals`). The publish is refused, whatever the payload, and nothing changes. |
| `lease_not_active` | 409 | A lease action names a lease id no active lease holds (`LeaseActionRefusals`: an ended lease or an id never issued). |
| `lease_not_yours` | 403 | A lease action names another consumer id's active lease (`LeaseActionRefusals`). |
| `record_not_held` | 404 | An ack or nack, under the caller's own active lease, names a `(pocket_key, record_key)` pair the lease does not hold, including another pocket or malformed keys (`LeaseActionRefusals`). |
| `mark_conflict` | 409 | An ack, under the caller's own active lease, names a held record (by its own pocket and record key) already nacked, or a nack one already acked (`LeaseActionRefusals`); the first mark stands. |
| `bad_request` | 400 | The body or a batch row is not a JSON object, the body is not the JSON the route takes (including a `rank` outside signed 64-bit range, `RankOutOfRange`, or not written as a plain integer, or a malformed nested `trace_context` object), a field is missing (such as `pocket_key` on `ack`/`nack` or `traceparent` inside `trace_context`), unknown or duplicated, a record name breaks the [record-name rules](#record-names) (`InvalidRecordName`), a `PUT /records/{*name}` path carries raw `%2F`/`%2f`, a malformed percent escape, non-UTF-8 bytes or an empty tail (`PUT /records/`), a batch's `records` is empty, a payload is not base64, a `trace_context` breaks the [trace-context bounds](#trace-context), or a lease id is not a 36-character hyphenated lower-case UUID (`8-4-4-4-12`). |
| `too_many_rows` | 413 | A batch carries more rows than `--max-batch-rows`. |
| `payload_too_large` | 413 | A payload decodes to more bytes than `--max-payload-bytes`; the message names the row. |
| `body_too_large` | 413 | The request body is longer than `--max-body-bytes`. |
| `not_ready` | 503 | `GET /readyz` while the service is starting or stopping; any other route once the queue's owner has stopped; or the library refused with a variant the map does not know, which is also logged as an error. No route answers 500. |
| `request_timeout` | 408 | The handler ran past `--request-timeout-ms`. A command it sent may still be applied; see [Request timeout](#request-timeout). |

## Not exposed

Each superseded record and dead letter keeps its payload and optional `trace_context` for
as long as the entry exists. Early reclamation under capacity pressure is specified
(`NeverRefusedForCapacity`) but not yet built, so today entries end only when they decay:
`--superseded-ttl-ms` after a record was shed and `--dead-letter-ttl-ms` after the lease
that nacked it ended, on the first sweep after that. No route reads them: who reads them is the specification's second open question. A publish is never refused
for want of room (the specification's `NeverRefusedForCapacity`): a service under load
makes the request wait for the owner, and the 413s above refuse a request's shape only.
A pull is never refused for want of a pocket.

## Related pages

- [Decision 0019: The service runtime: tokio, one owner task and HTTP/JSON](../decisions/0019-service-runtime-tokio-and-http.md)
- [Decision 0025: The caller contract](../decisions/0025-caller-contract.md)
- [Decision 0030: Slash-delimited record names, InvalidRecordName and PUT /records/{*name}](../decisions/0030-record-names-and-put-route.md)
- [Decision 0033: Distributed tracing: carry per-version trace context untouched, no service spans](../decisions/0033-distributed-tracing-context-propagation.md)
- [Configuration](configuration.md)
- [Test and debug](../how-to/test-and-debug.md)
- [Architecture](../explanation/architecture.md)
- [Security model](../explanation/security-model.md)
