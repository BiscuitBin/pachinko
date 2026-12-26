# pachinko

pachinko is a small in-memory work queue served over HTTP/JSON. A **publisher** publishes keyed,
ranked **records** into **pockets**. A **consumer** pulls records from one pocket at a time, under
an exclusive **lease** on that pocket, and acks each record when it is done with it.

Status: early. Everything is in memory, and there is no authentication and no TLS. This document is
the specification.

## Run it

Start the server:

```sh
$ cargo run --locked
listening on http://127.0.0.1:8080
```

In another terminal, publish a record, then supersede it with a version of higher rank:

```sh
$ curl --json '{"pocket_key": "tenant-a", "record_key": "k1", "rank": 1, "payload": {"width": 640}}' http://127.0.0.1:8080/publish
{"outcome":"created"}
$ curl --json '{"pocket_key": "tenant-a", "record_key": "k1", "rank": 2, "payload": {"width": 800}}' http://127.0.0.1:8080/publish
{"outcome":"superseded"}
```

Pull up to ten records as `worker-1`:

```sh
$ curl --json '{"consumer_id": "worker-1", "limit": 10}' http://127.0.0.1:8080/pull
{"lease_id":"8f6febd1-d6f3-44b7-9938-811ee824d02d","pocket_key":"tenant-a","ttl_ms":300000,"records":[{"record_key":"k1","rank":2,"payload":{"width": 800}}]}
```

Ack the record, with the lease id from your own pull. Success is a 204 with no body:

```sh
$ curl -w '%{http_code}\n' --json '{"lease_id": "8f6febd1-d6f3-44b7-9938-811ee824d02d", "record_key": "k1"}' http://127.0.0.1:8080/ack
204
```

Pull again. There is no more work, which is also a 204:

```sh
$ curl -w '%{http_code}\n' --json '{"consumer_id": "worker-1", "limit": 10}' http://127.0.0.1:8080/pull
204
```

## How it works

A pocket keeps one record per **record key**, oldest first. A record is a record key, a **rank** (a
signed 64-bit integer) and a **payload** (any JSON). A pocket exists while it has a record or a
lease. The pockets that are not leased wait in the **pocket order**, first in, first out. A pocket
has at most one lease, and so does a **consumer id**.

**publish** puts a record into a pocket. It is never refused. The outcome is:

- `created` if the pocket has no record with that key. The record goes behind the pocket's others.
  If the pocket did not exist, it is created at the back of the pocket order.
- `superseded` if the rank is higher than the stored record's. The new rank and payload replace the
  stored ones and the record keeps its position, even while the old version is held under a lease.
- `stale` if the rank is lower or equal. Nothing changes, so retrying a publish is harmless while
  the record is still in the queue.

**pull** hands out a **batch**: up to `limit` records of one pocket, oldest first.

- If the consumer has a lease, the batch comes from its pocket and skips the record keys the lease
  already holds. The lease id stays the same.
- If the consumer has no lease, or its pocket has nothing more to hand out, the consumer moves on:
  its lease, if any, ends, and it claims the front pocket of the pocket order under a new lease.
- If the pocket order is empty, there is nothing to hand out.

A batch is never empty. The lease holds each record handed out until it is acked; the record itself
stays in its pocket. A pull that moves on therefore says "I am done with whatever I did not ack".

**ack** finishes one held record. The record is removed, unless a higher rank superseded it since it
was handed out: then the newer version stays in position and can be handed out, also under this
lease. An ack is refused, and changes nothing, with:

- `lease_not_active` if no active lease has that id: it was never issued, or it has ended.
- `record_not_held` if the lease does not hold that record key: it was never handed out, or it is
  already acked.

**renew** extends the lease. It is refused with `lease_not_active` as above.

**release** ends the lease. If the lease is not active it does nothing; it is never refused.

**Lapse.** A lease expires one lease TTL after it was claimed, and every successful pull, ack and
renew under it starts the TTL again. A lease that expires **lapses**: it ends at that moment. Leases
that expire together end in the order of their pocket keys.

**When a lease ends**, by release, by lapse or by a pull that moves on, its unacked records become
available again. If the pocket has records, it joins the back of the pocket order; if not, it is
forgotten.

## HTTP API

Every message is a `POST` with a JSON object as its body and `Content-Type: application/json`. All
fields shown are required.

| Route | Body | Replies |
| --- | --- | --- |
| `POST /publish` | `{"pocket_key": "tenant-a", "record_key": "k1", "rank": 1, "payload": <any JSON>}` | 200 `{"outcome": "created"}`, `"superseded"` or `"stale"` |
| `POST /pull` | `{"consumer_id": "worker-1", "limit": 10}` | 200 `{"lease_id": "<uuid>", "pocket_key": "tenant-a", "ttl_ms": 300000, "records": [{"record_key": "k1", "rank": 1, "payload": <JSON>}]}`; 204 when there is nothing to hand out |
| `POST /ack` | `{"lease_id": "<uuid>", "record_key": "k1"}` | 204; 409 `{"error": "lease_not_active"}`; 409 `{"error": "record_not_held"}` |
| `POST /renew` | `{"lease_id": "<uuid>"}` | 204; 409 `{"error": "lease_not_active"}` |
| `POST /release` | `{"lease_id": "<uuid>"}` | 204, always |
| `GET /healthz` | none | 200 `ok` (text) |

- `ttl_ms` is the lease TTL. `limit` is at least 1.
- A payload is opaque: it is returned byte for byte. `null` is a payload. Send binary as a base64
  string.
- 409 always means the queue refused the message, and its body names the reason.
- A malformed request never reaches the queue. It gets a plain-text reply: 400 for invalid JSON, 415
  for a missing JSON content type, 422 for JSON of the wrong shape (a missing field, a `limit` of 0,
  a lease id that is not a UUID), 413 for a body over 2 MiB. Unknown fields are ignored.

## Flags

| Flag | Default | Meaning |
| --- | --- | --- |
| `--listen` | `127.0.0.1:8080` | The IP address and port to listen on. Port 0 picks a free port; the `listening on` line shows it. |
| `--lease-ttl-ms` | `300000` | The lease TTL, in milliseconds. |

`--help` and `--version` do what they say.

## Limits

- A restart loses everything. Nothing bounds how much the queue holds.
- There is no authentication and no TLS; see [SECURITY.md](SECURITY.md).
- Acked records are forgotten. Rank orders only the versions of a record still in the queue: a lower
  rank published after an ack is a new record.
- There is no nack and no dead-letter store. To retry a record, do not ack it. To give up on a
  record, ack it.
- A pocket whose records keep crashing their consumer goes round the pocket order forever.
- Use one consumer id per worker. Two workers that share an id share one lease, and a pull by one
  can end the other's turn.
- A consumer that pulls again before acking gets its unacked records back, under a new lease, when
  its pocket has nothing else to hand out and no other pocket is waiting.
- A consumer stays on its pocket for as long as the pocket has more to hand out. A pocket that is
  published to faster than it is consumed keeps its consumer from the other pockets.
- If the reply to a pull is lost, the lease still holds those records. They are handed out again
  only after the lease ends.
- There is no long poll. After a 204, wait a little before pulling again.
- Acking the oldest record of a pocket takes time proportional to the records in the pocket.

## Development

The toolchain is pinned in `rust-toolchain.toml`; `rustup` installs it. A change is done when all
three pass:

```sh
cargo fmt --check
cargo clippy --all-targets --locked -- -D warnings
cargo test --locked
```
