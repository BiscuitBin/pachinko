# pachinko

> **Not usable yet.** The binary only prints its version, and no crate or image is
> published. This page describes the design. The
> [specification](docs/specs/pachinko.allium) wins where they differ.

Pachinko is a work queue over HTTP/JSON. Publishers put records into named pockets, such
as one pocket for each tenant. Each consumer works on one pocket at a time, under an
exclusive lease, and a newer version of a record replaces the one still waiting.

![One queue. Each pocket has a record queue, and one pocket is leased. Beside the pockets, the deployment keeps two shed queues: the discard queue and the dead-letter queue.](docs/project/terminology/queue.svg)

## Ranks and leases

The publisher gives each version a rank, a signed 64-bit integer. The highest rank wins:
a lower one is answered `stale`, and an equal one is refused.

**An ack does not finish the job.** An acked record leaves the queue only when the lease
ends, and nobody else can work on the pocket until then. A consumer that pulls and acks in
a loop must also release.

![Ranks 1, 2 and 3 of one record are published, pulled, acked and released.](docs/project/terminology/record-life.svg)

A lease lapses when its consumer goes quiet: by default, 5 minutes after the last pull,
ack, nack or renew, at the next periodic check. If the pocket still holds records, it
keeps its place in the order. After 3 lapses (by default) with no ack, nack or
release between them, pachinko parks the pocket until a publish adds or raises a record.

A record that was neither acked nor nacked is handed out again after a release or a lapse,
so consumers must tolerate repeats.

## When to use pachinko

| Use it when | Look elsewhere when |
| --- | --- |
| Only the newest state per key matters | Every version must be processed: a replaced version is never delivered |
| One tenant's work must run in one place | Many consumers share one key at once |
| Publishers can republish after a restart | You need durability: state lives in memory |
| It runs privately or behind a proxy | You need built-in authentication or TLS |
| One queue per deployment is enough | You need topics, pools or priorities: run separate deployments |
| | You must read or replay dead letters: nothing can yet |

## Documentation

- [API reference](https://biscuitbin.github.io/pachinko/): rustdoc built from `main`.
- [HTTP API](docs/reference/http-api.md): routes, replies and error codes.
- [Configuration](docs/reference/configuration.md): flags and defaults.
- [Security model](docs/explanation/security-model.md): exposure and proxy needs.
- [Specification](docs/specs/pachinko.allium): formal queue behaviour.
- [Security policy](SECURITY.md): vulnerability reporting.
- [Contributing](CONTRIBUTING.md): local setup and workflow.
- [LICENSE](LICENSE): Apache-2.0.
