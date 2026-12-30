# pachinko

> **Not usable yet.** The binary only prints its version, nothing is published, and this
> page describes the design; the [specification](docs/specs/pachinko.allium) wins where
> they differ.

Pachinko is a work queue over HTTP/JSON. Records live in named pockets, such as one per
tenant; each consumer leases one pocket exclusively, and a higher rank replaces a waiting
version.

![A queue holds pockets, records, an active lease, superseded records and dead letters.](docs/project/terminology/queue.svg)

## Ranks and leases

Publishers supply each rank, a signed 64-bit integer; a lower rank reports `stale` and an
equal rank is refused.

**An ack does not finish the job.** An acked record leaves, and frees its pocket, only
when the lease ends. A consumer pulling and acking in a loop keeps its pocket until it
releases.

![Ranks 1, 2 and 3 of one record are published, pulled, acked and released.](docs/project/terminology/record-life.svg)

A periodic tick ends expired leases, called a lapse. A silent consumer loses its lease
5 minutes after its last pull, ack, nack or renew (default), plus the wait for the next
tick. If it still holds records, the pocket keeps its place in the order. After 3 lapses
in a row by default, pachinko parks the pocket until a publish adds or raises a record.

Records neither acked nor nacked return after a release or a lapse, so consumers must
tolerate repeats.

## When to use pachinko

| Use it when | Look elsewhere when |
| --- | --- |
| Only the newest state per key matters | Every version must be processed: waiting versions can be replaced |
| One tenant's work must run in one place | Many consumers share one key at once |
| Publishers can republish after a restart | You need durability: state lives in memory |
| It runs privately or behind a proxy | You need built-in authentication or TLS |
| One queue per deployment is enough | You need topics, pools or priorities: run separate deployments |
| | You must read or replay dead letters: nothing can yet |

## Documentation

- [HTTP API](docs/reference/http-api.md): routes, replies and error codes.
- [Configuration](docs/reference/configuration.md): flags and defaults.
- [Security model](docs/explanation/security-model.md): exposure and proxy needs.
- [Specification](docs/specs/pachinko.allium): formal queue behaviour.
- [Security policy](SECURITY.md): vulnerability reporting.
- [Contributing](CONTRIBUTING.md): local setup and workflow.
- [LICENSE](LICENSE): Apache-2.0.
