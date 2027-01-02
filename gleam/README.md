# The Pachinko service in Gleam

A complete Pachinko service that runs on the BEAM and is written mainly in Gleam. It keeps
everything in memory. It lives on the branch `feature/gleam-service`, beside the Rust
service and apart from it. How it behaves is decided by
[the specification](../docs/specs/pachinko.allium), the
[HTTP API](../docs/reference/http-api.md) and the
[service flags](../docs/reference/configuration.md#service-flags), as for the Rust service.

## Start it

Once for each worktree, `just initialize` fetches the tools;
[Setup](../CONTRIBUTING.md#setup) says what it needs. Then:

```sh
just gleam-serve --listen 127.0.0.1:4000
```

It prints `listening on 127.0.0.1:4000`, and logs to standard error. Without `--listen` it
takes `127.0.0.1:8080`. Ctrl-C stops it. Everything that it held is then gone.

**If another program starts it,** such as a service manager, let it start the script and not
`just`, which ends with a status of its own after a signal. The script ends with the status
of the service, 0 or 1. The first line builds the program, prints the flags and ends:

```sh
just gleam-serve --help
scripts/run_gleam_serve.sh serve --listen 127.0.0.1:4000
```

That other program must also read both outputs or redirect them. The service waits when one
of them is full and nobody reads it (O71).

## Try it

In a second terminal. A payload is base64: `aGVsbG8=` is `hello`. The answers do not end
with a line break; `curl -w '\n'` adds one.

```sh
url=http://127.0.0.1:4000
json='content-type: application/json'

curl -i "$url/healthz"
curl -i "$url/readyz"

# Publish "hello" into pocket orders/eu, as record 1042 at rank 1.
curl -X PUT "$url/records/orders/eu/1042" -H "$json" \
  -d '{"rank": 1, "payload": "aGVsbG8="}'

# Pull as consumer alice. The answer names the lease.
curl -X POST "$url/consumers/alice/pull" -H "$json" -d '{"limit": 10}'

# What alice holds, and the id of her lease.
curl "$url/consumers/alice/lease"
lease=$(curl -s "$url/consumers/alice/lease" | sed 's/.*"lease_id":"\([^"]*\)".*/\1/')

curl -X POST "$url/leases/$lease/ack" -H "$json" \
  -d '{"consumer_id": "alice", "pocket_key": "orders/eu", "record_key": "1042"}'
curl -X POST "$url/leases/$lease/release" -H "$json" -d '{"consumer_id": "alice"}'
```

The answers, in order: `ok`; an empty `204`, which means ready; `created`; a batch with one
record; the lease, with the record `unsettled`; the time at which the lease ends, in
milliseconds since 1970; and `"pocket":"idle"`, because the one record was acked and has
left.

## How it is built

One process holds the board, and does one thing at a time. Around it stands what OTP calls
a supervision tree:

```mermaid
flowchart TD
  top["Top-level supervisor"]
  warden["Warden<br>says whether the service is ready<br>keeps the last lease id"]
  listener["HTTP listener (cowboy)<br>one process for each connection"]
  sup["Board supervisor<br>gives up at the 4th failure in 60 seconds"]
  board["Board<br>all pockets, leases and shed queues"]
  gate["Gate<br>one waiting line, one request at the board"]
  ticker["Ticker"]
  top --> warden
  top --> listener
  top --> sup
  sup --> board
  sup --> gate
  sup --> ticker
  listener -. "GET /readyz" .-> warden
  listener -. "requests of the queue" .-> gate
  gate -. "the next request" .-> board
  ticker -. "ticks, which go first" .-> board
```

Solid lines start and restart; dotted lines are messages. `GET /healthz` asks no other
process.

| What happens | What a client sees | Ruling |
| --- | --- | --- |
| Many requests at once | They wait in line, up to `--request-timeout-ms`. None is refused for their number | O28 |
| The board fails | `503` with `restarting`, and then a new, **empty** board. Earlier lease ids stay invalid, and new ones are higher | O5, O7, O15 |
| It fails a fourth time within 60 seconds | The service stops with exit status 1 | O6 |
| A client leaves while its pull waits | The pull is left out, and grants no lease | O17 |
| `SIGTERM` or Ctrl-C | Requests in progress may finish, new connections are refused | O4 |

## What is covered

Every route, reply, error code and limit of the HTTP API, every flag, and every rule of the
specification. [SPEC_COVERAGE.md](SPEC_COVERAGE.md) names the tests for each rule, guarantee
and invariant.

| Command | What it does |
| --- | --- |
| `just gleam-test` | The tests of the modules |
| `just gleam-blackbox` | Starts the program many times and drives it over HTTP, in about half a minute. `just gleam-blackbox Routes` runs one group |
| `just gleam-load` | Measures publishes and acks per second, in about 35 seconds. For comparing two commits on one machine, and no gate |
| `just check` | The whole gate of the repository |

## What is not covered

| Missing | Why, or where it is discussed |
| --- | --- |
| Storage. A stop or a failure of the board loses every record, lease and remembered rank | Left for later, see below |
| Lease ids that rise across two runs of the program | Needs storage ([decision 0025](../docs/decisions/0025-caller-contract.md)) |
| Freeing memory before a discard or a dead letter decays. Memory has no bound | O9. The specification fixes the order: discards first, oldest `shed_at` first, and then dead letters, oldest `nacked_at` first. What sets it off, and which of two equal times goes first, is not decided |
| A route that lists discards and dead letters, and new pockets first | [Decision 0038](../docs/decisions/0038-shed-listing-and-new-pocket-first.md) |
| Authentication, TLS, rate limits, and limits on connections | Belongs in front of the service ([security model](../docs/explanation/security-model.md)) |
| Noticing that a client has gone after it sent another request on the same connection. Its waiting pull may then still take a lease, which ends after `--lease-ttl-ms` | A known limit of `cowboy`. A client that only leaves is noticed (O17) |
| A client that closes only its sending half and still waits for the answer | It counts as gone, and its waiting pull is left out |
| A request line of more than 8,000 bytes, as with a very long consumer id | It can get `414` without a body, which is a limit of `cowboy`. The HTTP API names no limit. The longest record names fit |
| Waiting for a client that stops reading a large reply | The service gives up after 30 seconds without progress. The records of a lost pull are in `GET /consumers/{consumer_id}/lease` as long as the lease lasts |
| `--sweep-ms`, `--request-timeout-ms` and `--shutdown-grace-ms` above 49 days | No single wait is longer than 49 days, the longest time of an Erlang timer |
| A log without a reader. When standard error is closed, the service goes on, and logs nothing more | O70 |
| The exit status when nobody reads the output at the end | After 5 seconds the service gives up writing, and ends with 255 and not with 0 or 1 (O73) |
| Any system but macOS and Linux | The tests, those of the started program included, run on both: on macOS by hand, on Linux in CI |
| The three open questions at the end of the specification | For the maintainer |

Some things are tested only inside the program, because nothing shows them from outside: a
clock before 1970, missing randomness, a failed source of lease ids, a step of the wall
clock, and the contents of the two shed queues.

## Where a write-ahead log goes

Into `commit_transition` in
[`board_process.gleam`](src/pachinko/board_process.gleam). The board computes each change as
a new value and changes nothing in place. That function makes the new value count, and the
reply goes out after it returns. So a log that is written and synced at its top has saved a
change before anybody can see it. At a start, the service would read the log back to a board
before it says that it is ready.

## Who decided what the documents leave open

Not the maintainer, but an **Oracle**: a model that built nothing and ruled on each
question, O1 to O73. [Its rulings](../.scratch/gleam-service/ORACLE.md) give the reason for
each and what speaks against it. The maintainer can overturn every one. Those that a user is
most likely to notice:

| Ruling | Decides |
| --- | --- |
| O2 | How a consumer id is written in a path |
| O4 | Cutting a request at shutdown is no failure: exit status 0 |
| O21, O23 | The content types that the service sends and takes |
| O27 | Base64 has one form only |
| O28 | What a full line does: requests wait |
| O48 | `cowboy` is the HTTP server |
| O50 | `--listen` takes an IP address, and no host name |
| O51 | Which broken requests get no JSON error |
| O70 | When nobody reads the log any more, the service goes on without it |
| O71 | The service waits when its output is full and nobody reads it |
| O73 | At the end it waits 5 seconds for that reader, and then ends with the status 255 |
