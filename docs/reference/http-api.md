---
title: "HTTP API"
kind: "reference"
audience: [user, contributor, maintainer, operator, agent]
canonical_for: [http_api]
requires: []
---

# HTTP API

> **Design, not yet built.** The [specification](../specs/pachinko.allium) wins where
> they differ.

HTTP/1.1 with JSON bodies. The service provides no authentication, TLS or rate limiting
([Security model](../explanation/security-model.md)); flag defaults live in
[Configuration](configuration.md).

## Routes

Every field is required unless marked optional.

| Route | Request body | Success |
| --- | --- | --- |
| `PUT /records/{*name}` (`pocket_key/record_key`) | `rank`, `payload`, optional `trace_context` | `200` `{"outcome": "created"}`, `new_key`, `superseded` or `stale` |
| `POST /records` | `{"records": [row, ...]}`; row: `pocket_key`, `record_key`, `rank`, `payload`, optional `trace_context` | `200` `{"outcomes": [...]}` in row order: the four above or `equal_rank` |
| `POST /consumers/{consumer_id}/pull` | `limit` | `200` batch, `{"outcome": "no_pocket"}` or `{"outcome": "nothing_claimed"}` |
| `GET /consumers/{consumer_id}/lease` | None | `200` lease; `204`, no body, when holding none (including an id never seen before) |
| `POST /leases/{lease_id}/ack` and `/nack` | `consumer_id`, `pocket_key`, `record_key` | `200` `{"expires_at": ms}` |
| `POST /leases/{lease_id}/renew` | `consumer_id` | `200` `{"expires_at": ms}` |
| `POST /leases/{lease_id}/release` | `consumer_id` | `200` `{"pocket": "queued" or "idle", "lease_id": "..."}` (ended lease) |
| `GET /healthz` | None | `200` text `ok` whenever serving HTTP |
| `GET /readyz` | None | `204`, no body, while serving; else `503` `not_ready` |

- With no lease, `limit` below 1 returns `nothing_claimed` even when a pocket is queued;
  inside a lease, it returns an empty batch and extends the lease.
- `no_pocket` requires `limit` of 1 or more. The service caps `limit` above
  `--max-pull-batch` and accepts the request.
- `POST /records` applies rows in order as one command: no other request runs between
  rows, and `equal_rank` undoes nothing. Single `PUT` answers `409`.
- `created` means a new pocket and record; `new_key`, a new record in an existing pocket;
  `superseded`, a higher rank than the stored one; `stale`, a lower rank, so the publish
  becomes a discard and the key's record and remembered rank stay as they are.
- A key leaves when it was acked or nacked and its lease ends with no newer version waiting.
  While it has no record, the rank at which it last left judges a publish: a higher rank
  answers `new_key`, a lower one `stale`, and an equal one is refused. A key that left at
  `2^63 - 1` accepts no newer version.
- Publishing above stored rank returns `superseded` even when a consumer holds the key,
  without telling the publisher.

## Replies

```json
{
  "outcome": "batch",
  "lease_id": "019a5d3b-6c40-74c3-98c4-dc0c0c073800",
  "pocket_key": "tenant-a",
  "expires_at": 1762501066784,
  "records": [
    {"record_key": "k1", "rank": 1, "payload": "aGVsbG8="}
  ]
}
```

| Field | Batch (`pull`) | Lease (`GET .../lease`) |
| --- | --- | --- |
| `outcome` | `"batch"` | Absent |
| `records` | Only those this pull handed out, oldest first, at most `--max-pull-batch` | Every held record, smallest position first, uncapped |
| Each record adds | Nothing | `mark`: `unsettled`, `acked` or `nacked` |
| `trace_context` | Present when the version has one; omitted otherwise | Same |

## Field encodings

| Field | Form |
| --- | --- |
| Any body or row | JSON object; unknown, duplicate, missing or wrongly typed field answers `400` |
| `rank` | Exact JSON integer, `-2^63` to `2^63 - 1`; no quotes, fraction (`1.0`), exponent (`1e3`) or `-0` |
| `limit` | Signed 64-bit JSON integer |
| `payload` | Standard base64 with padding; may be empty |
| `expires_at` | Milliseconds since Unix epoch |
| `lease_id` | 36-character hyphenated **lower-case** UUID version 7; other forms answer `400`, and other UUID versions answer `409` `lease_not_active` |
| `consumer_id` | Any string, accepted on first use, never checked or registered; one id holds at most one lease, so consumers sharing an id share one lease |
| `pocket_key` | One or more `/`-separated segments: `tenant-a`, `my-bucket/2026/invoices` |
| `record_key` | One segment with no `/` |
| `trace_context` | Optional JSON object (next section) |

