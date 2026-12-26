---
title: "HTTP API"
kind: "reference"
audience: [user, contributor, maintainer, operator, agent]
canonical_for: [http_api]
requires: []
---

# HTTP API

`pachinko serve` answers the routes below over HTTP/1.1, one per action of the
`Publishing` and `Consuming` surfaces of `docs/specs/pachinko.allium` that the service
exposes, and two probes. The behaviour behind each route is the specification's; the wire shape
was chosen in [decision 0019](../decisions/0019-service-runtime-tokio-and-http.md) and
amended by [decision 0025](../decisions/0025-caller-contract.md),
[decision 0027](../decisions/0027-no-joining.md),
[decision 0030](../decisions/0030-record-names-and-put-route.md) and
[decision 0037](../decisions/0037-one-crate-one-queue.md), and this page owns it.
Bodies are JSON, payloads are base64 (the standard alphabet, with padding), and single
publishes address records in the path with literal `/` separators and per-segment
percent-encoding. There is no authentication, TLS
or rate limiting; [Security model](../explanation/security-model.md) says what that
exposes. The flags `serve` takes are in [Configuration](configuration.md#service-flags).

## Routes

| Method and path | Body | Surface action | Replies |
| --- | --- | --- | --- |
| `PUT /records/{*name}` | `{"rank": 1, "payload": "aGVsbG8="}` | `Publish` | 200 `{"outcome": "created"}`, or `"new_key"`, `"superseded"`, `"stale"`; 409 `equal_rank`; 400 `bad_request`; 413 `body_too_large` ([Record names](#record-names)) |
| `POST /records` | `{"records": [{"pocket_key": "tenant-a", "record_key": "k1", "rank": 1, "payload": "aGVsbG8="}]}` | `Publish`, once per row | 200 `{"outcomes": [...]}`, one per row; 400 `bad_request`; 413 `body_too_large` ([Batch publish](#batch-publish)) |
| `POST /consumers/{consumer_id}/pull` | `{"limit": 10}` | `Pull` | 200 with a batch, or 200 `{"outcome": "no_pocket"}`, or 200 `{"outcome": "nothing_claimed"}`; 400 `bad_request` |
| `GET /consumers/{consumer_id}/lease` | none | the `Consuming` surface's `exposes` | 200 with the lease, or 204 with no body when the consumer id holds none; 400 `bad_request` for a consumer id that is not UTF-8 |
| `POST /leases/{lease_id}/ack` | `{"consumer_id": "c1", "pocket_key": "tenant-a", "record_key": "k1"}` | `Ack` | 200 `{"expires_at": 1762500300000}`; 409 `lease_not_active`; 403 `lease_not_yours`; 404 `record_not_held`; 409 `mark_conflict`; 400 `bad_request` |
| `POST /leases/{lease_id}/nack` | `{"consumer_id": "c1", "pocket_key": "tenant-a", "record_key": "k1"}` | `Nack` | 200 `{"expires_at": 1762500300000}`; the refusals as ack |
| `POST /leases/{lease_id}/renew` | `{"consumer_id": "c1"}` | `Renew` | 200 `{"expires_at": 1762500300000}`; 409 `lease_not_active`; 403 `lease_not_yours`; 400 `bad_request` |
| `POST /leases/{lease_id}/release` | `{"consumer_id": "c1"}` | `Release` | 200 `{"pocket": "queued", "lease_id": "019a5d3b-6c40-74c3-98c4-dc0c0c073800"}` or `{"pocket": "idle", "lease_id": "..."}`; 409 `lease_not_active`; 403 `lease_not_yours`; 400 `bad_request` |
| `GET /healthz` | none | none | 200 `ok` as text |
| `GET /readyz` | none | none | 204 with no body |

A `{consumer_id}` or `{lease_id}` whose percent-escapes do not decode to UTF-8, such as
`a%FFb`, is 400 `bad_request` on every route that takes one.
Every route that reads a body can also answer 413 `body_too_large`. A path no route
matches is 404 and a method its route does not take is 405, both with an empty body. The
order of an object's keys in a reply is not part of the contract; the service writes them
alphabetically.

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

Its records are the ones this pull handed out, oldest first. A lease is:

```json
{"lease_id": "019a5d3b-6c40-74c3-98c4-dc0c0c073800", "pocket_key": "tenant-a",
 "expires_at": 1762501066784,
 "records": [{"record_key": "k1", "rank": 1, "payload": "aGVsbG8=", "mark": "acked"}]}
```

Its records are every record the lease holds, smallest position first, at the rank and
payload each was handed out with, and each carries its `mark`: `unsettled`, `acked` or
`nacked`. Only the lease read shows the mark; a batch's records have none. `expires_at`
is milliseconds since the Unix epoch. `lease_id` is a 36-character hyphenated lower-case
RFC 9562 version 7 UUID (`8-4-4-4-12`), strictly rising across claims, carried on
batches, `GET /consumers/{consumer_id}/lease` and `POST /leases/{lease_id}/release`, and
named in the path of the four lease routes.

The lease id fences each action to the lease it was pulled under. An ack, nack, renew or
release succeeds only while that lease is active and the consumer's: once a lease has
ended the queue forgets it, so an action naming it is `lease_not_active`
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
action checks `expires_at` against the clock: a late action the queue takes before the
lapse succeeds (decision 0019).

A pull under a lease extends it whatever the batch holds, an empty batch included. A
pull that returns no records, because `limit` is zero or less or the pocket has no
queued record left (each is held, or none remains), still moves `expires_at`
to now plus `--lease-ttl-ms` and keeps the pocket, so a consumer that pulls in a loop
holds its pocket, emptied or not, until it releases the lease, as long as the queue
takes each pull before the lease lapses: once `expires_at` has passed, a lapse applied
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
a lease can stay active past `expires_at` for up to `--sweep-ms` plus the time the sweep
itself takes, and a sweep reads the time once, so a lease expiring while one runs waits
for the next. A pull, ack, nack or renew the queue takes in that window, before the
lapse, succeeds and extends the lease, and a release taken in it succeeds by ending the
lease and reconciling its records; neither is refused for being late (decision 0019).
Arrival does not decide: when the sweep is taken first it ends the lease, and an ack,
nack, renew or release already waiting then gets `lease_not_active`. Recovery after a consumer dies therefore takes `--lease-ttl-ms`
plus that window. Once the lapse is applied, the old lease is `lease_not_active` to
every lease route, and `GET /consumers/{consumer_id}/lease` answers 204. A pull names no
lease, so one applied after the lapse, already waiting or not, is not refused: at
`limit` below 1 it claims nothing and answers `nothing_claimed`; at `limit` at least 1
it claims a pocket under a new lease and is handed the records the lapse queued, up to
its `limit`, when the lapsed pocket is the one it claims, or answers `no_pocket`.

A lease route applies the transport's checks before anything reaches the queue — body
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
(for example a UUIDv4) passes the parser and is answered 409 `lease_not_active`, because
no lease was ever granted under it.
Beyond decoding as UTF-8, the consumer id itself is never checked: one the service has
never seen is answered by the same checks, `lease_not_active` for a lease that is
not active and `lease_not_yours` for another id's active lease.

Each request takes the queue's one lock once, for one step, so requests are answered as if
they came one after another. A pull whose client has gone is still applied once its request
has been read, so a lease can be granted to nobody. The client never sees the batch, but its
held records and `lease_id` are visible through `GET /consumers/{consumer_id}/lease`. The records
of that lost batch stay held and are not handed out again: the consumer's next pull is a pull within the
same lease, which returns only records newly held, extends the lease and carries its id.
To recover without pulling more records, read `lease_id` and the held set from the lease
read (or pull with `{"limit": 0}`, which extends the lease while it is still active and
answers 200 `{"outcome": "nothing_claimed"}` without claiming a new pocket if it has
already lapsed), then act on the held records or release the lease; otherwise the lease
lapses at its `expires_at` once the consumer stops pulling.

A pull and a lease read look through the active leases for the consumer's, so each costs
time in proportion to the number of active leases
([decision 0037](../decisions/0037-one-crate-one-queue.md)).

A request body any route reads is at most `--max-body-bytes`, 16 MiB unless set. A longer
one is refused with 413 `body_too_large` once the bytes read pass the limit, whatever its
content type and whatever `Content-Length` it declared, so a client that declares a long
body and never sends it gets no answer. The service stops reading there and closes the
connection, so a client still sending a body far over the limit can meet a reset connection
before it reads the 413; nothing is stored either way. This is a refusal of a request's
shape, never of the queue's room; a payload and a batch's row count have no limit of their
own.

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

Single `PUT /records/{*name}` runs its checks in this order before reaching the queue:

1. `--max-body-bytes` -> 413 `body_too_large`
2. `Content-Type`, JSON object shape, unknown fields, and `rank` (`RankOutOfRange`) -> 400 `bad_request`
3. Raw URI path (`%2F`/`%2f`, percent-decoding, UTF-8, last-`/` split) and record-name rules (`InvalidRecordName`) -> 400 `bad_request`
4. Base64 `payload` decoding -> 400 `bad_request`
5. The queue -> 200 `{"outcome": ...}` or 409 `equal_rank`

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
Rows apply in order and independently, under one hold of the queue's lock, so no other
request runs between two rows: a row's outcome never undoes an earlier row, and a batch is never
undone as a set.

The whole request is refused, before any row applies, by the first of these checks that
fails:

| Check | Refusal |
| --- | --- |
| The body read exceeds `--max-body-bytes` | 413 `body_too_large` |
| The content type is not JSON, the body is not the JSON object the route takes, a row is not a JSON object, a field is missing, unknown or wrongly typed, a row's `rank` is outside signed 64-bit range or not written as a plain integer, or `records` is empty | 400 `bad_request`, naming the first error deserialization meets (an unknown field by name and, on a row, with its 0-based `records[n]` path), or saying that `records` is empty |
| A row's `(pocket_key, record_key)` breaks the record-name rules (`InvalidRecordName`), the first such row | 400 `bad_request`, naming the row (`row N:`) |
| A row's payload is not base64, the first such row | 400 `bad_request`, naming the row (`row N:`) |

JSON deserialization errors met while decoding a row (such as a non-object row or an
unknown, missing or wrongly typed field in a row) name the row using serde's 0-based path
(`records[n]`), while a syntax error between rows (such as a trailing comma) names
`records` alone, and the route's own checks (record names and base64 decoding) count rows
from 1 (`row 1`, `row 2`). Every row is checked for a valid record name before any row's
base64 is decoded. An empty `records` is refused because a batch carries at least one row:
a request that publishes nothing is answered as malformed, not with 200 and no outcomes.
No other check depends on a first row.

## Probes

`GET /healthz` answers 200 `ok` and `GET /readyz` answers 204, each whenever the process
serves HTTP. The queue exists before the listener does and a stopping service accepts no
connection, so there is no state in which one answers and the other refuses.

## Request timeout

There is none ([decision 0037](../decisions/0037-one-crate-one-queue.md)). A connection
that sends nothing, a request head that trickles in and a body that stalls each stay open
until the client closes the connection or the service stops.
[Security model](../explanation/security-model.md#request-shape-limits) says what to put
in front of an exposed listener.

## Shutdown

On SIGTERM or SIGINT the listener closes, so a new connection is refused, idle connections
are closed, and the service exits 0 once every request in progress has been answered.
Nothing bounds that wait: a client that stalls part-way through sending a request holds
the process open until it closes its connection or a supervisor kills the process, so run
the service under a supervisor with a kill timeout. A client that meets a refused or a
closed connection retries once the service is back. The queue is in memory, so a restarted
service starts empty.

## Errors

Every refusal has the body `{"error": "<code>", "message": "<text>"}`, and one
exhaustive map in `src/http.rs` gives each code its status. Read the code, not the
message: the text is for a person and may change. Where a
message quotes submitted pocket or record keys (`bad_request` on an invalid record name,
`equal_rank`, `record_not_held` and `mark_conflict`), each key is quoted separately —
whole up to 1,024 UTF-8 bytes (covering every valid key), and when longer cut on a UTF-8
character boundary at or below 1,024 bytes followed by its byte length. An invalid record name is refused
with both keys and not with the rule it broke:

| Code | Status | When |
| --- | --- | --- |
| `equal_rank` | 409 | The rank equals the stored record's (`PublishRefusals`). The publish is refused, whatever the payload, and nothing changes. |
| `lease_not_active` | 409 | A lease action names a lease id no active lease holds (`LeaseActionRefusals`: an ended lease or an id never issued). |
| `lease_not_yours` | 403 | A lease action names another consumer id's active lease (`LeaseActionRefusals`). |
| `record_not_held` | 404 | An ack or nack, under the caller's own active lease, names a `(pocket_key, record_key)` pair the lease does not hold, including another pocket or malformed keys (`LeaseActionRefusals`). |
| `mark_conflict` | 409 | An ack, under the caller's own active lease, names a held record (by its own pocket and record key) already nacked, or a nack one already acked (`LeaseActionRefusals`); the first mark stands. |
| `bad_request` | 400 | The body or a batch row is not a JSON object, the body is not the JSON the route takes (including a `rank` outside signed 64-bit range, `RankOutOfRange`, or not written as a plain integer), a field is missing (such as `pocket_key` on `ack`/`nack`) or unknown, a record name breaks the [record-name rules](#record-names) (`InvalidRecordName`), a `PUT /records/{*name}` path carries raw `%2F`/`%2f`, a malformed percent escape, non-UTF-8 bytes or an empty tail (`PUT /records/`), a batch's `records` is empty, a payload is not base64, a consumer id in the path is not UTF-8 once decoded, or a lease id is not a 36-character hyphenated lower-case UUID (`8-4-4-4-12`). |
| `body_too_large` | 413 | The request body is longer than `--max-body-bytes`. |

No route answers a 5xx status, and none answers 408.

## Not exposed

The superseded records and the dead letters are kept until they decay,
`--superseded-ttl-ms` after a record was shed and `--dead-letter-ttl-ms` after the lease
that nacked it ended, on the first sweep after that. No route reads them: who reads them is the specification's second open question. A publish is never refused
for want of room (the specification's `NeverRefusedForCapacity`): a service under load
makes the request wait for the queue's lock, and the 413 above refuses a request's shape
only.
A pull is never refused for want of a pocket.

## Related pages

- [Decision 0019: The service runtime: tokio, one owner task and HTTP/JSON](../decisions/0019-service-runtime-tokio-and-http.md)
- [Decision 0025: The caller contract](../decisions/0025-caller-contract.md)
- [Decision 0030: Slash-delimited record names, InvalidRecordName and PUT /records/{*name}](../decisions/0030-record-names-and-put-route.md)
- [Decision 0037: One binary crate, with the queue as its one deep object](../decisions/0037-one-crate-one-queue.md)
- [Configuration](configuration.md)
- [Test and debug](../how-to/test-and-debug.md)
- [Architecture](../explanation/architecture.md)
- [Security model](../explanation/security-model.md)
