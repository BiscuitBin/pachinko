# pachinko

> **Design, not yet built.** The [specification](docs/specs/pachinko.allium) wins where
> they differ.

**Not usable yet.** The binary prints its version and exits, with no crates.io release,
prebuilt binary or published image.

Pachinko is a work queue over HTTP/JSON. Each consumer gets an exclusive lease on one
pocket of records at a time, and a higher-ranked version replaces the one waiting.

## When to use pachinko

| Use it when | Look elsewhere when |
| --- | --- |
| Only the newest state of each key matters | Every version must be processed: a superseded waiting version is never delivered |
| Work for one tenant must not run in two places | Many consumers must handle one key at once |
| Publishers can republish after a restart | You need durability: the queue lives in memory only |
| It runs on a private network or behind a proxy | You need built-in authentication or TLS |
| One queue per deployment is enough | You need topics, worker pools or priorities: run one deployment each |
| | You must read or replay dead letters: nothing can yet |

## How ranks and leases work

Publishers supply each rank, a signed 64-bit integer. Lower ranks report `stale`; equal
ranks are refused.

**An ack does not finish the job.** An acked record leaves the queue, and its pocket is
freed, only when the lease ends. A consumer that pulls and acks in a loop keeps its
pocket for ever, so it must release.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as pachinko
    participant C1 as Consumer c1
    P->>Q: PUT tenant-a/k1 at rank 1
    Q-->>P: created
    P->>Q: PUT tenant-a/k1 at rank 2
    Q-->>P: superseded (rank 2 replaces rank 1)
    P->>Q: PUT tenant-a/k1 at rank 1
    Q-->>P: stale (rank 2 stays)
    C1->>Q: pull
    Q-->>C1: lease on tenant-a, batch [k1 rank 2]
    P->>Q: PUT tenant-a/k1 at rank 3
    Q-->>P: superseded (rank 3 waits behind rank 2)
    C1->>Q: ack tenant-a/k1
    Q-->>C1: new expires_at
    Note over Q: k1 stays held at rank 2 until the lease ends
    C1->>Q: release
    Q-->>C1: queued and lease id
    Note over Q: rank 2 is consumed, rank 3 is queued, no other pocket waits
    C1->>Q: pull
    Q-->>C1: lease on tenant-a, batch [k1 rank 3]
```

A record neither acked nor nacked is handed out again after a release or a lapse.
Consumers must tolerate repeats.

A periodic tick lapses leases past their expiry time. A consumer that stops loses its
lease 5 minutes after its last pull, ack, nack or renew by default, plus the wait for the
next tick. The pocket keeps its place. After 3 consecutive lapses by default, pachinko
parks the pocket until a publish adds or raises a record.

```mermaid
sequenceDiagram
    participant Q as pachinko
    participant C1 as Consumer c1
    participant C2 as Consumer c2
    Note over Q: tenant-a is queued ahead of tenant-b
    C1->>Q: pull
    Q-->>C1: lease on tenant-a
    C2->>Q: pull
    Q-->>C2: lease on tenant-b
    C2->>Q: ack tenant-b/k1
    Q-->>C2: new expires_at
    Note over C1: stops working
    Note over Q: a tick lapses c1's lease while c2 holds tenant-b
    Note over Q: tenant-a keeps its place at the front
    C2->>Q: release
    Q-->>C2: idle and lease id
    C2->>Q: pull
    Q-->>C2: lease on tenant-a
```

## Documentation and licence

- Reference and security: [HTTP API](docs/reference/http-api.md),
  [Configuration](docs/reference/configuration.md),
  [Security model](docs/explanation/security-model.md),
  [Specification](docs/specs/pachinko.allium) and [SECURITY.md](SECURITY.md)
- Contributing and licence: [CONTRIBUTING.md](CONTRIBUTING.md); Apache-2.0
  ([LICENSE](LICENSE))