Full names (`pocket_key/record_key`) hold at most 1,024 UTF-8 bytes with no
normalisation. They forbid empty, `.` or `..` segments and NUL, CR or LF
([specification](../specs/pachinko.allium)); see
[decision 0030](../decisions/0030-record-names-and-put-route.md) for the order in which
name checks report broken rules.

### Names in the PUT path

![A PUT path splits at its last literal slash into pocket_key and record_key, and is decoded after the split; an encoded slash is refused.](../decisions/0030/name-split.svg)

| Path after `/records/` | `pocket_key` | `record_key` |
| --- | --- | --- |
| `my-bucket/2026/receipt.pdf` | `my-bucket/2026` | `receipt.pdf` |
| `a/x%252Fy` | `a` | `x%2Fy` (literal text) |
| `a/x%2Fy` | `400`: encoded slash refused, either case | |
| `k1` or empty | `400`: both keys required | |

- The service ignores any query string and percent-decodes each segment once strictly,
  refusing bad escapes (`%GG`) or non-UTF-8 with `400`.
- Percent-encode `#` as `%23`, along with `?`, `%`, spaces and non-ASCII. An unencoded
  `#` is cut off as a fragment, silently shortening the name.
- Check names before building URLs: clients and proxies may rewrite `/./` and `/../` to
  another route ([decision 0030](../decisions/0030-record-names-and-put-route.md)).
- `PUT /records` with no slash answers `405`; `PUT /records/` answers `400` after
  checks 1 and 2.

## Trace context

Optional per-version JSON object `{"traceparent": "...", "tracestate": "..."}` on both
publish routes.

| Field | Presence | Decoded bytes | Characters |
| --- | --- | --- | --- |
| `trace_context` | Optional; `null` means none | | |
| `traceparent` | Required string | 1 to 128 | Printable ASCII (`0x20` to `0x7E`) |
| `tracestate` | Optional; explicit `null` is `400` | 0 to 512 | Same, plus tab (`0x09`) |

- The service never parses W3C syntax and returns values byte for byte. It omits absent
  `tracestate` instead of `null`, so clients can republish returned objects unchanged.
- Shape fails at check 2; bounds fail at check 7. No flag changes these limits.
  `trace_context` counts toward `--max-body-bytes`, and does not count toward
  `--max-payload-bytes`.
- The service ignores inbound HTTP `traceparent`, `tracestate` and `baggage` headers.
- A publish without `trace_context` carries none and never inherits
  ([specification](../specs/pachinko.allium)).
- Values may fail W3C parsing in consumers. Treat failure as no origin, never fall back
  to the current span, and attach origins as span links instead of parents
  ([decision 0033](../decisions/0033-distributed-tracing-context-propagation.md)).
- On a batch span, merge two links only when their origin and per-row attributes are
  identical. Cap batch links at the SDK limit with total and dropped counts, and put at
  most one origin link on a record's own span.

## Order of checks

The first failing check is the answer.

| # | Check | `PUT /records/...` | `POST /records` | Pull | Ack, nack, renew, release | Answer |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Body within `--max-body-bytes` | Yes | Yes | Yes | Yes | `413` `body_too_large` |
| 2 | JSON `Content-Type`, shape, `rank` range | Yes | Yes, then non-empty `records` | Yes | Yes | `400` `bad_request` |
| 3 | Rows within `--max-batch-rows` | | Yes | | | `413` `too_many_rows` |
| 4 | Path, record name or `lease_id` | Raw path, then name rules | Name rules | | `lease_id` form | `400` `bad_request` |
| 5 | `payload` is base64 | Yes | Yes | | | `400` `bad_request` |
| 6 | Decoded payload within `--max-payload-bytes` | Yes | Yes | | | `413` `payload_too_large` |
| 7 | `trace_context` length and characters | Yes | Yes | | | `400` `bad_request` |
| 8 | Queue | `equal_rank` | Per row | | `lease_not_active`, `lease_not_yours`; ack and nack also `record_not_held`, `mark_conflict` | Error codes |

- On `POST /records`, any failure in checks 1 to 7 refuses the batch before a row
  applies. Each check runs across every row before the next starts, so an earlier check on a later row wins and names the first bad row. Check 2 counts rows
  from 0 (`records[1]`); checks 4 to 7 count from 1 (`row 2`).
- Check 1 uses `Content-Length` before reading, or bytes read without one, before
  `Content-Type`.
- A missing or wrong `Content-Type` answers `400` instead of `415`.
- Ack and nack skip name checks before check 8, so malformed keys follow queue order
  (`record_not_held` on your active lease).

## Error codes

Body: `{"error": "<code>", "message": "<text>"}`. Refusals at checks 1 to 8 change
nothing; `408` leaves it unknown.

| Code | Status | When |
| --- | --- | --- |
| `bad_request` | `400` | Check 2, 4, 5 or 7 fails |
| `lease_not_yours` | `403` | Active lease is another consumer id's |
| `record_not_held` | `404` | Lease lacks `(pocket_key, record_key)`; wrong pocket answers the same |
| `request_timeout` | `408` | Handler passed `--request-timeout-ms`; command may still apply |
| `equal_rank` | `409` | Single `PUT`: `rank` equals the stored rank or, when the key has no record, the rank at which it last left, whatever the payload |
| `lease_not_active` | `409` | No active lease has that id: ended or never issued |
| `mark_conflict` | `409` | Ack of a nacked record or nack of an acked one; first mark stands |
| `body_too_large` | `413` | Body over `--max-body-bytes` on any route reading one |
| `payload_too_large` | `413` | Decoded payload over `--max-payload-bytes` |
| `too_many_rows` | `413` | Batch over `--max-batch-rows` |
| `not_ready` | `503` | `/readyz` while starting or stopping; other routes after queue stops |

- The router's own `404` (unknown path) and `405` (wrong method) return no JSON body.
- No code means full. The service never refuses a publish for capacity, and under load
  requests wait (`NeverRefusedForCapacity`, [specification](../specs/pachinko.allium)).
- No route answers `500`. The service maps unknown library refusals to `503` `not_ready`
  and logs an error.
- A failed lease-id source is not a refusal: the service stops at the first pull that
  needs a new id, and that pull gets no reply.
- Messages quote `pocket_key` and `record_key` separately. A key over 1,024 bytes is cut at
  a character boundary and followed by its length in bytes.

## Readiness, timeout and shutdown

### Readiness

| State | `GET /readyz` | Other routes |
| --- | --- | --- |
| `starting`: port bound, queue not accepting commands | `503` `not_ready`, message `starting` | Undecided |
| `serving` | `204` | Normal |
| `stopping`: signal or ended service task | `503` `not_ready`, message `stopping` | In-flight requests finish; `503` `not_ready` after queue stops |

`GET /healthz` is liveness and `GET /readyz` serves load balancers.
`--request-timeout-ms` applies to neither.

### Timeout and lost pull replies

A `408` does not show whether the command applied. Retrying a publish is safe: `stale`
or `equal_rank` means that you or someone else already published that rank or a higher one.
That version may be stored, or may have been acked or nacked and have left.

- The service skips a pull whose client disconnects before the queue reaches it,
  granting no lease.
- If a pull applies and its reply is lost, its records stay held and the next pull does
  not hand them out again. Read them with `GET /consumers/{consumer_id}/lease`, then
  ack, nack or release.

### Shutdown

![Timeline of shutdown on SIGTERM or SIGINT across the two grace windows.](http-api/shutdown.svg)

A clean stop exits `0`, and aborting a task exits non-zero.
A request still open at exit gets no reply. The queue lives in memory: a restart starts
empty and earlier lease ids are inactive.

Shutdown can take up to twice `--shutdown-grace-ms` (10 seconds at the 5,000 ms default,
or 1 second at `0`) plus the longest command or tick. Because `docker stop` kills a
container after 10 seconds by default, pass a longer `-t` (or a smaller grace) so the
container is not killed before shutdown finishes. In a container, bind `0.0.0.0` with
`--listen`, because a published port cannot reach loopback.

## Not exposed

- No route reads discards or dead letters. See
  [decision 0038](../decisions/0038-shed-listing-and-new-pocket-first.md) for the ruled
  read-only listing and its open points; it is not built.
- No route lists pockets or records
  ([decision 0030](../decisions/0030-record-names-and-put-route.md)).

## Undecided

- How `consumer_id` is percent-encoded in a path.
- What routes other than `GET /readyz` answer while starting.
- The exit status when shutdown cuts a connection but aborts no task.
